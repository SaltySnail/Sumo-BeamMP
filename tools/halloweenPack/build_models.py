"""Builds the Halloween pack models and exports them as .dae for BeamNG.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/halloweenPack/build_models.py [-- <model or arena name> ...]
Without names it builds everything. Names are the keys of BUILDS and GROUPS at the bottom, the groups can run at the same time.

Everything you drive on has its origin on the driving surface (z = 0), props stand on z = 0 and look along +x.
Collision meshes keep their materials: those decide the grip.
"""
import random
import sys
from collections import Counter
from math import atan2, cos, degrees, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import shapes as S  # noqa: E402
from meshes import OUT, R, T, Mesh, around, export  # noqa: E402

OUT.mkdir(parents=True, exist_ok=True)


def wobble(seed, scale=1.0):
    """A smooth random function of an angle and a height, -1..1"""
    r = random.Random(seed)
    waves = [(r.randint(2, 9), r.random() * 6.3, r.random() * 0.8, r.random() + 0.4) for _ in range(6)]
    total = sum(w[3] for w in waves)
    return lambda a, z=0.0: sum(w[3] * sin(w[0] * a + w[1] + w[2] * z) for w in waves) / total * scale


def both(m, c, method, *args, **kw):
    """The same shape in the visual and the collision mesh"""
    for mesh in (m, c):
        getattr(mesh, method)(*args, **kw)


def revolve(m, loop, mats, n=64, wave=None, uv=4):
    """Turns a closed outline of (radius, z) around the z axis, for rings and hollow shapes"""
    k = len(loop)
    verts = []
    for i in range(n):
        a = 2 * pi * i / n
        for j, (r, z) in enumerate(loop):
            r, z = wave(j, a, r, z) if wave else (r, z)
            verts.append((r * cos(a), r * sin(a), z))
    faces = [(i * k + j, (i + 1) % n * k + j, (i + 1) % n * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(n) for j in range(k)]
    m.add(verts, faces, mats if isinstance(mats, str) else [mats[j] for _ in range(n) for j in range(k)], uv=uv)


# ---------------------------------------------------------------- sculpting

def raw(draw):
    """An object with everything draw(mesh) adds, still in one piece"""
    mesh = Mesh()
    draw(mesh)
    data = bpy.data.meshes.new("raw")
    mesh.bm.to_mesh(data)
    mesh.bm.free()
    obj = bpy.data.objects.new("raw", data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def result(obj, *extra):
    """(verts, faces) of an object after its modifiers. Removes it, and the objects it needed"""
    obj.modifiers.new("t", "TRIANGULATE")
    done = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    verts, faces = [tuple(v.co) for v in done.vertices], [tuple(p.vertices) for p in done.polygons]
    for o in (obj, *extra):
        bpy.data.objects.remove(o, do_unlink=True)
    same = Counter(frozenset(f) for f in faces)
    return verts, [f for f in faces if same[frozenset(f)] == 1 and len(set(f)) == 3]  # thin spots can fold into a face and its back


def fuse(draw, voxel, triangles, smooth=4, cut=None):
    """Melts overlapping shapes into one smooth body. cut(mesh): what to carve out of it"""
    obj, extra = raw(draw), []
    grow = obj.modifiers.new("grow", "REMESH")
    grow.mode, grow.voxel_size = "VOXEL", voxel
    if cut:
        extra = [raw(cut)]
        solid = extra[0].modifiers.new("grow", "REMESH")
        solid.mode, solid.voxel_size = "VOXEL", voxel
        carve(obj, extra[0])
        again = obj.modifiers.new("again", "REMESH")
        again.mode, again.voxel_size = "VOXEL", voxel
    soft = obj.modifiers.new("soft", "SMOOTH")
    soft.factor, soft.iterations = 0.5, smooth
    count = len(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons) * 2
    less = obj.modifiers.new("less", "DECIMATE")
    less.ratio = min(1, triangles / max(1, count))
    return result(obj, *extra)


def carve(obj, tool):
    cut = obj.modifiers.new("cut", "BOOLEAN")
    cut.operation, cut.object, cut.solver = "DIFFERENCE", tool, "EXACT"
    tool.hide_render = True


def carved(body, holes):
    """A body with sharp holes cut out of it"""
    obj, tool = raw(body), raw(holes)
    cut = obj.modifiers.new("cut", "BOOLEAN")
    cut.operation, cut.object, cut.solver, cut.use_self = "DIFFERENCE", tool, "EXACT", True
    return result(obj, tool)


def add(m, shape, mat, uv=2.0, matrix=None):
    """mat: a name, or a function of the middle and the normal of a face"""
    verts, faces = shape
    if not isinstance(mat, str):
        names = []
        for f in faces:
            a, b, c = (Vector(verts[i]) for i in f)
            names.append(mat((a + b + c) / 3, (b - a).cross(c - a).normalized()))
        mat = names
    m.add(verts, faces, mat, uv=uv, matrix=matrix)


# ---------------------------------------------------------------- shared pieces

def strand(name, length, rise, width, deck, arch=0.0, thick=0.5, rail=None, uv=3.2, edge=None, posts=None):
    """A bridge along x that climbs `rise` and bends up (or down) `arch` in between. The last 4 m are level
    and lie 1.5 cm low, so they tuck in under what they join"""
    m, c = Mesh(), Mesh()
    steps, flat = max(24, int(length * 1.3)), 4.0

    def top(x):
        t = (x + length / 2 - flat) / (length - 2 * flat)
        return rise * S.slope(t, 0.35) + arch * (1 - cos(2 * pi * max(0, min(1, t)))) / 2 - 0.015

    xs = [-length / 2 + length * i / steps for i in range(steps + 1)]
    w = width / 2
    outline = [(-w, 0), (-w, -thick * 0.5), (-w * 0.6, -thick), (w * 0.6, -thick), (w, -thick * 0.5), (w, 0)]
    both(m, c, "loft", [[(x, y, top(x) + z) for y, z in outline] for x in xs], deck, uv=uv)
    inner = [x for x in xs if abs(x) <= length / 2 - 2.6]
    for s in (-1, 1):
        if edge:
            m.tube([(x, s * w, top(x) - 0.02) for x in inner], 0.16, edge, n=8)
        if rail:
            for mesh, mat in ((m, rail), (c, deck)):
                mesh.loft([[(x, s * w - 0.15, top(x) - 0.4), (x, s * w + 0.15, top(x) - 0.4), (x, s * w + 0.15, top(x) + 0.32), (x, s * w - 0.15, top(x) + 0.32)] for x in inner], mat)
        if posts:
            for x in inner[::6]:
                m.tube([(x, s * w, top(x) - 0.6), (x, s * w, top(x) + 1.2)], 0.12, posts, n=6)
                m.ball((x, s * w, top(x) + 1.35), 0.24, "hw_bone", n=8)
    export(name, m, c)


# across the edge of a road: (distance from the edge, height), a lip that warns you but lets a pushed car slide off
LIP = [(1.9, 0), (1.3, 0.06), (0.8, 0.15), (0.5, 0.18), (0.25, 0.15), (0.1, 0.05), (0, -0.12)]


def pier():
    """A bridge like a strand, in one piece with its lips. Those fade out towards the ends, which tuck in 1.5 cm low"""
    m, c = Mesh(), Mesh()
    length, w, arch = 35.0, 3.5, 0.8
    steps = 70
    rings = []
    for i in range(steps + 1):
        x = -length / 2 + length * i / steps
        t = max(0, min(1, (x + length / 2 - 4) / (length - 8)))
        z = arch * (1 - cos(2 * pi * t)) / 2 - 0.015
        lip = S.ease((length / 2 - 2.6 - abs(x)) / 2.5)
        side = [(w - d, h * lip if h > 0 else h) for d, h in LIP]
        outline = [(-w, -0.25), (-w * 0.6, -0.5), (w * 0.6, -0.5), (w, -0.25)] + [(y, h) for y, h in side[::-1]] + [(-y, h) for y, h in side]
        rings.append([(x, y, z + h) for y, h in outline])
    k = len(LIP) - 1
    m.loft(rings, ["hw_planks"] * 3 + ["hw_red"] * (k + 1) + ["hw_planks"] + ["hw_red"] * k + ["hw_planks"], uv=3.2)
    c.loft(rings, "hw_planks")
    export("hwPier", m, c)


def island(name, radius, deep, top, side, seed=1, n=64, uv=6, trim=None):
    """A round platform on a piece of rock"""
    m, c = Mesh(), Mesh()
    rough = wobble(seed)
    profile = [(0.1 * radius, -deep), (0.45 * radius, -deep * 0.72), (0.8 * radius, -deep * 0.36), (0.98 * radius, -1.3), (radius, -0.6), (radius, 0)]
    wave = lambda k, a, r, z: (r * (1 + 0.12 * rough(a, z)), z + 0.7 * rough(a + 1, z)) if k < 3 else (r, z)
    both(m, c, "lathe", profile, [side] * 5 + [side, top], n=n, wave=wave, uv=uv)
    if trim:
        revolve(m, [(radius - 0.5, -0.5), (radius + 0.12, -0.5), (radius + 0.12, 0.02), (radius - 0.5, 0.02)], trim, n=n)
    export(name, m, c)


def skull_shape(triangles, rough=0.09):
    """A human skull, 2 m tall, chin at z = 0, looking along +x"""
    def bone(m):
        m.ball((-0.12, 0, 1.36), 0.66, "x", n=24, scale=(1.12, 0.92, 0.95))
        m.ball((0.24, 0, 1.18), 0.5, "x", n=20, scale=(0.9, 1.0, 1.0))
        for s in (-1, 1):
            m.ball((0.36, s * 0.36, 0.88), 0.2, "x", n=14)
            m.tube([(0.4, s * 0.36, 0.88), (-0.1, s * 0.56, 0.98)], 0.1, "x", n=8)
            m.tube([(0.62, s * 0.08, 1.33), (0.58, s * 0.4, 1.3), (0.34, s * 0.52, 1.18)], 0.11, "x", n=8)
            m.tube([(-0.12, s * 0.46, 0.86), (-0.02, s * 0.44, 0.34), (0.5, s * 0.18, 0.12)], 0.12, "x", n=8)
        m.ball((0.4, 0, 0.72), 0.3, "x", n=16, scale=(1.0, 1.0, 0.8))
        m.ball((0.46, 0, 0.17), 0.24, "x", n=16, scale=(1.0, 1.15, 0.7))

    def holes(m):
        for s in (-1, 1):
            m.ball((0.68, s * 0.25, 1.1), 0.2, "x", n=16, scale=(1.5, 0.95, 0.92))
        m.loft([[(x, -0.09, 0.78), (x, 0.09, 0.78), (x, 0.02, 1.0), (x, -0.02, 1.0)] for x in (0.4, 1.0)], "x")
    return fuse(bone, rough / 2, triangles, 3, holes)


def skull(m, matrix=None, eyes="hw_glow_red", triangles=2600, bone="hw_bone"):
    matrix = matrix or Matrix()
    add(m, skull_shape(triangles), bone, uv=1.5, matrix=matrix)
    for s in (-1, 1):
        m.ball((0.42, s * 0.25, 1.1), 0.12, eyes, n=10, matrix=matrix)
    for i in range(8):
        a = radians(-52 + 104 * (i + 0.5) / 8)
        for z, q in ((0.5, 0), (0.33, 0.02)):
            m.box((0.42 + 0.28 * cos(a) - q, 0.27 * sin(a), z), (0.07, 0.07, 0.15), "hw_white", matrix=matrix)


def flame(m, center, size, mat="hw_flame", outer="hw_fire"):
    x, y, z = center
    m.lathe([(0.02, 0), (0.2, 0.08), (0.31, 0.24), (0.34, 0.42), (0.29, 0.68), (0.2, 0.95), (0.09, 1.3), (0.01, 1.7)], outer, n=20, matrix=T((x, y, z)) @ Matrix.Scale(size, 4), wave=lambda k, a, r, q: (r * (1 + 0.15 * sin(3 * a + q * 4)), q))
    m.lathe([(0.02, 0.02), (0.24, 0.08), (0.36, 0.22), (0.37, 0.36), (0.29, 0.55), (0.12, 0.8), (0.01, 1.0)], mat, n=20, matrix=T((x, y, z)) @ Matrix.Scale(size, 4))


def outline_prism(m, points, near, far, turn=0.0, radius=None):
    """Pushes an outline of (sideways, up) out along the x axis, bent around the z axis at this radius. For cutting holes"""
    rings = []
    for x in (near, far):
        rings.append([(x * cos(turn + s / radius), x * sin(turn + s / radius), z) if radius else (x, s, z) for s, z in points])
    m.loft(rings, "x")


# ---------------------------------------------------------------- JackOLantern

def lobes(a):
    return 0.945 + 0.055 * abs(cos(9 * a)) ** 0.7


def faces_of(k):
    """Outlines of the holes of face k: (sideways, up)"""
    def teeth(width, low, high, upper, corner):
        """A grin: level at the bottom, so you can drive (or fly) out"""
        top = [(width, corner)]
        edges = [width * 0.86 - i * width * 1.72 / (2 * upper + 1) for i in range(2 * upper + 2)]
        for i in range(2 * upper + 1):
            z = low if i % 2 else high
            top += [(edges[i] - 0.15, z), (edges[i + 1] + 0.15, z)]
        return [(-width * 0.72, -0.01), (width * 0.72, -0.01), (width * 0.9, corner * 0.45)] + top + [(-width, corner), (-width * 0.9, corner * 0.45)]

    def round_hole(y, z, w, h, n=20):
        return [(y + w * cos(2 * pi * i / n), z + h * sin(2 * pi * i / n)) for i in range(n)]
    nose = [(-2.4, 11.6), (2.4, 11.6), (0, 16)]
    if k == 0:  # happy
        eyes = [[(s * 5, 16.5), (s * 15, 16.5), (s * 10.5, 26)] for s in (-1, 1)]
        return [teeth(20, 4.2, 7.6, 3, 11.5), *eyes, nose]
    if k == 1:  # angry
        eyes = [[(s * 4, 15.5), (s * 14.5, 17), (s * 16.5, 25.5), (s * 9, 21)] for s in (-1, 1)]
        return [teeth(19, 3.8, 8.0, 5, 6.5), *eyes, nose]
    return [teeth(14, 5.0, 9.4, 2, 7.0), round_hole(-10, 20.5, 4.6, 5.6), round_hole(10, 20.5, 4.6, 5.6), round_hole(-1.8, 13.6, 1.0, 1.5), round_hole(1.8, 13.6, 1.0, 1.5)]  # shocked


SKIN = [(8, -15.5), (20, -13.5), (29, -9.5), (34.5, -4.5), (38.2, 0.7), (41.8, 6), (43.8, 12), (43.4, 18), (40.8, 24), (35.5, 29.5), (28, 33.5), (21, 34.8)]


def pumpkin_shell():
    m, c = Mesh(), Mesh()
    inside = [(max(6, r - 2.0), z + (1.8 if z < -8 else -1.2 if z > 30 else 0)) for r, z in SKIN]

    def body(n):
        def draw(mesh):
            revolve(mesh, SKIN + inside[::-1], "x", n=n, wave=lambda k, a, r, z: (r * lobes(a), z + (0.6 * lobes(a) if z > 30 else 0)))
        return draw

    def holes(mesh):
        for k in range(3):
            for points in faces_of(k):
                points = points if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) > 0 else points[::-1]
                outline_prism(mesh, points, 22, 60, 2 * pi * k / 3, 39)

    def paint(p, n):
        r = hypot(p.x, p.y)
        out = (n.x * p.x + n.y * p.y) / max(r, 0.1)
        edge = next(((a[0] + (b[0] - a[0]) * (p.z - a[1]) / (b[1] - a[1])) for a, b in zip(SKIN, SKIN[1:]) if a[1] <= p.z <= b[1]), 0)
        return "hw_rind" if r > edge * lobes(atan2(p.y, p.x)) - 0.35 and (out > 0.1 or abs(n.z) > 0.6) else "hw_flesh"
    add(m, carved(body(216), holes), paint, uv=7)
    add(c, carved(body(72), holes), "hw_flesh", uv=7)
    export("hwPumpkinShell", m, c)


def pumpkin_floor():
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(S.PUMPKIN - 6, -1.5), (S.PUMPKIN, -1.0), (S.PUMPKIN, 0)], "hw_flesh", n=96, uv=9)
    pick = random.Random(3)
    for _ in range(46):  # seeds, pressed flat into the floor
        a, r = pick.random() * 6.3, 9 + 24 * pick.random()
        m.ball((0, 0, 0), 1, "hw_cream", n=10, matrix=T((r * cos(a), r * sin(a), 0)) @ R(pick.random() * 6.3, 4, "Z") @ Matrix.Diagonal((1.0, 0.55, 0.05, 1)))
    export("hwPumpkinFloor", m, c)


