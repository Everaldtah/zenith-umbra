"""Shared modelling + bake kit for the blendC weapon scripts (hammer, axe, bows, arrows), after blender/blaster.py.

A weapon script does:
    import wc_kit as K
    K.init(PALETTE)                      # factory scene + one material per palette entry
    ... build parts with K.prism / K.box / K.cyl / K.lathe / K.loft / K.torus / K.ribbon ..., K.bevel(...)
    K.finish(parts, "name", detail=..., frame="hammer" | "bow" | "arrow" | "card", res=2048)

Frames: every weapon is modelled in a design frame with its long axis on Blender +Z; finish() turns it into the game's
glTF frame (see weapons/BRIEF.md). glTF (x, y, z) = Blender (x, z, -y).
  hammer / axe : no turn (haft up Blender +Z = glTF +Y, head face on +X)
  bow / arrow / card : turned +90 deg about X (design +Z -> glTF +Z, design +Y -> glTF +Y)
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Quaternion

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(ARGS[0]) if ARGS else None
PREVIEW = os.path.abspath(ARGS[1]) if len(ARGS) > 1 else None
FAST = "fast" in ARGS[2:]
WORK = os.path.join(os.path.expanduser("~"), "Projects", "zu-haruto-upgrade", "work", "blendC")

PALETTE = {}
MATS = {}
scene = None
col = None


def init(palette):
    global scene, col
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    col = scene.collection
    PALETTE.clear(); PALETTE.update(palette); MATS.clear()
    for name in PALETTE:
        m = bpy.data.materials.new(name); m.use_nodes = True; MATS[name] = m


# ------------------------------------------------------------------ basics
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
    if o.rotation_euler[:] != (0, 0, 0) or o.location[:] != (0, 0, 0) or o.scale[:] != (1, 1, 1):
        pass
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)


def bevel(o, w, seg=2, angle=35, profile=0.6):
    m = o.modifiers.new("bevel", "BEVEL"); m.width = w; m.segments = seg
    m.limit_method = "ANGLE"; m.angle_limit = math.radians(angle); m.harden_normals = False; m.profile = profile
    return o


def boolean(o, cutter, op="DIFFERENCE"):
    m = o.modifiers.new("bool", "BOOLEAN"); m.object = cutter; m.operation = op; m.solver = "EXACT"
    apply_mods(o); bpy.data.objects.remove(cutter, do_unlink=True)
    return o


def _close(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _ax(axis, u, v, h):
    """local (u, v) across an axis and h along it -> xyz"""
    if axis == "Z": return (u, v, h)
    if axis == "X": return (h, u, v)
    return (u, h, v)          # Y: u -> x, v -> z


def _plane(axis, a, b, d):
    """a 2D point (a, b) in the plane across `axis` at depth d: X -> (d, a, b), Y -> (a, d, b), Z -> (a, b, d)"""
    if axis == "X": return (d, a, b)
    if axis == "Y": return (a, d, b)
    return (a, b, d)


def prism(name, pts, axis, d0, d1, mat):
    """a prism: a 2D silhouette in the plane across `axis` pushed from d0 to d1 along it.
    axis X: pts are (y, z); axis Y: (x, z); axis Z: (x, y)"""
    bm = bmesh.new()
    a = [bm.verts.new(_plane(axis, p[0], p[1], d0)) for p in pts]
    b = [bm.verts.new(_plane(axis, p[0], p[1], d1)) for p in pts]
    bm.faces.new(a[::-1]); bm.faces.new(b)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    _close(bm)
    return obj_from_bm(bm, name, mat)


def box(name, size, loc, mat, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = obj_from_bm(bm, name, mat); o.location = loc; o.rotation_euler = rot
    return o


def lathe(name, prof, mat, axis="Z", center=(0, 0, 0), seg=32, phase=0.0, closed=False, scale_uv=(1.0, 1.0)):
    """revolve a profile [(r, h), ...] about an axis through `center`. r == 0 at an end closes it to a pole, r > 0 at an
    end is capped flat. closed=True: the profile is a closed loop (a ring / a walled bell): no caps.
    scale_uv squashes the ring (e.g. (1, 0.8) for an oval section)"""
    bm = bmesh.new()
    angs = [phase + 2 * math.pi * k / seg for k in range(seg)]
    c = Vector(center)
    rings = []
    for r, h in prof:
        if r <= 1e-9 and not closed:
            rings.append([bm.verts.new(Vector(_ax(axis, 0, 0, h)) + c)])
        else:
            rings.append([bm.verts.new(Vector(_ax(axis, r * math.cos(a) * scale_uv[0], r * math.sin(a) * scale_uv[1], h)) + c) for a in angs])
    n = len(rings)
    pairs = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if closed else [])
    for i, j in pairs:
        A, B = rings[i], rings[j]
        if len(A) == 1 and len(B) == 1: continue
        for k in range(seg):
            k2 = (k + 1) % seg
            if len(A) == 1: bm.faces.new((A[0], B[k], B[k2]))
            elif len(B) == 1: bm.faces.new((A[k], B[0], A[k2]))
            else: bm.faces.new((A[k], B[k], B[k2], A[k2]))
    if not closed:
        if len(rings[0]) > 1: bm.faces.new(rings[0][::-1])
        if len(rings[-1]) > 1: bm.faces.new(rings[-1])
    _close(bm)
    return obj_from_bm(bm, name, mat)


def cyl(name, r0, r1, h0, h1, mat, axis="Z", center=(0, 0, 0), seg=32, phase=0.0):
    return lathe(name, [(r0, h0), (r1, h1)], mat, axis, center, seg, phase)


def torus(name, R, r, mat, axis="Z", center=(0, 0, 0), seg=40, rseg=10, arc=None):
    """a torus about `axis` (optionally just an arc (a0, a1) in radians, capped)"""
    bm = bmesh.new()
    c = Vector(center)
    full = arc is None
    a0, a1 = (0, 2 * math.pi) if full else arc
    nseg = seg if full else seg + 1
    rings = []
    for i in range(nseg):
        t = a0 + (a1 - a0) * i / (seg if not full else seg)
        ring = []
        for j in range(rseg):
            p = 2 * math.pi * j / rseg
            rr = R + r * math.cos(p)
            ring.append(bm.verts.new(Vector(_ax(axis, rr * math.cos(t), rr * math.sin(t), r * math.sin(p))) + c))
        rings.append(ring)
    for i in range(seg if full else seg):
        A, B = rings[i], rings[(i + 1) % nseg]
        for j in range(rseg):
            j2 = (j + 1) % rseg
            bm.faces.new((A[j], B[j], B[j2], A[j2]))
    if not full:
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    _close(bm)
    return obj_from_bm(bm, name, mat)


def loft(name, sections, mat, cap=True, closed_ring=True):
    """sections: a list of rings of 3D points (same count each); quads between them, n-gon caps at both ends"""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in s] for s in sections]
    m = len(sections[0])
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for k in range(m if closed_ring else m - 1):
            k2 = (k + 1) % m
            bm.faces.new((A[k], B[k], B[k2], A[k2]))
    if cap:
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    _close(bm)
    return obj_from_bm(bm, name, mat)


def octagon(hw, hh, c, cx=0.0, cy=0.0):
    """a w x h rectangle (half sizes) with its corners chamfered by c: 8 points, counter-clockwise"""
    return [(cx + hw, cy - hh + c), (cx + hw, cy + hh - c), (cx + hw - c, cy + hh), (cx - hw + c, cy + hh),
            (cx - hw, cy + hh - c), (cx - hw, cy - hh + c), (cx - hw + c, cy - hh), (cx + hw - c, cy - hh)]


def catmull(pts, n=6, closed=False):
    """Catmull-Rom through the control points (2D or 3D tuples), n samples per span"""
    P = [Vector(p) for p in pts]
    out = []
    m = len(P)
    spans = m if closed else m - 1
    for i in range(spans):
        p0 = P[(i - 1) % m] if (closed or i > 0) else P[0] * 2 - P[1]
        p1 = P[i % m]; p2 = P[(i + 1) % m]
        p3 = P[(i + 2) % m] if (closed or i + 2 < m) else P[-1] * 2 - P[-2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            v = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append(tuple(v))
    if not closed: out.append(tuple(P[-1]))
    return out


def offset2d(pts, d, closed=False):
    """offset a 2D polyline by d along its left normal (per-vertex, mitred by averaging)"""
    out = []
    n = len(pts)
    for i in range(n):
        if closed:
            a = Vector(pts[(i - 1) % n]); b = Vector(pts[(i + 1) % n])
        else:
            a = Vector(pts[max(0, i - 1)]); b = Vector(pts[min(n - 1, i + 1)])
        t = (b - a).normalized()
        nn = Vector((-t.y, t.x))
        out.append(tuple(Vector(pts[i]) + nn * d))
    return out


def ribbon(name, pts, axis, depth0, depth1, w0, w1, mat, closed=False, widths=None):
    """a band following a 2D polyline in the plane across `axis` (same (a, b) convention as prism), its in-plane width
    from offset w0 to w1 (left-normal offsets, may be per-point via `widths` [(w0, w1), ...]), thickness depth0..depth1"""
    if widths is None: widths = [(w0, w1)] * len(pts)
    inner = []; outer = []
    n = len(pts)
    for i in range(n):
        if closed:
            a = Vector(pts[(i - 1) % n]); b = Vector(pts[(i + 1) % n])
        else:
            a = Vector(pts[max(0, i - 1)]); b = Vector(pts[min(n - 1, i + 1)])
        t = (b - a).normalized(); nn = Vector((-t.y, t.x)); p = Vector(pts[i])
        inner.append(p + nn * widths[i][0]); outer.append(p + nn * widths[i][1])
    secs = []
    for i in range(n):
        q0, q1 = inner[i], outer[i]
        secs.append([_plane(axis, q0.x, q0.y, depth0), _plane(axis, q1.x, q1.y, depth0),
                     _plane(axis, q1.x, q1.y, depth1), _plane(axis, q0.x, q0.y, depth1)])
    if closed: secs.append(secs[0])
    return loft(name, secs, mat, cap=not closed)


def path(*segments, n=6):
    """open Catmull-Rom segments joined end to start (the joints stay sharp corners)"""
    out = []
    for s in segments:
        pts = catmull(s, n) if len(s) > 2 else [tuple(p) for p in s]
        out += pts if not out else pts[1:]
    return out


def edge_strip(name, pts, axis, section, mat, scale=None, depth0=0.0):
    """loft a closed 2D cross-section [(offset, depth), ...] along a 2D curve in the plane across `axis`: `offset` runs
    along the curve's left normal (in plane), `depth` across the plane (around depth0). scale(t) in 0..1 -> factor"""
    n = len(pts)
    secs = []
    for i in range(n):
        a = Vector(pts[max(0, i - 1)]); b = Vector(pts[min(n - 1, i + 1)])
        t = (b - a).normalized(); nn = Vector((-t.y, t.x)); p = Vector(pts[i])
        s = scale(i / (n - 1)) if scale else 1.0
        ring = []
        for o, d in section:
            q = p + nn * o * s
            ring.append(_plane(axis, q.x, q.y, depth0 + d * max(s, 0.45)))
        secs.append(ring)
    return loft(name, secs, mat)


