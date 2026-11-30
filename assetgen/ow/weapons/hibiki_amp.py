"""prop_hibiki_amp - the Subwoofer Blaster of Hibiki, "The Street Frequency" (support DJ on mag-skates).

    blender -b --factory-startup -P hibiki_amp.py -- <out.glb> <preview.png> <preview_side.png> [--draft]

Strapped along his right forearm: a white shell over a graphite chassis (a gold seam between, gold racing stripes on
the chassis, a gold cuff at the back and a gold collar at the can) with a trough for the forearm (graphite padding,
two graphite straps with gold buckles, a grip block for the fist at the origin), an equaliser strip of glowing cyan
bars on top in a gold tray, headphone-cup ports on the flanks (his gold-and-cyan headphones); in front the round
subwoofer can: white shell, gold bands, a cyan glow line, a gold trim on the
baffle, and the woofer - graphite cone with ridges, a glowing cyan dust cap - which is a SEPARATE object `cone`
(origin on the speaker axis at the cone's rim, so the game can pump it along +Z per shot). Everything else is `body`.
Both share the one baked material.

Frame (gun, after Hammer.ts buildSonicAmp, L = 1.82 m): grip block at the origin, housing centred ~0.06 L forward,
speaker axis at y = -0.028 L, the baffle round z = 0.17 L, muzzle facing glTF +Z, top +Y.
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
    "white":    (hexlin("#f2f4f7"),            0.32, 0.0,  None),
    "gold":     (hexlin("#e3ad45"),            0.27, 1.0,  None),
    "graphite": (hexlin("#1f232d"),            0.50, 0.15, None),
    "rubber":   (hexlin("#121419"),            0.72, 0.0,  None),
    "conemat":  (hexlin("#2b303c"),            0.42, 0.30, None),
    "glow":     (hexlin("#6fe3ff"),            0.25, 0.0,  (hexlin("#39d6ff"), 2.2)),
})
L = 1.82
CY = -0.028 * L          # speaker axis height (-0.051)
B = []                   # body parts
C = []                   # cone parts

# ------------------------------------------------------------------ the housing along the forearm, with the arm trough
def rrect(hw, y0, y1, r, n=4):
    """a rounded rectangle (x, y), corners of radius r"""
    pts = []
    for cx, cy, a0 in ((hw - r, y1 - r, 0), (-hw + r, y1 - r, 90), (-hw + r, y0 + r, 180), (hw - r, y0 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


HW = 0.066
TROUGH = lambda: K.cyl("trough", 0.050, 0.050, -0.12, 0.060, "graphite", 40, M=T(0, 0.006, 0))
shell = K.prism("shell", [(-0.080, 0.016), (0.262, 0.016), (0.262, -0.073), (-0.080, -0.073)], "x", -HW, HW, "white")
K.boolean(shell, TROUGH(), transfer=True)
K.bevel(shell, 0.007, 3); B.append(shell)
chassis = K.prism("chassis", [(-0.076, -0.066), (0.262, -0.066), (0.262, -0.118), (-0.076, -0.118)], "x",
                  -(HW - 0.004), HW - 0.004, "graphite")
K.bevel(chassis, 0.005, 2); B.append(chassis)
seam = K.prism("seam", [(-0.074, -0.0755), (0.258, -0.0755), (0.258, -0.0700), (-0.074, -0.0700)], "x", -(HW + 0.0006), HW + 0.0006, "gold")
B.append(seam)
cuff = K.outline_ring("cuff", rrect(HW + 0.0025, -0.1205, 0.0185, 0.010), 0.0, 0.0065, "z", -0.086, -0.074, "gold")
K.boolean(cuff, TROUGH()); K.bevel(cuff, 0.0012, 1); B.append(cuff)
collar = K.outline_ring("collar", rrect(HW + 0.0035, -0.1215, 0.0195, 0.011), 0.0, 0.0075, "z", 0.232, 0.246, "gold")
K.bevel(collar, 0.0012, 1); B.append(collar)
grip = K.box("grip", (0.028, 0.074, 0.040), (0, -0.010, 0.0), "graphite"); K.bevel(grip, 0.006, 2); B.append(grip)
for zc in (-0.058, -0.028):         # straps over the forearm, gold buckles on top
    strap = K.lathe("strap", [(zc - 0.008, 0.0535), (zc - 0.008, 0.0590), (zc + 0.008, 0.0590), (zc + 0.008, 0.0535)], "graphite",
                    28, M=T(0, 0.006, 0), loop=True, arc=(-16, 196))
    K.bevel(strap, 0.0015, 1); B.append(strap)
    bk = K.box("buckle", (0.024, 0.006, 0.020), (0.0, 0.006 + 0.0608, zc), "gold"); K.bevel(bk, 0.0015, 1); B.append(bk)
    bar = K.box("bucklebar", (0.016, 0.004, 0.006), (0.0, 0.006 + 0.0645, zc), "white"); B.append(bar)
for sx in (-1, 1):
    # gold racing stripes on the graphite chassis (his jacket's stripes)
    for dy in (0.0, -0.011):
        st = K.prism("stripe", [(-0.060, -0.1035 + dy), (0.236, -0.0905 + dy), (0.236, -0.0855 + dy), (-0.060, -0.0985 + dy)], "x",
                     sx * (HW - 0.0048), sx * (HW - 0.0026), "gold")
        B.append(st)
    # headphone-cup ports: a gold ring, a graphite cup, a cyan glow ring (his headphones)
    P0 = T(0, -0.031, 0.165)
    B.append(K.lathe("cup", [(sx * (HW - 0.002), 0.0), (sx * (HW - 0.002), 0.026), (sx * (HW + 0.004), 0.025),
                             (sx * (HW + 0.0065), 0.021), (sx * (HW + 0.0065), 0.0)], "graphite", 32, axis="x", M=P0))
    B.append(K.torus("cupring", 0.0262, 0.0042, "gold", 32, 6, axis="x", M=P0 @ T(sx * (HW + 0.002), 0, 0)))
    B.append(K.torus("cupglow", 0.0135, 0.0022, "glow", 28, 5, axis="x", M=P0 @ T(sx * (HW + 0.0066), 0, 0)))
    B.append(K.sphere("cupdot", 0.0055, (sx * (HW + 0.0066), 0, 0), "gold", 12, 6, M=P0, scale=(0.5, 1, 1)))

# ------------------------------------------------------------------ the equaliser strip on top: a gold tray of glowing bars
tray = K.box("tray", (0.086, 0.012, 0.150), (0, 0.022, 0.143), "gold"); K.bevel(tray, 0.002, 2); B.append(tray)
inset = K.box("inset", (0.074, 0.012, 0.138), (0, 0.025, 0.143), "graphite"); B.append(inset)
HEIGHTS = [3, 4, 5, 3, 2, 4, 5, 4, 2]
for k, n in enumerate(HEIGHTS):
    z = 0.0805 + k * 0.0145 + 0.004
    for j in range(n):
        y0 = 0.0315 + j * 0.0072
        B.append(K.box("eq", (0.050, 0.0050, 0.008), (0, y0 + 0.0025, z), "glow"))

# ------------------------------------------------------------------ the subwoofer can: white shell, gold bands, glow line, baffle
Z0 = 0.244               # can back face
can = K.lathe("can", [(Z0, 0.0), (Z0, 0.0925), (Z0 + 0.0012, 0.0968), (Z0 + 0.0040, 0.0996), (Z0 + 0.0080, 0.1010), (Z0 + 0.014, 0.1017), (Z0 + 0.070, 0.105), (Z0 + 0.086, 0.110),
                      (Z0 + 0.102, 0.1115), (Z0 + 0.108, 0.1075), (Z0 + 0.108, 0.0965), (Z0 + 0.102, 0.0905), (Z0 + 0.096, 0.0870),
                      (Z0 + 0.060, 0.0850), (Z0 + 0.056, 0.0800), (Z0 + 0.056, 0.0)], "white", 56, M=T(0, CY, 0))
B.append(can)
B.append(K.torus("canband", 0.1002, 0.0048, "gold", 56, 6, M=T(0, CY, Z0 + 0.010)))
B.append(K.torus("canglow", 0.1046, 0.0026, "glow", 56, 5, M=T(0, CY, Z0 + 0.052)))
B.append(K.torus("baffletrim", 0.1012, 0.0058, "gold", 56, 8, M=T(0, CY, Z0 + 0.1065)))
B.append(K.tube("liner", 0.0826, 0.0858, Z0 + 0.057, Z0 + 0.098, "graphite", 48, M=T(0, CY, 0)))
B.append(K.cyl("floor", 0.0835, 0.0835, Z0 + 0.0555, Z0 + 0.0585, "graphite", 48, M=T(0, CY, 0)))
B.append(K.torus("surround", 0.0815, 0.0058, "rubber", 48, 8, M=T(0, CY, Z0 + 0.0925)))
for k in range(6):       # gold bolts on the baffle face
    B.append(K.sphere("bolt", 0.0040, (0.0918, 0, Z0 + 0.1040), "gold", 8, 4, M=T(0, CY, 0) @ Rz(30 + 60 * k)))

# ------------------------------------------------------------------ the woofer cone (separate object): ridged cone, glowing dust cap
ZR = Z0 + 0.0935          # the cone's rim plane (its origin)
front = [(0.0790, 0.0), (0.0700, -0.0045), (0.0660, -0.0040), (0.0620, -0.0062), (0.0520, -0.0110), (0.0480, -0.0105),
         (0.0440, -0.0128), (0.0315, -0.0195)]
prof = [(ZR + dz, r) for r, dz in front] + [(ZR + dz - 0.0032, r) for r, dz in front[::-1]]
C.append(K.lathe("conebody", prof, "conemat", 48, M=T(0, CY, 0), loop=True))
C.append(K.lathe("dustcap", [(ZR - 0.021, 0.0), (ZR - 0.021, 0.0318), (ZR - 0.0165, 0.0290), (ZR - 0.0125, 0.0225),
                            (ZR - 0.0100, 0.0125), (ZR - 0.0092, 0.0)], "glow", 40, M=T(0, CY, 0)))
C.append(K.torus("capring", 0.0318, 0.0022, "gold", 40, 5, M=T(0, CY, ZR - 0.0195)))

# ------------------------------------------------------------------ finish
OUTDIR = os.path.dirname(OUT)
objs, stats, (mn, mx) = K.finish({"body": B, "cone": C}, OUT, PREV, SIDE, res=2048, tag="hibiki_amp",
                                 origins={"cone": (0.0, CY, ZR)},
                                 maps_dir=os.path.join(os.path.dirname(os.path.dirname(OUTDIR)), "work", "weapon_maps", "prop_hibiki_amp"),
                                 edge_r=0.003, ao_dist=0.018, emit_strength=3.0, samples=48, cam_dir=(0.55, -0.62, 0.30), sharp_angle=30,
                                 draft=DRAFT)
print("CONE origin (glTF)", (0.0, round(CY, 4), round(ZR, 4)))
