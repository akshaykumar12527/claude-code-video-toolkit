"""Reel graphics examples for Akshay Tech Core: captions, lower third, diagram card, term callout.

Each is drawn on a 1080x1920 frame with a grey stand-in for the presenter.
Run from the toolkit root: uv run python brands/akshay-tech-core/reel/make_reel_graphics.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

B = Path(__file__).resolve().parents[1]
OUT = B / 'reel' / 'out'; OUT.mkdir(parents=True, exist_ok=True)
FONT = str(B / 'assets/fonts/Archivo[wdth,wght].ttf')
MONO = str(B / 'assets/fonts/JetBrainsMono[wght].ttf')
EMB = Image.open(B / 'assets/logo-emblem.png').convert('RGBA')
BG, PANEL, TEXT, MUTED, ORANGE, CYAN = (20, 20, 20), (35, 34, 32), (243, 240, 232), (168, 163, 154), (255, 90, 31), (34, 211, 238)
ROOM, SIL, SIL_RIM = (46, 45, 42), (74, 72, 68), (92, 90, 85)
W, H = 1080, 1920
# Platform UI zones on a 1080x1920 reel (Instagram Reels and YouTube Shorts, the larger of the two):
# top bar 250 px, bottom caption/username/music block 480 px, right action buttons 190 px wide from y 820 down.
SAFE_TOP, SAFE_BOTTOM, SAFE_LEFT, SAFE_RIGHT, BUTTONS_FROM = 250, H - 480, 60, W - 190, 820
CAPTION_MAX_W = 2 * (SAFE_RIGHT - W // 2) - 40   # centred captions never reach the buttons


def font(size, weight, width=100, path=FONT):
    f = ImageFont.truetype(path, size)
    f.set_variation_by_axes([weight, width] if path == FONT else [weight])
    return f


def frame():
    """A stand-in video frame: a plain room and the presenter's head and shoulders."""
    im = Image.new('RGBA', (W, H), ROOM + (255,)); d = ImageDraw.Draw(im)
    cx, h = 540, 1500
    d.rounded_rectangle((cx - 520, H - 560, cx + 520, H + 200), radius=260, fill=SIL, outline=SIL_RIM, width=5)
    d.rectangle((cx - 90, H - 760, cx + 90, H - 520), fill=SIL)
    d.ellipse((cx - 210, H - 1260, cx + 210, H - 700), fill=SIL, outline=SIL_RIM, width=5)
    d.text((cx, H - 300), 'your video', font=font(40, 600), fill=(120, 118, 112), anchor='mm')
    return im


