#!/usr/bin/env python3
"""Assemble hook.mp4, main.mp4 and final.mp4 from the recording, the scene clips and the captions.

  hook  (parts.hook)   generated clip on the top half, the presenter (face crop) on the bottom half
  main  (parts.main)   scene clips full screen, each retimed to its line; the presenter's voice under it
  cta   (parts.cta)    the presenter full screen
Audio-only take (studio step ⓵½): the presenter in the hook and the CTA is their avatar (avatar/hook.mp4,
avatar/cta.mp4, made by avatar.py on the take's own audio); the sound is the uploaded audio.
Captions: the script's own words (storyboard shot text, and script.md [CTA]) laid onto whisper's word timings.
A shot with no clip yet shows its start frame, so the build runs at every stage.

End card: the brand's reel end card (ident + "Follow for more") is added after the CTA in final.mp4 and copied to
out/endcard.mp4 for a hand edit. "endcard": false in config.json leaves it off.

    uv run build.py            # out/final.mp4, out/hook.mp4, out/main.mp4 (main ends with the CTA)
    uv run build.py --hook     # only out/hook.mp4, to review the hook before the main clips exist
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from moviepy import (AudioFileClip, CompositeVideoClip, ImageClip, VideoFileClip, vfx)
from PIL import Image, ImageDraw, ImageFont

HERE = Path.cwd()
AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aac", ".flac", ".ogg", ".opus", ".caf", ".aiff", ".aif"}
W, H, FPS = 1080, 1920, 30
# Burned-in captions are off by default: the presenter adds subtitles in the app they post with.
ENDCARD = Path(__file__).resolve().parents[2] / "brands" / "akshay-tech-core" / "assets" / "endcard" / "reel-follow-9x16.mp4"
CFG = {"faceCropY": 150, "endcard": True, "captions": {"enabled": False, "y": 1300, "hookY": 900, "size": 62, "maxWords": 3, "maxChars": 20}}
if (HERE / "config.json").exists():
    user = json.loads((HERE / "config.json").read_text())
    CFG.update({k: v for k, v in user.items() if k != "captions"})
    CFG["captions"].update(user.get("captions", {}))

FONT_PATHS = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


# Brand font (Archivo, variable: weight then width), from brands/akshay-tech-core/assets/fonts; Arial if missing.
BRAND_FONT = Path(__file__).resolve().parents[2] / "brands" / "akshay-tech-core" / "assets" / "fonts" / "Archivo[wdth,wght].ttf"


def brand_font(size: int, weight: int, width: int):
    if BRAND_FONT.exists():
        f = ImageFont.truetype(str(BRAND_FONT), size)
        f.set_variation_by_axes([weight, width])
        return f
    return None


def font(size: int):
    f = brand_font(size, 800, 100)  # captions: ExtraBold, normal width
    if f:
        return f
    for p in FONT_PATHS:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def cover(clip, w: int, h: int):
    s = max(w / clip.w, h / clip.h)
    c = clip.resized(s)
    return c.cropped(x_center=c.w / 2, y_center=c.h / 2, width=w, height=h)


def pill(text: str, size: int) -> Image.Image:
    f = font(size)
    l, t, r, b = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), text, font=f)
    pad_x, pad_y = int(size * 0.45), int(size * 0.28)
    im = Image.new("RGBA", (r - l + 2 * pad_x, b - t + 2 * pad_y), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(size * 0.35), fill=(20, 20, 20, 210))  # brand caption style A: dark pill
    d.text((pad_x - l, pad_y - t), text, font=f, fill=(243, 240, 232, 255))
    return im


def script_section(name: str) -> str:
    txt = (HERE / "script.md").read_text() if (HERE / "script.md").exists() else ""
    m = re.search(rf"\[{name}\]\s*(.*?)(?=\n\[|\Z)", txt, re.S | re.I)
    return " ".join(m.group(1).split()) if m else ""


def caption_chunks(text: str, a: float, b: float, words: list) -> list:
    """Lay the script words of one window onto whisper's word timings for the same window."""
    sw = text.split()
    ww = [w for w in words if a - 0.05 <= (w["s"] + w["e"]) / 2 < b + 0.05]
    if not sw:
        return []
    starts = []
    for i in range(len(sw)):
        if ww:
            starts.append(max(a, ww[min(len(ww) - 1, i * len(ww) // len(sw))]["s"]))
        else:
            starts.append(a + (b - a) * i / len(sw))
    cap = CFG["captions"]
    chunks, cur, cur_start = [], [], None
    for i, word in enumerate(sw):
        if cur and (len(cur) >= cap["maxWords"] or len(" ".join(cur + [word])) > cap["maxChars"]):
            chunks.append([" ".join(cur), cur_start])
            cur, cur_start = [], None
        if cur_start is None:
            cur_start = starts[i]
        cur.append(word)
    if cur:
        chunks.append([" ".join(cur), cur_start])
    out = []
    for j, (t, s) in enumerate(chunks):
        e = chunks[j + 1][1] if j + 1 < len(chunks) else b
        if e - s > 0.05:
            out.append((t, s, min(e, b)))
    return out


def shot_visual(s: dict, w: int, h: int):
    dur = s["end"] - s["start"]
    # "clipFile" swaps in an edited or borrowed clip (a re-cut, another shot's clip) without touching clips/
    clip_path = HERE / s.get("clipFile", f"clips/{s['id']}.mp4")
    if clip_path.exists():
        v = VideoFileClip(str(clip_path)).without_audio()
        v = v.with_effects([vfx.MultiplySpeed(final_duration=dur)])
    else:
        v = ImageClip(str(HERE / "frames" / f"{s['id']}_start.png")).with_duration(dur)
    return cover(v, w, h).with_start(s["start"]).with_duration(dur)


def main() -> None:
    sb = json.loads((HERE / "storyboard.json").read_text())
    words = json.loads((HERE / "work" / "transcript.json").read_text())["words"]
    audio_mode = Path(sb["recording"]).suffix.lower() in AUDIO_EXT
    rec = (AudioFileClip if audio_mode else VideoFileClip)(str(HERE / sb["recording"]))
    sound = rec if audio_mode else rec.audio
    parts = sb["parts"]
    hook_only = "--hook" in sys.argv
    end = parts["hook"]["end"] if hook_only else min(parts["cta"]["end"], rec.duration)
    layers, caps = [], []

    def presenter(part: str, a: float, b: float):
        """The presenter for one part: the take, or in audio mode the avatar clip made on that part's audio."""
        if not audio_mode:
            return rec.subclipped(a, b).without_audio()
        v = VideoFileClip(str(HERE / "avatar" / f"{part}.mp4")).without_audio()
        if v.duration < b - a:  # hold the last frame rather than cut to black
            v = v.with_effects([vfx.Freeze(t="end", total_duration=b - a + 0.1)])
        return v.subclipped(0, min(b - a, v.duration))

    # hook: generated clip on top, presenter below
    hook_shots = [s for s in sb["shots"] if s["part"] == "hook"]
    hk_a, hk_b = parts["hook"]["start"], parts["hook"]["end"]
    face = presenter("hook", hk_a, hk_b)
    face = face.resized(W / face.w)
    # avatar pictures put the head and the prop lower than a phone take does: 540 shows hair to prop
    y0 = CFG.get("avatarCropY", 540) if audio_mode else CFG["faceCropY"]
    face = face.cropped(x1=0, y1=y0, width=W, height=H // 2).with_start(hk_a).with_position((0, H // 2))
    layers.append(face)
    for s in hook_shots:
        layers.append(shot_visual(s, W, H // 2).with_position((0, 0)))
        caps += [(t, a, b, CFG["captions"]["hookY"]) for t, a, b in caption_chunks(s["text"], s["start"], s["end"], words)]

    # main: full-screen scene clips
    for s in (s for s in sb["shots"] if s["part"] == "main" and not hook_only):
        layers.append(shot_visual(s, W, H).with_position((0, 0)))
        caps += [(t, a, b, CFG["captions"]["y"]) for t, a, b in caption_chunks(s["text"], s["start"], s["end"], words)]

    # cta: presenter full screen
    ca = parts["cta"]["start"]
    if not hook_only:
      layers.append(cover(presenter("cta", ca, end), W, H).with_start(ca))
      caps += [(t, a, b, CFG["captions"]["y"]) for t, a, b in caption_chunks(script_section("CTA"), ca, end, words)]

    if not CFG["captions"].get("enabled"):
        caps = []
    for t, a, b, y in caps:
        im = pill(t, CFG["captions"]["size"])
        path = HERE / "work" / "caps" / f"{abs(hash((t, a))) % 10**10}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        im.save(path)
        layers.append(ImageClip(str(path)).with_start(a).with_duration(b - a).with_position(("center", y - im.height // 2)))

    out = HERE / "out"
    out.mkdir(exist_ok=True)
    final = CompositeVideoClip(layers, size=(W, H)).with_duration(end).with_audio(sound.subclipped(0, end))
    if hook_only:
        final.write_videofile(str(out / "hook.mp4"), fps=FPS, codec="libx264", audio_codec="aac", preset="medium",
                              ffmpeg_params=["-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"], logger=None)
        print(f"wrote {out}/hook.mp4 ({end:.1f}s) · {len(caps)} caption chunks")
        return
    final.write_videofile(str(out / "final.mp4"), fps=FPS, codec="libx264", audio_codec="aac",
                          preset="medium", ffmpeg_params=["-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"], logger=None)
    ec = append_endcard(out / "final.mp4")
    # hook.mp4: only the generated hook clips (no presenter, no sound), timed to the hook's lines, so the presenter
    # can lay out the hook in their own edit; final.mp4 keeps the split-screen hook
    hook_vis = [shot_visual(s, W, H // 2).with_start(s["start"] - hk_a) for s in hook_shots]
    CompositeVideoClip(hook_vis, size=(W, H // 2)).with_duration(hk_b - hk_a).write_videofile(
        str(out / "hook.mp4"), fps=FPS, codec="libx264", audio=False, preset="medium",
        ffmpeg_params=["-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"], logger=None)
    # main.mp4: the main scene clips only (no voice, no CTA), timed to the main lines, for the presenter's own edit
    ma, mb = parts["main"]["start"], parts["main"]["end"]
    main_vis = [shot_visual(s, W, H).with_start(s["start"] - ma) for s in sb["shots"] if s["part"] == "main"]
    CompositeVideoClip(main_vis, size=(W, H)).with_duration(mb - ma).write_videofile(
        str(out / "main.mp4"), fps=FPS, codec="libx264", audio=False, preset="medium",
        ffmpeg_params=["-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"], logger=None)
    # a silent audio track on hook and main: some phone players (iPhone Photos, some Android galleries) refuse a
    # downloaded MP4 that has no audio at all
    for name in ("hook.mp4", "main.mp4"):
        f = out / name
        tmp = f.with_suffix(".tmp.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(f), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "64k", "-shortest",
                        "-movflags", "+faststart", str(tmp)], check=True)
        tmp.replace(f)
    rec_out = out / ("recording.m4a" if audio_mode else "recording.mp4")
    enhance_recording(HERE / sb["recording"], rec_out, audio_only=audio_mode)
    print(f"wrote {out}/final.mp4 ({end + ec:.1f}s{', end card added' if ec else ''}), hook.mp4, main.mp4 (clips, silent), {rec_out.name} (enhanced) · "
          f"{len(caps)} caption chunks")


def loudness(f: Path, last: float = 0) -> float:
    """Integrated loudness (LUFS) of a file's sound, or of its last `last` seconds."""
    tail = ["-sseof", f"-{last}"] if last else []
    m = subprocess.run(["ffmpeg", "-hide_banner", *tail, "-i", str(f), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", m)[-1])


def append_endcard(final: Path) -> float:
    """Add the brand end card after the CTA in final.mp4 and copy it to out/endcard.mp4. Returns its length (0 if off)."""
    if not CFG.get("endcard", True) or not ENDCARD.exists():
        return 0.0
    # the end card sits 2 dB under the CTA just before it (the last 15 s), whatever level the take was recorded at
    gain = loudness(final, 15) - 2 - loudness(ENDCARD)
    tmp = final.with_suffix(".tmp.mp4")
    fit = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={FPS},format=yuv420p,setsar=1"
    aud = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(final), "-i", str(ENDCARD), "-filter_complex",
                    f"[0:v]{fit}[v0];[1:v]{fit}[v1];[0:a]{aud}[a0];[1:a]{aud},volume={gain:.2f}dB[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(final)
    (final.parent / "endcard.mp4").write_bytes(ENDCARD.read_bytes())
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ENDCARD)],
                                capture_output=True, text=True).stdout.strip() or 0)


# speech clean-up for a phone or USB-mic take: rumble cut, noise reduction, less mud, more presence, gentle compression
VOICE_CHAIN = ("highpass=f=80,afftdn=nr=12:nf=-50:tn=1,equalizer=f=220:t=q:w=1:g=-2,"
               "equalizer=f=3500:t=q:w=1.2:g=2.5,acompressor=threshold=-24dB:ratio=2:attack=10:release=200:makeup=1")


def enhance_recording(src: Path, dst: Path, audio_only: bool = False) -> None:
    """The presenter's take with the picture untouched and the voice cleaned and brought to -14 LUFS (two-pass).
    An audio-only take gives an .m4a of the cleaned voice."""
    if dst.exists() and dst.stat().st_mtime > src.stat().st_mtime:
        return  # the take has not changed since it was last cleaned
    # the studio's ✨ Auto already cleaned this take's voice and set it to -14 LUFS: don't clean it twice
    chain = "anull" if (src.parent / "source.enhanced.json").exists() else VOICE_CHAIN
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af",
                        chain + ",loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    j = json.loads(m[m.rindex("{"):m.rindex("}") + 1])
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    maps = ["-map", "0:a"] if audio_only else ["-map", "0:v", "-map", "0:a", "-c:v", "copy"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), *maps, "-af", chain + "," + ln,
                    "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dst)], check=True)


if __name__ == "__main__":
    main()
