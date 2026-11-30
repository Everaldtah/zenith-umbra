"""Shared helpers for the ZENITH//UMBRA weapon builds - the pipeline of blaster.py (palette -> per-part materials, prisms,
lathes, tori, booleans, bevels, join, auto-smooth, smart UV, Cycles EMIT bakes of a painted albedo / roughness-metal /
emission, ONE Principled material, GLB export, preview renders), generalised:

* every shape is authored in glTF axes - x right, y up, z forward (muzzle / toe) - and converted to Blender (x, -z, y)
  as it is created, so the numbers in the weapon scripts are the frames of the brief;
* `finish()` takes named groups ({"body": [...], "cone": [...]}): each group is joined into its own object (its own
  glTF node, optional origin), all groups share ONE UV atlas, ONE baked texture set and ONE material.
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

G2B = Matrix.Rotation(math.radians(90), 4, "X")      # glTF (x, y, z) -> Blender (x, -z, y)
I4 = Matrix.Identity(4)
PALETTE, MATS, S = {}, {}, {}


def hexlin(h, k=1.0):
    """'#rrggbb' (sRGB) -> linear RGB tuple, optionally scaled"""
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(k * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)


def init(palette):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S["scene"] = bpy.context.scene; S["col"] = S["scene"].collection
    PALETTE.clear(); PALETTE.update(palette); MATS.clear()
    for name in palette:
        m = bpy.data.materials.new(name); m.use_nodes = True; MATS[name] = m


# ------------------------------------------------------------------ transforms (glTF frame)
def T(x=0.0, y=0.0, z=0.0): return Matrix.Translation((x, y, z))
def Rx(d): return Matrix.Rotation(math.radians(d), 4, "X")
def Ry(d): return Matrix.Rotation(math.radians(d), 4, "Y")
def Rz(d): return Matrix.Rotation(math.radians(d), 4, "Z")
def Sc(x, y=None, z=None): return Matrix.Diagonal((x, x if y is None else y, x if z is None else z, 1.0))


def mesh_obj(bm, name, mat, M=None, fix_normals=True):
    bmesh.ops.transform(bm, matrix=G2B @ (M if M is not None else I4), verts=bm.verts)
    if fix_normals: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); S["col"].objects.link(o)
    o.data.materials.append(MATS[mat])
    return o


def activate(o):
    for x in bpy.context.selected_objects: x.select_set(False)
    bpy.context.view_layer.objects.active = o; o.select_set(True)


def apply_mods(o):
    activate(o)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)


def bevel(o, w, seg=2, angle=35, profile=0.6):
    m = o.modifiers.new("bevel", "BEVEL"); m.width = w; m.segments = seg
    m.limit_method = "ANGLE"; m.angle_limit = math.radians(angle); m.harden_normals = False; m.profile = profile
    return o


def boolean(o, cutter, op="DIFFERENCE", transfer=False):
    m = o.modifiers.new("bool", "BOOLEAN"); m.object = cutter; m.operation = op; m.solver = "EXACT"
    if transfer: m.material_mode = "TRANSFER"
    apply_mods(o); bpy.data.objects.remove(cutter, do_unlink=True)
    return o


# ------------------------------------------------------------------ primitives (glTF frame)
def prism(name, pts, axis, a0, a1, mat, M=None):
    """a 2D outline pushed along an axis: axis 'x' takes (z, y) points, 'y' takes (x, z), 'z' takes (x, y)"""
    def P(p, a):
        u, v = p
        return {"x": (a, v, u), "y": (u, a, v), "z": (u, v, a)}[axis]
    bm = bmesh.new()
    A = [bm.verts.new(P(p, a0)) for p in pts]; B = [bm.verts.new(P(p, a1)) for p in pts]
    bm.faces.new(A[::-1]); bm.faces.new(B)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((A[i], A[j], B[j], B[i]))
    return mesh_obj(bm, name, mat, M)


def lathe(name, prof, mat, seg=32, axis="z", M=None, phase=0.0, loop=False, arc=None, cap=True):
    """revolve a (t, r) profile about an axis through the origin ('z': t = z; 'x': t = x; 'y': t = y).
    loop=True: the profile is a closed outline (a ring); arc=(a0, a1) degrees: a partial sweep with end caps"""
    bm = bmesh.new()
    full = arc is None
    a0, a1 = (0.0, 360.0) if full else arc
    nseg = seg if full else max(2, seg)
    angs = [math.radians(phase + a0 + (a1 - a0) * k / nseg) for k in range(nseg if full else nseg + 1)]

    def P(t, r, a):
        c, s = r * math.cos(a), r * math.sin(a)
        return {"z": (c, s, t), "x": (t, c, s), "y": (s, t, c)}[axis]
    rings = []
    for t, r in prof:
        if r < 1e-7: rings.append([bm.verts.new(P(t, 0, 0))])
        else: rings.append([bm.verts.new(P(t, r, a)) for a in angs])
    m = len(angs)
    pairs = list(zip(range(len(rings) - 1), range(1, len(rings))))
    if loop: pairs.append((len(rings) - 1, 0))
    for i, j in pairs:
        A, B = rings[i], rings[j]
        for k in range(m if full else m - 1):
            k2 = (k + 1) % m
            if len(A) == 1 and len(B) == 1: continue
            if len(A) == 1: bm.faces.new((A[0], B[k], B[k2]))
            elif len(B) == 1: bm.faces.new((A[k], A[k2], B[0]))
            else: bm.faces.new((A[k], A[k2], B[k2], B[k]))
    if full and cap and not loop:
        if len(rings[0]) > 1: bm.faces.new(rings[0])
        if len(rings[-1]) > 1: bm.faces.new(rings[-1])
    if not full:
        # end caps: the profile outline at each end of the sweep
        for idx in (0, -1):
            vs = []
            for rg in rings:
                v = rg[0] if len(rg) == 1 else rg[idx]
                if not vs or vs[-1] is not v: vs.append(v)
            if len(vs) >= 3:
                try: bm.faces.new(vs)
                except ValueError: pass
    return mesh_obj(bm, name, mat, M)


def cyl(name, r0, r1, t0, t1, mat, seg=32, axis="z", M=None, phase=0.0):
    return lathe(name, [(t0, 0.0), (t0, r0), (t1, r1), (t1, 0.0)], mat, seg, axis, M, phase)


def tube(name, r_in, r_out, t0, t1, mat, seg=32, axis="z", M=None, phase=0.0, arc=None):
    """a hollow ring / sleeve"""
    return lathe(name, [(t0, r_in), (t0, r_out), (t1, r_out), (t1, r_in)], mat, seg, axis, M, phase, loop=True, arc=arc)


def torus(name, R, r, mat, seg=32, rseg=8, axis="z", M=None, arc=None):
    prof = [(r * math.sin(2 * math.pi * k / rseg), R + r * math.cos(2 * math.pi * k / rseg)) for k in range(rseg)]
    return lathe(name, prof, mat, seg, axis, M, loop=True, arc=arc)


def box(name, size, center, mat, M=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    return mesh_obj(bm, name, mat, M)


def sphere(name, r, center, mat, seg=12, rings=6, M=None, scale=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    return mesh_obj(bm, name, mat, M)


def superellipse(a, b, n=4.0, count=32, cx=0.0, cy=0.0, phase=0.0):
    pts = []
    for k in range(count):
        t = 2 * math.pi * k / count + phase
        c, s = math.cos(t), math.sin(t)
        pts.append((cx + a * math.copysign(abs(c) ** (2 / n), c), cy + b * math.copysign(abs(s) ** (2 / n), s)))
    return pts


def crescent(R, r_in, off, count=40, rot=0.0):
    """2D crescent moon: a disc of radius R minus a disc of radius r_in shifted by `off` along +u, then rotated (deg)"""
    pts = []
    # intersection angle on the outer circle: |P - off| = r_in, P = R(cos a, sin a)
    ca = (R * R + off * off - r_in * r_in) / (2 * R * off)
    a_o = math.acos(max(-1, min(1, ca)))
    for k in range(count + 1):                      # outer arc, the part away from the bite
        a = a_o + (2 * math.pi - 2 * a_o) * k / count
        pts.append((R * math.cos(a), R * math.sin(a)))
    p_end = pts[-1]
    b0 = math.atan2(p_end[1], p_end[0] - off); b1 = math.atan2(pts[0][1], pts[0][0] - off)
    if b1 > b0: b1 -= 2 * math.pi
    for k in range(1, count):                       # inner arc back (the bite)
        b = b0 + (b1 - b0) * k / count
        pts.append((off + r_in * math.cos(b), r_in * math.sin(b)))
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def tomoe_comma(Rm, ang0=0.0, n=11):
    """one comma of a mitsudomoe inside a circle of radius Rm: a round head and a tail curling around the centre"""
    d, h, sweep = 0.42 * Rm, 0.275 * Rm, math.radians(150)
    spine = []
    for k in range(n + 1):
        t = k / n
        a = math.radians(ang0) + sweep * t
        rho = d + t * (0.92 * Rm - d - 0.02 * Rm)
        spine.append((rho * math.cos(a), rho * math.sin(a), h * (1 - t) ** 1.15 + 0.004 * Rm))
    left, right = [], []
    for k, (x, y, w) in enumerate(spine):
        x0, y0 = spine[max(0, k - 1)][:2]; x1, y1 = spine[min(n, k + 1)][:2]
        tx, ty = x1 - x0, y1 - y0; L = math.hypot(tx, ty) or 1; nx, ny = -ty / L, tx / L
        left.append((x + nx * w, y + ny * w)); right.append((x - nx * w, y - ny * w))
    # head: a half circle round the start, from right back to left
    x, y, w = spine[0]
    tx, ty = spine[1][0] - x, spine[1][1] - y; base = math.atan2(ty, tx)
    head = [(x + w * math.cos(base + math.pi / 2 + math.pi * k / 8), y + w * math.sin(base + math.pi / 2 + math.pi * k / 8)) for k in range(1, 8)]
    return head + right + left[::-1]


def offset_poly(pts, d):
    """offset a closed 2D outline inward by d (outward for d < 0), mitred corners"""
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    sgn = 1 if area > 0 else -1
    n = len(pts); out = []
    norms = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0) or 1
        norms.append((-(y1 - y0) / L * sgn, (x1 - x0) / L * sgn))
    for i in range(n):
        a, b = norms[i - 1], norms[i]
        k = d / max(0.25, 1 + a[0] * b[0] + a[1] * b[1])
        out.append((pts[i][0] + (a[0] + b[0]) * k, pts[i][1] + (a[1] + b[1]) * k))
    return out


def outline_ring(name, pts, d_out, d_in, axis, a0, a1, mat, M=None):
    """a flat border line following an outline: the outline offset by d_out minus the outline offset by d_in"""
    o = prism(name, offset_poly(pts, d_out), axis, a0, a1, mat, M)
    lo, hi = min(a0, a1), max(a0, a1)
    c = prism(name + "_cut", offset_poly(pts, d_in), axis, lo - 0.01, hi + 0.01, mat, M)
    return boolean(o, c)


# ------------------------------------------------------------------ assembly, bake, export, previews
def join(parts, name):
    for o in parts: apply_mods(o)
    agg = {}
    for o in parts:
        k = o.name.split(".")[0]; agg[k] = agg.get(k, 0) + tri_count(o)
    print("PARTS", name, sorted(agg.items(), key=lambda kv: -kv[1])[:14])
    for x in bpy.context.selected_objects: x.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1: bpy.ops.object.join()
    o = bpy.context.active_object; o.name = name; o.data.name = name
    return o


def tri_count(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)


def bbox_gltf(objs):
    mn = [1e9] * 3; mx = [-1e9] * 3
    for o in objs:
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            g = (w.x, w.z, -w.y)
            for i in range(3): mn[i] = min(mn[i], g[i]); mx[i] = max(mx[i], g[i])
    return mn, mx


def _setup_bake(kind, imgs, zmin, zmax, edge_r, ao_dist, emit_strength):
    for name, m in MATS.items():
        base, rough, metal, em = PALETTE[name]
        nt = m.node_tree; nt.nodes.clear(); L = nt.links
        out = nt.nodes.new("ShaderNodeOutputMaterial"); emi = nt.nodes.new("ShaderNodeEmission")
        L.new(emi.outputs[0], out.inputs[0])
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = imgs[kind]; nt.nodes.active = tex
        if kind == "rm":
            emi.inputs[0].default_value = (0.0, rough, metal, 1)
        elif kind == "emit":
            if em:
                k = min(1.0, em[1] / emit_strength)
                emi.inputs[0].default_value = (em[0][0] * k, em[0][1] * k, em[0][2] * k, 1)
            else:
                emi.inputs[0].default_value = (0, 0, 0, 1)
        else:
            if em:                                  # glowing parts paint flat (their light is the emission map)
                emi.inputs[0].default_value = (*base, 1); continue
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
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = ao_dist; ao.samples = 16
            aomix = nt.nodes.new("ShaderNodeMapRange"); aomix.inputs[3].default_value = 0.55; aomix.inputs[4].default_value = 1.0
            L.new(ao.outputs["AO"], aomix.inputs[0])
            bev = nt.nodes.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = edge_r; bev.samples = 8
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
            m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "SCREEN"
            em_amt = nt.nodes.new("ShaderNodeMath"); em_amt.operation = "MULTIPLY"; em_amt.inputs[1].default_value = 0.45 if metal < 0.5 else 0.6
            L.new(edge.outputs[0], em_amt.inputs[0]); L.new(em_amt.outputs[0], m2.inputs[0])
            L.new(m1.outputs[2], m2.inputs[6]); m2.inputs[7].default_value = (1.0, 0.96, 0.88, 1)
            L.new(m2.outputs[2], emi.inputs[0])


def _fit_camera(cam, objs, target, direction, aspect, margin=0.86):
    corners = []
    for o in objs:
        for v in o.data.vertices: corners.append(o.matrix_world @ v.co)
    d = Vector(direction).normalized()
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    R = cam.rotation_euler.to_matrix().inverted()
    th = math.tan(cam.data.angle_x / 2) if aspect >= 1 else math.tan(cam.data.angle_y / 2)
    tx, ty = (th, th / aspect) if aspect >= 1 else (th * aspect, th)
    lo, hi = 0.01, 50.0
    for _ in range(50):
        D = (lo + hi) / 2; loc = target + d * D; ok = True
        for p in corners[::max(1, len(corners) // 4000)]:
            q = R @ (p - loc); depth = -q.z
            if depth <= 1e-4 or abs(q.x / depth) > tx * margin or abs(q.y / depth) > ty * margin: ok = False; break
        if ok: hi = D
        else: lo = D
    cam.location = target + d * hi


def finish(groups, out_glb, preview=None, preview_side=None, res=2048, maps_dir=None, tag="weapon", edge_r=0.0025,
           ao_dist=0.012, origins=None, offset=(0, 0, 0), emit_strength=3.0, samples=48, cam_dir=(0.62, -0.23, 0.17),
           lens=70, sharp_angle=40, side_from="+x", draft=False):
    scene = S["scene"]
    origins = origins or {}
    objs = []
    for gname, parts in groups.items():
        o = join(parts, gname)
        o.location = G2B @ Vector(offset)
        activate(o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.shade_smooth(); o.data.set_sharp_from_angle(angle=math.radians(sharp_angle))
        if gname in origins:
            scene.cursor.location = G2B @ (Vector(origins[gname]) + Vector(offset))
            bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        objs.append(o)
    stats = {o.name: tri_count(o) for o in objs}
    print("TRIS", stats, "total", sum(stats.values()))
    mn, mx = bbox_gltf(objs)
    print("BBOX_GLTF min", [round(v, 4) for v in mn], "max", [round(v, 4) for v in mx])
    if draft:                                        # geometry check: plain palette materials, previews only
        for name, m in MATS.items():
            base, rough, metal, em = PALETTE[name]
            nt = m.node_tree; nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(p.outputs[0], out.inputs[0])
            p.inputs["Base Color"].default_value = (*base, 1); p.inputs["Roughness"].default_value = rough
            p.inputs["Metallic"].default_value = metal
            if em: p.inputs["Emission Color"].default_value = (*em[0], 1); p.inputs["Emission Strength"].default_value = em[1]
        _previews(objs, preview, preview_side, lens, cam_dir, side_from, samples=24)
        return objs, stats, (mn, mx)

    # one UV atlas over every object
    for x in bpy.context.selected_objects: x.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")

    # bakes
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
    scene.render.bake.margin = max(4, res // 256)
    zs = [(o.matrix_world @ v.co).z for o in objs for v in o.data.vertices]; zmin, zmax = min(zs), max(zs)
    imgs = {k: bpy.data.images.new(f"{tag}_{k}", res, res, alpha=False) for k in ("albedo", "rm", "emit")}
    for im in imgs.values(): im.colorspace_settings.name = "Non-Color"
    imgs["albedo"].colorspace_settings.name = "sRGB"; imgs["emit"].colorspace_settings.name = "sRGB"
    maps_dir = maps_dir or os.path.dirname(out_glb)
    os.makedirs(maps_dir, exist_ok=True)
    for kind in ("albedo", "rm", "emit"):
        _setup_bake(kind, imgs, zmin, zmax, edge_r, ao_dist, emit_strength)
        scene.cycles.samples = samples if kind == "albedo" else 4
        for x in bpy.context.selected_objects: x.select_set(False)
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.bake(type="EMIT")
        path = os.path.join(maps_dir, f"{tag}_{kind}.png")
        imgs[kind].filepath_raw = path; imgs[kind].file_format = "PNG"; imgs[kind].save()
        print("baked", kind, path)

    # the game material
    fm = bpy.data.materials.new(tag); fm.use_nodes = True; fm.use_backface_culling = True   # closed meshes: single-sided
    nt = fm.node_tree; nt.nodes.clear(); L = nt.links
    out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled"); L.new(p.outputs[0], out.inputs[0])
    ta = nt.nodes.new("ShaderNodeTexImage"); ta.image = imgs["albedo"]; L.new(ta.outputs[0], p.inputs["Base Color"])
    tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = imgs["rm"]
    sp = nt.nodes.new("ShaderNodeSeparateColor"); L.new(tr.outputs[0], sp.inputs[0])
    L.new(sp.outputs["Green"], p.inputs["Roughness"]); L.new(sp.outputs["Blue"], p.inputs["Metallic"])
    te = nt.nodes.new("ShaderNodeTexImage"); te.image = imgs["emit"]
    L.new(te.outputs[0], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = emit_strength
    for o in objs:
        o.data.materials.clear(); o.data.materials.append(fm)

    for x in bpy.context.selected_objects: x.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    fmt = "WEBP"
    try:
        bpy.ops.export_scene.gltf(filepath=out_glb, export_format="GLB", use_selection=True, export_apply=True,
                                  export_image_format="WEBP", export_image_quality=92)
    except Exception as e:                           # exporter without WebP
        print("webp export failed:", e); fmt = "AUTO"
        bpy.ops.export_scene.gltf(filepath=out_glb, export_format="GLB", use_selection=True, export_apply=True, export_image_format="AUTO")
    print("EXPORTED", out_glb, os.path.getsize(out_glb), "images", fmt)
    _previews(objs, preview, preview_side, lens, cam_dir, side_from, samples=64)
    return objs, stats, (mn, mx)


def _previews(objs, preview, preview_side, lens, cam_dir, side_from, samples=64):
    """3/4 view and orthographic side view on a dark grey ground"""
    scene = S["scene"]
    if preview or preview_side:
        scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
        col = S["col"]
        w = bpy.data.worlds.new("w"); scene.world = w; w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (0.13, 0.15, 0.19, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); col.objects.link(sun)
        sun.data.energy = 3.2; sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
        rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN")); col.objects.link(rim)
        rim.data.energy = 2.0; rim.rotation_euler = (math.radians(-60), 0, math.radians(200))
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); col.objects.link(cam); scene.camera = cam
        scene.view_settings.view_transform = "AgX"
        scene.cycles.samples = samples; scene.cycles.use_denoising = True
        wv = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        bmn = Vector(tuple(min(p[i] for p in wv) for i in range(3)))
        bmx = Vector(tuple(max(p[i] for p in wv) for i in range(3)))
        ctr = (bmn + bmx) / 2
        if preview:
            cam.data.type = "PERSP"; cam.data.lens = lens
            scene.render.resolution_x, scene.render.resolution_y = 1400, 900
            _fit_camera(cam, objs, ctr, cam_dir, 1400 / 900)
            scene.render.filepath = preview; bpy.ops.render.render(write_still=True); print("preview", preview)
        if preview_side:
            cam.data.type = "ORTHO"
            ext = bmx - bmn
            rx, ry = 1400, 700
            scene.render.resolution_x, scene.render.resolution_y = rx, ry
            sgn = 1 if side_from == "+x" else -1
            cam.location = Vector((ctr.x + sgn * (ext.x + 1.0), ctr.y, ctr.z))
            cam.rotation_euler = Vector((-sgn, 0, 0)).to_track_quat("-Z", "Y").to_euler()
            cam.data.ortho_scale = max(ext.y * 1.12, ext.z * 1.15 * rx / ry)
            cam.data.clip_end = 100
            scene.render.filepath = preview_side; bpy.ops.render.render(write_still=True); print("preview_side", preview_side)
