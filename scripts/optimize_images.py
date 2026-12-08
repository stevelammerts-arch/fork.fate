"""Mobile speed: make WebP copies of heavy PNG/JPG art in frontend/public and point the
app's code at them. Originals stay in place (icons, splash screens, share cards and
store assets keep using PNG). Re-runnable: skips images whose WebP is up to date."""
import os
import re
import sys
from pathlib import Path
from PIL import Image

PUB = Path("/app/frontend/public")
SRC = Path("/app/frontend/src")
SKIP_DIRS = {"splash", "store-assets", "promo", "screenshots"}
MIN_BYTES = 120_000
MAX_DIM = 2048       # keeps desktop sharp; WebP does the heavy lifting
QUALITY = 82

converted = {}
for p in PUB.rglob("*"):
    if p.suffix.lower() not in (".png", ".jpg", ".jpeg") or set(p.relative_to(PUB).parts[:-1]) & SKIP_DIRS:
        continue
    if p.stat().st_size < MIN_BYTES or p.name.startswith(("icon", "apple-touch", "favicon", "og-", "ff-card")):
        continue
    out = p.with_suffix(".webp")
    if not (out.exists() and out.stat().st_mtime >= p.stat().st_mtime):
        im = Image.open(p)
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        if max(im.size) > MAX_DIM:
            im.thumbnail((MAX_DIM, MAX_DIM), Image.LANCZOS)
        im.save(out, "WEBP", quality=QUALITY, method=6)
    if out.stat().st_size < p.stat().st_size * 0.7:
        converted["/" + str(p.relative_to(PUB))] = "/" + str(out.relative_to(PUB))
    else:
        out.unlink()

# Point literal references in the app code at the WebP versions.
changed = 0
for f in list(SRC.rglob("*.js")) + list(SRC.rglob("*.jsx")) + list(SRC.rglob("*.css")):
    s = f.read_text()
    n = s
    for old, new in converted.items():
        n = re.sub(re.escape(old) + r"(?=[\"'`)?#\s])", new, n)
    if n != s:
        f.write_text(n)
        changed += 1

before = sum((PUB / k[1:]).stat().st_size for k in converted)
after = sum((PUB / v[1:]).stat().st_size for v in converted.values())
print(f"{len(converted)} images: {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB; {changed} source files updated")
if "-v" in sys.argv:
    print("\n".join(sorted(converted)))
