"""The Sunspark Blaster - Haruto Daimon's sidearm, modelled from scratch in Blender after his character art (white armour
shell, red plates, graphite frame, gold sun motif, the cyan glow of his wing panels, a warm sun-core muzzle).

    blender -b --factory-startup -P blaster.py -- <out.glb> [<preview.png>]

Frame (as the game mounts it): the fist / grip at the origin, the barrel along glTF +Z (Blender -Y), the top glTF +Y
(Blender +Z). Metres. Overwatch-style stylised PBR: every part's material is baked into one texture set - base colour
with a painted top light, a height gradient, soft occlusion and painted edge highlights; roughness / metallic; emission.
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(args[0])
PREVIEW = os.path.abspath(args[1]) if len(args) > 1 else None
RES = 2048

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection

# ------------------------------------------------------------------ materials (the design palette)
PALETTE = {
    #  name        base colour            rough  metal  emission colour, strength
    "white":    ((0.86, 0.885, 0.92),     0.36, 0.0,   None),
    "red":      ((0.70, 0.045, 0.055),    0.32, 0.0,   None),
    "graphite": ((0.055, 0.065, 0.085),   0.48, 0.25,  None),
    "gold":     ((0.80, 0.52, 0.16),      0.28, 1.0,   None),
    "cyan":     ((0.30, 0.86, 1.0),       0.12, 0.0,   ((0.30, 0.86, 1.0), 3.0)),
    "core":     ((1.0, 0.86, 0.45),       0.2,  0.0,   ((1.0, 0.78, 0.32), 4.0)),
}
MATS = {}
for name in PALETTE:
    m = bpy.data.materials.new(name); m.use_nodes = True; MATS[name] = m


def obj_from_bm(bm, name, mat):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    o.data.materials.append(MATS[mat])
    return o


def activate(o):
    for x in bpy.context.selected_objects: x.select_set(False)
    bpy.context.view_layer.objects.active = o; o.select_set(True)


def apply_mods(o):
    activate(o)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)


def bevel(o, w, seg=3, angle=35):
    m = o.modifiers.new("bevel", "BEVEL"); m.width = w; m.segments = seg
    m.limit_method = "ANGLE"; m.angle_limit = math.radians(angle); m.harden_normals = False; m.profile = 0.6
    return m


def profile_prism(name, pts_yz, x0, x1, mat):
    """a prism: a side silhouette (y, z) pushed through x0..x1"""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for y, z in pts_yz]
    b = [bm.verts.new((x1, y, z)) for y, z in pts_yz]
    bm.faces.new(a[::-1]); bm.faces.new(b)
    n = len(pts_yz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name, mat)


def box(name, size, loc, mat, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = obj_from_bm(bm, name, mat); o.location = loc; o.rotation_euler = rot
    return o


def cyl_y(name, r0, r1, y0, y1, loc_xz, mat, seg=32):
    """a cylinder / cone along Y from y0 to y1 (radius r0 at y0, r1 at y1)"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=abs(y1 - y0))
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90 if y1 < y0 else -90), 3, "X"))
    o = obj_from_bm(bm, name, mat); o.location = (loc_xz[0], (y0 + y1) / 2, loc_xz[1])
    return o


def torus_y(name, R, r, y, loc_xz, mat):
    bm = bmesh.new()
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=40, minor_segments=10)
    t = bpy.context.active_object; t.name = name
    t.rotation_euler = (math.radians(90), 0, 0); t.location = (loc_xz[0], y, loc_xz[1])
    t.data.materials.clear(); t.data.materials.append(MATS[mat])
    bm.free()
    return t


def boolean(o, cutter, op="DIFFERENCE"):
    m = o.modifiers.new("bool", "BOOLEAN"); m.object = cutter; m.operation = op; m.solver = "EXACT"
    apply_mods(o); bpy.data.objects.remove(cutter, do_unlink=True)


parts = []

