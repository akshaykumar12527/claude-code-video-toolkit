"""Local controller for Blender batch preparation and offline planning."""

from contextlib import contextmanager
import json
import math
from types import SimpleNamespace
from pathlib import Path
import time

from blender_job import RenderJob, _unique
from blender_provider import inventory, plan, providers
from blender_session import Local, Worker, digest, write


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)


def _inspect(scene, out, config):
    from blender_storage import manifest

    baked = config["independence"] == "baked"
    worker = Worker(Local(), scene, out, time.monotonic() + 120)
    try:
        info = worker.start()
        report = worker.exchange({"mode": "package", "baked": baked})
    finally:
        worker.close()
    return info, report, manifest(scene, report)


def package(scene, out, config):
    """Relocate a trusted, already authored Cycles scene without editing its contents."""
    import shutil
    from blender_storage import asset_path

    scene, out = Path(scene).absolute(), Path(out).resolve()
    if scene.is_symlink() or scene.suffix != ".blend":
        raise ValueError("Expected a regular .blend file")
    scene = scene.resolve(strict=True)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    info, report, files = _inspect(scene, out, config)
    for name in files:
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with asset_path(scene.parent, name).open("rb") as source, dest.open("xb") as target:
            shutil.copyfileobj(source, target)
    checks = {k: report[k] for k in ("engine", "fps", "resolution", "alpha", "frames")}
    shots = config.get("shots", [{"id": "scene", "camera": report["camera"], "frames": [1, report["frames"]]}])
    checks.update(passed=True, blender=info["blender"], shots=[dict(s, passed=True) for s in shots])
    inputs = dict(blend=scene.name, files=files, scene=report["scene"], source_sha256=files[scene.name],
                  blender_version=info["blender"], blender_build=info["build"], compiler_version="authored",
                  toolkit_revision=config["toolkit_revision"], independence=config["independence"],
                  image_sha256=config["image_sha256"])
    job = RenderJob.resolve(checks, project=config["project"], inputs=inputs, settings=report["settings"],
                            execution=config["execution"], frames=config.get("frames"))
    job = preflight(job, out, out, resolve=True)
    write(out / "checks.json", checks)
    write(out / "events.json", {"events": [], "score": []})
    write(out / "still_points.json", {"objects": [], "shots": {}})
    write(out / "job.json", job.to_dict())
    return job


def prepare(spec, out, config, *, engine=None, res=None):
    import blender_render

    spec, out = Path(spec).resolve(), Path(out).resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    checks = blender_render.run_compiler(spec, out, "prepare", res, engine)
    if not checks["passed"]:
        raise ValueError("Scene checks failed")
    final = checks["final"]
    scene = out / "scene.blend"
    _, _, files = _inspect(scene, out, config)
    inputs = dict(
        blend=scene.name,
        files=files,
        scene=final["scene"],
        source_sha256=digest(spec),
        blender_version=checks["blender"],
        blender_build=final["build"],
        compiler_version=digest(blender_render.COMPILER),
        toolkit_revision=config["toolkit_revision"],
        independence=config["independence"],
        image_sha256=config["image_sha256"],
    )
    job = RenderJob.resolve(
        checks,
        project=config["project"],
        inputs=inputs,
        settings=final["settings"],
        execution=config["execution"],
        frames=config.get("frames"),
    )
    job = preflight(job, out, out, resolve=True)
    write(out / "job.json", job.to_dict())
    return job


def request(job, frame, *, local_reference=False, persistent=True):
    doc = job.to_dict()
    if frame not in doc["frames"]:
        raise ValueError("Frame outside job")
    return _request(doc, frame, local_reference, persistent)


def _request(doc, frame, local_reference, persistent):
    picture = doc["picture"]
    settings = {k: v for k, v in picture.items() if k not in ("shots", "exposure_by_frame")}
    settings["exposure"] = picture.get("exposure_by_frame", {}).get(str(frame), picture["exposure"])
    shot = next(s for s in picture["shots"] if s["frames"][0] <= frame <= s["frames"][1])
    return dict(
        mode="final",
        frame=frame,
        seed=picture["seed"],
        scene=doc["inputs"]["scene"],
        build=doc["inputs"]["blender_build"],
        expected_camera=shot["camera"],
        edits={},
        settings=settings,
        local_reference=local_reference,
        persistent=persistent,
    )


