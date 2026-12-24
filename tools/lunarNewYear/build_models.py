"""Builds the Lunar New Year models and exports them as .dae for BeamNG.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/lunarNewYear/build_models.py

Everything you drive on has its origin on the driving surface (z = 0).
Dragon parts have their origin in the middle of the ring they form.
"""
from math import asin, cos, pi, radians, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = Path(__file__).resolve().parents[2] / "Client/art/LunarNewYearAssets"
OUT.mkdir(parents=True, exist_ok=True)

DRUM_RADIUS = 13.0
BRIDGE_LENGTH = 15.2
BRIDGE_HALF_WIDTH = 3.05
RING_RADIUS = 36.0
RING_HALF_WIDTH = 4.5
# also in build_arenas.py
HUMP = 1.2  # height of the humps in the dragon's back
SADDLE = 6.2  # degrees at both ends of a body part that are flat: as wide as the bridges that land there


class Mesh:
    """Collects closed shapes. Faces are turned outwards, UVs are box mapped in meters / uv scale."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.materials = []

    def add(self, verts, faces, mats, uv=2.0, matrix=None):
        verts = [Vector(v) for v in verts]
        if matrix:
            verts = [matrix @ v for v in verts]
        center = sum(verts, Vector()) / len(verts)
        volume = 0
        for f in faces:
            a = verts[f[0]] - center
            for i in range(1, len(f) - 1):
                volume += a.dot((verts[f[i]] - center).cross(verts[f[i + 1]] - center))
        made = [self.bm.verts.new(v) for v in verts]
        for index, f in enumerate(faces):
            f = [v for i, v in enumerate(f) if v not in f[:i]]
            if len(f) < 3:
                continue
            face = self.bm.faces.new([made[i] for i in (f if volume > 0 else f[::-1])])
            name = mats if isinstance(mats, str) else mats[index]
            if name not in self.materials:
                self.materials.append(name)
            face.material_index = self.materials.index(name)
            face.smooth = True
            face.normal_update()
            n = [abs(c) for c in face.normal]
            axis = n.index(max(n))
            for loop in face.loops:
                p = loop.vert.co
                if name == "lny_drumhead":
                    loop[self.uv].uv = (p.x / (2 * DRUM_RADIUS) + 0.5, p.y / (2 * DRUM_RADIUS) + 0.5)
                elif axis == 2:
                    loop[self.uv].uv = (p.x / uv, p.y / uv)
                elif axis == 0:
                    loop[self.uv].uv = (p.y / uv, p.z / uv)
                else:
                    loop[self.uv].uv = (p.x / uv, p.z / uv)

    def loft(self, rings, mats, **kw):
        """rings: equally long closed outlines; mats: one name, or one per side of the outline"""
        n = len(rings[0])
        faces, names = [], []
        for r in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
                names.append(mats if isinstance(mats, str) else mats[i])
        cap = mats if isinstance(mats, str) else mats[-1]
        faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
        names += [cap, cap]
        self.add([p for ring in rings for p in ring], faces, names, **kw)

    def lathe(self, profile, mats, n=32, **kw):
        """profile: (radius, z) from bottom to top; mats: one name, or one per band plus bottom and top caps"""
        verts = [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for r, z in profile for i in range(n)]
        faces, names = [], []
        bands = len(profile) - 1
        for b in range(bands):
            for i in range(n):
                j = (i + 1) % n
                faces.append((b * n + i, b * n + j, (b + 1) * n + j, (b + 1) * n + i))
                names.append(mats if isinstance(mats, str) else mats[b])
        faces += [tuple(range(n))[::-1], tuple(range(bands * n, (bands + 1) * n))]
        names += [mats, mats] if isinstance(mats, str) else list(mats[bands:bands + 2])
        self.add(verts, faces, names, **kw)

    def box(self, center, size, mat, matrix=None, **kw):
        x, y, z = (s / 2 for s in size)
        ring = [(-x, -y), (x, -y), (x, y), (-x, y)]
        m = (matrix or Matrix()) @ Matrix.Translation(center)
        self.loft([[(a, b, h) for a, b in ring] for h in (-z, z)], mat, matrix=m, **kw)

    def ball(self, center, radius, mat, n=16, scale=(1, 1, 1), matrix=None):
        rings = n // 2
        profile = [(max(0.02, sin(pi * i / rings)) * radius, -cos(pi * i / rings) * radius) for i in range(rings + 1)]
        m = (matrix or Matrix()) @ Matrix.Translation(center) @ Matrix.Diagonal((*scale, 1))
        self.lathe(profile, mat, n=n, matrix=m)

    def tube(self, points, radii, mat, n=8, matrix=None):
        points = [Vector(p) for p in points]
        if 2 < len(points) < 10:  # round off the corners (Catmull-Rom)
            smooth, sizes = [], []
            for i in range(len(points) - 1):
                p0, p1, p2, p3 = points[max(i - 1, 0)], points[i], points[i + 1], points[min(i + 2, len(points) - 1)]
                for t in (0, 0.25, 0.5, 0.75):
                    smooth.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
                    sizes.append(radii[i] * (1 - t) + radii[i + 1] * t)
            points, radii = smooth + points[-1:], sizes + [radii[-1]]
        rings = []
        for i, p in enumerate(points):
            d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            q = d.to_track_quat("Z", "Y")
            rings.append([p + q @ Vector((cos(2 * pi * k / n) * radii[i], sin(2 * pi * k / n) * radii[i], 0)) for k in range(n)])
        self.loft(rings, mat, matrix=matrix)

    def to_object(self, name, sharp=radians(38)):
        self.bm.normal_update()
        edges = [e for e in self.bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > sharp]
        bmesh.ops.split_edges(self.bm, edges=edges)
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for m in self.materials:
            mesh.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def export(name, visual, collision=None):
    base = bpy.data.objects.new("base00", None)
    start = bpy.data.objects.new("start01", None)
    for o in (base, start):
        bpy.context.scene.collection.objects.link(o)
    start.parent = base
    shape = visual.to_object(name)
    shape.parent = start
    triangles = [len(shape.data.polygons), 0]
    if collision:
        col = collision.to_object("Colmesh-1")
        col.data.materials.clear()
        col.parent = start
        triangles[1] = len(col.data.polygons)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.wm.collada_export(filepath=str(OUT / f"{name}.dae"), selected=True, triangulate=True, use_texture_copies=False)
    print(f"MODEL {name}: {triangles[0]} triangles, {triangles[1]} collision triangles")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def drum():
    r = DRUM_RADIUS
    m, c = Mesh(), Mesh()
    barrel = [(r - 1.6, -6.0), (r - 0.2, -5.0), (r + 0.55, -3.9), (r + 0.75, -3.0), (r + 0.55, -2.1), (r, -1.1)]
    m.lathe(barrel + [(r, -0.25), (r - 0.15, 0)], ["lny_lacquer"] * 5 + ["lny_ivory", "lny_ivory", "lny_lacquer", "lny_drumhead"], n=64, uv=3)
    for z, rr in ((-1.1, r + 0.05), (-5.0, r - 0.15)):
        m.lathe([(rr, z - 0.12), (rr + 0.16, z - 0.06), (rr + 0.16, z + 0.06), (rr, z + 0.12)], "lny_gold", n=64)
    for i in range(48):
        a = 2 * pi * i / 48
        m.ball((cos(a) * (r + 0.02), sin(a) * (r + 0.02), -0.65), 0.2, "lny_gold", n=8)
    for i in range(6):  # ring handles
        a = 2 * pi * i / 6 + pi / 6
        turn = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r + 1.0, 0, -3.3))
        points = [(0, sin(t) * 0.9, cos(t) * 0.9) for t in (2 * pi * k / 20 for k in range(21))]
        m.tube(points, [0.13] * 21, "lny_gold", matrix=turn)
        m.ball((-0.2, 0, 0.9), 0.4, "lny_gold", n=10, matrix=turn)
    c.lathe(barrel + [(r, -0.25), (r - 0.15, 0)], "col", n=64)
    export("lnyDrum", m, c)


def platform():
    m, c = Mesh(), Mesh()

    def slab(z0, z1, h0, h1, mats, mesh=m):
        mesh.loft([[(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)] for z, h in ((z0, h0), (z1, h1))], mats, uv=4)

    slab(-0.6, 0, 8, 8, "lny_stone")
    slab(-0.85, -0.6, 8.15, 8.15, "lny_gold")
    slab(-1.9, -0.85, 7.6, 7.6, "lny_lacquer")
    slab(-2.15, -1.9, 7.8, 7.8, "lny_gold")
    slab(-5.5, -2.15, 4.0, 7.2, "lny_stone")
    for x in (-7.55, 7.55):
        for y in (-7.55, 7.55):
            m.box((x, y, 0.45), (0.7, 0.7, 0.9), "lny_lacquer")
            m.box((x, y, 0.95), (0.85, 0.85, 0.12), "lny_gold")
            m.ball((x, y, 1.3), 0.34, "lny_gold", n=12)
            c.box((x, y, 0.75), (0.8, 0.8, 1.5), "col")
    slab(-2.15, 0, 8, 8, "col", c)
    export("lnyPlatform", m, c)


def deck(x):
    """Height of a bridge, x meters from its middle"""
    return 1.4 * (1 + cos(pi * min(1, abs(x) / (BRIDGE_LENGTH / 2 - 0.7)))) / 2  # flat where it overlaps what it lands on


def curl(x):
    """Height of a bridge's sides. They fade out before the ends, so there is nothing to hit when you drive on"""
    t = min(1, max(0, (7.1 - abs(x)) / 2.2))
    return 0.25 * (1 - cos(pi * t)) / 2


