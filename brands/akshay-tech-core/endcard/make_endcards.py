"""End cards for Akshay Tech Core.

reel-a-follow    9:16, 3.4 s: the short ident, the logo moves up, a follow line comes in
reel-b-next      9:16, 3.4 s: the short ident, then a tease of the next video's topic (changes per video)
youtube-end      16:9, 20 s: the short ident, then a YouTube end screen with room for its video and subscribe elements

Run from the toolkit root:
  uv run python brands/akshay-tech-core/endcard/make_endcards.py
"""
import shutil, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

B = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(B / 'ident'))
import make_idents as mi  # noqa: E402  (9:16 layout)

OUT = B / 'endcard' / 'out'; OUT.mkdir(parents=True, exist_ok=True)
TMP = OUT / '_frames'
FONT = mi.FONT
BG, TEXT, MUTED, ORANGE, CYAN = mi.BG, mi.TEXT, (168, 163, 154), mi.ORANGE, mi.CYAN
FPS, SR = mi.FPS, mi.SR
SHORT_N = 41                      # frames in the short ident
SAFE_BOTTOM = 1920 - 480          # reel UI zone starts here


def font(size, weight, width=100):
    f = ImageFont.truetype(FONT, size); f.set_variation_by_axes([weight, width]); return f


def text_block(lines, size, weight=900, width=62, gap_ratio=0.22, align='center'):
    """lines: [[(text, colour)], ...] -> RGBA image, each line centred, stacked by cap height."""
    f = font(size, weight, width); d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    top = d.textbbox((0, 0), 'H', font=f)[1]; cap = d.textbbox((0, 0), 'H', font=f)[3] - top
    desc = int(cap * 0.3); gap = int(cap * gap_ratio)
    ws = [d.textlength(''.join(t for t, _ in ln), font=f) for ln in lines]
    im = Image.new('RGBA', (int(max(ws)) + 4, len(lines) * (cap + gap) - gap + desc), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        x = (im.width - ws[i]) / 2 if align == 'center' else 0
        for t, c in ln:
            dd.text((x, i * (cap + gap) - top), t, font=f, fill=c); x += d.textlength(t, font=f)
    return im


def scaled(im, s):
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def reel_frame(i, cta):
    """Frames after the short ident: the logo and name shrink upward, then the CTA block rises in."""
    t = (i - SHORT_N) / FPS
    fr = Image.new('RGBA', (mi.W, mi.H), BG + (255,))
    p = mi.ease_out(mi.seg(t, 0.0, 0.4))
    s = 1 - 0.32 * p
    top = mi.EY + (300 - mi.EY) * p
    e = scaled(mi.EMB, s); fr.alpha_composite(e, (int((mi.W - e.width) / 2), int(top)))
    w = scaled(mi.WM, s)
    wy = top + e.height + int((mi.WY - mi.EY - mi.ES) * s)
    fr.alpha_composite(w, (int((mi.W - w.width) / 2), int(wy)))
    a = mi.ease_out(mi.seg(t, 0.3, 0.7))
    if a > 0:
        c = mi.with_alpha(cta, a)
        cy = SAFE_BOTTOM - 60 - cta.height
        fr.alpha_composite(c, (int((mi.W - cta.width) / 2), int(cy + (1 - a) * 50)))
    return fr


def reel_sound(dur):
    mi.DUR = dur
    y = mi.sound_roll_short()
    s = int((SHORT_N / FPS + 0.32) * SR); tt = np.arange(int(0.25 * SR)) / SR   # soft pop as the CTA comes in
    y[s:s + len(tt)] += 0.25 * np.sin(2 * np.pi * (520 + 500 * tt / tt[-1]) * tt) * np.exp(-tt * 22)
    return y


def render(name, frames, n, sound, w, h):
    if TMP.exists(): shutil.rmtree(TMP)
    TMP.mkdir()
    for i in range(n):
        frames(i).convert('RGB').save(TMP / f'{i:04d}.png')
    wav = OUT / f'{name}.wav'; mi.write_wav(sound, wav)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', str(FPS), '-i', str(TMP / '%04d.png'), '-i', str(wav),
                    '-af', 'loudnorm=I=-15.5:TP=-1.5:LRA=11', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest', str(OUT / f'{name}.mp4')], check=True)
    Image.open(TMP / f'{n - 1:04d}.png').save(OUT / f'{name}-poster.jpg', quality=90)
    shutil.rmtree(TMP)


def reel(name, cta, dur=3.4):
    n = int(dur * FPS)
    def fr(i):
        return mi.frame_roll_short(i) if i < SHORT_N else reel_frame(i, cta)
    render(name, fr, n, reel_sound(dur), mi.W, mi.H)


# A: follow line
cta_a = Image.new('RGBA', (1, 1))
cta_a = text_block([[('FOLLOW', ORANGE)], [('FOR MORE', TEXT)]], 140)

# B: next topic tease (the topic is an example; it changes per video)
l1 = text_block([[('Next video', MUTED)]], 52, 700, 100)
l2 = text_block([[('Where does your', TEXT)], [('UPI money ', TEXT), ('go', ORANGE), ('?', TEXT)]], 108)
cta_b = Image.new('RGBA', (max(l1.width, l2.width), l1.height + 30 + l2.height), (0, 0, 0, 0))
cta_b.alpha_composite(l1, ((cta_b.width - l1.width) // 2, 0)); cta_b.alpha_composite(l2, ((cta_b.width - l2.width) // 2, l1.height + 30))


# ---------- YouTube end screen, 16:9 ----------
YW, YH = 1920, 1080
SLOTS = {'video1': (1060, 140, 1060 + 720, 140 + 405), 'video2': (1060, 590, 1060 + 720, 590 + 405),
         'subscribe': (140, 700, 140 + 250, 700 + 250)}


def youtube_still(guides=False):
    im = Image.new('RGBA', (YW, YH), BG + (255,)); d = ImageDraw.Draw(im)
    e = scaled(mi.EMB, 120 / mi.ES); im.alpha_composite(e, (140, 110))
    nm = text_block([[('AKSHAY TECH CORE', TEXT)]], 56, 900, 62); im.alpha_composite(nm, (290, 110 + (120 - nm.height) // 2 + 6))
    hl = text_block([[('Watch this', TEXT)], [('next', ORANGE)]], 130, align='left')
    im.alpha_composite(hl, (140, 330))
    sub = text_block([[('Subscribe for more', MUTED)]], 46, 700, 100)
    im.alpha_composite(sub, (SLOTS['subscribe'][2] + 40, SLOTS['subscribe'][1] + 100))
    if guides:
        f = font(30, 700)
        for k, (x0, y0, x1, y1) in SLOTS.items():
            if k == 'subscribe':
                d.ellipse((x0, y0, x1, y1), outline=CYAN, width=4)
            else:
                d.rectangle((x0, y0, x1, y1), outline=CYAN, width=4)
            d.text(((x0 + x1) / 2, (y0 + y1) / 2), {'video1': 'YouTube video element', 'video2': 'YouTube video element', 'subscribe': 'Subscribe'}[k], font=f, fill=CYAN, anchor='mm')
    return im


def youtube_end(dur=20.0):
    still = youtube_still(); still.convert('RGB').save(OUT / 'youtube-end-still.png')
    youtube_still(True).convert('RGB').save(OUT / 'youtube-end-guides.png')
    short = B / 'ident' / 'roll-lock-short-16x9.mp4'
    # the short ident, a quick fade to the end screen, held to 20 s; the ident sound then silence
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(short), '-loop', '1', '-framerate', str(FPS), '-t', str(dur), '-i', str(OUT / 'youtube-end-still.png'),
                    '-filter_complex', '[1:v]fps=30,format=yuv420p,setsar=1,settb=1/30[s];[0:v]fps=30,format=yuv420p,setsar=1,settb=1/30[a];[a][s]xfade=transition=fade:duration=0.4:offset=1.0[v];[0:a]apad[au]',
                    '-map', '[v]', '-map', '[au]', '-t', str(dur), '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', str(FPS),
                    '-c:a', 'aac', '-b:a', '192k', str(OUT / 'youtube-end.mp4')], check=True)


# centred text must stay left of the reel's button column (x 890 from y 820 down)
for c in (cta_a, cta_b):
    assert c.width <= 2 * (890 - 540) - 40, c.width

if __name__ == '__main__':
    reel('reel-a-follow', cta_a); print('reel-a ok')
    reel('reel-b-next', cta_b); print('reel-b ok')
    youtube_end(); print('youtube ok')