class Curve2:
    """a dense 2D polyline with arc-length lookups: at(s) -> (point, unit tangent), s in 0..1"""

    def __init__(self, pts):
        self.P = [Vector(p) for p in pts]
        self.L = [0.0]
        for i in range(1, len(self.P)): self.L.append(self.L[-1] + (self.P[i] - self.P[i - 1]).length)
        self.total = self.L[-1]

    def at(self, s):
        d = max(0.0, min(1.0, s)) * self.total
        lo, hi = 0, len(self.L) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.L[mid] <= d: lo = mid
            else: hi = mid
        seg = self.L[hi] - self.L[lo]
        f = 0.0 if seg < 1e-12 else (d - self.L[lo]) / seg
        p = self.P[lo].lerp(self.P[hi], f)
        t = (self.P[hi] - self.P[lo]).normalized()
        return p, t


def sweep(name, curve, s0, s1, n, section, mat, cap=True):
    """sweep a cross-section along a Curve2 in the YZ plane (2D points are (y, z)). section(s, p, nb) returns a ring of
    3D points; nb is the unit 'right' normal (for a curve running up +Z that is the +Y side)"""
    rings = []
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        p, t = curve.at(s)
        nb = Vector((t.y, -t.x))
        rings.append(section(s, p, nb))
    return loft(name, rings, mat, cap=cap)


