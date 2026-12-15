"""Three YouTube banner designs for Akshay Tech Core (2560x1440, phone safe area 1546x423 in the centre).

Run from the toolkit root: uv run python brands/akshay-tech-core/banner/make_banners.py
Writes banner-1.png .. banner-3.png, plus guide and device-crop previews in banner/preview/.
"""
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

B = Path(__file__).resolve().parents[1]
OUT = B / 'banner'; PREV = OUT / 'preview'; PREV.mkdir(parents=True, exist_ok=True)
FONT = str(B / 'assets/fonts/Archivo[wdth,wght].ttf')
EMB = Image.open(B / 'assets/logo-emblem.png').convert('RGBA')

W, H = 2560, 1440
SAFE = (W - 1546) // 2, (H - 423) // 2, (W + 1546) // 2, (H + 423) // 2   # phone, every device
DESK = 0, (H - 423) // 2, W, (H + 423) // 2                                # desktop strip
BG, PANEL, TEXT, MUTED, ORANGE, CYAN = (20, 20, 20), (35, 34, 32), (243, 240, 232), (168, 163, 154), (255, 90, 31), (34, 211, 238)
TRACE = (44, 43, 40)


def font(size, weight, width=100):
    f = ImageFont.truetype(FONT, size); f.set_variation_by_axes([weight, width]); return f


def cap_box(d, s, f):
    """Box from the cap top of H to the text's lowest point, so lines stack by cap height."""
    h = d.textbbox((0, 0), 'H', font=f); t = d.textbbox((0, 0), s, font=f)
    return t[0], h[1], t[2], max(t[3], h[3])


def draw_line(d, xy, runs, f):
    """runs: [(text, colour)]; xy is the top-left of the cap height."""
    x, y = xy
    l, top, _, _ = cap_box(d, ''.join(s for s, _ in runs), f)
    x -= l
    for s, c in runs:
        d.text((x, y - top), s, font=f, fill=c)
        x += d.textlength(s, font=f)


def width_of(d, s, f):
    l, _, r, _ = cap_box(d, s, f); return r - l


def cap_h(d, f):
    b = d.textbbox((0, 0), 'H', font=f); return b[3] - b[1]


