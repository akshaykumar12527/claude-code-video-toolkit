"""Read-only marketplace inventory check. Never expose labels, handles or raw responses."""

import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from blender_budget import Budget
from blender_job import _unique, _utc
from blender_market import CatalogError, connect
from blender_state import Journal

NAME = re.compile(r"studio-[a-f0-9]{16}")
HANDLE = {"vast": re.compile(r"[1-9][0-9]*"), "salad": re.compile(r"[A-Za-z0-9-]{1,128}")}


def _snapshot(path, provider):
    data = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (
        set(data) != {"provider", "captured", "complete", "total", "resources"}
        or data["provider"] != provider or data["complete"] is not True
        or type(data["total"]) is not int or data["total"] != len(data["resources"])
    ):
        raise ValueError("Invalid inventory")
    captured = _utc(data["captured"])
    if captured > datetime.now(timezone.utc):
        raise ValueError("Future inventory")
    return data["resources"], data["captured"]


def _validate_workers(rows, provider):
    if not rows or any(w["provider"] != provider for w in rows):
        raise ValueError("Use a nonempty single-provider journal")
    for row in rows:
        name, handle = row["id"], row["handle"]
        if not NAME.fullmatch(name) or (handle is not None and not HANDLE[provider].fullmatch(handle)):
            raise ValueError("Invalid journal identity")
        if row["state"] not in ("INTENT", "PROVISIONING", "READY", "BUSY", "CLEANUP_REQUIRED", "CLOSED"):
            raise ValueError("Unknown worker state")


def _index(provider, resources):
    if not isinstance(resources, list):
        raise TypeError("Invalid inventory")
    by_id, by_name = {}, {}
    for item in resources:
        if set(item) != {"id", "name"}:
            raise ValueError("Invalid resource fields")
        handle, name = item["id"], item["name"]
        if not HANDLE[provider].fullmatch(handle) or handle in by_id:
            raise ValueError("Invalid or duplicate resource")
        if not isinstance(name, str) and not (provider == "vast" and name is None):
            raise ValueError("Invalid name")
        if provider == "salad" and not name:
            raise ValueError("Missing name")
        by_id[handle] = name
        by_name.setdefault(name, []).append(handle)

    return by_id, by_name


def _records(folder, provider, scope):
    from blender_checkpoint import _request
    from blender_intent_reader import _read, encode

    if folder.is_symlink() or not folder.is_dir() or folder.stat().st_mode & 0o077:
        raise ValueError("Expected private checkpoint directory")

    def get(phase):
        raw = _read(folder / (phase + ".record"))
        payload = raw.partition(b"\n")[2]
        if raw != _request(provider, scope, phase, payload):
            raise ValueError("Checkpoint scope mismatch")
        return json.loads(payload)

    intent = get("intent")
    try:
        (folder / "receipt.record").lstat()
    except FileNotFoundError:
        return intent, None
    receipt = get("receipt")
    handle = receipt.pop("receipt")
    if encode(receipt) != encode(intent):
        raise ValueError("Inconsistent checkpoint")
    return intent, handle


def checkpoint_audit(provider, folder, scope, inventory):
    """Report one observation. A checkpoint cannot establish closure or clear a hold."""
    result = dict(provider=provider, source="live" if inventory is None else "snapshot",
                  ok=False, review_required=True)
    try:
        row, handle = _records(Path(folder), provider, scope)
        result.update(held_micro_usd=row["held_micro_usd"], deadline_us=row["deadline_us"])
        if inventory is None:
            captured = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            with connect(provider) as api:
                resources = api.audit_inventory()
        else:
            resources, captured = _snapshot(inventory, provider)
        by_id, by_name = _index(provider, resources)
        if _records(Path(folder), provider, scope) != (row, handle):
            raise ValueError("Checkpoint changed during observation")
        matches = by_name.get(row["worker"], [])
        if not handle:
            status = "UNCONFIRMED"
        elif len(matches) > 1:
            status = "AMBIGUOUS"
        elif matches == [handle]:
            status = "MATCH"
        elif not matches and handle not in by_id:
            status = "NOT_VISIBLE"
        else:
            status = "MISMATCH"
        result.update(captured=captured, status=status, visible=len(resources), name_matches=len(matches),
                      deadline_reached_at_capture=int(_utc(captured).timestamp() * 1_000_000) >= row["deadline_us"])
    except (CatalogError, OSError, TypeError, ValueError, KeyError, OverflowError, RecursionError):
        result["error"] = "Check checkpoint scope, record integrity and complete inventory access"
    return result