# ------------------------------------------------------------------ the receiver shell (white): a swept side silhouette
SHELL = [(0.078, 0.022), (0.090, 0.050), (0.066, 0.084), (0.012, 0.092), (-0.060, 0.086), (-0.120, 0.074),
         (-0.158, 0.060), (-0.166, 0.040), (-0.150, 0.024), (-0.060, 0.018), (0.020, 0.016)]
shell = profile_prism("shell", SHELL, -0.024, 0.024, "white")
# a groove along each flank (the panel line between the plates)
for sx in (-1, 1):
    c = box("groove", (0.006, 0.20, 0.0035), (sx * 0.025, -0.035, 0.054), "white")
    boolean(shell, c)
bevel(shell, 0.0045, 3); parts.append(shell)

# the graphite inner frame under the shell (rail to the grip, the battery bay at the back)
frame = profile_prism("frame", [(0.082, 0.000), (0.084, 0.026), (0.020, 0.022), (-0.130, 0.026), (-0.134, 0.006), (-0.040, -0.004)],
                      -0.019, 0.019, "graphite")
bevel(frame, 0.003, 2); parts.append(frame)

# red armour plates on the front flanks
for sx in (-1, 1):
    x0, x1 = (0.0235, 0.0285) if sx > 0 else (-0.0285, -0.0235)
    plate = profile_prism("plate", [(-0.035, 0.036), (-0.040, 0.070), (-0.118, 0.066), (-0.150, 0.050), (-0.142, 0.034)], x0, x1, "red")
    bevel(plate, 0.0016, 2); parts.append(plate)
# a red spine plate along the top front
spine = profile_prism("spine", [(0.006, 0.090), (0.006, 0.097), (-0.090, 0.088), (-0.112, 0.078), (-0.108, 0.074), (-0.060, 0.084)], -0.009, 0.009, "red")
bevel(spine, 0.0018, 2); parts.append(spine)

# ------------------------------------------------------------------ barrel shroud with top vents, gold muzzle ring, sun core
shroud = cyl_y("shroud", 0.0185, 0.0165, -0.110, -0.226, (0, 0.044), "graphite", 36)
for i in range(3):
    c = box("vent", (0.010, 0.012, 0.03), (0, -0.142 - i * 0.022, 0.064), "graphite")
    boolean(shroud, c)
bore = cyl_y("bore", 0.0105, 0.0105, -0.21, -0.24, (0, 0.044), "graphite", 32)
boolean(shroud, bore)
bevel(shroud, 0.0015, 2, 30); parts.append(shroud)
ring = torus_y("muzzle", 0.0172, 0.0035, -0.226, (0, 0.044), "gold"); parts.append(ring)
core = cyl_y("core", 0.0092, 0.0092, -0.212, -0.216, (0, 0.044), "core", 32); parts.append(core)
# a cyan coil band behind the muzzle
coil = torus_y("coil", 0.0188, 0.0022, -0.200, (0, 0.044), "cyan"); parts.append(coil)

# ------------------------------------------------------------------ the sun cell on top (cyan glass in a gold cradle)
cell = cyl_y("cell", 0.0095, 0.0095, 0.052, -0.004, (0, 0.100), "cyan", 28)
bevel(cell, 0.002, 2, 30); parts.append(cell)
for y in (0.050, 0.024, -0.002):
    parts.append(torus_y("clamp", 0.0104, 0.0024, y, (0, 0.100), "gold"))
cradle = box("cradle", (0.012, 0.064, 0.008), (0, 0.024, 0.090), "gold"); bevel(cradle, 0.0015, 2); parts.append(cradle)