def bridge():
    m, c = Mesh(), Mesh()
    half, steps, edge = BRIDGE_LENGTH / 2, 48, BRIDGE_HALF_WIDTH
    inner, crest = 1.8, 2.8  # the deck curls up from inner to crest, so a car can slide into it
    n = 8
    bank = [(inner + (crest - inner) * i / n, (1 - cos(pi * i / n)) / 2) for i in range(n + 1)]
    top = [(edge, 1), *reversed(bank), *((-y, h) for y, h in bank), (-edge, 1)]
    mats = ["lny_lacquer"] * 2 + ["lny_gold"] + ["lny_lacquer"] * n + ["lny_stone"] + ["lny_lacquer"] * n + ["lny_gold", "lny_lacquer"]

    def slab(mesh, sink, mats):
        rings = []
        for i in range(steps + 1):
            x = -half + BRIDGE_LENGTH * i / steps
            z = deck(x) - sink
            rings.append([(x, -edge, z - 0.6), (x, edge, z - 0.6)] + [(x, y, z + h * curl(x)) for y, h in top])
        mesh.loft(rings, mats, uv=3)

    slab(m, 0.015, mats)  # a hair lower than what it lies on, so they don't flicker
    slab(c, 0, "col")  # exactly level with what it lies on
    for side in (-1, 1):
        for i in range(-3, 4):  # posts hang below the deck so they never catch a car
            x = i * 2.1
            m.box((x, side * 3.12, deck(x) - 0.35), (0.35, 0.2, 0.9), "lny_gold")
    export("lnyBridge", m, c)


