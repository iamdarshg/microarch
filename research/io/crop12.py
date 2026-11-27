"""Crop + upscale a region of a rendered page image so the notes can be read.

usage: python crop12.py <image> x0 y0 x1 y1
  image = absolute path to the rendered png/webp
  x0..y1 = fractions 0..1 of that image

Note: the read_image tool re-hosts every image under a fresh
.dsh/attachments/v1/objects/<xx>/<sha256> path, so a hardcoded source silently
goes STALE after the next render.  Always pass the path explicitly.
"""
import sys
from PIL import Image

src = sys.argv[1]
x0, y0, x1, y1 = (float(v) for v in sys.argv[2:6])
im = Image.open(src).convert("RGB")
W, H = im.size
box = (int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H))
crop = im.crop(box)
scale = min(3.0, 2600.0 / max(crop.width, 1))
if scale > 1:
    crop = crop.resize((int(crop.width * scale), int(crop.height * scale)),
                       Image.LANCZOS)
out = r"D:\CodeProjects\small-board\work\crop.png"
crop.save(out)
print("source %dx%d  box %s -> %dx%d -> %s"
      % (W, H, box, crop.width, crop.height, out))