def yz(p2, x=0.0):
    """a 2D (y, z) point -> 3D (x, y, z)"""
    return (x, p2[0], p2[1])


def tube(name, pts3, radii, mat, seg=8):
    """a round tube along a 3D polyline with per-point radius, capped"""
    P = [Vector(p) for p in pts3]
    secs = []
    prev_n = None
    for i, p in enumerate(P):
        a = P[max(0, i - 1)]; b = P[min(len(P) - 1, i + 1)]
        t = (b - a).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        n1 = t.cross(ref).normalized() if prev_n is None else (prev_n - t * prev_n.dot(t)).normalized()
        prev_n = n1
        n2 = t.cross(n1)
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        secs.append([tuple(p + (n1 * math.cos(2 * math.pi * k / seg) + n2 * math.sin(2 * math.pi * k / seg)) * r) for k in range(seg)])
    return loft(name, secs, mat)


def mirror_copy(o, axis="X"):
    """a mirrored duplicate (mesh mirrored across the plane through the origin, normals fixed)"""
    me = o.data.copy()
    s = {"X": (-1, 1, 1), "Y": (1, -1, 1), "Z": (1, 1, -1)}[axis]
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.scale(bm, vec=s, verts=bm.verts)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    c = bpy.data.objects.new(o.name + "_m", me); col.objects.link(c)
    c.location = Vector(o.location) * Vector(s)
    r = o.rotation_euler
    c.rotation_euler = r
    for m in o.modifiers:
        if m.type == "BEVEL":
            bevel(c, m.width, m.segments, math.degrees(m.angle_limit), m.profile)
    return c


