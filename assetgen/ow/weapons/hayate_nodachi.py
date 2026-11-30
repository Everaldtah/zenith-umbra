"""prop_hayate_nodachi - Hayate "The Rebuilt Blade"'s nodachi (white + teal #4fe3c1 + graphite), ~1.15 m.

A cyber-ninja long blade: pale steel ji, a graphite shinogi-ji / squared spine with an armoured spine rail and teal vents,
a teal energy line along the whole cutting edge, an angular chisel (kiriha) tip; a mechanical octagonal tsuba (graphite
plate, white armour frames, a teal ring light each side, bolts); a long segmented tsuka (white armour shells over a
graphite core, teal light rings between them, graphite grip pads), a mechanical pommel with a teal lens.

Frame (glTF axes): blade along +Z (tip +Z, pommel at Z = 0), cutting edge -Y, spine +Y, flat in YZ (thin on X).
    blender -b --factory-startup -P hayate_nodachi.py -- <out.glb> <preview.png> <preview_side.png> [fast]
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_blendB as K

OUT, PREV, SIDE, FAST = K.args()
K.reset()

Z_TIP = 1.150
TSUBA_Z0, TSUBA_Z1 = 0.302, 0.316
Z_BLADE0 = 0.305
TY = 0.905                                  # where the chisel tip starts
SORI = 0.016
W0, W1 = 0.041, 0.034
T0, T1 = 0.0090, 0.0068                     # thickness at the shinogi
S0, S1 = 0.0064, 0.0050                     # squared spine thickness
GRIP_Z0, GRIP_Z1, NSEG, GAP = 0.034, 0.286, 5, 0.0065
SEGL = (GRIP_Z1 - GRIP_Z0 - (NSEG - 1) * GAP) / NSEG
TEAL = K.srgb("#4fe3c1")


def paint_blade(c):
    bu, bv = c.attr("bu"), c.attr("bv")
    edge = c.ss(bv, 0.115, 0.03)                                    # the energy edge line
    sep = c.mul(c.ss(bv, 0.115, 0.135), c.ss(bv, 0.175, 0.150))     # a graphite hairline framing it
    upper = c.ss(bv, 0.80, 0.83)                                     # graphite spine band
    # cyber panel lines across the ji near the base, and a short teal code-strip
    pl = c.mx(c.ss(c.abs(c.sub(bu, 0.060)), 0.0035, 0.0012), c.ss(c.abs(c.sub(bu, 0.085)), 0.0035, 0.0012))
    pl = c.mul(pl, c.ss(bv, 0.14, 0.18))
    code = c.mul(c.mul(c.ss(c.abs(c.sub(bv, 0.42)), 0.030, 0.018), c.mul(c.ss(bu, 0.098, 0.104), c.ss(bu, 0.185, 0.178))),
                 c.ss(c.fract(c.mul(bu, 160.0)), 0.75, 0.62))
    ji = K.srgb("#e4ebef"); gr = K.srgb("#262c35"); grl = K.srgb("#3a4350")
    col = c.mix(upper, ji, gr)
    col = c.mix(c.mul(c.ss(bv, 0.86, 0.99), 0.35), col, grl)
    col = c.mix(c.mul(c.ss(bv, 0.66, 0.70), c.ss(bv, 0.74, 0.70)), col, K.srgb("#aab6bf"))   # the shinogi ridge line
    col = c.mix(sep, col, gr)
    col = c.mix(pl, col, gr)
    col = c.mix(edge, col, K.srgb("#b9fff0"))
    col = c.mix(code, col, K.srgb("#9ffbe5"))
    em = c.scale(TEAL, c.add(c.mul(edge, 0.95), c.mul(code, 0.8)))
    rough = c.lin(upper, 0, 1, 0.30, 0.40)
    return dict(base=col, emit=em, flat=c.mx(edge, code), rough=rough, metal=c.lin(upper, 0, 1, 0.15, 0.45))


def paint_shell(c):
    # graphite grip pads on the flats of each white shell
    seg = c.f("DIVIDE", c.sub(c.z, GRIP_Z0), SEGL + GAP)
    fz = c.fract(seg)
    inz = c.mul(c.ss(fz, 0.16, 0.22), c.ss(fz, 0.74, 0.68))
    side = c.ss(c.abs(c.nx), 0.75, 0.9)
    iny = c.ss(c.abs(c.y), 0.0105, 0.0085)
    pad = c.mul(c.mul(inz, side), iny)
    rib = c.ss(c.tri(c.mul(c.z, 520.0)), 0.55, 0.85)
    white = K.srgb("#e9eef1"); pd = c.mix(c.mul(rib, 0.5), K.srgb("#2a313b"), K.srgb("#3c4552"))
    return dict(base=c.mix(pad, white, pd), rough=c.lin(pad, 0, 1, 0.34, 0.6), metal=0.0)


STEEL = K.mat("steel", K.srgb("#d5dee3"), 0.3, 0.8, paint=paint_blade)
WHITE = K.mat("white", K.srgb("#e9eef1"), 0.34, 0.0)
SHELL = K.mat("shell", K.srgb("#e9eef1"), 0.34, 0.0, paint=paint_shell)
GRAPH = K.mat("graphite", (0.055, 0.065, 0.085), 0.46, 0.3)
GLOW = K.mat("teal", TEAL, 0.15, 0.0, emit=(TEAL, 1.0))


def sec_t(t):
    """blade section geometry at blade fraction t: (ye, ys, T, Ts)"""
    s = SORI * t * t
    tt = min(t / TY, 1.0)
    W = W0 + (W1 - W0) * tt; T = T0 + (T1 - T0) * tt; Ts = S0 + (S1 - S0) * tt
    ys = s + W / 2; ye = s - W / 2
    if t > TY:
        k = (t - TY) / (1 - TY)
        ys = s + W1 / 2 - 0.0015 * k
        tipy = SORI + W1 / 2 - 0.0015 - 0.0018
        ye0 = SORI * TY * TY - W1 / 2
        ye = ye0 + (tipy - ye0) * k
        f = max(0.10, 1 - k * 0.9)
        T *= f; Ts *= f
    return ye, ys, T, Ts


# ------------------------------------------------------------------ blade
rings, bus, bvs = [], [], []
ts = [i / 46 * TY for i in range(47)] + [TY + (1 - TY) * k / 6 * 0.97 for k in range(1, 7)]
for t in ts:
    z = Z_BLADE0 + t * (Z_TIP - Z_BLADE0)
    ye, ys, T, Ts = sec_t(t)
    W = ys - ye
    sec = [(0.0004, ye), (T / 2, ye + 0.70 * W), (Ts / 2, ys), (-Ts / 2, ys), (-T / 2, ye + 0.70 * W), (-0.0004, ye)]
    rings.append([(x, y, z) for x, y in sec]); bus.append([t] * 6); bvs.append([(y - ye) / W for x, y in sec])
tipy = SORI + W1 / 2 - 0.0015 - 0.0018
K.loft("blade", rings, STEEL, apex1=(0.0, tipy + 0.0010, Z_TIP), sharp_cols=range(6), sharp_rings=[46],
       attrs={"bu": bus, "bv": bvs, "bu@apex1": 1.0, "bv@apex1": 0.9})

# the armoured spine rail (graphite) over the first part of the spine, teal vents in its flanks
rr = []
RAIL_T1 = 0.40
for i in range(17):
    t = 0.012 + (RAIL_T1 - 0.012) * i / 16
    z = Z_BLADE0 + t * (Z_TIP - Z_BLADE0)
    ye, ys, T, Ts = sec_t(t)
    dep = 0.0105 if i < 14 else 0.0105 * (1 - (i - 13) / 3.6)     # the rail's front end sweeps up into the spine
    rr.append([(x, y, z) for x, y in ((0.0052, ys - dep), (0.0052, ys + 0.0008), (0.0034, ys + 0.0024), (-0.0034, ys + 0.0024),
                                      (-0.0052, ys + 0.0008), (-0.0052, ys - dep))])
rail = K.loft("rail", rr, GRAPH, sharp_cols=range(6))
K.bevel(rail, 0.0008, 2, 30)
for k in range(3):
    t = 0.07 + 0.075 * k
    z = Z_BLADE0 + t * (Z_TIP - Z_BLADE0)
    ye, ys, T, Ts = sec_t(t)
    for sx in (1, -1):
        K.box("vent", (0.0012, 0.0034, 0.020), (sx * 0.0050, ys - 0.0040, z), GLOW)

# habaki: graphite collar with a white band
hr = []
for z, g in ((0.3110, 0.0028), (0.3360, 0.0024), (0.3400, 0.0012)):
    ye, ys, T, Ts = sec_t((z - Z_BLADE0) / (Z_TIP - Z_BLADE0))
    gx = T / 2 + g
    hr.append([(x, y, z) for x, y in ((gx * 0.4, ye - g * 0.6), (gx, ye + 0.007), (gx, ys - 0.002), (gx * 0.7, ys + g),
                                      (-gx * 0.7, ys + g), (-gx, ys - 0.002), (-gx, ye + 0.007), (-gx * 0.4, ye - g * 0.6))])
hab = K.loft("habaki", hr, GRAPH, sharp_rings=[1]); K.bevel(hab, 0.0008, 2, 30)
ye, ys, T, Ts = sec_t((0.3245 - Z_BLADE0) / (Z_TIP - Z_BLADE0))
band = K.box("hband", (T + 2 * 0.0034, ys - ye + 0.0045, 0.0050), (0, (ys + ye) / 2, 0.3245), WHITE); K.bevel(band, 0.0008, 2)


# ------------------------------------------------------------------ tsuka: graphite core, white shells, teal rings
def octa(hx, hy, ch):
    return [(hx, hy - ch), (hx - ch, hy), (-hx + ch, hy), (-hx, hy - ch), (-hx, -hy + ch), (-hx + ch, -hy), (hx - ch, -hy), (hx, -hy + ch)]


def oct_loft(name, z_rings, m, sharp=True):
    rings = [[(x, y, z) for x, y in octa(hx, hy, ch)] for z, hx, hy, ch in z_rings]
    return K.loft(name, rings, m, sharp_cols=range(8) if sharp else ())


oct_loft("core", [(0.012, 0.0118, 0.0150, 0.0040), (0.300, 0.0118, 0.0150, 0.0040)], GRAPH)
for k in range(NSEG):
    za = GRIP_Z0 + k * (SEGL + GAP); zb = za + SEGL
    sh = oct_loft("shell", [(za, 0.0128, 0.0160, 0.0044), (za + 0.0030, 0.0140, 0.0174, 0.0048),
                           (zb - 0.0030, 0.0140, 0.0174, 0.0048), (zb, 0.0128, 0.0160, 0.0044)], SHELL)
    if k < NSEG - 1:
        zg = zb + GAP / 2
        oct_loft("ring", [(zg - 0.0016, 0.0131, 0.0163, 0.0045), (zg + 0.0016, 0.0131, 0.0163, 0.0045)], GLOW)

# pommel: white cap, graphite end with a teal lens
oct_loft("pomcap", [(0.0060, 0.0128, 0.0160, 0.0044), (0.0085, 0.0146, 0.0180, 0.0050), (0.0300, 0.0146, 0.0180, 0.0050),
                    (0.0330, 0.0130, 0.0162, 0.0045)], WHITE)
oct_loft("pomend", [(0.0000, 0.0108, 0.0136, 0.0036), (0.0025, 0.0122, 0.0152, 0.0042), (0.0080, 0.0122, 0.0152, 0.0042)], GRAPH)
K.lathe("lens", [(0.0, -0.0012), (0.0055, -0.0006), (0.0072, 0.0010), (0.0072, 0.0030)], GLOW, seg=24, sy=1.2)

# fuchi
oct_loft("fuchi", [(0.2865, 0.0136, 0.0170, 0.0047), (0.2885, 0.0150, 0.0188, 0.0052), (0.3020, 0.0150, 0.0188, 0.0052)], GRAPH)

# ------------------------------------------------------------------ the mechanical tsuba
SXT = 0.80
oct8 = lambda R, ph=math.pi / 8: [(R * math.cos(ph + k * math.pi / 4) * SXT, R * math.sin(ph + k * math.pi / 4)) for k in range(8)]
plate = K.prism("tsuba", oct8(0.0445), 'z', TSUBA_Z0, TSUBA_Z1, GRAPH); K.bevel(plate, 0.0016, 2, 30)
frame_sec = [(-0.0058, -0.0011), (0.0058, -0.0011), (0.0058, 0.0011), (-0.0058, 0.0011)]
for zf in (TSUBA_Z0 - 0.0004, TSUBA_Z1 + 0.0004):
    f = K.ring("frame", 0.0368, frame_sec, WHITE, seg=8, at=(0, 0, zf), sx=SXT, phase=math.pi / 8, sharp=range(4))
    K.bevel(f, 0.0006, 1, 30)
    K.ring("halo", 0.0270, [(-0.0014, -0.0009), (0.0014, -0.0009), (0.0014, 0.0009), (-0.0014, 0.0009)], GLOW, seg=32,
           at=(0, 0, zf), sx=SXT * 1.04, sy=1.18)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        K.lathe("bolt", [(0.0, zf - 0.0018), (0.0032, zf - 0.0018), (0.0032, zf + 0.0018), (0.0, zf + 0.0018)], GRAPH, seg=6,
                at=(0.0368 * math.cos(a) * SXT, 0.0368 * math.sin(a), 0), sharp=[1, 2])
# the centre collar (seppa) round the blade, each side
for z0, z1 in ((TSUBA_Z0 - 0.0030, TSUBA_Z0 + 0.0010), (TSUBA_Z1 - 0.0010, TSUBA_Z1 + 0.0030)):
    c = K.prism("collar", [(x * 0.0150 / 0.0445, y * 0.0215 / 0.0445) for x, y in oct8(0.0445)], 'z', z0, z1, GRAPH)
    K.bevel(c, 0.0008, 1, 30)
# white armour wings on the spine and edge ends of the guard, swept back toward the grip
for sy in (1, -1):
    w = K.prism("wing", [(TSUBA_Z0 - 0.0010, sy * 0.0300), (TSUBA_Z1 + 0.0010, sy * 0.0300), (TSUBA_Z1 - 0.0010, sy * 0.0480),
                         (TSUBA_Z0 - 0.0090, sy * 0.0520)], 'x', -0.0105, 0.0105, WHITE)
    K.bevel(w, 0.0012, 2, 30)

K.finish("HayateNodachi", OUT, PREV, SIDE, res=2048, fast=FAST, uv_split=("bu", [0.36, 0.68]),
         light=dict(up=(0, 1, 0), grad='z', grad_k=0.06),
         cam=dict(dir=(-0.80, 0.34, -0.50), tilt=((1, 0, 0), -20), lens=60,
                  extra=[dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_n_tsuba.png"),
                              dir=(-0.6, 0.35, -0.8), center=(0, 0, 0.27), scale=0.22),
                         dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_n_tip.png"),
                              dir=(-1, 0.3, 0.25), center=(0, 0.02, 1.06), scale=0.2)] if FAST else []))
