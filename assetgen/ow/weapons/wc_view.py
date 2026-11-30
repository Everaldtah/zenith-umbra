"""Render an existing GLB from a few angles (reference check).
    blender -b --factory-startup -P wc_view.py -- <in.glb> <out_prefix> [res]
Writes <out_prefix>_a.png (3/4), _x.png (looking down -X: the YZ side), _z.png (front, looking along -Y in Blender)."""
import bpy, sys, math, os
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
SRC, PRE = args[0], args[1]
RES = int(args[2]) if len(args) > 2 else 700
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
scene = bpy.context.scene
mins = Vector((1e9,) * 3); maxs = Vector((-1e9,) * 3); tris = 0
for o in scene.objects:
    if o.type != "MESH": continue
    for v in o.data.vertices:
        w = o.matrix_world @ v.co
        mins = Vector(map(min, mins, w)); maxs = Vector(map(max, maxs, w))
    tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
print("BBOX blender", tuple(round(c, 4) for c in mins), tuple(round(c, 4) for c in maxs), "tris", tris)
c = (mins + maxs) / 2; size = (maxs - mins).length
w = bpy.data.worlds.new("w"); scene.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.13, 0.15, 0.19, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); scene.collection.objects.link(sun)
sun.data.energy = 3.0; sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN")); scene.collection.objects.link(rim)
rim.data.energy = 1.5; rim.rotation_euler = (math.radians(-60), 0, math.radians(200))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scene.collection.objects.link(cam); scene.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = size * 1.05
scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.samples = 24
scene.render.resolution_x = scene.render.resolution_y = RES
scene.view_settings.view_transform = "AgX"
for tag, d in (("a", Vector((1.0, -1.1, 0.5))), ("x", Vector((1, 0, 0))), ("y", Vector((0, -1, 0)))):
    cam.location = c + d.normalized() * size * 2
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = f"{PRE}_{tag}.png"; bpy.ops.render.render(write_still=True)
