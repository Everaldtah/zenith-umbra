"""Overwatch-style stylised-PBR repaint of any hero's texture set (generalised from compose.py, which did Haruto):
the hero GLB's own base colour + the lighting data baked into its UV layout (bake_hero.py) -> a cleaner painted texture set.

    python compose_hero.py <hero id> <hero.glb> <bakes dir> <out dir>

Writes <out>/basecolor.png, rm.png (glTF: G roughness, B metallic), emissive.png (the glow only), compare.jpg.
- surfaces: the generator's colours are clustered (k-means in Lab) into the hero's paint zones; skin, gold and each hero's
  glowing parts are found by colour (HERO table) and take precedence
- clean: two edge-preserving passes, then inside each zone the mottling is smoothed toward the zone's own local average (a
  masked blur - zone boundaries never bleed) and gently toward the zone's colour: painted flats, no hue shifts
- paint: lighter on surfaces facing up, darker toward the feet, soft occlusion, darker cavities, lighter worn edges - only
  where the bake covers the model (the gaps between UV islands keep their colour, or dark halos bleed into the seams)
- the face stays close to the original so the eyes, brows and mouth keep their drawing
- materials: roughness / metal per zone (gold = metal when the hero's gold is metal, dark armour a little); the glow mask
"""
import io, json, struct, sys, os
import numpy as np, cv2
from PIL import Image

hero, glb, bakes, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
os.makedirs(out, exist_ok=True)

# glow: hue ranges (deg), min saturation, min value; gold: (hue lo, hue hi) treated as metal, or None; skin: face protection
HERO = {
    "tenkai":   dict(glow=[(168, 215, 0.40, 0.55)], gold=(30, 58), skin=False, mech=True),
    "gorgoth":  dict(glow=[(0, 12, 0.70, 0.72), (345, 360, 0.70, 0.72)], gold=None, skin=False, mech=True),
    "mirei":    dict(glow=[(182, 218, 0.50, 0.78)], gold=(32, 56), skin=True, glow_k=0.7),
    "kaien":    dict(glow=[(170, 200, 0.45, 0.62)], gold=(32, 56), skin=True),
    "raijin":   dict(glow=[(195, 215, 0.55, 0.85)], gold=None, skin=True),
    "yuzu":     dict(glow=[], gold=(36, 56), skin=True),
    "nocturne": dict(glow=[], gold=None, skin=True),
    "hex":      dict(glow=[(265, 300, 0.55, 0.70)], gold=None, skin=True, glow_k=0.6),
    "kagemaru": dict(glow=[], gold=None, skin=True),
    "enra":     dict(glow=[(12, 48, 0.62, 0.78)], gold=None, skin=True),
    "gantetsu": dict(glow=[(14, 42, 0.78, 0.86)], gold=(38, 56), skin=True),
    "hibiki":   dict(glow=[], gold=None, skin=True),
    "tomoe":    dict(glow=[(160, 190, 0.45, 0.70)], gold=(34, 56), skin=True),
    "hayate":   dict(glow=[(165, 192, 0.55, 0.85)], gold=None, skin=True),
    "seiran":   dict(glow=[(200, 232, 0.50, 0.78)], gold=None, skin=True),
    "haruto":   dict(glow=[(170, 210, 0.35, 0.45)], gold=(28, 58), skin=True),
}
cfg = HERO[hero]


