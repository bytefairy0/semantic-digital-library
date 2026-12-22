"""Fig. 1 with its IEEE caption drawn underneath (8 pt Times at the printed size of 7 in)."""
import sys
from PIL import Image, ImageDraw, ImageFont
src, out = sys.argv[1], sys.argv[2]
img = Image.open(src).convert("RGB")
W = img.width
px_per_pt = W / (7 * 72)                       # printed 7 in wide
font = ImageFont.truetype("C:/Windows/Fonts/times.ttf", round(8 * px_per_pt))
caption = ("Fig. 1.  Conceptual model (T-Box). Blue arrows are object properties from domain to range "
           "([F] functional, [IF] inverse-functional); dashed arrows are subclass links to reused Schema.org "
           "classes; rows inside a box are datatype properties.")
lines, line = [], ""
for word in caption.split(" "):
    trial = (line + " " + word).strip() if line else word
    if font.getlength(trial) > W:
        lines.append(line); line = word
    else:
        line = trial
lines.append(line)
lh = round(9.5 * px_per_pt)
canvas = Image.new("RGB", (W, img.height + round(6 * px_per_pt) + lh * len(lines)), "white")
canvas.paste(img, (0, 0))
d = ImageDraw.Draw(canvas)
for k, t in enumerate(lines):
    d.text((0, img.height + round(6 * px_per_pt) + k * lh), t, font=font, fill="black")
canvas.save(out, dpi=(W / 7, W / 7))
print(canvas.size, len(lines), "caption lines")
