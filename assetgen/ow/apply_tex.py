"""Swap a hero GLB's textures for its Overwatch-style repaint (compose_hero.py output) without touching the mesh, rig or
Draco geometry: the base colour and metallic-roughness images are replaced in place (same image slots, same size, WebP),
an emissive texture is added (the game's hint of albedo self-light baked in + the glow), and the material is renamed
`<name>_ow` so the games know its roughness / metal map is painted (clean), not image-to-3D noise.

    python apply_tex.py <in.glb> <tex dir> <out.glb> [selfLight=0.16] [quality=88]
"""
import io, json, struct, sys
import numpy as np
from PIL import Image

src, tex, dst = sys.argv[1], sys.argv[2], sys.argv[3]
self_light = float(sys.argv[4]) if len(sys.argv) > 4 else 0.16
Q = int(sys.argv[5]) if len(sys.argv) > 5 else 88

b = open(src, "rb").read()
jl = struct.unpack("<I", b[12:16])[0]
j = json.loads(b[20:20 + jl])
off = 20 + jl
bl = struct.unpack("<I", b[off:off + 4])[0]
bin_ = b[off + 8:off + 8 + bl]


def view_bytes(i):
    bv = j["bufferViews"][i]; o = bv.get("byteOffset", 0)
    return bin_[o:o + bv["byteLength"]]


def tex_src(ti):
    t = j["textures"][ti]
    return t.get("source", t.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))


mat = j["materials"][0]
pbr = mat["pbrMetallicRoughness"]
i_base = tex_src(pbr["baseColorTexture"]["index"])
i_rm = tex_src(pbr["metallicRoughnessTexture"]["index"]) if "metallicRoughnessTexture" in pbr else None
size = Image.open(io.BytesIO(view_bytes(j["images"][i_base]["bufferView"]))).size


def webp(a, lossless=False):
    bio = io.BytesIO()
    Image.fromarray(a).save(bio, "WEBP", quality=Q, method=6, lossless=lossless)
    return bio.getvalue()


def load(name):
    return np.array(Image.open(f"{tex}/{name}").convert("RGB").resize(size, Image.LANCZOS))


base = load("basecolor.png"); rm = load("rm.png"); glow = load("emissive.png")
emis = np.clip(base.astype(np.float32) * self_light + glow.astype(np.float32), 0, 255).astype(np.uint8)

new_data = {}                                                       # bufferView index -> new bytes
new_data[j["images"][i_base]["bufferView"]] = webp(base)
if i_rm is not None: new_data[j["images"][i_rm]["bufferView"]] = webp(rm)
# the emissive image: a new buffer view, image and texture (same sampler, WebP like the rest)
j["bufferViews"].append({"buffer": 0, "byteOffset": 0, "byteLength": 0})
ev = len(j["bufferViews"]) - 1
new_data[ev] = webp(emis)
j["images"].append({"name": (j["images"][i_base].get("name", "hero") + "_ow_emissive"), "mimeType": "image/webp", "bufferView": ev})
t0 = j["textures"][pbr["baseColorTexture"]["index"]]
nt = {"sampler": t0.get("sampler", 0)}
if "extensions" in t0: nt["extensions"] = {"EXT_texture_webp": {"source": len(j["images"]) - 1}}
else: nt["source"] = len(j["images"]) - 1
j["textures"].append(nt)
mat["emissiveTexture"] = {"index": len(j["textures"]) - 1}
mat["emissiveFactor"] = [1.0, 1.0, 1.0]
if not mat.get("name", "").endswith("_ow"): mat["name"] = mat.get("name", "hero") + "_ow"
pbr["metallicFactor"] = 1.0; pbr["roughnessFactor"] = 1.0

# repack the binary chunk (every view 4-byte aligned, in order)
out = bytearray()
for i, bv in enumerate(j["bufferViews"]):
    data = new_data.get(i, view_bytes(i) if i != ev else b"")
    while len(out) % 4: out.append(0)
    bv["byteOffset"] = len(out); bv["byteLength"] = len(data); bv["buffer"] = 0
    out += data
while len(out) % 4: out.append(0)
j["buffers"] = [{"byteLength": len(out)}]
js = json.dumps(j, separators=(",", ":")).encode()
while len(js) % 4: js += b" "
glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(out)) + struct.pack("<II", len(js), 0x4E4F534A) + js \
    + struct.pack("<II", len(out), 0x004E4942) + bytes(out)
open(dst, "wb").write(glb)
print(f"{dst}: {len(b)//1024} KB -> {len(glb)//1024} KB, textures {size}")
