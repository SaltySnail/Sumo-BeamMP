"""Builds the Christmas pack models and exports them as .dae for BeamNG.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/christmasPack/build_models.py [-- <model or function name> ...]
Without names it builds everything. Names are the keys of BUILDS at the bottom.

Everything you drive on has its origin on the driving surface (z = 0), props stand on z = 0.
Collision meshes keep their materials: those decide the grip (xp_ice is slippery).
"""
import random
import sys
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = Path(__file__).resolve().parents[2] / "Client/art/ChristmasPackAssets"
OUT.mkdir(parents=True, exist_ok=True)
random.seed(24)

T, R = Matrix.Translation, Matrix.Rotation
GUMS = ("xp_gum_red", "xp_gum_green", "xp_gum_yellow", "xp_gum_purple")
LIGHTS = ("xp_glow_warm", "xp_glow_red", "xp_glow_green", "xp_glow_blue")
DISC = 12.0  # radius of the small cookies and peppermints
BIG = 22.0  # radius of the big cookie
GLOBE = 40.0  # radius of the snow globe's floor


class Mesh:
    """Collects closed shapes. Faces are turned outwards, UVs are box mapped (meters / uv) unless given."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.materials = []

    def add(self, verts, faces, mats, uv=2.0, matrix=None, uvs=None, disc=None):
        """uvs: per face a list of corner UVs. disc: radius (or half sizes) to stretch one picture over, seen from above"""
        if disc and not isinstance(disc, tuple):
            disc = (disc, disc)
        local = [Vector(v) for v in verts]
        verts = [matrix @ v for v in local] if matrix else local
        center = sum(verts, Vector()) / len(verts)
        volume = 0
        for f in faces:
            a = verts[f[0]] - center
            for i in range(1, len(f) - 1):
                volume += a.dot((verts[f[i]] - center).cross(verts[f[i + 1]] - center))
        made = [self.bm.verts.new(v) for v in verts]
        for index, f in enumerate(faces):
            corners = list(range(len(f))) if volume > 0 else list(range(len(f)))[::-1]
            face = self.bm.faces.new([made[f[i]] for i in corners])
            name = mats if isinstance(mats, str) else mats[index]
            if name not in self.materials:
                self.materials.append(name)
            face.material_index = self.materials.index(name)
            face.smooth = True
            face.normal_update()
            n = [abs(c) for c in face.normal]
            axis = n.index(max(n))
            for loop, i in zip(face.loops, corners):
                p = loop.vert.co
                if uvs:
                    loop[self.uv].uv = uvs[index][i]
                elif disc:
                    q = local[f[i]]
                    loop[self.uv].uv = (q.x / (2 * disc[0]) + 0.5, q.y / (2 * disc[1]) + 0.5)
                elif axis == 2:
                    loop[self.uv].uv = (p.x / uv, p.y / uv)
                elif axis == 0:
                    loop[self.uv].uv = (p.y / uv, p.z / uv)
                else:
                    loop[self.uv].uv = (p.x / uv, p.z / uv)

    def loft(self, rings, mats, around=None, repeat=1, **kw):
        """rings: equally long closed outlines; mats: one name, or one per side. around: picture length for wrapped UVs,
        repeat: pictures per round"""
        n = len(rings[0])
        faces, names, uvs, v = [], [], [], 0.0
        for r in range(len(rings) - 1):
            if around:
                step = (sum((Vector(p) for p in rings[r + 1]), Vector()) - sum((Vector(p) for p in rings[r]), Vector())).length / n / around
            for i in range(n):
                j = (i + 1) % n
                faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
                names.append(mats if isinstance(mats, str) else mats[i])
                if around:
                    u0, u1 = i / n * repeat, (i + 1) / n * repeat
                    uvs.append([(u0, v), (u1, v), (u1, v + step), (u0, v + step)])
            if around:
                v += step
        cap = mats if isinstance(mats, str) else mats[-1]
        faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
        names += [cap, cap]
        uvs += [[(0.1, 0.1)] * n] * 2
        self.add([p for ring in rings for p in ring], faces, names, uvs=uvs if around else None, **kw)

    def lathe(self, profile, mats, n=32, wave=None, **kw):
        """profile: (radius, z) from bottom to top; mats: one name, or one per band plus bottom and top caps"""
        rings = []
        for k, (r, z) in enumerate(profile):
            ring = []
            for i in range(n):
                a = 2 * pi * i / n
                rr, zz = wave(k, a, r, z) if wave else (r, z)
                ring.append((rr * cos(a), rr * sin(a), zz))
            rings.append(ring)
        verts, faces, names = [p for ring in rings for p in ring], [], []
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
        self.loft([[(a, b, h) for a, b in ring] for h in (-z, z)], mat, matrix=(matrix or Matrix()) @ T(center), **kw)

    def ball(self, center, radius, mat, n=16, scale=(1, 1, 1), matrix=None):
        half = n // 2
        profile = [(max(0.02, sin(pi * i / half)) * radius, -cos(pi * i / half) * radius) for i in range(half + 1)]
        self.lathe(profile, mat, n=n, matrix=(matrix or Matrix()) @ T(center) @ Matrix.Diagonal((*scale, 1)))

    def tube(self, points, radius, mat, n=8, matrix=None, around=None):
        points = [Vector(p) for p in points]
        radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(points)
        rings = []
        side = None
        for i, p in enumerate(points):
            d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            if side is None:
                side = d.orthogonal()
            side = (side - d * side.dot(d)).normalized()  # carry the frame along, so stripes do not twist
            up = d.cross(side)
            rings.append([p + (side * cos(2 * pi * k / n) + up * sin(2 * pi * k / n)) * radii[i] for k in range(n)])
        self.loft(rings, mat, matrix=matrix, around=around)

    def prism(self, outline, depth, mat, matrix=None, **kw):
        """outline in x and z, pushed out along y"""
        self.loft([[(x, y, z) for x, z in outline] for y in (-depth / 2, depth / 2)], mat, matrix=matrix, **kw)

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
    base, start = bpy.data.objects.new("base00", None), bpy.data.objects.new("start01", None)
    for o in (base, start):
        bpy.context.scene.collection.objects.link(o)
    start.parent = base
    shape = visual.to_object(name)
    shape.parent = start
    triangles = [len(shape.data.polygons), 0]
    if collision:
        col = collision.to_object("Colmesh-1")
        col.parent = start
        triangles[1] = len(col.data.polygons)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.wm.collada_export(filepath=str(OUT / f"{name}.dae"), selected=True, triangulate=True, use_texture_copies=False)
    print(f"MODEL {name}: {triangles[0]} triangles, {triangles[1]} collision triangles")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def around(count, radius, start=0.0):
    for i in range(count):
        a = start + 2 * pi * i / count
        yield i, a, (cos(a) * radius, sin(a) * radius)


# ---------------------------------------------------------------- shared pieces

def bridge(name, length, rise, deck, rail, width=6.4, low=0.45):
    """An arched bridge along x. Its ends lie 1.5 cm low, so they tuck in under the platforms' edges"""
    m, c = Mesh(), Mesh()
    steps = int(length * 2)

    def top(x):
        return rise * (1 + cos(2 * pi * x / length)) / 2 - 0.015

    def strip(mesh, reach, y0, y1, bottom, high, mat, uv=3.2):
        xs = [-reach + 2 * reach * i / steps for i in range(steps + 1)]
        mesh.loft([[(x, y0, top(x) + bottom), (x, y1, top(x) + bottom), (x, y1, top(x) + high), (x, y0, top(x) + high)] for x in xs], mat, uv=uv)

    strip(m, length / 2, -width / 2, width / 2, -low, 0, deck)
    strip(c, length / 2, -width / 2, width / 2, -low, 0, deck)
    reach = length / 2 - 1.3
    for s in (-1, 1):
        y = s * width / 2
        points = [(-reach + 2 * reach * i / steps, y, top(-reach + 2 * reach * i / steps) - 0.02) for i in range(steps + 1)]
        m.tube(points, 0.32, rail, n=12, around=2.4)
        for x in (-reach, reach):
            m.ball((x, y, top(x)), 0.42, "xp_gum_red" if rail == "xp_stripes" else "xp_gold", n=12)
        strip(c, reach, *sorted((y - 0.28, y + 0.28)), -0.4, 0.26, deck)
    export(name, m, c)


def bauble(name, color):
    m = Mesh()
    m.lathe([(0.02, -2.0), *[(sin(a) * 2, -cos(a) * 2) for a in (pi * i / 18 for i in range(1, 18))], (0.02, 2.0)],
            [color] * 7 + ["xp_gold"] + ["xp_icing"] * 2 + ["xp_gold"] + [color] * 9, n=36)
    m.lathe([(0.5, 1.9), (0.55, 2.0), (0.5, 2.5), (0.4, 2.6)], "xp_gold", n=18)
    m.tube([(sin(t) * 0.35, 0, 2.9 + cos(t) * 0.35) for t in (2 * pi * i / 16 for i in range(17))], 0.07, "xp_gold", n=8)
    export(name, m)


# ---------------------------------------------------------------- gingerbread village

def icing_edge(m, radius, bumps, inner=1.3):
    """Icing that lies on a cookie's edge and drips over the side. Purely for looks: 4 cm thick"""
    n = bumps * 8
    rings = []
    for i in range(n + 1):
        a = 2 * pi * i / n
        r = radius - inner - 0.35 * cos(a * bumps)
        drip = 0.55 + 0.5 * max(0, sin(a * bumps)) ** 2 + 0.25 * sin(a * 5 + 1)
        ring = [(r, -0.05), (r + 0.1, 0.035), (radius - 0.1, 0.04), (radius + 0.16, -0.12), (radius + 0.2, -drip), (radius + 0.02, -drip - 0.12), (radius - 0.3, -0.3)]
        rings.append([(cos(a) * q, sin(a) * q, z) for q, z in ring])
    m.loft(rings, "xp_icing")


def slab(mesh, radius, thick, side, top, disc=None, n=72):
    mesh.lathe([(radius * 0.72, -thick), (radius * 0.93, -thick * 0.8), (radius, -thick * 0.45), (radius, -0.12), (radius - 0.12, 0)],
               [side] * 4 + [side, top], n=n, uv=5, disc=disc)


def cookie(name, radius, bumps, thick):
    m, c = Mesh(), Mesh()
    slab(m, radius, thick, "xp_gingerbread", "xp_gingerbread", n=96 if radius > 15 else 64)
    slab(c, radius, thick, "xp_gingerbread", "xp_gingerbread", n=64)
    icing_edge(m, radius, bumps)
    # a ring of icing loops, flat enough to drive over
    ring = radius * 0.62
    loops = bumps // 2
    m.tube([(cos(a) * (ring + 0.55 * cos(a * loops)), sin(a) * (ring + 0.55 * cos(a * loops)), -0.03) for a in (2 * pi * i / (loops * 10) for i in range(loops * 10 + 1))], 0.1, "xp_icing", n=6)
    for i, a, (x, y) in around(loops, radius * 0.76):
        m.ball((x, y, 0), 0.32, GUMS[i % 4], n=10, scale=(1, 1, 0.14))
    export(name, m, c)


