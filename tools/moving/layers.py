"""Keeps what one sees apart. Two surfaces that lie millimeters above each other flicker from far away, the game can't tell which one is
in front. Everything painted on a floor and everything that lies on it goes SPACE above it here, before a model is written.
Only the looks move: what tyres feel is the collision, which stays as it is."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SPACE = 0.018  # m
FLAT = 0.9995  # how parallel two surfaces have to be
DENSE = 0.25  # m2 per place that is looked at
WEIGHTS = [((i + 1 / 3) / n, (j + 1 / 3) / n, n) for n in (1, 3, 6) for i in range(n) for j in range(n - i)]


def places(a, b, c, area):
    n = 1 if area < DENSE else 3 if area < 9 * DENSE else 6
    for u, v, of in WEIGHTS:
        if of == n:
            yield a + (b - a) * u + (c - a) * v
    if n > 1:  # near the corners, where one piece just reaches over another
        for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
            yield p * 0.94 + q * 0.03 + r * 0.03


def pieces(bm):
    """The closed shapes of a mesh: which one every face belongs to, and how large they are"""
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.faces.index_update()
    of, count = [-1] * len(bm.verts), 0
    for v in bm.verts:
        if of[v.index] >= 0:
            continue
        of[v.index], todo = count, [v]
        while todo:
            for e in todo.pop().link_edges:
                for w in e.verts:
                    if of[w.index] < 0:
                        of[w.index] = count
                        todo.append(w)
        count += 1
    area = [0.0] * count
    for f in bm.faces:
        area[of[f.verts[0].index]] += f.calc_area()
    return of, area


def spread(mesh, name=""):
    """Moves pieces of a kit.Mesh that lie closer than SPACE over another material. The smaller one of the two gives way"""
    bm = mesh.bm
    of, area = pieces(bm)
    moved = {}
    for _ in range(10):
        bm.normal_update()
        tree, need = BVHTree.FromBMesh(bm), {}
        for loops in bm.calc_loop_triangles():
            face = loops[0].face
            a, b, c = (q.vert.co for q in loops)
            n = (b - a).cross(c - a)
            size = n.length / 2
            if size < 1e-4:
                continue
            n = n.normalized()
            me = of[loops[0].vert.index]
            for p in places(a, b, c, size):
                hit, j, far = None, None, 2e-5
                for _ in range(4):  # a thin sign: past its own back
                    hit, _, j, more = tree.ray_cast(p - n * far, -n, SPACE - far)
                    if hit is None:
                        break
                    far += more
                    if of[bm.faces[j].verts[0].index] != me and bm.faces[j].normal.dot(n) > 0:
                        break
                    hit, far = None, far + 2e-5
                    if far >= SPACE:
                        break
                for _, _, k, _ in tree.find_nearest_range(p, 1e-4):  # in the very same plane
                    if of[bm.faces[k].verts[0].index] != me and bm.faces[k].material_index != face.material_index and bm.faces[k].normal.dot(n) > FLAT:
                        hit, j, far = p, k, 0.0
                        break
                if hit is None:
                    continue
                other = bm.faces[j]
                it = of[other.verts[0].index]
                if it == me or other.material_index == face.material_index or far > SPACE - 0.001 or other.normal.dot(n) < FLAT:
                    continue
                who, way = (me, n) if area[me] <= area[it] else (it, -n)
                short = SPACE - far
                if short > need.get(who, (0,))[0]:
                    need[who] = short, way.copy()
        if not need:
            break
        for v in bm.verts:
            if of[v.index] in need:
                short, way = need[of[v.index]]
                v.co += way * short
        for who, (short, way) in need.items():
            moved[who] = moved.get(who, Vector()) + way * short
    if moved:
        print(f"LAYERS {name}: {len(moved)} pieces moved, at most {max(m.length for m in moved.values()) * 100:.1f} cm")
