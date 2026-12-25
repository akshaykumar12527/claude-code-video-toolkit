"""Cooperative controller. Only the scheduler writes SQLite and publishes frames."""

from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from uuid import uuid4

import blender_render
from blender_batch import request, worker_session
from blender_session import Local, lock
from blender_state import StaleLease
from blender_storage import Outputs, verify_tree


def failure(exc):
    if isinstance(exc, TimeoutError):
        return "TIMEOUT"
    if isinstance(exc, MemoryError) or "out of memory" in str(exc).lower():
        return "OOM"
    if isinstance(exc, (ValueError, SyntaxError)):
        return "INVALID_OUTPUT"
    if isinstance(exc, OSError) and not isinstance(exc, BrokenPipeError):
        return "TRANSFER"
    return "WORKER_LOST"


def metrics(result):
    fields = ("latency_s", "render_s", "cpu_s", "evaluation_s", "overhead_s", "peak_mib", "estimated_usd")
    return {k: result[k] for k in fields if k in result and type(result[k]) in (int, float)}


def dispatch(db, job, outputs, workers, *, reference=False, persistent=True):
    """Run independent, bounded worker calls. Never renew a lost lease or publish stale data."""
    doc = job.to_dict()
    key = doc["id"]
    opts = doc["execution"]
    if not 1 <= len(workers) <= opts["max_workers"]:
        raise ValueError("Invalid worker count")
    outputs.inspect(db)
    pending = {}
    waiting = {uuid4().hex: (worker, []) for worker in workers}
    interval = min(0.5, opts["lease_seconds"] / 4)
    with ThreadPoolExecutor(max_workers=len(workers)) as pool:
        while db.row(key)["state"] in ("QUEUED", "RENDERING"):
            for owner, (worker, queue) in list(waiting.items()):
                if not queue:
                    queue.extend(db.claim(key, owner))
                if not queue:
                    continue
                lease = queue.pop(0)
                msg = request(job, lease.frame, local_reference=reference, persistent=persistent)
                future = pool.submit(worker.render, msg)
                pending[future] = (owner, worker, lease, queue)
                del waiting[owner]
            if not pending:
                if db.row(key)["state"] == "RENDERING":
                    time.sleep(interval)  # previous controller's leases must expire
                continue
            done, _ = wait(pending, timeout=interval, return_when=FIRST_COMPLETED)
            for future in done:
                owner, worker, lease, queue = pending.pop(future)
                try:
                    result = future.result()
                    if result["frame"] != lease.frame:
                        raise ValueError("Frame number mismatch")
                    outputs.publish(db, lease, Path(result["path"]), metrics(result))
                except StaleLease:
                    queue.clear()
                except Exception as exc:
                    code = failure(exc)
                    try:
                        db.finish(lease, error=code)
                    except StaleLease:
                        queue.clear()
                    if code in ("WORKER_LOST", "TIMEOUT", "OOM"):
                        # Release unstarted work without consuming a frame retry.
                        db.release(queue)
                        if not pending and not waiting:
                            raise RuntimeError("No healthy workers remain. Resume the job.") from None
                        continue
                waiting[owner] = worker, queue
            for _, _, lease, queue in pending.values():
                try:
                    db.renew([lease, *queue])
                except StaleLease:
                    queue.clear()
            for _, queue in waiting.values():
                if queue:
                    try:
                        db.renew(queue)
                    except StaleLease:
                        queue.clear()
    return db.status(key)


def film_sources(picture, frames, total, hold, *, lengths=None):
    """Validate every requested pose before repeating it within its own shot."""
    if type(hold) is not int or hold not in (1, 2, 3):
        raise ValueError("Hold must be 1, 2 or 3")
    if picture["alpha"] or total != picture["shots"][-1]["frames"][1]:
        raise ValueError("Film requires an opaque complete timeline")
    if lengths is not None:
        if hold != 1 or not isinstance(lengths, list) or len(lengths) != len(frames):
            raise ValueError("Provide one explicit hold length per pose instead of a fixed hold")
        if any(type(n) is not int or n < 1 for n in lengths) or sum(lengths) != total:
            raise ValueError("Hold lengths must be positive integers covering the full timeline")
    sources = []
    index = 0
    for shot in picture["shots"]:
        start, end = shot["frames"]
        if shot.get("built_only"):
            raise ValueError("Film requires an opaque complete timeline")
        pose = start
        while pose <= end:
            if lengths is None:
                count = min(hold, end - pose + 1)
            else:
                if index >= len(frames) or frames[index] != pose:
                    raise ValueError("Hold lengths do not match the requested pose numbers")
                count = lengths[index]
                if count > end - pose + 1:
                    raise ValueError("A hold cannot cross a shot boundary")
                index += 1
            sources.extend([pose] * count)
            pose += count
    if list(dict.fromkeys(sources)) != frames:
        raise ValueError("Film requires an opaque complete timeline at the requested hold")
    return sources


