#!/usr/bin/env python3
"""The presenter's avatar for the hook and the CTA, when they upload only the audio of the script.

Runs before the scenes (studio step ⓵½), so the presenter sees the avatar before anything else is made and can
record themselves instead. Inputs: recording/source.<audio> (the take), recording/avatar.<img> (their photo),
storyboard.json "parts" (where the hook and the CTA are in the audio).

    uv run avatar.py check                 # photo and audio: size, sharpness, light; cuts avatar/hook.wav, cta.wav
    uv run avatar.py frames [hook cta]     # ChatGPT image edits of the photo -> avatar/<name>_start.png
    uv run avatar.py pod-check             # the pod has the avatar nodes, models and the LatentSync worker
    uv run avatar.py clips [hook cta]      # on the pod -> avatar/<name>.mp4 (1080x1920, 25 fps, the take's audio)

Prompts for the start pictures live in avatar/avatar.json ([{"name": "hook", "prompt": "..."}, ...]); the agent
writes the hook one per video (the topic's prop in the presenter's hand). Missing entries use the defaults below.

Clip pipeline, one part at a time on the pod (method and test results in the README, "Avatar"):
  1 Wan 2.2-S2V 14B fp8 + 4-step lightx2v LoRA, 720x1280, 16 fps, then RIFE 4.9 to 32 fps   (ComfyUI)
  2 LatentSync 1.6 redraws the mouth from the audio (Whisper, so Hinglish syncs), 25 fps      (worker on the pod)
  3 SeedVR2 3B upscale to 1080x1920                                                           (ComfyUI)
No colour grade: in the test a grade (brightness, sharpen, grain) made the result worse, and in audio mode
there is no camera footage to match, so the SeedVR2 output is used as it is.
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import requests
from PIL import Image, ImageFilter, ImageStat

HERE = Path.cwd()
AV = HERE / "avatar"
ITEMS = ("hook", "cta")
W, H = 1080, 1920
S2V = {"unet": "wan2.2_s2v_14B_fp8_scaled.safetensors", "audio": "wav2vec2_large_english_fp16.safetensors",
       "lora": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors",
       "clip": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "vae": "wan_2.1_vae.safetensors"}
SEEDVR2 = {"dit": "seedvr2_ema_3b_fp16.safetensors", "vae": "ema_vae_fp16.safetensors"}
KEEP = ("the same person as in Image 1: same face, beard, hair, skin and clothes, looking real, not a drawing; "
        "mouth closed and relaxed, eyes on the camera, sharp focus on the face, soft even light, "
        "vertical 9:16 phone video frame, head and upper body, face in the upper middle of the frame, no text anywhere")
DEFAULTS = {
    "hook": f"Make a frame of {KEEP}. He holds the thing the video is about in one hand at chest height, clearly "
            "visible and in focus, as if about to show it to the viewer.",
    "cta": f"Make a frame of {KEEP}. Friendly, open expression, hands relaxed and low, nothing in his hands.",
}


def source() -> Path:
    f = next(iter(sorted((HERE / "recording").glob("source.*"))), None)
    return f or sys.exit("no recording/source.* yet")


def photo() -> Path:
    f = next(iter(sorted((HERE / "recording").glob("avatar.*"))), None)
    return f or sys.exit("no recording/avatar.* yet: the presenter uploads a photo in ⓵ Recording")


def parts() -> dict:
    sb = json.loads((HERE / "storyboard.json").read_text())
    return sb["parts"]


def duration(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


# ---------------------------------------------------------------- check: the photo and the audio cuts
def check() -> None:
    """Report what will hurt the avatar; cut the hook and CTA audio. Face, mouth and hands are judged by the agent
    looking at the photo; this measures what can be measured."""
    im = Image.open(photo()).convert("RGB")
    problems = []
    if min(im.size) < 720:
        problems.append(f"small photo ({im.width}x{im.height}): use one at least 720 px on the short side")
    g = im.convert("L")
    sharp = ImageStat.Stat(g.resize((540, round(540 * g.height / g.width))).filter(ImageFilter.FIND_EDGES)).var[0]
    if sharp < 120:
        problems.append(f"looks blurry (edge score {sharp:.0f}, a sharp phone photo is 300 or more)")
    light = ImageStat.Stat(g).mean[0]
    if light < 60:
        problems.append(f"dark (brightness {light:.0f} of 255)")
    if light > 215:
        problems.append(f"overexposed (brightness {light:.0f} of 255)")
    if im.width > im.height:
        problems.append("landscape photo: it will be cropped to 9:16 around the centre")
    AV.mkdir(exist_ok=True)
    p, src = parts(), source()
    end = duration(src)
    for k in ITEMS:
        a, b = p[k]["start"], min(p[k]["end"], end)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(src),
                        "-vn", "-ac", "1", "-ar", "44100", str(AV / f"{k}.wav")], check=True)
        print(f"avatar/{k}.wav  {a:.2f}s to {b:.2f}s ({b - a:.1f}s)")
    print(json.dumps({"photo": f"{im.width}x{im.height}", "sharpness": round(sharp), "brightness": round(light),
                      "problems": problems}, ensure_ascii=False))


# ---------------------------------------------------------------- frames: the two start pictures
def frames(names) -> None:
    from imagegen import generate
    cfg = AV / "avatar.json"
    prompts = {t["name"]: t["prompt"] for t in json.loads(cfg.read_text())} if cfg.exists() else {}
    for k in names:
        out = AV / f"{k}_start.png"
        info = generate("codex", prompts.get(k, DEFAULTS[k]), (W, H), out, inputs=[photo()])
        print(f"{out.relative_to(HERE)}  {info['seconds']}s")


# ---------------------------------------------------------------- clips: on the pod
def s2v_workflow(img: str, aud: str, seconds: float, w: int = 720, h: int = 1280, seed: int = 42) -> dict:
    chunk, fps = 77, 16
    n = max(1, math.ceil(seconds * fps / chunk))
    prompt = ("A person talks to the camera in a lively, friendly way, natural head movement, small hand gestures, "
              "steady camera, sharp focus")
    neg = "blurry, low quality, deformed hands, extra fingers, distorted face, text, watermark, static, frozen"
    wf = {
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": S2V["unet"], "weight_dtype": "default"}},
        "lora": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["unet", 0], "lora_name": S2V["lora"], "strength_model": 1.0}},
        "ms": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["lora", 0], "shift": 8.0}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": S2V["clip"], "type": "wan", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": S2V["vae"]}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": prompt}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": neg}},
        "img": {"class_type": "LoadImage", "inputs": {"image": img}},
        "scale": {"class_type": "ImageScale", "inputs": {"image": ["img", 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "center"}},
        "aud": {"class_type": "LoadAudio", "inputs": {"audio": aud}},
        "aenc": {"class_type": "AudioEncoderLoader", "inputs": {"audio_encoder_name": S2V["audio"]}},
        "aout": {"class_type": "AudioEncoderEncode", "inputs": {"audio_encoder": ["aenc", 0], "audio": ["aud", 0]}},
        "s2v0": {"class_type": "WanSoundImageToVideo", "inputs": {"positive": ["pos", 0], "negative": ["neg", 0], "vae": ["vae", 0],
                 "width": w, "height": h, "length": chunk, "batch_size": 1, "audio_encoder_output": ["aout", 0], "ref_image": ["scale", 0]}},
        "k0": {"class_type": "KSampler", "inputs": {"model": ["ms", 0], "positive": ["s2v0", 0], "negative": ["s2v0", 1], "latent_image": ["s2v0", 2],
               "seed": seed, "steps": 4, "cfg": 1.0, "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1.0}},
    }
    last = "k0"
    for i in range(1, n):  # each extension continues from everything made so far, so the audio stays aligned
        wf[f"ext{i}"] = {"class_type": "WanSoundImageToVideoExtend", "inputs": {"positive": ["pos", 0], "negative": ["neg", 0], "vae": ["vae", 0],
                         "length": chunk, "video_latent": [last, 0], "audio_encoder_output": ["aout", 0], "ref_image": ["scale", 0]}}
        wf[f"k{i}"] = {"class_type": "KSampler", "inputs": {"model": ["ms", 0], "positive": [f"ext{i}", 0], "negative": [f"ext{i}", 1],
                       "latent_image": [f"ext{i}", 2], "seed": seed + i, "steps": 4, "cfg": 1.0, "sampler_name": "uni_pc",
                       "scheduler": "simple", "denoise": 1.0}}
        wf[f"cat{i}"] = {"class_type": "LatentConcat", "inputs": {"samples1": [last, 0], "samples2": [f"k{i}", 0], "dim": "t"}}
        last = f"cat{i}"
    wf["dec"] = {"class_type": "VAEDecode", "inputs": {"samples": [last, 0], "vae": ["vae", 0]}}
    wf["rife"] = {"class_type": "RIFE VFI", "inputs": {"ckpt_name": "rife49.pth", "frames": ["dec", 0], "clear_cache_after_n_frames": 10,
                  "multiplier": 2, "fast_mode": False, "ensemble": True, "scale_factor": 1.0, "dtype": "float32",
                  "torch_compile": False, "batch_size": 1}}
    wf["vid"] = {"class_type": "CreateVideo", "inputs": {"images": ["rife", 0], "fps": float(fps * 2), "audio": ["aud", 0]}}
    wf["save"] = {"class_type": "SaveVideo", "inputs": {"video": ["vid", 0], "filename_prefix": "avatar/s2v", "format": "mp4", "codec": "h264"}}
    return wf


def seedvr2_workflow(video: str, seed: int = 42) -> dict:
    return {
        "load": {"class_type": "LoadVideo", "inputs": {"file": video}},
        "parts": {"class_type": "GetVideoComponents", "inputs": {"video": ["load", 0]}},
        "dit": {"class_type": "SeedVR2LoadDiTModel", "inputs": {"model": SEEDVR2["dit"], "device": "cuda:0"}},
        "vae": {"class_type": "SeedVR2LoadVAEModel", "inputs": {"model": SEEDVR2["vae"], "device": "cuda:0",
                "encode_tiled": True, "decode_tiled": True}},
        "up": {"class_type": "SeedVR2VideoUpscaler", "inputs": {"image": ["parts", 0], "dit": ["dit", 0], "vae": ["vae", 0], "seed": seed,
               "resolution": W, "max_resolution": H, "batch_size": 21, "uniform_batch_size": False, "color_correction": "lab",
               "temporal_overlap": 4, "offload_device": "cpu"}},
        "vid": {"class_type": "CreateVideo", "inputs": {"images": ["up", 0], "fps": ["parts", 2], "audio": ["parts", 1]}},
        "save": {"class_type": "SaveVideo", "inputs": {"video": ["vid", 0], "filename_prefix": "avatar/up", "format": "mp4", "codec": "h264"}},
    }


def best_save_codec(c, wf: dict) -> None:
    """Ask SaveVideo for its highest-quality h264 setting when this ComfyUI offers one (the default saved the test
    upscale at 3.2 Mbps and threw detail away)."""
    try:
        opts = c.s.get(f"{c.url}/object_info/SaveVideo", timeout=30).json()["SaveVideo"]["input"]["required"]["codec"][1]["options"]
        h264 = next(o for o in opts if o["key"] == "h264")["inputs"]
        for sec in ("required", "optional"):
            for k, spec in h264.get(sec, {}).items():
                if k in ("crf", "quality"):
                    wf["save"]["inputs"][f"codec.{k}"] = spec[1].get("min", 0) + 2 if k == "crf" else spec[1].get("max", 100)
    except Exception:
        pass


def worker_alive(c) -> bool:
    r = c.s.get(f"{c.url}/view", params={"filename": "ls_heartbeat.txt", "type": "input"}, timeout=30)
    return r.status_code == 200 and time.time() - float(r.text.strip() or 0) < 120


def latentsync(c, video_path: str, name: str, timeout: int = 1200) -> str:
    """Hand one job to the LatentSync worker on the pod (pod_setup.sh avatar starts it) and wait for its file."""
    c.s.post(f"{c.url}/free", json={"unload_models": True, "free_memory": True}, timeout=60)  # ComfyUI gives up the VRAM
    out = f"{name}_ls.mp4"
    for f in (out, f"{out}.err"):  # a rerun must not pick up the last result
        c.s.post(f"{c.url}/upload/image", files={"image": (f, b"", "application/octet-stream")},
                 data={"overwrite": "true"}, timeout=60)
    job = json.dumps({"video": video_path, "audio": f"{name}.wav", "out": out}).encode()
    c.s.post(f"{c.url}/upload/image", files={"image": (f"lsjob_{name}.json", job, "application/json")},
             data={"overwrite": "true"}, timeout=60).raise_for_status()
    t0 = time.time()
    while time.time() - t0 < timeout:
        for f, bad in ((f"{out}.err", True), (out, False)):
            r = c.s.get(f"{c.url}/view", params={"filename": f, "type": "input"}, timeout=60)
            if r.status_code == 200 and len(r.content) > 0:
                if bad:
                    raise RuntimeError("LatentSync: " + r.text[-600:])
                return out
        time.sleep(10)
    raise TimeoutError(f"LatentSync gave no result after {timeout}s")


def output_path(outputs: dict) -> tuple[str, str]:
    item = next(v for o in outputs.values() for k in ("images", "videos", "gifs") for v in o.get(k, []))
    return item.get("subfolder", ""), item["filename"]


def clips(names) -> None:
    from comfy import Comfy
    c = Comfy()
    if not worker_alive(c):
        sys.exit("the LatentSync worker on the pod is not running: exec-pod `sh /workspace/ls_worker_start.sh`")
    for k in names:
        t0 = time.time()
        start, wav = AV / f"{k}_start.png", AV / f"{k}.wav"
        if not start.exists() or not wav.exists():
            sys.exit(f"{k}: needs avatar/{k}_start.png and avatar/{k}.wav (avatar.py check, avatar.py frames)")
        img, aud = c.upload(start), c.upload(wav)
        o = c.run(s2v_workflow(img, aud, duration(wav)), timeout=3600)
        sub, fn = output_path(o)
        t1 = time.time()
        ls = latentsync(c, f"/workspace/runpod-slim/ComfyUI/output/{sub}/{fn}".replace("//", "/"), k)
        t2 = time.time()
        wf = seedvr2_workflow(ls)
        best_save_codec(c, wf)
        o = c.run(wf, timeout=3600)
        tmp = AV / f"{k}_up.mp4"
        c.fetch_first(o, tmp)
        # the take's own audio, cut to the part, so the avatar and the final share one sound
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                        str(AV / f"{k}.mp4")], check=True)
        tmp.unlink()
        timing = {"s2v": round(t1 - t0), "latentsync": round(t2 - t1), "seedvr2": round(time.time() - t2)}
        print(f"avatar/{k}.mp4  {json.dumps(timing)}", flush=True)
        log = AV / "timings.json"
        allt = json.loads(log.read_text()) if log.exists() else {}
        allt[k] = {**timing, "seconds": round(duration(wav), 1)}
        log.write_text(json.dumps(allt, indent=1))


def pod_check() -> None:
    from comfy import Comfy
    c = Comfy()
    info = c.s.get(f"{c.url}/object_info", timeout=60).json()
    wfs = [s2v_workflow("a.png", "a.wav", 10), seedvr2_workflow("a.mp4")]
    nodes = sorted({n["class_type"] for wf in wfs for n in wf.values()})
    print("missing nodes:", [n for n in nodes if n not in info] or "none")
    have = lambda node, field: set(info.get(node, {}).get("input", {}).get("required", {}).get(field, [[]])[0])
    for node, field, f in (("UNETLoader", "unet_name", S2V["unet"]), ("LoraLoaderModelOnly", "lora_name", S2V["lora"]),
                           ("CLIPLoader", "clip_name", S2V["clip"]), ("VAELoader", "vae_name", S2V["vae"]),
                           ("AudioEncoderLoader", "audio_encoder_name", S2V["audio"])):
        print(("ok      " if f in have(node, field) else "MISSING ") + f)
    print("LatentSync worker:", "running" if worker_alive(c) else "NOT RUNNING")


def main() -> None:
    args = sys.argv[1:]
    cmd = args[0] if args else ""
    names = [a for a in args[1:] if a in ITEMS] or list(ITEMS)
    if cmd == "check":
        check()
    elif cmd == "frames":
        frames(names)
    elif cmd == "clips":
        clips(names)
    elif cmd == "pod-check":
        pod_check()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