def peppermint():
    m, c = Mesh(), Mesh()
    slab(m, DISC, 2.6, "xp_icing", "xp_mint", disc=DISC, n=84)
    slab(c, DISC, 2.6, "xp_mint", "xp_mint", n=64)
    for i, a, (x, y) in around(14, DISC - 0.05):  # red bands down the side, where the swirl ends
        m.box((0, 0, -0.75), (0.3, 2.0, 1.1), "xp_gum_red", matrix=T((x, y, 0)) @ R(a, 4, "Z"))
    export("xpPeppermint", m, c)


def gingerbread_house():
    """You drive through it along x: 7 m wide and 4.6 m high inside"""
    m, c = Mesh(), Mesh()
    length, half, wall, door, high = 16.0, 6.4, 3.5, 4.6, 6.4
    ridge = 12.4
    for s in (-1, 1):
        for mesh in (m, c):
            mesh.box((0, s * (wall + half) / 2, door / 2 - 0.1), (length, half - wall, door + 0.2), "xp_gingerbread", uv=5)
    gable = [(-half, door), (half, door), (half, high), (0, ridge - 0.5), (-half, high)]
    turn = R(pi / 2, 4, "Z")
    m.prism(gable, length, "xp_gingerbread", matrix=turn, uv=5)
    c.prism(gable, length, "xp_gingerbread", matrix=turn)
    slope = atan2(ridge - high, half)
    size = hypot(ridge - high, half) + 1.5
    for s in (-1, 1):  # roof: a thick cookie with icing on top that drips off the eaves
        frame = T((0, 0, ridge)) @ R(-s * slope, 4, "X")
        for mesh, mat in ((m, "xp_gingerbread"), (c, "xp_gingerbread")):
            mesh.box((0, s * size / 2, -0.25), (length + 1.8, size, 0.5), mat, matrix=frame, uv=5)
        n = 60
        rings = []
        for i in range(n + 1):
            x = -length / 2 - 1.0 + (length + 2.0) * i / n
            drop = size + 0.15 + 0.35 * sin(x * 2.1) + 0.2 * sin(x * 4.7)
            rings.append([(x, 0, 0), (x, s * drop, 0), (x, s * drop, 0.22), (x, 0, 0.3)])
        m.loft(rings, "xp_icing", matrix=frame)
        for row in range(3):  # sweets on the roof
            for k in range(6):
                x = -7.5 + k * 3 + (row % 2) * 1.5 - 0.75
                m.ball((x, s * (1.9 + row * 2.4), 0.3), 0.5, GUMS[(k + row) % 4], n=12, scale=(1, 1, 0.65), matrix=frame)
        for x in (-4.6, 0, 4.6):  # glowing windows on the long sides
            y = s * (half + 0.04)
            m.box((x, y, 3.6), (2.0, 0.16, 2.2), "xp_glow_warm")
            for dx, dz, sx, sz in ((0, 1.2, 2.5, 0.22), (0, -1.2, 2.7, 0.3), (-1.1, 0, 0.22, 2.4), (1.1, 0, 0.22, 2.4), (0, 0, 0.12, 2.2), (0, 0, 2.0, 0.12)):
                m.box((x + dx, y + s * 0.08, 3.6 + dz), (sx, 0.24, sz), "xp_icing")
        for x in (-2.3, 2.3):
            m.ball((x, s * (half + 0.1), 3.4), 0.55, GUMS[0 if x < 0 else 1], n=14, scale=(1, 0.4, 1))
    m.tube([(x * 0.5 - 8.6, 0, ridge + 0.15) for x in range(35)], 0.42, "xp_stripes", n=12, around=2.4)
    for end in (-1, 1):  # both fronts
        x = end * (length / 2)
        arch = [(x + end * 0.15, y, z) for y, z in [(-wall, 0), (-wall, 2.6)] + [(-cos(t) * wall, 2.6 + sin(t) * 2.3) for t in (pi * i / 14 for i in range(1, 14))] + [(wall, 2.6), (wall, 0)]]
        m.tube(arch, 0.36, "xp_stripes", n=12, around=2.4)
        m.lathe([(1.15, -0.1), (1.15, 0.1)], "xp_glow_warm", n=24, matrix=T((x + end * 0.05, 0, 8.6)) @ R(pi / 2, 4, "Y"))
        m.tube([(x + end * 0.15, cos(t) * 1.2, 8.6 + sin(t) * 1.2) for t in (2 * pi * i / 24 for i in range(25))], 0.2, "xp_icing", n=8)
        m.box((x + end * 0.12, 0, 8.6), (0.2, 0.14, 2.3), "xp_icing")
        m.box((x + end * 0.12, 0, 8.6), (0.2, 2.3, 0.14), "xp_icing")
        for s in (-1, 1):  # icing zigzag along the gable
            points = []
            for i in range(25):
                t = i / 24
                points.append((x + end * 0.08, s * half * (1 - t), high - 0.45 + (ridge - high) * t - 0.6 + 0.22 * (-1) ** i))
            m.tube(points, 0.1, "xp_icing", n=6)
            for i in range(4):
                m.ball((x + end * 0.1, s * (wall + 1.5), 0.9 + i * 1.5), 0.42, GUMS[(i + (s > 0)) % 4], n=12, scale=(0.5, 1, 1))
    for s in (-1, 1):  # lights inside
        for i in range(9):
            m.ball((-7.2 + i * 1.8, s * 3.4, 4.2 - 0.2 * (i % 2)), 0.2, LIGHTS[i % 4], n=10)
    for mesh in (m, c):
        mesh.box((3.8, 3.4, 11.4), (2.0, 2.0, 5.0), "xp_gingerbread", uv=5)
    m.box((3.8, 3.4, 13.9), (2.5, 2.5, 0.5), "xp_icing")
    export("xpGingerbreadHouse", m, c)


def cane_arch():
    """Two candy canes that hook towards each other over the road (which runs along x)"""
    m, c = Mesh(), Mesh()
    for s in (-1, 1):
        y, r = s * 4.6, 2.0
        points = [(0, y, -0.2 + 7.2 * i / 14) for i in range(15)]
        points += [(0, y - s * r + s * cos(t) * r, 7.0 + sin(t) * r) for t in (pi * 1.12 * i / 14 for i in range(1, 15))]
        m.tube(points, 0.5, "xp_stripes", n=16, around=3.2)
        m.ball(points[-1], 0.5, "xp_icing", n=14)
        m.lathe([(1.0, -0.1), (0.95, 0.25), (0.6, 0.5)], "xp_icing", n=20, matrix=T((0, y, 0)))
        c.lathe([(0.75, -0.2), (0.5, 0.6), (0.5, 7.5)], "xp_gingerbread", n=10, matrix=T((0, y, 0)))
        for side in (-1, 1):  # bow
            m.ball((0.45 * side, y, 5.0), 0.7, "xp_gum_green", n=14, scale=(0.9, 0.45, 0.6), matrix=T((0.35 * side, 0, 0)))
        m.ball((0, y - s * 0.1, 5.0), 0.62, "xp_gold", n=14)
    export("xpCaneArch", m, c)


def gumdrops():
    profile = [(1.45, -0.05), (1.5, 0.3), (1.35, 1.1), (1.05, 1.8), (0.6, 2.25), (0.05, 2.4)]
    for name, mat in (("Red", GUMS[0]), ("Green", GUMS[1]), ("Yellow", GUMS[2]), ("Purple", GUMS[3])):
        m, c = Mesh(), Mesh()
        m.lathe(profile, mat, n=28)
        for i in range(70):  # sugar
            k = random.uniform(0.3, 4.6)
            a, b = profile[int(k)], profile[int(k) + 1]
            r, z = a[0] + (b[0] - a[0]) * (k % 1), a[1] + (b[1] - a[1]) * (k % 1)
            t = random.uniform(0, 2 * pi)
            m.box((cos(t) * r, sin(t) * r, z), (0.11, 0.11, 0.11), "xp_icing", matrix=None)
        c.lathe(profile, "xp_gingerbread", n=14)
        export(f"xpGumdrop{name}", m, c)


def lollipop():
    m, c = Mesh(), Mesh()
    m.tube([(0, 0, -0.2), (0, 0, 7.0)], 0.28, "xp_icing", n=14)
    turn = T((0, 0, 9.4)) @ R(pi / 2, 4, "X")
    m.lathe([(2.4, -0.5), (2.75, -0.25), (2.75, 0.25), (2.4, 0.5)], ["xp_mint"] * 5, n=40, matrix=turn, disc=2.75)
    c.lathe([(0.35, -0.2), (0.35, 7)], "xp_gingerbread", n=8)
    c.lathe([(2.7, -0.45), (2.7, 0.45)], "xp_gingerbread", n=16, matrix=turn)
    for s in (-1, 1):
        m.ball((s * 0.7, 0, 6.6), 0.75, "xp_gum_green", n=14, scale=(1, 0.45, 0.6))
    m.ball((0, 0, 6.6), 0.4, "xp_gold", n=12)
    export("xpLollipop", m, c)


def gingerbread_man():
    """Faces +x"""
    m, c = Mesh(), Mesh()
    outline = []

    def arc(cx, cz, r, a0, a1, n=8):
        outline.extend((cx + cos(radians(a0 + (a1 - a0) * i / n)) * r, cz + sin(radians(a0 + (a1 - a0) * i / n)) * r) for i in range(n + 1))

    arc(1.55, 0.95, 0.95, -100, 40)  # right foot, arm, head, and back down on the left
    outline.append((1.35, 3.3))
    arc(3.0, 5.3, 0.8, -70, 110)
    outline.append((1.15, 5.65))
    arc(0, 7.6, 1.75, -48, 228, 18)
    outline.append((-1.15, 5.65))
    arc(-3.0, 5.3, 0.8, 70, 250)
    outline.append((-1.35, 3.3))
    arc(-1.55, 0.95, 0.95, 140, 280)
    outline.append((0, 2.3))
    turn = R(pi / 2, 4, "Z")
    # thick in the middle, rounded off at the edges
    middle = Vector((0, 4.6))
    rings = []
    for y, shrink in ((-0.55, 0.16), (-0.35, 0.0), (0.35, 0.0), (0.55, 0.16)):
        ring = []
        for p in outline:
            v = Vector(p)
            v -= (v - middle).normalized() * shrink
            ring.append((v.x, y, v.y))
        rings.append(ring)
    m.loft(rings, "xp_gingerbread", matrix=turn, uv=3)

    def on(x, z, side=-1, out=0.56):
        return turn @ Vector((x, side * out, z))

    for side in (-1, 1):  # icing on the front and the back
        for s in (-1, 1):
            m.tube([on(s * (2.55 + 0.14 * (-1) ** i), 4.75 + i * 0.16, side) for i in range(8)], 0.09, "xp_icing", n=6)
            m.tube([on(s * (0.85 + i * 0.2), 1.65 + 0.14 * (-1) ** i, side) for i in range(8)], 0.09, "xp_icing", n=6)
        for i, z in enumerate((3.3, 4.3, 5.2)):
            m.ball(on(0, z, side), 0.34, GUMS[i], n=12)
    for s in (-1, 1):
        m.ball(on(s * 0.62, 8.0), 0.27, "xp_dark", n=12)
        m.ball(on(s * 1.05, 7.2), 0.25, "xp_gum_red", n=12, scale=(0.4, 1, 1))
    m.tube([on(cos(t) * 0.85, 7.5 + sin(t) * 0.75) for t in (radians(205 + 130 * i / 12) for i in range(13))], 0.1, "xp_icing", n=6)
    m.ball(on(0, 5.85), 0.3, "xp_gum_red", n=10)
    for s in (-1, 1):
        m.ball(on(s * 0.65, 5.85), 0.5, "xp_gum_red", n=12, scale=(0.4, 1.1, 0.7))
    c.box((0, 0, 3.0), (1.1, 3.6, 6.2), "xp_gingerbread")
    c.box((0, 0, 5.3), (1.1, 7.4, 1.5), "xp_gingerbread")
    c.box((0, 0, 7.6), (1.1, 3.2, 3.2), "xp_gingerbread")
    export("xpGingerbreadMan", m, c)


