"""Makes the moving parts of the test arena MoverTestbed: Client/vehicles/sumo_testbed_slide, _turntable, _hammer and _seesaw.

Run from the repo root: python tools/movertestbed/build_parts.py
Uses write() of tools/carousel/build_parts.py, so they hang on four fixed anchors like sumo_arm and sumo_lift.
Every shape is closed (unlike block(), they also have a bottom), its triangles counterclockwise seen from outside, and the
nodes where cars touch it are at most 2.5 m apart. The sizes are read by tools/movertestbed/build_arena.py.
"""
import sys
from math import cos, pi, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "carousel"))
import build_parts as parts  # noqa: E402

parts.COLORS.update({
    "sumo_testbed_green": (0.08, 0.62, 0.18), "sumo_testbed_green_dark": (0.02, 0.16, 0.05),
    "sumo_testbed_purple": (0.45, 0.12, 0.70), "sumo_testbed_white": (0.85, 0.85, 0.88),
    "sumo_testbed_red": (0.80, 0.06, 0.04), "sumo_testbed_steel": (0.30, 0.32, 0.35),
    "sumo_testbed_yellow": (0.95, 0.75, 0.05), "sumo_testbed_dark": (0.04, 0.04, 0.05),
})

SLIDE_SIZE, SLIDE_DEEP = (9.3, 9.3), 2.0  # m: fits a 10 m gap of the floor with 0.35 m on both sides
TURNTABLE_RADIUS, TURNTABLE_DEEP, TURNTABLE_SIDES = 4.65, 1.5, 12  # its corners turn 0.35 m from the edge of a 10 x 10 m hole
SEESAW_SIZE, SEESAW_DEEP = (6.0, 14.0), 1.0  # x along its axis, y the long way, origin in the middle of its top
HAMMER_LENGTH = 8.0  # m from the axis down to the bottom of the head
HEAD_SIZE = (3.0, 1.2, 1.4)  # x along the axis, y the way it swings, z
ROD_HALF, ROD_TOP = 0.25, 0.25  # half its thickness, and how far it sticks out above the axis


def outwards(ids, nodes, inside):
    """ids in the order that is counterclockwise seen from outside, for a convex shape around the point inside"""
    a, b, c = (nodes[k] for k in ids[:3])
    u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return list(ids) if sum(n[k] * (a[k] - inside[k]) for k in range(3)) > 0 else list(reversed(ids))


def add_quad(ids, nodes, inside, triangles):
    ids = outwards(ids, nodes, inside)
    triangles += [[ids[0], ids[1], ids[2]], [ids[0], ids[2], ids[3]]]


