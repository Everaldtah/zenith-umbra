"""The archers' arrows: prop_yuzu_arrow (a gold sun-shaped head with a warm glowing core, cream shaft with orange
cresting, orange fletching) and prop_seiran_arrow (a slim dark shaft, a silver leaf head with a blue glowing core and a
blue glow band, navy fletching). Which one is picked by the output file name.

    blender -b --factory-startup -P wc_arrow.py -- <out prop_yuzu_arrow.glb | prop_seiran_arrow.glb> <preview.png> [fast]

Frame (arrow): shaft along glTF +Z, the head at +Z, the nock at the origin (-Z end). ~0.76 m, < 800 triangles.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wc_kit as K
from mathutils import Matrix


def lin(h, s=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(s * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)


YUZU = "yuzu" in os.path.basename(K.OUT or "yuzu")
if YUZU:
    K.init({
        "shaft":  ((0.86, 0.76, 0.56), 0.45, 0.0, None),
        "band":   ((0.86, 0.21, 0.018), 0.32, 0.0, None),
        "metal":  ((0.80, 0.53, 0.17), 0.27, 1.0, None),
        "vane":   ((0.84, 0.15, 0.010), 0.50, 0.0, None),
        "glow":   ((1.0, 0.78, 0.40), 0.20, 0.0, (lin("#ffb347"), 1)),
    })
else:
    K.init({
        "shaft":  ((0.018, 0.022, 0.040), 0.32, 0.0, None, 0.55),
        "band":   ((0.80, 0.83, 0.87), 0.24, 1.0, None),
        "metal":  ((0.80, 0.83, 0.87), 0.22, 1.0, None),
        "vane":   ((0.030, 0.050, 0.125), 0.50, 0.0, None, 0.55),
        "glow":   ((0.55, 0.72, 1.0), 0.20, 0.0, (lin("#6fa8ff"), 1)),
    })
P = []
R = 0.0045 if YUZU else 0.0040
SH0, SH1 = 0.012, 0.690
P.append(K.cyl("shaft", R, R, SH0, SH1, "shaft", seg=6))
# nock: a flared cap with two prongs (the string slot between them)
P.append(K.lathe("nock", [(0.0, 0.006), (R * 1.35, 0.006), (R * 1.35, 0.012), (R * 1.0, 0.020), (0.0, 0.020)], "metal", seg=6))
for sx in (1, -1):
    pr = K.box("prong", (0.0028, R * 2.2, 0.008), (sx * 0.0028, 0, 0.004), "metal")
    P.append(pr)
# cresting: coloured bands just ahead of the fletching
for z0, z1, m in ((0.150, 0.166, "band"), (0.170, 0.175, "metal"), (0.179, 0.187, "band")):
    P.append(K.cyl("crest", R * 1.12, R * 1.12, z0, z1, m, seg=6))
# fletching: three vanes
if YUZU:
    VANE = [(R * 0.6, 0.028), (0.009, 0.034), (0.019, 0.060), (0.023, 0.095), (0.020, 0.122), (0.012, 0.118), (0.007, 0.130), (R * 0.6, 0.136)]
else:
    VANE = [(R * 0.6, 0.026), (0.008, 0.036), (0.015, 0.075), (0.017, 0.118), (0.013, 0.142), (R * 0.6, 0.150)]
for k in range(3):
    v = K.prism("vane", [(r, z) for r, z in VANE], "Y", -0.0007, 0.0007, "vane")
    v.rotation_euler = (0, 0, k * 2 * math.pi / 3 + math.pi / 2); P.append(v)

# the head
if YUZU:
    P.append(K.lathe("ferrule", [(0.0, SH1 - 0.012), (R * 1.25, SH1 - 0.012), (R * 1.25, SH1), (0.0055, SH1 + 0.006), (0.0, SH1 + 0.006)], "metal", seg=6))
    C = SH1 + 0.014                     # the sun's centre
    star = []
    for k in range(16):
        a = k * math.pi / 8 + math.pi / 16
        r = (0.0270 if k % 4 == 0 else 0.0215) if k % 2 == 0 else 0.0145
        star.append((math.cos(a) * r, C + math.sin(a) * r))
    sun = K.prism("sun", star, "X", -0.0034, 0.0034, "metal")
    K.bevel(sun, 0.0009, 1); P.append(sun)
    point = K.prism("point", [(0.0, C + 0.008), (0.0115, C + 0.026), (0.0065, C + 0.046), (0.0, C + 0.074), (-0.0065, C + 0.046), (-0.0115, C + 0.026)],
                    "X", -0.0026, 0.0026, "metal")
    K.bevel(point, 0.0008, 1); P.append(point)
    for sx in (1, -1):
        P.append(K.lathe("core", [(0.0105, sx * 0.0020), (0.0100, sx * 0.0042), (0.0060, sx * 0.0056), (0.0, sx * 0.0062)], "glow", axis="X",
                         center=(0, 0, C), seg=10))
    NAME = "DawnshotArrow"
else:
    P.append(K.lathe("ferrule", [(0.0, SH1 - 0.016), (R * 1.2, SH1 - 0.016), (R * 1.2, SH1), (0.0048, SH1 + 0.006), (0.0, SH1 + 0.006)], "metal", seg=6))
    P.append(K.cyl("gband", R * 1.32, R * 1.32, SH1 - 0.034, SH1 - 0.024, "glow", seg=8))
    H0 = SH1 + 0.002
    leaf = K.prism("leaf", [(0.0, H0), (0.0085, H0 + 0.012), (0.0100, H0 + 0.030), (0.0, H0 + 0.082), (-0.0100, H0 + 0.030), (-0.0085, H0 + 0.012)],
                   "X", -0.0030, 0.0030, "metal")
    K.bevel(leaf, 0.0008, 1); P.append(leaf)
    P.append(K.prism("vein", [(0.0, H0 + 0.010), (0.0036, H0 + 0.028), (0.0, H0 + 0.060), (-0.0036, H0 + 0.028)], "X", -0.0036, 0.0036, "glow"))
    NAME = "RiverArrow"

K.finish(P, NAME, detail=0.0012, frame="arrow", res=1024, view="arrow", up=(0.55, 0.55, 0.35), sharp=50, light=(0.80, 0.16, 0.02))
