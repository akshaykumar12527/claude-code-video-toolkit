"""Operate a private product stage. Run start in one terminal and commands in another."""

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import re
import subprocess
import sys
import time
import uuid

from blender_session import ROOT, lock, read, write, digest, storage_notice

LIB = ROOT / "lib/unreal_studio"
sys.path.insert(0, str(LIB))
from stage import (
    ARC_FPS,
    ARC_FRAMES,
    RENDER_SIZES,
    render_range,
    validate,
    name,
    number,
)

EXAMPLE = ROOT / "examples/unreal-studio"
DEFAULT = ROOT / "scratch/unreal"
clock = time.monotonic


def discover():
    override = os.getenv("UNREAL_EDITOR")
    candidates = (
        [Path(override)]
        if override
        else [
            Path(
                "/Users/Shared/Epic Games/UE_5.9/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
            ),
            Path(
                "C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
            ),
            Path("/opt/UnrealEngine/Engine/Binaries/Linux/UnrealEditor"),
            Path("/home/ue4/UnrealEngine/Engine/Binaries/Linux/UnrealEditor"),
        ]
    )
    if not override and shutil.which("UnrealEditor"):
        candidates.append(Path(shutil.which("UnrealEditor")))
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            for parent in path.resolve().parents:
                version = parent / "Build/Build.version"
                if version.is_file():
                    v = read(version)
                    return {
                        "editor": str(path.resolve()),
                        "version": ".".join(
                            str(v[k + "Version"]) for k in ("Major", "Minor", "Patch")
                        ),
                        "build": v["Changelist"],
                    }
    raise RuntimeError(
        "Set UNREAL_EDITOR to an installed UnrealEditor executable with Build.version"
    )


def check_save(root):
    marker = root / ".save-pending"
    if marker.exists() or marker.is_symlink():
        raise ValueError(
            "Incomplete level save. Restore a verified take in a new project"
        )


def prepare(root):
    check_save(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker = root / ".studio"
    if not marker.exists() and any(p.name != "session.lock" for p in root.iterdir()):
        raise ValueError("Choose an empty private project folder")
    for path in (
        "Content",
        "Content/Python",
        "Config",
        "Saved",
        "Saved/Studio",
        "Stage.uproject",
        "Config/DefaultEditorPerProjectUserSettings.ini",
        "Content/Python/init_unreal.py",
        "Content/Python/editor.py",
        "Content/Python/stage.py",
        "Content/Python/performer.py",
        ".studio",
    ):
        if (root / path).is_symlink():
            raise ValueError("Use a private project without links")
    marker.touch()
    (root / "Config").mkdir(exist_ok=True)
    (root / "Config/DefaultEditorPerProjectUserSettings.ini").write_text(
        "[/Script/ModelContextProtocol.ModelContextProtocolSettings]\nbAutoStartServer=False\n"
    )
    scripts = root / "Content/Python"
    scripts.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(EXAMPLE / "Stage.uproject", root / "Stage.uproject")
    for src in ("editor.py", "stage.py", "performer.py"):
        shutil.copyfile(LIB / src, scripts / src)
    (scripts / "init_unreal.py").write_text(
        'import os\nif os.getenv("STUDIO_RUN"):\n    import editor\n'
    )


def editor_env(run):
    # The editor only needs the platform and graphics environment.
    blocked = (
        "RUNPOD_",
        "AWS_",
        "R2_",
        "MODAL_",
        "GITHUB_",
        "GH_",
        "OPENAI_",
        "ANTHROPIC_",
        "AZURE_",
        "GOOGLE_",
    )
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(blocked)
        and not k.upper().endswith(("_TOKEN", "_API_KEY", "_PASSWORD", "_SECRET"))
    }
    return dict(env, STUDIO_RUN=run)


