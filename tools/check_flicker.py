"""Finds surfaces that flicker (z-fighting): two materials in the same plane, facing the same way, that you can see.

Run from the repo root:
blender -b --factory-startup --python tools/check_flicker.py -- <arena> [<arena> ...]
Arenas are independent, so run a few at the same time.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
ARENAS = ROOT / "Server/Sumo/Data/arenas"
CLOSE = 0.0121  # meters between two surfaces that still flicker from far away
PARALLEL = 0.9999  # within 0.8 degrees: where a ramp or bridge crosses the ground at an angle is no flicker
ENOUGH = 30  # spots of a pair to look at closely, that is slow
LOD = re.compile(r"_L(\d+)$")
models = {}


def far_away(o, others):
    """A simpler level of detail of a model (name_L12 next to name_L120), which only shows when it is small on screen"""
    size = LOD.search(o.name.split(".")[0])
    return bool(size) and any(o is not p and LOD.search(p.name.split(".")[0]) and int(LOD.search(p.name.split(".")[0])[1]) > int(size[1]) for p in others)


def load(shape):
    """[(corners, material)] of the triangles you see of a .dae"""
    if shape not in models:
        before = set(bpy.data.objects)
        bpy.ops.wm.collada_import(filepath=str(ROOT / "Client" / shape.lstrip("/")))
        bpy.context.view_layer.update()
        new, found = [o for o in bpy.data.objects if o not in before], []
        for o in new:
            if o.type == "MESH" and not o.name.startswith("Colmesh") and not far_away(o, new):
                mesh = o.data
                mesh.calc_loop_triangles()
                points = [o.matrix_world @ v.co for v in mesh.vertices]
                names = [m.name.split(".")[0] if m else "" for m in mesh.materials] or [""]
                found += [([points[i] for i in t.vertices], names[t.material_index]) for t in mesh.loop_triangles]
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        models[shape] = found
    return models[shape]


def inside(p, soup):
    """Is a point within any closed shape? Adds up how much of the view every triangle takes, with its sign"""
    a, b, c = (soup[:, k] - np.array(p) for k in range(3))
    la, lb, lc = (np.linalg.norm(v, axis=1) for v in (a, b, c))
    top = np.einsum("ij,ij->i", a, np.cross(b, c))
    bottom = la * lb * lc + np.einsum("ij,ij->i", a, b) * lc + np.einsum("ij,ij->i", b, c) * la + np.einsum("ij,ij->i", c, a) * lb
    return np.arctan2(top, bottom).sum() / (2 * np.pi) > 0.5


def scan(arena):
    verts, faces, info = [], [], []
    for entry in (json.loads(l) for l in (ARENAS / arena / "obstacles.prefab.json").read_text().splitlines()):
        if entry.get("class") != "TSStatic" or not (ROOT / "Client" / entry["shapeName"].lstrip("/")).exists():
            continue
        r = entry.get("rotationMatrix", (1, 0, 0, 0, 1, 0, 0, 0, 1))  # files saved by the game leave out what is standard
        turn = Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4()
        matrix = Matrix.Translation(Vector(entry["position"]) - Vector((-106.7, 230.6, 435))) @ turn @ Matrix.Diagonal((*entry.get("scale", (1, 1, 1)), 1))
        for corners, material in load(entry["shapeName"]):
            a, b, c = (matrix @ p for p in corners)
            normal = (b - a).cross(c - a)
            if normal.length < 1e-6:
                continue
            faces.append((len(verts), len(verts) + 1, len(verts) + 2))
            verts += [a, b, c]
            info.append((normal.normalized(), normal.length / 2, material, Path(entry["shapeName"]).stem))
    tree = BVHTree.FromPolygons(verts, faces)
    soup = np.array(verts).reshape(-1, 3, 3)
    spots, hidden = defaultdict(lambda: [0, 0.0, None, None]), defaultdict(int)
    for i, (normal, area, material, shape) in enumerate(info):
        a, b, c = verts[3 * i:3 * i + 3]
        weights = ((1 / 3, 1 / 3), (0.6, 0.2), (0.2, 0.6), (0.2, 0.2), (0.45, 0.45), (0.1, 0.45), (0.45, 0.1), (0.8, 0.1), (0.1, 0.8), (0.1, 0.1))
        for u, v in weights:
            p = a * u + b * v + c * (1 - u - v)
            for near, _, j, _ in tree.find_nearest_range(p, CLOSE):
                other = info[j]
                if other[2] == material or (other[2], other[3]) < (material, shape) or normal.dot(other[0]) < PARALLEL:
                    continue
                offset = p - near
                if (offset - normal * offset.dot(normal)).length > 0.0005:  # next to it, not on it
                    continue
                out = tree.ray_cast(p + normal * (CLOSE * 1.5), normal, 60)
                if out[0] and out[1].dot(normal) > 0:  # inside something, out of sight
                    continue
                pair = f"{shape}:{material} / {other[3]}:{other[2]}"
                if spots[pair][0] < ENOUGH and hidden[pair] < 10 * ENOUGH and inside(p + normal * (CLOSE * 1.5), soup):
                    hidden[pair] += 1
                    continue
                if spots[pair][0] == 0 and hidden[pair] >= 10 * ENOUGH:
                    continue
                spot = spots[pair]
                spot[0], spot[1] = spot[0] + 1, spot[1] + area / len(weights)
                spot[2], spot[3] = spot[2] or p.copy(), spot[3] or normal
                break
    spots = {name: spot for name, spot in spots.items() if spot[0]}
    for name, (count, area, p, n) in sorted(spots.items(), key=lambda s: -s[1][1]):
        print(f"FLICKER {arena}: {name}, about {area:.1f} m2 in {count} spots, first at {p.x:.1f}, {p.y:.1f}, {p.z:.2f}, facing {n.x:.1f}, {n.y:.1f}, {n.z:.1f}")
    print(f"RESULT {arena}: {len(spots)} flickering pair(s) in {len(faces)} triangles")


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for name in sys.argv[sys.argv.index("--") + 1:]:
    scan(name)