def bake_mods(o):
    """apply modifiers + the object transform into the mesh (so a mirror_copy of it is exact)"""
    apply_mods(o); activate(o)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


# ------------------------------------------------------------------ finish: join, UV, bake, export, previews
FRAME_ROT = {"hammer": None, "axe": None, "bow": ("X", 90), "arrow": ("X", 90), "card": ("X", 90)}


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def finish(parts, name, detail, frame, res=2048, up=(0.0, 0.0, 1.0), light=(0.80, 0.16, 0.08), ao_min=0.55,
           emit_strength=3.0, sharp=40, view="hammer", uv_angle=60, island=0.006, tex_name=None):
    tex_name = tex_name or name
    if FAST: res = min(res, 512)
    for o in parts: apply_mods(o)
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object; obj.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # weld exact duplicates only (keeps hard seams between parts)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(obj.data); bm.free()
    bpy.ops.object.shade_smooth()
    obj.data.set_sharp_from_angle(angle=math.radians(sharp))
    me = obj.data
    print("TRIS", name, tri_count(me))

    activate(obj)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(uv_angle), island_margin=island)
    bpy.ops.object.mode_set(mode="OBJECT")

    # ---- bake
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
    bake = scene.render.bake; bake.margin = max(4, res // 256)
    upv = Vector(up).normalized()
    hs = [upv.dot(v.co) for v in me.vertices]; hmin, hmax = min(hs), max(hs)
    os.makedirs(os.path.join(WORK, tex_name), exist_ok=True)
    imgs = {k: bpy.data.images.new(f"{tex_name}_{k}", res, res, alpha=False) for k in ("albedo", "rm", "emit")}
    for im in imgs.values(): im.colorspace_settings.name = "Non-Color"
    imgs["albedo"].colorspace_settings.name = "sRGB"; imgs["emit"].colorspace_settings.name = "sRGB"

    def setup(kind):
        for mname, m in MATS.items():
            if mname not in PALETTE: continue
            base, rough, metal, em = PALETTE[mname][:4]
            nt = m.node_tree; nt.nodes.clear(); L = nt.links
            out = nt.nodes.new("ShaderNodeOutputMaterial"); emi = nt.nodes.new("ShaderNodeEmission")
            L.new(emi.outputs[0], out.inputs[0])
            tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = imgs[kind]; nt.nodes.active = tex
            if kind == "rm":
                emi.inputs[0].default_value = (0.0, rough, metal, 1)
            elif kind == "emit":
                emi.inputs[0].default_value = (*(em[0] if em else (0, 0, 0)), 1)
            else:
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                dn = nt.nodes.new("ShaderNodeVectorMath"); dn.operation = "DOT_PRODUCT"
                L.new(geo.outputs["Normal"], dn.inputs[0]); dn.inputs[1].default_value = upv
                upm = nt.nodes.new("ShaderNodeMapRange"); upm.inputs[1].default_value = -1; upm.inputs[2].default_value = 1
                L.new(dn.outputs["Value"], upm.inputs[0])
                dp = nt.nodes.new("ShaderNodeVectorMath"); dp.operation = "DOT_PRODUCT"
                L.new(geo.outputs["Position"], dp.inputs[0]); dp.inputs[1].default_value = upv
                hgt = nt.nodes.new("ShaderNodeMapRange"); hgt.inputs[1].default_value = hmin; hgt.inputs[2].default_value = hmax
                L.new(dp.outputs["Value"], hgt.inputs[0])
                l1 = nt.nodes.new("ShaderNodeMath"); l1.operation = "MULTIPLY_ADD"
                L.new(upm.outputs[0], l1.inputs[0]); l1.inputs[1].default_value = light[1]; l1.inputs[2].default_value = light[0]
                l2 = nt.nodes.new("ShaderNodeMath"); l2.operation = "MULTIPLY_ADD"
                L.new(hgt.outputs[0], l2.inputs[0]); l2.inputs[1].default_value = light[2]; L.new(l1.outputs[0], l2.inputs[2])
                ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = detail * 5; ao.samples = 16
                aom = nt.nodes.new("ShaderNodeMapRange"); aom.inputs[3].default_value = ao_min; aom.inputs[4].default_value = 1.0
                L.new(ao.outputs["AO"], aom.inputs[0])
                bev = nt.nodes.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = detail; bev.samples = 8
                dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
                L.new(bev.outputs[0], dot.inputs[0]); L.new(geo.outputs["Normal"], dot.inputs[1])
                edge = nt.nodes.new("ShaderNodeMapRange"); edge.inputs[1].default_value = 0.985; edge.inputs[2].default_value = 0.90
                L.new(dot.outputs["Value"], edge.inputs[0])
                rgb = nt.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = (*base, 1)
                m1 = nt.nodes.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.blend_type = "MULTIPLY"; m1.inputs[0].default_value = 1
                L.new(rgb.outputs[0], m1.inputs[6])
                comb = nt.nodes.new("ShaderNodeMath"); comb.operation = "MULTIPLY"
                L.new(l2.outputs[0], comb.inputs[0]); L.new(aom.outputs[0], comb.inputs[1])
                gray = nt.nodes.new("ShaderNodeCombineColor")
                for i in range(3): L.new(comb.outputs[0], gray.inputs[i])
                L.new(gray.outputs[0], m1.inputs[7])
                m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "SCREEN"
                amt = nt.nodes.new("ShaderNodeMath"); amt.operation = "MULTIPLY"
                amt.inputs[1].default_value = PALETTE[mname][4] if len(PALETTE[mname]) > 4 else (0.45 if metal < 0.5 else 0.6)
                L.new(edge.outputs[0], amt.inputs[0]); L.new(amt.outputs[0], m2.inputs[0])
                L.new(m1.outputs[2], m2.inputs[6]); m2.inputs[7].default_value = (1.0, 0.96, 0.88, 1)
                L.new(m2.outputs[2], emi.inputs[0])
                if em:
                    for l in list(emi.inputs[0].links): nt.links.remove(l)
                    emi.inputs[0].default_value = (*base, 1)

    for kind in ("albedo", "rm", "emit"):
        setup(kind)
        scene.cycles.samples = (64 if not FAST else 8) if kind == "albedo" else 1
        activate(obj)
        bpy.ops.object.bake(type="EMIT")
        path = os.path.join(WORK, tex_name, f"{tex_name}_{kind}.png")
        imgs[kind].filepath_raw = path; imgs[kind].file_format = "PNG"; imgs[kind].save()
    return final_material_export(obj, name, imgs, emit_strength, frame, view)


def final_material_export(obj, name, imgs, emit_strength, frame, view, double_sided=False):
    obj.data.materials.clear()
    fm = bpy.data.materials.new(name); fm.use_nodes = True; obj.data.materials.append(fm)
    fm.use_backface_culling = not double_sided
    nt = fm.node_tree; nt.nodes.clear(); L = nt.links
    out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled"); L.new(p.outputs[0], out.inputs[0])
    ta = nt.nodes.new("ShaderNodeTexImage"); ta.image = imgs["albedo"]; L.new(ta.outputs[0], p.inputs["Base Color"])
    tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = imgs["rm"]
    sp = nt.nodes.new("ShaderNodeSeparateColor"); L.new(tr.outputs[0], sp.inputs[0])
    L.new(sp.outputs["Green"], p.inputs["Roughness"]); L.new(sp.outputs["Blue"], p.inputs["Metallic"])
    te = nt.nodes.new("ShaderNodeTexImage"); te.image = imgs["emit"]
    L.new(te.outputs[0], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = emit_strength

    # the game frame
    rot = FRAME_ROT[frame]
    if rot:
        activate(obj)
        obj.rotation_euler = (math.radians(rot[1]), 0, 0) if rot[0] == "X" else (0, 0, math.radians(rot[1]))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    me = obj.data
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    gmin = (min(xs), min(zs), -max(ys)); gmax = (max(xs), max(zs), -min(ys))
    print("GLTF_BBOX", name, "min", tuple(round(c, 4) for c in gmin), "max", tuple(round(c, 4) for c in gmax))
    print("TRIS_FINAL", name, tri_count(me), "TEX", imgs["albedo"].size[0])
    if OUT:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        activate(obj)
        try:
            bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True,
                                      export_image_format="WEBP")
            print("export webp")
        except Exception as e:
            print("webp export failed, AUTO:", e)
            bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True,
                                      export_image_format="AUTO")
        print("EXPORTED", OUT, os.path.getsize(OUT))
    if PREVIEW:
        previews(obj, view)
    return obj


