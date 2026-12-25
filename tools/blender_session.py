"""Keep a checked Blender scene open. Run start in one terminal and commands in another."""

import argparse
import base64
import contextlib
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import uuid

import blender_render

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "lib/blender/session_worker.py"
MODES = ("inspect", "draft", "preview", "review", "review-raw", "production")
clock = time.monotonic


def write(path, data):
    tmp = path.with_suffix("." + uuid.uuid4().hex)
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False))
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()


def assets(scene, dependencies, remote=False):
    files = {scene.name: digest(scene)}
    for ref in dependencies:
        rel = ref.removeprefix("//")
        path = scene.parent / rel
        if not path.is_file():
            raise ValueError(f"Missing dependency {ref}. Pack it or rebuild the scene")
        if remote and (
            path.is_symlink()
            or not ref.startswith("//")
            or ".." in Path(rel).parts
            or not path.resolve().is_relative_to(scene.parent.resolve())
            or path.suffix.lower() not in {".blend", ".png", ".jpg", ".jpeg", ".exr", ".hdr", ".webp", ".mp4"}
        ):
            raise ValueError(f"Pack or relocate dependency before upload: {ref}")
        files[rel] = digest(path)
    return files


def scene_revision(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def frames(value):
    if not re.fullmatch(r"[0-9]{1,6}(-[0-9]{1,6})?", value):
        raise ValueError("Expected FRAME or FIRST-LAST")
    first, last = map(int, (value.split("-")[0], value.split("-")[-1]))
    if not 0 <= last - first < 1000:
        raise ValueError("Use 1 to 1000 frames in ascending order")
    return range(first, last + 1)


def validate(edits):
    if not isinstance(edits, dict) or len(edits) > 100 or any(len(k) > 160 for k in edits):
        raise ValueError("Expected an object with at most 100 edits")
    for key, value in edits.items():
        if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 100000:
            raise ValueError(f"Expected a finite number for {key}")
        field = key.rsplit(".", 1)[-1]
        if (
            field == "lens"
            and value < 1
            or field == "energy"
            and value < 0
            or field == "roughness"
            and not 0 <= value <= 1
        ):
            raise ValueError(f"Invalid value for {key}")
    return edits


class Local:
    hourly = 0

    def command(self, scene):
        return [
            blender_render.find_blender(),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "4",
            str(scene),
            "--python-exit-code",
            "1",
            "-P",
            str(WORKER),
            "--",
            "cpu",
        ]


def read_pipe(stream, blocks):
    """Keep the controller responsive even where selectors only support sockets."""
    try:
        while block := stream.read(65536):
            blocks.put(block)
    finally:
        blocks.put(b"")


class Worker:
    """Provider supplies argv. Blender chatter stays outside the JSON protocol."""

    def __init__(self, provider, scene, folder, deadline):
        self.provider, self.scene, self.folder, self.deadline = provider, scene, folder, deadline
        self.proc = None
        self.manifest = None

    def start(self):
        self.close()
        if self.manifest and any(
            digest(self.scene.parent / name) != sha for name, sha in self.manifest.items()
        ):
            raise RuntimeError("Scene changed on disk. Start a new session")
        cmd = self.provider.command(self.scene)
        start = clock()
        with (self.folder / "worker.log").open("ab") as log:
            self.proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log,
                bufsize=0,
                env={
                    k: v
                    for k, v in os.environ.items()
                    if k.upper()
                    in {
                        "HOME",
                        "PATH",
                        "TMPDIR",
                        "LANG",
                        "SSH_AUTH_SOCK",
                        "SYSTEMROOT",
                        "TEMP",
                        "TMP",
                        "USERPROFILE",
                        "APPDATA",
                        "LOCALAPPDATA",
                    }
                },
            )
        self.blocks = queue.SimpleQueue()
        self.reader = threading.Thread(target=read_pipe, args=(self.proc.stdout, self.blocks), daemon=True)
        self.reader.start()
        self.info = self.receive()
        self.info.update(startup_s=clock() - start, controller=platform.platform())
        return self.info

    def restart(self):
        old = self.info
        try:
            info = self.start()
            if any(info[k] != old[k] for k in ("blender", "build", "device")):
                raise RuntimeError("Blender build or device changed on restart")
            return info
        except Exception as exc:
            raise InterruptedError(f"Worker restart failed: {exc}") from exc

    def receive(self):
        buf = bytearray()
        while True:
            if (self.folder / "cancel").exists():
                raise InterruptedError("Cancelled")
            if clock() >= self.deadline:
                raise TimeoutError("Session deadline reached")
            try:
                block = self.blocks.get(timeout=0.2)
            except queue.Empty:
                continue
            if not block:
                raise BrokenPipeError("Worker exited. See worker.log")
            buf.extend(block)
            if b"\n" not in block:
                continue
            while b"\n" in buf:
                line, _, buf = buf.partition(b"\n")
                if line.startswith(b"STUDIO "):
                    data = json.loads(line[7:])
                    if "error" in data:
                        raise ValueError(data["error"])
                    return data
                with (self.folder / "worker.log").open("ab") as log:
                    log.write(line + b"\n")

    def exchange(self, job):
        payload = memoryview(json.dumps(job).encode() + b"\n")
        while payload:
            payload = payload[self.proc.stdin.write(payload) :]
        return self.receive()

    def render(self, job):
        start = clock()
        for attempt in range(2):
            try:
                data = self.exchange(job)
                break
            except BrokenPipeError:
                if attempt or job.get("mode") == "final":
                    raise
                self.restart()
        path = self.folder / (uuid.uuid4().hex + ".png")
        path.write_bytes(base64.b64decode(data.pop("image"), validate=True))
        latency = clock() - start
        return dict(
            **job,
            **data,
            path=str(path),
            latency_s=latency,
            retries=attempt,
            overhead_s=latency - sum(data[k] for k in ("edit_s", "render_s", "evaluation_s")),
            estimated_usd=latency * self.provider.hourly / 3600,
        )

    def close(self):
        if self.proc:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            self.reader.join(timeout=2)
            self.proc.stdout.close()
            self.proc = None


