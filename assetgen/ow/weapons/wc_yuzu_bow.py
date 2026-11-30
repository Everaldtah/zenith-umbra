"""Yuzu's bow (prop_yuzu_bow) - "the Dawnshot": an orange-lacquer recurve with cream inlays, a gold riser carrying a
rising-sun emblem (a glowing #ffd76a core in a gold ring, rays fanning out behind the grip), gold limb cuffs and gold
recurve tips that break into sun rays, a leather grip. No string (the game draws it).

    blender -b --factory-startup -P wc_yuzu_bow.py -- <out.glb> <preview.png> [fast]

Modelled standing (long axis Blender +Z, belly / string side +Y, thin on X) and turned into the bow frame by finish():
limbs along glTF +-Z, the string side +Y, thin on X, the grip at the origin (the bbox centre on Z). ~1.3 m tip to tip.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wc_kit as K
from mathutils import Vector


def lin(h, s=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(s * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)


K.init({
    "gold":    ((0.80, 0.53, 0.17),  0.27, 1.0, None),
    "orange":  ((0.86, 0.21, 0.018), 0.30, 0.0, None),
    "cream":   ((0.90, 0.82, 0.64),  0.40, 0.0, None),
    "leather": ((0.20, 0.095, 0.045), 0.65, 0.0, None),
    "core":    ((1.0, 0.86, 0.45),   0.20, 0.0, (lin("#ffd76a"), 1)),
})
P = []          # symmetric parts (built whole)
UP = []         # upper-limb parts (mirrored to the lower limb)

# ------------------------------------------------------------------ the limb centreline (y, z), upper half
CL = K.Curve2(K.catmull([(-0.012, 0.180), (0.008, 0.245), (0.042, 0.325), (0.078, 0.405), (0.106, 0.478), (0.121, 0.533),
                         (0.118, 0.578), (0.099, 0.614), (0.071, 0.639), (0.046, 0.651)], 10))
thick = lambda s: 0.040 - 0.020 * min(1, s / 0.78) - 0.004 * max(0, (s - 0.78) / 0.22)
width = lambda s: 0.046 - 0.020 * min(1, s / 0.80) - 0.006 * max(0, (s - 0.80) / 0.20)


def box_section(dt=0.0, dw=0.0):
    def f(s, p, nb):
        t = thick(s) / 2 + dt; w = width(s) / 2 + dw
        a, b = p + nb * t, p - nb * t
        return [K.yz(a, -w), K.yz(a, w), K.yz(b, w), K.yz(b, -w)]
    return f


limb = K.sweep("limb", CL, 0.0, 0.88, 44, box_section(), "orange")
K.bevel(limb, 0.0035, 2); UP.append(limb)
# gold cuff at the root (chevron-cut) and the gold recurve tip
def cuff_section(s, p, nb):
    f = max(0.0, 1 - s / 0.10)
    t = thick(s) / 2 + 0.0015 + 0.0060 * f; w = width(s) / 2 + 0.0015 + 0.0040 * f
    a, b = p + nb * t, p - nb * t
    return [K.yz(a, -w), K.yz(a, w), K.yz(b, w), K.yz(b, -w)]


cuff = K.sweep("cuff", CL, 0.0, 0.10, 6, cuff_section, "gold")
K.bevel(cuff, 0.002, 1); UP.append(cuff)
tipc = K.sweep("tip", CL, 0.80, 1.0, 12, box_section(0.003, 0.003), "gold")
K.bevel(tipc, 0.002, 1); UP.append(tipc)
# cream inlay stripes down both faces of the limb, pointed at both ends, and a gold collar between limb and tip
taper = lambda s, a, b: max(0.15, min(1.0, (s - a) / 0.08, (b - s) / 0.10))
for sx in (1, -1):
    def inlay(s, p, nb, sx=sx):
        h = 0.0034 * taper(s, 0.10, 0.74); x0 = sx * (width(s) / 2 - 0.001); x1 = sx * (width(s) / 2 + 0.0016)
        a, b = p + nb * h, p - nb * h
        return [K.yz(a, x0), K.yz(a, x1), K.yz(b, x1), K.yz(b, x0)]
    UP.append(K.sweep("inlay", CL, 0.10, 0.74, 30, inlay, "cream"))
    # three short sunrise rays fanning from the cuff onto the limb face
    for k, (o, ln) in enumerate(((0.0, 0.10), (0.0085, 0.075), (-0.0085, 0.075))):
        def ray(s, p, nb, sx=sx, o=o, ln=ln):
            f = (s - 0.085) / ln; h = 0.0032 * (1 - f)
            c = p + nb * (o * (1 - f) + o * 0.6 * f)
            x0 = sx * (width(s) / 2 - 0.001); x1 = sx * (width(s) / 2 + 0.0020)
            return [K.yz(c + nb * h, x0), K.yz(c + nb * h, x1), K.yz(c - nb * h, x1), K.yz(c - nb * h, x0)]
        if k == 0: continue          # the centre ray is the inlay itself
        UP.append(K.sweep("sray", CL, 0.085, 0.085 + ln, 6, ray, "gold"))
# a gold laminate down the back of the limb (the target side)
def backing(s, p, nb):
    t = thick(s) / 2; w = width(s) / 2 + 0.0012
    a, b = p - nb * (t - 0.003), p - nb * (t + 0.0022)
    return [K.yz(a, -w), K.yz(a, w), K.yz(b, w), K.yz(b, -w)]


bk = K.sweep("backing", CL, 0.07, 0.82, 34, backing, "gold")
K.bevel(bk, 0.0012, 1); UP.append(bk)
collar = K.sweep("collar", CL, 0.78, 0.805, 2, box_section(0.0045, 0.0045), "gold")
K.bevel(collar, 0.0015, 1); UP.append(collar)

# a small sunburst crowning each tip: a gold disc with rays fanning outward, a glowing core on both faces
pe, te = CL.at(1.0)
nbe = Vector((te.y, -te.x))
SC = pe + te * 0.006
tdisc = K.cyl("tdisc", 0.0195, 0.0195, -0.0075, 0.0075, "gold", axis="X", center=(0, SC.x, SC.y), seg=24)
K.bevel(tdisc, 0.0015, 1); UP.append(tdisc)
for k in range(7):
    phi = math.radians(-78 + 26 * k)
    dv = te * math.cos(phi) + nbe * math.sin(phi)
    long = k % 2 == 0
    r1 = 0.050 if long else 0.036
    hw = 0.20 if long else 0.17
    def at(r, a):
        v = te * math.cos(a) + nbe * math.sin(a)
        q = SC + v * r
        return (q.x, q.y)
    ray = K.prism("tray", [at(0.017, phi - hw), at(r1, phi), at(0.017, phi + hw)], "X", -0.0045, 0.0045, "gold")
    K.bevel(ray, 0.0012, 1); UP.append(ray)
for sx in (1, -1):
    UP.append(K.lathe("tgem", [(0.0115, sx * 0.0062), (0.0110, sx * 0.0091), (0.0060, sx * 0.0109), (0.0, sx * 0.0116)], "core", axis="X",
                      center=(0, SC.x, SC.y), seg=16))

for o in UP:
    K.bake_mods(o)
LOW = [K.mirror_copy(o, "Z") for o in UP]

# ------------------------------------------------------------------ the riser: cream lacquer framed in gold
BELLY = [(0.010, 0.205), (0.019, 0.165), (0.020, 0.128), (0.007, 0.100), (0.016, 0.084)]
BACKS = [(-0.031, 0.205), (-0.034, 0.170), (-0.040, 0.130), (-0.050, 0.095), (-0.064, 0.064), (-0.078, 0.040)]
belly = K.path(BELLY[:3], BELLY[2:4], BELLY[3:], n=4)
backs = K.catmull(BACKS, 5)
RIS = belly + [(y, -z) for y, z in reversed(belly)] + [(y, -z) for y, z in backs] + list(reversed(backs))
riser = K.prism("riser", RIS, "X", -0.016, 0.016, "cream")
K.bevel(riser, 0.003, 2); P.append(riser)
for sx in (1, -1):
    P.append(K.ribbon("rtrim", RIS, "X", sx * 0.0145, sx * 0.0185, -0.0045, 0.0015, "gold", closed=True))
# gold end caps where the limbs seat
for sz in (1, -1):
    cap = K.prism("rcap", [(0.015, sz * 0.158), (0.027, sz * 0.196), (0.012, sz * 0.226), (-0.032, sz * 0.226), (-0.046, sz * 0.196), (-0.040, sz * 0.158),
                           (-0.012, sz * 0.176)],
                  "X", -0.019, 0.019, "gold")
    K.bevel(cap, 0.002, 1); P.append(cap)
# leather grip with gold bands
prof = [(0.0, -0.074)]
for i in range(8):
    z0 = -0.074 + i * 0.0185
    prof += [(0.0195, z0), (0.0215, z0 + 0.0045), (0.0215, z0 + 0.014)]
prof += [(0.0195, 0.074), (0.0, 0.074)]
P.append(K.lathe("grip", prof, "leather", center=(0, 0.004, 0), seg=14, scale_uv=(0.88, 1.0)))
for sz in (1, -1):
    P.append(K.lathe("gband", [(0.0, sz * 0.072), (0.0235, sz * 0.072), (0.0235, sz * 0.084), (0.0, sz * 0.084)], "gold", center=(0, 0.004, 0),
                     seg=14, scale_uv=(0.88, 1.0)))
# the rising sun on the riser's back: a gold disc with rays fanning out behind the grip, a glowing core on both faces
SY, SR = -0.052, 0.056
disc = K.cyl("disc", SR, SR, -0.0178, 0.0178, "gold", axis="X", center=(0, SY, 0), seg=40)
K.bevel(disc, 0.0025, 2); P.append(disc)
for k in range(9):
    a = math.radians(120 + 15 * k)
    long = k % 2 == 0
    r0, r1, hw = SR - 0.004, (SR + 0.050 if long else SR + 0.030), (0.16 if long else 0.12)
    tip = (SY + math.cos(a) * r1, math.sin(a) * r1)
    l = (SY + math.cos(a + hw) * r0, math.sin(a + hw) * r0); r = (SY + math.cos(a - hw) * r0, math.sin(a - hw) * r0)
    ray = K.prism("ray", [r, tip, l], "X", -0.0075, 0.0075, "gold")
    K.bevel(ray, 0.0015, 1); P.append(ray)
for sx in (1, -1):
    P.append(K.torus("sring", 0.031, 0.0048, "gold", axis="X", center=(sx * 0.0178, SY, 0), seg=32, rseg=8))
    P.append(K.lathe("score", [(0.028, sx * 0.0150), (0.027, sx * 0.0200), (0.018, sx * 0.0235), (0.0, sx * 0.0250)], "core", axis="X",
                     center=(0, SY, 0), seg=28))

K.finish(P + UP + LOW, "DawnshotBow", detail=0.0035, frame="bow", res=2048, view="bow", up=(0.55, 0.55, 0.35), light=(0.80, 0.16, 0.02))