# ------------------------------------------------------------------ the holo sight: a gold frame, a cyan pane
sight = profile_prism("sight", [(-0.040, 0.088), (-0.044, 0.118), (-0.050, 0.120), (-0.080, 0.112), (-0.084, 0.086)], -0.011, 0.011, "graphite")
win = box("sightwin", (0.030, 0.022, 0.02), (0, -0.062, 0.106), "graphite")
boolean(sight, win)
bevel(sight, 0.0015, 2); parts.append(sight)
pane = box("pane", (0.016, 0.0016, 0.018), (0, -0.062, 0.105), "cyan"); parts.append(pane)
sightring = box("sighttrim", (0.023, 0.034, 0.0025), (0, -0.063, 0.0865), "gold"); bevel(sightring, 0.0008, 1); parts.append(sightring)

# ------------------------------------------------------------------ the sun emblem on each flank (gold disc + 8 rays)
for sx in (-1, 1):
    disc = cyl_y("emb", 0.0125, 0.0125, 0, 0.003, (0, 0), "gold", 32)
    disc.rotation_euler = (0, 0, math.radians(90)); disc.location = (sx * 0.0255, 0.030, 0.052)
    bevel(disc, 0.0008, 1, 30); parts.append(disc)
    inner = cyl_y("embcore", 0.0058, 0.0058, 0, 0.0035, (0, 0), "core", 24)
    inner.rotation_euler = (0, 0, math.radians(90)); inner.location = (sx * 0.0268, 0.030, 0.052)
    parts.append(inner)
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        bm = bmesh.new()
        tip = (math.cos(a) * 0.022, math.sin(a) * 0.022)
        l = (math.cos(a + 0.24) * 0.0135, math.sin(a + 0.24) * 0.0135)
        r = (math.cos(a - 0.24) * 0.0135, math.sin(a - 0.24) * 0.0135)
        vs = [bm.verts.new((0, 0.030 + p[0], 0.052 + p[1])) for p in (l, tip, r)]
        vs2 = [bm.verts.new((sx * 0.0022, 0.030 + p[0], 0.052 + p[1])) for p in (l, tip, r)]
        bm.faces.new(vs); bm.faces.new(vs2[::-1])
        for i in range(3):
            j = (i + 1) % 3; bm.faces.new((vs[i], vs2[i], vs2[j], vs[j]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ray = obj_from_bm(bm, "ray", "gold"); ray.location = (sx * 0.0245, 0, 0); parts.append(ray)

# ------------------------------------------------------------------ the swept rear fins (his wings, small)
for sx in (-1, 1):
    fin = profile_prism("fin", [(0.056, 0.078), (0.092, 0.104), (0.098, 0.100), (0.080, 0.068)], -0.0026, 0.0026, "red")
    fin.rotation_euler = (0, math.radians(sx * 10), 0); fin.location = (sx * 0.016, 0, 0.002)
    bevel(fin, 0.0012, 2); parts.append(fin)
    trim = profile_prism("fintrim", [(0.088, 0.098), (0.094, 0.106), (0.099, 0.102), (0.093, 0.093)], -0.0029, 0.0029, "white")
    trim.rotation_euler = fin.rotation_euler; trim.location = fin.location; parts.append(trim)

# ------------------------------------------------------------------ grip (graphite, raked back), red butt cap, trigger + guard
grip = profile_prism("grip", [(0.030, 0.012), (0.044, -0.070), (0.020, -0.082), (-0.012, -0.078), (-0.006, 0.010)], -0.016, 0.016, "graphite")
bevel(grip, 0.004, 3); parts.append(grip)
cap = profile_prism("cap", [(0.045, -0.068), (0.048, -0.084), (0.018, -0.092), (-0.014, -0.088), (-0.013, -0.076), (0.020, -0.080)], -0.0172, 0.0172, "red")
bevel(cap, 0.002, 2); parts.append(cap)
guard = profile_prism("guard", [(-0.004, 0.004), (-0.054, 0.004), (-0.064, -0.010), (-0.058, -0.034), (-0.012, -0.036),
                               (-0.012, -0.028), (-0.050, -0.026), (-0.054, -0.012), (-0.047, -0.004), (-0.004, -0.004)], -0.0055, 0.0055, "graphite")
bevel(guard, 0.0012, 2); parts.append(guard)
trig = profile_prism("trigger", [(-0.018, 0.004), (-0.028, -0.004), (-0.030, -0.020), (-0.024, -0.022), (-0.022, -0.008), (-0.014, 0.000)], -0.003, 0.003, "gold")
bevel(trig, 0.0008, 1); parts.append(trig)

# ------------------------------------------------------------------ apply, join, smooth
for o in parts: apply_mods(o)
for o in bpy.context.selected_objects: o.select_set(False)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = shell
bpy.ops.object.join()
gun = bpy.context.active_object; gun.name = "SunsparkBlaster"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.shade_smooth()
gun.data.set_sharp_from_angle(angle=math.radians(40))
me = gun.data
print("tris", sum(len(p.vertices) - 2 for p in me.polygons))

# UVs: one atlas
activate(gun)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.006)
bpy.ops.object.mode_set(mode="OBJECT")

# ------------------------------------------------------------------ bake the stylised material into textures
scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.samples = 64
bake = scene.render.bake; bake.margin = 8
zs = [v.co.z for v in me.vertices]; zmin, zmax = min(zs), max(zs)
imgs = {k: bpy.data.images.new(f"blaster_{k}", RES, RES, alpha=False) for k in ("albedo", "rm", "emit")}
for im in imgs.values(): im.colorspace_settings.name = "Non-Color"
imgs["albedo"].colorspace_settings.name = "sRGB"; imgs["emit"].colorspace_settings.name = "sRGB"


def setup(kind):
    """every material emits what is being baked; the target image node is active in each"""
    for name, m in MATS.items():
        base, rough, metal, em = PALETTE[name]
        nt = m.node_tree; nt.nodes.clear(); L = nt.links
        out = nt.nodes.new("ShaderNodeOutputMaterial"); emi = nt.nodes.new("ShaderNodeEmission")
        L.new(emi.outputs[0], out.inputs[0])
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = imgs[kind]; nt.nodes.active = tex
        if kind == "rm":
            emi.inputs[0].default_value = (0.0, rough, metal, 1)
        elif kind == "emit":
            emi.inputs[0].default_value = (*(em[0] if em else (0, 0, 0)), 1)
        else:
            # painted albedo = base x (top light + height gradient) x soft occlusion + painted edge highlights
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            sep = nt.nodes.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
            up = nt.nodes.new("ShaderNodeMapRange"); up.inputs[1].default_value = -1; up.inputs[2].default_value = 1
            L.new(sep.outputs["Z"], up.inputs[0])
            pos = nt.nodes.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], pos.inputs[0])
            hgt = nt.nodes.new("ShaderNodeMapRange"); hgt.inputs[1].default_value = zmin; hgt.inputs[2].default_value = zmax
            L.new(pos.outputs["Z"], hgt.inputs[0])
            light = nt.nodes.new("ShaderNodeMath"); light.operation = "MULTIPLY_ADD"
            L.new(up.outputs[0], light.inputs[0]); light.inputs[1].default_value = 0.16; light.inputs[2].default_value = 0.80
            light2 = nt.nodes.new("ShaderNodeMath"); light2.operation = "MULTIPLY_ADD"
            L.new(hgt.outputs[0], light2.inputs[0]); light2.inputs[1].default_value = 0.08; L.new(light.outputs[0], light2.inputs[2])
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.012; ao.samples = 16
            aomix = nt.nodes.new("ShaderNodeMapRange"); aomix.inputs[3].default_value = 0.55; aomix.inputs[4].default_value = 1.0
            L.new(ao.outputs["AO"], aomix.inputs[0])
            bev = nt.nodes.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = 0.0025; bev.samples = 8
            dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
            L.new(bev.outputs[0], dot.inputs[0]); L.new(geo.outputs["Normal"], dot.inputs[1])
            edge = nt.nodes.new("ShaderNodeMapRange"); edge.inputs[1].default_value = 0.985; edge.inputs[2].default_value = 0.90
            L.new(dot.outputs["Value"], edge.inputs[0])
            rgb = nt.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = (*base, 1)
            m1 = nt.nodes.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.blend_type = "MULTIPLY"; m1.inputs[0].default_value = 1
            L.new(rgb.outputs[0], m1.inputs[6])
            comb = nt.nodes.new("ShaderNodeMath"); comb.operation = "MULTIPLY"
            L.new(light2.outputs[0], comb.inputs[0]); L.new(aomix.outputs[0], comb.inputs[1])
            gray = nt.nodes.new("ShaderNodeCombineColor")
            for i in range(3): L.new(comb.outputs[0], gray.inputs[i])
            L.new(gray.outputs[0], m1.inputs[7])
            # edge highlight: lighten toward a warm white (painted, not specular)
            m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "SCREEN"
            em_amt = nt.nodes.new("ShaderNodeMath"); em_amt.operation = "MULTIPLY"; em_amt.inputs[1].default_value = 0.45 if metal < 0.5 else 0.6
            L.new(edge.outputs[0], em_amt.inputs[0]); L.new(em_amt.outputs[0], m2.inputs[0])
            L.new(m1.outputs[2], m2.inputs[6]); m2.inputs[7].default_value = (1.0, 0.96, 0.88, 1)
            L.new(m2.outputs[2], emi.inputs[0])
            if em:                                          # glowing parts paint flat (their light is the emission map)
                emi.inputs[0].default_value = (*base, 1)
                for l in list(emi.inputs[0].links): nt.links.remove(l)


