"""Supervised two-site test of the frozen Unreal reference, with a private local journal."""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import signal
import sqlite3
import sys
import tempfile
import time
import uuid
import zlib

import unreal_cloud as c

sys.path.insert(0, str(c.EXAMPLE))
import pair_pixels as pixels
import reference as ref
import reference_client as client
import verify_reference as verify
from qualification_client import BASELINE

LEDGER = c.HOME / "pod-receipts.json"
SITES = ("EUR-IS-1", "EUR-IS-2")
RATE = 0.89
LIMIT = 4.50
HOLD = RATE + c.STORAGE


def members(entries, key):
    return [
        e
        for e in entries
        if e.get("pair") == key
        and e["status"] != "terminated"
        and not c.provider.rejected(e)
    ]


@c.provider.defer_shutdown()
def cleanup(entries, key):
    failed = []
    for e in members(entries, key):
        try:
            if not e.get("id"):
                c.recover(e, entries)
            c.close(e, entries)
        except Exception:
            failed.append(e["name"])
    if failed:
        raise RuntimeError("Unresolved workers: " + ",".join(failed))


def admission(entries):
    spent = sum(max(e["reserved_usd"], e.get("billed_usd") or 0) for e in entries)
    if spent + 2 * HOLD > LIMIT:
        raise ValueError("Insufficient budget for both workers")
    return spent


def start(root, base, volume):
    inputs = c.read(base / "inputs.json")
    identity = c.read(BASELINE)["render_id"]
    if (
        ref.shot_plan.identity(inputs) != identity
        or verify.verify(base)["render_id"] != identity
    ):
        raise ValueError("Use the verified U2 edit")
    entries = c.read(LEDGER)
    admission(entries)
    plans = []
    for site in SITES:
        args = argparse.Namespace(
            op="start",
            gpu="4090",
            data_center=[site],
            max_seconds=3600,
            idle_timeout=900,
            volume=volume,
            take=inputs["snapshot"],
            local_store=base / "store",
            allow_upload=True,
            authorize_spend=True,
            budget_usd=0.92,
            project_budget_usd=LIMIT,
            max_hourly_usd=RATE,
            reference=False,
            distance_fields=False,
        )
        c.provider.reserve(args, c.quote(args), admission(entries), storage=c.STORAGE)
        plans.append(args)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    key = uuid.uuid4().hex
    c.write(
        root / "job.json",
        dict(pair=key, inputs=inputs, base=str(base.resolve()), started=time.time()),
    )
    with closing(sqlite3.connect(root / "attempts.db")) as db:
        db.execute(
            "CREATE TABLE attempts(run,label,token PRIMARY KEY,worker,started,expires,state,receipt)"
        )
    try:
        with c.provider.allocation_lock():
            pair = []
            for args in plans:
                if (root / "cancel").exists():
                    raise InterruptedError("Cancelled during admission")
                pair.append(c.allocate(args, entries, pair=key))
            if pair[0][0]["bundle_sha256"] != pair[1][0]["bundle_sha256"]:
                raise RuntimeError("Worker payload changed during allocation")
        with ThreadPoolExecutor(2) as pool:
            try:
                jobs = {
                    pool.submit(c.boot, e, data, cancel=root / "cancel"): e
                    for e, data in pair
                }
                for future in as_completed(jobs):
                    e = jobs[future]
                    timings = future.result()
                    if c.check(e) != "RUNNING":
                        raise RuntimeError("Worker unavailable")
                    e.update(status="ready", **timings)
                    c.write(LEDGER, entries)
            except BaseException:
                (root / "cancel").touch()
                raise
        for e, _ in pair:
            hardware = client.shell(
                e,
                "nvidia-smi --query-gpu=name,driver_version,memory.total,power.limit --format=csv,noheader",
            )
            if (
                "RTX 4090" not in hardware
                or int(hardware.split(",")[2].split()[0]) < 23000
            ):
                raise RuntimeError("Unexpected GPU")
            e["hardware"] = hardware
        c.write(LEDGER, entries)
        c.write(
            root / "ready.json",
            dict(ready=time.time(), sites=[e["region"] for e, _ in pair]),
        )
        return status(root)
    except BaseException:
        cleanup(entries, key)
        raise