@contextlib.contextmanager
def lock(path):
    with path.open("a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN):
                raise
            raise RuntimeError(f"Already busy: {path.parent}") from None
        try:
            yield
        finally:
            if os.name == "nt":
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def checkpoint(folder, revision, name, edits=None):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", name):
        raise ValueError("Use letters, digits, _ or - for checkpoint names")
    path = folder / f"checkpoint-{name}.json"
    if edits is not None:
        if path.exists():
            raise ValueError("Checkpoint exists. Choose a new version name")
        write(path, dict(revision=revision, edits=edits))
    data = read(path)
    if revision != data["revision"]:
        raise ValueError("Scene or dependencies changed")
    return validate(data["edits"])


def serve(args, folder):
    if min(args.max_seconds, args.idle_timeout) <= 0:
        raise ValueError("Timeouts must be positive")
    scene = args.scene.resolve(strict=True)
    if scene.suffix != ".blend":
        raise ValueError("Run blender_render.py check first and pass out/scene.blend")
    started = clock()
    deadline = started + args.max_seconds
    with contextlib.ExitStack() as stack:
        stack.enter_context(lock(folder / "server.lock"))
        run = uuid.uuid4().hex
        state = dict(run=run, status="starting", cloud=args.cloud, scene=str(scene), started_at=time.time())
        status = folder / "status.json"
        write(status, state)
        stack.callback(lambda: write(status, dict(state, status="closed", elapsed_s=clock() - started)))
        (folder / "cancel").unlink(missing_ok=True)
        worker = Worker(Local(), scene, folder, deadline)
        stack.callback(worker.close)
        info = worker.start()
        if args.cloud != "local" and info.get("sequences"):
            raise ValueError("Image sequences and tiled (UDIM) images are not sent whole. Make a sequence a video, "
                             "and bake tiles to one image: "
                             + ", ".join(info["sequences"][:5]))
        sync = clock()
        files = assets(scene, info["dependencies"], args.cloud != "local")
        revision = scene_revision(files)
        worker.manifest = files
        state.update(revision=revision, manifest=files, hash_s=clock() - sync)
        if args.cloud == "runpod":
            from blender_pod import lease

            local_version = info["blender"]
            worker.close()

            def progress(detail):
                state["provision"] = detail
                write(status, state)
                print(json.dumps({"provision": detail}), flush=True)

            worker.provider = stack.enter_context(lease(args, folder, files, deadline, progress=progress))
            stack.callback(worker.close)
            info = worker.start()
            if info["blender"] != local_version or args.gpu not in info["device"]:
                raise RuntimeError("Blender version or OptiX device differs from plan")
            state.update(sync_s=worker.provider.sync_s, provision_s=worker.provider.provision_s)
        state.update(worker=info, ready_s=clock() - started, hourly_usd=worker.provider.hourly)
        edits = {}
        last = clock()
        state.update(status="ready", edits=edits)
        write(status, state)
        print(json.dumps(state), flush=True)
        while clock() < deadline and clock() - last < args.idle_timeout:
            if (folder / "cancel").exists():
                return
            request = folder / f"{run}.request"
            if not request.exists():
                if worker.proc.poll() is not None:
                    state["worker"] = worker.restart()
                    write(status, state)
                time.sleep(0.025)
                continue
            req = read(request)
            request.unlink()
            if not re.fullmatch("[0-9a-f]{32}", req["id"]):
                raise ValueError("Invalid request id")
            result = {}
            try:
                op = req["op"]
                if op == "stop":
                    result["stopping"] = True
                    return
                if op == "checkpoint":
                    checkpoint(folder, revision, req["name"], edits)
                elif op == "restore":
                    saved = checkpoint(folder, revision, req["name"])
                    if req.get("restart"):
                        info = worker.restart()
                        state["worker"] = info
                        result["startup_s"] = info["startup_s"]
                        result["pid"] = info["pid"]
                    edits = saved
                elif op == "reset":
                    edits = {}
                elif op == "render":
                    proposed = validate(({} if req.get("base") else edits) | req["edits"])
                    interval = frames(req["frames"])
                    first, last_frame = info["frames"]
                    if interval.start < first or interval.stop - 1 > last_frame:
                        raise ValueError(f"Scene frames are {first}-{last_frame}")
                    result["images"] = []
                    for frame in interval:
                        state.update(status="rendering", frame=frame)
                        write(status, state)
                        image = worker.render(
                            dict(frame=frame, mode=req["mode"], seed=req["seed"], edits=proposed)
                        )
                        result["images"].append(image)
                        state.update(worker=worker.info, peak_mib=image["peak_mib"])
                    edits = proposed
                else:
                    raise ValueError("Unknown command")
                result.update(edits=edits, revision=revision)
            except Exception as exc:
                result["error"] = str(exc)
                if isinstance(exc, (InterruptedError, TimeoutError, BrokenPipeError)):
                    return
            finally:
                last = clock()
                state.update(
                    status="stopping" if result.get("stopping") else "ready",
                    edits=edits,
                    elapsed_s=last - started,
                )
                write(status, state)
                write(folder / f"{req['id']}.reply", result)


def status_of(folder):
    status = read(folder / "status.json")
    if status["status"] != "closed":
        try:
            with lock(folder / "server.lock"):
                status["status"] = "orphaned"
        except RuntimeError:
            pass
    if status["status"] != "closed" and "started_at" in status:
        status["elapsed_s"] = time.time() - status["started_at"]
        status["estimated_usd"] = status["elapsed_s"] * status.get("hourly_usd", 0) / 3600
    return status


def call(folder, op, expected_run=None, **options):
    with lock(folder / "client.lock"):
        state = status_of(folder)
        if state["status"] != "ready" or (folder / f"{state['run']}.request").exists():
            raise RuntimeError("Start a session or wait for ready")
        run = state["run"]
        if expected_run and run != expected_run:
            raise RuntimeError("Session changed during experiment")
        ident = uuid.uuid4().hex
        reply = folder / f"{ident}.reply"
        write(folder / f"{run}.request", dict(id=ident, op=op, **options))
        while not reply.exists():
            time.sleep(0.025)
            current = status_of(folder)
            if not reply.exists() and (
                current["run"] != run or current["status"] in ("closed", "orphaned")
            ):
                raise RuntimeError("Session ended")
        result = read(reply)
        reply.unlink()
        if "error" in result:
            raise RuntimeError(result["error"])
        return result


def storage_notice():
    # Minimal worker bundles intentionally omit the local storage tool.
    if (ROOT / "tools/studio_storage.py").is_file():
        from studio_storage import notice

        notice(ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", default="default", help="Private name under scratch/blender-sessions")
    sub = parser.add_subparsers(dest="op", required=True)
    start = sub.add_parser("start", help="Serve in foreground until stop, idle or deadline")
    start.add_argument("scene", type=Path)
    start.add_argument("--idle-timeout", type=int, default=600)
    start.add_argument("--max-seconds", type=int, default=1800)
    start.add_argument("--cloud", choices=["local", "runpod"], default="local")
    from blender_pod import arguments

    arguments(start, sub)
    render = sub.add_parser("render", help="Render and retain edits on success")
    render.add_argument("--frames", "--frame", default="1")
    render.add_argument("--mode", choices=MODES, default="inspect")
    render.add_argument("--seed", type=int, default=1)
    render.add_argument("--edits", type=json.loads, default={}, help='e.g. {"mara_neck.turn":15}')
    render.add_argument("--base", action="store_true", help="Discard previous offsets")
    restore = sub.add_parser("restore", help="Load edit offsets for this exact scene")
    restore.add_argument("name")
    restore.add_argument("--restart", action="store_true", help="Reopen the scene in fresh Blender first")
    sub.add_parser("checkpoint", help="Save an immutable named edit map").add_argument("name")
    sub.add_parser("status", help="Show health, frame, controls and costs")
    sub.add_parser("reset", help="Clear edits for the next render")
    sub.add_parser("stop", help="Exit when ready and terminate a leased Pod")
    sub.add_parser("cancel", help="Interrupt work, end the session and terminate a leased Pod")
    args = parser.parse_args()
    if args.op == "render":
        validate(args.edits)
        frames(args.frames)
        if not 0 <= args.seed <= 2147483647:
            raise ValueError("Seed must be between 0 and 2147483647")
    folder = session_dir(args.session)
    if args.op == "start":
        for sig in (signal.SIGTERM, getattr(signal, "SIGHUP", None)):
            if sig is not None:
                signal.signal(sig, lambda signum, _: sys.exit(128 + signum))
        storage_notice()
        try:
            serve(args, folder)
        finally:
            storage_notice()
    elif args.op == "resolve":
        from blender_pod import resolve

        print(json.dumps(resolve(folder.parent, args.name)))
    elif args.op == "reconcile":
        from blender_pod import reconcile

        print(json.dumps(reconcile(folder.parent)))
    elif args.op in ("quote", "pods"):
        from blender_pod import inspect_cloud

        print(json.dumps(inspect_cloud(args)))
    elif args.op == "status":
        print(json.dumps(status_of(folder)))
    elif args.op == "cancel":
        (folder / "cancel").touch()
        print(json.dumps({"cancelling": True}))
    else:
        result = call(folder, **{k: v for k, v in vars(args).items() if k != "session"})
        print(json.dumps(result))


def session_dir(name):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", name):
        raise ValueError("Invalid session name")
    folder = ROOT / "scratch/blender-sessions" / name
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink() or (
        os.name != "nt" and (folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077)
    ):
        raise ValueError("Use a private session directory owned by your account")
    return folder


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}))
        sys.exit(1)
