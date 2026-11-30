"""Re-render the previews of an exported weapon GLB (and check it round-trips through the glTF importer).
    blender -b --factory-startup -P wc_preview.py -- <in.glb> <preview.png> <view: hammer|axe|bow|arrow|card> [fast]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import wc_kit as K

args = sys.argv[sys.argv.index("--") + 1:]
K.init({})
K.FAST = "fast" in args[3:]
K.PREVIEW = os.path.abspath(args[1])
bpy.ops.import_scene.gltf(filepath=os.path.abspath(args[0]))
meshes = [o for o in K.scene.objects if o.type == "MESH"]
for o in meshes:
    me = o.data
    print("MESH", o.name, "tris", K.tri_count(me), "mats", [m.name for m in me.materials],
          "imgs", [(n.image.name, tuple(n.image.size)) for m in me.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image])
K.activate(meshes[0])
K.previews(meshes[0], args[2])
