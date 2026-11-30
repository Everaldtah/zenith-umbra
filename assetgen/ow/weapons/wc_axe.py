"""Tomoe's great axe (prop_tomoe_axe) - "the Crescent Empress": a white-lacquer crescent blade with a steel bevel and a
teal-glowing edge, gold filigree, a turquoise gem on the bridge, a small reversed crescent at the back, gold crown horns
and a spear finial (her circlet's brass horns), a crimson-wrapped white haft with gold bands and a gold pommel.

    blender -b --factory-startup -P wc_axe.py -- <out.glb> <preview.png> [fast]

Frame (axe): pommel at the origin, haft up glTF +Y (Blender +Z), the crescent head at the top with its cutting edge on
+X. ~1.5 m.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wc_kit as K


def lin(h, s=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(s * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)


K.init({
    "white":  ((0.88, 0.865, 0.83),  0.30, 0.0, None),
    "gold":   ((0.80, 0.53, 0.17),   0.27, 1.0, None),
    "steel":  ((0.74, 0.86, 0.88),   0.28, 0.85, None),
    "wrap":   ((0.20, 0.018, 0.028), 0.68, 0.0, None),
    "gem":    ((0.18, 0.80, 0.76),   0.12, 0.0, (lin("#2fd9c9", 0.55), 1)),
    "glow":   ((0.62, 1.0, 0.94),    0.20, 0.0, (lin("#5ff2e0"), 1)),
})
P = []
ZC = 1.130                    # the head's centre on the haft
TOP = 1.50

# ------------------------------------------------------------------ haft, wraps, bands, pommel
pom = K.lathe("pommel", [(0.0, 0.0), (0.014, 0.002), (0.034, 0.020), (0.042, 0.042), (0.036, 0.060), (0.030, 0.072), (0.0, 0.072)], "gold", seg=16)
K.bevel(pom, 0.003, 2); P.append(pom)
# a turquoise gem in a gold bezel, on the pommel's foot... and a ring of four small gems round its widest point
P.append(K.lathe("pgem", [(0.0, -0.006), (0.012, -0.004), (0.016, 0.006), (0.0, 0.006)], "gem", seg=12))
for k in range(4):
    a = k * math.pi / 2
    g = K.lathe("pstud", [(0.0, 0.0), (0.009, 0.0), (0.007, 0.006), (0.0, 0.008)], "gem", axis="X", seg=10)
    K.bake_mods(g); g.rotation_euler = (0, 0, a); g.location = (0, 0, 0.042)
    g.data.transform(__import__("mathutils").Matrix.Translation((0.038, 0, 0)))
    P.append(g)


def wraps(name, z0, z1, r_in, r_out, step):
    prof = []
    n = max(1, int(round((z1 - z0) / step)))
    s = (z1 - z0) / n
    for i in range(n):
        a = z0 + i * s
        prof += [(r_in, a), (r_out, a + s * 0.25), (r_out, a + s * 0.75)]
    prof.append((r_in, z1))
    return K.lathe(name, [(0.0, z0)] + prof + [(0.0, z1)], "wrap", seg=14)


P.append(wraps("grip_lo", 0.080, 0.420, 0.0255, 0.0300, 0.030))
P.append(wraps("grip_hi", 0.700, 0.840, 0.0255, 0.0300, 0.030))
haft = K.lathe("haft", [(0.0, 0.40), (0.0265, 0.40), (0.0255, 0.90), (0.024, ZC + 0.24), (0.0, ZC + 0.24)], "white", seg=16)
P.append(haft)
for z0, z1, r in ((0.068, 0.086, 0.036), (0.416, 0.438, 0.035), (0.600, 0.640, 0.033), (0.690, 0.706, 0.033), (0.836, 0.852, 0.033)):
    b = K.lathe("band", [(0.0, z0), (r - 0.004, z0), (r, z0 + 0.004), (r, z1 - 0.004), (r - 0.004, z1), (0.0, z1)], "gold", seg=16)
    P.append(b)
# turquoise studs round the middle band
for k in range(4):
    g = K.lathe("hstud", [(0.0, 0.0), (0.008, 0.0), (0.006, 0.005), (0.0, 0.007)], "gem", axis="X", seg=10)
    K.bake_mods(g)
    g.data.transform(__import__("mathutils").Matrix.Translation((0.031, 0, 0.62)))
    g.rotation_euler = (0, 0, k * math.pi / 2 + math.pi / 4); P.append(g)

# ------------------------------------------------------------------ the socket (gold) round the haft at the head
sock = K.lathe("socket", [(0.0, ZC - 0.20), (0.028, ZC - 0.20), (0.036, ZC - 0.185), (0.031, ZC - 0.16), (0.033, ZC + 0.14),
                          (0.040, ZC + 0.165), (0.036, ZC + 0.185), (0.0, ZC + 0.185)], "gold", seg=16)
K.bevel(sock, 0.002, 1); P.append(sock)
# spear finial: a flat diamond point
fin = K.lathe("finial", [(0.0, ZC + 0.18), (0.030, ZC + 0.20), (0.046, ZC + 0.255), (0.0, TOP)], "gold", seg=4, phase=0.0, scale_uv=(1.0, 0.42))
K.bevel(fin, 0.002, 1); P.append(fin)
P.append(K.torus("fring", 0.030, 0.007, "gem", center=(0, 0, ZC + 0.196), seg=16, rseg=6))
# crown horns: two gold horns curving up and out of the socket (her circlet's brass horns), across the blade (+-Y)
for sy in (1, -1):
    pts = [(0, sy * 0.02, ZC + 0.12), (0, sy * 0.055, ZC + 0.16), (0, sy * 0.085, ZC + 0.22), (0, sy * 0.090, ZC + 0.29), (0, sy * 0.075, ZC + 0.34)]
    pts = K.catmull(pts, 4)
    rad = [0.017 * (1 - i / (len(pts) - 1)) ** 0.8 + 0.0015 for i in range(len(pts))]
    P.append(K.tube("horn", pts, rad, "gold", seg=8))

# ------------------------------------------------------------------ the crescent blade (XZ plane, thickness on Y)
U = (0.088, 0.300); D = (0.058, -0.338)
OUTER = [U, (0.18, 0.265), (0.275, 0.165), (0.330, 0.030), (0.323, -0.090), (0.281, -0.200), (0.192, -0.290), (0.102, -0.334), D]
INNER = [D, (0.102, -0.288), (0.146, -0.200), (0.166, -0.080), (0.166, 0.060), (0.149, 0.170), (0.122, 0.248), U]
outer = K.catmull(OUTER, 7)
inner = K.catmull(INNER, 7)
outline = outer + inner[1:-1]
T = 0.014
blade = K.prism("blade", [(x, z + ZC) for x, z in outline], "Y", -T, T, "white")
K.bevel(blade, 0.004, 2); P.append(blade)
taper = lambda t: min(1.0, 0.25 + 3.0 * min(t, 1 - t))
SEC = [(-0.032, -0.0165), (-0.004, -0.0165), (0.026, -0.0016), (0.026, 0.0016), (-0.004, 0.0165), (-0.032, 0.0165)]
oz = [(x, z + ZC) for x, z in outer]
iz = [(x, z + ZC) for x, z in inner]
P.append(K.edge_strip("bevel", oz, "Y", SEC, "steel", scale=taper))
P.append(K.edge_strip("edge", oz, "Y", [(0.021, -0.0030), (0.037, -0.0011), (0.037, 0.0011), (0.021, 0.0030)], "glow", scale=taper))


def curl(p, heading, r0, turn, n=34, ds=0.0042, shrink=0.955):
    """a spiral scroll starting at p going along `heading`, curling left (turn=1) or right (-1)"""
    pts = [p]; x, z = p; h = heading; r = r0
    for _ in range(n):
        h += turn * ds / r; x += math.cos(h) * ds; z += math.sin(h) * ds; r *= shrink
        pts.append((x, z))
    return pts


MID = K.catmull([(0.128, 0.262), (0.196, 0.205), (0.232, 0.110), (0.244, 0.0), (0.232, -0.110), (0.196, -0.215), (0.132, -0.292)], 6)
h_top = math.atan2(MID[0][1] - MID[1][1], MID[0][0] - MID[1][0])
h_bot = math.atan2(MID[-1][1] - MID[-2][1], MID[-1][0] - MID[-2][0])
vine = list(reversed(curl(MID[0], h_top, 0.030, 1)))[:-1] + MID + curl(MID[-1], h_bot, 0.030, -1)[1:]
# gold filigree: a trim line inside the steel band, a rim on the inner (concave) edge, a scrolled vine down the middle
for sy in (1, -1):
    P.append(K.edge_strip("trim", oz, "Y", [(-0.042, -0.0022), (-0.032, -0.0022), (-0.032, 0.0022), (-0.042, 0.0022)], "gold",
                          scale=taper, depth0=sy * 0.0165))
    P.append(K.edge_strip("irim", iz, "Y", [(-0.013, -0.0022), (0.002, -0.0022), (0.002, 0.0022), (-0.013, 0.0022)], "gold",
                          scale=taper, depth0=sy * 0.0140))
    P.append(K.ribbon("vine", [(x, z + ZC) for x, z in vine], "Y", sy * 0.0125, sy * 0.0172, -0.0055, 0.0055, "gold"))
    # wave curls off the vine, out toward the edge, above and below the middle
    for sz in (1, -1):
        base = (0.236, sz * 0.085)
        c = curl(base, math.radians(10 * sz), 0.022, sz, n=26, ds=0.0040, shrink=0.94)
        P.append(K.ribbon("wave", [(x, z + ZC) for x, z in c], "Y", sy * 0.0125, sy * 0.0168, -0.0040, 0.0040, "gold"))
    # a turquoise diamond on a gold lozenge in the middle of the vine
    lz = K.prism("lozenge", [(0.244, ZC - 0.040), (0.268, ZC), (0.244, ZC + 0.040), (0.220, ZC)], "Y", sy * 0.012, sy * 0.0185, "gold")
    K.bevel(lz, 0.002, 1); P.append(lz)
    P.append(K.lathe("dgem", [(0.017, sy * 0.016), (0.015, sy * 0.021), (0.0, sy * 0.026)], "gem", axis="Y", center=(0.244, 0, ZC), seg=4,
                     scale_uv=(0.7, 1.0)))

# ------------------------------------------------------------------ the bridge from the socket to the crescent, a gem on it
BR = [(0.018, -0.088), (0.075, -0.064), (0.125, -0.060), (0.170, -0.078), (0.170, 0.078), (0.125, 0.060), (0.075, 0.064), (0.018, 0.088)]
br = K.prism("bridge", [(x, z + ZC) for x, z in BR], "Y", -0.019, 0.019, "gold")
K.bevel(br, 0.004, 2); P.append(br)
for sy in (1, -1):
    inner_br = [(0.044, -0.060), (0.080, -0.046), (0.120, -0.043), (0.150, -0.056), (0.150, 0.056), (0.120, 0.043), (0.080, 0.046), (0.044, 0.060)]
    pl = K.prism("bplate", [(x, z + ZC) for x, z in inner_br], "Y", sy * 0.017, sy * 0.023, "white")
    K.bevel(pl, 0.003, 2); P.append(pl)
    P.append(K.torus("bezel", 0.034, 0.0072, "gold", axis="Y", center=(0.098, sy * 0.024, ZC), seg=24, rseg=8))
    P.append(K.lathe("gem", [(0.030, sy * 0.016), (0.030, sy * 0.026), (0.022, sy * 0.035), (0.009, sy * 0.039), (0.0, sy * 0.040)], "gem",
                     axis="Y", center=(0.098, 0, ZC), seg=12))

# ------------------------------------------------------------------ the reversed crescent at the back (-X): a small moon
# the region inside circle C1 and outside circle C2: a thin crescent whose horns sweep back (-X), its belly on the socket
C1, R1, C2, R2 = (-0.178, 0.0), 0.150, (-0.226, 0.0), 0.150
xi = (R1 ** 2 - R2 ** 2 + C2[0] ** 2 - C1[0] ** 2) / (2 * (C2[0] - C1[0]))
zi = math.sqrt(R1 ** 2 - (xi - C1[0]) ** 2)
a1 = math.atan2(zi, xi - C1[0]); a2 = math.atan2(zi, xi - C2[0])
N = 18
outer_b = [(C1[0] + R1 * math.cos(a1 - 2 * a1 * i / N), C1[1] + R1 * math.sin(a1 - 2 * a1 * i / N)) for i in range(N + 1)]   # top -> bottom, convex to +X
inner_b = [(C2[0] + R2 * math.cos(-a2 + 2 * a2 * i / N), C2[1] + R2 * math.sin(-a2 + 2 * a2 * i / N)) for i in range(N + 1)]  # bottom -> top
# the belly reaches into the socket so it is seated
outer_b = [(x + 0.022 * max(0.0, 1 - abs(z) / 0.06) ** 2, z) for x, z in outer_b]
bo = outer_b + inner_b[1:-1]
back = K.prism("back", [(x, z + ZC) for x, z in bo], "Y", -0.011, 0.011, "white")
K.bevel(back, 0.0035, 2); P.append(back)
# its steel edge on the concave (back) side, a gold line along the belly
P.append(K.edge_strip("bedge", [(x, z + ZC) for x, z in inner_b], "Y", [(-0.012, -0.0125), (0.006, -0.0013), (0.006, 0.0013), (-0.012, 0.0125)],
                      "steel", scale=lambda t: min(1.0, 0.25 + 3.0 * min(t, 1 - t))))
P.append(K.edge_strip("bglow", [(x, z + ZC) for x, z in inner_b], "Y", [(0.003, -0.0022), (0.012, -0.0008), (0.012, 0.0008), (0.003, 0.0022)],
                      "glow", scale=lambda t: min(1.0, 0.25 + 3.0 * min(t, 1 - t))))
for sy in (1, -1):
    P.append(K.edge_strip("btrim", [(x, z + ZC) for x, z in outer_b[2:-2]], "Y", [(-0.014, -0.0022), (-0.005, -0.0022), (-0.005, 0.0022), (-0.014, 0.0022)],
                          "gold", depth0=sy * 0.0105, scale=lambda t: min(1.0, 0.4 + 3.0 * min(t, 1 - t))))
# a ring of turquoise studs round the socket, above and below the head
for zz in (ZC - 0.150, ZC + 0.120):
    for k in range(4):
        g = K.lathe("sstud", [(0.0, 0.0), (0.0075, 0.0), (0.0055, 0.0045), (0.0, 0.006)], "gem", axis="X", seg=10)
        K.bake_mods(g)
        g.data.transform(__import__("mathutils").Matrix.Translation((0.031, 0, zz)))
        g.rotation_euler = (0, 0, k * math.pi / 2 + math.pi / 4); P.append(g)

K.finish(P, "CrescentGreatAxe", detail=0.005, frame="axe", res=2048, view="axe", emit_strength=3.0)
