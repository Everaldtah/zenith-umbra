"""prop_enra_chainblade - one of Enra "The Crimson Oni"'s Hellfire Chains blades (dark red, black iron, ember #ff5a1f).

A broad forward-curved hooked cleaver (~0.75 m): a dark blade cracked with glowing ember veins that run hottest along the
edge, a black-iron spine bar with rivets and two back-swept horn spurs, a row of bone oni fangs along the edge by the
guard; an oni-head guard (black iron block, red lacquer masks with ember eyes and fangs, two bone horns sweeping forward
over the spine); a short red leather-wrapped grip between iron bands, and a ring pommel the chain runs from.

Frame (glTF axes): long axis +Z (tip +Z, the ring pommel at -Z, Z ~ 0), the edge -Y, the spine +Y, flat in YZ (thin X).
    blender -b --factory-startup -P enra_chainblade.py -- <out.glb> <preview.png> <preview_side.png> [fast]
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_blendB as K
from mathutils import Vector

OUT, PREV, SIDE, FAST = K.args()
K.reset()
EMBER = K.srgb("#ff5a1f"); HOT = K.srgb("#ffb347")


def paint_blade(c):
    bv = c.attr("bv"); bu = c.attr("bu")
    P = c.P()
    warp = c.noise(P, 38.0, 3.0, 0.55, out='Color')
    q = c.n("ShaderNodeVectorMath"); q.operation = 'MULTIPLY_ADD'
    c.set(q.inputs[0], warp); q.inputs[1].default_value = (0.012, 0.012, 0.012); c.set(q.inputs[2], P)
    ed = c.voronoi(q.outputs[0], 21.0, 'DISTANCE_TO_EDGE')
    ed2 = c.voronoi(q.outputs[0], 52.0, 'DISTANCE_TO_EDGE')
    heat = c.add(c.mul(c.sub(1.0, bv), 1.15), c.mul(c.noise(P, 7.0, 2.0, 0.5), 0.5))
    hb = c.ss(heat, 0.78, 1.15)
    big = c.mul(c.ss(ed, c.mad(hb, 0.030, 0.012), c.mad(hb, 0.012, 0.003)), c.ss(heat, 0.70, 0.90))
    small = c.mul(c.ss(ed2, 0.030, 0.010), c.ss(heat, 1.08, 1.30))
    crack = c.mx(big, c.mul(small, 0.75))
    crack = c.mul(crack, c.ss(bu, 0.02, 0.06))
    edge = c.ss(bv, 0.075, 0.0)
    bevel = c.ss(bv, 0.20, 0.17)                                        # the ground edge bevel: heat-tinted iron
    body = K.srgb("#3b2b2e"); bevc = K.srgb("#5a3229"); core = c.mix(c.mul(c.ss(crack, 0.6, 1.0), hb), K.srgb("#b0200c"), c.mix(c.ss(crack, 0.85, 1.0), EMBER, HOT))
    col = c.mix(bevel, body, bevc)
    col = c.mix(c.mul(c.ss(bv, 0.9, 1.0), 0.6), col, K.srgb("#221a1c"))
    col = c.mix(crack, col, core)
    col = c.mix(edge, col, c.mix(c.ss(bv, 0.04, 0.0), EMBER, HOT))
    em = c.cadd(c.scale(core, c.mul(crack, c.mad(hb, 0.30, 0.16))), c.scale(EMBER, c.mul(edge, 0.55)))
    return dict(base=col, emit=em, flat=c.mx(crack, edge), rough=c.lin(bevel, 0, 1, 0.48, 0.34), metal=0.55)


def paint_wrap(c):
    th = c.f("ARCTAN2", c.y, c.x)
    ph = c.add(c.f("DIVIDE", c.z, 0.0165), c.f("DIVIDE", th, 2 * math.pi))
    band = c.tri(ph)
    lthr = c.ss(c.noise(c.P(), 260.0, 2.0, 0.6), 0.35, 0.75)
    col = c.mix(c.ss(band, 0.15, 0.35), K.srgb("#1e0507"), c.mix(c.mul(lthr, 0.35), K.srgb("#5c1015"), K.srgb("#7a1a1d")))
    return dict(base=col, rough=0.62, metal=0.0)


BLADE = K.mat("blade", K.srgb("#3b2b2e"), 0.45, 0.55, paint=paint_blade)
IRON = K.mat("iron", K.srgb("#232022"), 0.48, 0.55)
RED = K.mat("lacquer", K.srgb("#8c1218"), 0.34, 0.0)
BONE = K.mat("bone", K.srgb("#e6d9bc"), 0.5, 0.0)
WRAP = K.mat("wrap", K.srgb("#5c1015"), 0.62, 0.0, paint=paint_wrap)
GLOW = K.mat("ember", EMBER, 0.3, 0.0, emit=(EMBER, 1.0))


# ------------------------------------------------------------------ the blade: a two-rail loft (spine rail, edge rail)
def chain(segs, n_each):
    pts = []
    for i, s in enumerate(segs):
        pts += K.bez3(*s, n_each, end=(i == len(segs) - 1))
    return [Vector(p) for p in pts]


def resample(pts, n):
    L = [0.0]
    for a, b in zip(pts, pts[1:]): L.append(L[-1] + (b - a).length)
    out = []
    for i in range(n):
        d = L[-1] * i / (n - 1)
        k = max(j for j in range(len(L)) if L[j] <= d + 1e-12) if d < L[-1] else len(L) - 2
        k = min(k, len(pts) - 2)
        t = (d - L[k]) / max(1e-9, L[k + 1] - L[k])
        out.append(pts[k].lerp(pts[k + 1], min(1.0, t)))
    return out


TIP = (0.762, -0.120)
SPINE = chain([((0.205, 0.027), (0.40, 0.041), (0.60, 0.031), (0.700, 0.004)),
               ((0.700, 0.004), (0.742, -0.012), (0.764, -0.060), TIP)], 40)
EDGE = chain([((0.205, -0.025), (0.33, -0.036), (0.43, -0.082), (0.55, -0.088)),
              ((0.55, -0.088), (0.635, -0.090), (0.690, -0.070), TIP)], 40)
NS = 64
SP = resample(SPINE, NS); ED = resample(EDGE, NS)
rings, bus, bvs = [], [], []
for i in range(NS - 1):
    s, e = SP[i], ED[i]
    W = (s - e).length; d = (s - e) / W
    f = 1.0 if i < NS - 12 else max(0.12, (NS - 1 - i) / 11)
    T = 0.0062 * f; Tb = 0.0050 * f
    bw = min(0.016, 0.19 * W)
    sec = [(0.0005, 0.0), (Tb, bw), (T, W - 0.005), (T * 0.80, W), (-T * 0.80, W), (-T, W - 0.005), (-Tb, bw), (-0.0005, 0.0)]
    pt = lambda x, a: (x, e.y + d.y * a, e.x + d.x * a)
    rings.append([pt(x, a) for x, a in sec])
    bus.append([i / (NS - 1)] * 8); bvs.append([a / W for x, a in sec])
blade = K.loft("blade", rings, BLADE, apex1=(0.0, TIP[1], TIP[0]), sharp_cols=range(8),
               attrs={"bu": bus, "bv": bvs, "bu@apex1": 1.0, "bv@apex1": 0.3})

# black-iron spine bar along the first 3/4 of the spine, rivets, two back-swept horn spurs
bar = []
NB = 34
for i in range(NB):
    t = 0.005 + 0.70 * i / (NB - 1)
    k = t * (len(SPINE) - 1); j = min(int(k), len(SPINE) - 2)
    S = SPINE[j].lerp(SPINE[j + 1], k - j)
    tg = (SPINE[j + 1] - SPINE[j]).normalized(); n = Vector((tg.y, -tg.x))      # n points into the blade (toward the edge)
    dep = 0.016 if i < NB - 5 else 0.016 * (NB - 1 - i) / 4.5 + 0.0015
    pt = lambda x, a: (x, S.y + n.y * a, S.x + n.x * a)
    bar.append([pt(0.0088, dep), pt(0.0088, -0.0016), pt(0.0058, -0.0045), pt(-0.0058, -0.0045), pt(-0.0088, -0.0016),
                pt(-0.0088, dep)])
    if i in (5, 13, 21):
        for sx in (1, -1):
            a = S + n * 0.0065
            K.lathe("rivet", [(0.0, sx * 0.0112), (0.0021, sx * 0.0106), (0.0032, sx * 0.0094), (0.0034, sx * 0.0080)],
                    IRON, seg=10, axis='x', at=(0, a.y, a.x))
sb = K.loft("spinebar", bar, IRON, sharp_cols=range(6)); K.bevel(sb, 0.0009, 2, 30)
for z0, hgt in ((0.385, 0.036), (0.475, 0.030)):
    yb = max(p.y for p in SPINE if abs(p.x - z0) < 0.02)
    horn = [(z0 + 0.030, yb - 0.004), (z0 + 0.012, yb + hgt * 0.45), (z0 - 0.006, yb + hgt * 0.85), (z0 - 0.020, yb + hgt),
            (z0 - 0.008, yb + hgt * 0.62), (z0 + 0.002, yb + hgt * 0.30), (z0 + 0.002, yb - 0.004)]
    h = K.prism("spur", horn, 'x', -0.0062, 0.0062, IRON); K.bevel(h, 0.0012, 2, 30)

# bone oni fangs along the edge by the guard
for k in range(5):
    t = 0.035 + 0.055 * k
    kk = t * (len(EDGE) - 1); j = min(int(kk), len(EDGE) - 2)
    E = EDGE[j].lerp(EDGE[j + 1], kk - j)
    tg = (EDGE[j + 1] - EDGE[j]).normalized(); n = Vector((-tg.y, tg.x))          # n points out of the blade (down)
    if n.y > 0: n = -n
    L = 0.024 - 0.0025 * k; Wf = 0.0125 - 0.001 * k
    base0 = E - tg * Wf * 0.5 - n * 0.006; base1 = E + tg * Wf * 0.5 - n * 0.006
    tip = E + n * L + tg * L * 0.55
    mid0 = E - tg * Wf * 0.25 + n * L * 0.55 + tg * L * 0.15
    mid1 = E + tg * Wf * 0.42 + n * L * 0.45 + tg * L * 0.42
    out = [base0, mid0, tip, mid1, base1]
    K.knife("fang", [(p.x, p.y) for p in out], BONE, 0.0032, [0.0008, 0.0025, 0.0012, 0.0025, 0.0008], [0.0026, 0.0006, 0.0003, 0.0006, 0.0026])

# ------------------------------------------------------------------ the oni-head guard
GZ0, GZ1 = 0.178, 0.228
blk = K.prism("guard", [(GZ0, -0.030), (GZ0 + 0.020, -0.044), (GZ1 - 0.002, -0.036), (GZ1 + 0.004, 0.034), (GZ1 - 0.014, 0.050),
                        (GZ0 + 0.008, 0.046)], 'x', -0.0195, 0.0195, IRON)
K.bevel(blk, 0.003, 3, 30)
for sx in (1, -1):
    xa, xb = (0.0185, 0.0222) if sx > 0 else (-0.0222, -0.0185)
    mask = K.prism("mask", [(GZ0 + 0.004, -0.024), (GZ0 + 0.020, -0.037), (GZ1 - 0.005, -0.030), (GZ1 - 0.001, 0.030),
                            (GZ1 - 0.013, 0.043), (GZ0 + 0.010, 0.040)], 'x', xa, xb, RED)
    K.bevel(mask, 0.0012, 2, 30)
    xo = 0.0222 if sx > 0 else -0.0222
    x2a, x2b = (xo - 0.002, xo + 0.0028) if sx > 0 else (xo - 0.0028, xo + 0.002)
    # brow ridge (iron), slanted ember eyes, iron nose, bone fangs at the mouth (the face's top toward the spine)
    brow = K.prism("brow", [(GZ0 + 0.008, 0.028), (GZ0 + 0.026, 0.020), (GZ1 - 0.006, 0.030), (GZ1 - 0.008, 0.036),
                            (GZ0 + 0.026, 0.027), (GZ0 + 0.010, 0.034)], 'x', x2a, x2b, IRON)
    K.bevel(brow, 0.0008, 2, 30)
    for zc, sgn in ((GZ0 + 0.016, 1), (GZ1 - 0.016, -1)):
        eye = [(zc - 0.007, 0.020 + 0.004 * sgn), (zc + 0.007, 0.020 - 0.004 * sgn), (zc + 0.005, 0.0135 - 0.002 * sgn),
               (zc - 0.005, 0.0135 + 0.002 * sgn)]
        K.prism("eye", eye, 'x', x2a - 0.0004 * sx, x2b - 0.0015 * sx, GLOW)
    nose = K.prism("nose", [(GZ0 + 0.020, 0.010), (GZ1 - 0.020, 0.010), (GZ1 - 0.016, -0.002), (GZ0 + 0.016, -0.002)],
                   'x', x2a, x2b, IRON)
    K.bevel(nose, 0.0008, 1, 30)
    mouth = K.prism("mouth", [(GZ0 + 0.010, -0.010), (GZ1 - 0.010, -0.010), (GZ1 - 0.013, -0.020), (GZ0 + 0.013, -0.020)],
                    'x', x2a - 0.0004 * sx, x2b - 0.0018 * sx, IRON)
    for zc in (GZ0 + 0.015, GZ1 - 0.015):
        f = K.prism("tusk", [(zc - 0.0035, -0.008), (zc + 0.0035, -0.008), (zc + 0.0005, -0.026)], 'x', x2a, x2b, BONE)
        K.bevel(f, 0.0006, 1, 30)
# two bone horns sweeping forward over the spine
for sx in (1, -1):
    path = [Vector((sx * 0.0115, 0.040, 0.196)), Vector((sx * 0.0135, 0.058, 0.205)), Vector((sx * 0.0150, 0.072, 0.222)),
            Vector((sx * 0.0150, 0.081, 0.246)), Vector((sx * 0.0140, 0.084, 0.272)), Vector((sx * 0.0125, 0.081, 0.296))]
    pts = []
    for i in range(len(path) - 1):
        for k in range(4):
            pts.append(path[i].lerp(path[i + 1], k / 4))
    pts.append(path[-1])
    n = len(pts)
    K.sweep("horn", [tuple(p) for p in pts], 0.0085, BONE, rseg=10, closed=False, up=(1, 0, 0),
            rfn=lambda i: max(0.05, (1 - i / (n - 1)) ** 0.85))
    K.lathe("hornbase", [(0.0, 0.034), (0.0105, 0.034), (0.0115, 0.040), (0.0095, 0.046), (0.0, 0.046)], IRON, seg=12,
            axis='y', at=(sx * 0.0112, 0, 0.197))

# ------------------------------------------------------------------ grip, bands, collar, ring pommel
K.lathe("collar", [(0.0, 0.170), (0.0185, 0.170), (0.0215, 0.1735), (0.0215, 0.1800), (0.0, 0.1800)], IRON, seg=28, sy=1.12,
        sharp=[1, 2])
K.lathe("grip", [(0.0, 0.064), (0.0160, 0.064)] + [(0.0168 - 0.0012 * math.sin(math.pi * k / 10), 0.068 + 0.0100 * k) for k in range(11)]
        + [(0.0160, 0.172), (0.0, 0.172)], WRAP, seg=28, sy=1.08,
        rfn=lambda r, a, z: r * (1 + 0.075 * (1 - abs(((z / 0.0165 + a / (2 * math.pi)) % 1.0) * 2 - 1)) ** 2)
        if 0.067 < z < 0.170 else r)
for z0, z1 in ((0.0555, 0.0700), (0.1620, 0.1720)):
    K.lathe("band", [(0.0, z0), (0.0175, z0), (0.0192, z0 + 0.0015), (0.0192, z1 - 0.0015), (0.0175, z1), (0.0, z1)], IRON,
            seg=28, sy=1.08, sharp=[1, 2, 3, 4])
K.lathe("pommel", [(0.0, 0.0380), (0.0080, 0.0380), (0.0150, 0.0460), (0.0172, 0.0560), (0.0, 0.0560)], IRON, seg=24, sy=1.08,
        sharp=[3])
lug = K.prism("lug", [(0.030, -0.0070), (0.042, -0.0105), (0.042, 0.0105), (0.030, 0.0070)], 'x', -0.0065, 0.0065, IRON)
K.bevel(lug, 0.0012, 2, 30)
K.torus("ring", 0.0225, 0.0072, IRON, center=(0, 0, 0.0100), normal=(1, 0, 0), seg=40, rseg=12)

K.finish("EnraChainblade", OUT, PREV, SIDE, res=2048, fast=FAST, uv_split=("bu", [0.5]),
         light=dict(up=(0, 1, 0), grad='z', grad_k=0.06),
         cam=dict(dir=(-0.82, 0.38, -0.42), tilt=((1, 0, 0), -14), lens=60,
                  extra=[dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_e_guard.png"),
                              dir=(-1, 0.25, -0.35), center=(0, 0.01, 0.20), scale=0.20)] if FAST else []))
