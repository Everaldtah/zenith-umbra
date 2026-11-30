"""Tenkai-Oh's Dawnbreaker Rocket Hammer (prop_tenkai_hammer) - modelled after the mech's art: white armour, gold trims,
dark graphite frame, the sun-reactor's gold glow and cyan coolant light.

    blender -b --factory-startup -P wc_hammer.py -- <out.glb> <preview.png> [fast]

Frame (hammer): pommel at the origin, haft up glTF +Y (Blender +Z), head across the top, the octagonal gold striking ram
on +X, the rocket nozzle on -X with its axis 12 % of the height below the top. Metres at the 3.3 m mech's scale.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wc_kit as K


def lin(h, s=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(s * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)


K.init({
    #  name        base colour            rough  metal  emission
    "white":    ((0.86, 0.885, 0.92),     0.34, 0.0,   None),
    "gold":     ((0.80, 0.52, 0.16),      0.28, 1.0,   None),
    "graphite": ((0.050, 0.060, 0.080),   0.46, 0.25,  None),
    "wrap":     ((0.070, 0.080, 0.105),   0.70, 0.0,   None),
    "core":     ((1.0, 0.86, 0.45),       0.20, 0.0,   (lin("#ffd76a"), 1)),
    "amber":    ((1.0, 0.62, 0.22),       0.25, 0.0,   (lin("#ffa52e"), 1)),
    "throat":   ((1.0, 0.66, 0.30),       0.30, 0.0,   (lin("#ff8a2a"), 1)),
    "cyan":     ((0.30, 0.86, 1.0),       0.12, 0.0,   (lin("#5fd8ff"), 1)),
})
P = []

H = 2.21                      # pommel to the top of the head: 0.62 x 3.3 m x 1.08
HC = 0.88 * H                 # the head's axis (the nozzle's), 12 % of the height below the top
HZ = 0.12 * H - 0.012         # the white blocks' half height (the gold frames stand 12 mm proud)
HY = 0.225                    # half depth of the head
oct8 = dict(seg=8, phase=math.radians(22.5))

# ------------------------------------------------------------------ the haft
pommel = K.lathe("pommel", [(0.0, 0.0), (0.044, 0.0), (0.080, 0.026), (0.086, 0.064), (0.068, 0.100), (0.060, 0.120), (0.0, 0.120)], "gold", **oct8)
K.bevel(pommel, 0.006, 2); P.append(pommel)
P.append(K.lathe("pgem", [(0.0, -0.005), (0.026, -0.003), (0.030, 0.004), (0.0, 0.004)], "core", seg=16))


def wraps(name, z0, z1, r_in, r_out, step):
    prof = []
    n = max(1, int(round((z1 - z0) / step)))
    s = (z1 - z0) / n
    for i in range(n):
        a = z0 + i * s
        prof += [(r_in, a), (r_out, a + s * 0.24), (r_out, a + s * 0.76)]
    prof.append((r_in, z1))
    return K.lathe(name, [(0.0, z0)] + prof + [(0.0, z1)], "wrap", seg=16)


P.append(wraps("grip_lo", 0.115, 0.640, 0.052, 0.060, 0.050))
P.append(wraps("grip_hi", 0.935, 1.140, 0.052, 0.060, 0.050))
haft = K.lathe("haft", [(0.0, 0.60), (0.054, 0.60), (0.053, 1.20), (0.050, HC - HZ - 0.01), (0.0, HC - HZ - 0.01)], "white", **oct8)
K.bevel(haft, 0.006, 2); P.append(haft)
for z0, z1, r in ((0.112, 0.142, 0.070), (0.628, 0.672, 0.072), (0.905, 0.945, 0.068), (1.130, 1.170, 0.068), (1.500, 1.530, 0.064)):
    b = K.lathe("band", [(0.0, z0), (r - 0.006, z0), (r, z0 + 0.006), (r, z1 - 0.006), (r - 0.006, z1), (0.0, z1)], "gold", **oct8)
    K.bevel(b, 0.003, 1); P.append(b)
# graphite inlay strips down the four faces of the white haft (between the bands)
ap = 0.0535 * math.cos(math.radians(22.5))
for k in range(4):
    a = k * math.pi / 2
    for z0, z1 in ((0.70, 0.88), (1.20, 1.47)):
        s = K.box("inlay", (0.018, 0.007, z1 - z0), (0, 0, 0), "graphite")
        s.location = (math.cos(a) * ap, math.sin(a) * ap, (z0 + z1) / 2); s.rotation_euler = (0, 0, a + math.pi / 2)
        K.bevel(s, 0.002, 1); P.append(s)
# the neck: a flared gold socket and four gold langets running down from the head
neck = K.lathe("neck", [(0.0, 1.56), (0.058, 1.56), (0.064, 1.60), (0.104, HC - HZ + 0.02), (0.0, HC - HZ + 0.02)], "gold", **oct8)
K.bevel(neck, 0.004, 2); P.append(neck)
for k in range(4):
    lg = K.prism("langet", [(-0.019, HC - HZ), (0.019, HC - HZ), (0.019, 1.42), (0.0, 1.34), (-0.019, 1.42)], "Y", 0.043, 0.058, "gold")
    K.bevel(lg, 0.003, 1); K.bake_mods(lg)
    lg.rotation_euler = (0, 0, k * math.pi / 2); P.append(lg)

# ------------------------------------------------------------------ the head: graphite core, white blocks, gold frames
def oct_x(x, hy, hz, c):
    return [(x, p[0], p[1] + HC) for p in K.octagon(hy, hz, c)]


CX = 0.200                    # half width of the graphite core
XP, XN = 0.430, -0.420        # the ends of the white blocks (+X ram side, -X nozzle side)
core = K.loft("hcore", [oct_x(-CX, 0.205, 0.236, 0.05), oct_x(CX, 0.205, 0.236, 0.05)], "graphite")
K.bevel(core, 0.008, 2); P.append(core)
blk_p = K.loft("blk_p", [oct_x(CX - 0.01, HY, HZ - 0.014, 0.075), oct_x(XP, HY, HZ, 0.085)], "white")
K.bevel(blk_p, 0.012, 3); P.append(blk_p)
blk_n = K.loft("blk_n", [oct_x(-CX + 0.01, HY, HZ - 0.014, 0.075), oct_x(XN, HY, HZ - 0.040, 0.07)], "white")
K.bevel(blk_n, 0.012, 3); P.append(blk_n)
for x0, x1, hz, c in ((CX - 0.018, CX + 0.016, HZ + 0.004, 0.085), (-CX - 0.016, -CX + 0.018, HZ + 0.004, 0.085),
                      (XP - 0.006, XP + 0.046, HZ + 0.012, 0.09), (XN - 0.030, XN + 0.006, HZ - 0.026, 0.08)):
    f = K.loft("frame", [oct_x(x0, HY + 0.012, hz, c), oct_x(x1, HY + 0.012, hz, c)], "gold")
    K.bevel(f, 0.006, 2); P.append(f)

# framed armour panels on the flanks of both blocks (a gold plate, a raised white plate on it)
for sy in (1, -1):
    for side in (1, -1):
        if side > 0:
            outline = [(0.245, -0.135), (0.365, -0.135), (0.40, -0.10), (0.40, 0.10), (0.365, 0.135), (0.245, 0.135)]
        else:
            outline = [(-0.245, -0.125), (-0.350, -0.125), (-0.385, -0.090), (-0.385, 0.090), (-0.350, 0.125), (-0.245, 0.125)]
        g = K.prism("pan_g", [(x, z + HC) for x, z in outline], "Y", sy * (HY - 0.004), sy * (HY + 0.008), "gold")
        K.bevel(g, 0.004, 2); P.append(g)
        cx = sum(p[0] for p in outline) / len(outline)
        inner = [(cx + (x - cx) * 0.78, z * 0.76) for x, z in outline]
        w = K.prism("pan_w", [(x, z + HC) for x, z in inner], "Y", sy * (HY + 0.004), sy * (HY + 0.017), "white")
        K.bevel(w, 0.005, 2); P.append(w)
# a gold ridge along the top and bottom of each block, following its slope (the mech's plate seams)
def block_top(x, xa, za, xb, zb):
    return za + (zb - za) * (x - xa) / (xb - xa)


for sz in (1, -1):
    for x0, x1, xa, za, xb, zb in ((CX + 0.05, XP - 0.035, CX - 0.01, HZ - 0.014, XP, HZ),
                                   (-CX - 0.05, XN + 0.035, -CX + 0.01, HZ - 0.014, XN, HZ - 0.040)):
        t0, t1 = block_top(x0, xa, za, xb, zb), block_top(x1, xa, za, xb, zb)
        pts = [(x0, t0 - 0.012), (x1, t1 - 0.012), (x1, t1 + 0.009), (x0, t0 + 0.009)]
        r = K.prism("ridge", [(x, HC + sz * z) for x, z in pts], "Y", -0.026, 0.026, "gold")
        K.bevel(r, 0.006, 2); P.append(r)

# ------------------------------------------------------------------ the striking ram (+X): octagonal gold, a cyan ring
R0 = XP + 0.04
ram = K.lathe("ram", [(0.0, R0), (0.232, R0), (0.232, R0 + 0.03), (0.214, R0 + 0.06), (0.214, R0 + 0.115), (0.198, R0 + 0.135), (0.0, R0 + 0.135)],
              "gold", axis="X", center=(0, 0, HC), **oct8)
K.bevel(ram, 0.006, 2); P.append(ram)
ring = K.lathe("ramring", [(0.0, R0 + 0.128), (0.168, R0 + 0.128), (0.168, R0 + 0.146), (0.0, R0 + 0.146)], "cyan", axis="X", center=(0, 0, HC), **oct8)
P.append(ring)
boss = K.lathe("ramboss", [(0.0, R0 + 0.13), (0.138, R0 + 0.13), (0.138, R0 + 0.152), (0.112, R0 + 0.170), (0.0, R0 + 0.170)], "gold", axis="X", center=(0, 0, HC), **oct8)
K.bevel(boss, 0.004, 2); P.append(boss)

# ------------------------------------------------------------------ the rocket nozzle (-X): collar, cyan band, walled bell
N0 = XN - 0.025
collar = K.lathe("ncollar", [(0.0, N0 + 0.01), (0.170, N0 + 0.01), (0.170, N0 - 0.075), (0.0, N0 - 0.075)], "graphite", axis="X", center=(0, 0, HC), seg=24)
K.bevel(collar, 0.006, 2); P.append(collar)
band = K.lathe("nband", [(0.0, N0 - 0.070), (0.176, N0 - 0.070), (0.176, N0 - 0.098), (0.0, N0 - 0.098)], "cyan", axis="X", center=(0, 0, HC), seg=24)
P.append(band)
B0 = N0 - 0.092
bell = K.lathe("bell", [(0.150, B0), (0.160, B0 - 0.06), (0.183, B0 - 0.14), (0.214, B0 - 0.205), (0.216, B0 - 0.218), (0.198, B0 - 0.218),
                        (0.176, B0 - 0.165), (0.150, B0 - 0.105), (0.122, B0 - 0.055), (0.112, B0 - 0.025)], "graphite",
                axis="X", center=(0, 0, HC), seg=28, closed=True)
P.append(bell)
P.append(K.torus("lip", 0.208, 0.014, "gold", axis="X", center=(B0 - 0.214, 0, HC), seg=32, rseg=8))
throat = K.lathe("throat", [(0.0, B0 - 0.010), (0.128, B0 - 0.010), (0.128, B0 - 0.030), (0.06, B0 - 0.040), (0.0, B0 - 0.042)], "throat", axis="X", center=(0, 0, HC), seg=24)
P.append(throat)
# four swept rocket fins on the diagonals: white with a gold leading edge
for k in range(4):
    a = k * math.pi / 2 + math.pi / 4
    fin = K.prism("fin", [(N0 + 0.005, 0.150), (N0 + 0.005, 0.192), (B0 - 0.10, 0.282), (B0 - 0.215, 0.290), (B0 - 0.215, 0.262),
                          (B0 - 0.12, 0.215), (B0 - 0.04, 0.165)], "Y", -0.009, 0.009, "white")
    K.bevel(fin, 0.004, 2); K.bake_mods(fin)
    edge = K.prism("finedge", [(N0 + 0.004, 0.186), (N0 + 0.004, 0.200), (B0 - 0.10, 0.292), (B0 - 0.222, 0.300), (B0 - 0.222, 0.282), (B0 - 0.10, 0.274)],
                   "Y", -0.012, 0.012, "gold")
    K.bevel(edge, 0.003, 1); K.bake_mods(edge)
    for o in (fin, edge):
        o.rotation_euler = (a - math.pi / 2, 0, 0); o.location = (0, 0, HC); P.append(o)

# ------------------------------------------------------------------ sun cores on both flanks of the graphite core
for sy in (1, -1):
    sock = K.cyl("sock", 0.140, 0.134, sy * 0.180, sy * 0.222, "graphite", axis="Y", center=(0, 0, HC), seg=32)
    K.bevel(sock, 0.004, 2); P.append(sock)
    P.append(K.lathe("sunrim", [(0.0, sy * 0.200), (0.108, sy * 0.200), (0.106, sy * 0.228), (0.0, sy * 0.228)], "amber", axis="Y", center=(0, 0, HC), seg=32))
    P.append(K.lathe("sun", [(0.078, sy * 0.220), (0.076, sy * 0.232), (0.052, sy * 0.242), (0.0, sy * 0.246)], "core", axis="Y", center=(0, 0, HC), seg=32))
    P.append(K.torus("sunring", 0.118, 0.017, "gold", axis="Y", center=(0, sy * 0.224, HC), seg=40, rseg=10))
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 4
        long = k % 2 == 0
        r0, r1, hw = 0.128, (0.226 if long else 0.172), (0.20 if long else 0.17)
        tip = (math.cos(a) * r1, math.sin(a) * r1)
        l = (math.cos(a + hw) * r0, math.sin(a + hw) * r0); r = (math.cos(a - hw) * r0, math.sin(a - hw) * r0)
        ray = K.prism("ray", [(p[0], p[1] + HC) for p in (r, tip, l)], "Y", sy * 0.200, sy * 0.216, "gold")
        K.bevel(ray, 0.0025, 1); P.append(ray)

# ------------------------------------------------------------------ the reactor vent on top of the core (cyan under gold slats)
P.append(K.box("vent", (0.30, 0.13, 0.02), (0, 0, HC + 0.234), "cyan"))
for k in range(6):
    s = K.box("slat", (0.018, 0.15, 0.018), (-0.125 + k * 0.05, 0, HC + 0.244), "gold"); K.bevel(s, 0.003, 1); P.append(s)

K.finish(P, "DawnbreakerHammer", detail=0.010, frame="hammer", res=2048, view="hammer", emit_strength=3.0)