def pumpkin_lid():
    m = Mesh()
    m.lathe([(17.5, -1.8), (20.6, 0), (15, 3.1), (8, 4.6), (2.5, 4.4)], ["hw_flesh", "hw_rind", "hw_rind", "hw_rind", "hw_flesh", "hw_rind"], n=108, wave=lambda k, a, r, z: (r * lobes(a), z), uv=7)
    stem = [(0, 0, 3.5), (0.3, 0, 6.5), (1.4, 0, 9.5), (3.6, 0, 12)]
    n, radii, rings = 20, (4.2, 2.6, 2.1, 2.6), []
    for (x, y, z), r in zip(stem, radii):
        rings.append([(x + r * (1 + 0.16 * cos(5 * a)) * cos(a), y + r * (1 + 0.16 * cos(5 * a)) * sin(a), z - 0.35 * r * cos(a) * (x > 1)) for a in (2 * pi * i / n for i in range(n))])
    m.loft(rings, "hw_leaf", uv=4)
    export("hwPumpkinLid", m)


def candle(name="hwCandle", radius=3.6, height=11.0):
    m, c = Mesh(), Mesh()
    rough = wobble(9)
    m.lathe([(radius * 1.55, -0.2), (radius * 1.35, 0.35), (radius * 1.02, 0.9), (radius, height * 0.6), (radius * 1.04, height - 0.4), (radius * 0.9, height), (radius * 0.5, height - 0.7)],
            "hw_wax", n=40, wave=lambda k, a, r, z: (r * (1 + (0.13 if k < 2 else 0.04) * rough(a)), z), uv=5)
    for i, a, (x, y) in around(11, radius * 1.0):  # drips
        low = height * (0.25 + 0.45 * abs(rough(a * 3)))
        m.tube([(x, y, height - 0.35), (x * 1.05, y * 1.05, height * 0.8), (x * 1.04, y * 1.04, low)], [radius * 0.10, radius * 0.09, radius * 0.13], "hw_wax", n=8)
    m.tube([(0, 0, height - 1), (0.1, 0, height + 0.9)], radius * 0.05, "hw_black", n=6)
    flame(m, (0.1, 0, height + 0.3), radius * 1.15)
    c.lathe([(radius * 1.4, -0.2), (radius * 1.3, 0.35), (radius * 1.05, 0.9), (radius * 1.05, height)], "hw_wax", n=20)
    export(name, m, c)


def pumpkin_leaf():
    m, c = Mesh(), Mesh()

    def wave(k, a, r, z):
        return r * (1 + 0.16 * abs(cos(2.5 * a)) ** 0.6 + 0.02 * sin(25 * a)), z
    m.lathe([(2, -2.4), (S.LEAF * 0.7, -1.4), (S.LEAF, -0.35), (S.LEAF, 0)], "hw_leaf", n=100, wave=wave, uv=8)
    c.lathe([(2, -2.4), (S.LEAF * 0.7, -1.4), (S.LEAF, -0.35), (S.LEAF, 0)], "hw_leaf", n=60, wave=wave)
    for i in range(5):  # veins
        a = 2 * pi * i / 5
        m.box((S.LEAF * 0.52, 0, -0.06), (S.LEAF * 1.0, 0.35, 0.15), "hw_cream", matrix=R(a, 4, "Z"))
    vine = [(1.5 * cos(t * 0.9) * t / 3, 1.5 * sin(t * 0.9) * t / 3, -2 - t * 1.1) for t in (i * 0.5 for i in range(27))]
    m.tube(vine, [0.9 - 0.026 * i for i in range(27)], "hw_leaf", n=8)
    export("hwLeaf", m, c)


def small_pumpkin(name, face):
    """A carved pumpkin of about 3 m, lit from inside"""
    m, c = Mesh(), Mesh()
    r = 1.6
    m.lathe([(0.35, 0.02), (1.2, 0.0), (r, 0.6), (r * 1.06, 1.15), (r * 0.95, 1.8), (r * 0.55, 2.25), (0.25, 2.12)], "hw_rind", n=72, uv=3,
            wave=lambda k, a, q, z: (q * (0.9 + 0.1 * abs(cos(5 * a)) ** 0.7), z))
    m.tube([(0, 0, 2.0), (0.05, 0, 2.5), (0.3, 0, 2.85)], [0.24, 0.16, 0.2], "hw_leaf", n=8)

    def patch(points):
        for a, b in ((r * 0.75, r * 1.075),):
            m.loft([[(x * cos(s / r), x * sin(s / r), z) for s, z in points] for x in (a, b)], "hw_flame")
    if face:
        for s in (-1, 1):
            patch([(s * 0.25, 1.35), (s * 0.95, 1.45 + 0.15 * (face - 1)), (s * 0.6, 1.95)][::s])
        patch([(-0.12, 1.1), (0.12, 1.1), (0, 1.32)])
        for i in range(6):
            x = -0.95 + i * 0.32
            patch([(x, 0.62 + 0.25 * abs(x)), (x + 0.3, 0.62 + 0.25 * abs(x + 0.3)), (x + 0.3, 0.95 + 0.12 * (i % 2)), (x, 0.95 + 0.12 * (i % 2))])
    c.lathe([(1.2, -0.1), (r, 0.7), (r, 1.6), (0.7, 2.2)], "hw_rind", n=14)
    export(name, m, c)


# ---------------------------------------------------------------- WitchCauldron

def cauldron():
    m, c = Mesh(), Mesh()
    a, b = S.RIM_IN, S.RIM_OUT
    loop = [(a, -0.8), (a, 0), (b, 0), (b + 0.6, -0.7), (b + 0.4, -1.8), (b - 2.6, -3.0), (b - 1.4, -6), (b + 0.2, -10), (b - 1.4, -15), (b - 7, -20.5), (b - 17, -23.6), (1.0, -24.4),
            (1.0, -23.2), (b - 18, -22.4), (b - 8.4, -19.2), (b - 3.4, -14.4), (b - 2, -10), (b - 4, -6), (a + 1.5, -2.4)]
    revolve(m, loop, "hw_iron", n=96, uv=8)
    revolve(c, loop, "hw_iron", n=48)
    for r in (a + 0.45, b - 0.45):  # green glow in two grooves
        revolve(m, [(r - 0.12, -0.05), (r + 0.12, -0.05), (r + 0.12, 0.014), (r - 0.12, 0.014)], "hw_glow_green", n=96)
    for i, t, (x, y) in around(24, b + 0.1):
        m.ball((x, y, -1.2), 0.55, "hw_iron", n=10)
    for k in range(6):  # runes on the belly
        m.box((b - 0.1, 0, -9), (0.7, 0.45, 5), "hw_glow_green", matrix=R(radians(60 * k + 30), 4, "Z"))
        for s in (-1, 1):
            m.box((b - 0.1, 1.3 * s, -8 + s), (0.7, 0.4, 3), "hw_glow_green", matrix=R(radians(60 * k + 30), 4, "Z") @ T((0, 0, 0)) @ R(0, 4, "X"))
    for s in (-1, 1):  # handles
        m.tube([(s * (b - 2 + 8 * sin(t)), -7 * cos(t), -5 - 5 * sin(t)) for t in (pi * i / 20 for i in range(21))], 1.0, "hw_iron", n=10, matrix=R(radians(30), 4, "Z"))
    export("hwCauldron", m, c)


def brew():
    m = Mesh()
    m.lathe([(S.RIM_OUT - 4.5, -3.6), (S.RIM_OUT - 4.5, -3.1)], "hw_goo", n=64, uv=14)
    pick = random.Random(66)
    for _ in range(60):
        a, r, size = pick.random() * 6.3, 11 + 14 * pick.random(), pick.uniform(0.3, 1.5)
        m.ball((r * cos(a), r * sin(a), -3.2), size, "hw_goo", n=12, scale=(1, 1, 0.8))
    for _ in range(46):  # bubbles that got away
        a, r, k = pick.random() * 6.3, 24 * pick.random(), pick.random()
        m.ball((r * cos(a), r * sin(a), 7 + 30 * k), pick.uniform(0.25, 0.9) * (1.2 - 0.6 * k), "hw_potion_green", n=10)
    export("hwBrew", m)


