"""Optional read-only marketplace checks. Never return credentials, URLs or account identifiers."""

from datetime import datetime, timezone
import math
import os
from pathlib import Path
import re

from dotenv import dotenv_values
import requests

CONFIG = Path(__file__).resolve().parents[1] / ".env.cloud.local"
FIELDS = {
    "vast": ("VAST_API_KEY",),
    "salad": ("SALAD_API_KEY", "SALAD_ORGANIZATION", "SALAD_PROJECT"),
}


class CatalogError(Exception):
    """Only fixed, non-sensitive messages may be displayed."""


def _request(session, step, url, headers, body=None):
    try:
        response = session.request(
            "GET" if body is None else "POST",
            url,
            headers=headers,
            json=body,
            timeout=15,
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise CatalogError(f"{step} returned HTTP {response.status_code}")
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError()
        return result
    except (requests.RequestException, ValueError):
        raise CatalogError(f"{step} failed. Check connectivity and provider response.") from None


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError()
    return value


def _rate(value):
    if isinstance(value, bool):
        raise ValueError()
    rate = float(value)
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError()
    return rate


def _salad(session, key, org, project, *, details=False):
    base = "https://api.salad.com/api/public/organizations/" + org
    headers = {"Salad-Api-Key": key}

    def query(step, path, body=None):
        return _request(session, step, base + path, headers, body)

    quotas = query("Organisation quotas", "/quotas")["container_groups_quotas"]
    query("Project access", f"/projects/{project}/containers")
    classes = query("GPU classes", "/gpu-classes")["items"]
    (gpu,) = [c for c in classes if c["name"] == "RTX 4090 (24 GB)"]
    # Use the pilot shape. The availability API accepts arbitrary storage
    # bytes that the container creation API can reject.
    shape = dict(cpu=2, memory=16384)
    counts = query(
        "Availability",
        "/availability/sce-gpu-availability",
        dict(gpu_classes=[gpu["id"]], **shape),
    )
    prices = {p["priority"]: p["price"] for p in gpu["prices"]}
    tiers = {
        t: dict(usd_h=_rate(prices[t]), available=_count(counts["available_gpu_" + t]))
        for t in ("batch", "low", "medium", "high")
    }
    if details:
        return gpu["id"], tiers, quotas
    return dict(
        shape=shape,
        replicas_used=_count(quotas["container_replicas_used"]),
        replica_quota=_count(quotas["container_replicas_quota"]),
        tiers=tiers,
    )


def _vast(session, key, *, details=False):
    filters = dict(
        verified={"eq": True},
        rentable={"eq": True},
        rented={"eq": False},
        gpu_name={"eq": "RTX 4090"},
        num_gpus={"eq": 1},
        reliability={"gte": 0.99},
        type="on-demand",
        order=[["dph_total", "asc"]],
        limit=100 if details else 50,
        allocated_storage=30,
    )
    offers = _request(
        session,
        "Offer search",
        "https://console.vast.ai/api/v0/bundles/",
        {"Authorization": "Bearer " + key},
        filters,
    )["offers"]
    if not isinstance(offers, list):
        raise ValueError()
    if details:
        return offers
    rates = [_rate(o["dph_total"]) for o in offers if o["gpu_name"] == "RTX 4090" and o["num_gpus"] == 1]
    return dict(
        sample=len(rates),
        min_usd_h=min(rates, default=None),
        max_usd_h=max(rates, default=None),
        allocated_storage_gb=30,
        minimum_reliability=0.99,
    )


def credentials(provider):
    return _credentials(FIELDS[provider])


def _credentials(fields):
    values = {}
    if any(k not in os.environ for k in fields) and CONFIG.exists():
        if (
            CONFIG.is_symlink()
            or not CONFIG.is_file()
            or (os.name == "posix" and CONFIG.stat().st_mode & 0o077)
        ):
            raise CatalogError("Use a private regular .env.cloud.local file (chmod 600)")
        values = dotenv_values(CONFIG, interpolate=False)
    args = [(os.environ.get(k, values.get(k)) or "").strip() for k in fields]
    missing = [k for k, v in zip(fields, args) if not v]
    if missing:
        return args, missing
    slugs = (v for k, v in zip(fields, args) if k in ("SALAD_ORGANIZATION", "SALAD_PROJECT"))
    if any(not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", v) for v in slugs):
        raise CatalogError("Check Salad organisation and project URL slugs")
    return args, []


def check_recovery(provider, *, live=False):
    """Check distinct keys on the trusted controller. No remote handoff."""
    from blender_market import Salad, Vast

    result = dict(provider=provider, live=live, recovery=True, ok=False)
    if provider not in ("salad", "vast"):
        return dict(result, error="Unsupported recovery provider")
    try:
        args, missing = _credentials((*FIELDS[provider], provider.upper() + "_RECOVERY_API_KEY"))
        if missing:
            return dict(result, missing=missing)
        primary, *project, recovery = args
        if primary == recovery:
            return dict(result, error="Use a separate Salad member for recovery" if provider == "salad"
                        else "Use a separate Vast recovery key")
        if live:
            account = None
            for key in (primary, recovery):
                with requests.Session() as session:
                    session.trust_env = False
                    if provider == "vast":
                        api = Vast(session, (key,))
                        # The response may contain sensitive fields. Keep only the numeric ID.
                        current = _count(_request(session, "Vast account", api.base + "/v0/users/current/",
                                                  api.headers).get("id"))
                        if not current or (account is not None and current != account):
                            return dict(result, error="Cannot confirm a shared Vast account")
                        account = current
                        if api.audit_inventory():
                            return dict(result, error="Expected an empty Vast account")
                    elif Salad(session, (key, *project)).audit_inventory():
                        return dict(result, error="Expected an empty Salad project")
            result.update(empty=True, retrieved=datetime.now(timezone.utc).isoformat())
            if provider == "vast":
                result.update(same_account=True)
        return dict(result, ok=True)
    except (CatalogError, OSError, ValueError, TypeError, KeyError, RuntimeError, OverflowError):
        return dict(result, error="Check private settings and both members' project access"
                    if provider == "salad" else "Check both Vast keys for user and instance read access")


def check(provider, *, live=False):
    result = dict(provider=provider, live=live, ok=False)
    try:
        args, missing = credentials(provider)
        if missing:
            return dict(result, missing=missing)
        if not live:
            return dict(result, ok=True)
        with requests.Session() as session:
            session.trust_env = False
            summary = (_salad if provider == "salad" else _vast)(session, *args)
        return dict(
            result,
            ok=True,
            gpu="RTX 4090",
            retrieved=datetime.now(timezone.utc).isoformat(),
            currency="USD",
            **summary,
        )
    except CatalogError as exc:
        return dict(result, error=str(exc))
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RuntimeError):
        return dict(result, error="Invalid configuration or unexpected catalogue response")