@contextmanager
def worker_session(job, root, folder, provider, deadline, *, reference=False):
    inputs = job.to_dict()["inputs"]
    scene = root / inputs["blend"]
    worker = Worker(provider, scene, folder, deadline)
    worker.manifest = inputs["files"]
    try:
        info = worker.start()
        if info["blender"] != inputs["blender_version"] or info["build"] != inputs["blender_build"]:
            raise ValueError("Worker Blender version or build mismatch")
        if not reference:
            opts = job.to_dict()["execution"]
            if info["device"].split()[0] not in opts["backends"] or opts.get("gpu", "") not in info["device"]:
                raise ValueError("Unexpected GPU model or backend")
        yield worker
    finally:
        worker.close()


def preflight(job, root, folder, *, resolve=False):
    """Only preparation may resolve animated exposure. Dispatch must match exactly."""
    from blender_storage import verify_tree

    doc = job.to_dict()
    verify_tree(root, doc["inputs"]["files"])
    deadline = time.monotonic() + 120 + len(doc["frames"])
    overrides = {}
    with worker_session(job, root, folder, Local(), deadline, reference=True) as worker:
        inputs = doc["inputs"]
        report = worker.exchange({"mode": "package", "baked": inputs["independence"] == "baked"})
        if {inputs["blend"], *report["dependencies"]} != set(inputs["files"]):
            raise ValueError("Package manifest does not match scene dependencies")
        for frame in doc["frames"]:
            msg = _request(doc, frame, True, False)
            msg.update(mode="preflight", resolve_exposure=resolve)
            try:
                value = worker.exchange(msg)["exposure"]
            except ValueError as exc:
                raise ValueError(f"Preflight frame {frame}: {exc}") from exc
            if value != doc["picture"]["exposure"]:
                overrides[str(frame)] = value
    if resolve and overrides:
        doc["picture"]["exposure_by_frame"] = overrides
        return RenderJob(json.dumps(doc))
    return job