def assemble(db, job, root, *, clips=False, store=None, hold=1, lengths=None):
    """Only assemble complete shots. A silent or sparse test must not replace a full film."""
    outputs = Outputs(store if store is not None else root, job)
    doc = job.to_dict()
    checks = json.loads((root / "checks.json").read_text())
    picture = doc["picture"]
    if (
        checks["fps"] != picture["fps"]
        or checks["resolution"] != picture["resolution"]
        or checks["alpha"] != picture["alpha"]
        or picture["scale"] != 100
        or [(s["id"], s["frames"]) for s in checks["shots"]]
        != [(s["id"], s["frames"]) for s in picture["shots"]]
    ):
        raise ValueError("Assembly metadata mismatch")
    if clips:
        if hold != 1 or lengths is not None:
            raise ValueError("Held poses require film assembly")
        selected = set(doc["frames"])
        wanted = []
        for shot in picture["shots"]:
            a, b = shot["frames"]
            span = range(a, b + 1)
            if selected.intersection(span):
                if not selected.issuperset(span):
                    raise ValueError("Clips require whole shots")
                wanted.append(shot["id"])
    else:
        sources = film_sources(picture, doc["frames"], checks["frames"], hold, lengths=lengths)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        rows = outputs.sequence(db, stage / "frames")
        for name in ("events.json", "still_points.json"):
            shutil.copyfile(root / name, stage / name)
        if clips:
            made = blender_render.encode_clips(stage, checks, wanted, False, True, doc["id"], True)
            blender_render.merge_clips(stage / "clips" / "clips.json", made, doc["id"], True)
            target = root / ("clips-" + uuid4().hex[:8])
            (stage / "clips").rename(target)
        else:
            import sound

            heard = json.loads((stage / "events.json").read_text())
            paths = {row["number"]: stage / "frames" / row["shot"] / f"f_{row['number']:04d}.png"
                     for row in rows}
            for number, source in enumerate(sources, 1):
                os.link(paths[source], stage / f"f_{number:04d}.png")
            silent = stage / "silent.mp4"
            blender_render.ffmpeg(
                "-framerate",
                picture["fps"],
                "-start_number",
                1,
                "-i",
                stage / "f_%04d.png",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                16,
                silent,
            )
            final = silent
            if heard["events"] or heard["score"]:
                sound.render(stage / "events.json", stage / "sound.wav")
                final = stage / "film.mp4"
                blender_render.ffmpeg(
                    "-i",
                    silent,
                    "-i",
                    stage / "sound.wav",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-shortest",
                    final,
                )
            frames = subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-count_frames",
                    "-show_entries",
                    "stream=nb_read_frames",
                    "-of",
                    "csv=p=0",
                    final,
                ]
            )
            if int(frames) != len(sources):
                raise ValueError("Encoded frame count mismatch")
            stem = "film" if hold == 1 else f"film-hold-{hold}"
            if lengths is not None:
                stem = "film-variable"
            target = root / (f"{stem}.mp4" if store is None else f"{stem}-{uuid4().hex}.mp4")
            os.replace(final, target)
    return target


def report(db, key):
    status = db.status(key)
    valid = status["counts"].get("COMPLETED", 0)
    elapsed = status["elapsed_s"]
    workers = [dict(w) for w in db.db.execute("SELECT * FROM workers WHERE job=?", (key,))]
    posted = (
        sum(w["billed"] for w in workers) / 1e6
        if workers and all(w["billed"] is not None for w in workers)
        else None
    )
    status.update(
        valid=valid,
        frames_per_minute=60 * valid / elapsed if elapsed else None,
        eta_s=status["outstanding"] * elapsed / valid if valid else None,
        budget_usd=db.load(key).to_dict()["execution"]["budget_usd"],
        reserved_usd=sum(w["reserved"] for w in workers) / 1e6,
        posted_usd=posted,
        posted_per_frame_usd=posted / valid if valid and posted is not None else None,
        workers=[{k: w[k] for k in ("provider", "gpu", "state", "seen", "deadline")} for w in workers],
    )
    from blender_reporting import enrich

    enrich(db, key, status, workers)
    return status


def reference_run(job, root, db):
    """One bounded CPU reference, isolated from GPU results. Never creates a cloud worker."""
    key = db.submit(job)
    doc = job.to_dict()
    verify_tree(root, doc["inputs"]["files"])
    outputs = Outputs(root, job)
    with lock(root / "reference.lock"):
        outputs.inspect(db)
        if db.row(key)["state"] in ("QUEUED", "RENDERING"):
            remaining = db.cutoff(key) - db.clock()
            if remaining <= 0:
                with db.transaction():
                    if db.row(key)["state"] in ("QUEUED", "RENDERING"):
                        db._stop(key, "FAILED")
                return report(db, key)
            deadline = time.monotonic() + remaining
            with worker_session(job, root, root, Local(), deadline, reference=True) as worker:
                dispatch(db, job, outputs, [worker], reference=True)
        if db.row(key)["state"] == "FINALISING" and not outputs.inspect(db):
            db.complete(key)
    return report(db, key)