def bonfire():
    m = Mesh()
    pick = random.Random(5)
    for i in range(12):
        a = 2 * pi * i / 12
        m.tube([(22 * cos(a), 22 * sin(a), -33), (4 * cos(a + 0.6), 4 * sin(a + 0.6), -28)], 1.5, "hw_bark", n=9)
        for q in (12, 19, 25):
            b = a + pick.random()
            flame(m, (q * cos(b), q * sin(b), -33), pick.uniform(4.5, 7.5))
    export("hwBonfire", m)


def cork():
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(8.6, -3.8), (9.7, -1.6), (9.5, 0)], "hw_planks", n=48, uv=6)
    revolve(m, [(9.4, -1.9), (9.95, -1.9), (9.85, -0.9), (9.4, -0.9)], "hw_iron", n=48)
    export("hwLid", m, c)


def crystal_ball():
    m = Mesh()
    m.ball((0, 0, 0), 2.6, "hw_potion_purple", n=32)
    m.ball((0, 0, 0), 1.0, "hw_glow_purple", n=16)
    for i in range(3):
        m.tube([(3.2 * cos(a), 3.2 * sin(a), 0) for a in (2 * pi * k / 40 for k in range(41))], 0.12, "hw_gold", n=6, matrix=R(i * pi / 3, 4, "Z") @ R(radians(65), 4, "X"))
    export("hwCrystalBall", m)


def spell_book():
    m, c = Mesh(), Mesh()
    x, y = 10.0, 14.0
    m.box((0, 0, -0.75), (2 * x, 2 * y, 1.46), ["hw_cream"] * 6, uv=1)
    ring = lambda z: [(-x + 0.3, -y + 0.3, z), (x - 0.3, -y + 0.3, z), (x - 0.3, y - 0.3, z), (-x + 0.3, y - 0.3, z)]
    m.add(ring(-0.4) + ring(0.0), [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], "hw_book",
          uvs=[[(0.02, 0.02)] * 4, [(0, 1), (0, 0), (1, 0), (1, 1)]] + [[(0.02, 0.02)] * 4] * 4)
    m.box((0, 0, -1.75), (2 * x + 1.4, 2 * y + 1.6, 0.6), "hw_cloth", uv=4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((sx * (x + 0.1), sy * (y + 0.2), -1.75), (2.4, 2.4, 0.8), "hw_gold")
    m.box((-x - 0.2, 0, -1.2), (1.2, 1.6, 0.5), "hw_red")  # bookmark ribbon
    m.tube([(x - 0.2, -1.4, -1.0), (x + 1.2, -1.6, -2.5), (x + 1.0, -1.2, -7)], [0.5, 0.45, 0.2], "hw_red", n=6)
    c.box((0, 0, -1.0), (2 * x, 2 * y, 2.0), "hw_book")
    export("hwSpellBook", m, c)


def potion(m, c, x, y, size, kind, liquid):
    at = T((x, y, 0)) @ Matrix.Scale(size, 4)
    round_one = [(0.7, 0), (1.25, 0.5), (1.4, 1.2), (1.15, 1.9), (0.45, 2.45), (0.38, 3.3), (0.5, 3.45)]
    cone = [(1.35, 0), (1.4, 0.25), (0.45, 2.5), (0.4, 3.3), (0.52, 3.45)]
    profile = round_one if kind else cone
    m.lathe(profile, "hw_glass", n=24, matrix=at)
    m.lathe([(r * 0.9, z + 0.08) for r, z in profile if z < 2], liquid, n=24, matrix=at)
    m.lathe([(0.33, 3.2), (0.42, 3.9)], "hw_bark", n=12, matrix=at)
    c.lathe([(1.3, -0.1), (1.35, 1.2), (0.5, 2.5), (0.45, 3.8)], "hw_iron", n=12, matrix=at)


def potion_tray():
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(9, -2.2), (12.6, -1.2), (13, 0)], "hw_planks", n=56, uv=7)
    revolve(m, [(12.6, -0.9), (13.25, -0.9), (13.25, -0.1), (12.7, 0.01)], "hw_gold", n=56)
    for t, r, size, kind, liquid in ((0, 10.2, 2.1, 1, "hw_glow_purple"), (42, 10.6, 1.4, 0, "hw_glow_green"), (-42, 10.6, 1.4, 0, "hw_glow_red"), (75, 11.0, 1.0, 1, "hw_glow_blue"), (-75, 11.0, 1.0, 1, "hw_glow_green")):
        potion(m, c, *S.at(t, r), size, kind, liquid)
    export("hwPotionTray", m, c)


def witch_hat():
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(6, -2.0), (13, -1.0), (14, -0.3), (14, 0)], "hw_cloth", n=72, uv=5)
    path = [(0, 0, -0.2), (0, 0, 3), (0.2, 0, 7), (0.9, 0.2, 11), (2.6, 0.6, 14.5), (5.4, 0.9, 16.2), (7.8, 0.8, 15.4)]
    rough = wobble(12)
    rings = []
    for (x, y, z), r in zip(path, (6.3, 5.4, 4.2, 2.9, 1.8, 0.9, 0.12)):
        rings.append([(x + r * (1 + 0.05 * rough(a, z)) * cos(a) * (1 if z < 13 else 0.75), y + r * (1 + 0.05 * rough(a, z)) * sin(a), z - (0.9 * r * cos(a) if x > 2 else 0)) for a in (2 * pi * i / 40 for i in range(40))])
    m.loft(rings, "hw_cloth", uv=5)
    m.lathe([(6.5, 0.2), (6.45, 0.4), (6.1, 2.4), (5.9, 2.5)], "hw_purple", n=40)
    m.box((-6.4, 0, 1.4), (0.5, 3.6, 2.6), "hw_gold", matrix=R(radians(0), 4, "Y"))
    m.box((-6.5, 0, 1.4), (0.5, 2.2, 1.3), "hw_purple")
    c.lathe([(6.5, -0.2), (6.4, 1), (5.2, 4), (3.5, 9)], "hw_cloth", n=24)
    export("hwWitchHat", m, c)


def ladle():
    """A wooden spoon that leans out of the brew. Along +x, its bowl is at the origin"""
    m = Mesh()
    m.ball((0, 0, 0), 5, "hw_bark", n=24, scale=(1.3, 1, 0.45))
    m.tube([(5, 0, 0.4), (20, 0, 0.8), (46, 0, 0)], [1.3, 1.0, 1.4], "hw_bark", n=12)
    m.ball((46.6, 0, 0), 1.9, "hw_bark", n=16)
    export("hwLadle", m)


def broom():
    m = Mesh()
    m.tube([(-9, 0, 0), (-3, 0, 0.4), (5, 0, 0)], 0.32, "hw_bark", n=8)
    pick = random.Random(2)
    for _ in range(60):
        a, r = pick.random() * 6.3, pick.random()
        m.tube([(4.5, 0.3 * r * cos(a), 0.3 * r * sin(a)), (7, 1.0 * r * cos(a), 1.0 * r * sin(a)), (10.5 + pick.random(), 1.7 * r * cos(a), 1.7 * r * sin(a))], 0.11, "hw_planks", n=4)
    m.lathe([(0.55, 0), (0.62, 0.5), (0.55, 1.0)], "hw_purple", n=12, matrix=T((4.6, 0, 0)) @ R(pi / 2, 4, "Y"))
    export("hwBroom", m)


# ---------------------------------------------------------------- Graveyard

def yard_edge(a):
    """A rectangle with very round corners"""
    c, s = abs(cos(a)) / S.YARD_X, abs(sin(a)) / S.YARD_Y
    return (c ** 3 + s ** 3) ** (-1 / 3)


def graveyard():
    m, c = Mesh(), Mesh()
    rough = wobble(4)
    rings = [(0.06, -19), (0.3, -15), (0.6, -10), (0.86, -5), (0.98, -1.6), (1.0, -0.5), (1.0, 0), (0.84, 0), (0.68, 0)]

    def body(n):
        def draw(mesh):
            rows = []
            for k, z in rings:
                rows.append([(yard_edge(a) * k * (1 + (0.09 * rough(a, z) if z < -1 else 0)) * cos(a), yard_edge(a) * k * (1 + (0.09 * rough(a, z) if z < -1 else 0)) * sin(a),
                              z + (1.2 * rough(a + 1, z) if z < -1 else 0)) for a in (2 * pi * i / n for i in range(n))])
            for r in (25, 23, 21, 19, 17, 15, 13, 11, 9, 0.05):
                rows.append([(r * cos(a), r * sin(a), S.yard(r, 0)) for a in (2 * pi * i / n for i in range(n))])
            mesh.loft(rows, "x")
        return draw

    def holes(mesh):
        for x, y, turn in S.GRAVES:
            mesh.box((0, 0, -8), (S.HOLE[1], S.HOLE[0], 40), "x", matrix=T((x, y, 0)) @ R(radians(turn), 4, "Z"))
    inside = lambda p: any(abs(q.x) < S.HOLE[1] / 2 + 0.05 and abs(q.y) < S.HOLE[0] / 2 + 0.05 for q in (R(radians(-t), 4, "Z") @ Vector((p.x - x, p.y - y, 0)) for x, y, t in S.GRAVES))
    paint = lambda p, n: "hw_dirt" if n.z < 0.5 or p.z < -0.3 or inside(p) else "hw_grass"
    add(m, carved(body(128), holes), paint, uv=9)
    add(c, carved(body(64), holes), "hw_grass", uv=9)
    pick = random.Random(7)
    for x, y, turn in S.GRAVES:  # an unearthly light deep down, and roots
        frame = T((x, y, 0)) @ R(radians(turn), 4, "Z")
        m.box((0, 0, -3.4), (S.HOLE[1] + 0.1, 0.12, 0.3), "hw_glow_green", matrix=frame @ T((0, S.HOLE[0] / 2, 0)))
        m.box((0, 0, -3.4), (S.HOLE[1] + 0.1, 0.12, 0.3), "hw_glow_green", matrix=frame @ T((0, -S.HOLE[0] / 2, 0)))
    for _ in range(30):  # roots hang out of the sides
        a = pick.random() * 6.3
        r = yard_edge(a) * 0.93
        m.tube([(r * cos(a), r * sin(a), -2.5), (r * 1.06 * cos(a), r * 1.06 * sin(a), -5), (r * 1.02 * cos(a + 0.03), r * 1.02 * sin(a + 0.03), -8 - 4 * pick.random())], [0.3, 0.2, 0.05], "hw_bark", n=6)
    export("hwGraveyard", m, c)


def reaper():
    m, c = Mesh(), Mesh()
    for z0, z1, r in ((-0.6, 0.7, 2.6), (0.7, 1.4, 2.1)):
        both(m, c, "lathe", [(r, z0), (r, z1)], "hw_stone", n=8, uv=3)

    def robe(q):
        q.lathe([(2.3, 1.2), (2.0, 2.6), (1.5, 5.5), (1.35, 8.0), (1.5, 9.2), (0.8, 10.4), (0.5, 11)], "x", n=40, wave=lambda k, a, r, z: (r * (1 + (0.12 if z < 6 else 0.05) * cos(9 * a + z)), z))
        q.ball((0.15, 0, 11.3), 1.25, "x", n=20, scale=(1.05, 0.95, 1.15))
        q.lathe([(0.8, 0), (0.1, 1.6)], "x", n=14, matrix=T((-0.5, 0, 11.9)) @ R(-0.9, 4, "Y"))
        for s in (-1, 1):  # sleeves
            q.tube([(0, s * 1.1, 9.5), (0.7, s * 2.1, 7.9), (2.0, s * 1.7, 7.4 + s * 0.7)], [0.75, 0.8, 0.95], "x", n=12)
            q.tube([(1.9, s * 1.7, 7.3 + s * 0.7), (1.9, s * 1.75, 5.3 + s * 0.7)], [0.8, 0.2], "x", n=10)

    def hood(q):
        q.ball((1.15, 0, 11.2), 0.95, "x", n=18, scale=(1.1, 0.85, 1.1))
    add(m, fuse(robe, 0.13, 9000, 3, hood), "hw_statue", uv=3)
    skull(m, T((0.35, 0, 10.35)) @ Matrix.Scale(0.85, 4), triangles=1800)
    for s in (-1, 1):  # hands around the scythe
        for f in range(4):
            m.tube([(2.0, s * 1.6, 7.6 + s * 0.7 - f * 0.18), (2.75, s * 1.0 + 0.5, 7.7 + s * 0.7 - f * 0.18), (2.7, s * 0.7 + 0.55, 7.7 + s * 0.7 - f * 0.18)], 0.09, "hw_bone", n=6)
    m.tube([(2.6, -1.2, 1.0), (2.55, 0.5, 8), (2.4, 2.0, 14.6)], 0.17, "hw_bark", n=8)
    blade = []
    for i in range(17):
        t = i / 16
        a = radians(80 + 125 * t)
        w = 0.95 * sin(pi * min(1, 0.25 + t * 0.75)) + 0.02
        x, y = 2.4, 1.7 - 0.6
        cy, cz = y + 6.2 * cos(a) - 0.4, 8.6 + 6.2 * sin(a)
        n = Vector((0, cos(a), sin(a)))
        blade.append([(x - 0.13, cy, cz), (x + 0.13, cy, cz), (x + 0.02, cy - n.y * w, cz - n.z * w), (x - 0.02, cy - n.y * w, cz - n.z * w)])
    m.loft(blade, "hw_glow_blue")
    c.lathe([(2.0, 1.2), (1.5, 5), (1.4, 11)], "hw_statue", n=10)
    export("hwReaper", m, c)


