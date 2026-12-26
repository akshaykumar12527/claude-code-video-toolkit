"""Offline v1 Blender batch jobs. No bpy, provider clients or credential loading."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
import re
from uuid import UUID, uuid4


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _require(ok, label):
    if not ok:
        raise ValueError(f"Invalid or missing {label}")


def _fields(obj, label, required, optional=""):
    keys = set(required.split())
    _require(isinstance(obj, dict) and keys <= obj.keys() <= keys.union(optional.split()), label)


def _text(value):
    return isinstance(value, str) and value.strip() and value.isprintable()


def _integer(value, label, minimum=1, maximum=2**63 - 1):
    _require(type(value) is int and minimum <= value <= maximum, label)


def _number(value, label, *, allow_zero=False):
    _require(type(value) in (float, int) and 0 <= value <= 2**63 - 1
             and math.isfinite(value) and (allow_zero or value > 0), label)
    return float(value) if value else 0.0


def _utc(value):
    _require(_text(value) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value), "UTC timestamp")
    return datetime.fromisoformat(value[:-1] + "+00:00")


def _digest(value):
    _require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "SHA256")


ASSET_SUFFIXES = (
    ".blend", ".png", ".jpg", ".jpeg", ".exr", ".hdr", ".webp", ".tif", ".tiff",
    ".ttf", ".otf", ".abc", ".vdb", ".mdd", ".pc2", ".bphys", ".obj", ".ply", ".stl",
)


def _inputs(inputs):
    _fields(inputs, "inputs", "scene blend files source_sha256 toolkit_revision compiler_version "
            "blender_version blender_build image_sha256 independence")
    for key in ("scene", "toolkit_revision", "compiler_version", "blender_version", "blender_build"):
        _require(_text(inputs[key]), key)
    _require(inputs["independence"] in ("independent", "baked"), "independence")
    _digest(inputs["source_sha256"])
    _digest(inputs["image_sha256"])
    files = inputs["files"]
    blend = inputs["blend"]
    _require(isinstance(files, dict) and _text(blend) and blend.endswith(".blend") and blend in files,
             "compiled blend")
    for name, digest in files.items():
        _require(_text(name) and not any(c in name for c in ":\\")
                 and all(part not in ("", ".", "..") for part in name.split("/")), "asset path")
        _require(name.lower().endswith(ASSET_SUFFIXES),
                 "supported asset")
        _digest(digest)


def _picture(picture):
    _fields(picture, "picture", "engine fps resolution scale samples adaptive threshold seed animated_seed "
            "denoiser view look exposure gamma alpha motion_blur format depth shots", "exposure_by_frame")
    _require(picture["engine"] == "CYCLES" and picture["format"] == "PNG", "Cycles PNG settings")
    _require(picture["depth"] in (8, 16) and type(picture["depth"]) is int, "depth")
    # Blender 5.3 RNA hard limits. Refuse values Blender would silently clamp.
    _integer(picture["fps"], "fps", maximum=32767)
    _integer(picture["scale"], "scale", maximum=32767)
    _integer(picture["samples"], "samples", maximum=16_777_216)
    _integer(picture["seed"], "seed", 0, 2**31 - 1)
    for key in ("alpha", "motion_blur", "adaptive", "animated_seed"):
        _require(type(picture[key]) is bool, key)
    for key in ("view", "look"):
        _require(_text(picture[key]), key)
    _require(picture["denoiser"] in ("NONE", "OPENIMAGEDENOISE", "OPTIX"), "denoiser")
    picture["threshold"] = _number(picture["threshold"], "threshold", allow_zero=True)
    _require(picture["threshold"] <= 1, "threshold")
    picture["gamma"] = _number(picture["gamma"], "gamma", allow_zero=True)
    _require(picture["gamma"] <= 5, "gamma")
    exposure = picture["exposure"]
    _require(type(exposure) in (int, float) and -32 <= exposure <= 32, "exposure")
    picture["exposure"] = float(exposure) if exposure else 0.0
    size = picture["resolution"]
    _require(isinstance(size, list) and len(size) == 2, "resolution")
    for dimension in size:
        _integer(dimension, "dimension", 4, 65536)
        _require(dimension * picture["scale"] >= 100, "scaled dimension")

    shots = picture["shots"]
    _require(isinstance(shots, list) and shots, "shots")
    previous, seen = 0, set()
    for shot in shots:
        _fields(shot, "shot", "id camera frames built_only")
        sid = shot["id"]
        _require(_text(sid) and sid not in seen and sid not in (".", "..")
                 and not any(c in sid for c in ":/\\"), "unique shot ID")
        seen.add(sid)
        _require(_text(shot["camera"]) and type(shot["built_only"]) is bool, "shot camera or flag")
        span = shot["frames"]
        _require(isinstance(span, list) and len(span) == 2, "shot span")
        first, last = span
        _integer(first, "shot start")
        _integer(last, "shot end")
        _require(first == previous + 1 and first <= last <= 1_048_574, "contiguous Blender shot range")
        previous = last

    overrides = picture.get("exposure_by_frame", {})
    _require(isinstance(overrides, dict), "animated exposure")
    for key, value in overrides.items():
        _require(isinstance(key, str) and re.fullmatch(r"[1-9][0-9]{0,6}", key)
                 and int(key) <= previous, "exposure frame")
        _require(type(value) in (float, int) and -32 <= value <= 32, "frame exposure")
        overrides[key] = float(value) if value else 0.0


def _execution(options, created):
    _fields(options, "execution", "destination backends vram_gib cpu_cores ram_gib sensitivity providers "
            "regions strategy max_workers batch_size max_hourly_usd budget_usd project_budget_usd "
            "max_seconds provision_seconds idle_seconds lease_seconds max_retries", "gpu deadline")
    _require(_text(options["destination"]), "destination")
    _require(options["sensitivity"] in ("public", "private"), "sensitivity")
    _require(options["strategy"] in ("manual", "balanced", "cheapest", "fastest"), "strategy")
    local = options["providers"] == [] and options["regions"] == []
    for key in ("providers", "regions", "backends"):
        if local and key != "backends":
            continue
        items = options[key]
        _require(isinstance(items, list) and items and all(map(_text, items))
                 and len(set(items)) == len(items), key)
    _require(set(options["backends"]) <= {"OPTIX", "CUDA"}, "GPU backends")
    if "gpu" in options or options["strategy"] == "manual":
        _require(_text(options.get("gpu")), "GPU model")
    if options["strategy"] == "manual":
        _require(len(options["providers"]) == 1, "manual provider")
    for key in ("max_workers", "batch_size", "max_seconds", "provision_seconds", "idle_seconds", "lease_seconds"):
        _integer(options[key], key)
    _integer(options["max_retries"], "max_retries", 0)
    for key in ("vram_gib", "cpu_cores", "ram_gib", "max_hourly_usd", "budget_usd", "project_budget_usd"):
        if local and key.endswith("_usd"):
            _number(options[key], key, allow_zero=True)
            _require(options[key] == 0, "local spending limit")
        else:
            _number(options[key], key)
    _require(options["budget_usd"] <= options["project_budget_usd"], "project budget")
    if "deadline" in options:
        _require(_utc(options["deadline"]) > created, "deadline")


@dataclass(frozen=True)
class RenderJob:
    """Load a persisted JSON string or resolve a compiler report with explicit final settings."""

    json_text: str
    picture_hash: str = field(init=False)

    def __post_init__(self):
        doc = json.loads(self.json_text, object_pairs_hook=_unique)
        _fields(doc, "job", "version id created project inputs picture frames execution")
        _require(type(doc["version"]) is int and doc["version"] == 1, "job version")
        _require(_text(doc["id"]) and str(UUID(doc["id"])) == doc["id"], "job UUID")
        _require(_text(doc["project"]), "project")
        _inputs(doc["inputs"])
        _picture(doc["picture"])
        _execution(doc["execution"], _utc(doc["created"]))
        frames = doc["frames"]
        _require(isinstance(frames, list) and frames, "requested frames")
        shots = iter(doc["picture"]["shots"])
        shot = next(shots)
        previous = 0
        for frame in frames:
            _integer(frame, "frame")
            _require(previous < frame, "ascending unique frames")
            while frame > shot["frames"][1]:
                shot = next(shots, None)
                _require(shot is not None, "frame within scene")
            _require(not shot["built_only"], "renderable frame")
            previous = frame
        visual = {key: doc[key] for key in ("version", "inputs", "picture")}
        object.__setattr__(self, "picture_hash", hashlib.sha256(_canonical(visual).encode()).hexdigest())
        object.__setattr__(self, "json_text", _canonical(doc))

    def to_dict(self):
        """Return a detached copy. The validated document remains immutable."""
        return json.loads(self.json_text)

    @classmethod
    def resolve(cls, checks, *, project, inputs, settings, execution, frames=None):
        """Use checks.json for the timeline. Supply render-mode settings separately."""
        _require(all(isinstance(x, dict) for x in (checks, settings, inputs)), "compiler inputs")
        _require(checks.get("passed") is True, "passing scene checks")
        _require(checks.get("blender") == inputs.get("blender_version"), "Blender version match")
        timeline_keys = ("fps", "resolution", "alpha", "engine", "shots")
        _require(all(k in checks and k not in settings for k in timeline_keys), "compiler fields")
        picture = {**settings, **{k: checks[k] for k in timeline_keys}}
        _require(isinstance(checks["shots"], list), "compiler shots")
        shots = []
        for report in checks["shots"]:
            _require(isinstance(report, dict) and report.get("passed") is True, "passing shot")
            shots.append(dict(id=report.get("id"), camera=report.get("camera", report.get("id")),
                              frames=report.get("frames"), built_only=report.get("built_only", False)))
        picture["shots"] = shots
        _picture(picture)
        _integer(checks.get("frames"), "compiler frame count")
        _require(shots[-1]["frames"][1] == checks["frames"], "full timeline coverage")
        if frames is None:
            frames = [n for s in shots if not s["built_only"]
                      for n in range(s["frames"][0], s["frames"][1] + 1)]
        return cls(_canonical(dict(version=1, id=str(uuid4()), project=project,
                                   created=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                                   inputs=inputs, picture=picture, frames=frames, execution=execution)))
