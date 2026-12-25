"""Supervised one-lease benchmark for the frozen reference only."""

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
import time
import uuid
import zlib

from PIL import ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_pair as p
import warm_series as w

c = p.c
BASE = Path("projects/unreal-studio/u2/reference")
ROOT = Path("projects/unreal-studio/u9")


def start(volume):
    inputs = c.read(BASE / "inputs.json")
    identity = c.read(p.BASELINE)["render_id"]
    if (p.ref.shot_plan.identity(inputs) != identity
            or p.verify.verify(BASE)["render_id"] != identity):
        raise ValueError("Use the verified U2 edit")
    tiles = b"".join(p.pixels.tiles(p.pixels.load(BASE / "cold1" / f"{i:06}.png"))
                     for i in range(300))
    args = argparse.Namespace(
        op="start", gpu="4090", data_center=list(p.SITES), max_seconds=3600,
        idle_timeout=900, volume=volume, take=inputs["snapshot"], local_store=BASE / "store",
        allow_upload=True, authorize_spend=True, budget_usd=.914,
        project_budget_usd=8.45, max_hourly_usd=.89, reference=False,
        distance_fields=False, warm_tiles=tiles,
    )
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=False)
    entries = c.read(p.LEDGER)
    ready = c.start(args, entries)
    try:
        c.write(ROOT / "job.json", dict(name=ready["name"], inputs=inputs, ready=time.time()))
    except BaseException:
        c.close(entries[-1], entries)
        raise


def unpack(packet, token, index, arc, folder, base=BASE):
    header, data = packet.split(b"\n", 1)
    row = json.loads(header)
    label, start, story = w.shot(index)
    expected = dict(token=token, index=index, arc=arc, label=label, bounds=w.bounds(index))
    if (any(row[k] != v for k, v in expected.items()) or len(row["frames"]) != w.COUNT
            or not row["begin"] <= row["end"] <= row["packed"]):
        raise ValueError("Unexpected result")
    cursor = changed = 0
    worst = peak = 0
    hashes = []
    for j, (number, size, sha) in enumerate(row["frames"]):
        if number != start + j or type(size) is not int or size <= 0:
            raise ValueError("Invalid frame")
        dec = zlib.decompressobj()
        patch = dec.decompress(data[cursor:cursor + size], w.WIDTH * (w.SIZE + 1) + 1)
        if not dec.eof or dec.unused_data:
            raise ValueError("Invalid compressed frame")
        cursor += size
        original = p.pixels.load(base / "cold1" / f"{story+j:06}.png")
        frame = original.copy()
        changed += w.decode(frame, patch, sha)
        delta = ImageChops.difference(original, frame).histogram()[:768]
        peak = max(peak, max(i % 256 for i, count in enumerate(delta) if count))
        worst = max(worst, sum(i % 256 * count for i, count in enumerate(delta)) /
                    (1920 * 1080 * 3))
        if worst > .001 or peak > 128:
            raise ValueError(f"Outside U2 tolerance at {number} ({worst}, {peak})")
        path = folder / f"{j:02}.png"
        frame.save(path, compress_level=1)
        hashes.append(c.digest(path))
    if cursor != len(data):
        raise ValueError("Trailing or missing bytes")
    return dict(row, changed=changed, packet_bytes=len(packet), worst=worst,
                peak=peak, hashes=hashes)


def verify(folder, token, index, arc):
    receipt = c.read(folder / "receipt.json")
    if (receipt["token"] != token or receipt["index"] != index or receipt["arc"] != arc
            or receipt["hashes"] != [c.digest(folder / f"{j:02}.png") for j in range(30)]):
        raise ValueError("Published shot changed")
    return receipt


def run(job, entry, until):
    if (entry["status"] != "ready" or entry["take"] != job["inputs"]["snapshot"]
            or p.ref.shot_plan.identity(job["inputs"]) != c.read(p.BASELINE)["render_id"]):
        raise ValueError("Lease or edit changed")
    pid = None
    for index in range(until):
        p.guard(ROOT, entry)
        arc = job["inputs"]["arcs"][w.shot(index)[0]]
        if not re.fullmatch("Arc_[a-f0-9]{10}", arc):
            raise ValueError("Invalid arc")
        folder = ROOT / f"{index:02}"
        claim = folder.with_suffix(".json")
        if not claim.exists():
            if folder.exists():
                raise ValueError("Missing attempt")
            if time.time() >= entry["expires"] - 510:
                raise TimeoutError("Allow for request and cleanup")
            token = uuid.uuid4().hex
            c.write(claim, dict(token=token, started=time.time(), name=job["name"]))
            script = f"""set -Ce
cd /home/ue4
test ! -e {token}.patch.log
nohup bash -c 'python3 /opt/toolkit/tools/warm_series.py {token} {index} {arc}; echo $? > {token}.patch.exit' > {token}.patch.log 2>&1 </dev/null &"""
            c.remote(entry, c.USER + ["bash", "-c", script])
        attempt = c.read(claim)
        token = attempt["token"]
        if attempt["name"] != job["name"] or not re.fullmatch("[a-f0-9]{32}", token):
            raise ValueError("Invalid attempt")
        if folder.exists():
            record = verify(folder, token, index, arc)
        else:
            packet = p.result(ROOT, entry, token, "patch")
            received = time.time()
            with tempfile.TemporaryDirectory(dir=ROOT) as temp:
                stage = Path(temp) / "publish"
                stage.mkdir()
                record = unpack(packet, token, index, arc, stage)
                if pid is not None and record["pid"] != pid:
                    raise RuntimeError("Editor restarted")
                record.update(received=received, accepted=time.time(), started=attempt["started"])
                c.write(stage / "receipt.json", record)
                stage.rename(folder)
            print(index + 1, round(record["accepted"] - record["started"], 2),
                  record["packet_bytes"], record["after"], flush=True)
        if pid is not None and record["pid"] != pid:
            raise RuntimeError("Editor restarted")
        pid = record["pid"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    boot = sub.add_parser("start")
    boot.add_argument("--volume", required=True)
    boot.add_argument("--authorize-spend", action="store_true", required=True)
    boot.add_argument("--allow-upload", action="store_true", required=True)
    sub.add_parser("run").add_argument("until", type=int, choices=(10, 30, 60))
    sub.add_parser("stop")
    p.install_handlers()
    with c.lock(c.HOME / "pod.lock"):
        args = parser.parse_args()
        if args.action == "start":
            return start(args.volume)
        job = c.read(ROOT / "job.json")
        entries = c.read(p.LEDGER)
        entry, = [e for e in entries if e["name"] == job["name"] and e.get("warm_series")]
        if entry["status"] == "terminated":
            if args.action == "stop":
                return
            raise RuntimeError("Lease already closed")
        if args.action == "stop":
            return c.close(entry, entries)
        if c.check(entry) != "RUNNING":
            raise RuntimeError("Expected running worker")
        run(job, entry, args.until)


if __name__ == "__main__":
    main()
