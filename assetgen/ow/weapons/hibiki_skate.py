"""prop_hibiki_skate - one of Hibiki's mag-skates (the game mirrors / places two).

    blender -b --factory-startup -P hibiki_skate.py -- <out.glb> <preview.png> <preview_side.png> [--draft]

A gold-trimmed white chassis clamped under the shoe: a sole-shaped white deck with a graphite grip pad (its top is the
sole plate, on y = 0), a gold rim round the deck's top edge, glowing cyan strips along both sides, gold toe clamps and
a gold heel cup with a cyan tail light; under it two white frame rails with gold axle bolts carrying four inline
wheels - glowing cyan tyres on white hubs with gold caps. Wheels are separate objects `wheel0`..`wheel3` (front to
back), each with its origin on its own axle (spin about X); the chassis is `body`. One baked material.

Frame (skate, after Hammer.ts buildMagSkate, L = 1.82 m): sole plate on glTF y = 0 facing up, toe +Z, heel -Z, centred
on X (and on Z); wheel radius 0.024 L, chassis 0.078 L wide x 0.2 L long, wheels 0.058 L apart.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wkit as K
from wkit import T, Rx, Ry, Rz, Sc, hexlin

args = sys.argv[sys.argv.index("--") + 1:]
DRAFT = "--draft" in args
args = [a for a in args if a != "--draft"]
OUT = os.path.abspath(args[0]); PREV = os.path.abspath(args[1]); SIDE = os.path.abspath(args[2]) if len(args) > 2 else None

K.init({
    #  name       base colour (linear)        rough  metal  emission (colour, strength)
    "white":    (hexlin("#f4f6fa"),            0.32, 0.0,  None),
    "gold":     (hexlin("#e3ad45"),            0.27, 1.0,  None),
    "graphite": (hexlin("#1f232d"),            0.62, 0.10, None),
    "glow":     (hexlin("#5fdcff"),            0.25, 0.0,  (hexlin("#39d6ff"), 1.7)),
})
L = 1.82
HL, HWD = 0.1 * L, 0.039 * L        # half length 0.182, half width 0.071
R_W = 0.024 * L                     # wheel radius 0.0437
AY = -0.058                         # axle height
ZS = [1.5 * 0.058 * L, 0.5 * 0.058 * L, -0.5 * 0.058 * L, -1.5 * 0.058 * L]     # wheel0 (front) .. wheel3 (back)
BODY = []

# ------------------------------------------------------------------ the deck: white, a graphite sole pad, gold rim, glow strips
OUTLINE = [(x * (0.92 + 0.08 * z / HL), z) for x, z in K.superellipse(HWD, HL, 3.2, 40)]
deck = K.prism("deck", OUTLINE, "y", -0.017, -0.003, "white")
K.bevel(deck, 0.0028, 2); BODY.append(deck)
BODY.append(K.prism("pad", K.offset_poly(OUTLINE, 0.0085), "y", -0.005, 0.0, "graphite"))
BODY.append(K.outline_ring("rim", OUTLINE, -0.0012, 0.0032, "y", -0.0068, -0.0024, "gold"))
glow = K.outline_ring("sidestrip", OUTLINE, -0.0010, 0.0025, "y", -0.0135, -0.0095, "glow")
keep = K.box("keep", (0.3, 0.1, 0.27), (0, -0.01, 0.0), "glow")
K.boolean(glow, keep, op="INTERSECT"); BODY.append(glow)
# a white under-plate stepping down to the frame
under = K.prism("under", K.offset_poly(OUTLINE, 0.014), "y", -0.022, -0.015, "white")
K.bevel(under, 0.002, 1); BODY.append(under)

# ------------------------------------------------------------------ clamps: gold toe jaws, a gold heel cup with a tail light
for sx in (-1, 1):
    jaw = K.prism("toejaw", [(0.088, -0.004), (0.136, -0.004), (0.132, 0.012), (0.122, 0.019), (0.100, 0.019), (0.092, 0.010)],
                  "x", sx * 0.057, sx * 0.065, "gold")
    K.bevel(jaw, 0.0018, 2); BODY.append(jaw)
cup = K.lathe("heelcup", [(-0.004, 0.0495), (-0.004, 0.0555), (0.016, 0.0555), (0.021, 0.0525), (0.016, 0.0495)], "gold", 24,
              axis="y", M=T(0, 0, -0.124), loop=True, arc=(105, 255))
K.bevel(cup, 0.0012, 1); BODY.append(cup)
BODY.append(K.sphere("taillight", 0.0062, (0, 0.007, -0.1800), "glow", 14, 8, scale=(1.6, 1, 0.6)))

# ------------------------------------------------------------------ the frame rails with axle bosses and gold bolts
def rail_profile():
    pts = [(-HL + 0.004, -0.016), (HL - 0.004, -0.016), (HL - 0.004, -0.044)]
    for k, z in enumerate(ZS):
        for j in range(9):
            t = math.pi * j / 8                    # round the bottom of the axle, front to back
            pts.append((z + 0.0135 * math.cos(t), AY - 0.0135 * math.sin(t)))
        if k < 3:
            zn = ZS[k + 1]
            pts += [(z - 0.022, -0.050), ((z + zn) / 2, -0.046), (zn + 0.022, -0.050)]
    pts += [(-HL + 0.004, -0.044)]
    return pts


def slot(zc, hw=0.020, y0=-0.040, y1=-0.026, n=5):
    r = (y1 - y0) / 2; yc = (y0 + y1) / 2; pts = []
    for cz, a0 in ((zc + hw - r, -90), (zc - hw + r, 90)):
        for k in range(n + 1):
            a = math.radians(a0 + 180 * k / n); pts.append((cz + r * math.cos(a), yc + r * math.sin(a)))
    return pts


for sx in (-1, 1):
    rail = K.prism("rail", rail_profile(), "x", sx * 0.0215, sx * 0.0295, "white")
    for k in range(3):       # lightening slots between the wheels: the glowing tyres show through
        K.boolean(rail, K.prism("slot", slot((ZS[k] + ZS[k + 1]) / 2), "x", sx * 0.018, sx * 0.034, "white"))
    K.bevel(rail, 0.002, 2); BODY.append(rail)
    # small gold wings at the heel (the bassline that "puts wings on a tired runner's feet")
    WING = [(-0.098, 0.001), (-0.140, 0.014), (-0.196, 0.031), (-0.170, 0.012), (-0.192, 0.010), (-0.166, -0.002),
            (-0.182, -0.011), (-0.140, -0.012), (-0.110, -0.016)]
    if True:
        wing = K.prism("wing", WING, "x", sx * 0.0545, sx * 0.0605, "gold")
        K.bevel(wing, 0.0012, 1); BODY.append(wing)
    trim = K.prism("railtrim", [(-HL + 0.010, -0.0205), (HL - 0.010, -0.0205), (HL - 0.012, -0.0245), (-HL + 0.012, -0.0245)], "x",
                   sx * 0.0290, sx * 0.0305, "gold")
    BODY.append(trim)
    for z in ZS:
        b = K.cyl("bolt", 0.0072, 0.0072, sx * 0.0290, sx * 0.0345, "gold", 6, axis="x", M=T(0, AY, z), phase=30)
        K.bevel(b, 0.0008, 1); BODY.append(b)

# ------------------------------------------------------------------ the wheels (separate objects, origin on the axle)
groups = {"body": BODY}
origins = {}
for k, z in enumerate(ZS):
    W = T(0, AY, z)
    tyre = K.lathe("tyre", [(-0.0170, 0.0300), (-0.0180, 0.0370), (-0.0145, 0.0423), (-0.0060, R_W), (0.0060, R_W),
                            (0.0145, 0.0423), (0.0180, 0.0370), (0.0170, 0.0300)], "glow", 30, axis="x", M=W, loop=True)
    hub = K.lathe("hub", [(-0.0172, 0.0), (-0.0172, 0.0285), (-0.0150, 0.0312), (0.0150, 0.0312), (0.0172, 0.0285), (0.0172, 0.0)],
                  "white", 24, axis="x", M=W)
    cap = K.lathe("hubcap", [(-0.0196, 0.0), (-0.0196, 0.0100), (-0.0172, 0.0128), (0.0172, 0.0128), (0.0196, 0.0100), (0.0196, 0.0)],
                  "gold", 16, axis="x", M=W)
    groups[f"wheel{k}"] = [tyre, hub, cap]
    origins[f"wheel{k}"] = (0.0, AY, z)

OUTDIR = os.path.dirname(OUT)
objs, stats, (mn, mx) = K.finish(groups, OUT, PREV, SIDE, res=1024, tag="hibiki_skate", origins=origins,
                                 maps_dir=os.path.join(os.path.dirname(os.path.dirname(OUTDIR)), "work", "weapon_maps", "prop_hibiki_skate"),
                                 edge_r=0.0018, ao_dist=0.010, emit_strength=3.0, samples=48, cam_dir=(0.62, -0.36, 0.45), lens=60,
                                 draft=DRAFT)
for k, z in enumerate(ZS):
    print(f"WHEEL{k} axle (glTF)", (0.0, AY, round(z, 4)))
