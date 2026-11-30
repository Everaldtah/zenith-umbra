"""kit_blendB.py - shared helpers for the blendB weapon scripts (ZENITH//UMBRA Overwatch-style weapon upgrade).

Grown from blender/blaster.py (palette -> per-part materials, prisms / lathes / lofts, bevels, booleans, join, smooth by
angle, smart UV, Cycles EMIT bakes of a painted albedo + roughness/metal + emission, ONE Principled material, GLB).

Every part is authored directly in glTF axes (X; Y up; Z forward; metres). finish() joins the parts and turns the mesh
+90 deg about Blender X, so Blender's exporter writes back exactly the authored glTF coordinates.

A material spec may carry `paint(c)`: it builds procedural patterns inside the bake shader (c is a Ctx: the glTF-space
position c.x / c.y / c.z, the normal c.nx / c.ny / c.nz, mesh attributes via c.attr(name) and node helpers) and returns
any of: base (colour), emit (colour, already scaled), flat (0..1: paint flat, no light - glowing areas), rough, metal.
Run:  blender -b --factory-startup -P <weapon>.py -- <out.glb> <preview.png> <preview_side.png> [fast]
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion
from bpy_extras.object_utils import world_to_camera_view

S = dict(parts=[], mats={}, spec={})


def srgb(h, k=1.0):
    """'#rrggbb' -> linear RGB (times k)"""
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(k * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(a[0]); prev = os.path.abspath(a[1]) if len(a) > 1 else None
    side = os.path.abspath(a[2]) if len(a) > 2 else None
    return out, prev, side, ("fast" in a[3:])


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S['parts'].clear(); S['mats'].clear(); S['spec'].clear()


def mat(name, base, rough=0.4, metal=0.0, emit=None, paint=None):
    """emit: (colour, k) - the whole part glows (painted flat; the emission map gets colour * k)"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    S['mats'][name] = m; S['spec'][name] = dict(base=base, rough=rough, metal=metal, emit=emit, paint=paint)
    return name


# ------------------------------------------------------------------------------------------------ objects
def obj_from_bm(bm, name, mats, part=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    for mn in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(S['mats'][mn])
    if part: S['parts'].append(o)
    return o


def activate(o):
    for x in bpy.context.selected_objects: x.select_set(False)
    bpy.context.view_layer.objects.active = o; o.select_set(True)


def apply_mods(o):
    activate(o)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)


def bevel(o, w, seg=3, angle=35, profile=0.6):
    m = o.modifiers.new("bevel", "BEVEL"); m.width = w; m.segments = seg
    m.limit_method = "ANGLE"; m.angle_limit = math.radians(angle); m.harden_normals = False; m.profile = profile
    return o


def boolean(o, cutter, op="DIFFERENCE"):
    if cutter in S['parts']: S['parts'].remove(cutter)
    m = o.modifiers.new("bool", "BOOLEAN"); m.object = cutter; m.operation = op; m.solver = "EXACT"
    activate(o); bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return o


def drop(o):
    if o in S['parts']: S['parts'].remove(o)
    bpy.data.objects.remove(o, do_unlink=True)


def set_attr(o, name, fn):
    """a per-vertex float attribute from fn(Vector co) (authored glTF coordinates)"""
    me = o.data
    a = me.attributes.get(name) or me.attributes.new(name=name, type='FLOAT', domain='POINT')
    vals = [fn(v.co) for v in me.vertices]
    a.data.foreach_set("value", vals)


def mirror_x(o, name=None):
    """a mirrored copy across X = 0 (normals fixed)"""
    me = o.data.copy()
    bm = bmesh.new(); bm.from_mesh(me)
    for v in bm.verts: v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    c = bpy.data.objects.new(name or o.name + "_mx", me); bpy.context.scene.collection.objects.link(c)
    c.matrix_world = o.matrix_world.copy()
    c.location.x = -c.location.x
    S['parts'].append(c)
    return c


# ------------------------------------------------------------------------------------------------ shapes
def _v(axis, a, u, v):
    """a point of a 2D profile (u, v) at depth a along `axis`. x: (u, v) = (z, y) the side view; z: (x, y) the front
    view; y: (x, z) the top view"""
    if axis == 'x': return (a, v, u)
    if axis == 'y': return (u, a, v)
    return (u, v, a)