def slab(model, title, size, deep, top, side, edge, cell=2.4):
    """A closed block with the middle of its top at the origin. Cars stand on its top grid, nobody touches its bottom"""
    hx, hy = size[0] / 2, size[1] / 2
    nx, ny = max(1, int(-(-size[0] // cell))), max(1, int(-(-size[1] // cell)))  # rounded up: never more than cell apart
    ax, ay = [-hx + 2 * hx * i / nx for i in range(nx + 1)], [-hy + 2 * hy * j / ny for j in range(ny + 1)]
    nodes, triangles, inside = {}, [], (0, 0, -deep / 2)
    for i in range(nx + 1):
        for j in range(ny + 1):
            nodes[f"t{i}_{j}"] = (ax[i], ay[j], 0)
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    for i, j in rim:
        nodes[f"b{i}_{j}"] = (ax[i], ay[j], -deep)
    nodes["bottom"] = (0, 0, -deep)
    for i in range(nx):
        for j in range(ny):
            add_quad([f"t{i}_{j}", f"t{i + 1}_{j}", f"t{i + 1}_{j + 1}", f"t{i}_{j + 1}"], nodes, inside, triangles)
    for k, (i, j) in enumerate(rim):
        u, v = rim[(k + 1) % len(rim)]
        add_quad([f"b{i}_{j}", f"b{u}_{v}", f"t{u}_{v}", f"t{i}_{j}"], nodes, inside, triangles)
        triangles.append(outwards(["bottom", f"b{i}_{j}", f"b{u}_{v}"], nodes, inside))
    corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    inner = [(x * (hx - 0.45) / hx, y * (hy - 0.45) / hy) for x, y in corners]
    band = min(0.35, deep / 2)
    faces = [(top, [(*p, 0) for p in inner]), (side, [(*p, -deep) for p in reversed(corners)])]
    for k in range(4):
        a, b, p, q = corners[k], corners[(k + 1) % 4], inner[(k + 1) % 4], inner[k]
        faces.append((edge, [(*a, 0), (*b, 0), (*p, 0), (*q, 0)]))
        faces.append((edge, [(*a, -band), (*b, -band), (*b, 0), (*a, 0)]))
        faces.append((side, [(*a, -deep), (*b, -deep), (*b, -band), (*a, -band)]))
    parts.write(model, title, nodes, triangles, max(hx, hy) + 4.3, -deep - 5, 9, "asphalt", 0.9, faces)


def slide():
    slab("sumo_testbed_slide", "Sumo testbed slide", SLIDE_SIZE, SLIDE_DEEP, "sumo_testbed_green", "sumo_testbed_green_dark", "sumo_testbed_white")


def seesaw():
    slab("sumo_testbed_seesaw", "Sumo testbed seesaw", SEESAW_SIZE, SEESAW_DEEP, "sumo_testbed_yellow", "sumo_testbed_dark", "sumo_testbed_dark", cell=2.0)


def turntable():
    """A round platform (a 12-gon) with its top at z = 0, in coloured slices so you can see it turn"""
    r, n, deep = TURNTABLE_RADIUS, TURNTABLE_SIDES, TURNTABLE_DEEP
    ring = lambda radius, z: [(radius * cos(2 * pi * k / n), radius * sin(2 * pi * k / n), z) for k in range(n)]
    nodes, triangles, inside = {"c": (0, 0, 0), "bottom": (0, 0, -deep)}, [], (0, 0, -deep / 2)
    for name, points in (("i", ring(r / 2, 0)), ("o", ring(r, 0)), ("b", ring(r, -deep))):
        for k, p in enumerate(points):
            nodes[f"{name}{k}"] = p
    faces = []
    for k in range(n):
        m = (k + 1) % n
        triangles.append(outwards(["c", f"i{k}", f"i{m}"], nodes, inside))
        add_quad([f"i{k}", f"o{k}", f"o{m}", f"i{m}"], nodes, inside, triangles)
        add_quad([f"o{k}", f"b{k}", f"b{m}", f"o{m}"], nodes, inside, triangles)
        triangles.append(outwards(["bottom", f"b{k}", f"b{m}"], nodes, inside))
        slice_color = "sumo_testbed_purple" if k % 2 else "sumo_testbed_white"
        faces.append((slice_color, [nodes[i] for i in outwards(["c", f"o{k}", f"o{m}"], nodes, inside)]))
        faces.append(("sumo_testbed_dark", [nodes[i] for i in outwards([f"o{k}", f"b{k}", f"b{m}", f"o{m}"], nodes, inside)]))
        faces.append(("sumo_testbed_dark", [nodes[i] for i in outwards(["bottom", f"b{k}", f"b{m}"], nodes, inside)]))
    parts.write("sumo_testbed_turntable", "Sumo testbed turntable", nodes, triangles, r + 4.3, -deep - 5, 9, "asphalt", 0.9, faces)


def box(prefix, low, high, cells, nodes, triangles, faces, color):
    """A closed box from corner low to corner high, its surface split into cells[0] x cells[1] x cells[2] pieces"""
    inside = [(low[k] + high[k]) / 2 for k in range(3)]
    at = lambda i, j, k: (low[0] + (high[0] - low[0]) * i / cells[0], low[1] + (high[1] - low[1]) * j / cells[1], low[2] + (high[2] - low[2]) * k / cells[2])
    name = lambda i, j, k: f"{prefix}{i}_{j}_{k}"
    for i in range(cells[0] + 1):
        for j in range(cells[1] + 1):
            for k in range(cells[2] + 1):
                if i in (0, cells[0]) or j in (0, cells[1]) or k in (0, cells[2]):
                    nodes[name(i, j, k)] = at(i, j, k)
    for axis in range(3):  # the two sides across this axis
        u, v = [a for a in range(3) if a != axis]
        for side in (0, cells[axis]):
            for a in range(cells[u]):
                for b in range(cells[v]):
                    quad = []
                    for da, db in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        index = [0, 0, 0]
                        index[axis], index[u], index[v] = side, a + da, b + db
                        quad.append(name(*index))
                    add_quad(quad, nodes, inside, triangles)
        corners = []
        for side in (low[axis], high[axis]):
            quad = []
            for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0, 0, 0]
                point[axis], point[u], point[v] = side, (low[u], high[u])[p], (low[v], high[v])[q]
                quad.append(tuple(point))
            corners.append(quad)
        for quad in corners:
            points = {str(i): p for i, p in enumerate(quad)}
            faces.append((color, [points[i] for i in outwards(list(points), points, inside)]))


def hammer():
    """Hangs down from its axis (the model's x axis at the origin) and swings along y: a rod with a head at the bottom"""
    nodes, triangles, faces = {}, [], []
    hx, hy, hz = HEAD_SIZE[0] / 2, HEAD_SIZE[1] / 2, HEAD_SIZE[2]
    box("h", (-hx, -hy, -HAMMER_LENGTH), (hx, hy, -HAMMER_LENGTH + hz), (2, 1, 1), nodes, triangles, faces, "sumo_testbed_red")
    box("r", (-ROD_HALF, -ROD_HALF, -HAMMER_LENGTH + hz), (ROD_HALF, ROD_HALF, ROD_TOP), (1, 1, 3), nodes, triangles, faces, "sumo_testbed_steel")
    parts.write("sumo_testbed_hammer", "Sumo testbed hammer", nodes, triangles, HAMMER_LENGTH + 4, -HAMMER_LENGTH - 6, 8, "metal", 0.3, faces)


if __name__ == "__main__":
    slide()
    turntable()
    hammer()
    seesaw()