# ---------------------------------------------------------------- snow globe

def globe_height(x, y):
    """Four soft hills on the snow between the lake and the edge"""
    h = 0.0
    for k in range(4):
        a = radians(45 + 90 * k)
        d = hypot(x - cos(a) * 29, y - sin(a) * 29) / 9
        if d < 1:
            h += 1.5 * (1 + cos(pi * d)) / 2
    return h


def globe_floor():
    m, c = Mesh(), Mesh()
    for mesh, sectors, fine in ((m, 120, 1.0), (c, 96, 1.4)):
        radii = [0.0, 3.0, 5.5, 8.0, 12.0, 16.0, 20.0]
        while radii[-1] < GLOBE - 0.4:
            radii.append(min(radii[-1] + fine, GLOBE - 0.3))
        verts, faces, names = [(0, 0, 0)], [], []
        for r in radii[1:]:
            for i in range(sectors):
                a = 2 * pi * i / sectors
                x, y = cos(a) * r, sin(a) * r
                verts.append((x, y, globe_height(x, y)))
        body = [(GLOBE, -0.35), (GLOBE + 0.1, -1.2), (GLOBE - 0.8, -2.0)]
        for r, z in body:
            verts += [(cos(2 * pi * i / sectors) * r, sin(2 * pi * i / sectors) * r, z) for i in range(sectors)]
        count = len(radii) - 1 + len(body)
        for i in range(sectors):
            faces.append((0, 1 + i, 1 + (i + 1) % sectors))
            names.append("xp_snow")
        for b in range(count - 1):
            for i in range(sectors):
                j = (i + 1) % sectors
                p, q = 1 + b * sectors, 1 + (b + 1) * sectors
                faces.append((p + i, q + i, q + j, p + j))
                names.append("xp_ice" if b + 1 < len(radii) and 8.0 <= radii[b + 1] < 20.0 else "xp_snow")
        faces.append(tuple(1 + (count - 1) * sectors + i for i in range(sectors))[::-1])
        names.append("xp_snow")
        mesh.add(verts, faces, names, uv=9 if mesh is m else 4)
    for r in (8.0, 20.0):  # soft banks along the ice, only for looks
        n = 120
        m.loft([[(cos(a) * (r + dx + 0.12 * sin(a * 11)), sin(a) * (r + dx + 0.12 * sin(a * 11)), z) for dx, z in ((-0.45, -0.05), (0, 0.05), (0.45, -0.05))] for a in (2 * pi * i / n for i in range(n + 1))], "xp_snow")
    # the stand narrows downwards, so nobody lands on it
    e = GLOBE
    m.lathe([(e - 13, -13.0), (e - 9, -12.4), (e - 8.6, -11.4), (e - 9.4, -10.8), (e - 5, -5.5), (e - 1.6, -3.2), (e - 1.2, -2.8), (e - 1.0, -1.9)],
            ["xp_wood", "xp_gold", "xp_wood", "xp_wood", "xp_wood", "xp_gold", "xp_gold", "xp_wood", "xp_wood"], n=96, uv=6)
    for i, a, (x, y) in around(24, e - 5.1):
        m.ball((x, y, -5.0), 0.75, LIGHTS[i % 4], n=12)
    export("xpGlobeFloor", m, c)


