"""Three ident ideas for Akshay Tech Core: the logo in motion with one sound, 2.5 s, 1080x1920.

1 power-on   the circuit globe lights up from the centre, with a rising hum and a warm hit
2 key-turn   the emblem turns like a key in a lock, with a click and a low boom
3 scan       a cyan scan line reveals the logo, with a sweep and a two-note chime
4 roll-lock  the globe rolls in, the key-A goes into its keyhole and turns, the logo unlocks (3.3 s)

Sounds are synthesised here (no stock audio). Run from the toolkit root:
  uv run python brands/akshay-tech-core/ident/make_idents.py
"""
import math, os, random, shutil, subprocess, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

B = Path(__file__).resolve().parents[1]
OUT = B / 'ident' / 'out'; OUT.mkdir(parents=True, exist_ok=True)
TMP = OUT / '_frames'
FONT = str(B / 'assets/fonts/Archivo[wdth,wght].ttf')
# FMT=16x9 in the environment renders the landscape shape for YouTube long videos
FMT = os.environ.get('FMT', '9x16')
WIDE = FMT == '16x9'
W, H, FPS, DUR = (1920, 1080, 30, 2.5) if WIDE else (1080, 1920, 30, 2.5)
SUFFIX = '-16x9' if WIDE else ''
N = int(FPS * DUR)
BG, TEXT, ORANGE, CYAN = (20, 20, 20), (243, 240, 232), (255, 90, 31), (34, 211, 238)
SR = 44100

ES = 560 if WIDE else 600                  # emblem size on screen
EMB = Image.open(B / 'assets/logo-emblem.png').convert('RGBA').resize((ES, ES), Image.LANCZOS)
GLOW = EMB.filter(ImageFilter.GaussianBlur(40))
EX, EY = (W - ES) // 2, (110 if WIDE else 430)   # emblem top-left


def ease_out(t): return 1 - (1 - t) ** 3
def ease_back(t, s=1.7): t -= 1; return t * t * ((s + 1) * t + s) + 1
def clamp(t): return max(0.0, min(1.0, t))
def seg(t, a, b): return clamp((t - a) / (b - a))


