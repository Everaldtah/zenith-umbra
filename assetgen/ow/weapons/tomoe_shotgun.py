"""prop_tomoe_shotgun - the Crownfire Scattergun of Tomoe, "The Crescent Empress" (tank).

    blender -b --factory-startup -P tomoe_shotgun.py -- <out.glb> <preview.png> <preview_side.png> [--draft]

Her armour's design language: white lacquer plates edged in gold filigree, turquoise gems, a sky-blue / teal glow
(#5ff2e0). A short, heavy pump scattergun: a stepped octagonal white barrel with gold bands, a flared gold crown muzzle
(eight crown points, orbs on the tall ones, gems on the band, a glowing bore), a glowing turquoise magazine / pump tube
under it with a gold-ringed white pump grip, a crown rear sight, glowing shell windows in the gold-edged receiver plates,
her crescent moon in gold, a short stock with a crescent-moon butt and a gem in a gold bezel.

Frame (gun): the fist / grip at the origin, muzzle on glTF +Z, top +Y, the pistol grip hanging down -Y. Metres, for a
2.0 m hero: ~0.69 m long.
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
    #  name      base colour (linear)        rough  metal  emission (colour, strength)
    "white":   (hexlin("#f1eee6"),            0.30, 0.0,  None),
    "gold":    (hexlin("#e0a845"),            0.26, 1.0,  None),
    "navy":    (hexlin("#1f2a3d"),            0.55, 0.0,  None),
    "gem":     (hexlin("#38e0cf"),            0.12, 0.0,  (hexlin("#2fd9c9"), 1.1)),
    "glow":    (hexlin("#d8fffb"),            0.20, 0.0,  (hexlin("#5ff2e0"), 3.0)),
})
P = []
BY = 0.070          # barrel axis height
PY = 0.0165         # pump tube axis height

# ------------------------------------------------------------------ receiver: a white lacquer plate edged in gold
REC = [(-0.064, 0.030), (-0.064, 0.080), (-0.050, 0.099), (-0.012, 0.107), (0.070, 0.105), (0.124, 0.102),
       (0.150, 0.090), (0.157, 0.072), (0.157, 0.016), (0.140, 0.020), (0.100, 0.026)]
HW = 0.028
rec = K.prism("receiver", REC, "x", -HW, HW, "white")
for sx in (-1, 1):   # the shell windows (a navy pocket each side)
    c = K.box("port", (0.016, 0.034, 0.062), (sx * HW, 0.055, 0.083), "navy")
    K.boolean(rec, c, transfer=True)
K.bevel(rec, 0.0045, 3); P.append(rec)
# the navy lower frame under the white shell (trigger housing, the tube's seat)
LOW = [(-0.056, 0.034), (0.150, 0.034), (0.150, 0.004), (0.138, -0.010), (0.090, -0.010), (0.078, 0.004),
       (-0.030, 0.004), (-0.050, 0.010)]
low = K.prism("lowframe", LOW, "x", -0.0245, 0.0245, "navy")
K.bevel(low, 0.003, 2); P.append(low)
for sx in (-1, 1):
    x0, x1 = sx * (HW - 0.0006), sx * (HW + 0.0012)
    P.append(K.outline_ring("filigree", REC, 0.0048, 0.0074, "x", x0, x1, "gold"))
    P.append(K.cyl("shell", 0.0095, 0.0095, 0.058, 0.108, "glow", 16, M=T(sx * (HW - 0.0092), 0.055, 0)))
    WIN = [(0.052, 0.038), (0.114, 0.038), (0.114, 0.072), (0.052, 0.072)]
    P.append(K.outline_ring("portframe", WIN, -0.0034, 0.0, "x", x0, x1, "gold"))
    # her crescent moon (gold) with a turquoise gem in its bite, on the rear of the receiver plate
    cres = K.prism("crescent", [(z - 0.026, y + 0.056) for z, y in K.crescent(0.020, 0.0162, 0.009, 28, rot=30)], "x",
                   sx * (HW - 0.0006), sx * (HW + 0.0016), "gold")
    K.bevel(cres, 0.0006, 1); P.append(cres)
    P.append(K.sphere("gem", 0.0055, (sx * (HW + 0.0004), 0.0605, -0.0182), "gem", 12, 6, scale=(0.55, 1, 1)))
# a gold crown ridge along the top of the receiver
ridge = K.prism("ridge", [(-0.046, 0.096), (0.122, 0.096), (0.122, 0.105), (0.070, 0.108), (-0.012, 0.110), (-0.046, 0.1025)],
                "x", -0.006, 0.006, "gold")
K.bevel(ridge, 0.0015, 1); P.append(ridge)

# ------------------------------------------------------------------ the stepped octagonal barrel, gold bands, front sight
def octa(name, prof, mat, bev):
    o = K.lathe(name, prof, mat, 8, phase=22.5, M=T(0, BY, 0)); K.bevel(o, bev, 2); return o


P.append(octa("barrel", [(0.150, 0.0), (0.150, 0.029), (0.394, 0.029), (0.394, 0.0)], "white", 0.003))
P.append(octa("shroud", [(0.146, 0.0), (0.146, 0.0365), (0.250, 0.0365), (0.262, 0.031), (0.262, 0.0)], "white", 0.0035))
for z0, z1, r in ((0.150, 0.162, 0.0392), (0.236, 0.248, 0.0392), (0.352, 0.362, 0.0318)):
    P.append(octa("band", [(z0, 0.0), (z0, r), (z1, r), (z1, 0.0)], "gold", 0.0014))
fs = K.prism("frontsight", [(0.364, 0.0), (0.382, 0.0), (0.378, 0.010), (0.368, 0.012)], "x", -0.0035, 0.0035, "gold",
             M=T(0, BY + 0.0262, 0))
K.bevel(fs, 0.0008, 1); P.append(fs)

# ------------------------------------------------------------------ the crown muzzle (gold): a flared bell, a band, eight points
crown = K.lathe("crown", [(0.386, 0.0), (0.386, 0.031), (0.398, 0.0335), (0.414, 0.039), (0.428, 0.0465), (0.437, 0.0515),
                          (0.452, 0.0525), (0.453, 0.0480), (0.446, 0.0440), (0.430, 0.0345), (0.420, 0.0270),
                          (0.416, 0.0225), (0.416, 0.0)], "gold", 40, M=T(0, BY, 0))
P.append(crown)
P.append(K.cyl("borelight", 0.0225, 0.0225, 0.414, 0.4185, "glow", 28, M=T(0, BY, 0)))
P.append(K.torus("lip", 0.0225, 0.0022, "gold", 32, 6, M=T(0, BY, 0.4180)))
for k in range(8):
    tall = k % 2 == 0
    h = 0.031 if tall else 0.019
    pts = [(-0.0135, 0.0), (0.0135, 0.0), (0.0045, h - 0.005), (0.0, h), (-0.0045, h - 0.005)]
    pivot = T(0, 0.050, 0.449) @ Rx(-14) @ T(0, -0.050, -0.449)
    M = T(0, BY, 0) @ Rz(k * 45) @ pivot @ T(0, 0, 0.449)
    pt = K.prism("point", pts, "y", 0.0478, 0.0525, "gold", M=M)
    K.bevel(pt, 0.0012, 1); P.append(pt)
    if tall:
        P.append(K.sphere("orb", 0.0056, (0, 0.0502, h + 0.003), "gold", 12, 6, M=M))
        P.append(K.sphere("crowngem", 0.0052, (0, 0.0530, 0.444), "gem", 12, 6, M=T(0, BY, 0) @ Rz(k * 45), scale=(1, 0.55, 1)))

# ------------------------------------------------------------------ the turquoise magazine / pump tube, pump grip, clamp
P.append(K.cyl("tube", 0.0150, 0.0150, 0.142, 0.372, "gem", 20, M=T(0, PY, 0)))
endcap = K.lathe("tubecap", [(0.366, 0.0), (0.366, 0.0185), (0.384, 0.0185), (0.392, 0.012), (0.392, 0.0)], "gold", 20, M=T(0, PY, 0))
K.bevel(endcap, 0.0012, 1); P.append(endcap)
clamp = K.prism("clamp", [(0.348, 0.004), (0.362, 0.004), (0.362, 0.074), (0.348, 0.074)], "x", -0.018, 0.018, "gold")
K.bevel(clamp, 0.002, 2); P.append(clamp)
z0 = 0.266
prof = [(z0, 0.0), (z0, 0.0205), (z0 + 0.004, 0.0238)]
for g in range(4):
    a = z0 + 0.016 + g * 0.0165
    prof += [(a, 0.0238), (a + 0.004, 0.0222), (a + 0.010, 0.0222), (a + 0.014, 0.0238)]
prof += [(z0 + 0.078, 0.0238), (z0 + 0.082, 0.0205), (z0 + 0.082, 0.0)]
P.append(K.lathe("pump", prof, "white", 24, M=T(0, PY, 0)))
for z in (z0 + 0.003, z0 + 0.079):
    P.append(K.torus("pumpring", 0.0238, 0.0036, "gold", 28, 6, M=T(0, PY, z)))

# ------------------------------------------------------------------ the crown rear sight (a crown when seen from behind)
CR = [(-0.027, 0.0), (0.027, 0.0), (0.027, 0.015), (0.0265, 0.038), (0.018, 0.022), (0.010, 0.031), (0.0, 0.046),
      (-0.010, 0.031), (-0.018, 0.022), (-0.0265, 0.038), (-0.027, 0.015)]
cs = K.prism("crownsight", CR, "z", 0.008, 0.020, "gold", M=T(0, 0.104, 0))
K.bevel(cs, 0.0014, 1); P.append(cs)
P.append(K.sphere("sightgem", 0.0058, (0, 0.1185, 0.0205), "gem", 12, 6, scale=(1, 1, 0.6)))
for sx in (-1, 1):
    P.append(K.sphere("sightorb", 0.0034, (sx * 0.0265, 0.1435, 0.014), "gold", 10, 5))
P.append(K.sphere("sightorb", 0.0038, (0, 0.1515, 0.014), "gold", 10, 5))

# ------------------------------------------------------------------ the short stock: a crescent-moon butt, gold plate, gem
STOCK = [(-0.040, 0.097), (-0.120, 0.091), (-0.188, 0.086), (-0.207, 0.092), (-0.204, 0.078), (-0.198, 0.058),
         (-0.1955, 0.036), (-0.198, 0.014), (-0.204, -0.004), (-0.209, -0.019), (-0.190, -0.015), (-0.120, 0.004),
         (-0.040, 0.014)]
SW = 0.0235
stock = K.prism("stock", STOCK, "x", -SW, SW, "white")
K.bevel(stock, 0.006, 3); P.append(stock)
CURVE = [(-0.207, 0.092), (-0.204, 0.078), (-0.198, 0.058), (-0.1955, 0.036), (-0.198, 0.014), (-0.204, -0.004), (-0.209, -0.019)]
BUTT = [(z - 0.0075, y) for z, y in CURVE] + [(z + 0.0035, y) for z, y in CURVE[::-1]]
butt = K.prism("butt", BUTT, "x", -(SW + 0.002), SW + 0.002, "gold")
K.bevel(butt, 0.0018, 2); P.append(butt)
SIDEP = [(-0.050, 0.088), (-0.120, 0.083), (-0.180, 0.079), (-0.188, 0.060), (-0.188, 0.012), (-0.180, -0.004),
         (-0.120, 0.012), (-0.050, 0.020)]
for sx in (-1, 1):
    P.append(K.outline_ring("stockfil", SIDEP, 0.0, 0.0026, "x", sx * (SW - 0.0006), sx * (SW + 0.0012), "gold"))
    dia = K.prism("bezel", [(-0.138, 0.034), (-0.120, 0.056), (-0.102, 0.036), (-0.120, 0.014)], "x", sx * (SW - 0.001), sx * (SW + 0.002), "gold")
    K.bevel(dia, 0.001, 1); P.append(dia)
    P.append(K.sphere("stockgem", 0.0092, (sx * (SW + 0.0012), 0.0352, -0.120), "gem", 14, 8, scale=(0.5, 1, 1)))

# ------------------------------------------------------------------ pistol grip (navy wrap), gold ferrule, ridges, pommel
GRIP = [(0.020, 0.010), (0.014, -0.020), (0.008, -0.045), (0.002, -0.070), (-0.006, -0.088), (-0.044, -0.082),
        (-0.034, -0.040), (-0.026, 0.010)]
grip = K.prism("grip", GRIP, "x", -0.0165, 0.0165, "navy")
K.bevel(grip, 0.005, 3); P.append(grip)
for zz, yy in ((0.012, -0.030), (0.006, -0.054)):
    r = K.prism("ridge", [(zz - 0.004, yy + 0.003), (zz + 0.0045, yy + 0.002), (zz + 0.004, yy - 0.004), (zz - 0.005, yy - 0.003)],
                "x", -0.0172, 0.0172, "gold")
    K.bevel(r, 0.0008, 1); P.append(r)
pom = K.prism("pommel", [(0.000, -0.084), (-0.002, -0.096), (-0.048, -0.090), (-0.046, -0.078)], "x", -0.0185, 0.0185, "gold")
K.bevel(pom, 0.002, 2); P.append(pom)
fer = K.prism("ferrule", [(0.022, 0.010), (0.019, -0.004), (-0.029, -0.004), (-0.028, 0.010)], "x", -0.0180, 0.0180, "gold")
K.bevel(fer, 0.0015, 1); P.append(fer)
GUARD = [(0.018, 0.008), (0.082, 0.008), (0.088, -0.004), (0.080, -0.030), (0.024, -0.036), (0.016, -0.028),
         (0.024, -0.029), (0.074, -0.024), (0.079, -0.006), (0.074, 0.000), (0.018, 0.000)]
guard = K.prism("guard", GUARD, "x", -0.005, 0.005, "gold")
K.bevel(guard, 0.0012, 1); P.append(guard)
trig = K.prism("trigger", [(0.042, 0.006), (0.034, -0.004), (0.032, -0.020), (0.038, -0.022), (0.040, -0.008), (0.048, 0.000)],
               "x", -0.003, 0.003, "gold")
K.bevel(trig, 0.0008, 1); P.append(trig)

# ------------------------------------------------------------------ finish
OUTDIR = os.path.dirname(OUT)
K.finish({"body": P}, OUT, PREV, SIDE, res=2048, tag="tomoe_shotgun",
         maps_dir=os.path.join(os.path.dirname(os.path.dirname(OUTDIR)), "work", "weapon_maps", "prop_tomoe_shotgun"),
         edge_r=0.0025, ao_dist=0.014, emit_strength=3.0, samples=48, draft=DRAFT)