def status(root):
    job = c.read(root / "job.json")
    entries = [e for e in c.read(LEDGER) if e.get("pair") == job["pair"]]
    with closing(sqlite3.connect(root / "attempts.db")) as db:
        rows = db.execute(
            "SELECT run,label,state,count(*) FROM attempts GROUP BY run,label,state"
        ).fetchall()
    runs = {}
    for run, label, state, count in rows:
        result = runs.setdefault(run, dict(selected_frames=0, lost=0))
        if state == "accepted":
            result["selected_frames"] += len(list(pixels.selection(label)))
        elif state == "lost":
            result["lost"] += count
    for run, result in runs.items():
        delivery = root / run / "delivery/report.json"
        if delivery.is_file():
            report = c.read(delivery)
            result.update(
                delivered=True,
                elapsed_s=report["elapsed_s"],
                frames_per_minute=18000 / report["elapsed_s"],
            )
        else:
            result.update(delivered=False)
    return dict(
        provider="RunPod Secure",
        runs=runs,
        cancel_requested=(root / "cancel").exists(),
        workers=[
            dict(
                region=e.get("region"),
                state=e["status"],
                deadline=e["deadline"],
                ready_s=e.get("ready_s"),
                hardware=e.get("hardware"),
            )
            for e in entries
        ],
        estimated_usd=sum(
            e.get(
                "estimated_usd",
                (time.time() - e["started"]) * (e["rate"] + c.STORAGE) / 3600,
            )
            for e in entries
            if not c.provider.rejected(e)
        ),
        committed_ceiling_usd=sum(e["reserved_usd"] for e in entries),
        attempts=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    sub = parser.add_subparsers(dest="op", required=True)
    sub.add_parser("plan")
    launch = sub.add_parser("start")
    launch.add_argument("--volume", required=True)
    launch.add_argument("--base", type=Path, required=True)
    launch.add_argument("--authorize-spend", action="store_true", required=True)
    launch.add_argument("--allow-upload", action="store_true", required=True)
    for op in ("status", "audit", "stop", "cancel"):
        sub.add_parser(op)
    render = sub.add_parser("resume")
    render.add_argument(
        "run", choices=("cold", "warm", "serial", "recovery", "cancel-test")
    )
    args = parser.parse_args()
    root = args.root.resolve()
    if args.op == "plan":
        return dict(
            sites=SITES,
            gpu_rate_ceiling=RATE,
            lease_s=3600,
            hold_usd=2 * HOLD,
            project_compute_limit=LIMIT,
            bounds=pixels.BOUNDS,
        )
    if args.op == "status":
        return status(root)
    if args.op == "cancel":
        (root / "cancel").touch()
        return dict(cancel_requested=True)
    with c.lock(c.HOME / "pod.lock"):
        if args.op == "start":
            return start(root, args.base, args.volume)
        entries = c.read(LEDGER)
        job = c.read(root / "job.json")
        key = job["pair"]
        if not re.fullmatch("[a-f0-9]{32}", key):
            raise ValueError("Bad pair ID")
        if args.op == "audit":
            return dict(local=status(root), live=c.provider.pods())
        if args.op == "stop":
            cleanup(entries, key)
            return status(root)
        try:
            return run_edit(root, job, entries, args.run)
        finally:
            if (root / "cancel").exists():
                cleanup(entries, key)


def guard(root, entry):
    if (root / "cancel").exists():
        raise InterruptedError("Cancellation requested. Stop the pair")
    if time.time() > entry["expires"] - 150:
        raise TimeoutError("Reserve time for cleanup")


def read_remote(root, entry, command):
    guard(root, entry)
    return client.checked_read(entry, lambda: client.shell(entry, command))


def launch(root, e, token, label, operation, value):
    guard(root, e)
    if (
        not re.fullmatch("[a-f0-9]{32}", token)
        or label not in pixels.BOUNDS
        or operation not in ("render", "patch")
    ):
        raise ValueError("Invalid dispatch")
    if not re.fullmatch("[A-Za-z0-9_+/=]+", value) or len(value) > 38000:
        raise ValueError("Invalid or oversized argument")
    script = f"""set -Ce
cd /home/ue4
test ! -e {token}.{operation}.log
nohup bash -c 'python3 /opt/toolkit/tools/pair_pixels.py {token} {label} {operation} "$1"; echo $? > {token}.{operation}.exit' - "$(printf %s "$@")" > {token}.{operation}.log 2>&1 </dev/null &"""
    c.remote(e, c.USER + ["bash", "-c", script, "-", *re.findall(".{1,3700}", value)])


def result(root, e, token, operation):
    suffix = "json" if operation == "render" else "bin"
    name = token + "." + suffix
    flag = token + "." + operation + ".exit"
    until = time.monotonic() + 360
    while True:
        state = read_remote(root, e, f"if test -s {flag}; then cat {flag}; fi")
        if state == "0":
            break
        if state or time.monotonic() > until:
            raise RuntimeError("Inspect private attempt log before resuming")
        time.sleep(2)
    size, sha, *_ = read_remote(
        root, e, f"stat -c %s {name} && sha256sum {name}"
    ).split()
    if not 0 < int(size) <= 64 * 1024**2:
        raise ValueError("Unexpected patch size. Use full transfer for uncached scenes")
    data = bytearray()
    for i in range((int(size) + 479999) // 480000):
        part = read_remote(
            root,
            e,
            f"set -o pipefail; dd if={name} bs=480000 count=1 skip={i} status=none | base64 -w0",
        )
        data.extend(base64.b64decode(part, validate=True))
    if len(data) != int(size) or hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("Transfer mismatch")
    return bytes(data)


def collect(root, base, e, label, arc, token, folder):
    raw = result(root, e, token, "render")
    record = json.loads(raw)
    if (record["token"], record["arc"], record["label"]) != (token, arc, label):
        raise ValueError("Stale receipt")
    frames = record.pop("frames")
    record.pop("directory")
    mask = pixels.changes(label, base, frames)
    launch(
        root, e, token, label, "patch", base64.b64encode(zlib.compress(mask)).decode()
    )
    data = result(root, e, token, "patch")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        dest = Path(temp) / "frames"
        dest.mkdir()
        pixels.reconstruct(label, base, dest, frames, mask, data)
        record.update(
            bytes=len(raw) + len(data),
            tiles=sum(mask),
            received=time.time(),
            digests={path.name: c.digest(path) for path in dest.glob("*.png")},
        )
        c.write(dest / "receipt.json", record)
        guard(root, e)
        dest.rename(folder / token)
    return record


def validate(folder, label, token, arc):
    dest = folder / token
    record = c.read(dest / "receipt.json")
    if (record["token"], record["arc"], record["label"]) != (token, arc, label):
        raise ValueError("Conflicting publication")
    for i, _ in pixels.selection(label):
        path = dest / f"shot_{i:04}.png"
        if path.is_symlink() or c.digest(path) != record["digests"][path.name]:
            raise ValueError("Accepted frame changed")
    return record


def accept(db, folder, label, token, arc):
    record = validate(folder, label, token, arc)
    with db:
        if (
            db.execute(
                "UPDATE attempts SET state='accepted',receipt=? WHERE token=? AND state='leased' AND expires>?",
                (json.dumps(record), token, time.time()),
            ).rowcount
            != 1
        ):
            raise ValueError("Late completion")
    return record


def recover(db, folder, run, arcs):
    done = {}
    for label, token, state, expires, receipt in db.execute(
        "SELECT label,token,state,expires,receipt FROM attempts WHERE run=? ORDER BY started",
        (run,),
    ).fetchall():
        if state == "accepted":
            record = validate(folder, label, token, arcs[label])
            if record != json.loads(receipt):
                raise ValueError("Changed receipt")
            done[label] = record
        elif state == "leased":
            if time.time() >= expires:
                with db:
                    db.execute(
                        "UPDATE attempts SET state='lost' WHERE token=?", (token,)
                    )
            elif (folder / token).exists():
                done[label] = accept(db, folder, label, token, arcs[label])
            else:
                raise RuntimeError("Attempt still leased. Wait for expiry before retry")
    return done


def claim(db, run, label, e):
    states = [
        row[0]
        for row in db.execute(
            "SELECT state FROM attempts WHERE run=? AND label=?", (run, label)
        )
    ]
    if len(states) >= 2:
        raise RuntimeError("Retry limit reached")
    if any(state != "lost" for state in states):
        raise RuntimeError("Assignment is not retryable")
    token = uuid.uuid4().hex
    with db:
        db.execute(
            "INSERT INTO attempts VALUES(?,?,?,?,?,?,?,NULL)",
            (
                run,
                label,
                token,
                e["name"],
                time.time(),
                min(time.time() + 600, e["expires"] - 120),
                "leased",
            ),
        )
    return token


def batch(db, root, folder, base, run, arcs, assignments):
    work = []
    for label, e in assignments:
        if c.check(e) != "RUNNING":
            raise RuntimeError("Worker unavailable")
        work.append((label, e, claim(db, run, label, e)))

    def deliver(label, e, token):
        launch(root, e, token, label, "render", arcs[label])
        collect(root, base, e, label, arcs[label], token, folder)

    # A failed sibling cannot consume a successfully returned setup's lease.
    errors = []
    with ThreadPoolExecutor(2) as pool:
        calls = {pool.submit(deliver, *assignment): assignment for assignment in work}
        for call in as_completed(calls):
            label, _, token = calls[call]
            try:
                call.result()
                accept(db, folder, label, token, arcs[label])
                print(
                    json.dumps(dict(accepted=label, run=run)),
                    file=sys.stderr,
                    flush=True,
                )
            except Exception as exc:
                errors.append(exc)
    if errors:
        raise errors[0]


def interrupt_assignment(db, root, run, label, e, arc, entries):
    token = claim(db, run, label, e)
    launch(root, e, token, label, "render", arc)
    # Only tear down the intended worker after the editor has an outstanding request.
    result = read_remote(
        root,
        e,
        "for i in {1..20}; do if compgen -G 'film/Saved/Studio/*/request.json' >/dev/null; then echo pending; break; fi; sleep .2; done",
    )
    if result != "pending":
        raise RuntimeError("Missed interruption window")
    if run == "recovery":
        c.close(e, entries)
        state = "lost"
    else:
        c.remote(e, c.USER + c.STUDIO + ["stop"])
        state = "cancelled"
    with db:
        db.execute("UPDATE attempts SET state=? WHERE token=?", (state, token))
    return dict(run=run, state=state, label=label)


def finish(folder, base, done, start):
    renders = {}
    for label, r in done.items():
        first, stop = pixels.BOUNDS[label]
        renders[label] = dict(
            directory=str(folder / r["token"]),
            first=first,
            stop=stop,
            frames=stop - first,
            fps=30,
            profile="hd",
        )
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp) / "delivery"
        stage.mkdir()
        edit = stage / "edit"
        digest = ref.mapped(edit, renders)
        movie = stage / "movie.mp4"
        cues = ref.encode(edit, movie)
        picture = verify.picture_cuts(movie)
        errors = ref.match(base, edit)
        a, b = done["wide"], done["next"]
        report = dict(
            elapsed_s=time.time() - start,
            edit=digest,
            cues=cues,
            picture=picture,
            seams=verify.errors_at_cuts(errors),
            worst_mean=max(x for x, _ in errors),
            peak=max(y for _, y in errors),
            overlap_s=max(0, min(a["end"], b["end"]) - max(a["start"], b["start"])),
            setups={
                k: {
                    field: v[field]
                    for field in (
                        "queue_s",
                        "start",
                        "end",
                        "bytes",
                        "tiles",
                        "received",
                    )
                }
                for k, v in done.items()
            },
        )
        c.write(stage / "report.json", report)
        stage.rename(folder / "delivery")
    return report


def run_edit(root, job, entries, run):
    inputs = job["inputs"]
    if ref.shot_plan.identity(inputs) != c.read(BASELINE)["render_id"]:
        raise ValueError("Wrong render identity")
    arcs = inputs["arcs"]
    base = Path(job["base"]) / "cold1"
    folder = root / run
    folder.mkdir(exist_ok=True)
    if not (folder / "start.json").exists():
        c.write(folder / "start.json", dict(start=time.time()))
    start = c.read(folder / "start.json")["start"]
    fleet = members(entries, job["pair"])
    if run in ("cold", "warm") and len(fleet) != 2:
        raise RuntimeError("Two live workers required")
    if not fleet or any(
        e["status"] != "ready" or e["take"] != inputs["snapshot"] for e in fleet
    ):
        raise RuntimeError("Expected live matching pair")
    for e in fleet:
        guard(root, e)
    with closing(sqlite3.connect(root / "attempts.db")) as db:
        done = recover(db, folder, run, arcs)
        if (folder / "delivery").exists():
            report = c.read(folder / "delivery/report.json")
            ref.edit.verify(folder / "delivery/edit", report["edit"])
            return report
        if run == "cancel-test":
            return interrupt_assignment(
                db, root, run, "wide", fleet[0], arcs["wide"], entries
            )
        if run == "recovery":
            if not done:
                batch(db, root, folder, base, run, arcs, [("wide", fleet[0])])
                done = recover(db, folder, run, arcs)
            if len(fleet) == 2 and "next" not in done:
                return interrupt_assignment(
                    db, root, run, "next", fleet[1], arcs["next"], entries
                )
        width = 1 if run == "serial" else len(fleet)
        remaining = [k for k in ("wide", "next", "detail") if k not in done]
        while remaining:
            batch(
                db, root, folder, base, run, arcs, list(zip(remaining[:width], fleet))
            )
            remaining = remaining[width:]
        return finish(folder, base, recover(db, folder, run, arcs), start)


def install_handlers():
    def interrupt(*_):
        raise KeyboardInterrupt

    for sig in (signal.SIGTERM, getattr(signal, "SIGHUP", signal.SIGTERM)):
        signal.signal(sig, interrupt)


if __name__ == "__main__":
    install_handlers()
    print(json.dumps(main()))