def wordmark():
    f = ImageFont.truetype(FONT, 116 if WIDE else 150); f.set_variation_by_axes([900, 62])
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    lines = ['AKSHAY', 'TECH CORE']
    top, cap = d.textbbox((0, 0), 'H', font=f)[1], None
    cap = d.textbbox((0, 0), 'H', font=f)[3] - top
    gap = int(cap * 0.22)
    w = max(int(d.textlength(s, font=f)) for s in lines)
    im = Image.new('RGBA', (w, cap * 2 + gap), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
    for i, s in enumerate(lines):
        dd.text(((w - d.textlength(s, font=f)) / 2, i * (cap + gap) - top), s, font=f, fill=TEXT)
    return im


WM = wordmark()
WX, WY = (W - WM.width) // 2, EY + ES + (55 if WIDE else 90)


def with_alpha(im, a):
    if a >= 1: return im
    r = im.copy(); r.putalpha(r.getchannel('A').point(lambda v: int(v * a))); return r


def put_wordmark(fr, t, start):
    a = ease_out(seg(t, start, start + 0.45))
    if a > 0:
        fr.alpha_composite(with_alpha(WM, a), (WX, WY + int((1 - a) * 40)))


def put_emblem(fr, emb, a=1.0, glow=0.0, at=(EX, EY)):
    if glow > 0:
        g = with_alpha(GLOW.resize(emb.size), min(1, glow))
        fr.alpha_composite(g, at)
    fr.alpha_composite(with_alpha(emb, a), at)


# ---------- 1 power-on ----------
def frame_power(i):
    t = i / FPS; fr = Image.new('RGBA', (W, H), BG + (255,))
    p = ease_out(seg(t, 0.15, 0.95))
    if p > 0:
        r = p * ES * 0.75
        m = Image.new('L', (ES, ES), 0)
        ImageDraw.Draw(m).ellipse((ES / 2 - r, ES / 2 - r, ES / 2 + r, ES / 2 + r), fill=255)
        m = m.filter(ImageFilter.GaussianBlur(30))
        e = EMB.copy(); e.putalpha(ImageChops.multiply(EMB.getchannel('A'), m))
        random.seed(i)
        flick = 1.0 if t > 0.95 else (0.35 + 0.65 * random.random()) if t < 0.7 else 0.85 + 0.15 * random.random()
        hit = math.exp(-max(0, t - 0.95) * 5) if t >= 0.95 else 0
        put_emblem(fr, e, flick, glow=0.25 * p + 0.9 * hit)
    put_wordmark(fr, t, 1.15)
    return fr


def sound_power():
    n = int(SR * DUR); t = np.arange(n) / SR; y = np.zeros(n)
    a, b = int(0.15 * SR), int(0.95 * SR)
    tt = t[a:b] - t[a]; L = tt[-1]
    f = 70 + 150 * (tt / L) ** 2
    ph = 2 * np.pi * np.cumsum(f) / SR
    hum = sum(np.sin(k * ph) / k for k in range(1, 6))
    y[a:b] += 0.25 * hum * (tt / L) ** 1.5
    rng = np.random.default_rng(1)
    for k in range(8):                     # crackle on the flicker
        s = a + int(rng.uniform(0, 0.55) * SR); m = int(0.012 * SR)
        y[s:s + m] += 0.18 * rng.standard_normal(m) * np.exp(-np.arange(m) / (m / 4))
    h = b; tt = t[h:] - t[h]; env = np.exp(-tt * 2.8)
    chord = sum(np.sin(2 * np.pi * fr * tt + 0.3 * np.sin(2 * np.pi * 5 * tt)) for fr in (110, 164.8, 220, 329.6))
    y[h:] += 0.32 * chord * env
    y[h:h + int(0.03 * SR)] += 0.4 * rng.standard_normal(int(0.03 * SR)) * np.linspace(1, 0, int(0.03 * SR))
    return y


# ---------- 2 key-turn ----------
def frame_key(i):
    t = i / FPS; fr = Image.new('RGBA', (W, H), BG + (255,))
    a = ease_out(seg(t, 0.05, 0.3))
    turn = ease_back(seg(t, 0.1, 0.7), 1.2)
    ang = -90 * (1 - turn)
    pulse = 1 + 0.06 * math.exp(-max(0, t - 0.7) * 10) * (t >= 0.7)
    sc = (0.82 + 0.18 * ease_out(seg(t, 0.05, 0.7))) * pulse
    s = int(ES * sc)
    e = EMB.resize((s, s), Image.LANCZOS).rotate(ang, resample=Image.BICUBIC)
    at = (EX + (ES - s) // 2, EY + (ES - s) // 2)
    glow = 0.9 * math.exp(-max(0, t - 0.7) * 4) if t >= 0.7 else 0.1
    put_emblem(fr, e, a, glow, at)
    put_wordmark(fr, t, 1.0)
    return fr


def click(n, f1, f2, amp):
    tt = np.arange(n) / SR; rng = np.random.default_rng(int(f1))
    return amp * (0.6 * np.sin(2 * np.pi * f1 * tt) + 0.4 * np.sin(2 * np.pi * f2 * tt) + 0.5 * rng.standard_normal(n)) * np.exp(-tt * 140)


def sound_key():
    n = int(SR * DUR); t = np.arange(n) / SR; y = np.zeros(n)
    s = int(0.42 * SR); y[s:s + 2000] += click(2000, 2600, 4100, 0.35)   # the turn starts
    s = int(0.70 * SR); y[s:s + 3000] += click(3000, 1800, 3300, 0.6)    # the lock
    tt = t[s:] - t[s]
    y[s:] += 0.55 * np.sin(2 * np.pi * (55 + 30 * np.exp(-tt * 20)) * tt) * np.exp(-tt * 3.2)  # boom
    y[s:] += 0.08 * sum(np.sin(2 * np.pi * f * tt) for f in (880, 1318.5)) * np.exp(-tt * 2.5)  # shimmer
    return y


# ---------- 3 scan ----------
def frame_scan(i):
    t = i / FPS; fr = Image.new('RGBA', (W, H), BG + (255,))
    p = ease_out(seg(t, 0.1, 0.95))
    yline = int(p * ES)
    if yline > 0:
        m = Image.new('L', (ES, ES), 0); ImageDraw.Draw(m).rectangle((0, 0, ES, yline), fill=255)
        e = EMB.copy(); e.putalpha(ImageChops.multiply(EMB.getchannel('A'), m))
        glow = 0.85 * math.exp(-max(0, t - 0.95) * 4) if t >= 0.95 else 0
        put_emblem(fr, e, 1.0, glow)
    if 0.1 <= t <= 1.05:
        la = 1 - seg(t, 0.95, 1.05)
        d = ImageDraw.Draw(fr)
        ly = EY + yline
        band = Image.new('RGBA', (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(band)
        bd.rectangle((EX - 80, ly - 3, EX + ES + 80, ly + 3), fill=CYAN + (int(255 * la),))
        bd.rectangle((EX - 80, ly - 40, EX + ES + 80, ly - 3), fill=CYAN + (int(40 * la),))
        fr.alpha_composite(band)
    put_wordmark(fr, t, 1.1)
    return fr


def sound_scan():
    n = int(SR * DUR); t = np.arange(n) / SR; y = np.zeros(n)
    a, b = int(0.1 * SR), int(0.95 * SR)
    tt = t[a:b] - t[a]; L = tt[-1]
    f = 300 + 1500 * (1 - (1 - tt / L) ** 3)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y[a:b] += 0.12 * np.sign(np.sin(ph)) * 0.5 * np.sin(np.pi * tt / L)        # soft square sweep
    rng = np.random.default_rng(3)
    y[a:b] += 0.05 * rng.standard_normal(b - a) * np.sin(np.pi * tt / L)
    for k, (fr, at) in enumerate(((659.3, 0.95), (987.8, 1.12))):            # E5 then B5: the signature
        s = int(at * SR); tt = t[s:] - t[s]
        tone = np.sin(2 * np.pi * fr * tt) + 0.35 * np.sin(2 * np.pi * 2 * fr * tt) + 0.15 * np.sin(2 * np.pi * 3 * fr * tt)
        y[s:] += 0.3 * tone * np.exp(-tt * 3.5) * np.minimum(1, tt * 400)
    s = int(0.95 * SR); tt = t[s:] - t[s]
    y[s:] += 0.35 * np.sin(2 * np.pi * 65 * tt) * np.exp(-tt * 5)
    return y


# ---------- 4 roll-lock ----------
GLOBE = Image.open(B / 'ident/parts/globe-keyhole-cut.png').convert('RGBA').resize((ES, ES), Image.LANCZOS)
KEY = Image.open(B / 'ident/parts/key-a.png').convert('RGBA')
SF = ES / 884                                     # emblem pixels to screen
KEY_FULL = KEY.resize((int(KEY.width * SF), int(KEY.height * SF)), Image.LANCZOS)
KEY_HOME = (EX + (258 + KEY.width / 2) * SF, EY + (144 + KEY.height / 2) * SF)   # key centre in the final logo
HOLE = (EX + ES * 0.5, EY + ES * 0.5)             # keyhole centre


def key_at(fr, cx, cy, scale, ang, a=1.0, glow=0.0):
    k = KEY_FULL.resize((max(2, int(KEY_FULL.width * scale)), max(2, int(KEY_FULL.height * scale))), Image.LANCZOS)
    k = k.rotate(ang, resample=Image.BICUBIC, expand=True)
    at = (int(cx - k.width / 2), int(cy - k.height / 2))
    if glow > 0:
        fr.alpha_composite(with_alpha(k.filter(ImageFilter.GaussianBlur(18)), min(1, glow)), at)
    fr.alpha_composite(with_alpha(k, a), at)


def frame_roll(i):
    t = i / FPS; fr = Image.new('RGBA', (W, H), BG + (255,))
    # the globe rolls in from the left and settles
    p = ease_back(seg(t, 0.0, 1.0), 0.9)
    x = -ES + (EX + ES) * p
    ang = -math.degrees((x - EX) / (ES / 2))          # rolling: angle follows distance
    g = GLOBE.rotate(ang, resample=Image.BICUBIC)
    unlock = ease_out(seg(t, 1.95, 2.3))              # the key grows into the A over the keyhole globe
    swap = seg(t, 2.3, 2.42)                          # then the real logo takes over under a flash
    hit = math.exp(-max(0, t - 2.3) * 4) if t >= 2.3 else 0
    if swap < 1:
        put_emblem(fr, g, 1.0, 0, (int(x), EY))
    if swap > 0:
        put_emblem(fr, EMB, swap)
    if hit > 0:
        fr.alpha_composite(with_alpha(GLOW, 0.8 * hit), (EX, EY))
    # the key comes towards the keyhole, goes in, turns, then grows into the A
    if 1.0 <= t < 2.42:
        a = ease_out(seg(t, 1.0, 1.25))
        ins = ease_out(seg(t, 1.0, 1.55))
        turn = ease_back(seg(t, 1.6, 1.95), 1.4)
        sc = 2.2 + (0.42 - 2.2) * ins
        sc = sc + (1.0 - 0.42) * unlock
        cx = HOLE[0] + (KEY_HOME[0] - HOLE[0]) * unlock
        cy = HOLE[1] - 260 * (1 - ins) + (KEY_HOME[1] - HOLE[1]) * unlock
        key_at(fr, cx, cy, sc, -90 * (1 - turn), a * (1 - 0.999 * swap), glow=0.3)
    put_wordmark(fr, t, 2.45)
    return fr


def sound_roll():
    n = int(SR * DUR); t = np.arange(n) / SR; y = np.zeros(n); rng = np.random.default_rng(4)
    a, b = 0, int(1.0 * SR); tt = t[a:b]
    rum = rng.standard_normal(b - a)
    rum = np.convolve(rum, np.ones(60) / 60, 'same')                      # low rumble
    bumps = 0.6 + 0.4 * np.sin(2 * np.pi * (9 - 6 * tt) * tt) ** 8        # the circuit ridges going round
    y[a:b] += 1.4 * rum * bumps * np.minimum(1, tt * 6) * (1 - tt) ** 0.5
    s = int(1.0 * SR); tt = t[s:] - t[s]
    y[s:] += 0.45 * np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 14)        # settle thump
    s, e = int(1.2 * SR), int(1.55 * SR); m = e - s; tt = np.arange(m) / SR
    scr = rng.standard_normal(m) * np.sin(2 * np.pi * (2000 + 3000 * tt / tt[-1]) * tt)
    y[s:e] += 0.1 * scr * np.linspace(0.3, 1, m)                          # key sliding in
    s = int(1.55 * SR); y[s:s + 2000] += click(2000, 2600, 4100, 0.45)   # seated
    for k in range(3):                                                    # turning ratchet
        s = int((1.65 + 0.09 * k) * SR); y[s:s + 1200] += click(1200, 3200, 5000, 0.22)
    s = int(1.95 * SR); y[s:s + 3000] += click(3000, 1800, 3300, 0.6)    # unlock
    s = int(2.3 * SR); tt = t[s:] - t[s]                                  # the logo lands
    y[s:] += 0.5 * np.sin(2 * np.pi * (55 + 30 * np.exp(-tt * 20)) * tt) * np.exp(-tt * 3.2)
    for fr_, at in ((659.3, 2.3), (987.8, 2.45)):                         # the two-note chime
        s = int(at * SR); tt = t[s:] - t[s]
        y[s:] += 0.22 * (np.sin(2 * np.pi * fr_ * tt) + 0.35 * np.sin(4 * np.pi * fr_ * tt)) * np.exp(-tt * 3.5) * np.minimum(1, tt * 400)
    return y


# ---------- 4 roll-lock, short cut for the end of a reel ----------
# The key is already in the keyhole: it turns, grows into the A, the logo lands, the name comes in.
SHORT_FROM, SHORT_RATE = 1.55, 1.3


def frame_roll_short(i):
    src = SHORT_FROM + (i / FPS) * SHORT_RATE
    return frame_roll(int(round(min(src, 3.29) * FPS)))


def sound_roll_short():
    n = int(SR * DUR); t = np.arange(n) / SR; y = np.zeros(n)
    at = lambda src: int((src - SHORT_FROM) / SHORT_RATE * SR)
    y[0:1500] += click(1500, 2600, 4100, 0.25)                            # the key is seated
    for k in range(3):                                                    # turning ratchet
        s = at(1.65 + 0.09 * k); y[s:s + 1200] += click(1200, 3200, 5000, 0.22)
    s = at(1.95); y[s:s + 3000] += click(3000, 1800, 3300, 0.6)          # unlock
    s = at(2.3); tt = t[s:] - t[s]                                        # the logo lands
    y[s:] += 0.5 * np.sin(2 * np.pi * (55 + 30 * np.exp(-tt * 20)) * tt) * np.exp(-tt * 3.2)
    for fr_, src in ((659.3, 2.3), (987.8, 2.45)):
        s = at(src); tt = t[s:] - t[s]
        y[s:] += 0.22 * (np.sin(2 * np.pi * fr_ * tt) + 0.35 * np.sin(4 * np.pi * fr_ * tt)) * np.exp(-tt * 3.5) * np.minimum(1, tt * 400)
    return y


def write_wav(y, path):
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.89
    fade = int(0.08 * SR); y[-fade:] *= np.linspace(1, 0, fade)
    st = np.stack([y, y], 1)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def build(name, frame_fn, sound_fn):
    if TMP.exists(): shutil.rmtree(TMP)
    TMP.mkdir()
    for i in range(N):
        frame_fn(i).convert('RGB').save(TMP / f'{i:04d}.png')
    name = name + SUFFIX
    wav = OUT / f'{name}.wav'; write_wav(sound_fn(), wav)
    mp4 = OUT / f'{name}.mp4'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', str(FPS), '-i', str(TMP / '%04d.png'), '-i', str(wav),
                    '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest', str(mp4)], check=True)
    # contact strip: 5 moments
    picks = [int(N * k) for k in (0.1, 0.25, 0.4, 0.55, 0.95)]
    strip = Image.new('RGB', (5 * 270, 480), BG)
    for j, p in enumerate(picks):
        strip.paste(Image.open(TMP / f'{p:04d}.png').resize((270, 480)), (j * 270, 0))
    strip.save(OUT / f'{name}-strip.jpg', quality=88)
    Image.open(TMP / f'{N - 1:04d}.png').save(OUT / f'{name}-poster.jpg', quality=88)
    shutil.rmtree(TMP)


import sys
JOBS = (('1-power-on', frame_power, sound_power, 2.5), ('2-key-turn', frame_key, sound_key, 2.5),
        ('3-scan', frame_scan, sound_scan, 2.5), ('4-roll-lock', frame_roll, sound_roll, 3.3), ('4-roll-lock-short', frame_roll_short, sound_roll_short, 1.4))
if __name__ == '__main__':
    for name, fn, snd, dur in JOBS:
        if len(sys.argv) > 1 and name not in sys.argv[1:]:
            continue
        DUR, N = dur, int(FPS * dur)
        build(name, fn, snd)
        print(name, 'ok')
