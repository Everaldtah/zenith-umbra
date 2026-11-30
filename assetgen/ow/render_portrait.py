"""Hero-select portrait render (Overwatch-style: the real in-game model, head and shoulders, three-quarter view, a warm
key light, cool rim lights, transparent background) of a hero GLB.

    blender -b --factory-startup -P render_portrait.py -- <hero.glb> <out.png> [res=1024] [yaw_deg=22]

The rig rests in a T / A pose: the upper arms are lowered alongside the body first so the bust has shoulders, not
outstretched arms. Framing comes from the rig's head bone and the model's height (mechs and humans alike).
"""
import bpy, sys, os, math
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = os.path.abspath(args[0]), os.path.abspath(args[1])
RES = min(768, int(args[2]) if len(args) > 2 else 768)              # (the icons are 512 px at most)
YAW = math.radians(float(args[3]) if len(args) > 3 else 22)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
scene = bpy.context.scene
for o in list(bpy.data.objects):                     # (the glTF importer's bone-shape icosphere)
    if o.type == "MESH" and len(o.data.polygons) < 200: bpy.data.objects.remove(o, do_unlink=True)
mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)

# ------------------------------------------------------------------ relax the arms
if arm:
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    W3 = arm.matrix_world.to_3x3()
    for side in ("L", "R"):
        pb = arm.pose.bones.get("upperarm_" + side)
        if not pb: continue
        b = pb.bone
        rest_dir = (b.tail_local - b.head_local).normalized()                       # armature space
        wdir = (W3 @ rest_dir).normalized()
        sx = 1 if wdir.x > 0 else -1
        want_w = Vector((sx * 0.30, -0.06, -1.0)).normalized()                       # down, a little out and forward
        want = (W3.inverted() @ want_w).normalized()
        R = rest_dir.rotation_difference(want).to_matrix().to_4x4()
        M = b.matrix_local.copy()
        head = M.to_translation()
        newM = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ M
        pb.matrix = newM
        bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()

# ------------------------------------------------------------------ framing from the evaluated (posed) mesh
dg = bpy.context.evaluated_depsgraph_get()
ev = mesh.evaluated_get(dg)
me = ev.to_mesh()
MW = mesh.matrix_world
pts = [MW @ v.co for v in me.vertices]
zmin = min(p.z for p in pts); zmax = max(p.z for p in pts); Hm = zmax - zmin
if arm and arm.pose.bones.get("head"):
    hb = arm.pose.bones["head"]; hpos = arm.matrix_world @ hb.head
else:
    hpos = Vector((0, 0, zmax - 0.1 * Hm))
# the top of the head: the highest point near the head's axis (horns and hair count, a raised prop doesn't)
near = [p for p in pts if (Vector((p.x, p.y)) - Vector((hpos.x, hpos.y))).length < 0.16 * Hm and p.z > hpos.z]
top = max((p.z for p in near), default=hpos.z + 0.12 * Hm)
head_h = max(0.06 * Hm, top - hpos.z)
# head and shoulders: from the collar line to just over the head (tall hair / horns may run off the top, as in Overwatch's icons)
frame_bot = hpos.z - 0.15 * Hm
frame_top = max(hpos.z + 0.15 * Hm, min(top + 0.06 * head_h, hpos.z + 0.21 * Hm))
cz = (frame_top + frame_bot) / 2; span = frame_top - frame_bot
ev.to_mesh_clear()

# ------------------------------------------------------------------ camera (85 mm portrait lens, three-quarter view)
cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 85; cam_d.sensor_fit = "VERTICAL"; cam_d.sensor_height = 24
cam = bpy.data.objects.new("cam", cam_d); scene.collection.objects.link(cam); scene.camera = cam
fov = 2 * math.atan(cam_d.sensor_height / 2 / cam_d.lens)
dist = span / 2 / math.tan(fov / 2) * 1.02
# the hero faces glTF +Z = Blender -Y; the camera stands in front, turned YAW toward the hero's right, a little above the eyes
focus = Vector((hpos.x, hpos.y, cz))
dirv = Vector((math.sin(YAW), -math.cos(YAW), 0.10)).normalized()
cam.location = focus + dirv * dist
cam.rotation_euler = (focus - cam.location).to_track_quat("-Z", "Y").to_euler()

# ------------------------------------------------------------------ lights: warm key, cool rims, soft fill
def area(name, energy, color, loc, size):
    L = bpy.data.lights.new(name, "AREA"); L.energy = energy; L.color = color; L.size = size
    o = bpy.data.objects.new(name, L); scene.collection.objects.link(o); o.location = loc
    o.rotation_euler = (focus - o.location).to_track_quat("-Z", "Y").to_euler()
    return o

s = Hm / 1.8                                                                          # light power by scale
area("key", 420 * s * s, (1.0, 0.93, 0.84), focus + Vector((-1.6, -2.0, 1.4)) * s, 1.6 * s)
area("fill", 90 * s * s, (0.80, 0.88, 1.0), focus + Vector((1.9, -1.6, -0.2)) * s, 2.4 * s)
area("rimL", 520 * s * s, (0.62, 0.84, 1.0), focus + Vector((-1.4, 1.6, 0.9)) * s, 0.9 * s)
area("rimR", 380 * s * s, (0.75, 0.90, 1.0), focus + Vector((1.6, 1.4, 0.6)) * s, 0.9 * s)
world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.06, 0.08, 1); world.node_tree.nodes["Background"].inputs[1].default_value = 0.6

# ------------------------------------------------------------------ render
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for d in prefs.devices: d.use = True
    scene.cycles.device = "GPU"
except Exception:
    scene.cycles.device = "CPU"
scene.cycles.samples = 48; scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = RES
scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "AgX - Punchy"
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("portrait", OUT, "height", round(Hm, 3), "head", tuple(round(v, 3) for v in hpos), "span", round(span, 3))
