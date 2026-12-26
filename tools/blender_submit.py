"""Supervised public marketplace jobs. One approved start per private checkpoint slot."""

from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import time

from blender_batch import read
from blender_budget import Approval, Budget, exposure, units, worker_hold
from blender_channel import Channel, IMAGE
from blender_checkpoint import delivery
from blender_dispatch import report
from blender_job import RenderJob, _canonical, _fields, _number, _utc
from blender_market import connect, _run_one
from blender_preflight import check_recovery, _request
from blender_provider import plan
from blender_session import lock
from blender_state import Journal
from blender_storage import PrivateStore, check_endpoint, verify_tree


class _Refusal(ValueError):
    """Fixed operator messages only. Never include request or client details."""


def _private(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise _Refusal("Expected a private file")
    return path


def _validate(job, request, now):
    doc = job.to_dict()
    opts = doc["execution"]
    _fields(request, "request", "provider account ceiling_usd expires terms recovery storage")
    provider = request["provider"]
    if (provider not in ("salad", "vast") or provider not in opts["providers"]
            or opts["sensitivity"] != "public" or "ANY" not in opts["regions"]
            or "CUDA" not in opts["backends"] or opts.get("gpu") != "4090"
            or opts["max_workers"] != 1 or opts["max_seconds"] > 600
            or not IMAGE.endswith("@sha256:" + doc["inputs"]["image_sha256"])):
        raise ValueError("Unsupported job")
    if provider == "salad":
        if not re.fullmatch("[a-z0-9-]+/[a-z0-9-]+", request["account"]):
            raise ValueError("Expected organisation and project")
    elif type(request["account"]) is not int or request["account"] <= 0:
        raise ValueError("Expected Vast user ID")
    storage, recovery = request["storage"], request["recovery"]
    _fields(storage, "R2", "account_id bucket_name")
    _fields(recovery, "checkpoint", "scope alias profile")
    if (not re.fullmatch("[a-f0-9]{32}", storage["account_id"])
            or not re.fullmatch("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", storage["bucket_name"])
            or not re.fullmatch("[a-f0-9]{32}", recovery["scope"])
            or not Path(recovery["profile"]).is_absolute()):
        raise ValueError("Invalid placement")
    _number(request["ceiling_usd"], "ceiling")
    terms = request["terms"]
    _fields(terms, "costs", "startup_s load_s transfer_s idle_s seconds_per_frame retry_fraction fixed_usd bounded_extras")
    if terms["bounded_extras"] is not True:
        raise ValueError("Unbounded ancillary cost")
    for field in terms.keys() - {"bounded_extras"}:
        _number(terms[field], field, allow_zero=field in ("idle_s", "retry_fraction", "load_s", "transfer_s"))
    seconds = _utc(request["expires"]).timestamp() - now
    if not opts["max_seconds"] <= seconds <= 3600:
        raise _Refusal("Approval must cover one bounded session")


def _preview(db, path, job, request, now):
    doc = job.to_dict()
    opts = doc["execution"]
    key = doc["id"]
    _validate(job, request, now)
    recovery = request["recovery"]
    profile = _private(Path(recovery["profile"]))
    delivery(recovery["alias"], request["provider"], recovery["scope"], profile=profile)
    scope_hash = sha256(recovery["scope"].encode()).hexdigest()
    prior = list(db.db.execute("SELECT * FROM workers ORDER BY id"))
    if any(w["state"] != "CLOSED" or w["provider"] != request["provider"]
           or (w["reserved"] and not w["handle"]) for w in prior):
        raise _Refusal("Unresolved or mixed journal")
    if db.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_starts'").fetchone():
        if db.db.execute("SELECT 1 FROM market_starts WHERE scope_hash=?", (scope_hash,)).fetchone():
            raise _Refusal("Already used checkpoint")
    sweeps = []
    if db.db.execute("SELECT 1 FROM jobs WHERE id=?", (key,)).fetchone():
        if db.load(key) != job or db.row(key)["state"] not in ("QUEUED", "RENDERING"):
            raise _Refusal("Wrong or terminal job")
        # A future sweep of an already revoked grant must not delay a safe retry.
        # Old links cannot publish to the new attempt's unique destination.
        storage = request["storage"]
        bucket = sha256(storage["bucket_name"].encode()).hexdigest()
        endpoint = "https://" + storage["account_id"] + ".r2.cloudflarestorage.com"
        bound = check_endpoint(db, key, bucket, endpoint)
        outstanding = db.outstanding_buckets(key)
        if outstanding:
            if (not bound or outstanding != {bucket} or db.db.execute(
                    """SELECT 1 FROM channel_cleanup JOIN workers ON worker=id WHERE job=?
                       UNION ALL SELECT 1 FROM queue_outputs JOIN attempts USING(token)
                       WHERE job=? AND cleaned=0 LIMIT 1""", (key, key)).fetchone()):
                raise _Refusal("Clear transfer obligations first")
            sweeps = [tuple(row) for row in db.db.execute(
                """SELECT token,sweep_after FROM revoked_outputs LEFT JOIN sweep_checks
                   USING(job,bucket_hash,token) WHERE job=? AND bucket_hash=? AND verified_at IS NULL
                   ORDER BY token""", (key, bucket))]
        if db.row(key)["started"] is not None and db.cutoff(key) <= now + request["terms"]["startup_s"]:
            raise _Refusal("Insufficient time remaining")
    hold = worker_hold(opts["max_hourly_usd"], 0, opts["max_seconds"], request["terms"]["fixed_usd"])
    committed = sum(map(exposure, prior))
    own = sum(exposure(w) for w in prior if w["job"] == key)
    if (committed + hold > min(units(opts["project_budget_usd"]), units(request["ceiling_usd"]))
            or own + hold > units(opts["budget_usd"])):
        raise _Refusal("Insufficient budget")
    proof = ["supervised-v1", str(path), job.json_text, request, sweeps, sha256(profile.read_bytes()).hexdigest(),
             [[w["id"], w["job"], exposure(w)] for w in prior]]
    return dict(preview=True, job=key, picture_hash=job.picture_hash, provider=request["provider"],
                frames=len(doc["frames"]), pending_sweeps=len(sweeps), max_seconds=opts["max_seconds"], max_hourly_usd=opts["max_hourly_usd"],
                ceiling_usd=request["ceiling_usd"], hold_usd=hold / 1e6, committed_usd=committed / 1e6,
                expires=request["expires"], approval=sha256(_canonical(proof).encode()).hexdigest())


def _quote(api, job, terms, now):
    quotes = [q for q in api.quotes(now) if q.offer["extra_usd_h"] == 0]
    best = plan(job, [{**terms, **q.offer} for q in quotes], now)["best"]
    if not best:
        raise _Refusal("No matching quote")
    return quotes[best["offer"]]


def submit(job_file, journal, request_file, approval, *, clock=time.time, sleep=time.sleep):
    """Preview without contacting any service. Applying an approval can incur charges."""
    step = "local validation"
    try:
        job_path = Path(job_file).resolve(strict=True)
        job = RenderJob(job_path.read_text())
        verify_tree(job_path.parent, job.to_dict()["inputs"]["files"])
        request = read(_private(Path(request_file)))
        path = Path(journal).resolve()
        if path.parent.stat().st_mode & 0o077 or path.name == "reference.sqlite":
            raise ValueError("Expected private controller storage")
        with closing(Journal(path, readonly=True) if path.exists() else Journal(":memory:")) as db:
            preview = _preview(db, path, job, request, clock())
        if approval is None:
            return preview
        if preview["approval"] != approval:
            raise _Refusal("Changed approval")
        step = "account and inventory checks"
        provider, key = request["provider"], preview["job"]
        if not check_recovery(provider, live=True)["ok"]:
            raise _Refusal("Check recovery access")
        with connect(provider) as api, lock(Path(str(path) + ".market.lock")):
            if provider == "salad":
                identity = "/".join(api.args[1:])
            else:
                identity = _request(api.session, "Account", api.base + "/v0/users/current/", api.headers).get("id")
            if type(identity) != type(request["account"]) or identity != request["account"] or api.audit_inventory():
                raise _Refusal("Wrong or occupied account")
            step = "offer selection"
            terms = request["terms"]
            quote = _quote(api, job, terms, datetime.fromtimestamp(clock(), timezone.utc))
            step = "storage and approval checks"
            from file_transfer import get_r2_client

            storage, recovery = request["storage"], request["recovery"]
            client, config = get_r2_client()
            with closing(client), closing(Journal(path, clock)) as db:
                endpoint = "https://" + storage["account_id"] + ".r2.cloudflarestorage.com"
                if (any(config[k] != v for k, v in storage.items())
                        or client.meta.endpoint_url != endpoint or config["endpoint_url"] != endpoint):
                    raise _Refusal("Unexpected storage")
                with db.transaction() as conn:
                    if _preview(db, path, job, request, clock()) != preview:
                        raise _Refusal("Changed plan")
                    conn.execute("INSERT INTO market_starts(scope_hash,approval) VALUES(?,?)",
                                 (sha256(recovery["scope"].encode()).hexdigest(), approval))
                db.submit(job)
                store = PrivateStore(client, storage["bucket_name"], job, journal=db)
                channel = Channel(job, job_path.parent, path.parent, store, output_root=path.parent)
                checkpoint = delivery(recovery["alias"], provider, recovery["scope"], profile=recovery["profile"])
                consent = Approval(key, job.picture_hash, provider, "ANY", request["ceiling_usd"], request["expires"])
                step = "worker execution or cleanup"
                _run_one(api, Budget(db), consent, job, quote, terms, channel, sleep, checkpoint)
                result = report(db, key)
                result.update(preview=False, pending_storage_buckets=len(db.outstanding_buckets(key)))
                return result
    except _Refusal:
        raise
    except Exception:
        raise ValueError("Supervised submission stopped during " + step + ". Inspect journal before retrying.") from None