def tombstones():
    shapes = {
        "hwTombRound": [(-1.0, 0), (1.0, 0), (1.0, 1.7), (0.7, 2.35), (0, 2.65), (-0.7, 2.35), (-1.0, 1.7)],
        "hwTombPoint": [(-0.95, 0), (0.95, 0), (0.95, 1.8), (1.2, 1.8), (0, 3.2), (-1.2, 1.8), (-0.95, 1.8)],
        "hwTombCross": [(-0.35, 0), (0.35, 0), (0.35, 1.9), (1.1, 1.9), (1.1, 2.55), (0.35, 2.55), (0.35, 3.5), (-0.35, 3.5), (-0.35, 2.55), (-1.1, 2.55), (-1.1, 1.9), (-0.35, 1.9)],
    }
    for i, (name, outline) in enumerate(shapes.items()):
        m, c = Mesh(), Mesh()
        lean = T((0, 0, 0.3)) @ R(radians((4, -6, 5)[i]), 4, "Y") @ R(radians((3, 2, -4)[i]), 4, "X") @ R(pi / 2, 4, "Z")
        for mesh in (m, c):
            mesh.box((0, 0, 0.1), (1.2, 2.8, 0.7), "hw_stone", uv=2)
            mesh.prism([(x, z) for x, z in outline], 0.5, "hw_stone", matrix=lean, uv=2.5)
        if i < 2:
            for row, w in ((1.75, 0.9), (1.35, 1.2), (1.0, 1.0)):
                m.box((0, -0.26, row), (w, 0.03, 0.13), "hw_black", matrix=lean)
        export(name, m, c)


def iron_fence():
    m, c = Mesh(), Mesh()
    for s in (-1, 1):
        m.box((0, s * 4, 1.4), (0.7, 0.7, 2.8), "hw_stone", uv=2)
        m.lathe([(0.55, 2.8), (0.6, 2.95), (0.05, 3.5)], "hw_stone", n=4, matrix=T((0, s * 4, 0)) @ R(pi / 4, 4, "Z"))
        c.box((0, s * 4, 1.2), (0.8, 0.8, 3.2), "hw_stone")
    for i in range(13):
        y = -3.4 + 6.8 * i / 12
        m.tube([(0, y, 0), (0, y, 2.3)], 0.05, "hw_iron", n=5)
        m.lathe([(0.03, 2.2), (0.12, 2.35), (0.01, 2.75)], "hw_iron", n=6, matrix=T((0, y, 0)))
    for z in (0.4, 1.9):
        m.box((0, 0, z), (0.1, 7.6, 0.12), "hw_iron")
    c.box((0, 0, 1.0), (0.25, 7.6, 2.6), "hw_iron")
    export("hwFence", m, c)


def crypt():
    """A mausoleum with a gate on both sides, so you can drive through along x"""
    m, c = Mesh(), Mesh()
    for s in (-1, 1):
        both(m, c, "box", (0, s * 4.7, 2.7), (10, 1.6, 6), "hw_stone", uv=4)
        for x in (-5.2, 5.2):
            m.lathe([(0.7, 0), (0.7, 0.4), (0.5, 0.6), (0.45, 4.9), (0.7, 5.2), (0.7, 5.7)], "hw_white", n=14, matrix=T((x, s * 4.7, 0)))
            m.ball((x + (0.3 if x > 0 else -0.3), s * 3.4, 3.6), 0.35, "hw_glow_green", n=10)
            c.box((x, s * 4.7, 2.7), (1.2, 1.2, 6), "hw_stone")
        for x in (-2.4, 2.4):  # coffins in the walls
            m.box((x, s * 3.88, 2.4), (3.4, 0.12, 1.3), "hw_black")
            m.box((x, s * 3.84, 2.4), (2.7, 0.14, 0.8), "hw_bark")
    both(m, c, "box", (0, 0, 6.0), (12.4, 12.4, 0.8), "hw_stone", uv=4)
    both(m, c, "loft", [[(x, -6.4, 6.4), (x, 6.4, 6.4), (x, 0, 9.6)] for x in (-6.2, 6.2)], "hw_stone", uv=4)
    for x, turn in ((6.3, 0), (-6.3, pi)):
        skull(m, T((x, 0, 6.5)) @ R(turn, 4, "Z") @ Matrix.Scale(1.15, 4), eyes="hw_glow_green", triangles=1200)
    for y in (-6, 0, 6):
        z = 9.6 if y == 0 else 6.4
        m.box((0, y, z + 1.3), (0.3, 0.3, 2.2), "hw_iron")
        m.box((0, y, z + 1.7), (0.3, 1.2, 0.3), "hw_iron")
    export("hwCrypt", m, c)


def dead_tree():
    m, c = Mesh(), Mesh()
    pick = random.Random(31)

    def limb(start, direction, length, radius, depth):
        points, p, d = [start], Vector(start), Vector(direction).normalized()
        for _ in range(4):
            d = (d + Vector((pick.uniform(-0.4, 0.4), pick.uniform(-0.4, 0.4), pick.uniform(-0.15, 0.3)))).normalized()
            p = p + d * length / 4
            points.append(tuple(p))
        m.tube(points, [radius * (1 - 0.17 * k) for k in range(5)], "hw_bark", n=max(5, 9 - depth * 2))
        if depth < 3:
            for _ in range(3 if depth else 5):
                k = pick.randint(2, 4)
                out = Vector((pick.uniform(-1, 1), pick.uniform(-1, 1), pick.uniform(0.0, 0.8)))
                limb(points[k], d * 0.5 + out, length * 0.62, radius * (1 - 0.17 * k) * 0.7, depth + 1)
    limb((0, 0, -0.4), (0.1, 0, 1), 8, 0.85, 0)
    for i, a, (x, y) in around(6, 1):
        m.tube([(x * 0.3, y * 0.3, 1.0), (x * 1.0, y * 1.0, 0.25), (x * 2.2, y * 2.2, -0.2)], [0.5, 0.35, 0.1], "hw_bark", n=7)
    m.ball((0.85, 0.25, 3.0), 0.16, "hw_glow_red", n=8)  # something lives in there
    m.ball((0.85, -0.25, 3.0), 0.16, "hw_glow_red", n=8)
    c.tube([(0, 0, -0.4), (0, 0, 5)], 0.95, "hw_bark", n=8)
    export("hwDeadTree", m, c)


def dead_hand():
    """A bony hand that claws its way out of the ground"""
    m = Mesh()
    for y in (-0.25, 0.25):
        m.tube([(0, y, -0.5), (0.1, y * 0.8, 1.7)], [0.2, 0.17], "hw_bone", n=8)
    m.ball((0.15, 0, 2.1), 0.5, "hw_bone", n=12, scale=(0.5, 1, 0.9))
    for i in range(5):
        y = -0.55 + i * 0.27
        reach = (0.7, 1.0, 1.1, 1.0, 0.75)[i]
        points = [(0.15, y * 0.7, 2.3), (0.05, y * 1.5, 2.3 + reach * 0.8), (0.5, y * 1.8, 2.3 + reach * 1.35), (1.0, y * 1.9, 2.3 + reach * 1.15)]
        m.tube(points, [0.13, 0.12, 0.10, 0.04], "hw_bone", n=6)
        for p in points[1:3]:
            m.ball(p, 0.16, "hw_bone", n=8)
    m.lathe([(1.3, -0.1), (0.9, 0.25), (0.3, 0.35)], "hw_dirt", n=14)
    export("hwHand", m)


def lamp_post():
    m, c = Mesh(), Mesh()
    m.lathe([(0.5, 0), (0.45, 0.3), (0.18, 0.6), (0.13, 4.4)], "hw_iron", n=10)
    m.tube([(0, 0, 4.4), (0.2, 0, 5.4), (1.0, 0, 5.8), (1.6, 0, 5.4)], 0.1, "hw_iron", n=8)
    m.lathe([(0.3, 4.1), (0.5, 4.3), (0.6, 5.1), (0.1, 5.5)], "hw_iron", n=6, matrix=T((1.6, 0, 0)))
    m.lathe([(0.42, 4.25), (0.64, 5.0)], "hw_flame", n=6, matrix=T((1.6, 0, 0)))
    c.tube([(0, 0, -0.2), (0, 0, 4.5)], 0.25, "hw_iron", n=6)
    export("hwLamp", m, c)


def moon():
    """A picture on a flat ball, seen from +x"""
    m = Mesh()
    n, r = 64, 16.0
    ring = lambda x, q: [(x, q * cos(2 * pi * i / n), q * sin(2 * pi * i / n)) for i in range(n)]
    verts = ring(0, r * 0.98) + ring(1.5, r) + ring(4, r * 0.75) + ring(5, r * 0.35)
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(3) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(3 * n, 4 * n))]
    m.add(verts, faces, "hw_moon", uvs=[[(0.5 + verts[i][1] / r / 2.05, 0.5 + verts[i][2] / r / 2.05) for i in f] for f in faces])
    export("hwMoon", m)


def bats():
    m = Mesh()
    pick = random.Random(17)
    for k in range(16):
        frame = T((pick.uniform(-13, 13), pick.uniform(-13, 13), pick.uniform(-6, 6))) @ R(pick.uniform(-0.6, 0.6), 4, "Z") @ Matrix.Scale(pick.uniform(0.8, 1.6), 4)
        m.ball((0, 0, 0), 0.35, "hw_black", n=8, scale=(1.5, 0.8, 0.9), matrix=frame)
        up = pick.uniform(-0.3, 0.9)
        for s in (-1, 1):
            m.lathe([(0.1, 0), (0.01, 0.35)], "hw_black", n=5, matrix=frame @ T((0.4, s * 0.15, 0.2)))
            edge = [(0.35, 0.1), (0.55, 1.2), (0.1, 2.6), (-0.35, 2.0), (-0.15, 1.5), (-0.6, 1.1), (-0.25, 0.7), (-0.5, 0.1)]
            m.loft([[(x, s * y, y * up * 0.5 + z) for x, y in edge] for z in (-0.03, 0.03)], "hw_black", matrix=frame)
    export("hwBats", m)


# ---------------------------------------------------------------- SpiderWeb

def web_pad(name, radius, spokes):
    """Silk, wound around and around"""
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(radius * 0.4, -1.7), (radius * 0.85, -1.1), (radius, -0.45), (radius, 0)], "hw_silk", n=48, uv=4)
    for i in range(1, int(radius / 2)):
        r = i * 2.0 + 0.6
        revolve(m, [(r - 0.09, -0.05), (r + 0.09, -0.05), (r + 0.09, 0.013), (r - 0.09, 0.013)], "hw_white", n=48)
    revolve(m, [(radius - 0.1, -0.3), (radius + 0.12, -0.3), (radius + 0.12, 0.015), (radius - 0.1, 0.015)], "hw_glow_purple", n=48)
    export(name, m, c)


