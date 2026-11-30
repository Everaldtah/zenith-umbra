"""Kaien's ofuda (prop_kaien_talisman): a 0.20 x 0.07 m paper strip, slightly curled, painted (not baked) with an
original ward: a gold double border, a vermilion seal ring with a black-ink warding sigil, a brushed calligraphic spine,
a small red square stamp at the foot, and a faint cyan glow on the ward's ink (Kaien's seal light).

    blender -b --factory-startup -P wc_talisman.py -- <out.glb> <preview.png> [fast]

Frame (card): long axis glTF +Z (the foot at the origin, the top at +Z), width on +Y, paper-thin on X. ~250 triangles,
one material, one 1024 texture set (albedo / roughness-metal / emission).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import numpy as np
import wc_kit as K
from mathutils import Vector

K.init({})
L, W, T = 0.200, 0.070, 0.0012
NY, NZ = 4, 14
RES = 1024
# UV layout: front [0.02, 0.37] x [0.01, 0.99], back [0.40, 0.75] x [0.01, 0.99], rim: a paper patch at [0.80, 0.98]
FU0, FU1, BU0, BU1, V0, V1 = 0.02, 0.37, 0.40, 0.75, 0.01, 0.99


def curl(y, z):
    """the paper's curl (x offset): it bows along its length, cups a little across, and the top corner lifts"""
    s = z / L
    return 0.010 * (2 * s - 1) ** 2 - 0.006 + 0.0025 * (y / (W / 2)) ** 2 + 0.0030 * (y / (W / 2)) * max(0.0, s - 0.6) ** 2 / 0.16


bm = bmesh.new()
uvl = bm.loops.layers.uv.new("UVMap")
front, back = {}, {}
for i in range(NY + 1):
    for j in range(NZ + 1):
        y = -W / 2 + W * i / NY; z = L * j / NZ; x = curl(y, z)
        front[i, j] = bm.verts.new((x + T / 2, y, z))
        back[i, j] = bm.verts.new((x - T / 2, y, z))


def face(vs, uvs):
    f = bm.faces.new(vs)
    for lp, uv in zip(f.loops, uvs): lp[uvl].uv = uv
    return f


def fuv(i, j): return (FU0 + (FU1 - FU0) * i / NY, V0 + (V1 - V0) * j / NZ)
def buv(i, j): return (BU1 - (BU1 - BU0) * i / NY, V0 + (V1 - V0) * j / NZ)       # mirrored: reads right from behind


for i in range(NY):
    for j in range(NZ):
        face([front[i, j], front[i + 1, j], front[i + 1, j + 1], front[i, j + 1]], [fuv(i, j), fuv(i + 1, j), fuv(i + 1, j + 1), fuv(i, j + 1)])
        face([back[i, j + 1], back[i + 1, j + 1], back[i + 1, j], back[i, j]], [buv(i, j + 1), buv(i + 1, j + 1), buv(i + 1, j), buv(i, j)])
# the paper's edge
rim = [(i, 0) for i in range(NY)] + [(NY, j) for j in range(NZ)] + [(i, NZ) for i in range(NY, 0, -1)] + [(0, j) for j in range(NZ, 0, -1)]
for k in range(len(rim)):
    a, b = rim[k], rim[(k + 1) % len(rim)]
    u0 = 0.80 + 0.18 * k / len(rim); u1 = 0.80 + 0.18 * (k + 1) / len(rim)
    face([front[a], back[a], back[b], front[b]], [(u0, 0.90), (u0, 0.95), (u1, 0.95), (u1, 0.90)])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("Ofuda"); bm.to_mesh(me); bm.free()
obj = bpy.data.objects.new("Ofuda", me); K.col.objects.link(obj)
K.activate(obj)
bpy.ops.object.shade_smooth()
me.set_sharp_from_angle(angle=math.radians(50))
print("TRIS Ofuda", K.tri_count(me))

# ------------------------------------------------------------------ paint the texture set (numpy, in the card's own (u, v))
H = Wd = RES
yy, xx = np.mgrid[0:H, 0:Wd].astype(np.float32)
U = (xx + 0.5) / Wd; Vv = (yy + 0.5) / H          # image rows go bottom -> top in Blender's pixel buffer
rng = np.random.default_rng(7)