def gate():
    m, c = Mesh(), Mesh()
    for x in (-5.6, 5.6):
        m.lathe([(0.75, 0), (0.75, 0.5), (0.5, 0.75)], "lny_stone", n=16, matrix=Matrix.Translation((x, 0, 0)))
        m.lathe([(0.42, 0.7), (0.38, 8.2)], "lny_lacquer", n=16, matrix=Matrix.Translation((x, 0, 0)))
        for z in (1.0, 5.4):
            m.lathe([(0.47, z), (0.47, z + 0.2)], "lny_gold", n=16, matrix=Matrix.Translation((x, 0, 0)))
        c.box((x, 0, 4.1), (1.1, 1.1, 8.2), "col")
        c.box((x, 0, 0.3), (1.4, 1.4, 0.6), "col")
    m.box((0, 0, 5.9), (13.4, 0.55, 0.6), "lny_lacquer")
    m.box((0, 0, 7.5), (12.6, 0.55, 0.5), "lny_lacquer")
    m.box((0, 0, 6.26), (13.5, 0.62, 0.12), "lny_gold")
    for x in (-3.6, 3.6):
        m.box((x, 0, 6.8), (2.4, 0.2, 0.9), "lny_roof")
    m.box((0, 0, 6.75), (2.3, 0.7, 2.36), "lny_gold")
    for side in (-1, 1):  # both sides of the sign, with their own UVs
        y = side * 0.36
        quad = [(-side * -1.0, y, 5.75), (-side * 1.0, y, 5.75), (-side * 1.0, y, 7.75), (-side * -1.0, y, 7.75)]
        first = len(m.bm.faces)
        m.add(quad + [(q[0], side * 0.3, q[2]) for q in quad], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], "lny_sign")
        m.bm.faces.ensure_lookup_table()
        for face in m.bm.faces[first:]:
            for loop in face.loops:
                p = loop.vert.co
                loop[m.uv].uv = (0.5 + side * -p.x / 2.0, (p.z - 5.75) / 2.0)

    def roof(z, length, depth, height):
        n = 24
        rings = []
        for i in range(n + 1):
            t = i / n * 2 - 1
            x, lift = t * length / 2, abs(t) ** 3 * 0.9
            outline = [(-depth, 0), (-depth * 0.5, height * 0.35), (0, height), (depth * 0.5, height * 0.35), (depth, 0), (0, height * 0.25)]
            rings.append([(x, y, z + lift + h) for y, h in outline])
        m.loft(rings, ["lny_roof"] * 4 + ["lny_lacquer"] * 2, uv=1.6)
        ridge = [(i / n * length - length / 2, 0, z + height + abs(i / n * 2 - 1) ** 3 * 0.9 + 0.08) for i in range(n + 1)]
        m.tube(ridge, [0.17] * (n + 1), "lny_gold")
        for s in (-1, 1):
            m.tube([(s * length / 2, 0, z + height + 0.95), (s * (length / 2 + 0.6), 0, z + height + 1.3), (s * (length / 2 + 0.7), 0, z + height + 2.0)], [0.17, 0.14, 0.03], "lny_gold")

    roof(8.0, 15.5, 1.9, 1.5)
    m.box((0, 0, 9.8), (6.5, 0.5, 1.4), "lny_lacquer")
    roof(10.3, 8.5, 1.5, 1.3)
    c.box((0, 0, 7.2), (13.4, 0.6, 3.2), "col")
    export("lnyGate", m, c)