class PodRental:
    """Retain the studio's exclusive lock, ledger, quote, timer and cleanup path."""

    def __init__(self, args, root, folder, budget, approval, offer):
        self.budget, self.approval, self.offer = budget, approval, offer
        self.args, self.root, self.folder = args, root, folder

    @contextmanager
    def open(self, job):
        import blender_pod

        doc = job.to_dict()
        opts, inputs = doc["execution"], doc["inputs"]
        args = self.args
        provider_id = self.approval.provider
        if provider_id not in ("runpod", "runpod-community"):
            raise ValueError("Expected RunPod approval")
        cloud = "COMMUNITY" if provider_id == "runpod-community" else "SECURE"
        if opts["sensitivity"] != "public" and (cloud != "SECURE" or self.approval.region == "ANY"):
            raise ValueError("Private scenes require an explicit Secure location")
        if (
            provider_id not in opts["providers"]
            or "OPTIX" not in opts["backends"]
            or args.gpu != opts.get("gpu")
            or not args.image.endswith("@sha256:" + inputs["image_sha256"])
            or args.max_seconds > opts["max_seconds"]
            or args.provision_timeout > opts["provision_seconds"]
            or args.max_hourly_usd > opts["max_hourly_usd"]
            or args.budget_usd > opts["budget_usd"]
            or args.project_budget_usd > opts["project_budget_usd"]
        ):
            raise ValueError("Studio request outside batch limits")

        if (
            not args.authorize_spend
            or not args.temporary_key
            or self.offer["gpu"] != args.gpu
            or self.offer["backend"] != "OPTIX"
            or self.offer["extra_usd_h"] < blender_pod.STORAGE
            or inputs["image_sha256"] == "0" * 64
            or Path(inputs["blend"]).name != inputs["blend"]
        ):
            raise ValueError("Unapproved Pod worker configuration")
        blender_pod.validate_asset_names(inputs["files"])
        preflight(job, self.root, self.folder)
        key = doc["id"]
        db = self.budget.journal
        if db.load(key) != job:
            raise ValueError("Job changed")
        self.name = self.budget.reserve(key, self.offer, self.approval)
        reserved = db.db.execute("SELECT deadline FROM workers WHERE id=?", (self.name,)).fetchone()[0]
        deadline = time.monotonic() + min(args.max_seconds, reserved - db.clock())
        placement = SimpleNamespace(
            name=self.name,
            submitted=False,
            cloud=cloud,
            region=self.approval.region,
            ram=math.ceil(opts["ram_gib"] * 2**30 / 10**9),
            cpu=math.ceil(opts["cpu_cores"]),
            allocated=lambda handle: self.budget.record(self.name, "PROVISIONING", handle=handle),
        )
        try:
            with blender_pod.lease(args, self.folder, inputs["files"], deadline, batch=placement) as provider:
                with worker_session(job, self.root, self.folder, provider, deadline - 10) as worker:
                    self.budget.record(self.name, "READY")
                    self.budget.record(self.name, "BUSY")
                    yield worker
        finally:
            row = db.db.execute("SELECT handle FROM workers WHERE id=?", (self.name,)).fetchone()
            if not placement.submitted and not row["handle"]:
                self.budget._release_unallocated(self.name, "NOT_SUBMITTED")
            else:
                self._reconcile(row)

    def _reconcile(self, row):
        import blender_pod

        self.budget.record(self.name, "CLEANUP_REQUIRED")
        ledger = self.folder.parent / "pod-receipts.json"
        entries = read(ledger) if ledger.is_file() or row["handle"] else []
        denied = [e for e in entries if e.get("name") == self.name and blender_pod.rejected(e)]
        if not row["handle"] and len(denied) == 1:
            self.budget.reject(self.name, denied[0])
        if row["handle"]:
            closed = any(
                e.get("id") == row["handle"] and e.get("name") == self.name and e["status"] == "terminated"
                for e in entries
            )
            if closed and not any(
                p["id"] == row["handle"] or p["name"] == self.name for p in blender_pod.pods()
            ):
                self.budget.record(self.name, "CLOSED")
            else:
                raise RuntimeError("Verify Pod cleanup before another start")


