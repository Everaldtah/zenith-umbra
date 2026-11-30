"""Install the Overwatch-style hero repaint into the Unity project (textures in place, GUIDs kept):
LOD0 (the HD mesh) <- work/heroes/<id>/hd/tex, LOD1 (the game rig) <- work/heroes/<id>/web/tex.
Per LOD texture folder: the base colour and metallic-roughness JPEGs are rewritten at their own size, the URP mask
(R = metallic, A = smoothness; HeroImport.ToUrpMask without the metal cap - the painted metal is real) is rebuilt, and a
`<id>_<lod>_ow_emissive.jpg` is added (the glowing parts; Unity heroes have no self-light hint) and wired into the LOD material
as its emission map at colour 1 (tools/metas.py gives it a meta first).

    python install_unity_heroes.py <unity project> [hero ...]
"""
import os, re, subprocess, sys
import numpy as np
from PIL import Image

U = os.path.abspath(sys.argv[1])
W = os.path.expanduser("~/Projects/zu-haruto-upgrade/work/heroes")
HEROES = sys.argv[2:] or "tenkai mirei kaien raijin yuzu gorgoth nocturne hex kagemaru enra gantetsu hibiki tomoe hayate seiran haruto".split()
SELF = {}                                                             # (the Unity hero materials carry no self-light emission today: the glow only)


def role(name):
    s = os.path.splitext(name)[0].lower()
    if s.endswith("_urpmask") or "_ow_emissive" in s: return None
    if any(k in s for k in ("basecolor", "base_color", "albedo", "diffuse")): return "base"
    if "normal" in s: return "normal"
    if "_rm" in s or "metallic" in s or "roughness" in s: return "rm"
    return None


todo = []                                                             # (material path, emissive path)
for hid in HEROES:
    d = f"{U}/Assets/ZU/Art/Heroes/{hid}"
    for lod, tier in (("lod0", "hd"), ("lod1", "web")):
        tdir, mat = f"{d}/{hid}_{lod}_tex", f"{d}/{hid}_{lod}.mat"
        src = f"{W}/{hid}/{tier}/tex"
        if not os.path.isdir(tdir) or not os.path.exists(mat): continue
        if not os.path.exists(f"{src}/basecolor.png"): print("MISSING repaint", hid, tier); continue
        files = {role(f): f for f in os.listdir(tdir) if not f.endswith(".meta") and role(f)}
        if "base" not in files: print("no base colour in", tdir); continue
        bpath = f"{tdir}/{files['base']}"; size = Image.open(bpath).size
        base = Image.open(f"{src}/basecolor.png").convert("RGB").resize(size, Image.LANCZOS)
        base.save(bpath, quality=93) if bpath.lower().endswith(".jpg") else base.save(bpath)
        if "rm" in files:
            rpath = f"{tdir}/{files['rm']}"; rsize = Image.open(rpath).size
            rm = Image.open(f"{src}/rm.png").convert("RGB").resize(rsize, Image.LANCZOS)
            rm.save(rpath, quality=95) if rpath.lower().endswith(".jpg") else rm.save(rpath)
            mpath = rpath[:-4] + "_urpmask.png"
            if os.path.exists(mpath):
                msize = Image.open(mpath).size
                a = np.array(rm.resize(msize, Image.BOX)).astype(np.float32)
                mask = np.zeros((msize[1], msize[0], 4), np.uint8)
                mask[..., 0] = np.clip(a[..., 2], 0, 255).astype(np.uint8)           # R = metallic
                mask[..., 3] = (255 - np.clip(a[..., 1], 0, 255)).astype(np.uint8)    # A = smoothness
                Image.fromarray(mask, "RGBA").save(mpath)
        esize = (min(2048, size[0]), min(2048, size[1]))
        b = np.array(base.resize(esize, Image.LANCZOS)).astype(np.float32)
        g = np.array(Image.open(f"{src}/emissive.png").convert("RGB").resize(esize, Image.LANCZOS)).astype(np.float32)
        e = np.clip(b * SELF.get(hid, 0.0) + g, 0, 255).astype(np.uint8)
        epath = f"{tdir}/{hid}_{lod}_ow_emissive.jpg"
        Image.fromarray(e).save(epath, quality=92)
        todo.append((mat, epath))
        print("installed", hid, lod, "<-", tier, size)

# metas for the new emissive maps, then the materials point at them
subprocess.run([sys.executable, f"{U}/tools/metas.py"], check=True, cwd=U)
for mat, epath in todo:
    guid = re.search(r"guid: ([0-9a-f]{32})", open(epath + ".meta", encoding="utf-8").read()).group(1)
    s = open(mat, encoding="utf-8").read()
    s2 = re.sub(r"(- _EmissionMap:\n\s+m_Texture: )\{[^}]*\}", r"\g<1>{fileID: 2800000, guid: " + guid + ", type: 3}", s, count=1)
    s2 = re.sub(r"- _EmissionColor: \{r: [^}]*\}", "- _EmissionColor: {r: 1, g: 1, b: 1, a: 1}", s2, count=1)
    if "_EMISSION" not in s2.split("m_InvalidKeywords")[0]:
        s2 = s2.replace("m_ValidKeywords: []\n", "m_ValidKeywords:\n  - _EMISSION\n", 1) if "m_ValidKeywords: []" in s2 \
            else s2.replace("m_ValidKeywords:\n", "m_ValidKeywords:\n  - _EMISSION\n", 1)
    # URP validates a material on import and drops _EMISSION unless an emissive GI flag is set
    s2 = re.sub(r"m_LightmapFlags: \d+", "m_LightmapFlags: 2", s2, count=1)
    if s2 == s: print("already wired", mat); continue
    open(mat, "w", encoding="utf-8", newline="").write(s2)
print("materials wired:", len(todo))