def lantern():
    m = Mesh()
    n, rings = 32, 14
    verts = []
    for r in range(rings + 1):
        t = -0.82 + 1.64 * r / rings
        for i in range(n):
            a = 2 * pi * i / n
            radius = 1.45 * (1 - abs(t) ** 2.4 * 0.72) * (1 if i % 2 else 0.955)
            verts.append((cos(a) * radius, sin(a) * radius, t * 1.3))
    m.loft([verts[r * n:(r + 1) * n] for r in range(rings + 1)], "lny_lantern")
    for s in (-1, 1):
        zs = sorted((s * 1.02, s * 1.3))
        m.lathe([(0.82, zs[0]), (0.82, zs[1])], "lny_gold", n=24)
    m.tube([(0, 0, 1.3), (0, 0, 2.4)], [0.05, 0.05], "lny_gold")
    m.tube([(0, 0, -1.3), (0, 0, -1.8)], [0.05, 0.05], "lny_gold")
    m.ball((0, 0, -1.9), 0.2, "lny_gold", n=12)
    for i in range(12):
        a = 2 * pi * i / 12
        m.tube([(cos(a) * 0.08, sin(a) * 0.08, -2.0), (cos(a) * 0.15, sin(a) * 0.15, -2.5), (cos(a) * 0.19, sin(a) * 0.19, -3.4)], [0.05, 0.045, 0.04], "lny_lacquer", n=5)
    export("lnyLantern", m)


