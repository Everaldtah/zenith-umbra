"""Install the Blender-made weapons (weapons/<id>/<id>.glb + after/sunspark_blaster.glb) into both games, under the prop
ids the games load (the v3 names the builders used go in as the v2 ids the games already know):

- web worktree: public/models/<id>.glb and assetgen/out/models_hq/<id>.glb (the desktop copies HQ props over the web
  ones) with WebP textures, manifest props[id] = {height: 1, frame: "authored"}
- Unity: Assets/ZU/Art/Props/<id>/<id>.fbx + <id>_tex (tools/blender/glb2fbx.py model mode - no decimation), the
  textures re-encoded for Unity (fix_textures.py), <id>_frame.json (the GLB's glTF bounds: AuthoredProps), metas.
Hibiki's amp and skates get a white emissive mask (the game tints the glow with the track he plays).

    python integrate_weapons.py <web worktree> <unity project> [id ...]
"""
import io, json, os, shutil, struct, subprocess, sys
import numpy as np
from PIL import Image

WEB, UNI = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
UP = os.path.expanduser("~/Projects/zu-haruto-upgrade")
STAGE = f"{UP}/work/weapons_final"
SRC = {
    "prop_haruto_blaster": f"{UP}/after/sunspark_blaster.glb",
    "prop_gantetsu_hinoko_v2": f"{UP}/weapons/prop_gantetsu_hinoko_v3/prop_gantetsu_hinoko_v3.glb",
    "prop_gantetsu_hanabi_v2": f"{UP}/weapons/prop_gantetsu_hanabi_v3/prop_gantetsu_hanabi_v3.glb",
    "prop_hayate_shuriken_v2": f"{UP}/weapons/prop_hayate_shuriken_v3/prop_hayate_shuriken_v3.glb",
}
for pid in ("prop_tenkai_hammer prop_tomoe_axe prop_tomoe_shotgun prop_tomoe_blade prop_raijin_katana prop_hayate_nodachi "
            "prop_enra_chainblade prop_enra_bracer prop_yuzu_bow prop_seiran_bow prop_yuzu_arrow prop_seiran_arrow "
            "prop_kaien_talisman prop_hibiki_amp prop_hibiki_skate").split():
    SRC[pid] = f"{UP}/weapons/{pid}/{pid}.glb"
WHITE_GLOW = {"prop_hibiki_amp", "prop_hibiki_skate"}
want = sys.argv[3:] or list(SRC)
os.makedirs(STAGE, exist_ok=True)


def read_glb(p):
    b = open(p, "rb").read(); jl = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + jl])
    off = 20 + jl; bl = struct.unpack("<I", b[off:off + 4])[0]
    return j, bytearray(b[off + 8:off + 8 + bl])


def write_glb(p, j, views):
    """views: list of bytes per bufferView (index order); repacks the single buffer"""
    out = bytearray()
    for i, bv in enumerate(j["bufferViews"]):
        while len(out) % 4: out.append(0)
        bv["byteOffset"] = len(out); bv["byteLength"] = len(views[i]); bv["buffer"] = 0; out += views[i]
    while len(out) % 4: out.append(0)
    j["buffers"] = [{"byteLength": len(out)}]
    js = json.dumps(j, separators=(",", ":")).encode()
    while len(js) % 4: js += b" "
    open(p, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(out)) + struct.pack("<II", len(js), 0x4E4F534A) + js
                       + struct.pack("<II", len(out), 0x004E4942) + bytes(out))


def views_of(j, bin_):
    return [bytes(bin_[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]) for bv in j["bufferViews"]]


def tex_image(j, ti):
    t = j["textures"][ti]; return t.get("source", t.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))


def stage(pid):
    """the GLB as the games get it (PNG textures; the amp / skate glow as a white mask)"""
    j, bin_ = read_glb(SRC[pid]); views = views_of(j, bin_)
    if pid in WHITE_GLOW:
        for m in j.get("materials", []):
            if "emissiveTexture" not in m: continue
            im = j["images"][tex_image(j, m["emissiveTexture"]["index"])]
            a = np.array(Image.open(io.BytesIO(views[im["bufferView"]])).convert("RGB")).astype(np.float32)
            lum = a.max(-1)                                                           # the glow's strength, any hue
            lum = np.clip(lum / max(1.0, np.percentile(lum[lum > 8], 99) if (lum > 8).any() else 255) * 255, 0, 255)
            bio = io.BytesIO(); Image.fromarray(np.dstack([lum] * 3).astype(np.uint8)).save(bio, "PNG")
            views[im["bufferView"]] = bio.getvalue(); im["mimeType"] = "image/png"
            m["emissiveFactor"] = [1.0, 1.0, 1.0]
    out = f"{STAGE}/{pid}.glb"; write_glb(out, j, views)
    return out


