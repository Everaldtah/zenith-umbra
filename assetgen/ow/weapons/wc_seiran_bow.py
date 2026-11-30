"""Seiran's Riverbow (prop_seiran_bow) - "the Silent Current": a long black-navy lacquer recurve whose limbs run in
breaking-wave crests (the back of each limb rises and falls like a current flowing out to the tips), silver foam lines
inlaid along the crests, a deep-blue glow line down both faces, silver wave guards at the limb roots, silver hooked tips,
a cord-wrapped grip and a silver-ringed blue core on the riser. No string (the game draws it).

    blender -b --factory-startup -P wc_seiran_bow.py -- <out.glb> <preview.png> [fast]

Modelled standing (long axis Blender +Z, belly / string side +Y, thin on X); finish() turns it into the bow frame
(limbs along glTF +-Z, string side +Y, thin on X, the grip at the origin / the bbox centre on Z). ~1.5 m tip to tip.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wc_kit as K
from mathutils import Vector


def lin(h, s=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(s * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)


K.init({
    "lacquer": ((0.011, 0.015, 0.032), 0.26, 0.0, None, 0.55),
    "navy":    ((0.028, 0.045, 0.110), 0.34, 0.0, None),
    "silver":  ((0.80, 0.83, 0.87),    0.24, 1.0, None),
    "cord":    ((0.030, 0.042, 0.085), 0.78, 0.0, None),
    "glow":    ((0.55, 0.72, 1.0),     0.20, 0.0, (lin("#6fa8ff"), 1)),
})
P = []
UP = []

CL = K.Curve2(K.catmull([(-0.016, 0.196), (0.006, 0.265), (0.038, 0.355), (0.076, 0.455), (0.106, 0.548), (0.122, 0.618),
                         (0.121, 0.662), (0.104, 0.698), (0.079, 0.722), (0.048, 0.737), (0.016, 0.744), (-0.012, 0.741)], 10))
thick = lambda s: 0.036 - 0.016 * min(1, s / 0.80) - 0.014 * max(0, (s - 0.80) / 0.20)
width = lambda s: 0.040 - 0.016 * min(1, s / 0.80) - 0.014 * max(0, (s - 0.80) / 0.20)
CRESTS = (0.20, 0.38, 0.56)


def bump(s):
    """the wave crests on the back of the limb: a long rise toward each crest, a sharp break after it"""
    b = 0.0
    for k, c in enumerate(CRESTS):
        A = 0.021 * (1 - 0.20 * k)
        u = (s - (c - 0.11)) / 0.11
        if 0.0 <= u <= 1.0: b = max(b, A * u ** 2.2)
        elif 1.0 < u <= 1.16: b = max(b, A * (1 - (u - 1) / 0.16) ** 0.6)
    return b


def limb_section(dt=0.0, dw=0.0, waves=True):
    def f(s, p, nb):
        t = thick(s) / 2 + dt; w = width(s) / 2 + dw
        a, b = p + nb * t, p - nb * (t + (bump(s) if waves else 0.0))
        return [K.yz(a, -w), K.yz(a, w), K.yz(b, w), K.yz(b, -w)]
    return f


limb = K.sweep("limb", CL, 0.0, 0.86, 56, limb_section(waves=False), "lacquer")
K.bevel(limb, 0.003, 2, angle=40); UP.append(limb)
# the silver hooked tip
tip = K.sweep("tip", CL, 0.83, 1.0, 16, lambda s, p, nb: [K.yz(p + nb * max(0.0015, thick(s) / 2 + 0.0025), -max(0.002, width(s) / 2 + 0.002)),
                                                          K.yz(p + nb * max(0.0015, thick(s) / 2 + 0.0025), max(0.002, width(s) / 2 + 0.002)),
                                                          K.yz(p - nb * max(0.0015, thick(s) / 2 + 0.0025), max(0.002, width(s) / 2 + 0.002)),
                                                          K.yz(p - nb * max(0.0015, thick(s) / 2 + 0.0025), -max(0.002, width(s) / 2 + 0.002))], "silver")
K.bevel(tip, 0.0015, 1); UP.append(tip)
# silver foam lines along the crests and a deep-blue glow line down the middle, on both faces
for sx in (1, -1):
    def foam(s, p, nb, sx=sx):
        o = thick(s) / 2 - 0.0042
        h = 0.0013
        x0, x1 = sx * (width(s) / 2 - 0.001), sx * (width(s) / 2 + 0.0014)
        a, b = p - nb * (o - h), p - nb * (o + h)
        return [K.yz(a, x0), K.yz(a, x1), K.yz(b, x1), K.yz(b, x0)]
    UP.append(K.sweep("foam", CL, 0.07, 0.80, 44, foam, "silver"))

    def glow(s, p, nb, sx=sx):
        h = 0.0019 * max(0.2, min(1.0, (s - 0.06) / 0.05, (0.82 - s) / 0.08))
        x0, x1 = sx * (width(s) / 2 - 0.001), sx * (width(s) / 2 + 0.0010)
        c = p + nb * 0.002
        return [K.yz(c + nb * h, x0), K.yz(c + nb * h, x1), K.yz(c - nb * h, x1), K.yz(c - nb * h, x0)]
    UP.append(K.sweep("gline", CL, 0.06, 0.82, 40, glow, "glow"))


# breaking-wave crests riding the back of each limb (black lacquer fins curling toward the tip, a silver crest line)
WAVE = [(0.000, -0.007), (0.020, 0.003), (0.045, 0.015), (0.068, 0.026), (0.085, 0.032), (0.098, 0.029), (0.105, 0.021),
        (0.101, 0.013), (0.094, 0.014), (0.091, 0.020), (0.084, 0.019), (0.080, 0.009), (0.086, -0.007)]
CREST = WAVE[1:8]
for sk, sc in ((0.20, 1.75), (0.47, 1.40)):
    pw, tw = CL.at(sk); nbw = Vector((tw.y, -tw.x)); bkw = -nbw
    base = pw + bkw * (thick(sk) / 2)
    def loc(u, v, sc=sc, base=base, tw=tw, bkw=bkw):
        q = base + tw * u * sc + bkw * v * sc
        return (q.x, q.y)
    hw = width(sk) / 2 * 0.62
    fin = K.prism("wave", [loc(u, v) for u, v in WAVE], "X", -hw, hw, "lacquer")
    K.bevel(fin, 0.0015, 1); UP.append(fin)
    line = K.edge_strip("waveline", [loc(u, v) for u, v in K.catmull(CREST, 4)], "X",
                        [(-0.0042, -hw - 0.0012), (0.0006, -hw - 0.0012), (0.0006, hw + 0.0012), (-0.0042, hw + 0.0012)], "silver")
    UP.append(line)

# silver wave guard at the limb root: a sleeve, and a curling crest blade swept along the limb's back
def guard_section(s, p, nb):
    f = max(0.0, 1 - s / 0.085)
    t = thick(s) / 2 + 0.0018 + 0.0055 * f; w = width(s) / 2 + 0.0018 + 0.0035 * f
    a, b = p + nb * t, p - nb * t
    return [K.yz(a, -w), K.yz(a, w), K.yz(b, w), K.yz(b, -w)]


sl = K.sweep("guard", CL, 0.0, 0.085, 6, guard_section, "silver")
K.bevel(sl, 0.0015, 1); UP.append(sl)
p0, t0 = CL.at(0.02); nb0 = Vector((t0.y, -t0.x)); bk = -nb0
# the crest blade: rises off the back of the sleeve and curls toward the tip
crest = []
for u, v in ((0.000, 0.010), (0.020, 0.030), (0.045, 0.046), (0.075, 0.054), (0.100, 0.050), (0.112, 0.040), (0.104, 0.034),
             (0.092, 0.040), (0.074, 0.040), (0.050, 0.030), (0.036, 0.012), (0.030, 0.006)):
    q = p0 + t0 * u + bk * v
    crest.append((q.x, q.y))
cb = K.prism("crest", crest, "X", -0.0045, 0.0045, "silver")
K.bevel(cb, 0.0012, 1); UP.append(cb)

for o in UP:
    K.bake_mods(o)
LOW = [K.mirror_copy(o, "Z") for o in UP]

# ------------------------------------------------------------------ the riser: black lacquer, silver edging, cord grip
BELLY = [(0.008, 0.215), (0.018, 0.175), (0.018, 0.130), (0.006, 0.102), (0.015, 0.086)]
BACKS = [(-0.034, 0.215), (-0.036, 0.175), (-0.042, 0.130), (-0.050, 0.090), (-0.058, 0.050), (-0.060, 0.0)]
belly = K.path(BELLY[:3], BELLY[2:4], BELLY[3:], n=4)
backs = K.catmull(BACKS, 5)
RIS = belly + [(y, -z) for y, z in reversed(belly)] + [(y, -z) for y, z in backs][:-1] + list(reversed(backs))
riser = K.prism("riser", RIS, "X", -0.0165, 0.0165, "lacquer")
K.bevel(riser, 0.003, 2); P.append(riser)
for sx in (1, -1):
    P.append(K.ribbon("rtrim", RIS, "X", sx * 0.0150, sx * 0.0186, -0.0040, 0.0012, "silver", closed=True))
    # a navy panel inset on the riser face with a blue glow slit
    pan = K.prism("rpanel", [(-0.040, -0.150), (-0.012, -0.150), (-0.006, -0.110), (-0.006, 0.110), (-0.012, 0.150), (-0.040, 0.150), (-0.046, 0.090), (-0.046, -0.090)],
                  "X", sx * 0.0150, sx * 0.0178, "navy")
    K.bevel(pan, 0.0012, 1); P.append(pan)
    for sz in (1, -1):
        P.append(K.box("slit", (0.0035, 0.004, 0.050), (sx * 0.0176, -0.026, sz * 0.118), "glow"))
prof = [(0.0, -0.080)]
for i in range(10):
    z0 = -0.080 + i * 0.016
    prof += [(0.0185, z0), (0.0205, z0 + 0.004), (0.0205, z0 + 0.012)]
prof += [(0.0185, 0.080), (0.0, 0.080)]
P.append(K.lathe("grip", prof, "cord", center=(0, 0.002, 0), seg=14, scale_uv=(0.90, 1.0)))
for sz in (1, -1):
    P.append(K.lathe("gband", [(0.0, sz * 0.078), (0.0225, sz * 0.078), (0.0225, sz * 0.088), (0.0, sz * 0.088)], "silver", center=(0, 0.002, 0),
                     seg=14, scale_uv=(0.90, 1.0)))
# the blue core on the riser's back: a silver ring, a glowing dome, a silver wave curl over it
CY = -0.044
for sx in (1, -1):
    P.append(K.torus("cring", 0.027, 0.0046, "silver", axis="X", center=(sx * 0.0175, CY, 0), seg=28, rseg=8))
    P.append(K.lathe("core", [(0.024, sx * 0.0140), (0.023, sx * 0.0195), (0.015, sx * 0.0232), (0.0, sx * 0.0246)], "glow", axis="X",
                     center=(0, CY, 0), seg=24))

K.finish(P + UP + LOW, "Riverbow", detail=0.003, frame="bow", res=2048, view="bow", up=(0.55, 0.55, 0.35), light=(0.80, 0.16, 0.02))