def firecrackers():
    m = Mesh()
    m.tube([(0, 0, 0), (0, 0, -7)], [0.05, 0.05], "lny_gold")
    m.ball((0, 0, -0.35), 0.45, "lny_gold", n=14)
    for row in range(11):
        for k in range(4):
            turn = Matrix.Translation((0, 0, -0.9 - row * 0.52)) @ Matrix.Rotation(pi / 2 * k + row * pi / 4, 4, "Z") @ Matrix.Rotation(radians(125), 4, "Y")
            m.lathe([(0.16, 0.1), (0.16, 0.95)], "lny_lantern", n=10, matrix=turn)
            for z in (0.16, 0.79):
                m.lathe([(0.175, z), (0.175, z + 0.1)], "lny_gold", n=10, matrix=turn)
    m.ball((0, 0, -7.1), 0.3, "lny_gold", n=12)
    export("lnyFirecrackers", m)


def ingot():
    def hull(mesh, n, mat):
        rings = []
        for r, z in ((1.45, 0), (1.7, 0.35), (2.05, 0.9), (2.45, 1.5), (2.3, 1.55), (1.9, 1.2), (1.5, 1.05)):
            lift = max(0, (z - 0.3)) * 0.55
            rings.append([(cos(a) * r, sin(a) * r * 0.58, z + lift * cos(a) ** 2) for a in (2 * pi * i / n for i in range(n))])
        mesh.loft(rings, mat)

    m, c = Mesh(), Mesh()
    hull(m, 40, "lny_gold")
    m.ball((0, 0, 1.05), 1.25, "lny_gold", n=24, scale=(1, 0.62, 0.85))
    hull(c, 16, "col")
    c.ball((0, 0, 1.05), 1.25, "col", n=10, scale=(1, 0.62, 0.85))
    export("lnyIngot", m, c)


def body_outline(width, depth):
    """Flat back, round belly. First side is the back you drive on."""
    belly = 10
    return [(-width, 0), (width, 0)] + [(width * cos(pi * i / belly), -depth * sin(pi * i / belly)) for i in range(1, belly)]


def on_ring(angle, across, z):
    return ((RING_RADIUS + across) * cos(angle), (RING_RADIUS + across) * sin(angle), z)


SKIN = ["lny_scales"] + ["lny_scales"] * 2 + ["lny_ivory"] * 6 + ["lny_scales"] * 2


def side_fins(m, angles, height, width):
    """Flame shaped fins that point out sideways, just below the back"""
    for a in angles:
        for s in (-1, 1):
            z, w = height(a) - 0.45, width(a)
            step = 0.028
            m.add([on_ring(a - step, s * (w - 0.35), z - 0.5), on_ring(a + step, s * (w - 0.35), z - 0.5),
                   on_ring(a + step, s * (w - 0.1), z + 0.25), on_ring(a - step, s * (w - 0.1), z + 0.25),
                   on_ring(a - step * 1.6, s * (w + 1.3), z + 0.3)],
                  [(0, 1, 2, 3), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], "lny_gold")


def hump(a):
    """Height of the dragon's back, at an angle from the start of a body part"""
    saddle = radians(SADDLE)
    t = min(1, max(0, (a - saddle) / (radians(45) - 2 * saddle)))
    return HUMP * (1 - cos(2 * pi * t)) / 2