VIEWS = {
    # 3/4 camera direction (from the object toward the camera, Blender axes), resolution, side view direction + up
    "hammer": (Vector((0.55, -1.0, 0.32)), (1000, 1400), Vector((0, -1, 0)), (1000, 1300)),
    "axe": (Vector((0.55, -1.0, 0.32)), (1000, 1400), Vector((0, -1, 0)), (1000, 1300)),
    "bow": (Vector((1.0, -0.35, 0.45)), (1400, 1000), Vector((1, 0, 0)), (1400, 800)),
    "arrow": (Vector((1.0, -0.5, 0.5)), (1400, 700), Vector((1, 0, 0)), (1400, 500)),
    "card": (Vector((1.0, -0.35, 0.55)), (1000, 1000), Vector((1, 0, 0)), (1000, 1000)),
}
ROLL = {"card": math.radians(90)}


def previews(obj, view, lens=60):
    me = obj.data
    vs = [obj.matrix_world @ v.co for v in me.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    c = (mn + mx) / 2; size = (mx - mn).length
    # the camera sees the template's dark grey; reflections and bounce see a soft studio dome (brighter overhead), so
    # metals read as metal rather than mirroring the backdrop
    w = bpy.data.worlds.new("w"); scene.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear(); L = nt.links
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bgc = nt.nodes.new("ShaderNodeBackground"); bgc.inputs[0].default_value = (0.13, 0.15, 0.19, 1); bgc.inputs[1].default_value = 0.8
    bge = nt.nodes.new("ShaderNodeBackground"); bge.inputs[1].default_value = 1.0
    tcn = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); L.new(tcn.outputs["Generated"], sep.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = -1; mr.inputs[2].default_value = 1
    mr.inputs[3].default_value = 0.18; mr.inputs[4].default_value = 1.25; L.new(sep.outputs["Z"], mr.inputs[0])
    tint = nt.nodes.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"; tint.inputs[0].default_value = 1
    tint.inputs[6].default_value = (0.62, 0.64, 0.68, 1)
    gc = nt.nodes.new("ShaderNodeCombineColor")
    for i in range(3): L.new(mr.outputs[0], gc.inputs[i])
    L.new(gc.outputs[0], tint.inputs[7]); L.new(tint.outputs[2], bge.inputs[0])
    lp = nt.nodes.new("ShaderNodeLightPath"); mix = nt.nodes.new("ShaderNodeMixShader")
    L.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); L.new(bge.outputs[0], mix.inputs[1]); L.new(bgc.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs[0])
    sun =bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); col.objects.link(sun)
    sun.data.energy = 3.2; sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
    rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN")); col.objects.link(rim)
    rim.data.energy = 2.0; rim.rotation_euler = (math.radians(-60), 0, math.radians(200))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); col.objects.link(cam); scene.camera = cam
    scene.view_settings.view_transform = "AgX"
    scene.cycles.samples = 24 if FAST else 80
    d34, res34, dside, resside = VIEWS[view]
    # 3/4 perspective: back off until every bbox corner is inside the frame
    cam.data.type = "PERSP"; cam.data.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = res34
    cam.data.sensor_fit = "AUTO"
    dirv = d34.normalized()
    corners = [Vector((x, y, z)) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
    rotq = (-dirv).to_track_quat("-Z", "Y")
    if view in ROLL: rotq = rotq @ Quaternion((0, 0, 1), ROLL[view])
    aspect = res34[0] / res34[1]
    fov = 2 * math.atan(36 / 2 / lens)          # horizontal if landscape (AUTO fit uses the larger side)
    tan_h = math.tan(fov / 2) if aspect >= 1 else math.tan(fov / 2) * aspect
    tan_v = tan_h / aspect
    inv = rotq.to_matrix().transposed()
    dist = 0.1
    for p in corners:
        q = inv @ (p - c)
        dist = max(dist, abs(q.x) / (tan_h * 0.9) - q.z, abs(q.y) / (tan_v * 0.9) - q.z)
    cam.location = c + dirv * dist
    cam.rotation_euler = rotq.to_euler()
    scene.render.filepath = PREVIEW; bpy.ops.render.render(write_still=True)
    print("PREVIEW", PREVIEW)
    # orthographic side view
    cam.data.type = "ORTHO"
    scene.render.resolution_x, scene.render.resolution_y = resside
    ds = dside.normalized()
    rq = (-ds).to_track_quat("-Z", "Y")
    if view in ROLL: rq = rq @ Quaternion((0, 0, 1), ROLL[view])
    inv = rq.to_matrix().transposed()
    ext_x = max(abs((inv @ (p - c)).x) for p in corners); ext_y = max(abs((inv @ (p - c)).y) for p in corners)
    asp = resside[0] / resside[1]
    cam.data.ortho_scale = 2.15 * max(ext_x, ext_y * asp) if asp >= 1 else 2.15 * max(ext_y, ext_x / asp)
    cam.location = c + ds * size * 2; cam.rotation_euler = rq.to_euler()
    cam.data.clip_end = size * 10
    side = PREVIEW.replace("preview.png", "preview_side.png") if PREVIEW.endswith("preview.png") else PREVIEW[:-4] + "_side.png"
    scene.render.filepath = side; bpy.ops.render.render(write_still=True)
    print("PREVIEW_SIDE", side)
