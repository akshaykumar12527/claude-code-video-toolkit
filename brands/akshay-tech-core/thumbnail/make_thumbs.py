"""Thumbnail style for Akshay Tech Core: three YouTube layouts (1280x720) and a reel cover (1080x1920).

A grey silhouette stands in for the presenter photo until a real cut-out is supplied.
Run from the toolkit root: uv run python brands/akshay-tech-core/thumbnail/make_thumbs.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

B = Path(__file__).resolve().parents[1]
OUT = B / 'thumbnail' / 'out'; OUT.mkdir(parents=True, exist_ok=True)
FONT = str(B / 'assets/fonts/Archivo[wdth,wght].ttf')
EMB = Image.open(B / 'assets/logo-emblem.png').convert('RGBA')
BG, PANEL, TEXT, MUTED, ORANGE, CYAN = (20, 20, 20), (35, 34, 32), (243, 240, 232), (168, 163, 154), (255, 90, 31), (34, 211, 238)
SIL, SIL_RIM = (58, 57, 54), (78, 76, 72)


def font(size, weight, width=100):
    f = ImageFont.truetype(FONT, size); f.set_variation_by_axes([weight, width]); return f


def cap(d, f):
    b = d.textbbox((0, 0), 'H', font=f); return b[1], b[3] - b[1]


def title(im, x, y, lines, cap_h, align='left', max_w=None):
    """lines: [[(text, colour)], ...]; stacked by cap height. Shrinks to max_w if given."""
    d = ImageDraw.Draw(im)
    probe = font(100, 900, 62); top, ch = cap(d, probe)
    size = int(100 * cap_h / ch)
    while True:
        f = font(size, 900, 62)
        widths = [d.textlength(''.join(s for s, _ in ln), font=f) for ln in lines]
        if not max_w or max(widths) <= max_w or size < 20:
            break
        size -= 4
    top, ch = cap(d, f); gap = int(ch * 0.2)
    for i, ln in enumerate(lines):
        w = widths[i]
        cx = x if align == 'left' else x - w // 2
        yy = y + i * (ch + gap) - top
        for s, c in ln:
            d.text((cx, yy), s, font=f, fill=c)
            cx += d.textlength(s, font=f)
    return y + len(lines) * (ch + gap) - gap


def person(im, cx, bottom, h, label=True):
    """Placeholder presenter: head and shoulders, flat grey, cut at the bottom edge."""
    d = ImageDraw.Draw(im)
    hw = int(h * 0.22); head_cy = bottom - int(h * 0.70)
    sw = int(h * 0.50)
    d.rounded_rectangle((cx - sw, bottom - int(h * 0.36), cx + sw, bottom + int(h * 0.2)), radius=int(h * 0.18), fill=SIL, outline=SIL_RIM, width=4)
    d.rectangle((cx - int(hw * 0.5), head_cy + int(hw * 0.8), cx + int(hw * 0.5), bottom - int(h * 0.30)), fill=SIL)
    d.ellipse((cx - hw, head_cy - int(hw * 1.2), cx + hw, head_cy + int(hw * 1.2)), fill=SIL, outline=SIL_RIM, width=4)
    if label:
        f = font(max(18, int(h * 0.045)), 600)
        d.text((cx, bottom - int(h * 0.14)), 'your photo', font=f, fill=MUTED, anchor='mm')


def logo(im, x, y, size):
    im.alpha_composite(EMB.resize((size, size), Image.LANCZOS), (x, y))


def node(d, box, label, hot, f):
    col = CYAN if hot else MUTED
    d.rounded_rectangle(box, radius=10, outline=col, width=5, fill=PANEL)
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    d.text((cx, cy), label, font=f, fill=CYAN if hot else TEXT, anchor='mm')


def save(im, name):
    im = im.convert('RGB'); im.save(OUT / f'{name}.png')
    im.save(OUT / f'{name}.jpg', quality=90)
    return im


# 1. Face right, title left, a small diagram under the title
im = Image.new('RGBA', (1280, 720), BG + (255,)); d = ImageDraw.Draw(im)
person(im, 1010, 720, 640)
end = title(im, 70, 130, [[('How passwords', TEXT)], [('get ', TEXT), ('STOLEN', ORANGE)]], 128, max_w=700)
nf = font(32, 700)
y0 = end + 90
node(d, (70, y0, 240, y0 + 92), 'You', False, nf)
d.line((240, y0 + 46, 300, y0 + 46), fill=CYAN, width=6)
node(d, (300, y0, 520, y0 + 92), 'Fake WiFi', True, nf)
d.line((520, y0 + 46, 580, y0 + 46), fill=CYAN, width=6)
node(d, (580, y0, 760, y0 + 92), 'Hacker', False, nf)
logo(im, 1180, 20, 80)
save(im, 'layout-1-face-right')

# 2. Face left, the object big on the right, title over it
im = Image.new('RGBA', (1280, 720), BG + (255,)); d = ImageDraw.Draw(im)
person(im, 290, 720, 620)
# object placeholder: a router drawn flat in cyan
rx, ry = 670, 450
d.rounded_rectangle((rx, ry, rx + 460, ry + 170), radius=26, outline=CYAN, width=8, fill=PANEL)
for i in range(4):
    d.ellipse((rx + 60 + i * 50, ry + 72, rx + 86 + i * 50, ry + 98), fill=CYAN if i < 3 else MUTED)
for ax in (rx + 90, rx + 370):
    d.line((ax, ry, ax - 24, ry - 110), fill=CYAN, width=10)
title(im, 960, 80, [[('Your WiFi can', TEXT)], [('SEE', ORANGE), (' you', TEXT)]], 100, align='center', max_w=560)
logo(im, 1180, 620, 80)
save(im, 'layout-2-object')

# 3. One huge word, face small in the corner
im = Image.new('RGBA', (1280, 720), BG + (255,)); d = ImageDraw.Draw(im)
person(im, 1090, 720, 430, label=False)
f = font(10, 900, 62); top, ch = cap(d, f)
big = font(int(10 * 300 / ch), 900, 62)
d.text((70, 120 - cap(d, big)[0]), 'AI', font=big, fill=ORANGE)
title(im, 70, 470, [[('Does it really', TEXT)], [('THINK?', TEXT)]], 80, max_w=760)
logo(im, 1180, 20, 80)
save(im, 'layout-3-one-word')

# Reel cover 9:16: title in the top third, face below; the 4:5 grid crop keeps the title
im = Image.new('RGBA', (1080, 1920), BG + (255,)); d = ImageDraw.Draw(im)
person(im, 540, 1920, 1200)
title(im, 540, 380, [[('How passwords', TEXT)], [('get ', TEXT), ('STOLEN', ORANGE)]], 120, align='center', max_w=900)
logo(im, 490, 200, 100)
save(im, 'reel-cover')

# small-size previews, the size people actually see
for n in ['layout-1-face-right', 'layout-2-object', 'layout-3-one-word']:
    src = Image.open(OUT / f'{n}.png')
    src.resize((360, 202), Image.LANCZOS).save(OUT / f'{n}-360.jpg', quality=90)
    src.resize((168, 94), Image.LANCZOS).save(OUT / f'{n}-168.jpg', quality=90)
rc = Image.open(OUT / 'reel-cover.png')
rc.crop((0, 285, 1080, 1635)).resize((360, 450), Image.LANCZOS).save(OUT / 'reel-cover-grid.jpg', quality=90)
print('ok')
