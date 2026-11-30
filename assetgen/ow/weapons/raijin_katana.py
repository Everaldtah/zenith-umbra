"""prop_raijin_katana - Raijin "The Stormblade"'s katana (navy + gold + storm blue).

A curved shinogi-zukuri blade whose hamon is a lightning bolt (a thin storm-blue #7fc8ff glow traces the bolt, a faint
glow runs along the cutting edge), a gold openwork tsuba: a thunder-drum ring (raiko) of eight drums round three
lightning tomoe, a navy-wrapped tsuka with pale ray-skin diamonds and gold lightning menuki, gold fuchi / kashira /
habaki. ~0.97 m.

Frame (glTF axes): blade along +Z (tip +Z, pommel at Z = 0), cutting edge -Y, spine +Y, flat in YZ (thin on X).
    blender -b --factory-startup -P raijin_katana.py -- <out.glb> <preview.png> <preview_side.png> [fast]
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_blendB as K

OUT, PREV, SIDE, FAST = K.args()
K.reset()
sm = lambda e0, e1, x: (lambda t: t * t * (3 - 2 * t))(min(1.0, max(0.0, (x - e0) / (e1 - e0))))

# ------------------------------------------------------------------ dimensions
Z_TIP = 0.970
TSUBA_Z = 0.2585                       # tsuba centre plane
Z_BLADE0 = 0.257                       # the blade starts inside the tsuba / habaki
TY = 0.885                             # yokote (start of the kissaki) as a fraction of the blade
SORI = 0.022
W0, W1 = 0.035, 0.027                # blade width (edge to spine) at the base / at the yokote
T0, T1 = 0.0086, 0.0058               # thickness at the shinogi
M0, M1 = 0.0068, 0.0046               # thickness at the mune shoulders
RY, RX = 0.0158, 0.0128               # tsuka oval half-axes at the ends (Y tall, X narrow)
Z0W, PW, NW = 0.0215, 0.0238, 9        # tsuka wrap: start, diamond pitch, count


def blade_t(z): return (z - Z_BLADE0) / (Z_TIP - Z_BLADE0)


# ------------------------------------------------------------------ paints
def paint_blade(c):
    bu, bv = c.attr("bu"), c.attr("bv")
    # a lightning-bolt hamon: two triangle waves -> irregular zigzags; it narrows into the kissaki (boshi)
    hb = c.add(c.mad(c.saw(c.mad(bu, 6.2, 0.10), 0.72), 0.26, 0.18), c.mul(c.saw(c.mad(bu, 15.0, 0.40), 0.6), 0.08))
    hb = c.mul(hb, c.lin(bu, 0.86, 1.0, 1.0, 0.55))
    d = c.sub(bv, hb)
    ham = c.ss(d, 0.012, -0.012)                                   # 1 toward the edge (the hardened white steel)
    bolt = c.ss(c.abs(d), 0.045, 0.012)                            # the bolt line on the boundary
    bolt = c.mul(bolt, c.ss(bu, 0.015, 0.05))
    edge = c.ss(bv, 0.11, 0.0)
    upper = c.ss(bv, 0.66, 0.70)                                   # shinogi-ji + mune (burnished)
    groove = c.mul(c.ss(c.sub(c.abs(c.sub(bv, 0.80)), 0.034), 0.010, 0.0),
                   c.mul(c.ss(bu, 0.70, 0.64), c.ss(bu, 0.03, 0.07)))
    jig = K.srgb("#a3b0c4"); hamc = K.srgb("#e6f1ff"); up = K.srgb("#66758e"); grv = K.srgb("#2a3552")
    boltc = K.srgb("#c9ecff"); edgec = K.srgb("#b4e2ff")
    col = c.mix(ham, jig, hamc)
    col = c.mix(upper, col, up)
    col = c.mix(groove, col, grv)
    col = c.mix(c.mul(edge, 0.7), col, edgec)
    col = c.mix(bolt, col, boltc)
    storm = K.srgb("#7fc8ff")
    em = c.scale(storm, c.add(c.mul(bolt, 0.95), c.mul(edge, 0.40)))
    rough = c.lin(upper, 0, 1, c.lin(ham, 0, 1, 0.36, 0.28), 0.22)
    return dict(base=col, emit=em, flat=c.mx(bolt, c.mul(edge, 0.55)), rough=rough, metal=0.75)


def tsuka_terms_py(z, phi):
    fz = abs(((z - Z0W) / PW) % 1.0 - 0.5) * 2
    dd = fz / 0.86 + phi / 0.62
    win = sm(1.05, 0.80, dd)
    knot = sm(0.70, 1.0, fz) * sm(0.45, 0.0, phi)
    return win, knot


def paint_wrap(c):
    zc = c.f("DIVIDE", c.sub(c.z, Z0W), PW)
    fz = c.mul(c.abs(c.sub(c.fract(zc), 0.5)), 2.0)
    phi = c.f("DIVIDE", c.f("ARCTAN2", c.f("DIVIDE", c.abs(c.y), RY), c.f("DIVIDE", c.abs(c.x), RX)), math.pi / 2)
    dd = c.add(c.f("DIVIDE", fz, 0.86), c.f("DIVIDE", phi, 0.62))
    win = c.ss(dd, 1.0, 0.92)
    rim = c.mul(c.ss(dd, 0.92, 1.0), c.ss(dd, 1.16, 1.0))
    s1 = c.tri(c.mul(c.add(zc, c.mul(phi, 0.9)), 6.0)); s2 = c.tri(c.mul(c.sub(zc, c.mul(phi, 0.9)), 6.0))
    weave = c.mx(c.ss(s1, 0.25, 0.75), c.ss(s2, 0.25, 0.75))
    navy = K.srgb("#22346f"); navyd = K.srgb("#0f1838"); skin = K.srgb("#d6e2f2"); skind = K.srgb("#9fb2cc")
    ito = c.mix(c.mul(weave, 0.45), navyd, navy)
    ito = c.mix(c.mul(rim, 0.8), ito, navyd)
    dots = c.ss(c.voronoi(c.P(), 900.0), 0.30, 0.18)
    sk = c.mix(c.mul(dots, 0.6), skin, skind)
    col = c.mix(win, ito, sk)
    return dict(base=col, rough=c.lin(win, 0, 1, 0.62, 0.42), metal=0.0)


GOLD = K.mat("gold", (0.80, 0.52, 0.16), 0.28, 1.0)
STEEL = K.mat("steel", K.srgb("#93a1b8"), 0.32, 0.85, paint=paint_blade)
WRAP = K.mat("wrap", K.srgb("#22346f"), 0.6, 0.0, paint=paint_wrap)
NAVY = K.mat("navy", K.srgb("#1a2a66"), 0.34, 0.0)

# ------------------------------------------------------------------ the blade: a lofted shinogi-zukuri section
rings, bus, bvs = [], [], []
ts = [i / 44 * TY for i in range(45)] + [TY + (1 - TY) * (k / 12) ** 0.9 * 0.975 for k in range(1, 13)]
for t in ts:
    z = Z_BLADE0 + t * (Z_TIP - Z_BLADE0)
    s = SORI * t * t
    tt = min(t / TY, 1.0)
    W = W0 + (W1 - W0) * tt
    T = T0 + (T1 - T0) * tt; M = M0 + (M1 - M0) * tt
    ys = s + W / 2; ye = s - W / 2
    if t > TY:
        k = (t - TY) / (1 - TY)
        ys = s + W1 / 2 - 0.0035 * k * k
        y_tip = SORI + W1 / 2 - 0.0035 - 0.0012
        ye_lin = s - W1 / 2
        ye = ye_lin + (y_tip - (SORI - W1 / 2)) * (1 - math.sqrt(max(0.0, 1 - k * k)))
        f = max(0.08, 1 - k ** 1.6 * 0.92)
        T *= f; M *= f
    W = ys - ye
    sec = [(0.0004, ye), (T / 2, ye + 0.68 * W), (M / 2, ye + 0.92 * W), (0.0, ys),
           (-M / 2, ye + 0.92 * W), (-T / 2, ye + 0.68 * W), (-0.0004, ye)]
    rings.append([(x, y, z) for x, y in sec])
    bus.append([t] * 7)
    bvs.append([(y - ye) / W for x, y in sec])
y_tip = SORI + W1 / 2 - 0.0035 - 0.0012
blade = K.loft("blade", rings, STEEL, apex1=(0.0, y_tip, Z_TIP), sharp_cols=range(7), sharp_rings=[44],
               attrs={"bu": bus, "bv": bvs, "bu@apex1": 1.0, "bv@apex1": 0.5})

# ------------------------------------------------------------------ habaki (gold collar on the blade base)
hr = []
for z, gx, gy in ((0.2640, 0.0068, 0.0022), (0.2870, 0.0063, 0.0018), (0.2910, 0.0050, 0.0008)):
    t = blade_t(z); s = SORI * t * t; ye, ys = s - W0 / 2 - gy, s + W0 / 2 + gy
    hr.append([(x, y, z) for x, y in ((gx * 0.35, ye - 0.0008), (gx, ye + 0.006), (gx, ys - 0.004), (gx * 0.6, ys),
                                      (-gx * 0.6, ys), (-gx, ys - 0.004), (-gx, ye + 0.006), (-gx * 0.35, ye - 0.0008))])
habaki = K.loft("habaki", hr, GOLD, sharp_rings=[1])
K.bevel(habaki, 0.0008, 2, 30)

# ------------------------------------------------------------------ tsuka: navy wrap over ray skin, oval, gently waisted
SEG = 28
tr = []
zs = [0.0195 + i * 0.003 for i in range(73)]
for z in zs:
    u = (z - 0.0195) / (zs[-1] - 0.0195)
    waist = 1 - 0.045 * math.sin(math.pi * u)
    row = []
    for i in range(SEG):
        a = 2 * math.pi * i / SEG
        phi = math.atan2(abs(math.sin(a)), abs(math.cos(a))) / (math.pi / 2)
        win, knot = tsuka_terms_py(z, phi)
        f = waist * (1 - 0.085 * win + 0.05 * knot)
        row.append((math.cos(a) * RX * f, math.sin(a) * RY * f, z))
    tr.append(row)
K.loft("tsuka", tr, WRAP)

# menuki: gold lightning bolts on both flats, pointing at the blade
BOLT = [(0.55, 1.0), (0.10, 0.06), (0.45, 0.06), (0.20, -1.0), (0.90, 0.22), (0.52, 0.22), (0.86, 1.0)]
for sx in (1, -1):
    pts = [(0.092 + (1 - y) / 2 * 0.056, (x - 0.5) * 0.0150) for x, y in BOLT]
    xa, xb = (RX * 0.80, RX * 0.96 + 0.0030) if sx > 0 else (-RX * 0.96 - 0.0030, -RX * 0.80)
    m = K.prism("menuki", pts, 'x', xa, xb, GOLD); K.bevel(m, 0.0007, 2, 30)

# kashira (pommel cap), fuchi (collar) - gold
K.lathe("kashira", [(0.0, 0.0), (0.0098, 0.0), (0.0142, 0.0016), (0.0162, 0.0052), (0.0166, 0.0090), (0.0156, 0.0110),
                    (0.0166, 0.0130), (0.0166, 0.0175), (0.0158, 0.0215), (0.0, 0.0225)], GOLD, seg=36, sx=RX / RY,
        sharp=[1, 5, 6])
K.lathe("fuchi", [(0.0, 0.2340), (0.0150, 0.2340), (0.0170, 0.2358), (0.0177, 0.2395), (0.0177, 0.2470),
                  (0.0186, 0.2482), (0.0186, 0.2510), (0.0, 0.2510)], GOLD, seg=36, sx=RX / RY, sharp=[1, 4, 5])
for z0, z1 in ((0.2506, 0.2542), (0.2628, 0.2664)):
    K.lathe("seppa", [(0.0, z0), (0.0196, z0), (0.0202, (z0 + z1) / 2), (0.0196, z1), (0.0, z1)], GOLD, seg=36, sx=0.74)

# ------------------------------------------------------------------ tsuba: thunder-drum ring round three lightning tomoe
SY = 1.06
sec = [(-0.0052, -0.0030), (-0.0040, -0.0045), (0.0040, -0.0045), (0.0052, -0.0030), (0.0052, 0.0030), (0.0040, 0.0045),
       (-0.0040, 0.0045), (-0.0052, 0.0030)]
K.ring("tsuba_ring", 0.0392, sec, GOLD, seg=64, at=(0, 0, TSUBA_Z), sy=SY, sharp=range(8))
plate = K.lathe("tsuba_plate", [(0.0, TSUBA_Z - 0.0040), (0.0130, TSUBA_Z - 0.0040), (0.0145, TSUBA_Z - 0.0025),
                                (0.0145, TSUBA_Z + 0.0025), (0.0130, TSUBA_Z + 0.0040), (0.0, TSUBA_Z + 0.0040)],
                GOLD, seg=36, sx=1.0, sy=1.45, sharp=[1, 2, 3, 4])
# three lightning tomoe: bolts swirling out of the plate into the ring
for k in range(3):
    a0 = math.radians(90 + 120 * k)
    pts = []
    for bx, by in BOLT:
        r = 0.0090 + (1 - by) / 2 * 0.0288
        a = a0 + math.radians(28) * (r - 0.009) / 0.0288
        across = (bx - 0.5) * 0.0140
        pts.append((r * math.cos(a) - across * math.sin(a), (r * math.sin(a) + across * math.cos(a)) * SY))
    b = K.prism("tomoe", pts, 'z', TSUBA_Z - 0.0034, TSUBA_Z + 0.0034, GOLD)
    K.bevel(b, 0.0009, 2, 30)
# eight thunder drums on the ring, navy drum heads
for k in range(8):
    a = math.radians(22.5 + 45 * k)
    at = (0.0392 * math.cos(a), 0.0392 * math.sin(a) * SY, 0)
    z0, z1 = TSUBA_Z - 0.0062, TSUBA_Z + 0.0062
    K.lathe("drum", [(0.0, z0), (0.0060, z0), (0.0074, z0 + 0.0013), (0.0079, TSUBA_Z), (0.0074, z1 - 0.0013),
                     (0.0060, z1), (0.0, z1)], GOLD, seg=20, at=at, sharp=[1, 5])
    K.lathe("drumhead", [(0.0, z0 - 0.0005), (0.0047, z0 - 0.0005), (0.0047, z1 + 0.0005), (0.0, z1 + 0.0005)],
            NAVY, seg=20, at=at, sharp=[1, 2])

K.finish("RaijinKatana", OUT, PREV, SIDE, res=2048, fast=FAST, uv_split=("bu", [0.36, 0.68]),
         light=dict(up=(0, 1, 0), grad='z', grad_k=0.06),
         cam=dict(dir=(-0.80, 0.34, -0.50), tilt=((1, 0, 0), -20), lens=60,
                  extra=[dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_tsuba.png"),
                              dir=(-0.35, 0.25, -1), center=(0, 0, TSUBA_Z), scale=0.14),
                         dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_tip.png"),
                              dir=(-1, 0.3, 0.25), center=(0, 0.02, 0.88), scale=0.2)] if FAST else []))
