"""Price B-roll: crop the ORIGINAL Meesho screenshot (status bar and delivery address out, nothing drawn on it)
and make the small "*Price may vary" caption. Writes price/<key>.png and price/pricevary.png.
usage: uv run python pricecard.py haul.json o1 [crop=W:H:X:Y]   default crop 1170:1400:0:300 (iPhone screenshot)"""
import sys, os, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from cfg import load, outfit
c = load(); key = sys.argv[2]; o = outfit(c, key)
crop = sys.argv[3].split("=", 1)[1] if len(sys.argv) > 3 else o.get("screenshot_crop", "1170:1400:0:300")
out = os.path.join(c["dirs"]["price"], f"{key}.png")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", o["screenshot"], "-vf",
                f"crop={crop},pad=iw+24:ih+24:12:12:color=white", out], check=True)
cap = os.path.join(c["dirs"]["price"], "pricevary.png")
if not os.path.exists(cap):
    im = Image.new("RGBA", (400, 60), (0, 0, 0, 0)); sh = im.copy()
    f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 32)
    ImageDraw.Draw(sh).text((22, 12), "*Price may vary", font=f, fill=(0, 0, 0, 220))
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    ImageDraw.Draw(im).text((20, 10), "*Price may vary", font=f, fill=(255, 255, 255, 255))
    Image.alpha_composite(sh, im).save(cap)
print(out, cap)
