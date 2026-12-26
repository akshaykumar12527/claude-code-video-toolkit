"""Offline HD recipe planning. No editor, provider SDK or worker dispatch."""

import hashlib
import json

from stage import ARC_FPS, RENDER_SIZES, number, plan_ranges


def identity(recipe):
    encoded = json.dumps(recipe, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def layout(recipe, files):
    """Validate a pinned design and map each story frame to a native sequence frame."""
    required = {
        "version",
        "files",
        "engine",
        "map",
        "preset",
        "fps",
        "profile",
        "audio",
        "cuts",
        "stop",
        "before",
        "after",
        "setups",
    }
    if not isinstance(recipe, dict) or set(recipe) != required:
        raise ValueError("Expected the complete v1 shot recipe")
    if (
        type(recipe["version"]) is not int
        or recipe["version"] != 1
        or recipe["fps"] != ARC_FPS
        or recipe["profile"] != "hd"
    ):
        raise ValueError("Only v1 HD at 30 fps is supported")
    if not files or files != recipe["files"]:
        raise ValueError("Project dependency missing, added or changed since snapshot")
    for field in ("engine", "map", "audio"):
        if not isinstance(recipe[field], str) or not recipe[field].strip():
            raise ValueError("Missing engine build, map or audio reference")
    preset = recipe["preset"]
    if not isinstance(preset, dict) or set(preset) != {
        "samples",
        "warmup",
        "exposure",
        "colour",
        "channels",
        "seed",
    }:
        raise ValueError("Expected complete HD preset")
    for field, minimum in (("samples", 1), ("warmup", 0), ("seed", 0)):
        if type(preset[field]) is not int or preset[field] < minimum:
            raise ValueError("Invalid sample count, warmup or seed")
    for field in ("exposure", "colour", "channels"):
        if not isinstance(preset[field], str) or not preset[field].strip():
            raise ValueError("Missing image settings")
    cuts, setups = recipe["cuts"], recipe["setups"]
    if (
        not isinstance(cuts, list)
        or not isinstance(setups, dict)
        or not all(
            isinstance(c, list) and len(c) == 2 and isinstance(c[1], str) for c in cuts
        )
    ):
        raise ValueError("Expected story cut pairs and named setups")
    if set(setups) != {label for _, label in cuts}:
        raise ValueError("Cuts must match declared setups")
    starts = {}
    for label, setup in setups.items():
        if (
            not label.strip()
            or not isinstance(setup, dict)
            or set(setup) != {"start", "sequence", "camera", "action", "history"}
        ):
            raise ValueError("Incomplete setup")
        if setup["history"] != "independent":
            raise ValueError("Only independent setups can be distributed")
        for field in ("sequence", "camera", "action"):
            if not isinstance(setup[field], str) or not setup[field].strip():
                raise ValueError("Missing sequence, camera or source action")
        starts[label] = setup["start"]
    stop = recipe["stop"]
    ranges = plan_ranges(cuts, starts, stop, recipe["before"], recipe["after"])
    frames = []
    used = {label: [] for label in setups}
    for (first, label), (end, _) in zip(cuts, cuts[1:] + [[stop, None]]):
        for story in range(first, end):
            source = story - starts[label]
            used[label].append(source)
            frames.append(
                dict(
                    story=story,
                    setup=label,
                    source=source,
                    index=source - ranges[label][0],
                )
            )
    jobs = {}
    for label, (first, end) in ranges.items():
        selected = used[label]
        span = selected[-1] - selected[0] + 1
        jobs[label] = dict(
            first=first,
            stop=end,
            rendered=end - first,
            selected=len(selected),
            handles=end - first - span,
            unused=span - len(selected),
        )
    return dict(
        render_id=identity(recipe),
        resolution=RENDER_SIZES["hd"],
        fps=ARC_FPS,
        frames=frames,
        jobs=jobs,
    )


def compare(plan, provider, hourly, staging, seconds_per_frame, ancillary):
    """Balance whole setups longest first. Each worker exits after its last setup."""
    number(hourly, 0.000001, 10000)
    number(staging, 0, 86400)
    number(seconds_per_frame, 0.000001, 86400)
    number(ancillary, 0, 100000)
    jobs = plan["jobs"]
    order = sorted(jobs, key=lambda key: (-jobs[key]["rendered"], key))
    unit = seconds_per_frame * hourly / 3600
    costs = {}
    for kind in ("selected", "handles", "unused"):
        count = sum(job[kind] for job in jobs.values())
        costs[kind] = dict(frames=count, usd=count * unit)
    scenarios = []
    for count in range(1, min(2, len(jobs)) + 1):
        workers = [dict(setups=[], frames=0) for _ in range(count)]
        for label in order:
            worker = min(workers, key=lambda w: w["frames"])
            worker["setups"].append(label)
            worker["frames"] += jobs[label]["rendered"]
        for worker in workers:
            worker["seconds"] = staging + worker["frames"] * seconds_per_frame
        stage_cost = count * staging * hourly / 3600
        total = sum(v["usd"] for v in costs.values()) + stage_cost + count * ancillary
        scenarios.append(
            dict(
                workers=workers,
                elapsed_seconds=max(w["seconds"] for w in workers),
                staging_usd=stage_cost,
                ancillary_usd=count * ancillary,
                total_usd=total,
                usd_per_delivered_frame=total / len(plan["frames"]),
            )
        )
    return dict(
        **plan,
        provider=provider,
        provisioning_enabled=False,
        assumptions=dict(
            hourly_usd=hourly,
            staging_seconds=staging,
            seconds_per_frame=seconds_per_frame,
            ancillary_usd_per_worker=ancillary,
            source="operator supplied, provisional",
        ),
        render_costs=costs,
        scenarios=scenarios,
    )


def summary(report):
    lines = [
        f"Offline HD plan for {report['provider']} (provisional USD)",
        f"Render ID {report['render_id']}",
    ]
    for name, part in report["render_costs"].items():
        lines.append(f"{name} {part['frames']} frames, ${part['usd']:.6f}")
    for case in report["scenarios"]:
        groups = " / ".join(",".join(w["setups"]) for w in case["workers"])
        lines.append(
            f"{len(case['workers'])} worker(s) [{groups}] "
            f"{case['elapsed_seconds']:.2f}s, ${case['total_usd']:.6f}, "
            f"${case['usd_per_delivered_frame']:.8f} per delivered frame"
        )
    return "\n".join(lines)