def spider():
    """Stands on the web, its belly 8 m up: you drive under it. Looks along +x"""
    m = Mesh()

    def body(q):
        q.ball((-7.5, 0, 14), 6.6, "x", n=28, scale=(1.25, 1, 0.95))
        q.ball((3.2, 0, 11.6), 4.0, "x", n=24, scale=(1.1, 1, 0.8))
        q.ball((-1.0, 0, 12.2), 1.9, "x", n=16)
        q.ball((6.8, 0, 11.6), 2.3, "x", n=18, scale=(1, 1.1, 0.95))
        for s in (-1, 1):
            q.ball((8.4, s * 0.95, 10.4), 1.0, "x", n=12, scale=(0.9, 0.8, 1.3))
    add(m, fuse(body, 0.3, 9000, 4), "hw_fur", uv=3)
    pick = random.Random(20)
    for _ in range(420):  # bristles
        a, b = pick.random() * 6.3, pick.uniform(-0.6, 1.5)
        n = Vector((cos(a) * cos(b), sin(a) * cos(b), sin(b)))
        p = Vector((-7.5, 0, 14)) + Vector((n.x * 8.2, n.y * 6.5, n.z * 6.2))
        m.tube([p, p + n * pick.uniform(0.5, 1.2) + Vector((-0.4, 0, 0))], [0.07, 0.01], "hw_fur", n=3)
    for s in (-1, 1):  # the mark of a black widow, on top and below
        for z in (20.0, 7.75):
            m.loft([[(-7.5 + x, y, z + dz) for x, y in ((-2.6, -1.5), (0, -0.35), (2.6, -1.5), (2.6, 1.5), (0, 0.35), (-2.6, 1.5))] for dz in (-0.25, 0.25)], "hw_glow_red")
        for x, y, z, r in ((8.7, 0.55, 12.5, 0.55), (8.2, 1.45, 12.7, 0.42), (7.4, 1.75, 13.3, 0.35), (8.0, 0.5, 13.5, 0.4)):
            m.ball((x, s * y, z), r, "hw_glow_red", n=12)
        m.tube([(8.9, s * 0.95, 9.8), (9.7, s * 0.8, 8.4), (9.2, s * 0.4, 7.2)], [0.5, 0.35, 0.03], "hw_glow_green", n=10)
        m.tube([(6.5, s * 2, 10.8), (10, s * 3.4, 12.6), (12.5, s * 2.6, 9.6)], [0.6, 0.5, 0.35], "hw_fur", n=9)
    near, height = S.WEB_NEAR
    foot = near * cos(pi / 8) + 3.6  # on the outer edge of the inner ring
    for k in range(8):
        a = pi / 8 + pi / 4 * k
        hip = Vector((3.2 + 2.6 * cos(a), 3.0 * sin(a), 11.4))
        end = Vector((foot * cos(a), foot * sin(a), height - 0.2))
        knee = hip.lerp(end, 0.38) + Vector((0, 0, 14))
        shin = hip.lerp(end, 0.78) + Vector((0, 0, 7.5))
        points = [hip, hip.lerp(knee, 0.5) + Vector((0, 0, 1.2)), knee, knee.lerp(shin, 0.5) + Vector((0, 0, 0.9)), shin, end]
        m.tube(points, [1.0, 1.05, 0.85, 0.75, 0.55, 0.1], "hw_fur", n=10)
        for p, r in ((knee, 1.05), (shin, 0.72)):
            m.ball(p, r, "hw_glow_purple", n=12, scale=(0.95, 0.95, 0.6))
        for i in range(24):
            j = pick.randint(1, 4)
            p = points[j].lerp(points[j + 1], pick.random()) if j < 5 else points[j]
            n = Vector((pick.uniform(-1, 1), pick.uniform(-1, 1), pick.uniform(-0.6, 1))).normalized()
            m.tube([p, p + n * 1.6], [0.07, 0.01], "hw_fur", n=3)
    export("hwSpider", m)


def cocoon():
    """Somebody lost"""
    m, c = Mesh(), Mesh()
    m.lathe([(0.3, 0), (1.1, 0.4), (1.45, 1.6), (1.3, 2.8), (0.95, 3.6), (0.8, 4.3), (0.2, 5.0)], "hw_silk", n=24, uv=2, wave=lambda k, a, r, z: (r * (1 + 0.05 * sin(5 * a + z)), z))
    for i in range(9):
        z = 0.5 + i * 0.5
        r = 1.5 * (1 - ((z - 1.8) / 4.2) ** 2) + 0.02
        m.tube([(r * cos(a), r * sin(a), z + 0.35 * sin(a + i)) for a in (2 * pi * k / 20 for k in range(21))], 0.07, "hw_white", n=5)
    skull(m, T((0.55, 0, 3.2)) @ R(0.2, 4, "Y") @ Matrix.Scale(0.55, 4), eyes="hw_glow_green", triangles=700)
    c.lathe([(1.0, -0.1), (1.4, 1.5), (0.9, 3.8)], "hw_silk", n=10)
    export("hwCocoon", m, c)


def web_anchors():
    """What the web hangs from, and thin threads between the roads"""
    m = Mesh()
    d, z = S.WEB_FAR
    pick = random.Random(40)
    for k in range(8):
        a = pi / 4 * k
        x, y = cos(a), sin(a)
        m.tube([(x * (d + 5), y * (d + 5), z - 0.8), (x * (d + 28), y * (d + 28), z + 9), (x * 130, y * 130, z + 24)], [0.7, 0.35, 0.25], "hw_silk", n=7)
        b = a + pi / 8
        for r, h in ((20, 0.6), (27, 1.2), (50, 2.6), (58, 3.5), (66, 4.2)):
            half = r * sin(pi / 8) * 2 - 3
            mid = Vector((r * cos(b) * cos(pi / 8), r * sin(b) * cos(pi / 8), h - 1.0))
            side = Vector((-sin(b), cos(b), 0))
            m.tube([mid + side * (half / 2 + 1.2) * t - Vector((cos(b), sin(b), 0)) * 1.6 * (1 - t * t) - Vector((0, 0, 0.7 * (1 - t * t))) for t in (-1, -0.5, 0, 0.5, 1)], 0.09, "hw_white", n=5)
        if k % 2:
            m.tube([(x * d * 1.03, y * d * 1.03, z - 1), (x * d * 1.03, y * d * 1.03, z - 13)], 0.12, "hw_white", n=5)
            m.ball((x * d * 1.03, y * d * 1.03, z - 15), 2.4, "hw_silk", n=14, scale=(0.8, 0.8, 1.5))
    export("hwWebAnchors", m)


# ---------------------------------------------------------------- HauntedBallroom

def ballroom():
    m, c = Mesh(), Mesh()
    h, b, up = S.HALL, S.BALCONY, S.FLOOR_2
    square = lambda s, z: [(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)]
    m.loft([square(h + 0.6, -2.2), square(h + 0.6, -0.4), square(h, 0)], ["hw_stone"] * 4 + ["hw_marble"], uv=10)
    c.loft([square(h + 0.6, -2.2), square(h + 0.6, -0.4), square(h, 0)], "hw_marble")
    rough = wobble(14)
    m.lathe([(3, -19), (16, -14), (30, -8), (46, -2.2)], "hw_dirt", n=48, wave=lambda k, a, r, z: (r * (1 + 0.14 * rough(a, z)), z), uv=9)
    mid = (h + b) / 2
    for s in (-1, 1):  # the balcony goes all the way around
        for mesh in (m, c):
            mats = ["hw_planks"] * 4 + ["hw_marble"] if mesh is m else "hw_marble"
            mesh.box((0, s * mid, up - 0.3), (2 * h, h - b, 0.6), mats, uv=10)
            mesh.box((s * mid, 0, up - 0.3), (h - b, 2 * b, 0.6), mats, uv=10)
    for k in range(4):
        turn = R(pi / 2 * k, 4, "Z")
        stairs = k % 2 == 0
        for y0, y1 in ((-b, -4.7), (4.7, b)) if stairs else ((-b, -9), (-3.5, 3.5), (9, b)):  # inner railing, with gaps to be pushed through
            m.box((b + 0.13, (y0 + y1) / 2, up + 0.25), (0.34, y1 - y0, 0.9), "hw_gold", matrix=turn)  # in line with the balcony it would flicker
            c.box((b + 0.15, (y0 + y1) / 2, up + 0.25), (0.3, y1 - y0, 0.9), "hw_gold", matrix=turn)
        for y in (-29, -17.5, -6.5, 6.5, 17.5):  # pillars
            m.lathe([(0.9, 0), (0.9, 0.4), (0.6, 0.7), (0.52, up - 1.2), (0.9, up - 0.7)], "hw_marble", n=16, matrix=turn @ T((b + 1.0, y, 0)), uv=5)
            c.lathe([(0.85, -0.2), (0.7, 1), (0.7, up - 0.5)], "hw_marble", n=8, matrix=turn @ T((b + 1.0, y, 0)))
        if not stairs:
            continue
        rows, foot, w = [], 8.0, 4.5
        for i in range(41):
            x = foot + (b + 0.4 - foot) * i / 40
            z = (up + 0.03) * S.slope((x - foot) / (b - foot)) - 0.02
            rows.append([(x, -w, -0.5), (x, w, -0.5), (x, w, z), (x, -w, z)])
        m.loft(rows, "hw_marble", matrix=turn, uv=5)
        c.loft(rows, "hw_marble", matrix=turn)
        m.loft([[(x, -2.6, z - 0.1), (x, 2.6, z - 0.1), (x, 2.6, z + 0.014), (x, -2.6, z + 0.014)] for x, z in ((r[2][0], r[2][2]) for r in rows)], "hw_red", matrix=turn)
        for s in (-1, 1):
            m.tube([(r[2][0], s * w, r[2][2] + 0.25) for r in rows[2:-2]], 0.28, "hw_gold", n=8, matrix=turn)
    for r0, r1 in ((6.4, 7.0), (5.0, 5.3)):  # a summoning circle on the dance floor
        revolve(m, [(r0, -0.05), (r1, -0.05), (r1, 0.014), (r0, 0.014)], "hw_glow_purple", n=64)
    for i in range(5):
        a, b2 = 2 * pi * i / 5, 2 * pi * (i + 2) / 5
        p, q = Vector((5.1 * cos(a), 5.1 * sin(a), 0)), Vector((5.1 * cos(b2), 5.1 * sin(b2), 0))
        m.box((0, 0, 0), ((q - p).length, 0.22, 0.024), "hw_glow_purple", matrix=T((p + q) / 2) @ R(atan2(q.y - p.y, q.x - p.x), 4, "Z"))
    export("hwBallroom", m, c)


def ruined_wall():
    """14 m of wall with two tall windows and a broken top, across y. The room is on the -x side"""
    m, c = Mesh(), Mesh()
    w, tops = 7.0, [13, 15.5, 14.2, 17, 16.2, 18.5, 17.4, 15.0, 16.0, 12.4]

    def body(q):
        points = [(-w, -2.0), (w, -2.0)] + [(w - 2 * w * i / 9, z) for i, z in enumerate(tops)]
        outline_prism(q, points, -0.45, 0.45)

    def holes(q):
        for y in (-3.4, 3.4):
            outline_prism(q, [(y - 1.4, 7.4), (y + 1.4, 7.4), (y + 1.4, 11), (y + 0.9, 12.2), (y, 13), (y - 0.9, 12.2), (y - 1.4, 11)], -2, 2)
    add(m, carved(body, holes), lambda p, n: "hw_wallpaper" if n.x < -0.5 else "hw_stone", uv=5)
    add(c, carved(body, lambda q: holes(q)), "hw_stone")
    m.box((-0.5, 0, 0.8), (0.2, 2 * w - 0.04, 1.6), "hw_bark", uv=4)
    for y in (-3.4, 3.4):
        m.box((0, y, 10), (0.14, 0.14, 5.6), "hw_iron")
        m.box((0, y, 9.6), (0.14, 2.8, 0.14), "hw_iron")
    m.box((-0.52, 0, 10), (0.16, 2.4, 3.2), "hw_gold")  # the count
    m.box((-0.56, 0, 10), (0.16, 1.9, 2.7), "hw_black")
    skull(m, T((-0.35, 0, 9.0)) @ R(pi, 4, "Z") @ Matrix.Scale(0.75, 4), triangles=600)
    export("hwWall", m, c)


