"""Runpod v2 Pod lease. No serverless endpoint, public asset URLs or key on the Pod."""

import argparse
import contextlib
from datetime import datetime, timezone
import ipaddress
import json
import math
from pathlib import Path, PurePosixPath
import re
import shlex
import signal
import threading
import subprocess
import tempfile
import time
from urllib.parse import quote
import uuid

import requests

from config import get_runpod_api_key

# 30 GB ephemeral disk, $0.10/GB/month, using a short month for the allowance.
DISK = 30
STORAGE = DISK * 0.10 / (28 * 24)


def provision_seconds(value):
    seconds = int(value)
    if seconds <= 0:
        raise argparse.ArgumentTypeError("expected a positive number of seconds")
    return seconds


def arguments(start, sub):
    plan = sub.add_parser(
        "quote", help="Read Runpod stock and estimate a maximum duration without creating a Pod"
    )
    plan.add_argument("--max-seconds", type=int, default=1800)
    for parser in (plan, start):
        parser.add_argument("--gpu", choices=["4090", "5090"], default="4090")
    sub.add_parser("pods", help="List studio Pods for orphan checks")
    resolve = sub.add_parser("resolve", help="Release a pending reservation after verifying no creation")
    resolve.add_argument("name", help="Exact studio Pod name from the pending receipt")
    resolve.add_argument(
        "--confirm-no-creation", action="store_true", required=True,
        help="Confirm provider records show no Pod was created, even temporarily",
    )
    sub.add_parser("reconcile", help="Record posted Pod charges in the private lease ledger")
    start.add_argument("--temporary-key", action="store_true", help="Generate a lease-specific SSH key")
    start.add_argument("--image", help="Trusted Blender SSH image pinned by sha256")
    start.add_argument("--budget-usd", type=float)
    start.add_argument("--project-budget-usd", type=float)
    start.add_argument("--max-hourly-usd", type=float, help="Approved GPU rate ceiling")
    start.add_argument(
        "--provision-timeout", type=provision_seconds, default=240, metavar="SECONDS",
        help="Runpod creation through SSH readiness, inside --max-seconds (default 240)",
    )
    start.add_argument(
        "--authorize-spend", action="store_true", help="Only after reviewing quote and obtaining approval"
    )


class HostNotReady(RuntimeError):
    """Direct port assigned before the container or host key is ready."""


class ProviderError(RuntimeError):
    """Keep HTTP failures distinct from requests with an unknown outcome."""

    def __init__(self, method, status):
        self.status = status
        super().__init__(f"Runpod {method} failed (HTTP {status}). Check scope and Pods")


def api(method, path, body=None):
    key = get_runpod_api_key()
    if not key:
        raise RuntimeError("Set RUNPOD_API_KEY in .env")
    try:
        response = requests.request(
            method,
            "https://api.runpod.io/v2/" + path,
            headers={"Authorization": "Bearer " + key},
            json=body,
            timeout=15,
            allow_redirects=False,
        )
        if response.status_code == 409 and method == "POST" and path.endswith("/exec"):
            raise HostNotReady("Pod exec unavailable during startup")
        if not 200 <= response.status_code < 300:
            raise ProviderError(method, response.status_code)
        return response.json() if response.content else {}
    except requests.RequestException:
        raise RuntimeError("Runpod request failed. Check Pods before retrying") from None


