"""One bounded U9 camera range. No provider credentials or network access."""

import json
from pathlib import Path
import re
import subprocess
import sys
import time
import zlib

import pair_pixels as px

SIZE = 24 * 24 * 4
WIDTH = len(px.BOXES)
COUNT = 30


def shot(n):
    """Alternate two verified arcs. Avoid the wide frames obscured by the insert."""
    if type(n) is not int or not 0 <= n < 60:
        raise ValueError("Invalid shot index")
    i = n // 2
    if n % 2:
        label, start = "next", (i * 37) % 121
    else:
        choices = list(range(0, 63, 3)) + list(range(100, 118, 2))
        label, start = "wide", choices[(i * 11) % len(choices)]
    return label, start, start + (150 if n % 2 else 0)


def bounds(n):
    start = shot(n)[1]
    # Starting partway through the arc failed the reference pixel gate.
    return [0, min(150, start + COUNT + 2)]


def encode(image, reference):
    current = px.tiles(image)
    if len(reference) != len(current):
        raise ValueError("Wrong baseline size")
    mask = bytearray(WIDTH)
    parts = []
    for j, box in enumerate(px.BOXES):
        i = j * 4
        if reference[i:i + 4] != current[i:i + 4]:
            mask[j] = 1
            parts.append(image.crop(box).tobytes())
    return bytes(mask) + b"".join(parts)


def decode(frame, payload, expected):
    mask = payload[:WIDTH]
    if len(mask) != WIDTH or max(mask) > 1 or len(payload) != WIDTH + SIZE * sum(mask):
        raise ValueError("Bad patch")
    offset = WIDTH
    for flag, box in zip(mask, px.BOXES):
        if flag:
            frame.paste(px.Image.frombytes("RGBA", (24, 24), payload[offset:offset+SIZE]), box)
            offset += SIZE
    if px.fingerprint(frame) != expected:
        raise ValueError("Reconstructed frame differs")
    return sum(mask)


def memory(pid):
    fields = Path(f"/proc/{pid}/status").read_text().splitlines()
    rss = int(next(line.split()[1] for line in fields if line.startswith("VmRSS:")))
    gpu = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        text=True,
    )
    return dict(rss_kib=rss, gpu_mib=int(gpu.strip()))


def render(token, index, arc):
    import unreal_controller as studio

    if not re.fullmatch("[a-f0-9]{32}", token) or not re.fullmatch("Arc_[a-f0-9]{10}", arc):
        raise ValueError("Invalid request")
    label, start, story = shot(index)
    low, high = bounds(index)
    root = Path("/home/ue4/film")
    pid = studio.read(root / "session.json")["pid"]
    before = memory(pid)
    begin = time.time()
    receipt = studio.request(root, "render", sequence=arc, profile="hd",
                             bounds=[low, high], timeout=300)
    end = time.time()
    if receipt["frames"] != high - low:
        raise ValueError("Incorrect render count")
    folder = Path(receipt["directory"])
    frames = []
    data = bytearray()
    with Path(__file__).with_name("warm.tiles").open("rb") as tiles:
        tiles.seek(story * WIDTH * 4)
        for i in range(low, high):
            image = px.load(folder / f"shot_{i:04}.png")
            if start <= i < start + COUNT:
                patch = zlib.compress(encode(image, tiles.read(WIDTH * 4)), 1)
                frames.append([i, len(patch), px.fingerprint(image)])
                data.extend(patch)
    if studio.read(root / "session.json")["pid"] != pid:
        raise RuntimeError("Editor changed")
    record = dict(token=token, index=index, arc=arc, label=label, bounds=[low, high],
                  pid=pid, before=before, after=memory(pid), begin=begin, end=end,
                  queue_s=receipt["elapsed_s"], packed=time.time(), frames=frames)
    with Path(token + ".bin").open("xb") as out:
        out.write(json.dumps(record).encode() + b"\n")
        out.write(data)


if __name__ == "__main__":
    render(sys.argv[1], int(sys.argv[2]), sys.argv[3])
