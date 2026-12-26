"""Stage the frozen U2 fixture on a supervised second RunPod host after pilot review."""

import argparse
import base64
import json
from pathlib import Path
import tempfile
import zipfile

import reference_client as client
import verify_reference as verifier

cloud = client.cloud
BASELINE = (
    cloud.ROOT / "docs/projects/unreal-rendering/benchmarks/results/runpod-u2.json"
)


def package(folder, target, region):
    baseline = cloud.read(BASELINE)
    if not region or region == baseline["region"]:
        raise ValueError("Require a different data centre")
    if verifier.verify(folder)["render_id"] != baseline["render_id"]:
        raise ValueError("Not the frozen U2 reference")
    inputs = cloud.read(folder / "inputs.json")
    if verifier.ref.shot_plan.identity(inputs) != baseline["render_id"]:
        raise ValueError("Reference changed during verification")
    with zipfile.ZipFile(target, "x") as archive:
        archive.writestr("take.json", json.dumps({"snapshot": inputs["snapshot"]}))
        archive.writestr("arcs.json", json.dumps(inputs["arcs"]))
        archive.write(Path(__file__).with_name("qualify.py"), "qualify.py")
    return cloud.add_take(target, folder / "store", inputs["snapshot"])


def stage(entry, folder):
    with tempfile.TemporaryDirectory() as work:
        target = Path(work) / "fixture.zip"
        digest = package(folder, target, entry["region"])
        data = target.read_bytes()
    client.shell(
        entry,
        """set -eC
test "$(cat prepare.exit)" = 0
test ! -e repeat.log
test ! -e pilot
test ! -e drills.log
touch reference-active
mkdir frozen
: > frozen/payload.zip""",
    )
    for pos in range(0, len(data), 2700):
        chunk = base64.b64encode(data[pos : pos + 2700]).decode("ascii")
        client.shell(entry, f"printf %s '{chunk}' | base64 -d >> frozen/payload.zip")
    client.shell(
        entry,
        f"""set -eC
echo '{digest}  frozen/payload.zip' | sha256sum -c -
python3 -m zipfile -e frozen/payload.zip frozen
mv frozen/private-take frozen/store
cp reference/chart.json reference/pilot.mp4 frozen/
mv reference pilot
mv frozen reference
touch reference-active
export PYTHONPATH=/opt/toolkit/examples/unreal-studio
nohup bash -c 'reference-env/bin/python -u reference/qualify.py; echo $? > drills.exit' > drills.log 2>&1 </dev/null &""",
    )
    return {"package_sha256": digest, "bytes": len(data)}


def compare(first, second):
    a, b = (verifier.verify(path) for path in (first, second))
    if (
        a["render_id"] != b["render_id"]
        or b["render_id"] != cloud.read(BASELINE)["render_id"]
    ):
        raise ValueError("Unmatched render identities")
    errors = verifier.ref.match(first / "cold1", second / "cold1")
    return dict(
        render_id=b["render_id"],
        seams=verifier.errors_at_cuts(errors),
        worst_mae=max(x for x, _ in errors),
        peak=max(y for _, y in errors),
        frames=len(errors),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    stage_args = sub.add_parser("drills")
    stage_args.add_argument("lease")
    stage_args.add_argument("--allow-upload", action="store_true", required=True)
    sub.add_parser("compare").add_argument("candidate", type=Path)
    args = parser.parse_args()
    if args.action == "compare":
        result = compare(args.baseline, args.candidate)
    else:
        with cloud.lock(cloud.HOME / "pod.lock"):
            result = stage(client.worker(args.lease), args.baseline)
    print(json.dumps(result))