@contextlib.contextmanager
def defer_shutdown():
    """Let an in-flight allocation return its ID and finish cleanup before exiting."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    pending = []
    handlers = {}
    try:
        for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGHUP", None)):
            if sig is not None and callable(signal.getsignal(sig)):
                handlers[sig] = signal.signal(sig, lambda number, frame: pending.append(number))
        yield
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
        if pending:
            signal.raise_signal(pending[0])


def terminate(path):
    """Retry only deletion of this allocation. A lost first reply can lead to 404."""
    for attempt in range(3):
        try:
            api("DELETE", path)
            return
        except RuntimeError as exc:
            if isinstance(exc, ProviderError):
                if exc.status == 404 and all("pods/" + p["id"] != path for p in pods()):
                    return
                if exc.status < 500 and exc.status not in (408, 429):
                    raise
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def rejected(entry):
    return entry["status"] == "rejected" and not entry.get("id") and entry["reserved_usd"] == 0


def pods():
    """Check all pages before renting. Discard provider fields that may include secrets."""
    path = "pods"
    found = []
    seen = set()
    while True:
        page = api("GET", path)
        found.extend(
            {k: p.get(k) for k in ("name", "id", "status", "cost", "stopAt")}
            for p in page["pods"]
            if p["name"].startswith("studio-")
        )
        pagination = page["pagination"]
        if pagination["hasNextPage"] is False:
            return found
        cursor = pagination.get("nextCursor")
        if not cursor or cursor in seen:
            raise RuntimeError("Incomplete Pod list. Check the console before provisioning")
        seen.add(cursor)
        path = "pods?cursor=" + quote(cursor, safe="")


def resolve(root, name):
    """Release only the named, unallocated receipt after operator confirmation."""
    from blender_session import lock, read, write

    ledger = root / "pod-receipts.json"
    with lock(root / "pod.lock"):
        entries = read(ledger) if ledger.exists() else []
        matches = [e for e in entries if e["name"] == name]
        if len(matches) != 1 or not name.startswith("studio-"):
            raise RuntimeError("Need one exact studio Pod name from the ledger")
        entry = matches[0]
        if entry["status"] != "pending" or entry.get("id") or entry.get("billed_usd"):
            raise RuntimeError("Only a pending receipt without a Pod ID or charges can be released")
        if pods():
            raise RuntimeError("Studio Pods still listed. Verify cleanup before releasing a reservation")
        entry.update(
            status="rejected", released_usd=entry["reserved_usd"], reserved_usd=0,
            confirmed_no_creation_at=time.time(),
        )
        write(ledger, entries)
        return {key: entry[key] for key in ("name", "status", "released_usd")}


def reconcile(root, *, only=None):
    """Fetch one filtered total per terminated lease. An empty bucket is still pending."""
    from blender_session import lock, read, write

    ledger = root / "pod-receipts.json"
    with lock(root / "pod.lock"):
        entries = read(ledger) if ledger.exists() else []
        results = []
        for entry in entries:
            if only is not None and entry.get("id") != only:
                continue
            if rejected(entry):
                continue
            if entry["status"] != "terminated" or not entry.get("id"):
                raise RuntimeError("Resolve outstanding Pod cleanup before checking charges")
            start = datetime.fromtimestamp(entry["started"], timezone.utc).date().isoformat()
            # A recovered allocation can lack the controller's final timing.
            elapsed = entry.get("elapsed_s")
            through = time.time() if elapsed is None else entry["started"] + elapsed
            end = (
                datetime.fromtimestamp(through + 86400, timezone.utc)
                .date()
                .isoformat()
            )
            path = "billing/pods?podId=" + quote(entry["id"], safe="")
            path += f"&startTime={start}T00:00:00Z&endTime={end}T00:00:00Z"
            page = api("GET", path)
            meta = page["metadata"]
            if (
                meta["query"]["podId"] != entry["id"]
                or page.get("pagination", {}).get("hasNextPage")
                or meta["recordCount"] != len(page["records"])
            ):
                raise RuntimeError("Expected complete billing records for one Pod")
            amount = billed_s = None
            if page["records"]:
                amount = float(meta["totals"]["totalAmount"])
                if not math.isfinite(amount) or amount < 0 or meta["uniquePodCount"] != 1:
                    raise ValueError("Invalid Pod billing total")
                durations = [row.get("timeBilledMs") for row in page["records"]]
                if all(type(ms) is int and ms >= 0 for ms in durations):
                    billed_s = sum(durations) / 1000
                entry.update(billed_usd=amount, billed_s=billed_s, checked_at=time.time())
            results.append(
                dict(
                    id=entry["id"],
                    estimated_usd=entry.get("estimated_usd"),
                    billed_usd=amount,
                    elapsed_s=elapsed,
                    billed_s=billed_s,
                )
            )
        if entries:
            write(ledger, entries)
        return results


def inspect_cloud(args, *, locations=False, cloud="SECURE"):
    if args.op == "pods":
        return pods()
    model = "NVIDIA GeForce RTX " + args.gpu
    if cloud not in ("SECURE","COMMUNITY"):
        raise ValueError("Invalid cloud")
    data = api("GET", "catalog/gpus/" + quote(model) + "?include=AVAILABILITY&product=POD&cloud=" + cloud)
    price = float(data["price"][cloud.lower()])
    if not math.isfinite(price) or price <= 0 or data["id"] != model or args.max_seconds <= 0:
        raise ValueError("Invalid GPU quote or duration")
    return dict(
        model=model,
        stock=data["availability"],
        **({"locations": data.get("dataCenters", [])} if locations else {}),
        gpu_usd_h=price,
        disk_allowance_usd_h=STORAGE,
        seconds=args.max_seconds,
        estimate_usd=(price + STORAGE) * args.max_seconds / 3600,
    )


def reserve(args, plan, spent, *, storage=STORAGE):
    limits = (args.budget_usd, args.project_budget_usd, args.max_hourly_usd)
    if not args.authorize_spend or not all(v and math.isfinite(v) and v > 0 for v in limits):
        raise ValueError("Review quote. Need explicit spend approval and positive finite limits")
    if plan["stock"] not in {"LOW", "MEDIUM", "HIGH"} or plan["gpu_usd_h"] > args.max_hourly_usd:
        raise ValueError("Insufficient stock or rate above approved ceiling")
    if not math.isfinite(storage) or storage < 0:
        raise ValueError("Invalid storage allowance")
    amount = (args.max_hourly_usd + storage) * args.max_seconds / 3600
    if not 60 <= args.max_seconds <= 14400 or amount > min(
        args.budget_usd, args.project_budget_usd - spent
    ):
        raise ValueError("Exceeds session or project budget, or duration outside 60 to 14400 seconds")
    return amount


def validate_asset_names(files):
    for name in files:
        if (not re.fullmatch(r"[a-zA-Z0-9_./ -]+", name)
                or name.startswith("/") or ".." in Path(name).parts):
            raise ValueError("Use simple relative asset names")


class Pod:
    def __init__(self, path, folder, files, deadline, hourly):
        self.path, self.folder, self.files, self.deadline, self.hourly = (
            path,
            folder,
            files,
            deadline,
            hourly,
        )

    def connect(self, direct):
        host = str(ipaddress.IPv4Address(direct["host"]))
        port = int(direct["port"])
        key = api("POST", self.path + "/exec", {"command": ["cat", "/etc/ssh/ssh_host_ed25519_key.pub"]})
        if key["exitCode"] and not key["stdout"]:
            raise HostNotReady("SSH host key unavailable during startup")
        fields = key["stdout"].split()
        if (
            key["exitCode"]
            or len(fields) < 2
            or fields[0] != "ssh-ed25519"
            or not re.fullmatch("[A-Za-z0-9+/=]+", fields[1])
        ):
            raise RuntimeError("Cannot pin Pod host key")
        known = self.folder / "known_hosts"
        known.write_text(f"studio-pod ssh-ed25519 {fields[1]}\n")
        self.ssh = [
            "ssh",
            "-F",
            "/dev/null",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "HostKeyAlias=studio-pod",
            "-o",
            f'UserKnownHostsFile="{known}"',
            "-p",
            str(port),
            "root@" + host,
        ]

    def run(self, command, source=None):
        if (self.folder / "cancel").exists():
            raise InterruptedError("Cancelled")
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Pod lease expired")
        return subprocess.run(
            self.ssh + [command],
            stdin=source or subprocess.DEVNULL,
            capture_output=True,
            timeout=remaining if source is not None else min(120, remaining),
        ).returncode

    def command(self, scene):
        from blender_session import WORKER, digest

        start = time.monotonic()
        validate_asset_names(self.files)
        for name, sha in {**self.files, "worker.py": digest(WORKER)}.items():
            blob = "/tmp/studio-cache/" + sha
            target = PurePosixPath("/tmp/studio-scene") / name
            check = f"echo '{sha}  {blob}' | sha256sum -c -"
            if self.run("mkdir -p /tmp/studio-cache && " + check):
                with (WORKER if name == "worker.py" else scene.parent / name).open("rb") as f:
                    if self.run(f"cat >{blob} && " + check, f):
                        raise RuntimeError(f"Upload failed: {name}")
            if self.run(
                "mkdir -p "
                + shlex.quote(str(target.parent))
                + " && ln -f "
                + blob
                + " "
                + shlex.quote(str(target))
            ):
                raise RuntimeError("Cannot stage asset")
        self.sync_s = time.monotonic() - start
        argv = [
            "blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "./" + scene.name,
            "--python-exit-code",
            "1",
            "-P",
            "worker.py",
            "--",
            "optix",
        ]
        return self.ssh + ["cd /tmp/studio-scene && exec " + shlex.join(argv)]


def allocation_lock():
    """Serialize Blender and Unreal stock checks and creation within this checkout."""
    from blender_session import ROOT, lock

    scratch = ROOT / "scratch"
    scratch.mkdir(exist_ok=True)
    return lock(scratch / "studio-allocation.lock")


@contextlib.contextmanager
def lease(args, folder, files, deadline, *, progress=None, batch=None):
    from blender_session import lock, read, write

    timeout = getattr(args, "provision_timeout", 240)
    if type(timeout) is not int or timeout <= 0:
        raise ValueError("--provision-timeout must be a positive number of seconds")
    if not args.authorize_spend or not re.fullmatch(r"[a-z0-9./_-]+@sha256:[0-9a-f]{64}", args.image or ""):
        raise ValueError("Need --authorize-spend and a pinned --image after quote and approval")
    # One checkout-wide lock and ledger, even across differently named sessions.
    ledger = folder.parent / "pod-receipts.json"
    with allocation_lock(), lock(folder.parent / "pod.lock"), contextlib.ExitStack() as stack:
        entries = read(ledger) if ledger.exists() else []
        if any(e["status"] != "terminated" and not rejected(e) for e in entries) or pods():
            raise RuntimeError("Reconcile outstanding studio Pods and receipts before another start")
        plan = inspect_cloud(args, cloud=batch.cloud) if batch else inspect_cloud(args)
        amount = reserve(args, plan, sum(max(e["reserved_usd"], e.get("billed_usd", 0)) for e in entries))
        if (folder / "cancel").exists():
            raise InterruptedError("Cancelled")
        if deadline - time.monotonic() < 30:
            raise TimeoutError("Insufficient time remaining to provision")
        extra = {}
        if args.temporary_key:
            identity = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "identity"
            subprocess.run(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "studio", "-f", str(identity)],
                check=True,
                timeout=10,
            )
            extra["env"] = {"PUBLIC_KEY": identity.with_suffix(".pub").read_text().strip()}
        name = batch.name if batch else "studio-" + uuid.uuid4().hex[:16]
        entry = dict(
            name=name,
            status="pending",
            reserved_usd=amount,
            plan=plan,
            started=time.time(),
            warning=amount >= 0.8 * args.budget_usd,
        )
        print(json.dumps(entry), flush=True)
        stop = int(time.time() + deadline - time.monotonic())
        when = datetime.fromtimestamp(stop, timezone.utc).isoformat()
        request = dict(
            name=name,
            cloud="SECURE",
            gpu=dict(id=plan["model"], count=1, minCudaVersion="12.8"),
            disk=DISK,
            image=args.image,
            ports=["22/tcp"],
            startSsh=True,
            stopAt=when,
            **extra,
        )

        if batch:
            request["cloud"] = batch.cloud
            if batch.region != "ANY":
                request["dataCenterIds"] = [batch.region]
            entry.update(cloud=batch.cloud, region=batch.region)
            request["gpu"].update(minRamPerGpu=batch.ram, minVcpuCountPerGpu=batch.cpu)

        def cleanup(path):
            with defer_shutdown():
                entry["status"] = "cleanup required"
                try:
                    terminate(path)
                    entry["status"] = "terminated"
                finally:
                    entry["elapsed_s"] = time.monotonic() - started
                    entry["estimated_usd"] = (
                        entry.get("hourly", args.max_hourly_usd + STORAGE) * entry["elapsed_s"] / 3600
                    )
                    write(ledger, entries)

        with defer_shutdown():
            entries.append(entry)
            write(ledger, entries)
            started = time.monotonic()
            until = min(deadline, started + timeout)
            try:
                if batch:
                    batch.submitted = True
                created = api("POST", "pods", request)
            except ProviderError as exc:
                # Timeouts, server errors and malformed success replies remain unresolved.
                if exc.status in (400, 401, 402, 403, 404, 405, 409, 413, 415, 422, 429):
                    entry.update(
                        status="rejected", http_status=exc.status, released_usd=amount, reserved_usd=0
                    )
                    write(ledger, entries)
                raise
            if (
                not isinstance(created, dict)
                or not isinstance(created.get("id"), str)
                or not created["id"].strip()
            ):
                raise RuntimeError("Missing Pod ID. Check Pods before retrying")
            path = "pods/" + created["id"]
            stack.callback(cleanup, path)
            entry.update(id=created["id"], status="allocated")
            write(ledger, entries)
            if batch:
                batch.allocated(created["id"])
        # Only report observed milestones. A missing port alone cannot tell
        # us whether the image is downloading or the container has failed.
        def report(stage, *, timed_out=False):
            now = time.monotonic()
            detail = dict(
                stage=stage, elapsed_s=round(now - started, 2),
                limit_s=round(until - started, 2), timed_out=timed_out,
            )
            previous = entry.get("provision", {})
            if (previous.get("stage") == stage and not timed_out
                    and detail["elapsed_s"] - previous["elapsed_s"] < 15):
                return
            entry["provision"] = detail
            write(ledger, entries)
            if progress:
                progress(detail)

        def check_wait():
            if (folder / "cancel").exists():
                raise InterruptedError("Cancelled")
            if time.monotonic() >= until:
                stage = entry["provision"]["stage"]
                report(stage, timed_out=True)
                limit = "session deadline" if until == deadline else "--provision-timeout"
                raise TimeoutError(
                    f"Runpod startup reached {limit} after {time.monotonic() - started:.1f}s "
                    f"at {stage}. Check Pod events and termination in the lease ledger."
                )

        report("confirming_stop_timer")
        # Always set the provider stop time, even after a slow creation.
        api("PATCH", path, {"stopAt": when})
        while True:
            check_wait()
            pod = api("GET", path)
            check_wait()
            if (
                not pod.get("stopAt")
                or datetime.fromisoformat(pod["stopAt"].replace("Z", "+00:00")).timestamp() > stop
            ):
                raise RuntimeError("Could not verify provider stop timer")
            rate = float(pod["cost"])
            if (
                not 0 < rate <= args.max_hourly_usd
                or pod["gpu"]["id"] != plan["model"]
                or pod["gpu"]["count"] != 1
            ):
                raise RuntimeError("Pod exceeds quote or GPU mismatch")
            if batch:
                if pod.get("cloud") != batch.cloud or (batch.region != "ANY" and pod.get("dataCenterId") != batch.region):
                    raise RuntimeError("Unexpected or unknown placement. No scene transferred")
                entry["actual_region"] = pod.get("dataCenterId")
            direct = (pod.get("ssh") or {}).get("direct")
            if direct and direct.get("host") and direct.get("port"):
                report("waiting_for_host_key")
                provider = Pod(path, folder, files, deadline, rate + STORAGE)
                try:
                    provider.connect(direct)
                except HostNotReady:
                    time.sleep(max(0, min(3, until - time.monotonic())))
                    continue
                check_wait()
                if args.temporary_key:
                    provider.ssh[1:1] = [
                        "-i",
                        str(identity),
                        "-o",
                        "IdentitiesOnly=yes",
                        "-o",
                        "IdentityAgent=none",
                    ]
                provider.provision_s = time.monotonic() - started
                entry.update(status="connected", provision_s=provider.provision_s, hourly=provider.hourly)
                report("connected")
                yield provider
                return
            report("waiting_for_direct_port")
            time.sleep(max(0, min(3, until - time.monotonic())))