def organ():
    """A pipe organ of 14 m wide that faces -x"""
    m, c = Mesh(), Mesh()
    m.box((1.5, 0, 2.0), (3.4, 14, 5.0), "hw_bark", uv=4)
    m.box((0.2, 0, 7.0), (1.4, 10, 1.2), "hw_bark", uv=4)
    for i in range(25):
        y = -6.4 + 12.8 * i / 24
        k = abs(i - 12) / 12
        tall = 7 + 9 * (1 - k) ** 0.8 + (2.4 if k > 0.85 else 0)
        r = 0.24 - 0.04 * (i % 2)
        m.tube([(1.4 + 0.5 * (i % 2), y, 4.4), (1.4 + 0.5 * (i % 2), y, 4.4 + tall)], r, "hw_gold" if i % 2 else "hw_iron", n=12)
        m.box((1.4 + 0.5 * (i % 2) - r, y, 5.4), (0.1, 0.24, 0.35), "hw_black")
    for i in range(30):
        m.box((-0.75, -4.6 + 9.2 * i / 29, 7.65), (1.0, 0.26, 0.1), "hw_cream" if i % 3 else "hw_black")
    for s in (-1, 1):
        skull(m, T((-0.3, s * 6.0, 4.5)) @ R(pi, 4, "Z") @ Matrix.Scale(1.3, 4), eyes="hw_glow_purple", triangles=1200)
    c.box((1.5, 0, 5), (3.4, 14, 14), "hw_bark")
    export("hwOrgan", m, c)


def chandelier():
    m = Mesh()
    m.tube([(0, 0, 0), (0, 0, 22)], 0.12, "hw_iron", n=6)
    m.lathe([(0.1, -1.6), (0.8, -0.8), (0.4, 0), (0.9, 0.7), (0.2, 1.8)], "hw_gold", n=16)
    for r, z, n in ((5.2, 0.2, 12), (3.0, 2.0, 8)):
        m.tube([(r * cos(a), r * sin(a), z) for a in (2 * pi * i / 40 for i in range(41))], 0.16, "hw_gold", n=8)
        for i, a, (x, y) in around(n, r):
            m.lathe([(0.18, 0), (0.45, 0.25), (0.5, 0.3)], "hw_gold", n=10, matrix=T((x, y, z)))
            m.lathe([(0.17, 0.2), (0.16, 1.3)], "hw_wax", n=8, matrix=T((x, y, z)))
            flame(m, (x, y, z + 1.3), 0.55)
            m.tube([(x * 0.1, y * 0.1, z + 1.2), (x * 0.5, y * 0.5, z - 0.5), (x, y, z)], 0.08, "hw_gold", n=6)
            m.tube([(x, y, z), (x * 0.9, y * 0.9, z - 0.7), (x * 0.99 * cos(0.2) - y * 0.2, y * cos(0.2) + x * 0.2, z - 0.1)], 0.04, "hw_white", n=4)
    export("hwChandelier", m)


def ghost():
    m = Mesh()

    def sheet(q):
        q.lathe([(2.1, 0.3), (1.6, 1.6), (1.15, 3.4), (1.1, 4.6), (0.9, 5.5), (0.2, 6.0)], "x", n=40, wave=lambda k, a, r, z: (r * (1 + (0.16 if z < 2 else 0.03) * cos(6 * a)), z + (0.5 * cos(6 * a + 1) if z < 1 else 0)))
        for s in (-1, 1):
            q.tube([(0, s * 0.9, 4.0), (1.0, s * 1.7, 3.9), (2.0, s * 1.6, 4.4)], [0.5, 0.45, 0.25], "x", n=10)
    add(m, fuse(sheet, 0.14, 3000, 4), "hw_ghost")
    for s in (-1, 1):
        m.ball((0.98, s * 0.38, 4.9), 0.24, "hw_black", n=10, scale=(0.5, 0.8, 1.3))
    m.ball((1.1, 0, 4.15), 0.28, "hw_black", n=10, scale=(0.4, 0.9, 1.4))
    export("hwGhost", m)


def candelabra():
    m, c = Mesh(), Mesh()
    m.lathe([(0.8, 0), (0.7, 0.2), (0.15, 0.6), (0.12, 3.0)], "hw_gold", n=12)
    for y in (-0.9, 0, 0.9):
        m.tube([(0, 0, 2.4), (0, y * 0.8, 2.5), (0, y, 3.1)], 0.09, "hw_gold", n=6)
        m.lathe([(0.14, 3.0), (0.13, 3.9)], "hw_wax", n=8, matrix=T((0, y, 0)))
        flame(m, (0, y, 3.9), 0.5)
    c.tube([(0, 0, -0.2), (0, 0, 3.4)], 0.3, "hw_gold", n=6)
    export("hwCandelabra", m, c)


# ---------------------------------------------------------------- BoneSerpent

def serpent():
    m, c = Mesh(), Mesh()
    w = S.COIL_WIDE / 2

    def point(turned, across, up):
        r, z = S.coil(turned)
        a = radians(turned)
        return ((r - across) * cos(a), (r - across) * sin(a), z + up - 0.015)
    start, stop, n = -7.0, 538.0, 420
    outline = [(-w, 0), (-w * 0.92, -0.7), (-w * 0.45, -1.5), (0, -2.1), (w * 0.45, -1.5), (w * 0.92, -0.7), (w, 0)]
    rows = []
    for i in range(n + 1):
        t = start + (stop - start) * i / n
        rows.append([point(t, y, z) for y, z in outline])
    both(m, c, "loft", rows, "hw_bone", uv=5)
    mouths = [(low, 1) for low, _ in S.SHORTCUTS] + [(high, -1) for _, high in S.SHORTCUTS if high]
    # vertebrae every 4 m: a dark joint in the road, a spike below it, and a pair of ribs at every second one
    t, k = 0.0, 0
    while t < 536:
        r = S.coil(t)[0]
        half = degrees(0.16 / r)
        high = 0.04 if t > 500 else 0.016  # there the road runs over the nest, which lies 1.5 cm higher
        m.loft([[point(t + d, y, z) for y, z in ((-w * 0.97, -0.1), (w * 0.97, -0.1), (w * 0.97, high), (-w * 0.97, high))] for d in (-half, half)], "hw_black")
        m.tube([point(t, 0, -1.6), point(t, 0, -3.2), point(t - degrees(1.2 / r), 0, -5.2)], [0.75, 0.5, 0.05], "hw_bone", n=6)
        for s in (-1, 1):
            m.ball(point(t, s * w, -0.6), 0.75, "hw_bone", n=8, scale=(1, 1, 0.8))
            if k % 2 or any(side == s and abs(t - mouth) * r < degrees(7.5) for mouth, side in mouths) or (s == 1 and t > 478):
                continue
            grow = min(1, 0.45 + t / 200)
            curve = [(w, -0.5), (w + 1.4, 2.0), (w + 1.7, 5.0), (w + 0.6, 8.2), (w - 2.2, 10.4)]
            ribs = [point(t, s * (w + (y - w) * grow), z * grow) for y, z in curve]
            m.tube(ribs, [0.55, 0.52, 0.45, 0.32, 0.04], "hw_bone", n=7)
            c.tube(ribs[:3], 0.4, "hw_bone", n=5)
        t += degrees(4.0 / r)
        k += 1
    tail = [point(-7 - i * 4, 0, -0.9 - 0.25 * i) for i in range(6)]
    m.tube(tail, [2.6, 1.9, 1.3, 0.8, 0.4, 0.05], "hw_bone", n=8)
    # the nest in the middle
    z = S.COIL_UP
    both(m, c, "lathe", [(3, z - 9), (10, z - 5), (S.NEST, z - 1.2), (S.NEST, z)], "hw_bone", n=64, uv=6)
    for q in (S.NEST - 2.2, 8.0):
        revolve(m, [(q, z - 0.05), (q + 0.25, z - 0.05), (q + 0.25, z + 0.014), (q, z + 0.014)], "hw_glow_green", n=64)
    # leg bones as shortcuts
    for low, high in S.SHORTCUTS:
        near, far = S.shortcut(low, high)
        zl = lambda x, y: S.coil(low + degrees(atan2(y, x)))[1]
        zh = (lambda x, y: S.coil(high + degrees(atan2(y, x)))[1]) if high else (lambda x, y: z)
        rows, frame = [], R(radians(low), 4, "Z")
        for i in range(41):
            x = near + (far - near) * i / 40
            k2 = S.slope(((near - x) - 1.5) / (near - far - 3), 0.3)
            wide = 3.3 + 1.2 * abs(2 * i / 40 - 1) ** 5
            height = lambda y: zl(x, y) * (1 - k2) + zh(x, y) * k2 - 0.015
            rows.append([(x, -wide, height(-wide)), (x, wide, height(wide)), (x, wide * 0.8, height(wide) - 0.9), (x, 0, height(0) - 1.7), (x, -wide * 0.8, height(-wide) - 0.9)])
        both(m, c, "loft", rows, "hw_bone", matrix=frame, uv=5)
    export("hwSerpent", m, c)


def serpent_head():
    """The skull of the serpent, 13 m long, lower jaw on the ground"""
    m, c = Mesh(), Mesh()

    def bone(q):
        q.ball((-2.0, 0, 6.6), 3.6, "x", n=24, scale=(1.15, 1.05, 0.85))
        q.loft([[(x, -y, z), (x, y, z), (x, y * 0.75, z + h), (x, -y * 0.75, z + h)] for x, y, z, h in ((-1, 3.0, 4.6, 4.2), (3, 2.5, 5.2, 2.9), (7, 1.9, 5.7, 1.9), (9, 1.3, 6.0, 1.2))], "x")
        q.ball((8.4, 0, 6.5), 1.45, "x", n=14, scale=(1, 1.1, 0.8))
        for s in (-1, 1):
            q.tube([(3.2, s * 2.1, 8.4), (0.4, s * 3.1, 9.3), (-3.4, s * 3.0, 9.4)], [0.5, 0.9, 0.7], "x", n=10)
            q.tube([(-3.0, s * 2.6, 9.2), (-6.4, s * 3.6, 10.8), (-9.4, s * 4.0, 13.8)], [1.1, 0.75, 0.1], "x", n=10)
            q.tube([(-4.0, s * 3.0, 6.0), (-7.0, s * 4.3, 6.0), (-9.6, s * 5.0, 7.4)], [0.9, 0.6, 0.08], "x", n=9)
            q.tube([(-4.2, s * 2.9, 5.6), (-3.8, s * 3.0, 2.4), (0, s * 2.8, 1.1), (5.5, s * 1.7, 0.9), (8.2, 0, 1.0)], [0.9, 0.85, 0.75, 0.65, 0.7], "x", n=10)

    def holes(q):
        for s in (-1, 1):
            q.ball((1.2, s * 3.1, 7.2), 1.25, "x", n=16, scale=(1.35, 1, 0.85))
            q.ball((8.9, s * 0.85, 7.2), 0.45, "x", n=10, scale=(1.4, 0.8, 0.9))
    shape = fuse(bone, 0.2, 11000, 4, holes)
    add(m, shape, "hw_bone", uv=4)
    add(c, fuse(bone, 0.5, 700, 1), "hw_bone")
    for s in (-1, 1):
        m.ball((1.1, s * 2.3, 7.2), 0.85, "hw_glow_green", n=14)
        for i in range(8):
            x, y = 8.3 - i * 1.15, s * (1.25 + 0.21 * i)
            size = 2.6 if i == 0 else 1.15 - 0.05 * i
            m.tube([(x, y, 6.0 - 0.13 * i), (x + 0.1, y, 6.0 - 0.13 * i - size * 0.6), (x - 0.15, y * 0.97, 6.0 - 0.13 * i - size)], [0.34, 0.24, 0.02], "hw_white", n=8)
            m.tube([(x - 0.5, y * 0.97, 1.2), (x - 0.6, y * 0.97, 1.2 + size * 0.85)], [0.28, 0.02], "hw_white", n=8)
    export("hwSerpentHead", m, c)


# ---------------------------------------------------------------- MadLab

def lab_deck(name, radius, sides, core):
    m, c = Mesh(), Mesh()
    turn = pi / sides
    big = radius / cos(turn)
    ring = lambda r, z: [(r * cos(turn + 2 * pi * i / sides), r * sin(turn + 2 * pi * i / sides), z) for i in range(sides)]
    both(m, c, "loft", [ring(big - 1.5, -2.2), ring(big, -1.2), ring(big, 0)], "hw_plate", uv=6)
    m.loft([ring(big - 0.6, -0.05), ring(big - 0.6, 0.010)], "hw_hazard", uv=3)
    m.loft([ring(big - 1.5, -0.05), ring(big - 1.5, 0.018)], "hw_plate", uv=6)
    m.lathe([(core * 0.4, -14), (core, -10), (core * 0.8, -2.2)], "hw_iron", n=20, uv=5)
    for i in range(3):
        z = -4 - i * 2.4
        revolve(m, [(core * 1.0, z), (core * 1.18, z), (core * 1.18, z + 0.7), (core * 1.0, z + 0.7)], "hw_glow_green", n=24)
    export(name, m, c)


