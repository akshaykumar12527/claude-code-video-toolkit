"""Build and decode an offline U9 milestone from verified shot folders."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import numpy as np

from warm_client import ROOT, c, verify, w


def check_sound(samples, count):
    if abs(len(samples) - count * 48000) > 1600:
        raise ValueError("Unexpected audio duration")
    hits = np.where(np.abs(samples.astype(float)) > 3000)[0]
    starts = hits[np.r_[True, np.diff(hits) > 1600]] if hits.size else []
    if len(starts) != count - 1:
        raise ValueError("Missing or extra cues")
    error = max(abs(starts / 1600 - np.arange(1, count) * 30))
    if error > 1:
        raise ValueError("Cue outside one frame")
    return float(error)


def inspect_movie(movie, count):
    info = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v", "-count_frames",
        "-show_entries", "stream=width,height,avg_frame_rate,nb_read_frames,start_time",
        "-of", "json", str(movie)])
    stream, = json.loads(info)["streams"]
    if (stream["width"], stream["height"], stream["avg_frame_rate"],
            int(stream["nb_read_frames"]), float(stream["start_time"])) != (
            1920, 1080, "30/1", count * 30, 0):
        raise ValueError("Unexpected movie")
    decode = ["ffmpeg", "-v", "error", "-xerror", "-i", str(movie)]
    audio = subprocess.check_output(decode + [
        "-map", "0:a:0", "-af", "aresample=48000:async=1:first_pts=0",
        "-ac", "1", "-f", "s16le", "-"])
    error = check_sound(np.frombuffer(audio, dtype="<i2"), count)
    raw = subprocess.check_output(decode + [
        "-map", "0:v:0", "-vf", "scale=160:90", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(count * 30, -1)
    diffs = np.array([np.abs(a.astype(np.int16) - b).mean()
                      for a, b in zip(frames, frames[1:])])
    cuts = np.arange(1, count) * 30 - 1
    minimum = float(min(diffs[cuts]))
    maximum = float(max(np.delete(diffs, cuts)))
    if minimum <= maximum:
        raise ValueError(f"Indistinct cuts ({minimum}, {maximum})")
    return dict(cuts=len(cuts), min_cut=minimum, max_inside=maximum, cue_error_frames=error)


def receipts(count):
    job = c.read(ROOT / "job.json")
    rows = []
    for index in range(count):
        folder = ROOT / f"{index:02}"
        claim = c.read(folder.with_suffix(".json"))
        if claim["name"] != job["name"]:
            raise ValueError("Invalid lease")
        arc = job["inputs"]["arcs"][w.shot(index)[0]]
        rows.append(verify(folder, claim["token"], index, arc))
    if len({r["pid"] for r in rows}) != 1 or len({r["token"] for r in rows}) != count:
        raise ValueError("Expected distinct requests in one editor")
    return rows


def deliver(count):
    if any((ROOT / f"series-{count}.{ext}").exists() for ext in ("mp4", "json")):
        raise FileExistsError("Preserve existing delivery evidence")
    start = time.time()
    receipts(count)
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        stage = Path(temp)
        for i in range(count * 30):
            os.link(ROOT / f"{i//30:02}" / f"{i%30:02}.png", stage / f"{i:06}.png")
        samples = np.zeros(count * 48000, dtype="<i2")
        for i in range(48000, len(samples), 48000):
            samples[i:i+800] = 10000 * np.sin(np.arange(800) * 2 * np.pi * 1200 / 48000)
        movie = stage / "series.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-framerate", "30",
            "-i", str(stage / "%06d.png"), "-f", "s16le", "-ar", "48000",
            "-ac", "1", "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags",
            "+faststart", str(movie)], input=samples.tobytes(), check=True)
        checks = inspect_movie(movie, count)
        checks.update(sha256=c.digest(movie), started=start, finished=time.time())
        movie.rename(ROOT / f"series-{count}.mp4")
        c.write(ROOT / f"series-{count}.json", checks)
        print(count, checks["finished"] - start, checks["cuts"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("count", type=int, choices=(10, 30, 60))
    deliver(parser.parse_args().count)