for kind in ("albedo", "rm", "emit"):
    setup(kind)
    activate(gun)
    bpy.ops.object.bake(type="EMIT")
    path = os.path.join(os.path.dirname(OUT), f"blaster_{kind}.png")
    imgs[kind].filepath_raw = path; imgs[kind].file_format = "PNG"; imgs[kind].save()
    print("baked", kind, path)

# ------------------------------------------------------------------ the final game material: one PBR material, the baked set
gun.data.materials.clear()
fm = bpy.data.materials.new("SunsparkBlaster"); fm.use_nodes = True; gun.data.materials.append(fm)
nt = fm.node_tree; nt.nodes.clear(); L = nt.links
out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled"); L.new(p.outputs[0], out.inputs[0])
ta = nt.nodes.new("ShaderNodeTexImage"); ta.image = imgs["albedo"]; L.new(ta.outputs[0], p.inputs["Base Color"])
tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = imgs["rm"]
sp = nt.nodes.new("ShaderNodeSeparateColor"); L.new(tr.outputs[0], sp.inputs[0])
L.new(sp.outputs["Green"], p.inputs["Roughness"]); L.new(sp.outputs["Blue"], p.inputs["Metallic"])
te = nt.nodes.new("ShaderNodeTexImage"); te.image = imgs["emit"]
L.new(te.outputs[0], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 3.0

activate(gun)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True, export_image_format="AUTO")
print("exported", OUT, os.path.getsize(OUT))

# ------------------------------------------------------------------ a quick preview render (my own check)
if PREVIEW:
    for k in imgs: pass
    w = bpy.data.worlds.new("w"); scene.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.13, 0.15, 0.19, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); col.objects.link(sun)
    sun.data.energy = 3.2; sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
    rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN")); col.objects.link(rim)
    rim.data.energy = 2.0; rim.rotation_euler = (math.radians(-60), 0, math.radians(200))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); col.objects.link(cam); scene.camera = cam
    cam.data.lens = 70; cam.location = (0.62, -0.30, 0.20)
    d = Vector((0, -0.07, 0.03)) - cam.location; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = 1400, 900; scene.cycles.samples = 96
    scene.view_settings.view_transform = "AgX"
    scene.render.filepath = PREVIEW; bpy.ops.render.render(write_still=True)
    print("preview", PREVIEW)