def webp(src, dst, cap=4096):
    """the web copy: every texture WebP (EXT_texture_webp, as the game's other GLBs), at most cap px"""
    j, bin_ = read_glb(src); views = views_of(j, bin_)
    for im in j.get("images", []):
        if im.get("mimeType") == "image/webp": continue
        a = Image.open(io.BytesIO(views[im["bufferView"]])); bio = io.BytesIO()
        if max(a.size) > cap: a = a.resize((min(cap, a.size[0]), min(cap, a.size[1])), Image.LANCZOS)
        a.convert("RGBA" if a.mode in ("RGBA", "LA") else "RGB").save(bio, "WEBP", quality=90, method=6)
        views[im["bufferView"]] = bio.getvalue(); im["mimeType"] = "image/webp"
    for t in j.get("textures", []):
        if "source" in t: t.setdefault("extensions", {})["EXT_texture_webp"] = {"source": t.pop("source")}
    for k in ("extensionsUsed", "extensionsRequired"):
        j[k] = sorted(set(j.get(k, [])) | {"EXT_texture_webp"})
    write_glb(dst, j, views)


staged = {}
for pid in want:
    if not os.path.exists(SRC[pid]): print("not built yet:", pid); continue
    staged[pid] = stage(pid)
    webp(staged[pid], f"{WEB}/public/models/{pid}.glb", 1024)              # (the web tier: 1K maps, like its other props)
    webp(staged[pid], f"{WEB}/assetgen/out/models_hq/{pid}.glb")            # (the desktop: full size)
    print("web", pid, os.path.getsize(f"{WEB}/public/models/{pid}.glb") // 1024, "KB")

# the manifest: authored props
mp = f"{WEB}/public/models/manifest.json"; man = json.load(open(mp, encoding="utf-8"))
for pid in staged: man["props"][pid] = {"height": 1, "frame": "authored"}
json.dump(man, open(mp, "w", encoding="utf-8", newline="\n"), indent=1)

# Unity: bounds (Blender, glTF axes), FBX conversion, textures, frames, metas
if staged:
    jobs = f"{STAGE}/jobs.txt"; bbp = f"{STAGE}/bbox.json"
    lines = []
    for pid, glb in staged.items():
        d = f"{UNI}/Assets/ZU/Art/Props/{pid}"
        # the old textures go (MakeMaterial picks maps by name); metas stay so a re-made file keeps its GUID
        if os.path.isdir(f"{d}/{pid}_tex"):
            for f in os.listdir(f"{d}/{pid}_tex"):
                if not f.endswith(".meta"): os.remove(f"{d}/{pid}_tex/{f}")
        lines.append(f"{glb}|{d}/{pid}.fbx|model")
    open(jobs, "w").write("\n".join(lines) + "\n")
    bb_script = f"{STAGE}/bbox.py"
    open(bb_script, "w").write(
        "import bpy, sys, json\nfrom mathutils import Vector\nres = {}\n"
        "for p in sys.argv[sys.argv.index('--') + 1:]:\n"
        "    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=p)\n"
        "    pts = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' for v in o.data.vertices]\n"
        "    g = [(q.x, q.z, -q.y) for q in pts]\n"
        "    res[p] = {'min': [min(a[i] for a in g) for i in range(3)], 'max': [max(a[i] for a in g) for i in range(3)]}\n"
        f"json.dump(res, open(r'{bbp}', 'w'))\n")
    subprocess.run(["blender", "-b", "--factory-startup", "-P", bb_script, "--", *staged.values()], check=True, capture_output=True)
    bbox = json.load(open(bbp))
    r = subprocess.run(["blender", "-b", "--factory-startup", "-P", f"{UNI}/tools/blender/glb2fbx.py", "--", jobs], capture_output=True, text=True)
    print("\n".join(l for l in r.stdout.splitlines() if l.startswith(("OK", "FAIL", "DONE"))))
    for pid, glb in staged.items():
        d = f"{UNI}/Assets/ZU/Art/Props/{pid}"
        b = bbox[glb]; json.dump({"min": b["min"], "max": b["max"]}, open(f"{d}/{pid}_frame.json", "w"))
        subprocess.run([sys.executable, f"{UNI}/tools/blender/fix_textures.py", f"{d}/{pid}_tex"], check=True, capture_output=True)
        print("unity", pid, sorted(os.listdir(f"{d}/{pid}_tex")), [round(v, 3) for v in b["min"]], [round(v, 3) for v in b["max"]])
        for f in os.listdir(f"{d}/{pid}_tex"):                       # metas whose file is gone (renamed maps)
            if f.endswith(".meta") and not os.path.exists(f"{d}/{pid}_tex/{f[:-5]}"): os.remove(f"{d}/{pid}_tex/{f}")
    subprocess.run([sys.executable, f"{UNI}/tools/metas.py"], check=True, cwd=UNI, capture_output=True)
