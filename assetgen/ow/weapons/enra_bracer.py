"""prop_enra_bracer - Enra "The Crimson Oni"'s chain-wrapped vambrace (worn on each forearm where the chain is made fast).

A hollow tapered oval tube (~0.32 m) a forearm fits through: a black-iron shell with flared cuffs and a dark leather
lining; three overlapping iron lames over the top with red lacquer panels, ember-hot seams glowing under each lame's lip;
a crest at the elbow with two bone crescent horns (his helmet's); a chain wrapped one and a quarter times round it, made
fast at an iron anchor ring under the wrist.

Frame (glTF axes): long axis +Z along the forearm (elbow end Z = 0, wrist end Z = 0.32), the opening along Z, the top
(back of the forearm, world up in the game's mount) +Y, symmetric about X = 0.
    blender -b --factory-startup -P enra_bracer.py -- <out.glb> <preview.png> <preview_side.png> [fast]
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_blendB as K
from mathutils import Vector

OUT, PREV, SIDE, FAST = K.args()
K.reset()
EMBER = K.srgb("#ff5a1f")
LEN = 0.32
LAME_PHI = math.radians(118)


def rin(z):
    t = z / LEN
    return 0.064 - 0.014 * t, 0.056 - 0.012 * t          # inner half-axes (x, y)


def opt(phi, z, off):
    rx, ry = rin(z)
    return ((rx + off) * math.sin(phi), (ry + off) * math.cos(phi), z)


def paint_shell(c):
    # dark leather on the inside of the tube, black iron outside
    rl = c.f("SQRT", c.add(c.mul(c.x, c.x), c.mul(c.y, c.y)))
    dn = c.f("DIVIDE", c.add(c.mul(c.nx, c.x), c.mul(c.ny, c.y)), c.mx(rl, 1e-4))
    inner = c.ss(dn, -0.2, -0.5)
    st = c.ss(c.tri(c.mul(c.z, 90.0)), 0.80, 0.95)
    leather = c.mix(c.mul(st, 0.5), K.srgb("#2a1012"), K.srgb("#160809"))
    return dict(base=c.mix(inner, K.srgb("#232022"), leather), rough=c.lin(inner, 0, 1, 0.48, 0.7), metal=c.lin(inner, 0, 1, 0.55, 0.0))


def paint_lame(c):
    u, v = c.attr("u"), c.attr("v")
    # a red lacquer panel narrowing toward the wrist edge (a shield shape), its inset darker, the keel iron
    vlim = c.lin(u, 0.15, 0.80, 0.52, 0.30)
    panel = c.mul(c.mul(c.ss(u, 0.13, 0.17), c.ss(u, 0.80, 0.76)), c.ss(c.sub(v, vlim), 0.02, -0.02))
    inset = c.mul(c.mul(c.ss(u, 0.20, 0.23), c.ss(u, 0.73, 0.70)), c.ss(c.sub(v, c.sub(vlim, 0.07)), 0.02, -0.02))
    keel = c.ss(v, 0.07, 0.03)
    red = c.mix(inset, K.srgb("#5c0a0f"), K.srgb("#86111a"))
    red = c.mix(keel, red, K.srgb("#2a1416"))
    return dict(base=c.mix(panel, K.srgb("#232022"), red), rough=c.lin(panel, 0, 1, 0.48, 0.38), metal=c.lin(panel, 0, 1, 0.55, 0.0))


SHELL = K.mat("shell", K.srgb("#232022"), 0.48, 0.55, paint=paint_shell)
LAME = K.mat("lame", K.srgb("#232022"), 0.48, 0.55, paint=paint_lame)
IRON = K.mat("iron", K.srgb("#262224"), 0.46, 0.55)
BONE = K.mat("bone", K.srgb("#e6d9bc"), 0.5, 0.0)
GLOW = K.mat("ember", EMBER, 0.3, 0.0, emit=(EMBER, 0.55))

# ------------------------------------------------------------------ the shell: one closed profile swept round the oval
N = 44
prof = [(0.000, 0.000), (0.000, 0.0115), (0.005, 0.0140), (0.012, 0.0125), (0.020, 0.0080), (0.300, 0.0080), (0.308, 0.0122),
        (0.315, 0.0135), (0.320, 0.0112), (0.320, 0.000), (0.300, -0.0002), (0.160, -0.0004), (0.020, -0.0002)]
rings = []
for z, off in prof:
    rings.append([opt(2 * math.pi * i / N, z, off) for i in range(N)])
# loft along the profile (each 'ring' is a full oval), wrapping the profile closed
K.loft("shell", rings, SHELL, wrap=True, sharp_rings=[1, 8, 9])

# ------------------------------------------------------------------ three lames over the top, overlapping toward the wrist
M = 22
LAMES = [(0.022, 0.132), (0.114, 0.224), (0.206, 0.304)]
for k, (z0, z1) in enumerate(LAMES):
    st = [(0.00, 0.0098, 0.0060), (0.05, 0.0112, 0.0062), (0.55, 0.0132, 0.0080), (0.84, 0.0170, 0.0092), (0.93, 0.0212, 0.0104),
          (1.00, 0.0180, 0.0104)]
    rr, us, vs = [], [], []
    for s, oo, oi in st:
        z = z0 + (z1 - z0) * s
        phis = [-LAME_PHI + 2 * LAME_PHI * j / (M - 1) for j in range(M)]
        keel = lambda p: 0.0050 * max(0.0, 1 - abs(p) / 0.55) ** 1.6 * min(1.0, s / 0.12 + 0.25)   # a raised ridge down the top
        outer = [opt(p, z, oo + keel(p)) for p in phis]
        inner = [opt(p, z, oi + keel(p) * 0.6) for p in phis[::-1]]
        rr.append(outer + inner); us.append([s] * (2 * M)); vs.append([abs(p) / LAME_PHI for p in phis] + [abs(p) / LAME_PHI for p in phis[::-1]])
    for s_ in (0.30, 0.68):
        for sgn in (1, -1):
            ph = sgn * math.radians(96)
            zr = z0 + (z1 - z0) * s_
            oo_ = 0.0112 + (0.0128 - 0.0112) * (s_ - 0.05) / 0.5
            p0 = Vector(opt(ph, zr, oo_ - 0.0010)); nrm = Vector((math.sin(ph) / rin(zr)[0], math.cos(ph) / rin(zr)[1], 0)).normalized()
            rv = K.lathe("rivet", [(0.0, 0.0034), (0.0024, 0.0030), (0.0036, 0.0016), (0.0038, 0.0)], IRON, seg=10)
            rv.rotation_euler = nrm.to_track_quat('Z', 'Y').to_euler(); rv.location = p0
    lame = K.loft("lame", rr, LAME, sharp_cols=[0, M - 1, M, 2 * M - 1], sharp_rings=[3], attrs={"u": us, "v": vs})
    K.bevel(lame, 0.0010, 2, 35)
    if k < len(LAMES) - 1:
        # the ember seam: a hot strip on the next lame, glowing out from under this lame's lip
        sr = []
        for z in (z1 - 0.006, z1 + 0.0035):
            phis = [-LAME_PHI * 0.97 + 2 * LAME_PHI * 0.97 * j / (M - 1) for j in range(M)]
            zz = z
            sr.append([opt(p, zz, 0.0150) for p in phis] + [opt(p, zz, 0.0100) for p in phis[::-1]])
        K.loft("seam", sr, GLOW)
# ember vents on each flank below the lames
for sgn in (1, -1):
    ph = sgn * math.radians(142)
    for zc in (0.105, 0.160, 0.215):
        rx, ry = rin(zc)
        n = Vector((math.sin(ph) / rx, math.cos(ph) / ry)).normalized()
        q = Vector(opt(ph, zc, 0.0078))
        K.box("vent", (0.0052, 0.0030, 0.034), (q.x, q.y, zc), GLOW, rot=(0, 0, math.atan2(-n.x, n.y)))
        frame = K.box("ventframe", (0.0100, 0.0022, 0.042), (q.x, q.y, zc), IRON, rot=(0, 0, math.atan2(-n.x, n.y)))
        K.boolean(frame, K.box("cut", (0.0056, 0.01, 0.0355), (q.x, q.y, zc), IRON, rot=(0, 0, math.atan2(-n.x, n.y))))
        K.bevel(frame, 0.0006, 1, 30)
# a hot seam round the elbow cuff, under the first lame
sr = [[opt(2 * math.pi * i / N, z, o) for i in range(N)] for z, o in ((0.016, 0.0098), (0.025, 0.0098), (0.025, 0.0068), (0.016, 0.0068))]
K.loft("cuffseam", sr, GLOW, wrap=True)

# ------------------------------------------------------------------ the crest and the bone crescent horns at the elbow
ztop = 0.040
top = rin(ztop)[1] + 0.0128
crest = K.prism("crest", [(0.012, top - 0.010), (0.070, top - 0.008), (0.064, top + 0.004), (0.040, top + 0.010), (0.020, top + 0.016),
                          (0.010, top + 0.004)], 'x', -0.020, 0.020, IRON)
K.bevel(crest, 0.0020, 2, 30)
for sx in (1, -1):
    path = [Vector((sx * 0.012, top + 0.006, 0.030)), Vector((sx * 0.028, top + 0.020, 0.026)), Vector((sx * 0.040, top + 0.040, 0.020)),
            Vector((sx * 0.040, top + 0.062, 0.014)), Vector((sx * 0.030, top + 0.080, 0.010)), Vector((sx * 0.016, top + 0.090, 0.008))]
    pts = []
    for i in range(len(path) - 1):
        for j in range(3): pts.append(path[i].lerp(path[i + 1], j / 3))
    pts.append(path[-1]); n = len(pts)
    K.sweep("horn", [tuple(p) for p in pts], 0.0090, BONE, rseg=10, closed=False, up=(0, 0, 1),
            rfn=lambda i: max(0.06, (1 - i / (n - 1)) ** 0.8))
# two short iron spikes on each flank of the elbow cuff
for sx in (1, -1):
    for zc, yc in ((0.060, 0.012), (0.115, 0.004)):
        rx = rin(zc)[0] + 0.0128
        base = Vector((sx * (rx - 0.004), yc, zc))
        tip = Vector((sx * (rx + 0.030), yc + 0.006, zc - 0.022))
        pts = [tuple(base.lerp(tip, j / 5)) for j in range(6)]
        K.sweep("spike", pts, 0.0105, IRON, rseg=8, closed=False, up=(0, 1, 0), rfn=lambda i: max(0.06, 1 - i / 5))

# ------------------------------------------------------------------ the chain: one and a quarter turns, links alternating
LK, WK, RW = 0.031, 0.019, 0.0042
PITCH = 0.0215


def surf(phi, z):
    """outer surface offset under the chain: the lames on the top, the bare shell below"""
    if abs(phi) <= LAME_PHI * 0.98 and 0.03 < z < 0.30: return 0.0165 + 0.0050 * max(0.0, 1 - abs(phi) / 0.55) ** 1.6
    return 0.0080


z0c, z1c, turns, phi0 = 0.070, 0.278, 1.25, math.radians(200)
# walk the helix in small steps and drop a link every PITCH of arc length
pts = []
for i in range(1201):
    t = i / 1200
    phi = phi0 + 2 * math.pi * turns * t
    z = z0c + (z1c - z0c) * t
    pts.append((phi, z))
acc, last, links = 0.0, None, []
for phi, z in pts:
    p = Vector(opt(phi, z, 0.0150))
    if last is not None: acc += (p - last).length
    last = p
    if acc >= PITCH or not links:
        links.append((phi, z)); acc = 0.0
for k, (phi, z) in enumerate(links):
    ph = (phi + math.pi) % (2 * math.pi) - math.pi
    flat = (k % 2 == 0)
    off = surf(ph, z) + (0.0045 if flat else 0.0092)
    c = Vector(opt(phi, z, off))
    # helix tangent and the surface normal there
    a = Vector(opt(phi - 0.02, z - (z1c - z0c) * 0.02 / (2 * math.pi * turns), off))
    b = Vector(opt(phi + 0.02, z + (z1c - z0c) * 0.02 / (2 * math.pi * turns), off))
    tg = (b - a).normalized()
    nrm = Vector((math.sin(phi) / rin(z)[0], math.cos(phi) / rin(z)[1], 0)).normalized()
    pn = nrm if flat else tg.cross(nrm).normalized()
    K.chain_link("link", c, tg, pn, LK, WK, RW, IRON, seg_end=5, rseg=6)
# the anchor under the wrist: a lug and the ring the blade's chain runs from
yb = -(rin(0.296)[1] + 0.0080)
lug = K.prism("lug", [(0.282, yb + 0.004), (0.312, yb + 0.004), (0.306, yb - 0.012), (0.288, yb - 0.012)], 'x', -0.0075, 0.0075, IRON)
K.bevel(lug, 0.0015, 2, 30)
K.torus("anchor", 0.0140, 0.0046, IRON, center=(0, yb - 0.024, 0.297), normal=(1, 0, 0), seg=28, rseg=8)

K.finish("EnraBracer", OUT, PREV, SIDE, res=2048, fast=FAST,
         light=dict(up=(0, 1, 0), grad='y', grad_k=0.08, ao_dist=0.02),
         cam=dict(dir=(-0.62, 0.42, 0.66), lens=55,
                  extra=[dict(path=os.path.join(os.environ.get("DBG", os.path.dirname(OUT)), "dbg_b_front.png"),
                              dir=(0, 0.15, 1), center=(0, 0.01, 0.16), scale=0.26)] if FAST else []))
