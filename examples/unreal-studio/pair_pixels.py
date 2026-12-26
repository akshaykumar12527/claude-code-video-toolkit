"""Lossless HD reference re-render transfer. Hash the entire decoded RGBA frame."""

import base64
import hashlib
from pathlib import Path
import sys
import time
import zlib

from PIL import Image

BOXES = [(x, y, x + 24, y + 24) for y in range(0, 1080, 24) for x in range(0, 1920, 24)]
BOUNDS = {"wide": (0, 150), "next": (0, 150), "detail": (86, 102)}


def selection(label):
    first, stop = BOUNDS[label]
    for i in range(first, stop):
        if label == "wide" and 92 <= i < 100 or label == "detail" and not 92 <= i < 100:
            continue
        yield i, i + 150 if label == "next" else i


def load(path):
    with Image.open(path) as frame:
        if (
            frame.format != "PNG"
            or frame.mode != "RGBA"
            or frame.size != (1920, 1080)
            or frame.is_animated
        ):
            raise ValueError("Unexpected HD frame")
        frame.load()
        return frame.copy()


def fingerprint(frame):
    return hashlib.sha256(frame.tobytes()).hexdigest()


def tiles(frame):
    # A short digest can only trigger a failed reconstruction. Full SHA checks follow.
    return b"".join(
        zlib.crc32(frame.crop(box).tobytes()).to_bytes(4, "big") for box in BOXES
    )


def changes(label, root, record):
    mask = bytearray()
    for i, story in selection(label):
        local = tiles(load(root / f"{story:06}.png"))
        remote = base64.b64decode(record[str(i)]["tiles"], validate=True)
        if len(local) != len(remote):
            raise ValueError("Bad tile manifest")
        mask.extend(
            local[j : j + 4] != remote[j : j + 4] for j in range(0, len(local), 4)
        )
    return bytes(mask)


def patch(label, folder, mask):
    if len(mask) != len(list(selection(label))) * len(BOXES):
        raise ValueError("Bad tile count")
    result = bytearray()
    for offset, (i, _) in enumerate(selection(label)):
        flags = mask[offset * len(BOXES) : (offset + 1) * len(BOXES)]
        if any(flags):
            image = load(folder / f"shot_{i:04}.png")
            for flag, box in zip(flags, BOXES):
                if flag:
                    result.extend(image.crop(box).tobytes())
    return zlib.compress(result, 1)


def reconstruct(label, root, dest, record, mask, data):
    expected = sum(mask) * 24 * 24 * 4
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data, expected + 1)
    if not decoder.eof or decoder.unused_data or len(raw) != expected:
        raise ValueError("Invalid patch")
    flags = iter(mask)
    cursor = 0
    for i, story in selection(label):
        frame = load(root / f"{story:06}.png")
        for box in BOXES:
            if next(flags):
                end = cursor + 24 * 24 * 4
                frame.paste(Image.frombytes("RGBA", (24, 24), raw[cursor:end]), box)
                cursor = end
        if fingerprint(frame) != record[str(i)]["sha"]:
            raise ValueError("Worker frame digest mismatch")
        frame.save(dest / f"shot_{i:04}.png", compress_level=1)


def main(token, label, operation, value):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import unreal_controller as studio

    project = Path("/home/ue4/film")
    if operation == "render":
        first, stop = BOUNDS[label]
        begin = time.time()
        receipt = studio.request(
            project,
            "render",
            sequence=value,
            profile="hd",
            bounds=[first, stop],
            timeout=600,
        )
        end = time.time()
        folder = Path(receipt["directory"])
        if receipt["frames"] != stop - first:
            raise ValueError("Bad count")
        frames = {}
        wanted = dict(selection(label))
        for i in range(first, stop):
            image = load(folder / f"shot_{i:04}.png")
            if i in wanted:
                frames[str(i)] = dict(
                    sha=fingerprint(image),
                    tiles=base64.b64encode(tiles(image)).decode(),
                )
        studio.write(
            Path(token + ".json"),
            dict(
                token=token,
                label=label,
                arc=value,
                start=begin,
                end=end,
                queue_s=receipt["elapsed_s"],
                directory=str(folder),
                frames=frames,
            ),
        )
    elif operation == "patch":
        receipt = studio.read(Path(token + ".json"))
        mask = zlib.decompress(base64.b64decode(value, validate=True))
        data = patch(label, Path(receipt["directory"]), mask)
        Path(token + ".bin").write_bytes(data)
    else:
        raise ValueError("Unknown operation")


if __name__ == "__main__":
    main(*sys.argv[1:])