def srgb2lin(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hexc(h):
    h = h.lstrip("#"); return srgb2lin([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


albedo = np.zeros((H, Wd, 3), np.float32); rough = np.full((H, Wd), 0.85, np.float32); metal = np.zeros((H, Wd), np.float32)
emit = np.zeros((H, Wd, 3), np.float32)
PAPER = hexc("#f1e2bb"); PAPER_EDGE = hexc("#dcc597"); GOLD = hexc("#d9a441"); RED = hexc("#c0283a"); INK = hexc("#17141a")
GLOW = hexc("#5fe8ff")

# soft paper fibres: smoothed noise
noise = rng.random((H // 8, Wd // 8)).astype(np.float32)
noise = np.kron(noise, np.ones((8, 8), np.float32))
for _ in range(2):
    noise = (noise + np.roll(noise, 4, 0) + np.roll(noise, -4, 0) + np.roll(noise, 4, 1) + np.roll(noise, -4, 1)) / 5
fib = rng.random((H, Wd)).astype(np.float32) * 0.5 + noise * 0.5


def card_uv(u0, u1):
    """the card's local coordinates (cu across 0..1, cv along 0..1) for the region [u0, u1] x [V0, V1]"""
    return (U - u0) / (u1 - u0), (Vv - V0) / (V1 - V0)


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / max(1e-9, dx * dx + dy * dy), 0, 1)
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


def stroke(cu, cv, pts, w0, w1, aspect):
    """a brush stroke along pts (card units), width tapering w0 -> w1; returns coverage 0..1 (anti-aliased)"""
    best = np.full(cu.shape, 1e9, np.float32)
    n = len(pts) - 1
    for k in range(n):
        (ax, ay), (bx, by) = pts[k], pts[k + 1]
        d, t = seg_dist(cu, cv * aspect, ax, ay * aspect, bx, by * aspect)
        f = (k + t) / n
        w = w0 + (w1 - w0) * f
        best = np.minimum(best, d - w)
    px = 1.0 / (FU1 - FU0) / Wd
    return np.clip(0.5 - best / px, 0, 1)


def ring(cu, cv, c, r0, r1, aspect):
    d = np.hypot(cu - c[0], (cv - c[1]) * aspect)
    px = 1.0 / (FU1 - FU0) / Wd
    return np.clip(np.minimum(d - r0, r1 - d) / px + 0.5, 0, 1)


def paint_side(u0, u1, full=True):
    cu, cv = card_uv(u0, u1)
    inside = (cu >= -0.01) & (cu <= 1.01) & (cv >= -0.01) & (cv <= 1.01)
    aspect = L / W                                   # cv units -> cu units
    # paper with an aged edge
    edge = np.minimum(np.minimum(cu, 1 - cu), np.minimum(cv, 1 - cv) * aspect)
    age = np.clip(1 - edge / 0.10, 0, 1) ** 2
    col = PAPER[None, None, :] * (0.94 + 0.10 * fib[..., None]) * (1 - age[..., None]) + PAPER_EDGE[None, None, :] * age[..., None] * (0.9 + 0.1 * fib[..., None])
    gold = np.zeros(cu.shape, np.float32)
    # gold double border
    for inset, wd in ((0.070, 0.022), (0.130, 0.010)):
        dist = np.minimum(np.minimum(cu - inset, 1 - inset - cu), np.minimum(cv * aspect - inset, (1 - cv) * aspect - inset))
        px = 1.0 / (FU1 - FU0) / Wd
        gold = np.maximum(gold, np.clip(np.minimum(dist + wd, -dist + wd) / px * 0.5 + 0.5, 0, 1) * (dist > -wd - 0.02))
    red = np.zeros(cu.shape, np.float32); ink = np.zeros(cu.shape, np.float32); glow = np.zeros(cu.shape, np.float32)
    if full:
        # the vermilion seal ring near the top, a black warding eye inside it (an original sigil, not a character)
        c = (0.5, 0.775)
        red = np.maximum(red, ring(cu, cv, (c[0], c[1]), 0.255, 0.330, aspect))
        def P(du, dv): return (c[0] + du, c[1] + dv / aspect)
        eye_up = K.catmull([P(-0.19, 0.0), P(-0.10, 0.075), P(0.0, 0.098), P(0.10, 0.075), P(0.19, 0.0)], 6)
        eye_dn = K.catmull([P(-0.19, 0.0), P(-0.10, -0.075), P(0.0, -0.098), P(0.10, -0.075), P(0.19, 0.0)], 6)
        sig_strokes = [(eye_up, 0.022, 0.010), (eye_dn, 0.022, 0.010), ([P(0.0, 0.22), P(0.0, 0.13)], 0.024, 0.008),
                       ([P(0.0, -0.13), P(0.0, -0.22)], 0.008, 0.024)]
        sig = ring(cu, cv, P(0.0, 0.0), 0.0, 0.040, aspect)
        core = ring(cu, cv, P(0.0, 0.0), 0.0, 0.018, aspect)
        for pts, w0, w1 in sig_strokes:
            sig = np.maximum(sig, stroke(cu, cv, pts, w0, w1, aspect))
            core = np.maximum(core, stroke(cu, cv, pts, w0 * 0.35, w1 * 0.35, aspect))
        ink = np.maximum(ink, sig); glow = np.maximum(glow, core)
        # the ward script down the strip: a wavering spine with chevrons, a ring and two curls (abstract brushwork)
        def spiral(cx, cv0, r0, a0, turn, n=32):
            pts = []
            for i in range(n):
                t = i / (n - 1); a = a0 + turn * 2.2 * math.pi * t; r = r0 * (1 - 0.8 * t)
                pts.append((cx + math.cos(a) * r, cv0 + math.sin(a) * r / aspect))
            return pts
        strokes = [
            (K.catmull([(0.50, 0.645), (0.515, 0.590), (0.488, 0.500), (0.512, 0.400), (0.492, 0.300), (0.50, 0.215)], 5), 0.040, 0.006),
            ([(0.50, 0.600), (0.40, 0.632), (0.33, 0.664)], 0.026, 0.008),
            ([(0.51, 0.600), (0.61, 0.632), (0.68, 0.664)], 0.026, 0.008),
            ([(0.50, 0.405), (0.40, 0.375), (0.34, 0.343)], 0.024, 0.008),
            ([(0.51, 0.405), (0.61, 0.375), (0.67, 0.343)], 0.024, 0.008),
            (spiral(0.33, 0.292, 0.085, 0.0, 1), 0.020, 0.006),
            (spiral(0.67, 0.292, 0.085, math.pi, -1), 0.020, 0.006),
        ]
        cal = ring(cu, cv, (0.50, 0.500), 0.085, 0.118, aspect)
        calc = ring(cu, cv, (0.50, 0.500), 0.095, 0.108, aspect)
        for (x, v) in ((0.30, 0.545), (0.70, 0.545), (0.30, 0.455), (0.70, 0.455)):
            cal = np.maximum(cal, ring(cu, cv, (x, v), 0.0, 0.022, aspect))
        for pts, w0, w1 in strokes:
            cal = np.maximum(cal, stroke(cu, cv, pts, w0, w1, aspect))
            calc = np.maximum(calc, stroke(cu, cv, pts, w0 * 0.3, w1 * 0.3, aspect))
        ink = np.maximum(ink, cal); glow = np.maximum(glow, calc * 0.8)
        # a red square stamp at the foot with a paper-coloured fret inside
        sq = (np.abs(cu - 0.5) < 0.17) & (np.abs((cv - 0.115) * aspect) < 0.17)
        fret = stroke(cu, cv, [(0.40, 0.085), (0.40, 0.145), (0.60, 0.145), (0.60, 0.100), (0.47, 0.100), (0.47, 0.125), (0.53, 0.125)], 0.020, 0.020, aspect)
        red = np.maximum(red, sq.astype(np.float32) * (1 - fret))
    else:
        # the back: a small red seal and a single gold-ringed dot
        red = np.maximum(red, ring(cu, cv, (0.5, 0.5), 0.16, 0.22, aspect) * 0.85)
        red = np.maximum(red, stroke(cu, cv, [(0.5, 0.47), (0.5, 0.53)], 0.05, 0.05, aspect) * 0.85)
    col = col * (1 - gold[..., None]) + GOLD[None, None, :] * gold[..., None]
    col = col * (1 - red[..., None]) + RED[None, None, :] * (0.9 + 0.1 * fib[..., None]) * red[..., None]
    col = col * (1 - ink[..., None]) + INK[None, None, :] * ink[..., None]
    m = inside
    albedo[m] = col[m]
    rough[m] = (0.85 * (1 - gold) + 0.34 * gold - 0.2 * ink * (1 - gold))[m]
    metal[m] = (0.9 * gold)[m]
    emit[m] = (GLOW[None, None, :] * glow[..., None] * 0.30)[m]


albedo[...] = PAPER * (0.94 + 0.10 * fib[..., None])          # the rim + gutters: paper
paint_side(FU0, FU1, True)
paint_side(BU0, BU1, False)


def to_image(name, rgb, colorspace):
    img = bpy.data.images.new(name, Wd, H, alpha=False)
    img.colorspace_settings.name = colorspace
    px = np.ones((H, Wd, 4), np.float32); px[..., :3] = rgb
    if colorspace == "sRGB":
        px[..., :3] = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(np.clip(rgb, 0, None), 1 / 2.4) - 0.055)
    img.pixels.foreach_set(px.ravel())
    os.makedirs(os.path.join(K.WORK, "Ofuda"), exist_ok=True)
    img.filepath_raw = os.path.join(K.WORK, "Ofuda", name + ".png"); img.file_format = "PNG"; img.save()
    return img


imgs = {"albedo": to_image("Ofuda_albedo", albedo, "sRGB"),
        "rm": to_image("Ofuda_rm", np.stack([np.zeros_like(rough), rough, metal], -1), "Non-Color"),
        "emit": to_image("Ofuda_emit", emit, "sRGB")}
K.final_material_export(obj, "Ofuda", imgs, 3.0, "card", "card")
