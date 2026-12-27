"""Smaller copies of the big photos, for grids on ordinary screens:  python3 site/thumbs.py   (needs Pillow)
photos/x.webp stays as it is and is used in the opened card and on very sharp phones. photos/s/x.webp is 400 pixels wide.
Run it after adding photos; build.py only offers the small copy when the file exists. Copies of removed photos are deleted."""
import os
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, "..", "photos"); S = os.path.join(P, "s"); W = 400
os.makedirs(S, exist_ok=True); made = kept = 0; want = set()
for f in sorted(os.listdir(P)):
    if not f.endswith(".webp"): continue
    src, dst = os.path.join(P, f), os.path.join(S, f)
    with Image.open(src) as im:
        if im.width < 480: continue
        if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src): want.add(f); kept += 1; continue
        t = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").resize((W, round(im.height * W / im.width)), Image.LANCZOS)
        if t.mode == "RGBA": t.putalpha(t.getchannel("A").point([v if v > 249 else round(v / 5) * 5 for v in range(256)]))          # see-through parts in 50 steps: looks the same, a quarter smaller
        t.save(dst, quality=80, method=6 if t.mode == "RGB" else 4)          # effort 6 is 70 times slower on transparent photos
    if os.path.getsize(dst) > os.path.getsize(src) * .8: os.remove(dst); continue          # no real saving: do not bother
    want.add(f); made += 1
gone = [f for f in os.listdir(S) if f not in want]
for f in gone: os.remove(os.path.join(S, f))
big = sum(os.path.getsize(os.path.join(P, f)) for f in want); small = sum(os.path.getsize(os.path.join(S, f)) for f in want)
print(f"{made} made, {kept} already there, {len(gone)} removed; {len(want)} photos: {big // 1024} KB -> {small // 1024} KB")
