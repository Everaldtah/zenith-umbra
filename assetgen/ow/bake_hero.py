"""Haruto's lighting data for the Overwatch-style repaint, baked into his own UV layout (the HD Tripo mesh):
ao (soft occlusion), curv (Cycles pointiness on the welded mesh: >0.5 convex edges, <0.5 cavities), up (how much a surface
faces up, 0..1), height (feet 0 .. head 1).

    blender -b --factory-startup -P haruto_bake.py -- <haruto.glb> <outdir> [res]
"""
import bpy, sys, os, math

args = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = os.path.abspath(args[0]), os.path.abspath(args[1])
RES = int(args[2]) if len(args) > 2 else 2048
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
for o in list(bpy.data.objects):
    if o.type == "MESH" and o != mesh: bpy.data.objects.remove(o, do_unlink=True)
for x in bpy.context.selected_objects: x.select_set(False)
bpy.context.view_layer.objects.active = mesh; mesh.select_set(True)
# the rest pose, welded (UV-seam copies are one surface for occlusion and curvature)
for m in list(mesh.modifiers): mesh.modifiers.remove(m)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=1e-5); bpy.ops.object.mode_set(mode="OBJECT")
zs = [ (mesh.matrix_world @ v.co).z for v in mesh.data.vertices ]; zmin, zmax = min(zs), max(zs)

scene = bpy.context.scene
scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.samples = 32
scene.render.bake.margin = 12
mat = bpy.data.materials.new("bake"); mat.use_nodes = True
mesh.data.materials.clear(); mesh.data.materials.append(mat)
nt = mat.node_tree; L = nt.links


def bake(name, build, kind="EMIT"):
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    img = bpy.data.images.new(name, RES, RES, alpha=False); img.colorspace_settings.name = "Non-Color"
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img; nt.nodes.active = tex
    emi = nt.nodes.new("ShaderNodeEmission"); L.new(emi.outputs[0], out.inputs[0])
    build(emi)
    bpy.ops.object.bake(type=kind)
    img.filepath_raw = os.path.join(OUT, name + ".png"); img.file_format = "PNG"; img.save()
    print("baked", name)


def ao(emi):
    n = nt.nodes.new("ShaderNodeAmbientOcclusion"); n.inputs["Distance"].default_value = 0.07 * (zmax - zmin); n.samples = 24
    L.new(n.outputs["AO"], emi.inputs[0])


def curv(emi):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    L.new(g.outputs["Pointiness"], emi.inputs[0])


def up(emi):
    g = nt.nodes.new("ShaderNodeNewGeometry"); s = nt.nodes.new("ShaderNodeSeparateXYZ")
    m = nt.nodes.new("ShaderNodeMapRange"); m.inputs[1].default_value = -1; m.inputs[2].default_value = 1
    L.new(g.outputs["Normal"], s.inputs[0]); L.new(s.outputs["Z"], m.inputs[0]); L.new(m.outputs[0], emi.inputs[0])


def height(emi):
    g = nt.nodes.new("ShaderNodeNewGeometry"); s = nt.nodes.new("ShaderNodeSeparateXYZ")
    m = nt.nodes.new("ShaderNodeMapRange"); m.inputs[1].default_value = zmin; m.inputs[2].default_value = zmax
    L.new(g.outputs["Position"], s.inputs[0]); L.new(s.outputs["Z"], m.inputs[0]); L.new(m.outputs[0], emi.inputs[0])


bake("up", up); bake("height", height); bake("curv", curv); bake("ao", ao)
print("done", zmin, zmax)