def dragon_body():
    m, c = Mesh(), Mesh()
    arc, n, height = radians(45), 48, hump

    outline = body_outline(RING_HALF_WIDTH, 3.4)
    rings = [[on_ring(arc * i / n, x, height(arc * i / n) + z) for x, z in outline] for i in range(n + 1)]
    m.loft(rings, SKIN, uv=3)
    # the collision runs 10 cm into the next part, so there is no seam to fall or snag on
    over = 0.1 / RING_RADIUS
    ends = [[on_ring(a, x, z) for x, z in outline] for a in (-over, arc + over)]
    c.loft([ends[0], *rings, ends[1]], "col")
    side_fins(m, [arc * (i + 0.5) / 12 for i in range(12)], height, lambda a: RING_HALF_WIDTH)
    export("lnyDragonBody", m, c)


def dragon_aprons():
    """Fill the corners beside a bridge, where it meets the dragon and the drum. Origin in the middle of the ring.

    A wheel that hangs over the edge would hit the side of the bridge there. The aprons start narrow and low and
    get wider and higher towards the bridge, so they lift the wheel back up.
    """
    m, c = Mesh(), Mesh()
    inner, outer = DRUM_RADIUS - 0.6, RING_RADIUS - RING_HALF_WIDTH + 0.6  # ends of the bridge, as in build_arenas.py
    length, widest, low = 6.0, 2.2, 0.7

    def smooth(t):
        return (1 - cos(pi * min(1, max(0, t)))) / 2

    def apron(rim, inwards, rim_height, side, mat):
        along, across = 30, 12
        rings = []
        for i in range(-1, along + 1):
            # starts inside the bridge. No points right on its side: joining the pieces can't handle that
            s = 0.05 + length * i / along if i >= 0 else -0.3
            width = 0.1 + (widest - 0.1) * (1 - min(1, max(0, s) / length)) ** 2
            top = []
            for j in range(-1, across + 1):
                d = 0.03 + (width - 0.03) * j / across if j >= 0 else -0.5  # and inside what the bridge lands on
                r = rim - d if inwards else rim + d
                a = asin(BRIDGE_HALF_WIDTH / r) + s / rim
                x = (r * cos(asin(BRIDGE_HALF_WIDTH / r)) - (inner + outer) / 2) / (outer - inner) * BRIDGE_LENGTH
                at_bridge = deck(x) + curl(x)
                drop = -low * smooth(d / width)
                z = rim_height(max(0, a)) + at_bridge + (drop - at_bridge) * smooth(s / 3)
                # crosses the edges it touches at a slight angle: exactly level would leave slivers when they are joined
                z += -0.015 if i < 0 or j < 0 else 0.005
                top.append((r * cos(a), side * r * sin(a), z))
            rings.append(top)
        # a slab in strips: its ends are bent, too bent for one face
        n, rows = len(rings[0]), len(rings)
        top, count = [p for ring in rings for p in ring], rows * n
        faces = []
        for i in range(rows - 1):
            for j in range(n - 1):
                quad = [i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j]
                for tri in ((quad[0], quad[1], quad[2]), (quad[0], quad[2], quad[3])):
                    faces += [tri, tuple(k + count for k in reversed(tri))]
        border = [j for j in range(n)] + [i * n + n - 1 for i in range(1, rows)]
        border += [(rows - 1) * n + j for j in range(n - 2, -1, -1)] + [i * n for i in range(rows - 2, 0, -1)]
        for a, b in zip(border, border[1:] + border[:1]):
            faces.append((b, a, a + count, b + count))
        for mesh, sink, name in ((m, 0.01, mat), (c, 0, "col")):
            mesh.add([(x, y, z - sink - under) for under in (0, 0.5) for x, y, z in top], faces, name, uv=3)

    for side in (-1, 1):
        apron(RING_RADIUS - RING_HALF_WIDTH, True, hump, side, "lny_scales")
        apron(DRUM_RADIUS - 0.15, False, lambda a: 0, side, "lny_lacquer")
    export("lnyDragonApron", m, c)