def prism(name, pts, axis, a0, a1, m):
    bm = bmesh.new()
    A = [bm.verts.new(_v(axis, a0, *p)) for p in pts]
    B = [bm.verts.new(_v(axis, a1, *p)) for p in pts]
    bm.faces.new(A); bm.faces.new(B[::-1])
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((A[i], B[i], B[j], A[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name, m)


def box(name, size, loc, m, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = obj_from_bm(bm, name, m); o.location = loc; o.rotation_euler = rot
    return o


def loft(name, rings, m, cap0=True, cap1=True, apex0=None, apex1=None, sharp_cols=(), sharp_rings=(), attrs=None,
         wrap=False, closed=True):
    """quads between consecutive point loops (all the same length). wrap: the last loop joins the first (a ring).
    apex0/apex1: a pole point closing that end with a fan. attrs: name -> per-ring lists of per-vertex values
    (+ optional (name+'@apex0') / '@apex1' values)."""
    bm = bmesh.new()
    lays = {nm: bm.verts.layers.float.new(nm) for nm in (attrs or {}) if '@' not in nm}
    V = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0]); E = n if closed else n - 1
    pairs = list(zip(V, V[1:])) + ([(V[-1], V[0])] if wrap else [])
    for a, b in pairs:
        for i in range(E):
            j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    P0 = P1 = None
    if not wrap:
        if apex0 is not None:
            P0 = bm.verts.new(apex0)
            for i in range(E): bm.faces.new((V[0][(i + 1) % n], V[0][i], P0))
        elif cap0 and closed: bm.faces.new(V[0][::-1])
        if apex1 is not None:
            P1 = bm.verts.new(apex1)
            for i in range(E): bm.faces.new((V[-1][i], V[-1][(i + 1) % n], P1))
        elif cap1 and closed: bm.faces.new(V[-1])
    for c in sharp_cols:
        for k in range(len(V) - 1):
            e = bm.edges.get((V[k][c], V[k + 1][c]))
            if e: e.smooth = False
        if P1 is not None:
            e = bm.edges.get((V[-1][c], P1))
            if e: e.smooth = False
    for r in sharp_rings:
        for i in range(E):
            e = bm.edges.get((V[r][i], V[r][(i + 1) % n]))
            if e: e.smooth = False
    if attrs:
        for nm, rows in attrs.items():
            if '@' in nm: continue
            lay = lays[nm]
            for k, row in enumerate(rows):
                for i, val in enumerate(row): V[k][i][lay] = val
            if P0 is not None: P0[lay] = attrs.get(nm + '@apex0', 0.0)
            if P1 is not None: P1[lay] = attrs.get(nm + '@apex1', 0.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name, m)


def _ax(axis, at, p, q, a):
    if axis == 'z': return (at[0] + p, at[1] + q, a)
    if axis == 'x': return (a, at[1] + p, at[2] + q)
    return (at[0] + p, a, at[2] + q)          # 'y'


def lathe(name, prof, m, seg=32, axis='z', at=(0, 0, 0), sx=1.0, sy=1.0, phase=0.0, sharp=(), rfn=None):
    """revolve a profile [(r, a), ...] (a: the absolute coordinate along `axis`) about the axis through `at`.
    r == 0 at either end makes a pole. sx / sy squash the circle; rfn(r, angle, a) may modulate the radius.
    sharp: profile indices whose ring edges are sharp creases."""
    rings, idx = [], []
    apex0 = apex1 = None
    for k, (r, a) in enumerate(prof):
        if r <= 1e-7 and k == 0: apex0 = _ax(axis, at, 0, 0, a); continue
        if r <= 1e-7 and k == len(prof) - 1: apex1 = _ax(axis, at, 0, 0, a); continue
        ring = []
        for i in range(seg):
            t = phase + 2 * math.pi * i / seg
            rr = rfn(r, t, a) if rfn else r
            ring.append(_ax(axis, at, math.cos(t) * rr * sx, math.sin(t) * rr * sy, a))
        rings.append(ring); idx.append(k)
    sr = [idx.index(k) for k in sharp if k in idx]
    return loft(name, rings, m, apex0=apex0, apex1=apex1, sharp_rings=sr)


def ring(name, R, sec, m, seg=48, axis='z', at=(0, 0, 0), sx=1.0, sy=1.0, phase=0.0, sharp=()):
    """a ring: the closed section [(dr, da), ...] (radial, axial offsets) swept round a circle of radius R"""
    rings = []
    for i in range(seg):
        t = phase + 2 * math.pi * i / seg
        a0 = at[{'z': 2, 'x': 0, 'y': 1}[axis]]
        rings.append([_ax(axis, at, math.cos(t) * (R + dr) * sx, math.sin(t) * (R + dr) * sy, a0 + da) for dr, da in sec])
    return loft(name, rings, m, wrap=True, sharp_cols=sharp)


def sweep(name, path, r, m, rseg=8, closed=True, up=None, sx=1.0, sy=1.0, rfn=None):
    """a tube of radius r along a 3D path. up: a fixed vector for the section frame (planar loops: the plane
    normal). rfn(i) may scale the radius per path point."""
    P = [Vector(p) for p in path]; n = len(P)
    rings = []
    for i in range(n):
        if closed: T = (P[(i + 1) % n] - P[i - 1]).normalized()
        else: T = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        U = Vector(up) if up is not None else (Vector((0, 1, 0)) if abs(T.y) < 0.9 else Vector((1, 0, 0)))
        B = T.cross(U).normalized(); N = B.cross(T).normalized()
        rr = r * (rfn(i) if rfn else 1.0)
        rings.append([tuple(P[i] + (N * math.cos(a) * sx + B * math.sin(a) * sy) * rr)
                      for a in [2 * math.pi * k / rseg for k in range(rseg)]])
    return loft(name, rings, m, wrap=closed)


def torus(name, R, r, m, center=(0, 0, 0), normal=(0, 0, 1), seg=40, rseg=10, sx=1.0, sy=1.0):
    nrm = Vector(normal).normalized()
    a = Vector((1, 0, 0)) if abs(nrm.x) < 0.9 else Vector((0, 1, 0))
    u = (a - nrm * a.dot(nrm)).normalized(); w = nrm.cross(u)
    c = Vector(center)
    path = [c + u * math.cos(t) * R * sx + w * math.sin(t) * R * sy for t in [2 * math.pi * i / seg for i in range(seg)]]
    return sweep(name, path, r, m, rseg=rseg, up=nrm)


def chain_link(name, center, along, normal, length, width, r, m, seg_end=5, rseg=6):
    """an oval chain link: a stadium loop (length x width, wire radius r) in the plane (along, normal x along)"""
    A = Vector(along).normalized(); N = Vector(normal).normalized(); N = (N - A * N.dot(A)).normalized()
    Sd = N.cross(A).normalized()
    c = Vector(center); h = (length - width) / 2; rad = width / 2
    path = []
    for end in (1, -1):
        for k in range(seg_end):
            t = -math.pi / 2 + math.pi * k / (seg_end - 1)
            lx = end * (h + rad * math.cos(t)); ly = end * rad * math.sin(t)
            path.append(c + A * lx + Sd * ly)
    return sweep(name, path, r, m, rseg=rseg, up=N)


def _area(pts):
    n = len(pts)
    return sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2


def offset_poly(pts, w):
    """inset a CCW polygon by per-vertex widths (mitred, the mitre capped)"""
    n = len(pts); out = []
    for i in range(n):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        d1 = (p1 - p0).normalized(); d2 = (p2 - p1).normalized()
        n1 = Vector((-d1.y, d1.x)); n2 = Vector((-d2.y, d2.x))
        b = n1 + n2
        b = n1 if b.length < 1e-6 else b.normalized()
        c = max(0.35, b.dot(n1))
        out.append(tuple(p1 + b * (w[i] / c)))
    return out


def knife(name, pts, m, t, w, h, axis='x', glow=None, attrs=None):
    """a bladed slab: outline pts (u, v) in the plane across `axis` (axis 'x': (z, y), the side view), the flats at
    +-t, each outline vertex inset by w[i] (the chamfer width) and standing h[i] off the mid plane (~0 for a cutting
    edge, ~t for a squared spine). glow[i]: attribute 'glow' at the outline (0 on the flats). attrs: name -> (outline
    values, inner values) per vertex."""
    n = len(pts)
    per = lambda x: list(x) if isinstance(x, (list, tuple)) else [x] * n
    w, h = per(w), per(h); glow = per(glow if glow is not None else 0.0)
    attrs = dict(attrs or {})
    if _area(pts) < 0:
        pts = pts[::-1]; w = w[::-1]; h = h[::-1]; glow = glow[::-1]
        attrs = {k: (v[0][::-1], v[1][::-1]) for k, v in attrs.items()}
    inner = offset_poly(pts, w)
    bm = bmesh.new()
    lay = bm.verts.layers.float.new("glow")
    l2s = {nm: bm.verts.layers.float.new(nm) for nm in attrs}
    Op = [bm.verts.new(_v(axis, h[i], *pts[i])) for i in range(n)]
    Om = [bm.verts.new(_v(axis, -h[i], *pts[i])) for i in range(n)]
    Ip = [bm.verts.new(_v(axis, t, *inner[i])) for i in range(n)]
    Im = [bm.verts.new(_v(axis, -t, *inner[i])) for i in range(n)]
    bm.faces.new(Ip); bm.faces.new(Im[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((Op[i], Op[j], Ip[j], Ip[i]))
        bm.faces.new((Om[i], Om[j], Op[j], Op[i]))
        bm.faces.new((Im[i], Im[j], Om[j], Om[i]))
    for ring_ in (Op, Om, Ip, Im):
        for i in range(n):
            e = bm.edges.get((ring_[i], ring_[(i + 1) % n]))
            if e: e.smooth = False
    for i in range(n):
        Op[i][lay] = glow[i]; Om[i][lay] = glow[i]; Ip[i][lay] = 0.0; Im[i][lay] = 0.0
    for nm, (ov, iv) in attrs.items():
        l2 = l2s[nm]
        for i in range(n):
            Op[i][l2] = ov[i]; Om[i][l2] = ov[i]; Ip[i][l2] = iv[i]; Im[i][l2] = iv[i]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name, m)


def bez(p0, p1, p2, n, end=True):
    """quadratic Bezier samples (excludes the end point unless end)"""
    out = []
    for i in range(n + (1 if end else 0)):
        t = i / n
        out.append(tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * c for a, b, c in zip(p0, p1, p2)))
    return out


def bez3(p0, p1, p2, p3, n, end=True):
    out = []
    for i in range(n + (1 if end else 0)):
        t = i / n; u = 1 - t
        out.append(tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


# ------------------------------------------------------------------------------------------------ shader context
class Ctx:
    """node helpers inside one material's node tree; positions / normals in glTF axes"""

    def __init__(s, nt):
        s.nt = nt; s.L = nt.links
        g = s.n("ShaderNodeNewGeometry"); s.geo = g
        tc = s.n("ShaderNodeTexCoord")                       # object space: stays put when a preview turns the object
        sp = s.n("ShaderNodeSeparateXYZ"); s.L.new(tc.outputs["Object"], sp.inputs[0])
        s.x = sp.outputs[0]; s.y = sp.outputs[2]; s.z = s.f("MULTIPLY", sp.outputs[1], -1.0)
        sn = s.n("ShaderNodeSeparateXYZ"); s.L.new(g.outputs["Normal"], sn.inputs[0])
        s.nx = sn.outputs[0]; s.ny = sn.outputs[2]; s.nz = s.f("MULTIPLY", sn.outputs[1], -1.0)

    def n(s, t): return s.nt.nodes.new(t)

    def set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.L.new(v, sock)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA': sock.default_value = (*v, 1.0)
        else: sock.default_value = v

    def f(s, op, a, b=0.0, c=0.0):
        m = s.n("ShaderNodeMath"); m.operation = op
        s.set(m.inputs[0], a); s.set(m.inputs[1], b); s.set(m.inputs[2], c)
        return m.outputs[0]

    def add(s, a, b): return s.f("ADD", a, b)
    def sub(s, a, b): return s.f("SUBTRACT", a, b)
    def mul(s, a, b): return s.f("MULTIPLY", a, b)
    def mad(s, a, b, c): return s.f("MULTIPLY_ADD", a, b, c)
    def mn(s, a, b): return s.f("MINIMUM", a, b)
    def mx(s, a, b): return s.f("MAXIMUM", a, b)
    def abs(s, a): return s.f("ABSOLUTE", a)
    def fract(s, a): return s.f("FRACT", a)
    def tri(s, a):
        """triangle wave 0..1..0 with period 1"""
        return s.mul(s.f("PINGPONG", a, 0.5), 2.0)

    def saw(s, a, r=0.7):
        """an asymmetric triangle wave (period 1): rises over r of the period, drops over the rest - bolt zigzags"""
        f = s.fract(a)
        return s.mn(s.f("DIVIDE", f, r), s.f("DIVIDE", s.sub(1.0, f), 1.0 - r))

    def attr(s, name):
        a = s.n("ShaderNodeAttribute"); a.attribute_type = 'GEOMETRY'; a.attribute_name = name
        return a.outputs["Fac"]

    def ss(s, x, e0, e1):
        """smoothstep from e0 to e1 (e0 > e1 flips it)"""
        m = s.n("ShaderNodeMapRange"); m.interpolation_type = 'SMOOTHSTEP'
        s.set(m.inputs[0], x); s.set(m.inputs[1], e0); s.set(m.inputs[2], e1)
        m.inputs[3].default_value = 0.0; m.inputs[4].default_value = 1.0
        return m.outputs[0]

    def lin(s, x, a0, a1, b0=0.0, b1=1.0, clamp=True):
        m = s.n("ShaderNodeMapRange"); m.clamp = clamp
        s.set(m.inputs[0], x); s.set(m.inputs[1], a0); s.set(m.inputs[2], a1)
        s.set(m.inputs[3], b0); s.set(m.inputs[4], b1)
        return m.outputs[0]

    def col(s, c):
        r = s.n("ShaderNodeRGB"); r.outputs[0].default_value = (*c[:3], 1.0); return r.outputs[0]

    def mix(s, fac, a, b, blend='MIX'):
        m = s.n("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = blend; m.clamp_result = False
        s.set(m.inputs[0], fac); s.set(m.inputs[6], a); s.set(m.inputs[7], b)
        return m.outputs[2]

    def scale(s, c, k):
        v = s.n("ShaderNodeVectorMath"); v.operation = 'SCALE'
        s.set(v.inputs[0], c if isinstance(c, bpy.types.NodeSocket) else tuple(c[:3])); s.set(v.inputs["Scale"], k)
        return v.outputs[0]

    def cadd(s, a, b):
        """colour / vector add (a float Math node would grey colours out)"""
        v = s.n("ShaderNodeVectorMath"); v.operation = 'ADD'
        s.set(v.inputs[0], a if isinstance(a, bpy.types.NodeSocket) else tuple(a[:3]))
        s.set(v.inputs[1], b if isinstance(b, bpy.types.NodeSocket) else tuple(b[:3]))
        return v.outputs[0]

    def vec(s, x, y, z):
        v = s.n("ShaderNodeCombineXYZ"); s.set(v.inputs[0], x); s.set(v.inputs[1], y); s.set(v.inputs[2], z)
        return v.outputs[0]

    def voronoi(s, vec, scale, feature='F1', out='Distance', rand=1.0):
        v = s.n("ShaderNodeTexVoronoi"); v.feature = feature
        s.set(v.inputs['Vector'], vec); s.set(v.inputs['Scale'], scale); s.set(v.inputs['Randomness'], rand)
        return v.outputs[out]

    def noise(s, vec, scale, detail=2.0, rough=0.5, out='Fac'):
        v = s.n("ShaderNodeTexNoise")
        s.set(v.inputs['Vector'], vec); s.set(v.inputs['Scale'], scale)
        s.set(v.inputs['Detail'], detail); s.set(v.inputs['Roughness'], rough)
        return v.outputs[out]

    def P(s): return s.vec(s.x, s.y, s.z)


# ------------------------------------------------------------------------------------------------ bake + export
LIGHT = dict(up=(0, 1, 0), up_abs=False, top_k=0.16, base_k=0.80, grad='y', grad_k=0.08, ao_dist=0.012, bevel_r=0.0025,
             edge0=0.985, edge1=0.90, edge_k=(0.45, 0.6))


def _paint(c, spec):
    P = spec['paint'](c) if spec['paint'] else {}
    base = P.get('base', spec['base'])
    if 'emit' in P: emit = P['emit']
    elif spec['emit']: emit = c.scale(spec['emit'][0], spec['emit'][1])
    else: emit = None
    flat = 1.0 if spec['emit'] else P.get('flat', 0.0)
    return base, emit, flat, P.get('rough', spec['rough']), P.get('metal', spec['metal'])


def _bake_tree(name, kind, img, lt, rng):
    spec = S['spec'][name]; m = S['mats'][name]
    nt = m.node_tree; nt.nodes.clear(); c = Ctx(nt)
    out = c.n("ShaderNodeOutputMaterial"); emi = c.n("ShaderNodeEmission"); c.L.new(emi.outputs[0], out.inputs[0])
    tex = c.n("ShaderNodeTexImage"); tex.image = img; nt.nodes.active = tex
    base, emit, flat, rough, metal = _paint(c, spec)
    if kind == 'rm':
        cc = c.n("ShaderNodeCombineColor"); c.set(cc.inputs[0], 0.0); c.set(cc.inputs[1], rough); c.set(cc.inputs[2], metal)
        c.L.new(cc.outputs[0], emi.inputs[0]); return
    if kind == 'emit':
        c.set(emi.inputs[0], emit if emit is not None else (0.0, 0.0, 0.0)); return
    # painted albedo = base x (top light + gradient) x soft occlusion, + painted edge highlights; glowing areas flat
    up = Vector(lt['up']); upb = Vector((up.x, -up.z, up.y)).normalized()
    dot = c.n("ShaderNodeVectorMath"); dot.operation = 'DOT_PRODUCT'
    c.L.new(c.geo.outputs["Normal"], dot.inputs[0]); dot.inputs[1].default_value = tuple(upb)
    upv = c.abs(dot.outputs["Value"]) if lt['up_abs'] else c.lin(dot.outputs["Value"], -1, 1)
    gax = {'x': c.x, 'y': c.y, 'z': c.z}[lt['grad']]
    lo, hi = rng[lt['grad']]
    light = c.mad(upv, lt['top_k'], lt['base_k'])
    light = c.mad(c.lin(gax, lo, hi), lt['grad_k'], light)
    ao = c.n("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = lt['ao_dist']; ao.samples = 16
    aom = c.lin(ao.outputs["AO"], 0, 1, 0.55, 1.0)
    g = c.mul(light, aom)
    gray = c.n("ShaderNodeCombineColor")
    for i in range(3): c.L.new(g, gray.inputs[i])
    lit = c.mix(1.0, base, gray.outputs[0], 'MULTIPLY')
    bev = c.n("ShaderNodeBevel"); bev.inputs["Radius"].default_value = lt['bevel_r']; bev.samples = 8
    d2 = c.n("ShaderNodeVectorMath"); d2.operation = 'DOT_PRODUCT'
    c.L.new(bev.outputs[0], d2.inputs[0]); c.L.new(c.geo.outputs["Normal"], d2.inputs[1])
    edge = c.lin(d2.outputs["Value"], lt['edge0'], lt['edge1'])
    k = lt['edge_k'][0] if (spec['metal'] if not isinstance(spec['metal'], bpy.types.NodeSocket) else 0) < 0.5 else lt['edge_k'][1]
    lit = c.mix(c.mul(edge, k), lit, (1.0, 0.96, 0.88), 'SCREEN')
    res = c.mix(flat, lit, base) if (isinstance(flat, bpy.types.NodeSocket) or flat > 0) else lit
    c.set(emi.inputs[0], res)


def _preview_tree(name, strength):
    spec = S['spec'][name]; m = S['mats'][name]
    nt = m.node_tree; nt.nodes.clear(); c = Ctx(nt)
    out = c.n("ShaderNodeOutputMaterial"); p = c.n("ShaderNodeBsdfPrincipled"); c.L.new(p.outputs[0], out.inputs[0])
    base, emit, flat, rough, metal = _paint(c, spec)
    c.set(p.inputs["Base Color"], base); c.set(p.inputs["Roughness"], rough); c.set(p.inputs["Metallic"], metal)
    if emit is not None:
        c.set(p.inputs["Emission Color"], emit); p.inputs["Emission Strength"].default_value = strength


def _uv_cover(me):
    uv = me.uv_layers.active.data; tot = 0.0
    for p in me.polygons:
        pts = [uv[i].uv for i in p.loop_indices]
        tot += abs(sum(pts[i].x * pts[(i + 1) % len(pts)].y - pts[(i + 1) % len(pts)].x * pts[i].y for i in range(len(pts)))) / 2
    return tot


def _bbox_gltf(ob):
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    g = [(v.x, v.z, -v.y) for v in vs]
    mn = [min(p[i] for p in g) for i in range(3)]; mx = [max(p[i] for p in g) for i in range(3)]
    return mn, mx


def finish(name, out, preview=None, side=None, res=2048, fast=False, light=None, emit_strength=3.0, smooth=38,
           cam=None, uv_angle=66, uv_split=None):
    """join, orient, smooth, UV, bake, export, preview. cam: dict(dir=glTF view dir from the object to the camera,
    roll=deg, lens=mm, side_dir=glTF dir for the orthographic side view, tilt=(axis, deg) preview-only turn)"""
    lt = dict(LIGHT); lt.update(light or {})
    cam = cam or {}
    scene = bpy.context.scene
    parts = S['parts']
    for o in parts: apply_mods(o)
    for x in bpy.context.selected_objects: x.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object; ob.name = name
    ob.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    activate(ob)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth), keep_sharp_edges=True)
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    mn, mx = _bbox_gltf(ob)
    rng = {'x': (mn[0], mx[0]), 'y': (mn[1], mx[1]), 'z': (mn[2], mx[2])}
    print("TRIS", tris)
    print("BBOX_GLTF min", [round(v, 4) for v in mn], "max", [round(v, 4) for v in mx])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"
    if not fast:
        activate(ob)
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(uv_angle), island_margin=0.003)
        if uv_split:
            # cut long islands (a blade's flats) into shorter ones by a per-vertex attribute, so the atlas packs fuller
            an, cuts = uv_split
            bpy.ops.object.mode_set(mode="OBJECT")
            vals = [0.0] * len(me.vertices); me.attributes[an].data.foreach_get("value", vals)
            uvl = me.uv_layers.active.data
            for p in me.polygons:
                m_ = sum(vals[v] for v in p.vertices) / len(p.vertices)
                k = sum(1 for c_ in cuts if m_ > c_)
                if k:
                    for li in p.loop_indices: uvl[li].uv.x += 1.5 * k
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        # pick the packing that fills the atlas best (long thin blade islands pack best axis-aligned)
        best = None
        for shape, rot in (('AABB', 'AXIS_ALIGNED'), ('CONCAVE', 'ANY'), ('CONVEX', 'AXIS_ALIGNED'), ('CONCAVE', 'AXIS_ALIGNED')):
            bpy.ops.uv.pack_islands(rotate=True, rotate_method=rot, margin=0.0025, shape_method=shape)
            bpy.ops.object.mode_set(mode="OBJECT")
            cov = _uv_cover(ob.data)
            print("UVPACK", shape, rot, round(cov, 3))
            if best is None or cov > best[0]: best = (cov, shape, rot)
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, rotate_method=best[2], margin=0.0025, shape_method=best[1])
        bpy.ops.object.mode_set(mode="OBJECT")
        print("UVCOVER", round(_uv_cover(ob.data), 3), best[1], best[2])
        bake = scene.render.bake; bake.margin = 8
        bdir = os.path.join(os.path.dirname(out), "bake"); os.makedirs(bdir, exist_ok=True)
        imgs = {k: bpy.data.images.new(f"{name}_{k}", res, res, alpha=False) for k in ("albedo", "rm", "emit")}
        for k, im in imgs.items(): im.colorspace_settings.name = "Non-Color" if k == "rm" else "sRGB"
        for kind, spp in (("albedo", 40), ("rm", 4), ("emit", 4)):
            scene.cycles.samples = spp
            for mn_ in S['mats']: _bake_tree(mn_, kind, imgs[kind], lt, rng)
            activate(ob)
            bpy.ops.object.bake(type="EMIT")
            p = os.path.join(bdir, f"{name}_{kind}.png")
            imgs[kind].filepath_raw = p; imgs[kind].file_format = "PNG"; imgs[kind].save()
            print("baked", kind, p)
        for a in [a.name for a in me.attributes if a.name in CUSTOM_ATTRS]: me.attributes.remove(me.attributes[a])
        me.materials.clear()
        fm = bpy.data.materials.new(name); fm.use_nodes = True; me.materials.append(fm)
        fm.use_backface_culling = True                     # closed solids: glTF doubleSided false
        nt = fm.node_tree; nt.nodes.clear(); L = nt.links
        o_ = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled"); L.new(p.outputs[0], o_.inputs[0])
        ta = nt.nodes.new("ShaderNodeTexImage"); ta.image = imgs["albedo"]; L.new(ta.outputs[0], p.inputs["Base Color"])
        tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = imgs["rm"]
        sp = nt.nodes.new("ShaderNodeSeparateColor"); L.new(tr.outputs[0], sp.inputs[0])
        L.new(sp.outputs["Green"], p.inputs["Roughness"]); L.new(sp.outputs["Blue"], p.inputs["Metallic"])
        te = nt.nodes.new("ShaderNodeTexImage"); te.image = imgs["emit"]
        L.new(te.outputs[0], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = emit_strength
        activate(ob)
        try:
            bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=True,
                                      export_image_format="WEBP")
            print("export webp")
        except Exception as e:
            print("webp export failed, AUTO:", e)
            bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=True,
                                      export_image_format="AUTO")
        print("EXPORTED", out, os.path.getsize(out))
    else:
        for mn_ in S['mats']: _preview_tree(mn_, emit_strength)
    if preview or side: render_previews(ob, preview, side, cam, fast)
    return ob