def _compare(journal, provider, resources, captured):
    by_id, by_name = _index(provider, resources)
    rows = journal.db.execute("SELECT rowid AS ordinal,* FROM workers ORDER BY rowid").fetchall()
    _validate_workers(rows, provider)
    if any(max(w["started"], w["seen"], w["ended"] or 0) > captured for w in rows):
        raise ValueError("Inventory predates journal updates")
    known = Counter(w["handle"] for w in rows if w["handle"])
    names = {w["id"] for w in rows}
    states = Counter()
    findings = []
    budget = Budget(journal)
    now = journal.clock()
    for row in rows:
        name, handle = row["id"], row["handle"]
        matches = by_name.get(name, [])
        closed = row["state"] == "CLOSED"
        if len(matches) > 1 or (handle and known[handle] > 1):
            status = "AMBIGUOUS"
        elif not handle:
            if not matches and closed and row["reserved"] == 0 and row["billed"] == 0:
                continue
            status = "UNCONFIRMED"
        elif not matches and handle not in by_id:
            if closed:
                continue
            status = "MISSING"
        elif matches != [handle]:
            status = "MISMATCH"
        elif closed:
            status = "CLOSED_VISIBLE"
        elif row["state"] in ("CLEANUP_REQUIRED", "INTENT") or budget.due(row, now):
            status = "DUE"
        else:
            status = "ACTIVE"
        states[status] += 1
        findings.append({"worker_row": row["ordinal"], "status": status})

    unrelated = [name for handle, name in by_id.items() if handle not in known and name not in names]
    return {
        "ok": not findings and not unrelated,
        "workers": len(rows),
        "visible": len(resources),
        "untracked": len(unrelated),
        "untracked_studio": sum(bool(NAME.fullmatch(name or "")) for name in unrelated),
        "counts": dict(states),
        "findings": findings,
    }


def audit(provider, path, inventory):
    """The journal is opened in SQLite read-only mode. No provider changes are possible."""
    result = {"provider": provider, "source": "live" if inventory is None else "snapshot", "ok": False}
    try:
        with closing(Journal(path, readonly=True)) as journal:
            if inventory is None:
                # Check the selection first. Never pin a journal read lock over HTTP.
                if not journal.db.execute("SELECT 1 FROM workers").fetchone() or journal.db.execute(
                    "SELECT 1 FROM workers WHERE provider IS NOT ?", (provider,)
                ).fetchone():
                    raise ValueError("Wrong provider journal")
                journal.db.rollback()
                captured = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                with connect(provider) as api:
                    resources = api.audit_inventory()
            else:
                resources, captured = _snapshot(inventory, provider)
            result.update(_compare(journal, provider, resources, _utc(captured).timestamp()), captured=captured)
    except CatalogError:
        result["error"] = "Check provider configuration, access and inventory completeness"
    except (OSError, sqlite3.Error, TypeError, ValueError, KeyError, OverflowError, RecursionError):
        result["error"] = "Invalid journal or incomplete inventory"
    return result


def _charges(statement, provider):
    from decimal import Decimal

    from blender_budget import units

    data = json.loads(Path(statement).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (
        set(data) != {"provider", "currency", "captured", "charges"}
        or data["provider"] != provider or data["currency"] != "USD"
        or not isinstance(data["charges"], list) or _utc(data["captured"]) > datetime.now(timezone.utc)
    ):
        raise ValueError("Invalid statement")
    charges = {}
    for entry in data["charges"]:
        handle = entry["id"]
        if (
            set(entry) != {"id", "name", "amount_usd", "final"}
            or not HANDLE[provider].fullmatch(handle) or handle in charges
            or not NAME.fullmatch(entry["name"]) or type(entry["final"]) is not bool
            or not re.fullmatch(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,6})?", entry["amount_usd"])
        ):
            raise ValueError("Invalid or repeated receipt")
        charges[handle] = (entry["name"], units(Decimal(entry["amount_usd"])), entry["final"])
    return charges, data["captured"]


def billing(provider, path, statement):
    """Match one cumulative amount per worker. Never settle, mutate or combine snapshots."""
    from blender_budget import exposure

    try:
        charges, captured = _charges(statement, provider)
        with closing(Journal(path, readonly=True)) as journal:
            rows = journal.db.execute(
                """SELECT w.rowid AS ordinal,w.*,p.settled FROM workers w
                   LEFT JOIN worker_prices p ON p.worker=w.id ORDER BY w.rowid"""
            ).fetchall()
        _validate_workers(rows, provider)
        handles = Counter(w["handle"] for w in rows if w["handle"])
        observed = _utc(captured).timestamp()
        matched = 0
        findings = []
        final_count = 0
        over_hold = 0
        for row in rows:
            handle = row["handle"]
            entry = charges.get(handle)
            if not handle:
                if row["state"] == "CLOSED" and row["reserved"] == 0 and row["billed"] == 0:
                    continue
                status = "UNCONFIRMED"
            elif handles[handle] > 1:
                status = "AMBIGUOUS"
            elif entry is None:
                status = "MISSING"
            elif entry[0] != row["id"]:
                status = "MISMATCH"
            else:
                _, amount, final = charges.pop(handle)
                matched += amount
                over_hold += max(0, amount - row["reserved"])
                if row["state"] != "CLOSED":
                    status = "OPEN"
                elif row["ended"] is None or row["ended"] > observed:
                    status = "STALE"
                elif amount < (row["billed"] or 0) or (row["settled"] is not None and amount != row["settled"]):
                    status = "CONFLICT"
                elif amount > row["reserved"]:
                    status = "OVER_HOLD"
                elif not final:
                    status = "PARTIAL"
                else:
                    final_count += 1
                    continue
            findings.append({"worker_row": row["ordinal"], "status": status})
        return {
            "provider": provider, "captured": captured, "currency": "USD",
            "ok": not findings and not charges,
            "committed_usd": sum(map(exposure, rows)) / 1e6,
            "matched_statement_usd": matched / 1e6,
            "over_hold_usd": over_hold / 1e6,
            "final_matches": final_count, "unmatched_charges": len(charges), "findings": findings,
        }
    except (OSError, sqlite3.Error, TypeError, ValueError, KeyError, OverflowError, RecursionError):
        return {"provider": provider, "ok": False, "error": "Invalid journal or USD statement"}
