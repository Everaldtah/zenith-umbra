"""prop_tomoe_blade - Tomoe "The Crescent Empress"'s Crescent Fang (white lacquer, gold filigree, turquoise gems, teal glow
#5ff2e0), a jagged crescent throwing cleaver, ~0.37 m.

A pearl-steel blade with a straight squared spine inlaid with a gold strip and painted gold filigree, a deep curved belly
that sweeps up into a hooked crescent tip, two jag teeth by the grip, a glowing teal edge line along the whole cutting
edge; a gold crescent-moon guard set with a turquoise gem each side; a dark wrapped grip with gold bands, a gold claw
pommel holding a turquoise gem.

Frame (glTF axes): long axis +Z (tip +Z, the gem pommel at Z = 0), the cutting edge on +Y (TomoeProps buildFang), the
spine -Y, flat in YZ (thin on X).
    blender -b --factory-startup -P tomoe_blade.py -- <out.glb> <preview.png> <preview_side.png> [fast]
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_blendB as K

OUT, PREV, SIDE, FAST = K.args()
K.reset()
GLOWC = K.srgb("#5ff2e0"); GEMC = K.srgb("#7ff5ea")
SPY = -0.012                                       # the spine line


def paint_blade(c):
    g = c.ss(c.attr("glow"), 0.40, 0.85)
    side = c.ss(c.abs(c.nx), 0.93, 0.97)                       # the flats
    # gold filigree: a scrolling vine above the spine inlay, a leaf at every crest
    wave = c.add(SPY + 0.0102, c.mul(c.f("SINE", c.mul(c.z, 230.0)), 0.0020))
    vine = c.ss(c.abs(c.sub(c.y, wave)), 0.0010, 0.0005)
    ph = c.fract(c.mul(c.z, 230.0 / (2 * math.pi)))
    leaf = c.mul(c.ss(c.abs(c.sub(ph, 0.25)), 0.07, 0.035), c.ss(c.abs(c.sub(c.y, SPY + 0.0140)), 0.0016, 0.0009))
    zone = c.mul(c.mul(c.ss(c.z, 0.126, 0.132), c.ss(c.z, 0.250, 0.242)), side)
    # a gold crescent moon on the wide front of the blade
    d1 = c.f("SQRT", c.add(c.mul(c.sub(c.z, 0.350), c.sub(c.z, 0.350)), c.mul(c.sub(c.y, 0.016), c.sub(c.y, 0.016))))
    d2 = c.f("SQRT", c.add(c.mul(c.sub(c.z, 0.3545), c.sub(c.z, 0.3545)), c.mul(c.sub(c.y, 0.0205), c.sub(c.y, 0.0205))))
    moon = c.mul(c.mul(c.ss(d1, 0.0099, 0.0091), c.ss(d2, 0.0076, 0.0084)), side)
    fil = c.mx(c.mul(c.mx(vine, leaf), zone), moon)
    steel = K.srgb("#edf1f4"); gold = (0.80, 0.52, 0.16)
    col = c.mix(fil, steel, gold)
    col = c.mix(g, col, K.srgb("#c8fff8"))
    em = c.scale(GLOWC, c.mul(g, 0.9))
    return dict(base=col, emit=em, flat=g, rough=c.lin(fil, 0, 1, 0.24, 0.28), metal=c.lin(fil, 0, 1, 0.42, 1.0))


def paint_grip(c):
    th = c.f("ARCTAN2", c.y, c.x)
    a = c.tri(c.add(c.f("DIVIDE", c.z, 0.0110), c.f("DIVIDE", th, 2 * math.pi)))
    b = c.tri(c.sub(c.f("DIVIDE", c.z, 0.0110), c.f("DIVIDE", th, 2 * math.pi)))
    w = c.mx(c.ss(a, 0.70, 0.9), c.ss(b, 0.70, 0.9))
    return dict(base=c.mix(c.mul(w, 0.6), K.srgb("#1f2a3c"), K.srgb("#0d121b")), rough=0.6, metal=0.0)


BLADE = K.mat("blade", K.srgb("#e3e9ee"), 0.24, 0.55, paint=paint_blade)
GOLD = K.mat("gold", (0.80, 0.52, 0.16), 0.28, 1.0)
GRIP = K.mat("grip", K.srgb("#1f2a3c"), 0.6, 0.0, paint=paint_grip)
GEM = K.mat("gem", GEMC, 0.12, 0.0, emit=(K.srgb("#2fd9c9"), 0.55))

# ------------------------------------------------------------------ the blade outline (z, y): a crescent - the straight spine
# below sweeps up the front into a horn that hooks back toward the grip; the edge is the deep scoop inside it, rising to
# two jag teeth by the guard
spine = [(0.112, SPY), (0.200, SPY), (0.268, SPY)] + K.bez3((0.268, SPY), (0.336, SPY), (0.376, 0.010), (0.377, 0.048), 7)[1:]
horn = K.bez3((0.377, 0.048), (0.378, 0.072), (0.362, 0.088), (0.336, 0.091), 5)[1:]
scoop = K.bez3((0.336, 0.091), (0.352, 0.078), (0.356, 0.052), (0.338, 0.032), 5)[1:] +     K.bez3((0.338, 0.032), (0.312, 0.010), (0.250, 0.006), (0.196, 0.020), 8)[1:]
teeth = [(0.182, 0.028), (0.170, 0.052), (0.162, 0.032), (0.148, 0.058), (0.140, 0.036), (0.126, 0.040), (0.116, 0.036), (0.112, 0.030)]
pts, W, H, G = [], [], [], []
for p in spine:
    pts.append(p); W.append(0.0009); H.append(0.0030); G.append(0.0)
for i, p in enumerate(horn):
    k = (i + 1) / len(horn)
    tip = i == len(horn) - 1
    pts.append(p); W.append(0.0012 if tip else 0.0010); H.append(0.0004 if tip else 0.0030 - 0.0020 * k); G.append(1.0 if tip else 0.0)
for i, p in enumerate(scoop):
    pts.append(p); W.append(0.0030 if i < 2 else 0.0055); H.append(0.0004); G.append(1.0)
for i, p in enumerate(teeth):
    pts.append(p); W.append(0.0022 if i in (1, 3) else 0.0035); H.append(0.0004 if i < 5 else 0.0022); G.append(1.0 if i < 5 else 0.0)
pts.append((0.112, 0.010)); W.append(0.0010); H.append(0.0030); G.append(0.0)
K.knife("blade", pts, BLADE, 0.0036, W, H, axis='x', glow=G)

# gold inlay strip along the spine on both flats, pointed at its tip end
for sx in (1, -1):
    xa, xb = (0.0030, 0.0046) if sx > 0 else (-0.0046, -0.0030)
    s = K.prism("inlay", [(0.118, SPY + 0.0010), (0.246, SPY + 0.0010), (0.268, SPY + 0.0040), (0.246, SPY + 0.0070),
                          (0.118, SPY + 0.0070)], 'x', xa, xb, GOLD)
    K.bevel(s, 0.0006, 1, 30)

# ------------------------------------------------------------------ the gold crescent-moon guard, a gem each side
outer = K.bez((0.136, 0.054), (0.096, 0.040), (0.098, 0.002), 5) + K.bez((0.098, 0.002), (0.096, -0.036), (0.136, -0.050), 5)[1:]
inner_ = K.bez((0.136, -0.050), (0.114, -0.030), (0.114, 0.002), 4)[1:] + K.bez((0.114, 0.002), (0.114, 0.034), (0.136, 0.054), 4)[1:-1]
gd = K.prism("guard", outer + inner_, 'x', -0.0098, 0.0098, GOLD); K.bevel(gd, 0.0014, 2, 30)
for sx in (1, -1):
    xa = sx * 0.0090
    K.lathe("guardgem", [(0.0, xa + sx * 0.0058), (0.0032, xa + sx * 0.0050), (0.0050, xa + sx * 0.0028), (0.0054, xa)],
            GEM, seg=20, axis='x', at=(0, 0.002, 0.1065))
    K.lathe("gemset", [(0.0052, xa - sx * 0.0004), (0.0068, xa - sx * 0.0004), (0.0068, xa + sx * 0.0022), (0.0052, xa + sx * 0.0026)],
            GOLD, seg=20, axis='x', at=(0, 0.002, 0.1065))

# ------------------------------------------------------------------ grip, bands, pommel
K.lathe("grip", [(0.0, 0.026), (0.0108, 0.026)] + [(0.0116 - 0.0008 * math.sin(math.pi * k / 8), 0.030 + 0.0090 * k) for k in range(9)]
        + [(0.0110, 0.1030), (0.0, 0.1030)], GRIP, seg=32, sx=0.86)
for z0, z1, r in ((0.0490, 0.0545, 0.0124), (0.0760, 0.0815, 0.0124), (0.0950, 0.1040, 0.0130), (0.0220, 0.0300, 0.0128)):
    K.lathe("band", [(0.0, z0), (r - 0.0012, z0), (r, z0 + 0.0012), (r, z1 - 0.0012), (r - 0.0012, z1), (0.0, z1)], GOLD, seg=32,
            sx=0.86, sharp=[1, 2, 3, 4])
K.lathe("pomgem", [(0.0, 0.0010), (0.0060, 0.0022), (0.0105, 0.0070), (0.0122, 0.0140), (0.0110, 0.0210), (0.0, 0.0250)], GEM, seg=32)
for k in range(4):
    a = math.radians(45 + 90 * k)
    path = [(math.cos(a) * r, math.sin(a) * r, z) for r, z in ((0.0118, 0.0240), (0.0136, 0.0160), (0.0128, 0.0090), (0.0098, 0.0040))]
    K.sweep("claw", path, 0.0024, GOLD, rseg=6, closed=False, rfn=lambda i: (1.0, 0.95, 0.8, 0.45)[i])

K.finish("TomoeCrescentFang", OUT, PREV, SIDE, res=1024, fast=FAST,
         light=dict(up=(0, 1, 0), grad='z', grad_k=0.06, ao_dist=0.008, bevel_r=0.0018),
         cam=dict(dir=(-0.82, 0.36, -0.40), tilt=((1, 0, 0), -10), lens=60,
                  extra=[dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_t_guard.png"),
                              dir=(-1, 0.3, -0.4), center=(0, 0.01, 0.09), scale=0.13)] if FAST else []))