def brain_jar():
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(5.4, -0.2), (5.0, 1.0), (4.4, 1.6)], "hw_iron", n=32, uv=4)
    m.lathe([(4.1, 1.5), (4.1, 8.5), (3.4, 10.6), (1.6, 11.6)], "hw_glass", n=40)
    m.lathe([(2.2, 11.3), (2.4, 11.8), (1.2, 12.8), (0.3, 13)], "hw_gold", n=24)

    def lobes_of(q):
        for s in (-1, 1):
            q.ball((0, s * 1.15, 6.2), 2.2, "x", n=24, scale=(1.3, 0.85, 0.95))
        q.ball((-1.9, 0, 4.7), 1.15, "x", n=16, scale=(1, 1.4, 0.8))
        q.tube([(-0.9, 0, 4.8), (-0.7, 0, 3.2), (-0.9, 0, 1.8)], [0.7, 0.5, 0.35], "x", n=10)
    verts, faces = fuse(lobes_of, 0.1, 16000, 3)
    fold = []
    for x, y, z in verts:  # carve the folds
        q = sin(3.1 * x + 1.4 * sin(2.3 * z + y)) + sin(3.3 * z + 1.6 * sin(2.1 * y + x)) + sin(2.9 * y + 1.5 * sin(2.6 * x + z))
        k = 1 - 0.09 * max(0, 1 - abs(q) * 2.2) * (z > 3.6)
        fold.append((x * k, y * k, 6 + (z - 6) * k))
    add(m, (fold, faces), "hw_brain", uv=2.5)
    for i, a, (x, y) in around(6, 4.25):
        m.tube([(x, y, 1.4), (x, y, 8.6)], 0.14, "hw_gold", n=8)
    for i, a, (x, y) in around(4, 5.0, pi / 4):  # wires into the brain
        m.tube([(x, y, 1.0), (x * 0.6, y * 0.6, 3.4), (x * 0.3, y * 0.28, 5.2)], 0.1, "hw_red" if i % 2 else "hw_glow_blue", n=6)
        m.box((4.75, 0, 1.3), (0.6, 1.2, 0.5), "hw_glow_green" if i % 2 else "hw_glow_red", matrix=R(a, 4, "Z"))
    c.lathe([(4.4, 1.0), (4.3, 9), (2, 12)], "hw_iron", n=16)
    export("hwBrainJar", m, c)


def tesla():
    m, c = Mesh(), Mesh()
    m.lathe([(2.4, 0), (2.4, 0.7), (1.7, 1.0), (1.5, 1.6)], "hw_iron", n=24)
    m.lathe([(1.05, 1.5), (0.8, 10)], "hw_bark", n=20)
    for i in range(20):
        z = 1.9 + i * 0.4
        r = 1.18 - 0.012 * i
        m.tube([(r * cos(a), r * sin(a), z + 0.2 * a / 6.3) for a in (2 * pi * k / 20 for k in range(21))], 0.09, "hw_gold", n=5)
    revolve(m, [(1.6 + 0.85 * cos(t), 10.8 + 0.75 * sin(t)) for t in (2 * pi * k / 14 for k in range(14))], "hw_iron", n=36)
    m.ball((0, 0, 11.6), 0.95, "hw_glow_blue", n=20)
    pick = random.Random(88)
    for k in range(6):
        a, p = 2 * pi * k / 6 + pick.random(), Vector((0, 0, 11.6))
        points = [p]
        for i in range(6):
            p = p + Vector((cos(a) * 0.9 + pick.uniform(-0.6, 0.6), sin(a) * 0.9 + pick.uniform(-0.6, 0.6), pick.uniform(-0.8, 0.9)))
            points.append(p)
        m.tube(points, [0.14 - 0.02 * i for i in range(7)], "hw_glow_blue", n=4)
    c.lathe([(2.4, -0.2), (2.3, 0.9), (1.2, 1.6), (1.1, 10)], "hw_iron", n=12)
    export("hwTesla", m, c)


def lightning():
    """A bolt between two coils, 50 m along x"""
    m = Mesh()
    pick = random.Random(7)
    for k in range(3):
        n, points = 26, []
        for i in range(n + 1):
            t = i / n
            free = sin(pi * t)
            points.append((-25 + 50 * t, pick.uniform(-1.6, 1.6) * free, pick.uniform(-1.4, 1.4) * free + 4.0 * free * (k - 0.6)))
        m.tube(points, 0.17 - 0.04 * k, "hw_glow_blue" if k else "hw_white", n=5)
        for i in (6, 13, 19):
            p = Vector(points[i])
            m.tube([p, p + Vector((2, pick.uniform(-2, 2), -2)), p + Vector((3, pick.uniform(-3, 3), -4.5))], [0.1, 0.07, 0.01], "hw_glow_blue", n=4)
    export("hwLightning", m)


def specimen():
    """Something green floats in a tank"""
    m, c = Mesh(), Mesh()
    m.lathe([(1.9, 0), (1.9, 0.8), (1.6, 1.0)], "hw_iron", n=24)
    m.lathe([(1.6, 6.4), (1.9, 6.6), (1.9, 7.3), (0.8, 7.7)], "hw_iron", n=24)
    m.lathe([(1.55, 1.0), (1.55, 6.4)], "hw_potion_green", n=28)

    def creature(q):
        q.ball((0, 0, 4.7), 0.75, "x", n=18, scale=(1, 0.95, 1.2))
        q.ball((0.1, 0, 3.4), 0.5, "x", n=14, scale=(0.9, 1, 1.3))
        for s in (-1, 1):
            q.tube([(0, s * 0.35, 3.8), (0.5, s * 0.65, 3.1), (0.8, s * 0.4, 3.6)], [0.17, 0.13, 0.12], "x", n=8)
            q.tube([(0, s * 0.25, 2.9), (0.5, s * 0.5, 2.3), (0.1, s * 0.4, 1.6)], [0.22, 0.17, 0.12], "x", n=8)
    add(m, fuse(creature, 0.07, 1800, 3), "hw_green")
    for s in (-1, 1):
        m.ball((0.55, s * 0.32, 4.75), 0.2, "hw_glow_red", n=10)
    c.lathe([(1.95, -0.2), (1.95, 7.4)], "hw_iron", n=12)
    export("hwSpecimen", m, c)


def jump_ramp():
    """Rises along +x, from x = 0"""
    m, c = Mesh(), Mesh()
    curve = [(11 * i / 14, 1.7 * (i / 14) ** 1.6 - 0.015 * (i == 0)) for i in range(15)]
    both(m, c, "loft", [[(x, -3.5, max(-1.0, z - 1.0) if x > 2.2 else -0.6), (x, 3.5, max(-1.0, z - 1.0) if x > 2.2 else -0.6), (x, 3.5, z), (x, -3.5, z)] for x, z in curve], "hw_plate", uv=4)
    for s in (-1, 1):
        m.loft([[(x, y, z + h) for y, h in ((s * 3.1 - 0.3, -0.1), (s * 3.1 + 0.3, -0.1), (s * 3.1 + 0.3, 0.015), (s * 3.1 - 0.3, 0.015))] for x, z in [(0.03, curve[0][1])] + curve[1:-1] + [(11.03, 1.7)]], "hw_hazard", uv=2)
        m.tube([(1.5, s * 2.6, -1.5), (9.5, s * 2.6, 0.5)], 0.25, "hw_iron", n=8)
    export("hwJumpRamp", m, c)


def acid():
    m = Mesh()
    rough = wobble(3)
    m.lathe([(74, -0.6), (76, 0)], "hw_goo", n=80, wave=lambda k, a, r, z: (r * (1 + 0.04 * rough(a)), z), uv=22)
    pick = random.Random(3)
    for _ in range(70):
        a, r = pick.random() * 6.3, 72 * pick.random() ** 0.5
        m.ball((r * cos(a), r * sin(a), 0), pick.uniform(0.6, 2.6), "hw_goo", n=12, scale=(1, 1, 0.7))
    export("hwAcid", m)


def knife_switch():
    """The big one. IT'S ALIVE"""
    m = Mesh()
    m.box((0, 0, 0), (1.2, 9, 16), "hw_bark", uv=5)
    m.box((0.1, 0, 0), (1.2, 8.2, 15.2), "hw_black")
    for s in (-1, 1):
        for z in (-4.5, 4.5):
            m.box((1.2, s * 2, z), (1.4, 1.1, 1.8), "hw_gold")
        m.box((3.2, s * 2, -1.6), (0.5, 0.5, 7.4), "hw_gold", matrix=T((1.2, 0, -4.5)) @ R(radians(38), 4, "Y") @ T((-1.2, 0, 4.5)) @ T((-2.0, 0, 0)))
    m.tube([(5.0, -3.2, 0.4), (5.0, 3.2, 0.4)], 0.5, "hw_red", n=12)
    m.tube([(5.0, 0, 0.4), (7.2, 0, 1.4)], 0.42, "hw_red", n=10)
    m.ball((7.4, 0, 1.5), 0.9, "hw_red", n=14)
    for y, mat in ((-2.2, "hw_glow_red"), (0, "hw_glow_green"), (2.2, "hw_glow_red")):
        m.ball((0.8, y, 6.7), 0.55, mat, n=12)
    export("hwSwitch", m)


# ---------------------------------------------------------------- CreepyCarnival

def circus_stage():
    m, c = Mesh(), Mesh()
    r = S.STAGE
    m.lathe([(r, -0.3), (r, 0)], "hw_circus", n=96, disc=r)
    c.lathe([(r - 3, -3), (r, -1), (r, 0)], "hw_circus", n=64)
    n = 48
    for i in range(n):  # striped skirt
        a0, a1 = 2 * pi * i / n, 2 * pi * (i + 1) / n
        rows = [[(q * cos(a), q * sin(a), z) for a in (a0, a1)] + [((q - 1) * cos(a), (q - 1) * sin(a), z) for a in (a1, a0)] for q, z in ((r - 5, -6), (r - 1, -2.6), (r, -0.31))]
        m.loft(rows, "hw_red" if i % 2 else "hw_cream")
    for i, a, (x, y) in around(48, r + 0.12):
        m.ball((x, y, -0.55), 0.24, ("hw_flame", "hw_glow_red", "hw_glow_green", "hw_glow_purple")[i % 4], n=8)
    export("hwStage", m, c)


def clown():
    """A clown's head with his mouth wide open: the tunnel runs along x. A face on both sides"""
    m, c = Mesh(), Mesh()
    mouth = [(-4.3, -1), (4.3, -1), (4.6, 1.5), (4.2, 3.9), (2.6, 5.2), (0, 5.6), (-2.6, 5.2), (-4.2, 3.9), (-4.6, 1.5)]

    def head(q):
        q.ball((0, 0, 7.0), 8.6, "x", n=36, scale=(0.82, 0.98, 1.08))
        for t in (-1, 1):
            for s in (-1, 1):
                q.ball((t * 5.4, s * 4.4, 6.9), 2.0, "x", n=16)  # cheeks
                q.tube([(t * 5.6, s * 1.2, 11.9), (t * 5.0, s * 4.6, 13.0)], 0.7, "x", n=10)

    def tunnel(q):
        outline_prism(q, mouth, -12, 12)
        q.box((0, 0, -5.0), (30, 30, 10.02), "x")
    shape = carved_from(fuse(head, 0.3, 9000, 3), tunnel)

    def paint(p, n):
        if abs(p.y) < 4.8 and p.z < 5.8 and abs(n.x) < 0.6:
            return "hw_red"
        for s in (-1, 1):
            if hypot(p.y - s * 3.3, (p.z - 10.4) * 0.8) < 1.9 and abs(p.x) > 3:
                return "hw_purple"
        return "hw_white"
    add(m, shape, paint, uv=4)
    add(c, carved_from(fuse(head, 0.7, 900, 1), tunnel), "hw_white")
    for t in (-1, 1):
        lip = []
        for y, z in mouth[2:]:
            lip.append((t * (6.75 - 0.035 * y * y + 0.05 * z), y * 1.06, z * 1.03))
        lip = [(lip[0][0], lip[0][1], -0.1)] + lip + [(lip[-1][0], lip[-1][1], -0.1)]
        m.tube(lip, 0.75, "hw_red", n=12)
        for i in range(7):  # teeth
            y = -3.3 + 1.1 * i
            top = 5.55 - 0.085 * y * y
            m.lathe([(0.02, top - (1.7 if i % 2 else 1.2)), (0.46, top - 0.3), (0.42, top + 0.3)], "hw_cream", n=8, matrix=T((t * 6.5, y, 0)))
        m.ball((t * 8.0, 0, 8.2), 1.45, "hw_glow_red", n=20)
        for s in (-1, 1):
            m.ball((t * 6.2, s * 3.1, 10.5), 1.15, "hw_flame", n=16)
            m.ball((t * 7.15, s * 3.0, 10.4), 0.42, "hw_black", n=12, scale=(0.8, 0.55, 1.5))
            m.tube([(t * 7.0, s * 1.3, 11.9), (t * 6.4, s * 3.2, 12.6), (t * 4.9, s * 5.2, 14.4)], [0.34, 0.45, 0.1], "hw_black", n=8)
    pick = random.Random(9)
    for s in (-1, 1):  # hair
        for _ in range(26):
            m.ball((pick.uniform(-4, 4), s * pick.uniform(7.3, 9.6), pick.uniform(8, 14)), pick.uniform(1.0, 1.9), "hw_purple", n=10)
    m.lathe([(4.2, 14.6), (3.9, 15.2), (0.15, 24)], "hw_red", n=28)
    for z, r in ((16.4, 3.55), (18.8, 2.5), (21, 1.55)):
        m.lathe([(r, z - 0.35), (r + 0.1, z), (r - 0.2, z + 0.45)], "hw_cream", n=28)
    m.ball((0, 0, 24.2), 1.1, "hw_flame", n=14)
    export("hwClown", m, c)


