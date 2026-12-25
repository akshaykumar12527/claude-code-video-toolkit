"""Write and verify small, local portrait downloads with one settings file and named media."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path


def _name(value):
    """Use one plain component for the folder and for each picture or film."""
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}", value)
        or value.endswith(".")
        or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", value.partition(".")[0].upper())
    ):
        raise ValueError(f"Choose a simple file or folder name for {value!r}")
    return value


def _members(path, settings, media):
    if path.suffix.lower() != ".zip" or not media:
        raise ValueError("Choose a ZIP filename and at least one media file")
    folder = _name(path.stem) + "/"
    raw = json.dumps(settings, indent=2, ensure_ascii=False, allow_nan=False)
    if not isinstance(settings, dict) or json.loads(raw) != settings:
        raise ValueError("Supply a JSON object with string keys and ordinary JSON values")
    members = {folder + "settings.json": (raw + "\n").encode("utf-8")}
    used = {"settings.json"}
    for name, data in media.items():
        key = _name(name).lower()
        if key in used or not isinstance(data, bytes) or not data:
            raise ValueError("Give each file a distinct name and nonempty bytes")
        members[folder + name] = data
        used.add(key)
    return members


def check_bundle(path, settings, media):
    """Check our own download against the exact settings and media used for its review."""
    path = Path(path)
    expected = _members(path, settings, media)
    with zipfile.ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(expected):
            raise ValueError("Missing, repeated or unexpected files in the download")
        for name, data in expected.items():
            saved = archive.read(name)
            if name == path.stem + "/settings.json" and json.loads(saved) != settings:
                raise ValueError("Settings changed in the download")
            if saved != data:
                raise ValueError(f"Contents changed in {name}")


def save_bundle(path, settings, media):
    """Create one new ZIP from a JSON object and a mapping of filename to bytes."""
    path = Path(path)
    members = _members(path, settings, media)
    # Reserve the name before handling errors. Never remove an existing file.
    output = path.open("xb")
    try:
        with output, zipfile.ZipFile(output, "w") as archive:
            for name, data in members.items():
                archive.writestr(zipfile.ZipInfo(name), data)
        check_bundle(path, settings, media)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path
