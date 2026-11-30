"""prop_hayate_shuriken_v3 - Hayate's koi-scale fuma shuriken (white steel + teal #4fe3c1 + graphite), ~0.30 m across.

Four swept koi-fin blades (convex cutting edge with a faint teal edge line, concave trailing edge) and four small back
spikes between them (8 points), the flats engraved with koi scales whose lines glow teal near the centre; the hub a
graphite disc with a raised white armour ring, four bolts and a domed teal energy lens through the middle.

Frame (glTF axes): lying flat, the star in the XZ plane, thinnest axis Y, centred at the origin.
    blender -b --factory-startup -P hayate_shuriken_v3.py -- <out.glb> <preview.png> <preview_side.png> [fast]
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_blendB as K

OUT, PREV, SIDE, FAST = K.args()
K.reset()
TEAL = K.srgb("#4fe3c1")
SC = 0.0105                                     # koi scale size


def paint_star(c):
    r = c.f("SQRT", c.add(c.mul(c.x, c.x), c.mul(c.z, c.z)))
    th = c.f("ARCTAN2", c.z, c.x)
    tm = c.sub(c.f("FLOORED_MODULO", c.add(th, math.pi / 4 + math.radians(5)), math.pi / 2), math.pi / 4)
    u = c.mul(r, c.f("COSINE", tm)); v = c.mul(r, c.f("SINE", tm))
    # imbricated koi scales, their free rounded edges toward the tips: the scale nearer the hub lies on top
    R = 0.78
    gu = c.f("DIVIDE", u, SC); row = c.f("FLOOR", gu); fu = c.sub(gu, row)
    gv = c.f("DIVIDE", v, SC)
    fvi = c.sub(c.fract(c.add(c.sub(gv, c.mul(c.f("FLOORED_MODULO", row, 2.0), 0.5)), 0.5)), 0.5)
    fvn = c.sub(c.fract(c.add(c.sub(gv, c.mul(c.f("FLOORED_MODULO", c.add(row, 1.0), 2.0), 0.5)), 0.5)), 0.5)
    di = c.f("SQRT", c.add(c.mul(fu, fu), c.mul(fvi, fvi)))
    fun = c.sub(fu, 1.0)
    dn = c.f("SQRT", c.add(c.mul(fun, fun), c.mul(fvn, fvn)))
    inI = c.f("LESS_THAN", di, R)
    d = c.mn(c.f("DIVIDE", c.add(c.mul(inI, di), c.mul(c.sub(1.0, inI), dn)), R), 1.0)
    arc = c.ss(c.abs(c.sub(di, R)), 0.07, 0.02)
    flat = c.ss(c.abs(c.ny), 0.965, 0.985)
    zone = c.mul(c.ss(r, 0.046, 0.052), flat)
    arc = c.mul(arc, zone)
    shade = c.lin(d, 0.15, 1.0, 0.74, 1.05)
    steel = K.srgb("#d9e2e6"); line = K.srgb("#43515c")
    col = c.mix(zone, steel, c.scale(steel, shade))
    col = c.mix(c.mul(arc, 0.85), col, line)
    eg = c.ss(c.attr("glow"), 0.45, 0.9)
    near = c.mul(c.ss(r, 0.10, 0.05), 0.45)
    col = c.mix(eg, col, K.srgb("#c4fff0"))
    em = c.scale(TEAL, c.add(c.mul(arc, near), c.mul(eg, 0.8)))
    return dict(base=col, emit=em, flat=eg, rough=c.lin(arc, 0, 1, 0.26, 0.5), metal=c.lin(arc, 0, 1, 0.8, 0.3))


STEEL = K.mat("steel", K.srgb("#d9e2e6"), 0.28, 0.8, paint=paint_star)
WHITE = K.mat("white", K.srgb("#e9eef1"), 0.34, 0.0)
GRAPH = K.mat("graphite", (0.055, 0.065, 0.085), 0.46, 0.3)
GLOW = K.mat("teal", TEAL, 0.12, 0.0, emit=(TEAL, 1.0))


def polar(r, deg): return (r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)))


# one blade + the spike after it, in a local frame (the blade along +x); then four copies round the centre
blade = []                                       # (x, y, w, h, glow)
P0 = polar(0.042, -40)
lead = K.bez3(P0, (0.082, -0.031), (0.128, -0.017), (0.150, 0.012), 9)
for i, p in enumerate(lead[:-1]):
    k = i / 8
    blade.append((p[0], p[1], 0.0045 + 0.0055 * math.sin(math.pi * min(1, k * 1.15)), 0.0016 if i == 0 else 0.0004, 1.0 if i else 0.0))
blade.append((0.150, 0.012, 0.0030, 0.0004, 1.0))
trail = K.bez3((0.150, 0.012), (0.115, 0.008), (0.078, 0.020), (0.050, 0.040), 6)
for i, p in enumerate(trail[1:]):
    blade.append((p[0], p[1], 0.0055 if i < 5 else 0.0040, 0.0004 if i < 5 else 0.0014, 0.0))
blade.append((*polar(0.091, 46), 0.0028, 0.0004, 0.0))
pts, W, H, G = [], [], [], []
for k in range(4):
    a = math.radians(90 * k); ca, sa = math.cos(a), math.sin(a)
    for x, y, w, h, g in blade:
        pts.append((x * ca - y * sa, x * sa + y * ca)); W.append(w); H.append(h); G.append(g)
K.knife("star", pts, STEEL, 0.0042, W, H, axis='y', glow=G)

# ------------------------------------------------------------------ the hub
K.lathe("hub", [(0.0, -0.0078), (0.0405, -0.0078), (0.0465, -0.0060), (0.0465, 0.0060), (0.0405, 0.0078), (0.0, 0.0078)],
        GRAPH, seg=48, axis='y', sharp=[1, 2, 3, 4])
for sy in (1, -1):
    wr = K.ring("armour", 0.0375, [(-0.0058, -0.0012), (0.0058, -0.0012), (0.0058, 0.0012), (-0.0058, 0.0012)], WHITE,
                seg=48, axis='y', at=(0, sy * 0.0082, 0), sharp=range(4))
    K.bevel(wr, 0.0007, 2, 30)
    K.ring("lensrim", 0.0236, [(-0.0022, -0.0012), (0.0022, -0.0012), (0.0022, 0.0012), (-0.0022, 0.0012)], GRAPH,
           seg=40, axis='y', at=(0, sy * 0.0086, 0), sharp=range(4))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        y0, y1 = (0.0080, 0.0104) if sy > 0 else (-0.0104, -0.0080)
        K.lathe("bolt", [(0.0, y0), (0.0034, y0), (0.0034, y1), (0.0, y1)], GRAPH, seg=6, axis='y',
                at=(0.0375 * math.cos(a), 0, 0.0375 * math.sin(a)), sharp=[1, 2])
K.lathe("lens", [(0.0, -0.0122), (0.0110, -0.0115), (0.0185, -0.0100), (0.0218, -0.0080), (0.0218, 0.0080), (0.0185, 0.0100),
                 (0.0110, 0.0115), (0.0, 0.0122)], GLOW, seg=40, axis='y')

K.finish("HayateShurikenV3", OUT, PREV, SIDE, res=1024, fast=FAST,
         light=dict(up=(0, 1, 0), up_abs=True, grad='x', grad_k=0.04, ao_dist=0.008, bevel_r=0.0018),
         cam=dict(dir=(-0.40, 0.82, -0.42), lens=60, side_dir=(0, 1, 0),
                  extra=[dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_s_close.png"),
                              dir=(-0.3, 1, -0.3), center=(0.06, 0, 0.0), scale=0.14)] if FAST else []))
