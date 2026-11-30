"""prop_gantetsu_hinoko_v3 / prop_gantetsu_hanabi_v3 - Gantetsu "The Iron Yokozuna"'s twin rotary chainguns, built like
black-lacquer festival drums (taiko).

    blender -b --factory-startup -P gantetsu_chaingun.py -- <out.glb> <preview.png> <preview_side.png> <jade|amber> [--draft]

Hinoko (left fist) = jade accent #2fd3b8, Hanabi (right fist) = amber accent #ffb84a; everything else is shared.
The receiver is a taiko: a barrel-bellied black-lacquer drum with gold rims and rings of gold tacks (byou), a cream
drumhead at the back painted with the accent mitsudomoe, an accent waist band, flame-shaped ember vents (#ff7a1f)
glowing in its flanks. In front of it a finned heat sink with a glowing ember core, then the spinning six-barrel
cluster with gold rings. A drum magazine under the receiver (mitsudomoe on both faces), a red-wrapped pistol grip,
a carry handle on top.

Frame (gun): the fist on the pistol grip at the origin, muzzle on glTF +Z, top +Y, grip hanging down -Y. Metres for a
2.4 m hero: 1.05 m long. The front 37.5 % of the length is ONLY the barrel cluster (it spins about x = 0, y = +0.205).
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wkit as K
from wkit import T, Rx, Ry, Rz, Sc, hexlin

args = sys.argv[sys.argv.index("--") + 1:]
DRAFT = "--draft" in args
args = [a for a in args if a != "--draft"]
OUT = os.path.abspath(args[0]); PREV = os.path.abspath(args[1]); SIDE = os.path.abspath(args[2])
ACCENT = args[3] if len(args) > 3 else "jade"
ACC = {"jade": "#2fd3b8", "amber": "#ffb84a"}[ACCENT]

K.init({
    #  name      base colour (linear)        rough  metal  emission (colour, strength)
    "lacquer": (hexlin("#17121b"),            0.22, 0.0,  None),
    "gold":    (hexlin("#e2a443"),            0.28, 1.0,  None),
    "steel":   (hexlin("#4a4e58"),            0.34, 1.0,  None),
    "skin":    (hexlin("#eadfc4"),            0.62, 0.0,  None),
    "accent":  (hexlin(ACC),                  0.28, 0.0,  (hexlin(ACC), 0.5)),
    "red":     (hexlin("#9a1f1c"),            0.50, 0.0,  None),
    "ember":   (hexlin("#ff9a4a"),            0.40, 0.0,  (hexlin("#ff7a1f"), 2.2)),
})
P = []
TOTAL = 1.05
Z_CLUSTER = 0.656            # the barrel cluster starts here (front 37.5 % of the length)
Z_FRONT = 0.645              # everything that does not spin ends here


def r_drum(z):               # the taiko's barrel belly
    return 0.118 + 0.017 * math.sin(math.pi * (z - 0.010) / 0.430)


# ------------------------------------------------------------------ the taiko receiver
prof = [(0.010, 0.0)] + [(0.010 + 0.430 * k / 10, r_drum(0.010 + 0.430 * k / 10)) for k in range(11)] + [(0.440, 0.0)]
drum = K.lathe("drum", prof, "lacquer", 40)
K.bevel(drum, 0.004, 2)


def flame(cz, cy, w, h, lean=0.42):
    """a kaen flame: a round ember base, three tongues sweeping back (toward -z) as they rise"""
    pts = [(0.00, 0.00), (0.17, 0.03), (0.28, 0.12), (0.32, 0.25), (0.30, 0.37), (0.27, 0.46), (0.31, 0.60),
           (0.40, 0.76), (0.24, 0.64), (0.13, 0.43), (0.10, 0.60), (0.13, 0.80), (0.22, 1.00), (0.03, 0.84),
           (-0.06, 0.64), (-0.08, 0.45), (-0.14, 0.60), (-0.12, 0.80), (-0.25, 0.66), (-0.31, 0.48), (-0.34, 0.30),
           (-0.30, 0.14), (-0.20, 0.04), (-0.10, 0.00)]
    return [(cz + (u - lean * v * v) * w / 0.75 + 0.2 * lean * w, cy + v * h) for u, v in pts]


for cz in (0.118, 0.332):    # two flame vents a side, cut as glowing pockets with a curved floor
    for sx in (-1, 1):
        fl = flame(cz, -0.060, 0.130, 0.128)
        cut = K.prism("flamecut", fl, "x", sx * 0.10, sx * 0.17, "ember")
        shell = K.tube("flameshell", 0.119, 0.25, cz - 0.10, cz + 0.10, "ember", 40)
        K.boolean(cut, shell, op="INTERSECT")
        K.boolean(drum, cut, transfer=True)
P.append(drum)
# gold rims, rings of tacks, the accent waist band
for z in (0.010, 0.440):
    P.append(K.torus("rim", 0.117, 0.0095, "gold", 36, 6, M=T(0, 0, z)))
for z in (0.031, 0.419):
    rr = r_drum(z) - 0.0015
    for k in range(16):
        a = 360 * k / 16 + 11.25
        if z > 0.2 and abs(((a - 270) + 180) % 360 - 180) < 30: continue      # under the magazine
        P.append(K.sphere("tack", 0.0068, (rr, 0, z), "gold", 6, 3, M=Rz(a)))
band = K.tube("band", 0.120, r_drum(0.225) + 0.0035, 0.206, 0.244, "accent", 40)
K.bevel(band, 0.0015, 1); P.append(band)
for z in (0.206, 0.244):
    P.append(K.torus("bandedge", r_drum(0.225) + 0.0035, 0.0028, "gold", 32, 5, M=T(0, 0, z)))
# the drumhead at the back: cream skin, the accent mitsudomoe, a gold boss
P.append(K.cyl("drumhead", 0.108, 0.108, 0.001, 0.012, "skin", 40))
for k in range(3):
    P.append(K.prism("tomoe", [(-u, v) for u, v in K.tomoe_comma(0.074, 90 + 120 * k)], "z", -0.0002, 0.004, "accent"))
P.append(K.tube("headring", 0.084, 0.0885, -0.0002, 0.004, "accent", 40))

# ------------------------------------------------------------------ the finned heat sink with a glowing ember core
P.append(K.cyl("core", 0.093, 0.093, 0.436, 0.604, "ember", 32))
for k in range(4):
    z0 = 0.462 + k * 0.035; z1 = z0 + 0.017
    fin = K.lathe("fin", [(z0, 0.0), (z0, 0.112), (z0 + 0.004, 0.123), (z1 - 0.004, 0.123), (z1, 0.112), (z1, 0.0)], "lacquer", 32)
    P.append(fin)
face = K.lathe("faceplate", [(0.600, 0.0), (0.600, 0.118), (0.606, 0.125), (0.630, 0.125), (0.645, 0.111), (0.645, 0.0)], "lacquer", 36)
K.bevel(face, 0.002, 2); P.append(face)
P.append(K.torus("facerim", 0.1255, 0.0058, "gold", 40, 6, M=T(0, 0, 0.616)))
for k in range(8):           # gold bolts round the face plate
    P.append(K.sphere("bolt", 0.0058, (0.100, 0, 0.6400), "gold", 6, 3, M=Rz(22.5 + 45 * k)))

# ------------------------------------------------------------------ the six-barrel cluster (front 37.5 %: everything here spins)
Z0, Z1 = Z_CLUSTER, TOTAL
hub = K.lathe("hub", [(Z0, 0.0), (Z0, 0.068), (Z0 + 0.004, 0.073), (Z0 + 0.018, 0.073), (Z0 + 0.022, 0.068), (Z0 + 0.022, 0.0)], "gold", 36)
P.append(hub)
P.append(K.cyl("collar", 0.070, 0.067, Z0 + 0.020, Z0 + 0.048, "lacquer", 36))
P.append(K.cyl("spindle", 0.022, 0.022, Z0 + 0.04, Z1 - 0.024, "lacquer", 20))
P.append(K.cyl("spindlecap", 0.017, 0.012, Z1 - 0.026, Z1 - 0.012, "gold", 20))
RB = 0.048
for k in range(6):
    a = math.radians(30 + 60 * k)
    M = T(RB * math.cos(a), RB * math.sin(a), 0)
    P.append(K.lathe("barrel", [(Z0 + 0.02, 0.0), (Z0 + 0.02, 0.0165), (Z1 - 0.024, 0.0165), (Z1 - 0.021, 0.0192),
                                (Z1 - 0.002, 0.0192), (Z1, 0.0172), (Z1, 0.0108), (Z1 - 0.018, 0.0108), (Z1 - 0.018, 0.0)],
                     "steel", 12, M=M))
for zc in (0.800, 0.985):
    z0, z1 = zc - 0.011, zc + 0.011
    P.append(K.lathe("clusterring", [(z0, 0.021), (z0, 0.068), (z0 + 0.004, 0.0725), (z1 - 0.004, 0.0725), (z1, 0.068), (z1, 0.021)],
                     "gold", 32, loop=True))

# ------------------------------------------------------------------ the drum magazine under the receiver
MZ, MY, MR, MW = 0.362, -0.205, 0.095, 0.046
mag = K.lathe("mag", [(-MW, 0.0), (-MW, MR - 0.009), (-MW + 0.004, MR), (MW - 0.004, MR), (MW, MR - 0.009), (MW, 0.0)], "lacquer",
              36, axis="x", M=T(0, MY, MZ))
K.bevel(mag, 0.002, 2); P.append(mag)
for sx in (-1, 1):
    P.append(K.torus("magrim", MR - 0.004, 0.0058, "gold", 32, 5, axis="x", M=T(sx * (MW - 0.002), MY, MZ)))
    P.append(K.tube("magring", 0.066, 0.0715, sx * (MW - 0.001), sx * (MW + 0.0012), "accent", 36, axis="x", M=T(0, MY, MZ)))
    for k in range(3):
        pts = [(MZ + (u if sx > 0 else -u), MY + v) for u, v in K.tomoe_comma(0.058, 90 + 120 * k)]
        P.append(K.prism("magtomoe", pts, "x", sx * (MW - 0.001), sx * (MW + 0.0012), "accent"))

# ------------------------------------------------------------------ pistol grip: lacquer mount, red wrap, black cord bands, gold
mount = K.prism("gripmount", [(0.082, -0.100), (0.218, -0.100), (0.218, -0.136), (0.202, -0.152), (0.098, -0.152), (0.082, -0.136)],
                "x", -0.029, 0.029, "lacquer")
K.bevel(mount, 0.004, 2); P.append(mount)
for sx in (-1, 1):
    for zz in (0.100, 0.200):
        P.append(K.sphere("rivet", 0.0045, (sx * 0.029, -0.136, zz), "gold", 8, 4, scale=(0.6, 1, 1)))
GRIP = [(0.180, -0.140), (0.172, -0.200), (0.165, -0.250), (0.160, -0.272), (0.118, -0.272), (0.120, -0.240),
        (0.124, -0.190), (0.130, -0.140)]
grip = K.prism("grip", GRIP, "x", -0.025, 0.025, "red")
K.bevel(grip, 0.006, 3); P.append(grip)


def zf(y): return 0.180 + (y + 0.140) * 0.1515
def zb(y): return 0.130 + (y + 0.140) * 0.0909


for yc in (-0.172, -0.206, -0.240):
    y1, y2 = yc + 0.0045, yc - 0.0045
    cord = K.prism("cord", [(zb(y1) - 0.0012, y1), (zf(y1) + 0.0012, y1), (zf(y2) + 0.0012, y2), (zb(y2) - 0.0012, y2)],
                   "x", -0.0258, 0.0258, "lacquer")
    K.bevel(cord, 0.0015, 1); P.append(cord)
pom = K.prism("pommel", [(0.164, -0.266), (0.167, -0.286), (0.112, -0.286), (0.114, -0.266)], "x", -0.0275, 0.0275, "gold")
K.bevel(pom, 0.0025, 2); P.append(pom)
GUARD = [(0.176, -0.146), (0.236, -0.146), (0.244, -0.160), (0.238, -0.198), (0.172, -0.204), (0.168, -0.194),
         (0.229, -0.189), (0.233, -0.162), (0.227, -0.155), (0.176, -0.155)]
guard = K.prism("guard", GUARD, "x", -0.0065, 0.0065, "gold")
K.bevel(guard, 0.0018, 1); P.append(guard)
trig = K.prism("trigger", [(0.202, -0.150), (0.193, -0.160), (0.191, -0.180), (0.198, -0.183), (0.200, -0.167), (0.209, -0.156)],
               "x", -0.004, 0.004, "gold")
K.bevel(trig, 0.001, 1); P.append(trig)

# ------------------------------------------------------------------ carry handle: a lacquer arch, gold wraps and feet
ARCH = [(0.085, 0.108), (0.093, 0.186), (0.115, 0.207), (0.325, 0.207), (0.347, 0.186), (0.355, 0.108), (0.320, 0.108),
        (0.318, 0.168), (0.308, 0.178), (0.132, 0.178), (0.122, 0.168), (0.120, 0.108)]
arch = K.prism("handle", ARCH, "x", -0.016, 0.016, "lacquer")
K.bevel(arch, 0.004, 2); P.append(arch)
for zc in (0.180, 0.220, 0.260):
    w = K.box("wrap", (0.0352, 0.033, 0.011), (0, 0.1925, zc), "gold"); K.bevel(w, 0.0015, 1); P.append(w)
for zc in (0.1025, 0.3375):
    ft = K.box("foot", (0.044, 0.016, 0.048), (0, 0.128, zc), "gold"); K.bevel(ft, 0.002, 2); P.append(ft)

# ------------------------------------------------------------------ finish: the fist on the grip at the origin
OFF = (0.0, 0.205, -0.147)
tag = f"gantetsu_{'hinoko' if ACCENT == 'jade' else 'hanabi'}_v3"
OUTDIR = os.path.dirname(OUT)
objs, stats, (mn, mx) = K.finish({"body": P}, OUT, PREV, SIDE, res=2048, tag=tag, offset=OFF,
                                 maps_dir=os.path.join(os.path.dirname(os.path.dirname(OUTDIR)), "work", "weapon_maps", tag),
                                 edge_r=0.004, ao_dist=0.03, emit_strength=3.0, samples=48, lens=60, draft=DRAFT)
L = mx[2] - mn[2]
print("CLUSTER front fraction", round((mx[2] - (Z_CLUSTER + OFF[2])) / L, 4), "static ends at", round((mx[2] - (Z_FRONT + OFF[2])) / L, 4),
      "spin axis (x, y)", (0.0, OFF[1]))