def carved_from(shape, holes):
    verts, faces = shape
    data = bpy.data.meshes.new("raw")
    data.from_pydata(verts, [], faces)
    data.validate()
    obj = bpy.data.objects.new("raw", data)
    bpy.context.scene.collection.objects.link(obj)
    tool = raw(holes)
    cut = obj.modifiers.new("cut", "BOOLEAN")
    cut.operation, cut.object, cut.solver, cut.use_self = "DIFFERENCE", tool, "EXACT", True
    return result(obj, tool)


def coaster_track():
    m, c = Mesh(), Mesh()
    a, b, n = S.TRACK_IN, S.TRACK_OUT, 288

    # one outline with a material per side: stripes laid on top of the planks would flicker
    outline = [(a, -0.6, "hw_red"), (a, -0.12, "hw_red"), (a + 0.12, 0, "hw_red"), (a + 0.7, 0, "hw_planks"), (57.8, 0, "hw_gold"), (58.2, 0, "hw_planks")]
    outline += [(b - d, h, "hw_red" if d > 0.8 else "hw_cream") for d, h in LIP] + [(b, -0.6, "hw_planks")]
    for mesh, mats in ((m, [mat for _, _, mat in outline]), (c, "hw_planks")):
        revolve(mesh, [(r, z) for r, z, _ in outline], mats, n=n, wave=lambda k, t, r, z: (r, z + S.track(degrees(t))))
    for i in range(96):  # trestle
        t = 2 * pi * i / 96
        top = S.track(degrees(t)) - 0.6
        for r in (a + 1, b - 1):
            m.tube([(r * cos(t), r * sin(t), top), ((r + (1 if r > 58 else -1)) * cos(t), (r + (1 if r > 58 else -1)) * sin(t), -9)], 0.17, "hw_cream", n=5)
        m.tube([((a + 1) * cos(t), (a + 1) * sin(t), top), ((b - 0.4) * cos(t), (b - 0.4) * sin(t), -7)], 0.12, "hw_cream", n=4)
        m.ball(((b + 0.1) * cos(t), (b + 0.1) * sin(t), top + 0.25), 0.26, ("hw_flame", "hw_glow_red", "hw_glow_green", "hw_glow_purple")[i % 4], n=8)
    export("hwTrack", m, c)


def ferris_wheel():
    """Turns in the y-z plane, its hub is at the origin"""
    m = Mesh()
    r = 24.0
    circle = lambda q, x: [(x, q * cos(a), q * sin(a)) for a in (2 * pi * i / 64 for i in range(65))]
    for x in (-1.6, 1.6):
        m.tube(circle(r, x), 0.32, "hw_iron", n=8)
        m.tube(circle(r * 0.62, x), 0.2, "hw_iron", n=6)
        for i in range(12):
            a = 2 * pi * i / 12
            m.tube([(x, 0, 0), (x, r * cos(a), r * sin(a))], 0.18, "hw_red" if i % 2 else "hw_cream", n=6)
        for i in range(72):
            a = 2 * pi * i / 72
            m.ball((x * 1.25, r * cos(a), r * sin(a)), 0.34, ("hw_flame", "hw_glow_purple", "hw_glow_green")[i % 3], n=8)
        for s in (-1, 1):
            m.tube([(x * 2.2, 0, 0), (x * 3.0, s * 13, -30)], 0.55, "hw_iron", n=8)
    m.lathe([(2.6, -2.6), (3.0, -2.2), (3.0, 2.2), (2.6, 2.6)], "hw_gold", n=24, matrix=R(pi / 2, 4, "Y"))
    skull(m, T((2.4, 0, -2.6)) @ Matrix.Scale(2.7, 4), triangles=2600)
    for i in range(12):  # pumpkins as cabins
        a = 2 * pi * i / 12 + pi / 12
        frame = T((0, r * cos(a), r * sin(a) - 3.4))
        m.tube([(0, 0, 3.4), (0, 0, 1.9)], 0.14, "hw_iron", n=6, matrix=frame)
        m.lathe([(0.5, -1.6), (1.7, -1.1), (2.0, 0), (1.6, 1.2), (0.4, 1.6)], "hw_rind", n=40, wave=lambda k, t, q, z: (q * (0.9 + 0.1 * abs(cos(4 * t))), z), matrix=frame)
        for s in (-1, 1):
            m.loft([[(x, s * y, z) for y, z in ((0.3, 0.2), (1.0, 0.35), (0.65, 0.9))] for x in (1.2, 1.95)], "hw_flame", matrix=frame)
        m.loft([[(x, y, z) for y, z in ((-1.0, -0.2), (-0.5, -0.65), (0.5, -0.65), (1.0, -0.2), (0.4, -0.35), (-0.4, -0.35))] for x in (1.2, 1.98)], "hw_flame", matrix=frame)
    export("hwFerrisWheel", m)


def tent():
    m = Mesh()
    n, r = 16, 11.0
    for i in range(n):
        a0, a1 = 2 * pi * i / n, 2 * pi * (i + 1) / n
        mat = "hw_red" if i % 2 else "hw_cream"
        for profile in (((r, 0), (r, 6)), ((r + 0.9, 6), (6.0, 9.2), (2.6, 12.5), (0.25, 17))):
            rows = [[(q * cos(a), q * sin(a), z) for a in (a0, a1)] + [(q * 0.94 * cos(a), q * 0.94 * sin(a), z - 0.12) for a in (a1, a0)] for q, z in profile]
            m.loft(rows, mat)
        mid = (a0 + a1) / 2
        m.lathe([(0.1, -1.5), (1.5, 0)], mat, n=6, matrix=T(((r + 0.7) * cos(mid), (r + 0.7) * sin(mid), 6)))
    m.lathe([(r + 0.4, -3), (r + 0.4, 0)], "hw_planks", n=32, uv=4)
    m.box((r - 0.2, 0, 2.2), (1.2, 4, 4.4), "hw_black")
    m.tube([(0, 0, 16.5), (0, 0, 20)], 0.12, "hw_gold", n=6)
    m.loft([[(0, y, 19.8 - dz), (0, y, 18.4 + dz), (0.1, y, 18.4 + dz), (0.1, y, 19.8 - dz)] for y, dz in ((0, 0), (1.5, 0.3), (3.2, 0.65))], "hw_purple")
    export("hwTent", m)


def balloons():
    m = Mesh()
    pick = random.Random(99)
    for i in range(9):
        a, r, z = 2.4 * i, 0.7 + 0.35 * i, 8 + pick.uniform(-2, 2.5)
        x, y = r * cos(a) * 0.8, r * sin(a) * 0.8
        m.lathe([(0.15, -1.6), (0.8, -0.8), (1.15, 0.1), (0.95, 0.9), (0.1, 1.35)], "hw_red" if i % 4 else "hw_purple", n=18, matrix=T((x, y, z)))
        m.tube([(x, y, z - 1.6), (x * 0.4, y * 0.4, z - 5), (0, 0, 0)], 0.035, "hw_white", n=4)
    export("hwBalloons", m)


# ---------------------------------------------------------------- everything

GROUPS = {
    "JackOLantern": {
        "hwPumpkinShell": pumpkin_shell, "hwPumpkinFloor": pumpkin_floor, "hwPumpkinLid": pumpkin_lid, "hwCandle": candle, "hwLeaf": pumpkin_leaf,
        "hwTongue": lambda: strand("hwTongue", 24, 0, 9.0, "hw_tongue", arch=-0.9, thick=1.4, uv=4),
        "hwPumpkinA": lambda: small_pumpkin("hwPumpkinA", 1), "hwPumpkinB": lambda: small_pumpkin("hwPumpkinB", 2)},
    "WitchCauldron": {
        "hwCauldron": cauldron, "hwBrew": brew, "hwBonfire": bonfire, "hwLid": cork, "hwCrystalBall": crystal_ball, "hwSpellBook": spell_book,
        "hwPotionTray": potion_tray, "hwWitchHat": witch_hat, "hwLadle": ladle, "hwBroom": broom,
        "hwPlankBridge": lambda: strand("hwPlankBridge", 21, 0, 7.0, "hw_planks", arch=0.5, rail="hw_bark", posts="hw_bark")},
    "Graveyard": {
        "hwGraveyard": graveyard, "hwReaper": reaper, "hwTombs": tombstones, "hwFence": iron_fence, "hwCrypt": crypt, "hwDeadTree": dead_tree,
        "hwHand": dead_hand, "hwLamp": lamp_post, "hwMoon": moon, "hwBats": bats},
    "SpiderWeb": {
        "hwWebHub": lambda: web_pad("hwWebHub", S.WEB_HUB, 8), "hwWebPad": lambda: web_pad("hwWebPad", S.WEB_PAD, 4), "hwSpider": spider, "hwCocoon": cocoon,
        "hwWebAnchors": web_anchors,
        "hwStrandHub": lambda: strand("hwStrandHub", 24, 2, 6.6, "hw_silk", edge="hw_white"),
        "hwStrandFar": lambda: strand("hwStrandFar", 26, 3, 6.6, "hw_silk", edge="hw_white"),
        "hwStrandNear": lambda: strand("hwStrandNear", 21, 0, 6.6, "hw_silk", arch=-0.35, edge="hw_white"),
        "hwStrandOuter": lambda: strand("hwStrandOuter", 48, 0, 6.6, "hw_silk", arch=-1.6, edge="hw_white")},
    "HauntedBallroom": {
        "hwBallroom": ballroom, "hwWall": ruined_wall, "hwOrgan": organ, "hwChandelier": chandelier, "hwGhost": ghost, "hwCandelabra": candelabra},
    "BoneSerpent": {"hwSerpent": serpent, "hwSerpentHead": serpent_head},
    "MadLab": {
        "hwLabHub": lambda: lab_deck("hwLabHub", S.LAB_HUB, 6, 8), "hwLabPad": lambda: lab_deck("hwLabPad", S.LAB_PAD, 6, 5), "hwBrainJar": brain_jar, "hwTesla": tesla,
        "hwLightning": lightning, "hwSpecimen": specimen, "hwJumpRamp": jump_ramp, "hwAcid": acid, "hwSwitch": knife_switch,
        "hwCatwalk": lambda: strand("hwCatwalk", 25, S.LAB_UP, 7.0, "hw_plate", rail="hw_hazard"),
        "hwLabBridge": lambda: strand("hwLabBridge", 30, 0, 7.0, "hw_plate", arch=0.7, rail="hw_hazard")},
    "CreepyCarnival": {
        "hwStage": circus_stage, "hwClown": clown, "hwTrack": coaster_track, "hwFerrisWheel": ferris_wheel, "hwTent": tent, "hwBalloons": balloons, "hwPier": pier},
}
BUILDS = {name: build for group in GROUPS.values() for name, build in group.items()}

if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for name in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(GROUPS):
        for build in GROUPS[name].values() if name in GROUPS else [BUILDS[name]]:
            build()
