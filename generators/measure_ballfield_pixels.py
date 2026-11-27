"""Measure the RK3562 ball-field pitches from the datasheet's own raster drawing.

The bottom view (Fig.2-3) is an embedded bitmap, not vector art.  We extract it,
find the dark ball blobs, and derive:
  * how many distinct pitch values exist,
  * which zone (periphery vs core) uses which pitch,
  * the ball-field extent, so pitches can be converted to millimetres.

This decides whether the EasyEDA land pattern (0.50 mm on the 27x27 outer grid,
0.65 mm on the 15x15 core) matches Rockchip, or is transposed.
"""
import os
from collections import Counter, defaultdict

import pymupdf
from PIL import Image

OUT = r"D:\CodeProjects\small-board\research\rk3562"
PDF = os.path.join(OUT, "RK3562_datasheet_LCSC.pdf")

doc = pymupdf.open(PDF)
page = doc[15]

# Pick the large embedded image on this page
best = None
for im in page.get_images(full=True):
    xref, _, w, h = im[0], im[1], im[2], im[3]
    if best is None or w * h > best[2] * best[3]:
        best = (xref, im, w, h)
xref = best[0]
info = doc.extract_image(xref)
path = os.path.join(OUT, f"p16_img_{xref}.png")
open(path, "wb").write(info["image"])
print(f"extracted xref {xref} {best[2]}x{best[3]} -> {path}")

img = Image.open(path).convert("L")
W, H = img.size
print(f"image {W}x{H}")

px = img.load()
# Ball blobs are small dark rings/discs on white. Build a binary mask.
mask = [[1 if px[x, y] < 140 else 0 for x in range(W)] for y in range(H)]

# Connected components (4-neighbour, iterative flood fill)
label = [[0] * W for _ in range(H)]
blobs = []
cur = 0
for sy in range(H):
    for sx in range(W):
        if mask[sy][sx] and not label[sy][sx]:
            cur += 1
            stack = [(sx, sy)]
            label[sy][sx] = cur
            pts = []
            while stack:
                x, y = stack.pop()
                pts.append((x, y))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < W and 0 <= ny < H and mask[ny][nx] and not label[ny][nx]:
                        label[ny][nx] = cur
                        stack.append((nx, ny))
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            w = max(xs) - min(xs) + 1
            h = max(ys) - min(ys) + 1
            blobs.append(dict(n=len(pts), x0=min(xs), y0=min(ys), w=w, h=h,
                              cx=sum(xs) / len(xs), cy=sum(ys) / len(ys)))

print(f"blobs found: {len(blobs)}")
sizes = Counter((b["w"], b["h"]) for b in blobs if b["w"] <= 30 and b["h"] <= 30)
print("small-blob size histogram (top 10):", sizes.most_common(10))

# Balls: nearly square, small, moderate pixel count (ring or filled disc)
balls = [b for b in blobs
         if 4 <= b["w"] <= 22 and 4 <= b["h"] <= 22
         and abs(b["w"] - b["h"]) <= 3
         and b["n"] >= 12]
print(f"\ncandidate balls: {len(balls)}")
if balls:
    dims = Counter((b["w"], b["h"]) for b in balls).most_common(5)
    print("ball dims:", dims)

xs = sorted({round(b["cx"], 1) for b in balls})
ys = sorted({round(b["cy"], 1) for b in balls})
print(f"\ndistinct x centres: {len(xs)}")
print("xs:", xs)
print(f"distinct y centres: {len(ys)}")
print("ys:", ys)


def steps(vals):
    return Counter(round(vals[i + 1] - vals[i], 1) for i in range(len(vals) - 1))


print("\nx spacing histogram:", sorted(steps(xs).items()))
print("y spacing histogram:", sorted(steps(ys).items()))
