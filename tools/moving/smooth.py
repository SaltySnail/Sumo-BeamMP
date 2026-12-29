"""Makes the joints between the pieces of an arena safe for tyres. Changes only what is solid, never what one sees.

    blender -b --factory-startup --python tools/moving/smooth.py -- <arena> ...

Run it after the generator of an arena, before joins.py. Running it again changes nothing.

BeamNG lets a tyre sink a little into the floor. Where two solid pieces meet, even perfectly level, the wall between them is hidden under
the road, and a tyre that is 5 mm deep hits it from the side: it snags, and at 40 m/s one in two bursts. A lip of 5 to 8 mm does the same.
(Measured in the game with 4 cars, see README.md.) So for every upper edge that lies against, on or under another floor:
- the upper 12 cm of its wall goes, there is nothing left to hit
- if it lies higher than that floor, a slope leads down from it to just below that floor"""
import json
import re
import sys
from collections import defaultdict
from math import ceil
from pathlib import Path

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
CUT = 0.12  # m of a hidden wall that goes: no tyre gets that deep
HIGH = 0.036  # m, what differs more is a step or a kerb and no joint
SUNK = 0.015  # m that a slope ends below the floor
SLOPE = 0.055  # how steep a slope is at most
PIECE = 0.4  # m, an edge is looked at in pieces of this
CENTER = Vector((-106.7, 199.6, 435))  # the arena's middle: small numbers stay precise
PROBES = (0.004, 0.02, 0.04, 0.065)  # m beyond an edge
KEEP = {"Carousel_RampLeft", "Carousel_RampRight", "Carousel_BridgeLeft", "Carousel_BridgeRight"}  # approved as they are
SOLID = re.compile(r'<geometry id="Colmesh[^"]*".*?</geometry>', re.S | re.I)


# ---------------------------------------------------------------- the solid part of a .dae

def read(text):
    """Per solid mesh: [(three points, material)]"""
    out = []
    for g in SOLID.finditer(text):
        block = g[0]
        numbers = [float(q) for q in re.search(r'-positions-array" count="\d+">([^<]*)<', block)[1].split()]
        points = [Vector(numbers[i:i + 3]) for i in range(0, len(numbers), 3)]
        triangles = []
        for t in re.finditer(r'<triangles([^>]*)>(.*?)</triangles>', block, re.S):
            material = re.search(r'material="([^"]*)"', t[1])
            offsets = {q[1]: int(q[2]) for q in re.finditer(r'<input semantic="(\w+)"[^>]*? offset="(\d+)"', t[2])}
            stride = max(offsets.values()) + 1
            index = [int(q) for q in re.search(r"<p>([^<]*)</p>", t[2])[1].split()][offsets["VERTEX"]::stride]
            triangles += [([points[k] for k in index[i:i + 3]], material[1] if material else None) for i in range(0, len(index), 3)]
        assert len(re.findall(r"<(?:polylist|polygons|trifans|tristrips)\b", block)) == 0
        out.append(triangles)
    return out


def write(text, meshes):
    """The same .dae with other solid triangles"""
    meshes = iter(meshes)
    number = lambda q: f"{q + 0.0:.4f}".rstrip("0").rstrip(".").replace("-0", "0") if abs(q) < 5e-5 else f"{q:.4f}".rstrip("0").rstrip(".")  # noqa: E731

    def block(g):
        name = re.search(r'<geometry id="([^"]*)" name="([^"]*)"', g[0])
        places, normals, groups = {}, {}, defaultdict(list)
        for p, material in next(meshes):
            n = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
            k = normals.setdefault(" ".join(f"{q + 0.0:.3f}".rstrip("0").rstrip(".") for q in n), len(normals))
            for q in p:
                groups[material] += [places.setdefault(" ".join(number(c) for c in q), len(places)), k, 0]
        def source(kind, values, axes):
            return (f'        <source id="{name[1]}-{kind}">\n          <float_array id="{name[1]}-{kind}-array" count="{len(values) * len(axes)}">{" ".join(values)}</float_array>\n'
                    f'          <technique_common>\n            <accessor source="#{name[1]}-{kind}-array" count="{len(values)}" stride="{len(axes)}">\n'
                    + "".join(f'              <param name="{a}" type="float"/>\n' for a in axes) + "            </accessor>\n          </technique_common>\n        </source>\n")
        out = f'<geometry id="{name[1]}" name="{name[2]}">\n      <mesh>\n' + source("positions", places, "XYZ") + source("normals", normals, "XYZ") + source("map-0", ["0 0"], "ST")
        out += f'        <vertices id="{name[1]}-vertices">\n          <input semantic="POSITION" source="#{name[1]}-positions"/>\n        </vertices>\n'
        for material, index in groups.items():
            out += f"        <triangles{f' material={chr(34)}{material}{chr(34)}' if material else ''} count=\"{len(index) // 9}\">\n"
            out += f'          <input semantic="VERTEX" source="#{name[1]}-vertices" offset="0"/>\n          <input semantic="NORMAL" source="#{name[1]}-normals" offset="1"/>\n'
            out += f'          <input semantic="TEXCOORD" source="#{name[1]}-map-0" offset="2" set="0"/>\n          <p>{" ".join(map(str, index))}</p>\n        </triangles>\n'
        return out + "      </mesh>\n    </geometry>"
    return SOLID.sub(block, text)