def supervise(root, idle, maximum, startup, distance_fields=False):
    engine = discover()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with lock(root / "session.lock"):
        if distance_fields and any(p.name != "session.lock" for p in root.iterdir()):
            raise ValueError("Enable distance fields on a new project only")
        prepare(root)
        if distance_fields:
            with (root / "Config/DefaultEngine.ini").open("x") as config:
                config.write("[/Script/Engine.RendererSettings]\nr.GenerateMeshDistanceFields=True\n")
        (root / "session.json").unlink(missing_ok=True)
        run = uuid.uuid4().hex
        box = root / "Saved/Studio" / run
        box.mkdir(parents=True)
        started = clock()
        cmd = [
            engine["editor"],
            str(root / "Stage.uproject"),
            "-unattended",
            "-NoSound",
            "-NoSplash",
            "-NoP4",
            "-NoAnalytics",
            "-RenderOffscreen",
            "-stdout",
            "-FullStdOutLogOutput",
            "-NoLiveCoding",
        ]
        with (box / "editor.log").open("w") as log:
            proc = subprocess.Popen(
                cmd,
                env=editor_env(run),
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        state = root / "session.json"
        try:
            last = None
            while proc.poll() is None:
                now = clock()
                (box / "heartbeat").touch()
                if (box / "stop").exists() or now - started >= maximum:
                    break
                if last is None:
                    if (box / "reply.json").exists() or now - started > startup:
                        raise RuntimeError(
                            "Startup failed or timed out. Inspect the private editor.log"
                        )
                    if (box / "ready.json").exists():
                        last = now
                        data = dict(
                            run=run, startup_s=now - started, **engine, pid=proc.pid
                        )
                        write(state, data)
                        print(json.dumps(data), flush=True)
                else:
                    reply = box / "reply.json"
                    if (box / "request.json").exists():
                        last = now
                    else:
                        try:
                            modified = reply.stat().st_mtime
                        except FileNotFoundError:
                            pass  # The client removes the previous reply before posting.
                        else:
                            last = max(last, now - max(0, time.time() - modified))
                    if now - last >= idle:
                        break
                time.sleep(0.2)
            if proc.poll() is not None:
                raise RuntimeError("Editor exited. Inspect the private editor.log")
        finally:
            state.unlink(missing_ok=True)
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        return {"stopped": run, "elapsed_s": clock() - started}


def session(root):
    if not (root / "session.json").exists():
        raise RuntimeError(
            "No ready session. Start the editor and wait for its ready record"
        )
    state = read(root / "session.json")
    if not re.fullmatch("[0-9a-f]{32}", state["run"]):
        raise RuntimeError("Invalid run id")
    box = root / "Saved/Studio" / state["run"]
    if time.time() - (box / "heartbeat").stat().st_mtime > 10:
        raise RuntimeError("Stale controller. Check the editor before restarting")
    return box


def request(root, op, timeout=90, **kwargs):
    box = session(root)
    start = clock()
    token = uuid.uuid4().hex
    with lock(box / "client.lock"):
        if (box / "request.json").exists():
            raise RuntimeError(
                "Previous request still pending. Inspect or stop the session"
            )
        reply = box / "reply.json"
        reply.unlink(missing_ok=True)
        write(box / "request.json", dict(op=op, id=token, **kwargs))
        while not reply.exists():
            if clock() - start > timeout or not (root / "session.json").exists():
                raise RuntimeError(
                    "No reply. Check editor.log and inspect state before retrying"
                )
            time.sleep(0.05)
        data = read(reply)
        if not data.get("ok") or data.get("id") != token:
            raise RuntimeError("Editor rejected request. Inspect private editor.log")
        result = data["result"]
        if op == "capture":
            from PIL import Image, ImageStat

            path = box / (token + ".png")
            with Image.open(path) as im:
                if (
                    im.size
                    != {"inspect": (640, 360), "draft": (960, 540)}[kwargs["mode"]]
                    or max(ImageStat.Stat(im.convert("RGB")).stddev) < 1
                ):
                    raise RuntimeError("Blank or incorrectly sized frame")
            result.update(png=str(path), sha256=digest(path))
        return dict(result, elapsed_s=clock() - start)


def execute(args):
    if args.op == "simulate":
        from recovery import simulate

        return simulate(args)
    # A CLI edit and an entire comparison each own the session until restoration.
    if args.op in ("doctor", "status", "stop", "start"):
        return command(args)
    with lock(session(args.project.resolve()) / "experiment.lock"):
        return command(args)


def wait_for_shutdown(root, timeout=30):
    """The supervisor clears session.json before waiting for the editor to exit."""
    deadline = clock() + timeout
    while True:
        try:
            with lock(root / "session.lock"):
                if (root / "session.json").exists():
                    raise ValueError("Unexpected session record after shutdown")
                return
        except RuntimeError:
            if clock() >= deadline:
                raise RuntimeError(
                    "Supervisor still busy. Check it before backup"
                ) from None
            time.sleep(0.1)


def command(args):
    root, op = args.project.resolve(), args.op
    if op == "doctor":
        return discover()
    if op == "start":
        if args.cloud:
            raise ValueError(
                "Provisioning disabled. Qualify graphics and obtain an approved lease first"
            )
        for sig in (signal.SIGTERM, getattr(signal, "SIGHUP", None)):
            if sig is not None:
                signal.signal(sig, lambda *_: sys.exit(1))
        return supervise(
            root,
            number(args.idle_timeout, 1, 3600),
            number(args.max_seconds, 1, 7200),
            number(args.startup, 1, 1800),
            distance_fields=getattr(args, "distance_fields", False),
        )
    if op == "stop":
        session(root).joinpath("stop").touch()
        if getattr(args, "wait", False):
            wait_for_shutdown(root)
            return {"stop_requested": True, "lock_released": True}
        return {"stop_requested": True}
    if op == "status":
        session(root)
        return read(root / "session.json")
    if op == "checkpoint-sequence":
        from unreal_snapshot import _publish_stage

        if not re.fullmatch("Arc_[0-9a-f]{10}", args.sequence):
            raise ValueError("Choose a generated Arc sequence")
        # execute owns experiment.lock. Confirm the editor sees the saved
        # package, then hold the mailbox idle throughout the disk snapshot.
        state = request(root, "inspect")
        if f"/Game/{args.sequence}.{args.sequence}" not in state["assets"]:
            raise ValueError("Missing new sequence")
        box = session(root)
        with lock(box / "client.lock"):
            if (box / "request.json").exists() or (box / "stop").exists():
                raise RuntimeError("Editor busy or stopping")
            store = root.parent / "store"
            if store.is_symlink() or store.resolve().is_relative_to(root):
                raise ValueError("Expected separate worker store")
            result = _publish_stage(root, store, args.sequence)
            if session(root) != box or (box / "stop").exists():
                raise RuntimeError("Session changed during checkpoint")
            return result
    if op == "retake":
        if args.clip_start < 0:
            raise ValueError("Choose a nonnegative clip start")
        return request(root, op, changes=json.loads(args.changes),
                       clip_start=args.clip_start, degrees=number(args.degrees, -45, 45))
    if op == "sequence":
        first = getattr(args, "clip_start", None)
        if first is not None:
            if args.reading is not None or type(first) is not int or first < 0:
                raise ValueError("Choose one nonnegative clip start or a named reading")
            degrees = 0 if args.degrees is None else number(args.degrees, -45, 45)
            result = request(root, op, degrees=degrees, clip_start=first)
            if result.get("clip_start") != first:
                raise RuntimeError(
                    "Editor did not confirm the action offset. Check the supervisor version"
                )
            return result
        if args.reading and args.degrees not in (0, None):
            raise ValueError("Keep the camera locked for matched readings")
        return request(
            root, op, degrees=0 if args.reading else args.degrees, reading=args.reading
        )
    if op == "sample" and getattr(args, "focus", False):
        result = request(root, op, focus=True)
        if result.get("subdivisions") != 8:
            raise RuntimeError("Restart with a focus-capable supervisor")
        return result
    if op == "readback":
        return request(root, op, sequence=args.sequence)
    if op in ("inspect", "save", "import", "cast", "sample"):
        return request(root, op)
    if op == "render":
        from PIL import Image

        profile = getattr(args, "profile", "draft")
        bounds = getattr(args, "bounds", None)
        first, stop = render_range(profile, bounds)
        if profile == "exr":
            try:
                import OpenEXR
            except ImportError as exc:
                raise RuntimeError(
                    "Run the EXR profile with uv run --with OpenEXR==3.5.5"
                ) from exc
            import numpy as np
        result = request(
            root,
            "render",
            sequence=name(args.sequence),
            profile=profile,
            bounds=bounds,
            timeout=900,
        )
        folder = Path(result["directory"])
        ext = "exr" if profile == "exr" else "png"
        expected = [folder / f"shot_{i:04}.{ext}" for i in range(first, stop)]
        if sorted(folder.glob("shot_*." + ext)) != expected:
            raise RuntimeError("Incomplete shot. Inspect the render directory")
        result.update(profile=profile, fps=ARC_FPS, frames=stop - first)
        if profile == "exr":
            for index, path in enumerate(expected, first):
                with OpenEXR.File(str(path), separate_channels=True) as image:
                    header = image.header()
                    primaries = (0.64, 0.33, 0.30, 0.60, 0.15, 0.06, 0.3127, 0.329)
                    if (
                        int(header.get("unreal/sequenceFrameNumber", -1)) != index
                        or float(header.get("unreal/frameRate", 0)) != ARC_FPS
                        or "chromaticities" not in header
                        or not np.allclose(
                            header["chromaticities"], primaries, atol=1e-5
                        )
                    ):
                        raise RuntimeError("Unexpected EXR time or colour metadata")
                    for key in "RGB":
                        a = image.channels()[key].pixels
                        if (
                            a.dtype != np.float16
                            or a.shape != RENDER_SIZES[profile][::-1]
                            or not np.isfinite(a).all()
                        ):
                            raise RuntimeError("Expected finite half-float HD RGB")
            return dict(result, first=first, stop=stop)
        for path in expected:
            with Image.open(path) as frame:
                if frame.size != RENDER_SIZES[profile]:
                    raise RuntimeError("Rendered frame dimensions do not match profile")
        if shutil.which("ffmpeg"):
            clip = folder / "studio.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-nostdin",
                    "-framerate",
                    str(ARC_FPS),
                    "-start_number",
                    str(first),
                    "-i",
                    str(folder / "shot_%04d.png"),
                    "-c:v",
                    "libx264",
                    "-crf",
                    "16",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(clip),
                ],
                check=True,
            )
            result["video"] = str(clip)
        if bounds is not None:
            result.update(first=first, stop=stop)
        return result
    if op == "apply":
        scene = json.loads("".join(args.parts))
    elif op == "load":
        scene = read(args.file)
    elif op == "restore":
        scene = read(root / "checkpoints" / (name(args.label) + ".json"))
    else:
        scene = request(root, "inspect")["scene"]
        if op != "create":
            validate(scene)
        if op == "checkpoint":
            path = root / "checkpoints" / (name(args.label) + ".json")
            path.parent.mkdir(exist_ok=True)
            with path.open("x") as f:
                json.dump(scene, f, indent=2)
            return {"checkpoint": str(path)}
        if op == "capture":
            return request(
                root, op, scene=scene, camera=name(args.camera), mode=args.mode
            )
        if op == "create":
            if name(args.label) in scene:
                raise ValueError("Actor exists")
            scene[args.label] = json.loads(args.actor)
        if op == "set":
            actor = scene[name(args.label)]
            if args.property == "type" or args.property not in actor:
                raise ValueError("Choose an existing editable actor property")
            actor[args.property] = json.loads(args.value)
    return request(root, "apply", scene=validate(scene))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project", type=Path, default=DEFAULT, help="Private stage directory"
    )
    sub = parser.add_subparsers(dest="op", required=True)
    sim = sub.add_parser("simulate", help="Offline setup recovery with fake workers")
    actions = sim.add_subparsers(dest="action", required=True)
    for action in ("run", "resume", "status", "cancel"):
        operation = actions.add_parser(action)
        operation.add_argument("directory", type=Path)
        if action in ("run", "resume"):
            operation.add_argument("--once", action="store_true", help="One batch only")
        if action == "run":
            operation.add_argument("--recipe", type=Path, default=EXAMPLE / "shot-plan.json")
            operation.add_argument("--budget-micro-usd", type=int, required=True)
            operation.add_argument("--hold-micro-usd", type=int, required=True)
    sub.add_parser("sample", help="Sample the imported Beacon contact action").add_argument(
        "--focus", action="store_true", help="Sample the focus rig at 240 Hz"
    )
    sub.add_parser("cast", help="Import the example Beacon.fbx from the project")
    seq = sub.add_parser("sequence")
    source = seq.add_mutually_exclusive_group()
    source.add_argument("--reading", choices=["prompt", "pause"])
    source.add_argument(
        "--clip-start",
        type=int,
        help="First action frame at 30 fps, counting from zero",
    )
    seq.add_argument(
        "--degrees", type=float, help="Orbit from the saved Camera by up to 45 degrees"
    )
    sub.add_parser("apply").add_argument(
        "parts", nargs="+", help="Scene JSON, optionally split for transport"
    )
    retake = sub.add_parser("retake")
    retake.add_argument("changes")
    retake.add_argument("--clip-start", type=int, required=True)
    retake.add_argument("--degrees", type=float, required=True)
    sub.add_parser("checkpoint-sequence").add_argument("sequence")
    sub.add_parser("readback").add_argument("sequence")
    for op in ("doctor", "inspect", "save", "status", "import"):
        sub.add_parser(op)
    sub.add_parser("stop").add_argument(
        "--wait",
        action="store_true",
        help="Wait up to 30 seconds for the supervisor to release the project lock",
    )
    render = sub.add_parser(
        "render", help="Render a saved Arc through Movie Render Queue"
    )
    render.add_argument("sequence")
    render.add_argument("--profile", choices=RENDER_SIZES, default="draft")
    render.add_argument(
        "--bounds",
        type=int,
        nargs=2,
        metavar=("FIRST", "STOP"),
        help="HD or EXR frames, stop exclusive",
    )
    start = sub.add_parser("start", help="Run foreground editor supervisor")
    start.add_argument("--cloud", choices=["runpod", "modal", "aws", "azure", "gcp"])
    start.add_argument("--idle-timeout", type=int, default=600)
    start.add_argument("--max-seconds", type=int, default=1800)
    start.add_argument("--distance-fields", action="store_true")
    start.add_argument("--startup", type=int, default=600)
    sub.add_parser("load").add_argument(
        "file", type=Path, nargs="?", default=EXAMPLE / "stage.json"
    )
    for op in ("checkpoint", "restore", "create", "set"):
        p = sub.add_parser(op)
        p.add_argument("label")
        if op == "create":
            p.add_argument("actor", help="JSON actor as in stage.json")
        if op == "set":
            p.add_argument("property")
            p.add_argument("value", help="JSON value")
    capture = sub.add_parser("capture")
    capture.add_argument("--camera", default="Camera")
    capture.add_argument("--mode", choices=["inspect", "draft"], default="draft")
    try:
        args = parser.parse_args()
        if args.op == "start":
            storage_notice()
        try:
            result = execute(args)
        finally:
            if args.op == "start":
                storage_notice()
        print(json.dumps({"ok": True, **result}, allow_nan=False))
    except (
        RuntimeError,
        ValueError,
        OSError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as exc:
        message = (
            str(exc) if type(exc) in (RuntimeError, ValueError) else type(exc).__name__
        )
        if isinstance(exc, OSError) and exc.filename:
            message = f"{message}: {exc.filename}"
        print(json.dumps({"ok": False, "error": message}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