CUSTOM_ATTRS = {"glow", "bu", "bv", "zone", "crack", "seam", "u", "v", "tz"}


def _look(cam, target, d_blender, roll=0.0):
    q = (-d_blender).to_track_quat('-Z', 'Y')
    q = q @ Quaternion((0, 0, 1), math.radians(roll))
    cam.rotation_euler = q.to_euler()


def render_previews(ob, preview, side, camcfg, fast):
    scene = bpy.context.scene; col = scene.collection
    w = bpy.data.worlds.new("w"); scene.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.13, 0.15, 0.19, 1); bg.inputs[1].default_value = 0.8
    g2b = lambda d: Vector((d[0], -d[2], d[1])).normalized()
    vdir = g2b(camcfg.get('dir', (-0.80, 0.40, -0.30)))
    key = bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN")); col.objects.link(key)
    key.data.energy = camcfg.get('key', 3.0)
    kd = (vdir + Vector((0, 0, 1.2)) + vdir.cross(Vector((0, 0, 1))) * 0.5).normalized()
    key.rotation_euler = (-kd).to_track_quat('-Z', 'Y').to_euler()
    rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN")); col.objects.link(rim)
    rim.data.energy = camcfg.get('rim', 2.0)
    rd = (-vdir + Vector((0, 0, 0.8))).normalized()
    rim.rotation_euler = (-rd).to_track_quat('-Z', 'Y').to_euler()
    camo = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); col.objects.link(camo); scene.camera = camo
    scene.render.resolution_x, scene.render.resolution_y = 1400, 900
    scene.cycles.samples = 24 if fast else 64
    scene.cycles.use_denoising = True
    try: scene.view_settings.view_transform = "Khronos PBR Neutral"      # the game tone-maps with three.js NeutralToneMapping
    except Exception: scene.view_settings.view_transform = "AgX"
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    step = max(1, len(vs) // 4000); vs = vs[::step]
    lo = Vector([min(v[i] for v in vs) for i in range(3)]); hi = Vector([max(v[i] for v in vs) for i in range(3)])
    ctr = (lo + hi) / 2; size = (hi - lo).length
    if preview:
        tilt = camcfg.get('tilt')
        saved = ob.matrix_world.copy()
        if tilt:
            ax, deg = tilt
            R = Matrix.Rotation(math.radians(deg), 4, g2b(ax))
            ob.matrix_world = Matrix.Translation(ctr) @ R @ Matrix.Translation(-ctr) @ saved
            vs2 = [ob.matrix_world @ v.co for v in ob.data.vertices][::step]
        else: vs2 = vs
        cd = camo.data; cd.type = 'PERSP'; cd.lens = camcfg.get('lens', 60); cd.sensor_fit = 'HORIZONTAL'
        dist = size * 2.0
        cd.shift_x = cd.shift_y = 0.0
        for it in range(6):
            camo.location = ctr + vdir * dist
            _look(camo, ctr, vdir, camcfg.get('roll', 0.0))
            bpy.context.view_layer.update()
            pr = [world_to_camera_view(scene, camo, v) for v in vs2]
            x0 = min(p.x for p in pr); x1 = max(p.x for p in pr); y0 = min(p.y for p in pr); y1 = max(p.y for p in pr)
            fill = max((x1 - x0) / 0.86, (y1 - y0) / 0.84)
            cd.shift_x += ((x0 + x1) / 2 - 0.5)
            cd.shift_y += ((y0 + y1) / 2 - 0.5) * 900 / 1400
            dist *= fill
        scene.render.filepath = preview; bpy.ops.render.render(write_still=True); print("PREVIEW", preview)
        ob.matrix_world = saved
        bpy.context.view_layer.update()
    if side:
        sdir = g2b(camcfg.get('side_dir', (-1, 0, 0)))
        cd = camo.data; cd.type = 'ORTHO'; cd.shift_x = cd.shift_y = 0.0
        camo.location = ctr + sdir * size * 3
        _look(camo, ctr, sdir, camcfg.get('side_roll', 0.0))
        bpy.context.view_layer.update()
        cd.ortho_scale = size * 2
        bpy.context.view_layer.update()
        pr = [world_to_camera_view(scene, camo, v) for v in vs]
        x0 = min(p.x for p in pr); x1 = max(p.x for p in pr); y0 = min(p.y for p in pr); y1 = max(p.y for p in pr)
        cd.shift_x = ((x0 + x1) / 2 - 0.5); cd.shift_y = ((y0 + y1) / 2 - 0.5) * 900 / 1400
        cd.ortho_scale *= max((x1 - x0) / 0.9, (y1 - y0) / 0.86)
        # shift is in units of the ortho width: rescale the shift with the new scale
        sc = max((x1 - x0) / 0.9, (y1 - y0) / 0.86)
        cd.shift_x /= sc; cd.shift_y /= sc
        key.rotation_euler = (-(sdir + Vector((0.35, -0.45, 0.8))).normalized()).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = side; bpy.ops.render.render(write_still=True); print("SIDE", side)
    for ex in camcfg.get('extra', []):
        # debug close-ups: dict(path, dir (glTF), center (glTF), scale (ortho width, m))
        d = g2b(ex['dir']); cg = ex['center']; cb = Vector((cg[0], -cg[2], cg[1]))
        cd = camo.data; cd.type = 'ORTHO'; cd.shift_x = cd.shift_y = 0.0; cd.ortho_scale = ex['scale']
        camo.location = cb + d * 2.0; _look(camo, cb, d, ex.get('roll', 0.0))
        key.rotation_euler = (-(d + Vector((0, 0, 1.0))).normalized()).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = ex['path']; bpy.ops.render.render(write_still=True); print("EXTRA", ex['path'])