def add_parser(sub):
    batch = sub.add_parser("batch", help="prepare, plan and check Cycles jobs")
    actions = batch.add_subparsers(dest="action", required=True)
    for op in ("reference", "resume", "status", "cancel", "report", "logs", "assemble"):
        help_text = "cancel a reference or supervised marketplace job" if op == "cancel" else "Local CPU reference job: " + op
        parser = actions.add_parser(op, help=help_text)
        parser.add_argument("job")
        if op in ("report", "status", "logs"):
            parser.add_argument("--journal", help="read a controller SQLite journal using job UUID")
            parser.add_argument("--text", action="store_true", help="print a human-readable summary")
        if op == "cancel":
            parser.add_argument("--journal", help="cancel a supervised marketplace job by UUID")
        if op == "assemble":
            timing = parser.add_mutually_exclusive_group()
            timing.add_argument("--hold", type=int, choices=(1, 2, 3), default=1,
                                help="film only, repeat each pose for this many frames, restarting at cuts")
            timing.add_argument("--hold-lengths", metavar="FILE",
                                help="film only, JSON array of frame counts in requested pose order")
            parser.add_argument("--clips", action="store_true")
            parser.add_argument("--journal", help="assemble a prepared job file from controller outputs")
    actions.add_parser("benchmark", help="compare fresh and persistent local CPU references").add_argument(
        "job"
    )
    actions.add_parser("providers", help="list known provider capabilities")
    check = actions.add_parser("preflight", help="check optional marketplace setup without renting")
    check.add_argument("provider", choices=("salad", "vast"))
    check.add_argument(
        "--live", action="store_true", help="query availability or check recovery access"
    )
    check.add_argument("--recovery", action="store_true", help="check separate recovery access for the selected provider")
    gpus = actions.add_parser("gpus", help="inspect a local offer snapshot")
    gpus.add_argument("offers", nargs="?")
    gpus.add_argument("--live", action="store_true", help="read configured RTX 4090 catalogues")
    gpus.add_argument("--providers", nargs="+", choices=list(providers()))
    build = actions.add_parser("prepare", help="compile a trusted spec without rendering the animation")
    build.add_argument("spec")
    build.add_argument("--out", required=True, help="new private job directory")
    build.add_argument("--config", required=True)
    build.add_argument("--engine", choices=["cycles"])
    build.add_argument("--res")
    pack = actions.add_parser("package", help="copy a trusted Cycles blend and relative dependencies")
    pack.add_argument("scene")
    pack.add_argument("--out", required=True)
    pack.add_argument("--config", required=True)
    submit = actions.add_parser("submit", help="preview one supervised public marketplace worker",
                                allow_abbrev=False)
    submit.add_argument("job", help="prepared job file")
    submit.add_argument("--journal", required=True, help="authoritative private provider journal")
    submit.add_argument("--request", required=True, help="private supervised request JSON")
    submit.add_argument("--approve-start", help="rent one worker with the authorised preview digest")
    rehearsal = actions.add_parser("rehearse", help="simulate marketplace controls offline", allow_abbrev=False)
    rehearsal.add_argument("job")
    rehearsal.add_argument("--offer", required=True, help="one bounded offer JSON object")
    rehearsal.add_argument("--ceiling-usd", required=True, type=float)
    rehearsal.add_argument("--expires", required=True, help="approval expiry in UTC")
    rehearsal.add_argument("--scenario", choices=("complete", "recover", "cancel"), default="complete")
    rehearsal.add_argument("--approve-simulation", help="digest from the offline preview")
    drill = actions.add_parser("recovery-drill", help="simulate host loss offline", allow_abbrev=False)
    drill.add_argument("--provider", choices=("salad", "vast"), required=True)
    drill.add_argument("--snapshot", required=True)
    drill.add_argument("--inventory", required=True)
    drill.add_argument("--follow-up", help="later complete inventory for read-only comparison")
    drill.add_argument("--fence", required=True)
    drill.add_argument("--deletion", choices=("success", "failed", "unknown"), required=True)
    audit = actions.add_parser("audit", help="compare a journal or checkpoint with marketplace inventory")
    audit.add_argument("--provider", choices=("salad", "vast"), required=True)
    evidence = audit.add_mutually_exclusive_group(required=True)
    evidence.add_argument("--journal")
    evidence.add_argument("--checkpoint", help="private copy of independent receiver records")
    audit.add_argument("--scope", help="independently recorded checkpoint scope")
    inventory_source = audit.add_mutually_exclusive_group(required=True)
    inventory_source.add_argument("--live", action="store_true", help="read the configured account")
    inventory_source.add_argument("--inventory", help="private offline inventory snapshot")
    billing = actions.add_parser("billing", help="compare a private USD statement with recorded holds offline")
    billing.add_argument("--provider", choices=("salad", "vast"), required=True)
    billing.add_argument("--journal", required=True)
    billing.add_argument("--statement", required=True)
    recovery = actions.add_parser("recover-transfers", help="preview or recover one private R2 bucket",
                                  allow_abbrev=False)
    recovery.add_argument("job", help="marketplace job UUID")
    recovery.add_argument("--journal", required=True)
    recovery.add_argument("--scope-file", required=True, help="private operator-approved R2 scope")
    recovery.add_argument("--wait-seconds", type=int, default=0)
    recovery.add_argument("--sweep-only", action="store_true",
                          help="check outstanding revoked keys once after the last expiry")
    recovery.add_argument("--approve-recovery", help="apply the reviewed preview digest")
    retention = actions.add_parser("retention", help="review shared input references offline without deletion")
    retention.add_argument("--journal", required=True, action="append", help="repeat for each controller journal")
    retention.add_argument("--retain-days", required=True, type=int)
    snapshot = actions.add_parser("snapshot", help="save a private controller journal for recovery")
    snapshot.add_argument("--journal", required=True)
    snapshot.add_argument("--out", required=True, help="new .sqlite file in a private directory")
    funds = actions.add_parser("headroom", help="compare proposed holds with one provider journal offline")
    funds.add_argument("--journal", required=True)
    funds.add_argument("--provider", choices=("vast", "salad"), required=True)
    funds.add_argument("--ceiling-usd", type=float, required=True)
    funds.add_argument("--workers", type=int, required=True)
    funds.add_argument("--seconds", type=int, required=True)
    funds.add_argument("--hourly-usd", type=float, required=True, help="maximum combined hourly rate")
    funds.add_argument("--fixed-usd", type=float, required=True, help="maximum extras per worker")
    estimate = actions.add_parser("plan", help="compare a job against a local offer snapshot")
    estimate.add_argument("job")
    source = estimate.add_mutually_exclusive_group()
    source.add_argument("--offers")
    source.add_argument("--live", action="store_true", help="refresh quotes without allocating")
    profile = estimate.add_mutually_exclusive_group()
    profile.add_argument("--history", help="eligible matching benchmark file for live estimates")
    profile.add_argument("--scenario", choices=["fireside"], help="illustrative pilot timings for live prices")