def caption(im, words, hot, y, size=72, style='pill'):
    """One caption line, centred. hot = index of the word being spoken (orange)."""
    d = ImageDraw.Draw(im)
    while True:
        f = font(size, 800)
        space = d.textlength(' ', font=f)
        widths = [d.textlength(w, font=f) for w in words]
        total = sum(widths) + space * (len(words) - 1)
        if total + size <= CAPTION_MAX_W or size <= 40:
            break
        size -= 2
    hb = d.textbbox((0, 0), 'Hg', font=f); th = hb[3] - hb[1]
    padx, pady = int(size * 0.45), int(size * 0.3)
    x = (W - total) / 2
    layer = Image.new('RGBA', im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    if style == 'pill':
        ld.rounded_rectangle((x - padx, y - pady, x + total + padx, y + th + pady), radius=int(size * 0.32), fill=(20, 20, 20, 210))
    im.alpha_composite(layer)
    d = ImageDraw.Draw(im)
    for i, w in enumerate(words):
        if i == hot:
            if style == 'pill':
                d.text((x, y - hb[1]), w, font=f, fill=ORANGE)
            else:
                d.rounded_rectangle((x - 12, y - 10, x + widths[i] + 12, y + th + 10), radius=10, fill=ORANGE)
                d.text((x, y - hb[1]), w, font=f, fill=BG)
        else:
            if style == 'box':
                # solid dark backing per word keeps white text readable on any video
                d.rounded_rectangle((x - 12, y - 10, x + widths[i] + 12, y + th + 10), radius=10, fill=BG)
            d.text((x, y - hb[1]), w, font=f, fill=TEXT)
        x += widths[i] + space


def save(im, name):
    im = im.convert('RGB'); im.save(OUT / f'{name}.png'); im.save(OUT / f'{name}.jpg', quality=90)
    # the same frame with the platform UI zones shaded, to check nothing sits under them
    g = im.convert('RGBA'); layer = Image.new('RGBA', g.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    zone = (230, 40, 40, 120)
    ld.rectangle((0, 0, W, SAFE_TOP), fill=zone)
    ld.rectangle((0, SAFE_BOTTOM, W, H), fill=zone)
    ld.rectangle((SAFE_RIGHT, BUTTONS_FROM, W, SAFE_BOTTOM), fill=zone)
    for i, y in enumerate(range(BUTTONS_FROM + 60, SAFE_BOTTOM - 40, 150)):
        ld.ellipse((SAFE_RIGHT + 45, y, SAFE_RIGHT + 145, y + 100), outline=(255, 255, 255, 160), width=5)
    ld.rectangle((40, SAFE_BOTTOM + 60, 700, SAFE_BOTTOM + 110), fill=(255, 255, 255, 90))
    ld.rectangle((40, SAFE_BOTTOM + 140, 520, SAFE_BOTTOM + 180), fill=(255, 255, 255, 70))
    g.alpha_composite(layer); g.convert('RGB').save(OUT / f'{name}-zones.jpg', quality=90)


# 1a. Captions: dark pill, spoken word in orange
im = frame()
caption(im, ['ye', 'packet', 'seedha'], 1, 1225)
caption(im, ['router', 'tak', 'jaata', 'hai'], -1, 1335)
save(im, '1a-captions-pill')

# 1b. Captions: word boxes, spoken word on an orange box
im = frame()
caption(im, ['ye', 'packet', 'seedha'], 1, 1225, style='box')
caption(im, ['router', 'tak', 'jaata', 'hai'], -1, 1335, style='box')
save(im, '1b-captions-box')

# 2. Lower third: logo, name, what you do
im = frame(); d = ImageDraw.Draw(im)
x0, y0 = SAFE_LEFT, 1020
d.rounded_rectangle((x0, y0, x0 + 700, y0 + 170), radius=14, fill=BG)
d.rectangle((x0, y0, x0 + 10, y0 + 170), fill=ORANGE)
im.alpha_composite(EMB.resize((120, 120), Image.LANCZOS), (x0 + 36, y0 + 25))
d.text((x0 + 180, y0 + 28), 'AKSHAY', font=font(64, 900, 62), fill=TEXT)
d.text((x0 + 180, y0 + 104), 'Tech explained in Hinglish', font=font(34, 600), fill=MUTED)
save(im, '2-lower-third')

# 3. Diagram card: top half, presenter below
im = frame(); d = ImageDraw.Draw(im)
cx0, cy0, cx1, cy1 = 60, SAFE_TOP + 20, 1020, BUTTONS_FROM - 20
d.rounded_rectangle((cx0, cy0, cx1, cy1), radius=24, fill=BG)
d.text((cx0 + 50, cy0 + 50), 'How a message travels', font=font(48, 800), fill=TEXT)
nf = font(38, 700)
boxes = [((140, 410, 400, 510), 'Phone', False), ((680, 410, 940, 510), 'Router', True), ((410, 640, 670, 740), 'Server', False)]
d.line((400, 460, 680, 460), fill=CYAN, width=8)
d.polygon([(680, 460), (650, 442), (650, 478)], fill=CYAN)
d.line((810, 510, 810, 690, 670, 690), fill=CYAN, width=8, joint='curve')
d.polygon([(670, 690), (700, 672), (700, 708)], fill=CYAN)
for box, label, hot in boxes:
    d.rounded_rectangle(box, radius=14, fill=PANEL, outline=CYAN if hot else MUTED, width=6)
    d.text(((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), label, font=nf, fill=CYAN if hot else TEXT, anchor='mm')
d.text((540, 575), '192.168.1.1', font=font(34, 500, path=MONO), fill=CYAN, anchor='mm')
caption(im, ['pehle', 'router', 'tak'], 1, 1300)
save(im, '3-diagram-card')

# 4. Term callout: a key word and its meaning
im = frame(); d = ImageDraw.Draw(im)
x0, y0, x1 = 80, SAFE_TOP + 40, 1000
d.rounded_rectangle((x0, y0, x1, y0 + 420), radius=24, fill=BG)
d.text((x0 + 60, y0 + 50), '2FA', font=font(190, 900, 62), fill=ORANGE)
d.text((x0 + 60, y0 + 270), 'Two factor authentication', font=font(50, 800), fill=TEXT)
d.text((x0 + 60, y0 + 340), 'Password plus a second proof', font=font(38, 600), fill=MUTED)
save(im, '4-term-callout')
print('ok')
