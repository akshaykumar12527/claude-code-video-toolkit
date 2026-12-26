"""Instagram highlight covers for Akshay Tech Core, in two styles.

Run from the toolkit root: uv run python brands/akshay-tech-core/instagram/make_highlights.py
Writes 1080x1920 story covers (icon centred, so Instagram's circle crop shows it) to
instagram/highlights/<style>/<name>.png and a profile-row preview per style.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

B = Path(__file__).resolve().parents[1]
OUT = B / 'instagram' / 'highlights'
FONT = str(B / 'assets/fonts/Archivo[wdth,wght].ttf')
BG, PANEL, TEXT, MUTED, ORANGE = (20, 20, 20), (35, 34, 32), (243, 240, 232), (168, 163, 154), (255, 90, 31)
S = 4            # supersample
N = 1080 * S     # icon canvas
C = N // 2


def font(size, weight, width=100):
    f = ImageFont.truetype(FONT, size); f.set_variation_by_axes([weight, width]); return f


def k(v):
    return int(v * S)


# Icons are drawn in a 1080 box (scaled by S), centred on 540,540, about 420 wide.
def ic_key(d, col, lw):
    cx, cy, r = C - k(120), C, k(100)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=lw)
    d.line((cx + r, cy, C + k(230), cy), fill=col, width=lw)
    for x in (C + k(130), C + k(210)):
        d.line((x, cy, x, cy + k(80)), fill=col, width=lw)


def ic_ai(d, col, lw):
    r = k(150)
    d.rounded_rectangle((C - r, C - r, C + r, C + r), radius=k(28), outline=col, width=lw)
    for i in (-80, 0, 80):
        for (x0, y0, x1, y1) in [(C + k(i), C - r - k(60), C + k(i), C - r), (C + k(i), C + r, C + k(i), C + r + k(60)),
                                 (C - r - k(60), C + k(i), C - r, C + k(i)), (C + r, C + k(i), C + r + k(60), C + k(i))]:
            d.line((x0, y0, x1, y1), fill=col, width=lw)
    f = font(k(150), 900, 62)
    d.text((C, C + k(8)), 'AI', font=f, fill=col, anchor='mm')


def ic_shield(d, col, lw):
    top, bot, w = C - k(200), C + k(210), k(170)
    pts = [(C, top), (C + w, top + k(60)), (C + w, C + k(10)), (C, bot), (C - w, C + k(10)), (C - w, top + k(60)), (C, top)]
    d.line(pts, fill=col, width=lw, joint='curve')
    d.ellipse((C - k(42), C - k(70), C + k(42), C + k(14)), fill=col)
    d.polygon([(C - k(26), C - k(10)), (C + k(26), C - k(10)), (C + k(40), C + k(90)), (C - k(40), C + k(90))], fill=col)


def ic_code(d, col, lw):
    d.line([(C - k(90), C - k(150)), (C - k(230), C), (C - k(90), C + k(150))], fill=col, width=lw, joint='curve')
    d.line([(C + k(90), C - k(150)), (C + k(230), C), (C + k(90), C + k(150))], fill=col, width=lw, joint='curve')
    d.line([(C + k(45), C - k(170)), (C - k(45), C + k(170))], fill=col, width=lw)


def ic_phone(d, col, lw):
    d.rounded_rectangle((C - k(120), C - k(210), C + k(120), C + k(210)), radius=k(36), outline=col, width=lw)
    d.line((C - k(40), C - k(160), C + k(40), C - k(160)), fill=col, width=lw)
    d.ellipse((C - k(18), C + k(140), C + k(18), C + k(176)), fill=col)


def ic_qa(d, col, lw):
    d.rounded_rectangle((C - k(220), C - k(170), C + k(220), C + k(120)), radius=k(60), outline=col, width=lw)
    d.polygon([(C - k(110), C + k(110)), (C - k(30), C + k(110)), (C - k(130), C + k(210))], fill=col)
    f = font(k(220), 900, 100)
    d.text((C, C - k(28)), '?', font=f, fill=col, anchor='mm')


ICONS = [('start', 'Start', ic_key), ('ai', 'AI', ic_ai), ('security', 'Security', ic_shield),
         ('cs', 'CS', ic_code), ('tech', 'Tech', ic_phone), ('qa', 'Q&A', ic_qa)]

# style: (ground, disc colour or None, icon colour, ring colour or None)
STYLES = {
    'a-orange-on-black': (BG, None, ORANGE, None),
    'b-white-on-panel': (BG, PANEL, TEXT, ORANGE),
}

for sname, (ground, disc, col, ring) in STYLES.items():
    (OUT / sname).mkdir(parents=True, exist_ok=True)
    covers = []
    for key, label, fn in ICONS:
        im = Image.new('RGBA', (N, N), ground + (255,)); d = ImageDraw.Draw(im)
        if disc:
            d.ellipse((C - k(400), C - k(400), C + k(400), C + k(400)), fill=disc)
        if ring:
            d.ellipse((C - k(400), C - k(400), C + k(400), C + k(400)), outline=ring, width=k(14))
        layer = Image.new('RGBA', (N, N), (0, 0, 0, 0))
        fn(ImageDraw.Draw(layer), col, k(24))
        big = int(N * 1.3)
        layer = layer.resize((big, big), Image.LANCZOS).crop(((big - N) // 2, (big - N) // 2, (big + N) // 2, (big + N) // 2))
        im.alpha_composite(layer)
        icon = im.convert('RGB').resize((1080, 1080), Image.LANCZOS)
        story = Image.new('RGB', (1080, 1920), ground)
        story.paste(icon, (0, 420))
        story.save(OUT / sname / f'{key}.png')
        covers.append((label, icon))

    # profile-row preview, as Instagram shows highlights under the bio
    cell, dia = 230, 170
    row = Image.new('RGB', (cell * len(covers) + 40, 280), (0, 0, 0))
    rd = ImageDraw.Draw(row); lf = font(26, 600)
    for i, (label, icon) in enumerate(covers):
        x = 20 + i * cell + (cell - dia) // 2
        c = icon.resize((dia, dia), Image.LANCZOS)
        m = Image.new('L', (dia * 4, dia * 4), 0); ImageDraw.Draw(m).ellipse((0, 0, dia * 4 - 1, dia * 4 - 1), fill=255)
        row.paste(c, (x, 30), m.resize((dia, dia), Image.LANCZOS))
        rd.ellipse((x - 6, 24, x + dia + 6, 36 + dia), outline=(70, 70, 70), width=3)
        rd.text((20 + i * cell + cell // 2, 30 + dia + 40), label, font=lf, fill=TEXT, anchor='mm')
    row.save(OUT / f'preview-{sname}.png')
print('ok')