def recovery_snapshot(source, destination: Path):
    """Publish a checked standalone copy once."""
    from contextlib import closing
    import os
    import sqlite3
    import tempfile

    from blender_state import Journal

    if destination.suffix != ".sqlite":
        raise ValueError("Choose a new .sqlite destination")
    try:
        with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
            path = Path(tmp) / "journal.sqlite"
            path.touch(mode=0o600)
            with closing(sqlite3.connect(path)) as copy:
                deadline = time.monotonic() + 30

                def progress(status, remaining, total):
                    if status != sqlite3.SQLITE_DONE and time.monotonic() >= deadline:
                        raise TimeoutError("Snapshot timed out")

                with closing(Journal(source, readonly=True)) as reader:
                    reader.db.backup(copy, pages=256, progress=progress)
                if copy.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
                    raise ValueError("Cannot make standalone journal")
                if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or copy.execute(
                    "PRAGMA foreign_key_check"
                ).fetchone():
                    raise ValueError("Invalid controller journal")
                # Opening as a writable Journal would silently create missing tables.
                with closing(Journal(":memory:")) as reference:
                    for (table,) in reference.db.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    ):
                        columns = "SELECT name FROM pragma_table_info(?)"
                        required = {row[0] for row in reference.db.execute(columns, (table,))}
                        present = {row[0] for row in copy.execute(columns, (table,))}
                        # Older journals lack the additive cleanup tables.
                        if table in ("channel_cleanup", "sweep_checks") and not present:
                            continue
                        if not required.issubset(present):
                            raise ValueError("Incomplete controller schema")
                workers, missing = copy.execute(
                    "SELECT COUNT(*), COUNT(*) - COUNT(NULLIF(handle,'')) FROM workers WHERE state!='CLOSED'"
                ).fetchone()
                result = dict(
                    open_workers=workers,
                    missing_receipts=missing,
                    last_event=copy.execute("SELECT MAX(seq) FROM events").fetchone()[0],
                )
            result["sha256"] = digest(path)
            if any(os.path.lexists(str(destination) + suffix) for suffix in ("-wal", "-shm", "-journal")):
                raise ValueError("Choose a clean snapshot destination")
            os.link(path, destination)
            return result
    except TimeoutError:
        raise ValueError("Snapshot timed out") from None
    except sqlite3.Error:
        raise ValueError("Cannot copy controller journal. Check the source and local storage") from None
    except OSError:
        raise ValueError("Cannot save snapshot. Choose a new file in a private local directory") from None