def dragon_tail():
    m, c = Mesh(), Mesh()
    arc, n = radians(-13), 14

    def width(a):
        return RING_HALF_WIDTH * (1 - 0.88 * (a / arc) ** 1.3)

    def height(a):
        return 0.9 * (a / arc) ** 2

    rings = []
    for i in range(n + 1):
        a = arc * i / n
        rings.append([on_ring(a, x, height(a) + z) for x, z in body_outline(width(a), 3.4 * width(a) / RING_HALF_WIDTH)])
    m.loft(rings, SKIN, uv=3)
    c.loft(rings, "col")
    side_fins(m, [arc * i / 6 for i in range(1, 6)], height, width)
    tip = Vector(on_ring(arc, 0, 0.7))
    back = Vector((sin(arc), -cos(arc), 0))
    out = Vector((cos(arc), sin(arc), 0))
    for side, up, length in ((0, 0.5, 3.2), (0.7, 0.2, 2.5), (-0.7, 0.2, 2.5), (0.35, 1.0, 2.6), (-0.35, 1.0, 2.6), (0, -0.4, 2.2)):
        d = back + out * side + Vector((0, 0, up))
        m.tube([tip - back * 0.3, tip + d * length * 0.45, tip + d * length * 0.75 + Vector((0, 0, 0.35)), tip + d * length + Vector((0, 0, 0.9))], [0.35, 0.42, 0.25, 0.03], "lny_gold")
    export("lnyDragonTail", m, c)


