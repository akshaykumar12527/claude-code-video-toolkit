"""Read-only screen for short Vast datacenter contracts. No rental or transfer."""

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time


def screen(rows, now):
    """Report only a necessary timing condition, never a deployment approval."""
    if not isinstance(rows, list) or not math.isfinite(now):
        raise ValueError("Invalid catalogue")
    remaining = []
    for row in rows:
        end = row.get("end_date")
        if (row.get("hosting_type") != 1 or row.get("verification") != "verified"
                or type(end) not in (int, float) or not math.isfinite(end)):
            continue
        remaining.append(end - now)
    future = [s for s in remaining if s > 0]
    return dict(
        sampled=len(rows), ignored=len(rows) - len(remaining),
        expired=len(remaining) - len(future),
        shortest_positive_s=min(future, default=None),
        within_window=sum(900 <= s <= 3600 for s in future),
        provisioning_enabled=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-catalog", action="store_true", required=True)
    parser.add_argument("--any-24gb", action="store_true", help="Use GPU RAM >= 23000 MB")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import requests
    from blender_preflight import CatalogError, _request, credentials

    filters = dict(
        verified={"eq": True}, datacenter={"eq": True}, rentable={"eq": True},
        rented={"eq": False}, num_gpus={"eq": 1}, disk_space={"gte": 160},
        allocated_storage=160, order=[["duration", "asc"]], limit=100,
        type="on-demand",
    )
    if args.any_24gb:
        filters["gpu_ram"] = {"gte": 23000}
    else:
        filters["gpu_name"] = {"eq": "RTX 4090"}
    try:
        keys, missing = credentials("vast")
        if missing:
            parser.error("Configure a private Vast catalogue key")
        result = {}
        with requests.Session() as session:
            for name in ("all", "bounded"):
                if name == "bounded":
                    filters["duration"] = {"gte": 900, "lte": 3600}
                rows = _request(
                    session, "Offer search", "https://console.vast.ai/api/v0/bundles/",
                    {"Authorization": "Bearer " + keys[0]}, filters,
                )["offers"]
                now = time.time()
                result[name] = dict(
                    utc=datetime.fromtimestamp(now, timezone.utc).isoformat(),
                    **screen(rows, now),
                )
        print(json.dumps(result))
    except (CatalogError, KeyError, ValueError, TypeError, AttributeError):
        parser.error("Cannot verify catalogue response")


if __name__ == "__main__":
    main()