# ---------------------------------------------------------------- geometry

def normal(p):
    return (p[1] - p[0]).cross(p[2] - p[0]).normalized()


def split(polygon, at, way):
    """The parts of a polygon in front of and behind a plane"""
    sides, front, back = [(q - at).dot(way) for q in polygon], [], []
    for i, (q, s) in enumerate(zip(polygon, sides)):
        r, t = polygon[i - 1], sides[i - 1]
        if (s > 1e-5 and t < -1e-5) or (s < -1e-5 and t > 1e-5):
            m = r.lerp(q, t / (t - s))
            front.append(m)
            back.append(m)
        if s >= -1e-5:
            front.append(q)
        if s <= 1e-5:
            back.append(q)
    return front, back


def area(polygon):
    return sum(((polygon[i] - polygon[0]).cross(polygon[i + 1] - polygon[0]).length / 2 for i in range(1, len(polygon) - 1)), 0.0) if len(polygon) > 2 else 0.0


def without(polygons, a, b):
    """Polygons of a wall without the upper CUT m below the edge from a to b"""
    along = (b - a).normalized()
    out = []
    for p in polygons:
        for at, way in ((a, along), (b, -along), (a - Vector((0, 0, CUT)), (Vector((0, 0, 1)) - along * along.z).normalized())):
            p, rest = split(p, at, way)
            if area(rest) > 1e-6:
                out.append(rest)
            if area(p) <= 1e-6:
                break
    return out


def smooth(shapes, keep=(), tell=True):
    """shapes: {name: (meshes from read(), [matrix of every place it stands])}. Changes the meshes. Returns {name: (m of wall cut, m of slope)}"""
    points, faces = [], []
    for meshes, places in shapes.values():
        for m in places:
            for mesh in meshes:
                for p, _ in mesh:
                    faces.append((len(points), len(points) + 1, len(points) + 2))
                    points += [m @ q for q in p]
    tree, down = BVHTree.FromPolygons(points, faces), Vector((0, 0, -1))

    def floor(p, up=HIGH, below=HIGH):
        hit = tree.ray_cast(p + Vector((0, 0, up)), down, up + below)
        return (hit[0].z - p.z, hit[1]) if hit[0] is not None and abs(hit[1].z) > 0.7 else None

    done, new = {}, {}
    for name, (meshes, places) in shapes.items():
        if name in keep:
            continue
        cut = slope = left = 0.0
        new[name] = []
        for mesh in meshes:
            tops = BVHTree.FromPolygons([q for p, _ in mesh for q in p], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(mesh))])
            edges = []  # upper edges of walls with a floor behind them: both ends, the way out, the wall's triangles, the floor's material
            walls = defaultdict(list)
            for i, (p, _) in enumerate(mesh):
                n = normal(p)
                if abs(n.z) < 0.35 and n.length > 0.5:
                    o = Vector((n.x, n.y, 0)).normalized()
                    walls[round(o.x, 2), round(o.y, 2), round(o.dot(p[0]) if abs(n.z) < 1e-3 else 0, 2)].append(i)
                    for k in range(3):
                        a, b, c = p[k], p[(k + 1) % 3], p[(k + 2) % 3]
                        flat = Vector((b.x - a.x, b.y - a.y, 0)).length
                        if flat < 0.01 or abs(b.z - a.z) > flat or c.z > max(a.z, b.z) - 0.01 or c.z > a.z + (b.z - a.z) * (c - a).dot(b - a) / (b - a).length_squared - 0.01:
                            continue
                        hit = tops.ray_cast(a.lerp(b, 0.5) - o * 0.004 + Vector((0, 0, 0.004)), down, 0.008)
                        if hit[0] is not None and abs(hit[1].z) > 0.7:
                            edges.append((a, b, o, i, mesh[hit[2]][1]))
            polygons = {i: [p] for i, (p, _) in enumerate(mesh)}
            ramps = []
            for a, b, o, i, material in edges:
                n = max(1, ceil((b - a).length / PIECE))
                for j in range(n):
                    p, q = a.lerp(b, j / n), a.lerp(b, (j + 1) / n)
                    lies, high, falls, room, at_floor = False, 0.0, 0.0, 1.0, []  # against another floor, how much higher than it, how that floor goes on
                    for m in places:
                        way = (m.to_3x3() @ o).normalized()
                        for t in (0.1, 0.5, 0.9):
                            at = m @ p.lerp(q, t)
                            for d in PROBES:
                                hit = floor(at + way * d)
                                if hit:
                                    lies, z, n_ = True, *hit
                                    fall = (n_.x * way.x + n_.y * way.y) / n_.z  # m that the other floor goes down per m
                                    lip = -(z + fall * d)
                                    if lip > 0.001 or d > PROBES[0]:
                                        if max(lip, 0.001) > high:
                                            high, falls = max(lip, 0.001), fall
                                        for far in (0.6, 0.45, 0.3, 0.2, 0.12, 0.08):  # not beyond the end of the other floor
                                            if floor(at + way * (far + 0.02) - Vector((0, 0, lip + fall * far)), 0.03, 0.03):
                                                break
                                        room = min(room, far)
                                        if m not in at_floor:
                                            at_floor.append(m)
                                    break
                    if not lies:
                        continue
                    cut += (q - p).length
                    for k in {i, *walls[round(o.x, 2), round(o.y, 2), round(o.dot(a), 2)]}:
                        polygons[k] = without(polygons[k], p, q)
                    if high and len(at_floor) < len(places):  # a slope would hang in the air where the model stands somewhere else
                        left += (q - p).length
                    elif high:
                        slope += (q - p).length
                        ramps.append((p, q, o, high, falls, room, material, at_floor))
            corner = defaultdict(list)  # neighbours share the corners of their slopes
            for p, q, o, high, falls, room, *_ in ramps:
                for r in (p, q):
                    corner[tuple(round(c, 3) for c in r)].append((o, high, falls, room))
            extra = []
            for p, q, o, _, _, _, material, stands in ramps:
                ends = []
                for r in (p, q):
                    near = corner[tuple(round(c, 3) for c in r)]
                    way = sum((w for w, *_ in near), Vector()).normalized()
                    if way.dot(o) < 0.5:
                        way = o
                    drop, falls = max((h, f) for _, h, f, _ in near)
                    long = min((drop + SUNK) / SLOPE, *(q[3] for q in near))
                    while long > 0.05:  # the end has to be below the other floor, never beyond its edge
                        end = r + way * (long / way.dot(o)) - Vector((0, 0, drop + SUNK + falls * long))
                        if all(floor(m @ (end + (end - r) * 0.05), 0.05, 0.0) for m in stands):
                            ends.append(end)
                            break
                        long *= 0.7
                if len(ends) < 2:
                    continue
                if normal((p, q, ends[1])).z < 0:
                    p, q, ends = q, p, ends[::-1]
                extra += [([p, q, ends[1]], material), ([p, ends[1], ends[0]], material)]
            out = []
            for i, (_, material) in enumerate(mesh):
                for poly in polygons[i]:
                    out += [([poly[0], poly[k], poly[k + 1]], material) for k in range(1, len(poly) - 1) if area([poly[0], poly[k], poly[k + 1]]) > 1e-6]
            new[name].append(out + extra)
        done[name] = (cut, slope)
        if left and tell:
            print(f"  {name}: {left:.1f} m of its edges lie on a floor in some places only, no slope there")
    for name, meshes in new.items():
        if done[name][0]:
            shapes[name][0][:] = meshes
    return done