def glb_images(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
    off = 20 + n; bn = struct.unpack("<I", b[off:off + 4])[0]; bin_ = b[off + 8:off + 8 + bn]
    res = {}
    mat = j["materials"][0]; pbr = mat["pbrMetallicRoughness"]
    def src(ti):
        t = j["textures"][ti]; return t.get("source", t.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
    for role, ti in (("base", pbr["baseColorTexture"]["index"]), ("rm", pbr.get("metallicRoughnessTexture", {}).get("index"))):
        if ti is None: continue
        im = j["images"][src(ti)]; bv = j["bufferViews"][im["bufferView"]]
        data = bin_[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
        res[role] = np.array(Image.open(io.BytesIO(data)).convert("RGB"))
    return res


imgs = glb_images(glb)
base = imgs["base"]
H, W = base.shape[:2]


def load_bake(name):
    a = cv2.imread(os.path.join(bakes, name + ".png"), cv2.IMREAD_UNCHANGED)
    a = a[..., 0] if a.ndim == 3 else a
    a = cv2.resize(a.astype(np.float32) / (65535.0 if a.dtype == np.uint16 else 255.0), (W, H), interpolation=cv2.INTER_CUBIC)
    return np.clip(a, 0, 1)


ao, curv, up, height = (load_bake(n) for n in ("ao", "curv", "up", "height"))
cover_hard = curv > 0.05
cover = cv2.GaussianBlur(cover_hard.astype(np.float32), (0, 0), 1.0)

# ------------------------------------------------------------------ zones
hsv = cv2.cvtColor(base, cv2.COLOR_RGB2HSV).astype(np.float32)
h, s, v = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255


def hue_in(lo, hi):
    return (h >= lo) & (h <= hi)


glow = np.zeros((H, W), bool)
for lo, hi, smin, vmin in cfg["glow"]:
    glow |= hue_in(lo, hi) & (s > smin) & (v > vmin)
# a glow zone is a solid painted panel, not stray noise pixels: open away the specks
glow = cv2.morphologyEx(glow.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)
gold = hue_in(*cfg["gold"]) & (s > 0.40) & (v > 0.34) & ~glow if cfg["gold"] else np.zeros((H, W), bool)
skin = (hue_in(6, 32) & (s > 0.16) & (s < 0.62) & (v > 0.45) & ~glow & ~gold) if cfg["skin"] else np.zeros((H, W), bool)

smooth = cv2.bilateralFilter(base, 9, 38, 7)
smooth = cv2.bilateralFilter(smooth, 9, 30, 7)
lab = cv2.cvtColor(smooth, cv2.COLOR_RGB2LAB).astype(np.float32)
# the rest: k-means paint zones (fitted on the covered texels)
rest = cover_hard & ~glow & ~gold & ~skin
samp = lab[rest]
if len(samp) > 200000: samp = samp[np.random.default_rng(1).choice(len(samp), 200000, replace=False)]
K = 9
crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.5)
_, _, centres = cv2.kmeans(samp.astype(np.float32), K, None, crit, 3, cv2.KMEANS_PP_CENTERS)
best = np.full((H, W), np.inf, np.float32); zone = np.zeros((H, W), np.int16)
for z, c in enumerate(centres):                                   # (one centre at a time: a 4K x K distance cube is GBs)
    dz = ((lab - c) ** 2).sum(-1); m = dz < best; best[m] = dz[m]; zone[m] = z
del best
zone[glow] = K; zone[gold] = K + 1; zone[skin] = K + 2          # special zones after the k-means ones
NZ = K + 3

clean = cv2.cvtColor(smooth, cv2.COLOR_RGB2LAB).astype(np.float32)
# a gentle pull of each paint zone's colour (a, b) toward the zone's own mean
for z in range(K):
    m = (zone == z) & cover_hard
    if m.sum() < 500: continue
    mean_ab = clean[..., 1:][m].mean(0)
    clean[..., 1:][m] = clean[..., 1:][m] * 0.8 + mean_ab * 0.2
clean = cv2.cvtColor(np.clip(clean, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32) / 255
# painted flats: each zone smoothed toward its own local average (masked blur)
for z in list(range(K)) + [K + 1]:
    m = (zone == z).astype(np.float32)
    if m.sum() < 500: continue
    num = cv2.GaussianBlur(clean * m[..., None], (0, 0), 7); den = cv2.GaussianBlur(m, (0, 0), 7)[..., None]
    local = num / np.maximum(den, 1e-4)
    w_ = (m * (0.3 if z == K + 1 else 0.55))[..., None]
    clean = clean * (1 - w_) + local * w_

# the face: keep its drawing
orig = base.astype(np.float32) / 255
if cfg["skin"]:
    face = cv2.dilate(skin.astype(np.uint8), np.ones((25, 25), np.uint8))
    face = cv2.GaussianBlur(face.astype(np.float32), (0, 0), 6)
else:
    face = np.zeros((H, W), np.float32)
clean = clean * (1 - face[..., None] * 0.7) + orig * (face[..., None] * 0.7)

# ------------------------------------------------------------------ paint the light
light = (0.94 + 0.14 * up) * (0.96 + 0.06 * height)
occl = 0.74 + 0.26 * ao
convex = np.clip((curv - 0.52) / 0.06, 0, 1) * cover
cavity = np.clip((0.48 - curv) / 0.06, 0, 1) * cover
k = light * occl * (1 - 0.12 * cavity)
k = k * cover + (1 - cover)
k = k * (1 - face * 0.6) + face * 0.6 * (0.94 + 0.08 * up)
painted = clean * k[..., None]
painted = painted + (1 - painted) * (convex * 0.16)[..., None]
hsv2 = cv2.cvtColor(np.clip(painted * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
hsv2[..., 1] = np.clip(hsv2[..., 1] * 1.06, 0, 255)
painted = cv2.cvtColor(hsv2.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32) / 255
painted = np.clip((painted - 0.5) * 1.05 + 0.52, 0, 1)

# ------------------------------------------------------------------ roughness / metal / glow
labc = cv2.cvtColor(np.clip(clean * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
Lc = labc[..., 0] / 2.55; Cc = np.hypot(labc[..., 1] - 128, labc[..., 2] - 128)
rough = np.where(Lc > 72, 0.38, np.where(Lc < 28, 0.56, 0.42)).astype(np.float32)
rough = np.where((Cc > 30) & (Lc >= 28), 0.34, rough)            # saturated paint: glossier
metal = np.where((Lc < 28) & (Cc < 14), 0.12 if not cfg.get("mech") else 0.35, 0.0).astype(np.float32)
if cfg.get("mech"): metal = np.where((Lc >= 28) & (Cc < 14), 0.25, metal)       # a mech's bare plates
rough[gold] = 0.28; metal[gold] = 1.0
rough[glow] = 0.18; metal[glow] = 0.0
rough[skin] = 0.62; metal[skin] = 0.0
rough = cv2.GaussianBlur(rough, (0, 0), 2); metal = cv2.GaussianBlur(metal, (0, 0), 2)
rough = np.clip(rough - convex * 0.05 + cavity * 0.08, 0.05, 1)
rm = np.dstack([np.ones_like(rough), rough, metal])
gm = cv2.GaussianBlur(glow.astype(np.float32), (0, 0), 1.5) * cfg.get("glow_k", 0.85)
emis = painted * gm[..., None]

save = lambda name, a: Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(out, name))
save("basecolor.png", painted); save("rm.png", rm); save("emissive.png", emis)
cmp = np.hstack([cv2.resize(orig, (1024, 1024)), cv2.resize(painted, (1024, 1024))])
Image.fromarray(np.clip(cmp * 255, 0, 255).astype(np.uint8)).save(os.path.join(out, "compare.jpg"), quality=88)
print(hero, "zones", [int((zone == z).sum()) for z in range(NZ)], "glow px", int(glow.sum()), "gold px", int(gold.sum()),
      "skin px", int(skin.sum()), "->", out)
