"""Mesh helpers for build_models.py, runs inside Blender. The same helpers as in tools/gravityPack."""
import re
from math import cos, pi, radians, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = Path(__file__).resolve().parents[2] / "Client/art/HalloweenPackAssets"
T, R = Matrix.Translation, Matrix.Rotation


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
        bmesh.ops.dissolve_degenerate(self.bm, dist=0.0005, edges=self.bm.edges[:])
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


NEAR, FAR = 120, 12  # pixels on screen from which the game draws the detailed and the simple model; smaller still: nothing


def export(name, visual, collision=None, sharp=radians(38), far=None):
    """far: a simpler Mesh for when it is small on screen. The game then picks name_L120 or name_L12 by size, as its own models do"""
    base, start = bpy.data.objects.new("base00", None), bpy.data.objects.new("start01", None)
    for o in (base, start):
        bpy.context.scene.collection.objects.link(o)
    start.parent = base
    # BeamNG reads a number at the end of a mesh name as the size in pixels from which it is drawn: "ramp0" is solid but never drawn
    shape = visual.to_object(f"{name}_L{NEAR}" if far else (name + "_a" if name[-1].isdigit() else name), sharp)
    shape.parent = start
    triangles = [len(shape.data.polygons), 0]
    if far:
        simple = far.to_object(f"{name}_L{FAR}", sharp)
        simple.parent = start
    if collision:
        col = collision.to_object("Colmesh-1")
        col.parent = start
        triangles[1] = len(col.data.polygons)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.wm.collada_export(filepath=str(OUT / f"{name}.dae"), selected=True, triangulate=True, use_texture_copies=False)
    path = OUT / f"{name}.dae"  # a tenth of a millimeter is precise enough, and makes the download smaller
    path.write_text(re.sub(r"-?\d+\.\d{5,}(?:e-?\d+)?|-?\d+(?:\.\d+)?e-\d+", lambda v: f"{float(v[0]):.4f}".rstrip("0").rstrip("."), path.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print(f"MODEL {name}: {triangles[0]} triangles{f' ({len(simple.data.polygons)} far away)' if far else ''}, {triangles[1]} collision triangles")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def around(count, radius, start=0.0):
    for i in range(count):
        a = start + 2 * pi * i / count
        yield i, a, (cos(a) * radius, sin(a) * radius)