def globe_glass():
    m, c = Mesh(), Mesh()
    middle, ring = 12.0, 7.0
    edge = GLOBE - 0.6
    radius = hypot(edge, middle - ring)
    low = atan2(ring - middle, edge)
    rows, n = 14, 60
    verts, faces = [], []
    for r in range(rows):
        t = low + (pi / 2 - low) * r / rows
        verts += [(cos(2 * pi * i / n) * cos(t) * radius, sin(2 * pi * i / n) * cos(t) * radius, middle + sin(t) * radius) for i in range(n)]
    verts.append((0, 0, middle + radius))
    for r in range(rows - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
    for i in range(n):
        faces.append(((rows - 1) * n + i, (rows - 1) * n + (i + 1) % n, len(verts) - 1))
    m.add(verts, faces, "xp_glass")
    for z, r in ((ring, 0.55), (ring + 1.0, 0.2)):
        rr = edge if z == ring else cos(atan2(z - middle, edge)) * radius
        m.tube([(cos(a) * rr, sin(a) * rr, z) for a in (2 * pi * i / 96 for i in range(97))], r, "xp_gold", n=10)
    for i, a, (x, y) in around(12, edge, pi / 12):
        at = T((x, y, 0))
        m.tube([(0, 0, -0.5 + 7.5 * k / 12) for k in range(13)], 0.45, "xp_stripes", n=14, matrix=at, around=2.8)
        m.lathe([(0.8, -0.3), (0.8, 0.35), (0.55, 0.6)], "xp_gold", n=18, matrix=at)
        m.lathe([(0.55, 6.1), (0.85, 6.5), (0.85, 7.0)], "xp_gold", n=18, matrix=at)
        c.lathe([(0.75, -0.3), (0.5, 0.6), (0.5, 7.0)], "xp_snow", n=10, matrix=at)
    m.lathe([(2.6, middle + radius - 0.3), (2.2, middle + radius + 0.4), (0.8, middle + radius + 0.9), (0.6, middle + radius + 1.6)], "xp_gold", n=28)
    star(m, T((0, 0, middle + radius + 4.2)), 3.0)
    export("xpGlobeGlass", m, c)


def star(m, matrix, size, mat="xp_gold"):
    """Five points, standing up, facing x"""
    points = [(cos(pi / 2 + pi * i / 5) * (size if i % 2 == 0 else size * 0.42), sin(pi / 2 + pi * i / 5) * (size if i % 2 == 0 else size * 0.42)) for i in range(10)]
    verts = [(0, y, z) for y, z in points] + [(size * 0.28, 0, 0), (-size * 0.28, 0, 0)]
    faces = [(i, (i + 1) % 10, 10) for i in range(10)] + [((i + 1) % 10, i, 11) for i in range(10)]
    m.add(verts, faces, mat, matrix=matrix)


def snowflakes():
    """Snow hanging in the air inside the globe"""
    m = Mesh()
    placed = 0
    while placed < 230:
        x, y, z = random.uniform(-37, 37), random.uniform(-37, 37), random.uniform(6, 46)
        if hypot(x, y, z - 12) > 37 or hypot(x, y) < 8:
            continue
        placed += 1
        size = random.uniform(0.22, 0.5)
        turn = T((x, y, z)) @ R(random.uniform(0, pi), 4, "Z") @ R(random.uniform(0, pi), 4, "X")
        for k in range(3):
            m.box((0, 0, 0), (size * 2, size * 0.2, size * 0.1), "xp_icing", matrix=turn @ R(pi / 3 * k, 4, "Z"))
    export("xpSnowflakes", m)


def fir(m, tiers, height, base, trunk, points=14):
    """Stacked skirts with a scalloped edge and snow on top. Returns (radius, z) of every skirt's edge"""
    m.tube([(0, 0, -0.3), (0, 0, height * 0.35)], [trunk, trunk * 0.7], "xp_wood", n=14)
    edges = []
    z0 = height * 0.09
    for t in range(tiers):
        k = t / tiers
        r = base * (1 - k) ** 0.92 + base * 0.07
        z = z0 + (height - z0) * k * 0.97
        top = z + (height - z0) / tiers * 1.75
        if t == tiers - 1:
            top = height

        def wave(i, a, rr, zz, t=t, r=r):
            bump = cos(a * points + t * pi) * (0.09 if i < 3 else 0.03)
            return rr * (1 + bump), zz - (r * 0.09 * (1 + cos(a * points + t * pi)) if i < 3 else 0)

        m.lathe([(r * 0.45, z + r * 0.16), (r * 0.97, z), (r, z + r * 0.05), (r * 0.62, z + (top - z) * 0.45), (max(r * 0.12, 0.05), top)],
                "xp_pine", n=points * 4, wave=wave, uv=2.2)
        m.lathe([(r * 0.70, z + (top - z) * 0.26), (r * 0.985, z + r * 0.045), (r * 1.01, z + r * 0.10), (r * 0.72, z + (top - z) * 0.38)],
                ["xp_snow"] * 3 + ["xp_pine", "xp_snow"], n=points * 4, uv=4,
                wave=lambda i, a, rr, zz, t=t, r=r: (rr * (1 + 0.09 * cos(a * points + t * pi) * (1 if 0 < i < 3 else 0.5)), zz - r * 0.09 * (1 + cos(a * points + t * pi)) * (1 if 0 < i < 3 else 0.5)))
        edges.append((r, z))
    return edges


def big_tree():
    m, c = Mesh(), Mesh()
    edges = fir(m, 7, 23.0, 6.4, 1.1, points=16)
    for t, (r, z) in enumerate(edges):
        count = max(5, int(r * 3))
        for i, a, (x, y) in around(count, r * 1.0, t * 0.4):
            if i % 3 == 0:
                m.ball((x, y, z - 0.35), 0.42, ("xp_gum_red", "xp_gold", "xp_blue")[(i // 3 + t) % 3], n=12)
            else:
                m.ball((x * 1.02, y * 1.02, z + 0.12), 0.17, LIGHTS[(i + t) % 4], n=8)
    turns, points = 6, []
    for i in range(turns * 28 + 1):  # garland that winds up the tree
        k = i / (turns * 28)
        a = 2 * pi * turns * k
        z = 3.2 + k * 17.5
        r = max(0.4, 6.4 * (1 - (z - 2.0) / 21.5) ** 0.95 + 0.35)
        points.append((cos(a) * r, sin(a) * r, z + 0.12 * sin(i * 1.2)))
    m.tube(points, 0.13, "xp_gold", n=6)
    star(m, T((0, 0, 24.2)), 1.9, "xp_glow_warm")
    colors = ("xp_wrap_red", "xp_wrap_green", "xp_blue")
    for i, a, (x, y) in around(9, 5.0, 0.2):  # presents under the tree
        w, h = 1.3 + (i * 37 % 5) * 0.14, 1.0 + (i * 53 % 7) * 0.13
        at = T((x, y, 0)) @ R(a + i, 4, "Z")
        m.box((0, 0, h / 2), (w, w, h), colors[i % 3], matrix=at)
        for size in ((w + 0.05, 0.22, h + 0.05), (0.22, w + 0.05, h + 0.05)):
            m.box((0, 0, h / 2), size, "xp_ribbon", matrix=at)
        for s in (-1, 1):
            m.ball((s * 0.25, 0, h + 0.15), 0.28, "xp_ribbon", n=10, scale=(1, 0.5, 0.6), matrix=at)
    c.lathe([(5.9, -0.2), (5.9, 2.4), (6.2, 3.0), (0.4, 23.0)], "xp_snow", n=20)
    export("xpBigTree", m, c)


def small_tree():
    m, c = Mesh(), Mesh()
    fir(m, 4, 7.5, 2.2, 0.35, points=10)
    c.lathe([(0.45, -0.2), (0.45, 0.8), (1.9, 1.0), (0.2, 7.0)], "xp_snow", n=10)
    export("xpSnowyFir", m, c)


def snowman():
    """Faces +x"""
    m, c = Mesh(), Mesh()
    for z, r in ((1.35, 1.6), (3.5, 1.15), (5.15, 0.85)):
        for mesh, n in ((m, 28), (c, 12)):
            mesh.ball((0, 0, z), r, "xp_snow", n=n, scale=(1, 1, 0.93))
    m.lathe([(1.25, 5.65), (1.25, 5.78)], "xp_dark", n=28)
    m.lathe([(0.82, 5.75), (0.75, 7.1)], "xp_dark", n=28)
    m.lathe([(0.84, 5.8), (0.83, 6.1)], "xp_red", n=28)
    m.tube([(0.75, 0, 5.15), (1.9, 0, 5.05)], [0.2, 0.02], "xp_carrot", n=10)
    for s in (-1, 1):
        m.ball((0.72, s * 0.32, 5.42), 0.12, "xp_dark", n=8)
        m.tube([(0, s * 0.95, 3.7), (0.15, s * 2.0, 4.35), (0.2, s * 2.9, 4.5)], [0.1, 0.08, 0.05], "xp_wood", n=7)
        m.tube([(0.15, s * 2.2, 4.38), (0.3, s * 2.6, 4.95)], [0.06, 0.03], "xp_wood", n=6)
        m.ball((0.2, s * 2.95, 4.5), 0.3, "xp_red", n=12)
    for i in range(5):
        a = radians(-36 + 18 * i)
        m.ball((0.79 * cos(a), 0.62 * sin(a), 4.82 + 0.13 * abs(i - 2) / 2), 0.075, "xp_dark", n=6)
    for z in (3.1, 3.6, 4.05):
        m.ball((1.1 - abs(z - 3.5) * 0.2, 0, z), 0.13, "xp_dark", n=8)
    m.tube([(cos(t) * 0.88, sin(t) * 0.88, 4.45 + 0.06 * sin(3 * t)) for t in (2 * pi * i / 24 for i in range(25))], 0.24, "xp_red", n=10)
    m.box((0.98, 0.42, 3.9), (0.16, 0.42, 1.2), "xp_red", matrix=None)
    m.box((1.0, 0.42, 3.45), (0.17, 0.43, 0.14), "xp_icing")
    export("xpSnowman", m, c)


def cabin():
    """Log cabin with its door facing +x"""
    m, c = Mesh(), Mesh()
    lx, ly, high, ridge = 6.0, 7.0, 3.6, 6.4
    m.box((0, 0, high / 2), (lx - 0.3, ly - 0.3, high), "xp_wood")
    for i in range(8):
        z = 0.22 + i * 0.44
        for s in (-1, 1):
            m.tube([(-lx / 2 - 0.4, s * ly / 2, z), (lx / 2 + 0.4, s * ly / 2, z)], 0.24, "xp_wood", n=10)
            m.tube([(s * lx / 2, -ly / 2 - 0.4, z), (s * lx / 2, ly / 2 + 0.4, z)], 0.24, "xp_wood", n=10)
    m.prism([(-ly / 2, high), (ly / 2, high), (0, ridge)], lx, "xp_planks", matrix=R(pi / 2, 4, "Z"))
    slope = atan2(ridge - high, ly / 2)
    size = hypot(ridge - high, ly / 2) + 0.9
    for s in (-1, 1):
        frame = T((0, 0, ridge + 0.1)) @ R(-s * slope, 4, "X")
        m.box((0, s * size / 2, 0), (lx + 1.2, size, 0.2), "xp_wood", matrix=frame)
        rings = []
        for i in range(25):
            x = -lx / 2 - 0.65 + (lx + 1.3) * i / 24
            drop = size + 0.1 + 0.14 * sin(x * 3)
            rings.append([(x, 0, 0.1), (x, s * drop, 0.05), (x, s * (drop + 0.08), 0.3), (x, s * drop * 0.9, 0.5), (x, 0, 0.55)])
        m.loft(rings, "xp_snow", matrix=frame)
        c.box((0, s * size / 2, 0.1), (lx + 1.2, size, 0.5), "xp_planks", matrix=frame)
        for i in range(9):  # lights along the front of the roof
            t = i / 8
            y = s * t * (ly / 2 + 0.6)
            m.ball((lx / 2 + 0.68, y, ridge + 0.05 - t * (ly / 2 + 0.6) * (ridge - high) / (ly / 2)), 0.13, LIGHTS[i % 4], n=8)
        m.box((lx / 2 + 0.2, s * 2.1, 2.1), (0.2, 1.2, 1.2), "xp_glow_warm")
        for dy, dz, sy, sz in ((0, 0, 0.1, 1.2), (0, 0, 1.2, 0.1), (0, 0.65, 1.5, 0.15), (0, -0.65, 1.5, 0.15), (0.68, 0, 0.15, 1.3), (-0.68, 0, 0.15, 1.3)):
            m.box((lx / 2 + 0.27, s * 2.1 + dy, 2.1 + dz), (0.2, sy, sz), "xp_cream")
    m.box((lx / 2 + 0.2, 0, 1.3), (0.2, 1.5, 2.6), "xp_red")
    m.tube([(lx / 2 + 0.36, cos(t) * 0.42, 1.85 + sin(t) * 0.42) for t in (2 * pi * i / 18 for i in range(19))], 0.13, "xp_pine", n=8)
    m.ball((lx / 2 + 0.45, 0, 1.42), 0.16, "xp_gum_red", n=8)
    m.box((-1.4, 1.6, 6.0), (1.1, 1.1, 2.6), "xp_dark")
    m.box((-1.4, 1.6, 7.4), (1.4, 1.4, 0.35), "xp_snow")
    c.box((0, 0, high / 2), (lx + 0.5, ly + 0.5, high), "xp_planks")
    export("xpCabin", m, c)


def lamp_post():
    m, c = Mesh(), Mesh()
    m.lathe([(0.45, -0.1), (0.45, 0.3), (0.28, 0.6), (0.2, 0.9), (0.14, 1.1), (0.12, 4.6), (0.3, 4.8)], "xp_dark", n=14)
    m.lathe([(0.28, 4.8), (0.46, 5.7)], "xp_glow_warm", n=6)
    m.lathe([(0.62, 5.7), (0.5, 5.85), (0.1, 6.3)], "xp_dark", n=6)
    m.lathe([(0.60, 5.78), (0.52, 6.0), (0.12, 6.42)], "xp_snow", n=12)
    m.tube([(cos(t) * 0.24, sin(t) * 0.24, 1.2 + 3.2 * i / 48) for i, t in ((i, i * 0.6) for i in range(49))], 0.09, "xp_pine", n=6)
    for s in (-1, 1):
        m.ball((0.15, s * 0.28, 4.4), 0.26, "xp_red", n=10, scale=(0.5, 1, 0.7))
    c.lathe([(0.42, -0.1), (0.2, 0.7), (0.2, 6.2)], "xp_snow", n=8)
    export("xpLampPost", m, c)


# ---------------------------------------------------------------- toy express

def wheel(m, x, y, z, r, spokes=8, mat="xp_red"):
    turn = T((x, y, z)) @ R(pi / 2, 4, "X")
    m.lathe([(r, -0.3), (r, 0.3)], "xp_dark", n=32, matrix=turn)
    m.lathe([(r * 0.86, -0.38), (r * 0.86, 0.38)], mat, n=32, matrix=turn)
    m.lathe([(r * 0.25, -0.5), (r * 0.25, 0.5)], "xp_gold", n=16, matrix=turn)
    for k in range(spokes):
        a = 2 * pi * k / spokes
        m.box((0, r * 0.5, 0), (r * 0.12, r * 0.66, 0.84), "xp_gold", matrix=turn @ R(a, 4, "Z"))


def wagon():
    m, c = Mesh(), Mesh()
    lx, ly = 20.0, 12.0
    for mesh in (m, c):
        mesh.box((0, 0, -0.35), (lx, ly, 0.7), "xp_planks", uv=5)
    for s in (-1, 1):  # painted sides, 2 cm below the deck so they never catch a wheel
        m.box((0, s * (ly / 2 + 0.12), -0.62), (lx + 0.3, 0.25, 1.2), "xp_red")
        m.box((0, s * (ly / 2 + 0.16), -0.62), (lx + 0.34, 0.25, 0.25), "xp_gold")
        m.box((s * (lx / 2 + 0.08), 0, -0.62), (0.2, ly, 1.2), "xp_red")
        m.box((0, s * 3.4, -1.2), (lx - 1.0, 0.7, 1.0), "xp_green")
        for x in (-6.2, 6.2):
            wheel(m, x, s * 4.9, -2.5, 1.7, mat="xp_green")
        for x in (-lx / 2 + 0.45, lx / 2 - 0.45):
            m.lathe([(0.3, -0.1), (0.3, 0.7), (0.22, 0.8)], "xp_green", n=14, matrix=T((x, s * (ly / 2 - 0.45), 0)))
            m.ball((x, s * (ly / 2 - 0.45), 1.05), 0.36, "xp_gold", n=14)
            c.box((x, s * (ly / 2 - 0.45), 0.65), (0.6, 0.6, 1.4), "xp_planks")
    for x in (-6.2, 6.2):
        m.tube([(x, -4.9, -2.5), (x, 4.9, -2.5)], 0.25, "xp_dark", n=10)
        m.box((x, 0, -1.7), (3.0, 7.0, 0.7), "xp_wood")
    export("xpWagon", m, c)


def coupler():
    m, c = Mesh(), Mesh()
    for mesh in (m, c):
        mesh.box((0, 0, -0.215), (3.4, 8.0, 0.4), "xp_planks", uv=5)
    m.tube([(-1.6, 0, -1.3), (1.6, 0, -1.3)], 0.35, "xp_gold", n=12)
    export("xpCoupler", m, c)


def locomotive():
    """Starts at x = 0 with an open platform, faces +x"""
    m, c = Mesh(), Mesh()
    ly = 12.0
    for mesh in (m, c):
        mesh.box((13, 0, -0.35), (26, ly, 0.7), "xp_planks", uv=5)
    for s in (-1, 1):
        m.box((13, s * (ly / 2 + 0.12), -0.62), (26.3, 0.25, 1.2), "xp_green")
        m.box((13, s * (ly / 2 + 0.16), -0.62), (26.34, 0.25, 0.25), "xp_gold")
        for x, r in ((3.4, 1.7), (7.4, 1.7), (11.4, 1.7), (15.4, 1.7), (20.0, 1.3), (23.4, 1.3)):
            wheel(m, x, s * 5.3, -4.2 + r, r, 10)
        m.tube([(3.4, s * 5.95, -2.4), (15.4, s * 5.95, -2.4)], 0.2, "xp_gold", n=10)
        m.box((13, s * 3.4, -1.3), (24, 0.8, 1.2), "xp_dark")
    # cab
    m.box((9.6, 0, 4.2), (6.4, 9.6, 8.4), "xp_red", uv=3)
    c.box((9.6, 0, 4.2), (6.4, 9.6, 8.4), "xp_planks")
    m.box((9.6, 0, 8.65), (8.0, 11.2, 0.5), "xp_green", uv=3)
    m.box((9.6, 0, 8.98), (7.6, 10.8, 0.2), "xp_snow", uv=3)
    c.box((9.6, 0, 8.7), (8.0, 11.2, 0.6), "xp_planks")
    for s in (-1, 1):
        m.box((9.6, s * 4.82, 5.8), (3.4, 0.16, 2.6), "xp_glow_warm")
        for dx, dz, sx, sz in ((0, 1.4, 3.9, 0.25), (0, -1.4, 3.9, 0.25), (-1.8, 0, 0.25, 2.9), (1.8, 0, 0.25, 2.9), (0, 0, 0.16, 2.6)):
            m.box((9.6 + dx, s * 4.9, 5.8 + dz), (sx, 0.24, sz), "xp_gold")
        m.box((6.35, s * 2.6, 5.8), (0.16, 2.4, 2.4), "xp_glow_warm")
        for dy, dz, sy, sz in ((0, 1.3, 2.8, 0.22), (0, -1.3, 2.8, 0.22), (-1.3, 0, 0.22, 2.7), (1.3, 0, 0.22, 2.7)):
            m.box((6.3, s * 2.6 + dy, 5.8 + dz), (0.24, sy, sz), "xp_gold")
    m.tube([(6.2, cos(t) * 1.5, 2.3 + sin(t) * 1.5) for t in (2 * pi * i / 28 for i in range(29))], 0.42, "xp_pine", n=10)
    for i, a, (y, z) in around(8, 1.5):
        m.ball((5.8, y, 2.3 + z), 0.17, "xp_gum_red", n=8)
    for s in (-1, 1):
        m.ball((5.75, s * 0.55, 0.85), 0.5, "xp_ribbon", n=12, scale=(0.5, 1, 0.65))
    # boiler
    along = T((12.8, 0, 4.3)) @ R(pi / 2, 4, "Y")
    m.lathe([(3.7, 0), (3.7, 10.6)], "xp_green", n=40, matrix=along, uv=3)
    c.lathe([(3.7, 0), (3.7, 11.6)], "xp_planks", n=16, matrix=along)
    for x in (0.4, 3.6, 6.8, 10.0):
        m.lathe([(3.82, x), (3.82, x + 0.4)], "xp_gold", n=40, matrix=along)
    m.lathe([(3.9, 10.5), (3.9, 11.3), (3.3, 11.7), (1.2, 11.9)], ["xp_dark", "xp_dark", "xp_red", "xp_dark", "xp_gold"], n=40, matrix=along)
    m.lathe([(0.9, 0), (0.9, 0.9), (0.7, 1.0)], ["xp_gold", "xp_gold", "xp_gold", "xp_glow_warm"], n=20, matrix=T((24.5, 0, 6.6)) @ R(pi / 2, 4, "Y"))
    m.box((18, 0, 0.35), (10, 5.0, 1.0), "xp_dark")
    m.lathe([(1.0, 7.5), (0.95, 10.3), (1.7, 12.2), (1.75, 12.6), (1.5, 12.7)], ["xp_dark", "xp_dark", "xp_gold", "xp_dark", "xp_dark", "xp_dark"], n=24, matrix=T((21.8, 0, 0)))
    c.lathe([(1.2, 7.5), (1.6, 12.6)], "xp_planks", n=10, matrix=T((21.8, 0, 0)))
    m.lathe([(1.2, 7.4), (1.2, 8.6), (0.9, 9.2), (0.1, 9.5)], "xp_gold", n=24, matrix=T((17.4, 0, 0)))
    m.tube([(14.8, 0, 7.8), (14.8, 0, 8.6)], 0.2, "xp_dark", n=8)
    m.lathe([(0.8, 8.5), (0.65, 8.8), (0.45, 9.5), (0.1, 9.7)], "xp_gold", n=20, matrix=T((14.8, 0, 0)))
    for i in range(9):  # cowcatcher
        y = -4.8 + i * 1.2
        m.tube([(26.0, y, -0.9), (29.2 - abs(y) * 0.45, y * 0.85, -4.0)], 0.22, "xp_red", n=8)
    m.box((26.1, 0, -0.7), (0.5, 11.6, 1.2), "xp_red")
    export("xpLocomotive", m, c)


def smoke():
    m = Mesh()
    for x, z, r in ((0, 1.0, 1.3), (-1.8, 3.2, 1.9), (-1.2, 4.0, 1.5), (-4.6, 6.0, 2.6), (-3.2, 6.9, 2.0), (-6.2, 7.0, 2.1), (-9.0, 9.2, 3.0), (-7.4, 10.4, 2.3), (-11.0, 10.4, 2.4)):
        m.ball((x, random.uniform(-0.8, 0.8), z), r, "xp_snow", n=20)
    export("xpSmoke", m)


def track():
    """20 m of toy rails, only for looks. Origin on the wagon decks"""
    m = Mesh()
    for i in range(8):
        m.box((-8.75 + i * 2.5, 0, -4.75), (1.1, 13.0, 0.5), "xp_wood")
    for s in (-1, 1):
        m.box((0, s * 5.0, -4.35), (20, 0.5, 0.35), "xp_gold")
    export("xpTrack", m)


def gift(name, paper):
    """A 20 x 20 m present, you drive on its lid"""
    m, c = Mesh(), Mesh()
    m.box((0, 0, -7.0), (19.0, 19.0, 10.4), paper, uv=6)
    m.box((0, 0, -1.1), (20.0, 20.0, 2.2), paper, uv=6)
    c.box((0, 0, -1.1), (20.0, 20.0, 2.2), paper)
    c.box((0, 0, -7.0), (19.0, 19.0, 10.4), paper)
    for turn in (Matrix(), T((0, 0, 0.012)) @ R(pi / 2, 4, "Z")):  # one ribbon lies on top of the other
        m.box((0, 0, -1.09), (20.1, 2.6, 2.24), "xp_ribbon", matrix=turn)
        m.box((0, 0, -7.05), (19.1, 2.6, 10.4), "xp_ribbon", matrix=turn)
    export(name, m, c)


def bow():
    m, c = Mesh(), Mesh()
    for k in range(6):
        a = 2 * pi * k / 6
        turn = R(a, 4, "Z")
        width, lift = 0.75, radians(38 if k % 2 else 22)
        path = []
        for i in range(17):  # a loop that starts and ends in the knot
            t = i / 16
            out, up = 0.2 + 3.1 * sin(pi * t) ** 0.8, -0.95 * sin(2 * pi * t)
            path.append((out * cos(lift) - up * sin(lift), 0.75 + out * sin(lift) + up * cos(lift)))
        rings = []
        for i, (x, z) in enumerate(path):
            w = width * (0.35 + 0.75 * sin(pi * i / 16))
            rings.append([(x, -w, z), (x, w, z), (x, w, z + 0.12), (x, -w, z + 0.12)])
        m.loft(rings, "xp_ribbon", matrix=turn)
    m.ball((0, 0, 0.8), 0.85, "xp_ribbon", n=16)
    c.lathe([(2.3, -0.1), (2.7, 0.9), (1.8, 2.4)], "xp_planks", n=12)
    export("xpBow", m, c)


def nutcracker():
    """Toy soldier, faces +x"""
    m, c = Mesh(), Mesh()
    m.lathe([(1.9, -0.1), (1.9, 0.6), (1.7, 0.75)], "xp_green", n=32)
    m.lathe([(1.93, 0.2), (1.93, 0.4)], "xp_gold", n=32)
    for s in (-1, 1):
        y = s * 0.72
        m.lathe([(0.55, 0.7), (0.6, 2.6)], "xp_dark", n=18, matrix=T((0, y, 0)))
        m.ball((0.35, y, 0.95), 0.6, "xp_dark", n=14, scale=(1.2, 0.95, 0.6))
        m.lathe([(0.56, 2.6), (0.6, 4.2)], "xp_icing", n=18, matrix=T((0, y, 0)))
        m.lathe([(0.63, 2.5), (0.63, 2.7)], "xp_gold", n=18, matrix=T((0, y, 0)))
        shoulder = T((0, s * 1.75, 6.7))
        m.ball((0, 0, 0), 0.55, "xp_gold", n=14, scale=(1, 1, 0.75), matrix=shoulder)
        m.tube([(0, 0, 0), (0, s * 0.15, -2.2)], [0.42, 0.36], "xp_red", n=14, matrix=shoulder)
        m.tube([(0, s * 0.13, -1.9), (0, s * 0.15, -2.24)], 0.42, "xp_gold", n=14, matrix=shoulder)
        m.ball((0, s * 0.16, -2.5), 0.38, "xp_cream", n=12, matrix=shoulder)
        m.ball((0.95, s * 0.42, 8.55), 0.17, "xp_icing", n=10)
        m.ball((1.08, s * 0.42, 8.55), 0.09, "xp_dark", n=8)
        m.box((1.0, s * 0.42, 8.85), (0.14, 0.42, 0.1), "xp_dark")
        m.ball((0.88, s * 0.62, 8.0), 0.2, "xp_gum_red", n=10, scale=(0.5, 1, 1))
        m.tube([(1.05, 0, 7.98), (1.12, s * 0.4, 7.9), (1.0, s * 0.72, 8.1)], [0.14, 0.12, 0.03], "xp_dark", n=8)
        m.box((1.28, s * 0.28, 5.9), (0.1, 0.16, 1.6), "xp_gold")
    m.lathe([(1.3, 4.1), (1.35, 5.0), (1.5, 6.6), (1.2, 7.1), (0.6, 7.3)], "xp_red", n=28)
    m.lathe([(1.42, 4.75), (1.42, 5.1)], "xp_dark", n=28)
    m.box((1.42, 0, 4.92), (0.12, 0.5, 0.42), "xp_gold")
    m.lathe([(0.95, 7.2), (1.02, 7.6), (1.02, 8.9), (0.95, 9.2)], "xp_cream", n=28)
    m.ball((1.08, 0, 8.25), 0.2, "xp_cream", n=10)
    m.box((0.98, 0, 7.62), (0.2, 0.7, 0.32), "xp_icing")
    m.lathe([(0.75, 6.6), (1.12, 7.35), (1.08, 7.55)], "xp_icing", n=20)  # beard and collar
    m.lathe([(1.09, 8.9), (1.09, 9.15), (1.2, 11.0), (1.28, 11.1), (1.2, 11.25)], ["xp_gold", "xp_dark", "xp_gold", "xp_dark", "xp_dark", "xp_dark"], n=28)
    m.box((1.0, 0, 9.05), (1.1, 1.5, 0.12), "xp_dark")
    star(m, T((1.2, 0, 10.0)), 0.5)
    m.ball((0.6, 0, 11.6), 0.4, "xp_red", n=12, scale=(0.7, 0.7, 1.6))
    m.tube([(0.35, 2.3, 0.7), (0.35, 2.3, 9.2)], 0.12, "xp_wood", n=10)  # sword-like staff with a candy top
    m.ball((0.35, 2.3, 9.4), 0.42, "xp_stripes", n=14)
    c.lathe([(1.9, -0.1), (1.9, 0.75)], "xp_planks", n=14)
    c.lathe([(1.35, 0.7), (1.5, 6.8), (1.15, 7.3), (1.2, 11.2)], "xp_planks", n=12)
    export("xpNutcracker", m, c)


def blocks():
    size = 3.4
    for index, letter in enumerate("XMAS"):
        m, c = Mesh(), Mesh()
        h = size / 2
        u0, u1 = index / 4, (index + 1) / 4
        for k in range(6):
            turn = R(pi / 2 * k, 4, "Z") if k < 4 else R(pi / 2 if k == 4 else -pi / 2, 4, "Y")
            face = [(h, -h, -h), (h, h, -h), (h, h, h), (h, -h, h)]
            inner = [(h - 0.3, y * 0.9, z * 0.9) for _, y, z in face]
            pic = [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]
            side = [(u0 + 0.01, 0.01)] * 4
            m.add(face + inner, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], "xp_letters",
                  matrix=T((0, 0, h)) @ turn, uvs=[pic] + [side] * 5)
        c.box((0, 0, h), (size, size, size), "xp_planks")
        export(f"xpBlock{letter}", m, c)


def ramp():
    """From a wagon (x = 0, z = 0) up to a present (x = 14, z = 2.2), 0.7 m tucked in at both ends"""
    m, c = Mesh(), Mesh()
    n = 32

    def top(x):
        t = min(max(x / 14.0, 0), 1)
        return 2.2 * (t * t * (3 - 2 * t)) - 0.015

    xs = [-0.7] + [14.0 * i / n for i in range(n + 1)] + [14.7]
    for mesh in (m, c):
        mesh.loft([[(x, -3.2, top(x) - 0.45), (x, 3.2, top(x) - 0.45), (x, 3.2, top(x)), (x, -3.2, top(x))] for x in xs], "xp_planks", uv=5)
    inside = [x for x in xs if 0.8 <= x <= 13.2]
    for s in (-1, 1):
        m.tube([(x, s * 3.2, top(x) - 0.02) for x in inside], 0.3, "xp_red", n=10)
        c.loft([[(x, s * 3.2 - 0.26, top(x) - 0.4), (x, s * 3.2 + 0.26, top(x) - 0.4), (x, s * 3.2 + 0.26, top(x) + 0.24), (x, s * 3.2 - 0.26, top(x) + 0.24)] for x in inside], "xp_planks")
        for x in (inside[0], inside[-1]):
            m.ball((x, s * 3.2, top(x)), 0.4, "xp_gold", n=12)
    export("xpRamp", m, c)


# ---------------------------------------------------------------- ice rink

RINK_X, RINK_Y, RINK_CORNER = 42.0, 23.0, 12.0


def rink_outline(grow=0.0, step=1.0):
    """Rounded rectangle, counter clockwise from the middle of the right side: (x, y, outward x, outward y)"""
    cx, cy, r = RINK_X - RINK_CORNER, RINK_Y - RINK_CORNER, RINK_CORNER + grow
    points = []

    def straight(x0, y0, x1, y1, nx, ny):
        n = int(max(abs(x1 - x0), abs(y1 - y0)) / step)
        points.extend((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, nx, ny) for i in range(n))

    def corner(x, y, start):
        n = int(18 / step)
        points.extend((x + cos(a) * r, y + sin(a) * r, cos(a), sin(a)) for a in (start + pi / 2 * i / n for i in range(n)))

    straight(cx + r, 0, cx + r, cy, 1, 0)
    corner(cx, cy, 0)
    straight(cx, cy + r, -cx, cy + r, 0, 1)
    corner(-cx, cy, pi / 2)
    straight(-cx - r, cy, -cx - r, -cy, -1, 0)
    corner(-cx, -cy, pi)
    straight(-cx, -cy - r, cx, -cy - r, 0, -1)
    corner(cx, -cy, 1.5 * pi)
    straight(cx + r, -cy, cx + r, 0, 1, 0)
    return points


def rink():
    """Ice hockey rink. Both ends and three spots on each side have no boards"""
    m, c = Mesh(), Mesh()

    def layer(mesh, levels, mat, **kw):
        mesh.loft([[(x, y, z) for x, y, _, _ in rink_outline(grow)] for grow, z in levels], mat, **kw)

    layer(m, [(0.6, -0.25), (0.6, 0)], "xp_rink", disc=(RINK_X + 0.6, RINK_Y + 0.6))
    layer(m, [(-6.0, -4.2), (-1.5, -3.4), (0.75, -1.9), (0.75, -0.25)], "xp_snow", uv=6)
    layer(m, [(0.95, -0.9), (0.95, -0.5)], "xp_red")
    layer(c, [(0.6, -1.9), (0.6, 0)], "xp_rink")
    outline = rink_outline()

    def open_here(x, y):
        return (abs(x) > RINK_X - 0.1 and abs(y) < 7.2) or (abs(y) > RINK_Y - 0.1 and (abs(x) < 6 or 17 < abs(x) < 27))

    runs, run = [], []
    for p in outline:
        if open_here(p[0], p[1]):
            if run:
                runs.append(run)
            run = []
        else:
            run.append(p)
    for run in runs + ([run] if run else []):
        def strip(mesh, low, high, inner, outer, mat):
            mesh.loft([[(x + nx * inner, y + ny * inner, low), (x + nx * outer, y + ny * outer, low), (x + nx * outer, y + ny * outer, high), (x + nx * inner, y + ny * inner, high)] for x, y, nx, ny in run], mat)

        strip(m, -0.02, 1.35, 0.0, 0.45, "xp_icing")
        strip(m, 0.0, 0.28, -0.03, 0.0, "xp_gum_yellow")
        strip(m, 1.35, 1.5, -0.06, 0.52, "xp_red")
        strip(c, -0.1, 1.5, 0.0, 0.45, "xp_snow")
        for x, y, nx, ny in (run[0], run[-1]):  # padded ends
            m.lathe([(0.42, 0), (0.42, 1.6), (0.3, 1.75)], "xp_green", n=16, matrix=T((x + nx * 0.22, y + ny * 0.22, 0)))
    for s in (-1, 1):  # goals to be pushed through: posts and a net that hangs over the edge
        x, half, high = s * (RINK_X + 0.2), 7.2, 5.2
        m.tube([(x, -half, -0.2), (x, -half, high - 0.6), (x, -half + 0.6, high), (x, half - 0.6, high), (x, half, high - 0.6), (x, half, -0.2)], 0.24, "xp_gum_red", n=12)
        for y in (-half, half):
            c.lathe([(0.3, -0.1), (0.3, high)], "xp_snow", n=8, matrix=T((x, y, 0)))
        c.box((x, 0, high), (0.45, 2 * half, 0.45), "xp_snow")

        def net(k):  # out and down behind the goal
            return x + s * (0.2 + 6.0 * k ** 0.7), high - 8.5 * k ** 1.7

        for i in range(21):
            y = -half + 2 * half * i / 20
            m.tube([(net(k / 10)[0], y, net(k / 10)[1]) for k in range(11)], 0.045, "xp_icing", n=4)
        for k in range(1, 15):
            nx, nz = net(k / 14)
            m.tube([(nx, -half, nz), (nx, half, nz)], 0.045, "xp_icing", n=4)
    export("xpRink", m, c)


def rink_lights():
    """Four poles on the corners with strings of lights across the ice"""
    m, c = Mesh(), Mesh()
    poles = [(sx * 39.0, sy * 20.0) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    high = 13.0
    for x, y in poles:
        m.tube([(x, y, -1.5 + (high + 1.5) * k / 14) for k in range(15)], 0.4, "xp_stripes", n=14, around=2.6)
        m.ball((x, y, high + 0.5), 0.8, "xp_gold", n=16)
        c.lathe([(0.45, -1.5), (0.4, high)], "xp_snow", n=8, matrix=T((x, y, 0)))
    for i, (a, b) in enumerate(((0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3))):
        (x0, y0), (x1, y1) = poles[a], poles[b]
        count = int(hypot(x1 - x0, y1 - y0) / 2.6)
        points = [(x0 + (x1 - x0) * k / count, y0 + (y1 - y0) * k / count, high - 3.2 * (1 - (2 * k / count - 1) ** 2) * (0.6 if i > 3 else 1)) for k in range(count + 1)]
        m.tube(points, 0.05, "xp_dark", n=5)
        for k, (x, y, z) in enumerate(points[1:-1]):
            m.ball((x, y, z - 0.28), 0.27, LIGHTS[(k + i) % 4], n=10, scale=(1, 1, 1.25))
    export("xpRinkLights", m, c)


def scoreboard():
    m = Mesh()
    w, h = 3.6, 2.4
    for k in range(4):
        face = [(w, -w, -h), (w, w, -h), (w, w, h), (w, -w, h)]
        inner = [(w - 0.4, y * 0.9, z * 0.9) for _, y, z in face]
        m.add(face + inner, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], "xp_score",
              matrix=R(pi / 2 * k, 4, "Z"), uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]] + [[(0.5, 0.02)] * 4] * 5)
    for z in (-h - 0.2, h + 0.2):
        m.box((0, 0, z), (2 * w + 0.7, 2 * w + 0.7, 0.5), "xp_red")
    m.box((0, 0, h + 0.55), (2 * w + 0.5, 2 * w + 0.5, 0.25), "xp_snow")
    for x in (-w, w):
        for y in (-w, w):
            m.tube([(x, y, h + 0.4), (x * 0.2, y * 0.2, h + 5)], 0.1, "xp_gold", n=8)
    export("xpScoreboard", m)


def puck():
    m, c = Mesh(), Mesh()
    m.lathe([(2.5, -0.05), (2.6, 0.1), (2.6, 1.4), (2.45, 1.55)], "xp_dark", n=40)
    m.lathe([(2.63, 0.55), (2.63, 0.95)], "xp_red", n=40)
    m.lathe([(1.7, 1.5), (1.7, 1.58)], "xp_mint", n=32, disc=1.7)
    c.lathe([(2.6, -0.05), (2.6, 1.55)], "xp_planks", n=20)
    export("xpPuck", m, c)


# ---------------------------------------------------------------- yule log

def log_outline(half, bend, deep, n=40):
    """Rounded top you drive on (z = -bend * y * y) and a round belly below it"""
    top = [(half - 2 * half * i / (n // 2)) for i in range(n // 2 + 1)]
    low = -bend * half * half
    points = [(y, -bend * y * y) for y in top]
    count = n - len(points)
    points += [(-half * cos(pi * i / (count + 1)) * (1 + 0.12 * sin(pi * i / (count + 1))), low - (deep + low) * sin(pi * i / (count + 1))) for i in range(1, count + 1)]
    return points


def log_part(m, c, matrix, start, end, half, bend, deep):
    """A log along x, with a slice of swirly cake on the ends that stick out"""
    outline = log_outline(half, bend, deep)
    steps = int((end - start) / 4)
    xs = [start + (end - start) * i / steps for i in range(steps + 1)]
    m.loft([[(x, y, z) for y, z in outline] for x in xs], "xp_bark", around=18, repeat=5, matrix=matrix)
    c.loft([[(x, y, z) for y, z in outline] for x in (start, end)], "xp_bark", matrix=matrix)
    middle = -deep / 2
    for x, side in ((start, -1), (end, 1)):
        slice_ = [(y * 0.93, middle + (z - middle) * 0.93) for y, z in outline]
        n = len(slice_)
        rings = [(x + side * d, y, z) for d in (-0.2, 0.12) for y, z in slice_]
        faces = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        flat = [(0.5 + y / (2 * half), 0.5 + (z - middle) / deep) for y, z in slice_]
        m.add(rings, faces, "xp_swirl", matrix=matrix, uvs=[flat, flat] + [[(0.5, 0.5)] * 4] * n)


def yule_log():
    m, c = Mesh(), Mesh()
    log_part(m, c, Matrix(), -48, 48, 13.0, 0.014, 17.0)
    log_part(m, c, T((-16, 0, 0)) @ R(pi / 2, 4, "Z"), 0, 36, 9.0, 0.02, 12.0)
    log_part(m, c, T((20, 0, 0)) @ R(-pi / 2, 4, "Z"), 0, 36, 9.0, 0.02, 12.0)
    export("xpYuleLog", m, c)


def mushroom():
    m, c = Mesh(), Mesh()
    m.lathe([(1.1, -0.6), (0.85, 0.5), (0.75, 2.2), (0.9, 2.9)], "xp_icing", n=24)
    m.lathe([(0.9, 2.75), (2.3, 2.45), (2.55, 2.75), (2.3, 3.6), (1.5, 4.3), (0.6, 4.65), (0.05, 4.7)], ["xp_cream"] + ["xp_gum_red"] * 7, n=32)
    for r, z, count in ((2.38, 3.35, 7), (1.45, 4.33, 4), (0.05, 4.7, 1)):
        for i, a, (x, y) in around(count, r, z):
            m.ball((x, y, z), 0.34, "xp_icing", n=12, scale=(1, 1, 0.6))
    c.lathe([(1.0, -0.6), (0.85, 2.6)], "xp_planks", n=10)
    c.lathe([(2.4, 2.45), (2.3, 3.6), (0.6, 4.65)], "xp_planks", n=12)
    export("xpMushroom", m, c)


def holly():
    """Leaves to drive over, berries to bump into"""
    m, c = Mesh(), Mesh()
    for k in range(3):
        turn = R(2 * pi * k / 3, 4, "Z")
        edge = []
        for i in range(17):
            t = i / 16
            edge.append((1.0 + 6.5 * t, sin(pi * t) ** 0.7 * (1.9 if i % 4 == 0 else 1.25) + 0.02))
        outline = edge + [(x, -y) for x, y in edge[::-1]]
        m.loft([[(x, y, z) for x, y in outline] for z in (-0.4, 0.05)], "xp_green", matrix=turn)
        m.tube([(1.0, 0, 0.04), (7.2, 0, 0.04)], [0.12, 0.03], "xp_pine", n=6, matrix=turn)
        for mesh, n in ((m, 24), (c, 12)):
            mesh.ball((1.35, 0, 1.0), 1.2, "xp_gum_red" if mesh is m else "xp_planks", n=n, matrix=turn @ R(pi / 3, 4, "Z"))
    export("xpHolly", m, c)


# ---------------------------------------------------------------- north pole

def floe(name, radius, bumps):
    """Drifting ice with snow on top. Its edge wobbles between 95 and 100% of the radius"""
    m, c = Mesh(), Mesh()
    n = 72

    def ring(scale, z, jag=0.0):
        points = []
        for i in range(n):
            a = 2 * pi * i / n
            r = radius * scale * (0.975 + 0.017 * cos(a * bumps) + 0.008 * cos(a * (bumps * 2 + 1)))
            r *= 1 + jag * cos(a * (bumps + 4) + z)
            points.append((cos(a) * r, sin(a) * r, z))
        return points

    side = [ring(0.12, -radius * 0.62, 0.3), ring(0.42, -radius * 0.42, 0.2), ring(0.70, -radius * 0.24, 0.12), ring(0.90, -2.0, 0.05), ring(1.0, -0.9), ring(1.0, -0.35)]
    m.loft(side, "xp_glacier", uv=5)
    m.loft([ring(1.0, -0.45), ring(1.004, -0.3), ring(0.994, 0)], "xp_snow", uv=7)
    c.loft([ring(0.9, -2.0), ring(1.0, -0.9), ring(1.0, -0.1), ring(0.994, 0)], "xp_snow")
    for i, a, (x, y) in around(bumps * 3, radius * 0.96, 0.3):  # icicles
        m.tube([(x, y, -0.7), (x, y, -1.8 - 1.3 * abs(sin(i * 2.3)))], [0.35, 0.02], "xp_glacier", n=6)
    export(name, m, c)


def penguin():
    """Faces +x"""
    m, c = Mesh(), Mesh()
    m.ball((0, 0, 1.7), 1.7, "xp_dark", n=28, scale=(0.72, 0.78, 1))
    m.ball((0.28, 0, 1.55), 1.45, "xp_icing", n=24, scale=(0.72, 0.68, 0.95))
    m.ball((0.05, 0, 3.55), 0.95, "xp_dark", n=24)
    for s in (-1, 1):
        m.ball((0.42, s * 0.32, 3.6), 0.6, "xp_icing", n=16, scale=(0.9, 0.8, 1))
        m.ball((0.93, s * 0.3, 3.78), 0.11, "xp_dark", n=8)
        m.ball((0.45, s * 0.55, 0.1), 0.45, "xp_carrot", n=12, scale=(1.4, 0.9, 0.35))
        m.ball((0, 0, 0), 1.0, "xp_dark", n=14, scale=(0.4, 0.18, 1.1), matrix=T((0, s * 1.42, 1.85)) @ R(s * 0.35, 4, "X"))
    m.tube([(0.8, 0, 3.5), (1.45, 0, 3.4)], [0.24, 0.03], "xp_carrot", n=10)
    m.tube([(cos(t) * 0.86, sin(t) * 0.86, 2.88) for t in (2 * pi * i / 24 for i in range(25))], 0.24, "xp_green", n=10)
    m.box((0.98, 0.35, 2.35), (0.16, 0.4, 1.0), "xp_green")
    m.tube([(cos(t) * 0.78, sin(t) * 0.78, 4.12) for t in (2 * pi * i / 24 for i in range(25))], 0.2, "xp_icing", n=10)
    m.tube([(0, 0, 4.1), (0, 0, 4.7), (-0.25, 0.1, 5.2), (-0.7, 0.2, 5.4), (-1.05, 0.25, 5.1)], [0.78, 0.55, 0.36, 0.22, 0.1], "xp_red", n=16)
    m.ball((-1.1, 0.26, 5.0), 0.24, "xp_icing", n=12)
    c.lathe([(1.0, -0.1), (1.3, 1.6), (0.9, 3.0), (0.9, 4.3)], "xp_snow", n=12)
    export("xpPenguin", m, c)


def igloo():
    """Its entrance faces +x"""
    m, c = Mesh(), Mesh()
    radius = 4.6
    m.ball((0, 0, 0), radius - 0.12, "xp_glacier", n=32)
    rows = 6
    for row in range(rows):
        t0, t1 = pi / 2 * row / (rows + 0.6), pi / 2 * (row + 1) / (rows + 0.6)
        count = max(5, int(20 * cos((t0 + t1) / 2)))
        for i in range(count):
            a0 = 2 * pi * (i + 0.04 + 0.5 * (row % 2)) / count
            a1 = 2 * pi * (i + 0.96 + 0.5 * (row % 2)) / count
            t = (t0 + 0.02, t1 - 0.02)
            if row < 3 and cos((a0 + a1) / 2) > 0.88:
                continue  # room for the entrance
            shell = [[(cos(a) * cos(b) * r, sin(a) * cos(b) * r, sin(b) * r) for a, b in ((a0, t[0]), ((a0 + a1) / 2, t[0]), (a1, t[0]), (a1, t[1]), ((a0 + a1) / 2, t[1]), (a0, t[1]))] for r in (radius - 0.3, radius)]
            m.loft(shell, "xp_snow", uv=3)
    m.ball((0, 0, radius - 0.1), 0.9, "xp_snow", n=16, scale=(1, 1, 0.3))
    for k in range(3):  # entrance
        x = 3.7 + k * 0.85
        for i in range(7):
            a0, a1 = pi * (i + 0.04) / 7, pi * (i + 0.96) / 7
            m.loft([[(x + d, cos(a) * r, sin(a) * r * 1.1) for a, r in ((a0, 1.45), (a0, 1.95), (a1, 1.95), (a1, 1.45))] for d in (0, 0.8)], "xp_snow", uv=3)
    m.lathe([(1.45, 0), (1.45, 0.1)], "xp_glow_warm", n=24, matrix=T((4.4, 0, 0)) @ R(pi / 2, 4, "Y"))
    m.tube([(6.35, cos(t) * 2.0, sin(t) * 2.2) for t in (pi * i / 16 for i in range(17))], 0.2, "xp_pine", n=8)
    for i in range(8):
        t = pi * (i + 0.5) / 8
        m.ball((6.55, cos(t) * 2.0, sin(t) * 2.2), 0.15, LIGHTS[i % 4], n=8)
    c.lathe([(radius, -0.2), (radius * 0.94, 1.6), (radius * 0.7, 3.3), (0.3, radius)], "xp_snow", n=16)
    c.box((5.0, 0, 0.9), (3.0, 3.6, 2.2), "xp_snow")
    export("xpIgloo", m, c)


def north_pole():
    m, c = Mesh(), Mesh()
    m.lathe([(3.0, -0.1), (2.7, 0.35), (1.7, 0.8)], "xp_snow", n=28)
    m.tube([(0, 0, 0.3 + 13 * k / 24) for k in range(25)], 0.95, "xp_stripes", n=24, around=6)
    m.lathe([(1.15, 0.5), (1.15, 1.0)], "xp_gold", n=24)
    m.lathe([(1.1, 13.0), (1.3, 13.3), (1.0, 13.6)], "xp_gold", n=24)
    m.ball((0, 0, 15.1), 1.7, "xp_gold", n=28)
    for side in (0, pi):  # sign on both sides
        turn = R(side, 4, "Z")
        face = [(1.25, -3.6, 5.0), (1.25, 3.6, 5.0), (1.25, 3.6, 6.8), (1.25, -3.6, 6.8)]
        back = [(1.0, y, z) for _, y, z in face]
        m.add(face + back, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], "xp_sign",
              matrix=turn, uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]] + [[(0.5, 0.02)] * 4] * 5)
        m.box((1.1, 0, 6.95), (0.5, 7.5, 0.3), "xp_snow", matrix=turn)
    c.lathe([(2.6, -0.1), (1.6, 0.8), (1.0, 1.4), (1.0, 13.5)], "xp_snow", n=14)
    export("xpNorthPole", m, c)


def crystals():
    m, c = Mesh(), Mesh()
    for i, (x, y, lean, turn, high, r) in enumerate(((0, 0, 0.05, 0, 5.4, 0.95), (1.1, 0.4, 0.45, 0.3, 3.8, 0.65), (-0.9, 0.8, 0.45, 2.4, 3.4, 0.62), (-0.4, -1.1, 0.5, 4.4, 4.0, 0.6), (0.9, -0.9, 0.7, 5.5, 2.4, 0.45))):
        at = T((x, y, -0.3)) @ R(turn, 4, "Z") @ R(lean, 4, "Y")
        m.lathe([(r * 0.8, 0), (r, high * 0.7), (0.03, high)], "xp_crystal", n=6, matrix=at)
    m.lathe([(2.4, -0.1), (1.9, 0.3), (0.4, 0.6)], "xp_snow", n=20)
    c.lathe([(1.8, -0.1), (1.6, 1.8), (0.5, 5.0)], "xp_snow", n=10)
    export("xpCrystals", m, c)


# ---------------------------------------------------------------- spiral tree

TURNS, WIDTH, PITCH, CLIMB, FOOT = 2.4, 8.5, 10.6, 9.0, 42.0  # the same numbers are in build_arenas.py
TOP_R, TOP_Z = FOOT - PITCH * TURNS - WIDTH / 2, CLIMB * TURNS


def spiral_tree():
    """A terraced fir. The road winds up once per 9 m, a bank of fir joins every turn to the next"""
    m, c = Mesh(), Mesh()

    def at(t, r, z):
        a = 2 * pi * t
        return cos(a) * r, sin(a) * r, z

    def edges(t):
        middle = FOOT - PITCH * t
        return middle + WIDTH / 2, middle - WIDTH / 2, CLIMB * t

    for mesh, per_turn in ((m, 120), (c, 72)):
        n = int(TURNS * per_turn)
        ts = [TURNS * i / n for i in range(n + 1)]
        road, bank, curtain = [], [], []
        for t in ts:
            out, inn, z = edges(t)
            road.append([at(t, out, z), at(t, inn, z), at(t, inn, z - 1.2), at(t, out - 0.3, z - 1.2)])
            if t <= 1.001:  # closes the space below the first turn
                curtain.append([at(t, out - 0.6, z - 1.1), at(t, out - 1.6, z - 1.1), at(t, out - 2.6, -2.5), at(t, out - 1.2, -2.5)])
            if t < TURNS - 1e-6:
                up_r, up_z = (edges(t + 1)[0], z + CLIMB) if t + 1 <= TURNS else (TOP_R, TOP_Z)
                bank.append([at(t, inn + 0.05, z), at(t, up_r - 0.02, up_z - 0.01), at(t, up_r - 0.6, up_z - 1.1), at(t, inn - 0.6, z - 1.2)])
        mesh.loft(road, ["xp_snow", "xp_pine", "xp_pine", "xp_pine"], uv=6)
        mesh.loft(bank, "xp_pine", uv=4)
        mesh.loft(curtain, "xp_pine", uv=4)
        mesh.lathe([(TOP_R - 1, TOP_Z - 1.4), (TOP_R + 0.02, TOP_Z - 0.3), (TOP_R + 0.02, TOP_Z)], ["xp_pine", "xp_pine", "xp_pine", "xp_snow"], n=per_turn, uv=6)
    # branches with snow on them hang over every outer edge
    count = 0
    t = 0.0
    while t < TURNS:
        out, inn, z = edges(t)
        size = 1.5 / (2 * pi * out)
        turn = R(2 * pi * t, 4, "Z")
        for mat, low, reach, lift in (("xp_pine", -2.6, 1.5, 0.0), ("xp_snow", -1.15, 0.85, 0.05)):
            w = 1.35
            verts = [(out - 0.35, -w, z - 0.03 + lift - 0.02), (out - 0.35, w, z - 0.03 + lift - 0.02), (out + reach, 0, z + low + lift), (out - 0.6, 0, z - 1.4)]
            m.add(verts, [(0, 1, 2), (0, 2, 3), (1, 3, 2), (0, 3, 1)], mat, matrix=turn)
        if count % 3 == 0:
            m.ball((out + 1.45, 0, z - 2.75), 0.28, LIGHTS[(count // 3) % 4], n=8, matrix=turn)
        if count % 10 == 5:
            m.ball((out + 1.2, 0, z - 3.6), 0.95, ("xp_gum_red", "xp_gold", "xp_blue")[(count // 10) % 3], n=18, matrix=turn)
            m.lathe([(0.25, z - 2.75), (0.2, z - 2.4)], "xp_gold", n=10, matrix=turn @ T((out + 1.2, 0, 0)))
        t += size * 1.55
        count += 1
    # rows of branches lie on the banks and the wall below the first turn, like shingles
    def shingle(t, r0, z0, r1, z1, mat, w):
        """From (r0, z0) down to a point at (r1, z1), 12 cm off the bank"""
        turn = R(2 * pi * t, 4, "Z")
        d = Vector((r1 - r0, 0, z1 - z0)).normalized()
        off = Vector((-d.z, 0, d.x)) * 0.12
        a, b, tip = Vector((r0, -w, z0)), Vector((r0, w, z0)), Vector((r1, 0, z1))
        m.add([a, b, tip + off, Vector((r0, 0, z0)) + off * 1.6], [(0, 1, 2), (0, 3, 1), (1, 3, 2), (0, 2, 3)], mat, matrix=turn)

    t, k = 0.0, 0
    while t < TURNS - 0.06:
        out, inn, z = edges(t)
        up_r, up_z = (edges(t + 1)[0], z + CLIMB) if t + 1 <= TURNS else (TOP_R, TOP_Z)
        rows = 4
        for row in range(rows):
            shift = (row % 2) * 0.55 / inn / 2
            hi, lo = 1 - row / rows * 0.95, max(0.02, 1 - (row + 1.35) / rows * 0.95)
            shingle(t + shift, inn + (up_r - inn) * hi, z + (up_z - z) * hi, inn + (up_r - inn) * lo, z + (up_z - z) * lo, "xp_pine", 1.15)
        if t < 1:
            for row in range(int((z + 1.4) / 2.4) + 1):
                top = z - 1.2 - row * 2.4
                shingle(t, out - 0.55 - row * 0.1, top, out - 0.5 - row * 0.1, top - 3.0, "xp_pine", 1.25)
        t += 1.9 / (2 * pi * inn)
        k += 1
    # what is under it: more fir, and the trunk
    for r0, z0, r1, z1 in ((36.0, -1.0, 20, -9), (27, -6, 12, -15)):
        m.lathe([(r1, z1), (r0, z0 - 1.5), (r0 - 1, z0)], "xp_pine", n=96, uv=4, wave=lambda k, a, r, z: (r * (1 + 0.04 * cos(a * 24)), z - 0.8 * (k == 1) * (1 + cos(a * 24))))
    m.lathe([(5.5, -26), (4.6, -13)], "xp_wood", n=24, uv=5)
    export("xpSpiralTree", m, c)


BUILDS = {
    "xpWaferBridgeShort": lambda: bridge("xpWaferBridgeShort", 13.6, 1.2, "xp_wafer", "xp_stripes"),
    "xpWaferBridgeLong": lambda: bridge("xpWaferBridgeLong", 23.6, 1.8, "xp_wafer", "xp_stripes"),
    "xpToyBridge": lambda: bridge("xpToyBridge", 25.6, 1.6, "xp_planks", "xp_red"),
    "xpIceBridge": lambda: bridge("xpIceBridge", 12.0, 0.8, "xp_ice", "xp_snow"),
    "xpIceBridgeShort": lambda: bridge("xpIceBridgeShort", 7.0, 0.45, "xp_ice", "xp_snow"),
    "xpCookie": lambda: cookie("xpCookie", DISC, 18, 2.6),
    "xpCookieBig": lambda: cookie("xpCookieBig", BIG, 32, 3.6),
    "xpGiftRed": lambda: gift("xpGiftRed", "xp_wrap_red"),
    "xpGiftGreen": lambda: gift("xpGiftGreen", "xp_wrap_green"),
    "xpBauble": lambda: bauble("xpBauble", "xp_gum_red"),
    "xpBaubleGreen": lambda: bauble("xpBaubleGreen", "xp_green"),
    "xpBaubleBlue": lambda: bauble("xpBaubleBlue", "xp_blue"),
    "xpFloeBig": lambda: floe("xpFloeBig", 19.0, 7),
    "xpFloe": lambda: floe("xpFloe", 13.0, 5),
    "xpFloeSmall": lambda: floe("xpFloeSmall", 8.6, 4),
}
for build in (peppermint, gingerbread_house, cane_arch, gumdrops, lollipop, gingerbread_man,
              globe_floor, globe_glass, snowflakes, big_tree, small_tree, snowman, cabin, lamp_post,
              wagon, coupler, locomotive, smoke, track, bow, nutcracker, blocks, ramp,
              rink, rink_lights, scoreboard, puck, yule_log, mushroom, holly,
              penguin, igloo, north_pole, crystals, spiral_tree):
    BUILDS[build.__name__] = build

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
wanted = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(BUILDS)
for name in wanted:
    BUILDS[name]()