def lockup(im, x, cy, cap):
    """Emblem left, AKSHAY over TECH CORE. cap = cap height of the name. Returns right edge."""
    d = ImageDraw.Draw(im)
    f = font(10, 900, 62)
    # find the size that gives this cap height
    size = int(10 * cap / cap_h(d, f)); f = font(size, 900, 62)
    gap = int(cap * 0.22); th = cap * 2 + gap
    eh = int(th * 1.55); e = EMB.resize((eh, eh), Image.LANCZOS)
    im.alpha_composite(e, (x, cy - eh // 2))
    tx = x + eh + int(eh * 0.09); ty = cy - th // 2
    draw_line(d, (tx, ty), [('AKSHAY', TEXT)], f)
    draw_line(d, (tx, ty + cap + gap), [('TECH CORE', TEXT)], f)
    return tx + max(width_of(d, 'AKSHAY', f), width_of(d, 'TECH CORE', f))


def circuit(im, keep_out, seed=7, accents=True):
    """Flat circuit traces with pads, drawn only outside the keep_out box."""
    rnd = random.Random(seed); d = ImageDraw.Draw(im)
    kx0, ky0, kx1, ky1 = keep_out

    def clear(x, y):
        return not (kx0 - 40 <= x <= kx1 + 40 and ky0 - 40 <= y <= ky1 + 40)

    for _ in range(140):
        x = rnd.randrange(0, W, 40); y = rnd.randrange(0, H, 40)
        if not clear(x, y):
            continue
        pts = [(x, y)]
        for _ in range(rnd.randint(2, 4)):
            if rnd.random() < 0.5:
                x += rnd.choice([-1, 1]) * rnd.randrange(80, 320, 40)
            else:
                y += rnd.choice([-1, 1]) * rnd.randrange(80, 240, 40)
            if not clear(x, y) or not (0 <= x <= W and 0 <= y <= H):
                break
            pts.append((x, y))
        if len(pts) < 2:
            continue
        d.line(pts, fill=TRACE, width=5, joint='curve')
        ex, ey = pts[-1]
        hot = accents and rnd.random() < 0.10
        col = (ORANGE if rnd.random() < 0.6 else CYAN) if hot else TRACE
        d.ellipse((ex - 11, ey - 11, ex + 11, ey + 11), outline=col, width=5, fill=BG)


def save(im, n):
    im = im.convert('RGB'); im.save(OUT / f'banner-{n}.png')
    # guide overlay: desktop strip and phone safe area
    g = im.copy(); gd = ImageDraw.Draw(g)
    gd.rectangle(DESK, outline=CYAN, width=6); gd.rectangle(SAFE, outline=ORANGE, width=8)
    g.resize((1280, 720), Image.LANCZOS).save(PREV / f'banner-{n}-guides.jpg', quality=88)
    im.resize((1280, 720), Image.LANCZOS).save(PREV / f'banner-{n}-tv.jpg', quality=88)
    im.crop(DESK).resize((1600, 264), Image.LANCZOS).save(PREV / f'banner-{n}-desktop.jpg', quality=88)
    im.crop(SAFE).save(PREV / f'banner-{n}-phone.jpg', quality=88)


# 1. Minimal: lockup and one line, centred
im = Image.new('RGBA', (W, H), BG + (255,)); d = ImageDraw.Draw(im)
cap = 78; probe = font(10, 900, 62); size = int(10 * cap / cap_h(d, probe))
f = font(size, 900, 62); th = cap * 2 + int(cap * 0.22); eh = int(th * 1.55)
lw = eh + int(eh * 0.09) + width_of(d, 'TECH CORE', f)
sub = font(44, 600); line = 'CS, AI, cybersecurity and everyday tech, explained in Hinglish'
block_h = eh + 34 + cap_h(d, sub)
top = H // 2 - block_h // 2
lockup(im, W // 2 - lw // 2, top + eh // 2, cap)
d.rectangle((W // 2 - 60, top + eh + 8, W // 2 + 60, top + eh + 14), fill=ORANGE)
draw_line(d, (W // 2 - width_of(d, line, sub) // 2, top + eh + 34), [(line, MUTED)], sub)
save(im, 1)

# 2. Circuit: traces at the edges, lockup left, line right, all inside the phone area
im = Image.new('RGBA', (W, H), BG + (255,)); d = ImageDraw.Draw(im)
circuit(im, SAFE)
x0 = SAFE[0] + 40
right = lockup(im, x0, H // 2, 84)
d.rectangle((right + 70, H // 2 - 110, right + 76, H // 2 + 110), fill=PANEL)
hf = font(80, 900, 62); sf = font(40, 600)
hx = right + 120
draw_line(d, (hx, H // 2 - 92), [('How tech ', TEXT), ('works', ORANGE)], hf)
draw_line(d, (hx, H // 2 + 14), [('explained in Hinglish', MUTED)], sf)
draw_line(d, (hx, H // 2 + 72), [('CS  AI  Cybersecurity', CYAN)], font(34, 600))
save(im, 2)

# 3. Statement: one big line, the lockup small under it
im = Image.new('RGBA', (W, H), BG + (255,)); d = ImageDraw.Draw(im)
circuit(im, (SAFE[0] - 200, SAFE[1] - 120, SAFE[2] + 200, SAFE[3] + 120), seed=11, accents=False)
head = 'TECH, KHOLKE DEKHO.'
bf = font(100, 900, 62); bsize = int(100 * 1400 / width_of(d, head, bf)); bf = font(bsize, 900, 62)
hw = width_of(d, head, bf); bcap = cap_h(d, bf)
small_cap0 = 34; eh0 = int((small_cap0 * 2 + int(small_cap0 * 0.22)) * 1.55)
ytop = H // 2 - (bcap + 40 + eh0) // 2
draw_line(d, (W // 2 - hw // 2, ytop), [('TECH, ', TEXT), ('KHOLKE DEKHO.', ORANGE)], bf)
small_cap = 34; sf = font(10, 900, 62); ssize = int(10 * small_cap / cap_h(d, sf)); sf = font(ssize, 900, 62)
eh2 = int((small_cap * 2 + int(small_cap * 0.22)) * 1.55)
lw2 = eh2 + int(eh2 * 0.09) + width_of(d, 'TECH CORE', sf)
lockup(im, W // 2 - lw2 // 2, ytop + bcap + 40 + eh2 // 2, small_cap)
save(im, 3)
print('ok')