def dragon_head():
    m, c = Mesh(), Mesh()
    neck = radians(4)
    # the neck starts on the flat end of the last body part and slopes up to the top of the skull
    first, last, n = -radians(SADDLE), neck + 2.6 / RING_RADIUS, 24
    rings = []
    for i in range(n + 1):
        t = i / n
        rise = 3.2 * (1 - cos(pi * t)) / 2 - 0.01  # starts just inside the body, so they don't flicker
        width = RING_HALF_WIDTH + 0.02 - 0.5 * t ** 3
        rings.append([on_ring(first + (last - first) * t, x, rise + z * (3.42 + rise) / 3.42) for x, z in body_outline(width, 3.42)])
    m.loft(rings, SKIN, uv=3)
    c.loft(rings, "col")
    # x = forward out of the neck, y = left, z = up
    frame = Matrix.Translation(on_ring(neck, 0, 0)) @ Matrix.Rotation(neck + pi / 2, 4, "Z")

    def block(sections, mats, mesh=m, n=20):
        rings = []
        for x, w, low, high in sections:
            ring = []
            for i in range(n):
                a = 2 * pi * i / n
                ca, sa = cos(a), sin(a)
                sx, sz = abs(ca) ** 0.62 * (1 if ca > 0 else -1), abs(sa) ** 0.62 * (1 if sa > 0 else -1)
                ring.append((x, w * sx, (low + high) / 2 + (high - low) / 2 * sz))
            rings.append(ring)
        mesh.loft(rings, mats, matrix=frame, uv=2.4)

    skull = [(-0.4, 4.2, -3.2, 0.3), (1.0, 4.1, -2.9, 2.0), (2.6, 3.9, -2.3, 3.1), (4.2, 3.4, -1.0, 3.2), (5.4, 2.7, -0.5, 2.3),
             (7.0, 2.3, -0.4, 1.7), (8.8, 2.3, -0.4, 1.7), (9.9, 2.1, -0.3, 1.9), (10.6, 1.4, 0.1, 1.5)]
    jaw = [(1.5, 3.2, -3.3, -1.6), (3.5, 2.8, -3.3, -1.9), (6.0, 2.0, -3.4, -2.4), (8.0, 1.8, -3.4, -2.5), (9.2, 1.1, -3.1, -2.5)]
    block(skull, "lny_scales")
    block(jaw, "lny_scales")
    block(skull, "col", c, 12)
    block(jaw, "col", c, 12)
    block([(2.0, 2.6, -2.2, -0.9), (5.0, 1.7, -2.4, -1.9), (8.4, 0.9, -2.0, -1.7), (9.6, 0.3, -1.5, -1.3)], "lny_lantern")  # tongue
    for s in (-1, 1):
        for i in range(6):
            x = 5.4 + i * 0.85
            m.tube([(x, s * 1.95, -0.2), (x + 0.05, s * 1.9, -1.15 if i == 5 else -0.8)], [0.2, 0.02], "lny_ivory", matrix=frame)
            if i < 4:
                m.tube([(x, s * 1.6, -2.6), (x, s * 1.6, -1.95)], [0.18, 0.02], "lny_ivory", matrix=frame)
        m.ball((4.5, s * 2.55, 2.7), 0.95, "lny_ivory", n=20, matrix=frame)
        m.ball((5.05, s * 2.95, 2.8), 0.55, "lny_dark", n=16, matrix=frame)
        m.tube([(3.3, s * 2.2, 3.6), (4.4, s * 2.6, 3.95), (5.5, s * 3.2, 3.65)], [0.25, 0.4, 0.05], "lny_gold", matrix=frame)  # brow
        m.ball((10.0, s * 1.15, 1.75), 0.55, "lny_gold", n=14, matrix=frame)  # nostril
        m.tube([(2.4, s * 1.8, 2.8), (1.4, s * 2.3, 4.6), (-0.4, s * 2.9, 5.9), (-2.4, s * 2.8, 6.6)], [0.5, 0.42, 0.28, 0.03], "lny_ivory", n=10, matrix=frame)
        m.tube([(1.0, s * 2.4, 4.9), (0.9, s * 3.2, 6.0), (0.3, s * 3.6, 6.9)], [0.3, 0.2, 0.03], "lny_ivory", matrix=frame)
        m.tube([(9.6, s * 1.9, 1.0), (10.8, s * 3.6, 1.7), (10.2, s * 5.2, 0.6), (8.6, s * 6.0, 1.5)], [0.16, 0.13, 0.09, 0.02], "lny_gold", matrix=frame)
        for i in range(6):  # mane
            z = 2.6 - i * 0.95
            m.tube([(1.8, s * 3.6, z), (0.4, s * 5.0, z + 0.5), (-1.4, s * 5.7, z + 0.3), (-3.0, s * 5.9, z + 1.1)], [0.5, 0.55, 0.35, 0.03], "lny_gold", matrix=frame)
        for i in range(3):
            m.tube([(8.2 - i * 1.2, s * 0.7, -3.2), (7.6 - i * 1.2, s * 0.9, -4.6), (6.4 - i * 1.2, s * 1.0, -5.6)], [0.3, 0.25, 0.02], "lny_gold", matrix=frame)
    export("lnyDragonHead", m, c)


def pearl():
    m = Mesh()
    m.ball((0, 0, 0), 1.3, "lny_pearl", n=32)
    for i in range(7):
        a = 2 * pi * i / 7
        d = Vector((cos(a), sin(a), 0))
        t = Vector((-sin(a), cos(a), 0))
        m.tube([d * 1.25, d * 1.75 + t * 0.35 + Vector((0, 0, 0.4)), d * 1.85 + t * 0.9 + Vector((0, 0, 1.1)), d * 2.2 + t * 1.1 + Vector((0, 0, 2.0))], [0.3, 0.32, 0.2, 0.02], "lny_gold")
    export("lnyPearl", m)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for build in (drum, platform, bridge, gate, lantern, firecrackers, ingot, dragon_body, dragon_aprons, dragon_tail, dragon_head, pearl):
    build()
