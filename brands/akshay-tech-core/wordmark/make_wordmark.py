"""Wordmark lockups for Akshay Tech Core, set in the real Archivo font next to the logo."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

B = Path('/Users/akshaykumar/Akshay_Tech_Core/claude-code-video-toolkit/brands/akshay-tech-core')
OUT = B / 'wordmark'; OUT.mkdir(exist_ok=True)
FONT = str(B / 'assets/fonts/Archivo[wdth,wght].ttf')
INK, PAPER, ORANGE, BLACK = (243, 240, 232), (243, 240, 232), (255, 90, 31), (20, 20, 20)
DARKTXT = (20, 20, 20)

# emblem cut to a circle with a transparent outside, so it sits on any ground
src = Image.open(B / 'assets/logo.png').convert('RGBA')
cx, cy, r = 505, 487, 442
emb = src.crop((cx - r, cy - r, cx + r, cy + r))
m = Image.new('L', (4 * 2 * r, 4 * 2 * r), 0)
ImageDraw.Draw(m).ellipse((0, 0, m.width - 1, m.height - 1), fill=255)
emb.putalpha(m.resize(emb.size, Image.LANCZOS))
emb.save(B / 'assets/logo-emblem.png')


def f(size, w, wd):
    ft = ImageFont.truetype(FONT, size); ft.set_variation_by_axes([w, wd]); return ft


def text_img(lines, ground):
    """lines: list of (text runs [(str, colour)], size, weight, width). Returns RGBA tight image."""
    rendered = []
    for runs, size, w, wd in lines:
        ft = f(size, w, wd)
        d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
        full = ''.join(t for t, _ in runs)
        l, t, rr, b = d.textbbox((0, 0), full, font=ft)
        # cap height box so lines stack tightly
        ascent = d.textbbox((0, 0), 'H', font=ft)
        im = Image.new('RGBA', (rr - l, max(b, ascent[3]) - ascent[1]), (0, 0, 0, 0))
        dd = ImageDraw.Draw(im); x = -l
        for s, c in runs:
            dd.text((x, -ascent[1]), s, font=ft, fill=c)
            x += dd.textlength(s, font=ft)
        rendered.append(im)
    return rendered


def lockup(name, lines, layout, ground, gap_ratio=0.22, emb_h=None, pad=80):
    rows = text_img(lines, ground)
    lg = int(rows[0].height * gap_ratio)
    tw = max(r.width for r in rows); th = sum(r.height for r in rows) + lg * (len(rows) - 1)
    if layout == 'h':
        eh = emb_h or int(th * 1.55)
        e = emb.resize((eh, eh), Image.LANCZOS)
        g = int(eh * 0.09)
        W, H = pad * 2 + eh + g + tw, pad * 2 + max(eh, th)
        im = Image.new('RGBA', (W, H), ground + (255,))
        im.alpha_composite(e, (pad, (H - eh) // 2))
        y = (H - th) // 2; x0 = pad + eh + g
        for rr in rows:
            im.alpha_composite(rr, (x0, y)); y += rr.height + lg
    elif layout == 'v':
        eh = emb_h or int(tw * 0.62)
        e = emb.resize((eh, eh), Image.LANCZOS)
        g = int(eh * 0.16)
        W, H = pad * 2 + max(eh, tw), pad * 2 + eh + g + th
        im = Image.new('RGBA', (W, H), ground + (255,))
        im.alpha_composite(e, ((W - eh) // 2, pad))
        y = pad + eh + g
        for rr in rows:
            im.alpha_composite(rr, ((W - rr.width) // 2, y)); y += rr.height + lg
    else:  # text only
        W, H = pad * 2 + tw, pad * 2 + th
        im = Image.new('RGBA', (W, H), ground + (255,))
        y = pad
        for rr in rows:
            im.alpha_composite(rr, (pad, y)); y += rr.height + lg
    im.convert('RGB').save(OUT / f'{name}.png')
    return im


def variants(txt):
    """Three type treatments, each in a text colour."""
    return {
        'a': [([('AKSHAY', txt)], 220, 900, 62), ([('TECH CORE', txt)], 220, 900, 62)],
        'b': [([('AKSHAY ', txt), ('TECH CORE', ORANGE)], 160, 900, 62)],
        'c': [([('Akshay Tech Core', txt)], 150, 800, 100)],
    }


for gname, ground, txt in [('dark', BLACK, INK), ('light', PAPER, DARKTXT)]:
    v = variants(txt)
    lockup(f'a-stacked-h-{gname}', v['a'], 'h', ground)
    lockup(f'a-stacked-v-{gname}', v['a'], 'v', ground)
    lockup(f'b-oneline-h-{gname}', v['b'], 'h', ground, emb_h=300)
    lockup(f'c-sentence-h-{gname}', v['c'], 'h', ground, emb_h=300)
    lockup(f'a-text-{gname}', v['a'], 't', ground)
print('ok')