def run(arena, look=False):
    """look: changes nothing. Returns the m of hidden wall that tyres can hit"""
    shapes, texts = {}, {}
    for line in (ROOT / "Server/Sumo/Data/arenas" / arena / "obstacles.prefab.json").read_text(encoding="utf-8").splitlines():
        o = json.loads(line) if line.strip() else {}
        if o.get("class") != "TSStatic" or o.get("collisionType") in ("None", "Visible Mesh"):
            continue
        file = ROOT / "Client" / o["shapeName"].lstrip("/")
        if not file.exists():
            continue
        if file not in texts:
            texts[file] = file.read_text(encoding="utf-8")
            shapes[file.stem] = (read(texts[file]), [])
        r, s = o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1]), o.get("scale", [1, 1, 1])
        shapes[file.stem][1].append(Matrix.Translation(Vector(o["position"]) - CENTER) @ Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4() @ Matrix.Diagonal((*s, 1)))
    before = {n: sum(len(m) for m in q[0]) for n, q in shapes.items()}
    done = {n: (0.0, 0.0) for n in shapes}
    for turn in range(1 if look else 4):  # a new slope can end against the wall of a third piece
        more = smooth(shapes, KEEP, tell=turn == 0 and not look)
        done = {n: tuple(p + q for p, q in zip(done[n], more.get(n, (0, 0)))) for n in done}
        if not any(c for c, _ in more.values()):
            break
    if look:
        return sum(c for c, _ in done.values())
    for file, text in texts.items():
        cut, slope = done.get(file.stem, (0, 0))
        if cut:
            file.write_text(write(text, shapes[file.stem][0]), encoding="utf-8", newline="\n")
            print(f"  {file.stem}: {cut:.1f} m of hidden wall gone, {slope:.1f} m of slope, {before[file.stem]} -> {sum(len(m) for m in shapes[file.stem][0])} solid triangles")
    print(f"SMOOTH {arena}: {sum(1 for c, _ in done.values() if c)} of {len(texts)} models changed")


if __name__ == "__main__" and "--" in sys.argv:
    for name in sys.argv[sys.argv.index("--") + 1:]:
        run(name)
