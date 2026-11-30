"""Overwatch-style hero-select portrait: the model render (render_portrait.py, RGBA) over a backdrop in the hero's colour -
a vertical gradient from the hero colour (lifted, desaturated) to deep navy, a soft light bloom behind the head, two
faint diagonal light shafts, a cool rim glow round the silhouette and a darkened foot for the name label. Writes the
three sizes the games use:

    python compose_portrait.py <hero id> <bust.png> <web portrait_<id>.webp (256)> <hq portrait_<id>.webp (512)> <unity portrait_<id>.jpg (512)>
"""
import re, sys, os
import numpy as np, cv2
from PIL import Image

hid, bust_p, web_p, hq_p, unity_p = sys.argv[1:6]
src = open(os.path.expanduser("~/Projects/zu-ow-web/src/data/heroes.ts"), encoding="utf-8").read()
m = re.search(r"id: '" + hid + r"', name:.*?color: '(#[0-9a-fA-F]{6})'", src, re.S)
col = np.array([int(m.group(1)[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255 if m else np.array([0.6, 0.7, 0.9], np.float32)
team = "umbra" if re.search(r"id: '" + hid + r"', name:[^\n]*team: 'umbra'", src) else "zenith"

S = 1024
bust = np.array(Image.open(bust_p).convert("RGBA").resize((S, S), Image.LANCZOS)).astype(np.float32) / 255
y = np.linspace(0, 1, S)[:, None, None]; x = np.linspace(0, 1, S)[None, :, None]
# the backdrop: hero colour (desaturated, lifted) at the top to deep navy at the foot
grey = col.mean()
top = (col * 0.55 + grey * 0.45) * 0.62 + 0.10
bot = np.array([0.035, 0.045, 0.075], np.float32)
bg = top * (1 - y) ** 1.25 + bot * (1 - (1 - y) ** 1.25)
bg = np.broadcast_to(bg, (S, S, 3)).copy()
# a soft bloom behind the head, two faint diagonal shafts (Overwatch's lit-studio backdrop)
r = np.sqrt((x - 0.52) ** 2 + ((y - 0.36) * 1.1) ** 2)
bg += (col * 0.5 + 0.5) * (0.30 * np.exp(-(r / 0.30) ** 2))
for off, w, k in ((0.18, 0.07, 0.05), (0.42, 0.04, 0.035)):
    d = np.abs((x - y * 0.55) - off)
    bg += k * np.exp(-(d / w) ** 2) * (1 - y)
bg = np.clip(bg, 0, 1)
# a cool / team-coloured rim glow hugging the silhouette
a = bust[..., 3]
halo = cv2.GaussianBlur(a, (0, 0), 14) - a * 0.85
rim_c = np.array([0.45, 0.78, 1.0] if team == "zenith" else [1.0, 0.42, 0.50], np.float32)
bg = np.clip(bg + np.clip(halo, 0, 1)[..., None] * rim_c * 0.35, 0, 1)
out = bust[..., :3] * a[..., None] + bg * (1 - a[..., None])
# the foot darkens for the name label; a gentle vignette
out *= (1 - 0.45 * np.clip((y - 0.62) / 0.38, 0, 1) ** 1.6)
v = np.sqrt((x - 0.5) ** 2 + (y - 0.45) ** 2)
out *= (1 - 0.25 * np.clip(v - 0.35, 0, 1))
img = Image.fromarray(np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8))
for p, size in ((web_p, 256), (hq_p, 512), (unity_p, 512)):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    im = img.resize((size, size), Image.LANCZOS)
    if p.lower().endswith(".webp"): im.save(p, "WEBP", quality=90, method=6)
    else: im.save(p, quality=92)
print("portrait", hid, team, m.group(1) if m else "?")
