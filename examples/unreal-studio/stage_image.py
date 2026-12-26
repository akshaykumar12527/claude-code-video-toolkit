"""Private, single-writer staging for Epic's pinned dev-slim-5.9.0 image.

Run only on an authorised, disposable Linux worker with a private volume.
This script never extracts or executes engine code.
"""

import argparse
import base64
import hashlib
import http.client
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PIN = "24aec43b98e8adce5608901e80f7ae69c1374ff897cc9be93110b8117f49211d"
API = "https://ghcr.io/v2/epicgames/unreal-engine/"
TOKEN = "https://ghcr.io/token?service=ghcr.io&scope=repository:epicgames/unreal-engine:pull"
BLOCK = 4 * 1024 * 1024


def report(**data):
    print(json.dumps(data), flush=True)


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise ValueError("Require HTTPS")
        # A CDN redirect gets no registry credentials.
        target = urllib.request.Request(newurl)
        if req and req.has_header("Range"):
            target.add_header("Range", req.get_header("Range"))
        return target


def fetch(url, auth, accept="application/json", offset=0):
    request = urllib.request.Request(url, headers={"Accept": accept})
    if offset:
        request.add_header("Range", f"bytes={offset}-")
    request.add_unredirected_header("Authorization", auth)
    return urllib.request.build_opener(Redirect).open(request, timeout=90)


def authorize(username, password):
    pair = base64.b64encode(f"{username}:{password}".encode()).decode()
    with fetch(TOKEN, "Basic " + pair) as response:
        return "Bearer " + json.loads(response.read(65536))["token"]


def verified(path, size, sha):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as src:
        h = hashlib.sha256()
        for chunk in iter(lambda: src.read(BLOCK), b""):
            h.update(chunk)
        return h.hexdigest() == sha


def transfer(src, dest, size, sha):
    h = hashlib.sha256()
    total = 0
    with dest.open("wb") as out:
        while chunk := src.read(BLOCK):
            total += len(chunk)
            if total > size:
                raise ValueError("Oversized blob")
            h.update(chunk)
            out.write(chunk)
    if total != size or h.hexdigest() != sha:
        raise ValueError("Incomplete or corrupt blob")


def receive(src, part, size, offset):
    """Continue an interrupted request only if the remote range matches exactly."""
    if offset and (
        src.status != 206
        or src.headers.get("Content-Range") != f"bytes {offset}-{size - 1}/{size}"
    ):
        report(invalid_range=True, offset=offset)
        raise ValueError("Unexpected range")
    total = offset
    with part.open("ab" if offset else "wb") as out:
        while chunk := src.read(BLOCK):
            total += len(chunk)
            if total > size:
                raise ValueError("Oversized blob")
            out.write(chunk)
    if total < size:
        report(short_read=total, expected=size)
        raise http.client.IncompleteRead(b"", size - total)


def stage(folder, username, password, largest_first=False):
    auth = authorize(username, password)
    with fetch(
        API + "manifests/sha256:" + PIN,
        auth,
        "application/vnd.docker.distribution.manifest.v2+json",
    ) as response:
        raw = response.read(1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Unexpected manifest")
    manifest = json.loads(raw)
    blobs = [manifest["config"], *manifest["layers"]]
    order = list(enumerate(blobs, 1))
    if largest_first:
        order.sort(key=lambda pair: pair[1]["size"], reverse=True)
    folder.mkdir(exist_ok=True)
    if folder.is_symlink():
        raise ValueError("Linked cache directory")
    total = 0
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as work:
        part = Path(work) / "blob"
        for i, blob in order:
            sha = blob["digest"].removeprefix("sha256:")
            size = blob["size"]
            target = folder / sha
            if target.exists() or target.is_symlink():
                if not verified(target, size, sha):
                    raise ValueError("Corrupt cache object, use a fresh destination")
                report(reused=i, size=size)
                continue
            if shutil.disk_usage(work).free < size + 1024**3:
                raise RuntimeError("Insufficient temporary disk")
            report(downloading=i, size=size)
            for attempt in range(4):
                try:
                    offset = part.stat().st_size if part.exists() else 0
                    if offset:
                        report(resuming=i, offset=offset)
                    with fetch(API + "blobs/sha256:" + sha, auth, "*/*", offset) as src:
                        receive(src, part, size, offset)
                    if not verified(part, size, sha):
                        report(digest_mismatch=i)
                        raise ValueError("Corrupt download")
                    break
                except urllib.error.HTTPError as error:
                    if attempt == 3 or error.code not in (401, 429, 500, 502, 503, 504):
                        raise
                    delay = max(
                        10 * 2**attempt, int(error.headers.get("Retry-After", "0"))
                    )
                    report(
                        http=error.code,
                        backoff_s=delay,
                        origin="registry"
                        if urllib.parse.urlsplit(error.url).hostname == "ghcr.io"
                        else "download",
                    )
                    time.sleep(delay)
                    if error.code == 401:
                        auth = authorize(username, password)
                except (
                    TimeoutError,
                    ConnectionError,
                    http.client.IncompleteRead,
                    urllib.error.URLError,
                ):
                    if attempt == 3:
                        raise
                    time.sleep(10 * 2**attempt)
            report(writing=i, size=size)
            with part.open("rb") as src, target.open("xb") as out:
                shutil.copyfileobj(src, out, length=BLOCK)
            part.unlink()
            if not verified(target, size, sha):
                raise ValueError("Cache verification failed")
            total += size
            report(
                verified=i,
                copied_bytes=total,
                seconds=round(time.monotonic() - start, 2),
            )
    index = folder / "manifest.json"
    if not index.exists():
        with index.open("xb") as out:
            out.write(raw)
    if not verified(index, len(raw), PIN):
        raise ValueError("Manifest readback failed")
    report(complete=True, blobs=len(blobs), new_bytes=total, unreal_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mount", type=Path, required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument(
        "--largest-first",
        action="store_true",
        help="Test the biggest layer before reading the rest of the cache",
    )
    args = parser.parse_args()
    secret = os.environ.pop("EPIC_PULL_TOKEN", "")
    if (
        not secret
        or secret.startswith("{{")
        or not args.mount.is_mount()
        or args.mount.resolve() == Path("/")
    ):
        report(error="Require a mounted private volume and EPIC_PULL_TOKEN")
        return 1
    try:
        stage(args.mount / ("epic-" + PIN), args.username, secret, args.largest_first)
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        TypeError,
        http.client.HTTPException,
    ) as exc:
        # Never include a redirect URL, request, provider response or credential.
        report(error=type(exc).__name__, http=getattr(exc, "code", None))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