def main(args):
    try:
        if args.action == "assemble":
            lengths = None
            if args.hold_lengths is not None:
                lengths = read(args.hold_lengths)
                if not isinstance(lengths, list):
                    raise ValueError("Expected a JSON array of hold lengths")
        if args.action == "submit":
            from blender_submit import submit

            result = submit(args.job, args.journal, args.request, args.approve_start)
            print(json.dumps(result, indent=2, allow_nan=False))
            return 0 if result["preview"] or result["state"] == "COMPLETED" else 2
        if args.action == "recover-transfers":
            from blender_channel import recover_r2

            result = recover_r2(args.journal, args.job, args.scope_file, args.wait_seconds,
                                args.approve_recovery, sweep_only=args.sweep_only)
            print(json.dumps(result, indent=2, allow_nan=False))
            return 0 if result["preview"] or result["ok"] else 2
        if args.action == "recovery-drill":
            from blender_recovery import drill

            result = drill(args.provider, args.snapshot, args.inventory, args.fence, args.deletion, args.follow_up)
            print(json.dumps(result, indent=2, allow_nan=False))
            return 0 if result["ok"] else 2
        if args.action in ("audit", "billing"):
            from blender_audit import audit, billing, checkpoint_audit

            if args.action == "audit":
                if args.checkpoint is not None:
                    result = checkpoint_audit(args.provider, args.checkpoint, args.scope, args.inventory)
                elif args.scope is not None:
                    raise ValueError("Scope requires a checkpoint")
                else:
                    result = audit(args.provider, args.journal, args.inventory)
            else:
                result = billing(args.provider, args.journal, args.statement)
            print(json.dumps(result, indent=2, allow_nan=False))
            return 0 if result["ok"] else 2
        if args.action == "rehearse":
            from blender_operator import rehearse

            result = rehearse(
                RenderJob(Path(args.job).read_text()), read(args.offer), args.ceiling_usd,
                args.expires, args.scenario, args.approve_simulation,
            )
            print(json.dumps(result, indent=2, allow_nan=False))
            if result["preview"]:
                return 0
            expected = "CANCELLED" if args.scenario == "cancel" else "COMPLETED"
            return 0 if result["state"] == expected and result["active_workers"] == 0 else 2
        elif args.action == "retention":
            from blender_storage import retention_report

            result = retention_report(args.journal, args.retain_days)
        elif args.action == "snapshot":
            result = recovery_snapshot(args.journal, Path(args.out))
        elif args.action == "cancel" and getattr(args, "journal", None) is not None:
            from contextlib import closing
            import sqlite3
            from blender_state import Journal

            try:
                with closing(Journal(args.journal, existing=True)) as db:
                    result = db.cancel_marketplace(args.job)
            except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
                raise ValueError("Check marketplace job ID and existing controller journal") from None
            print(json.dumps(result, indent=2, allow_nan=False))
            return 0 if result["ok"] else 2
        elif getattr(args, "journal", None) is not None:
            from contextlib import closing
            import sqlite3
            from blender_state import Journal
            from blender_dispatch import report

            try:
                with closing(Journal(args.journal, readonly=True)) as db:
                    if args.action == "headroom":
                        from blender_budget import headroom

                        result = headroom(
                            db, provider=args.provider, ceiling=args.ceiling_usd, workers=args.workers,
                            seconds=args.seconds, hourly=args.hourly_usd, fixed=args.fixed_usd,
                        )
                    elif args.action == "assemble":
                        from blender_dispatch import assemble

                        path = Path(args.job).resolve()
                        job = RenderJob(path.read_text())
                        key = job.to_dict()["id"]
                        store = Path(args.journal).resolve().parent
                        if db.load(key) != job or db.row(key)["state"] != "COMPLETED":
                            raise ValueError("Expected an identical completed controller job")
                        if db.db.execute(
                            "SELECT 1 FROM workers WHERE job=? AND state!='CLOSED'", (key,)
                        ).fetchone():
                            raise ValueError("Reconcile controller workers before assembly")
                        if not (store / "blobs").is_dir():
                            raise ValueError("Missing controller output store")
                        # Inspect may reopen broken frames. Never mutate the controller during export.
                        with closing(Journal(":memory:")) as snapshot:
                            db.db.backup(snapshot.db)
                            db.db.rollback()  # Release the read lock before decoding and encoding.
                            result = dict(output=str(assemble(
                                snapshot, job, path.parent, clips=args.clips, store=store, hold=args.hold,
                                lengths=lengths,
                            )))
                    elif args.action == "logs":
                        db.row(args.job)
                        result = [dict(row) for row in db.db.execute(
                            "SELECT seq,at,kind,number FROM events WHERE job=? ORDER BY seq", (args.job,)
                        )]
                    else:
                        result = report(db, args.job)
            except sqlite3.Error:
                raise ValueError("Cannot read controller journal") from None
        elif args.action == "providers":
            result = providers()
        elif args.action == "preflight":
            from blender_preflight import check, check_recovery

            probe = check_recovery if args.recovery else check
            result = probe(args.provider, live=args.live)
            print(json.dumps(result, indent=2, allow_nan=False))
            return 0 if result["ok"] else 2
        elif args.action == "gpus":
            if args.live and not args.offers:
                from blender_discovery import discover

                result = discover(dict(providers=args.providers or list(providers()),
                                       sensitivity="public", cpu_cores=2, ram_gib=16))
            elif args.offers and not args.live and not args.providers:
                result = inventory(read(args.offers))
            else:
                raise ValueError("Choose an offer file or --live with optional --providers")
        elif args.action == "benchmark":
            from blender_benchmark import benchmark

            path = Path(args.job).resolve()
            result = benchmark(RenderJob(path.read_text()), path.parent)
        elif args.action == "package":
            job = package(args.scene, args.out, read(args.config))
            result = dict(job=str(Path(args.out) / "job.json"), picture_hash=job.picture_hash)
        elif args.action == "prepare":
            job = prepare(args.spec, args.out, read(args.config), engine=args.engine, res=args.res)
            result = dict(job=str(Path(args.out) / "job.json"), picture_hash=job.picture_hash)
        elif args.action == "plan":
            job = RenderJob(Path(args.job).read_text())
            if args.live:
                from blender_discovery import live_plan

                result = live_plan(job, history=read(args.history) if args.history else None,
                                   scenario=args.scenario == "fireside")
            elif args.history or args.scenario:
                raise ValueError("Use --live with history or scenario")
            else:
                result = plan(job, read(args.offers) if args.offers else [])
        else:
            from contextlib import closing
            from blender_state import Journal
            from blender_dispatch import assemble, reference_run, report

            path = Path(args.job).resolve()
            root = path.parent
            job = RenderJob(path.read_text())
            key = job.to_dict()["id"]
            db_path = root / "reference.sqlite"
            if args.action != "reference" and not db_path.is_file():
                raise ValueError("Start a local reference job first")
            with closing(Journal(db_path)) as db:
                if args.action != "reference" and db.load(key) != job:
                    raise ValueError("Job document changed")
                if args.action in ("reference", "resume"):
                    result = reference_run(job, root, db)
                elif args.action == "logs":
                    result = [
                        dict(row)
                        for row in db.db.execute("SELECT * FROM events WHERE job=? ORDER BY seq", (key,))
                    ]
                elif args.action == "assemble":
                    result = dict(output=str(assemble(db, job, root, clips=args.clips, hold=args.hold,
                                                     lengths=lengths)))
                else:
                    if args.action == "cancel":
                        db.cancel(key)
                        if db.row(key)["state"] == "CANCELLED":
                            (root / "cancel").touch()
                    result = report(db, key)
        if getattr(args, "text", False):
            from blender_reporting import display
            print(display(result))
        else:
            print(json.dumps(result, indent=2, allow_nan=False))
        if args.action in ("reference", "resume") and result["state"] != "COMPLETED":
            return 2
        return 0
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
