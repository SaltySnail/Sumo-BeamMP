"""Builds the space pack models and exports them as .dae for BeamNG.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/spacePack/build_models.py [-- <model or function name> ...]
Without names it builds everything. Names are the keys of BUILDS at the bottom.

Everything you drive on has its origin on the driving surface (z = 0), ships and props point along +x.
Collision meshes keep their materials: those decide the grip.
"""
import random
import sys
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "gravityPack")]
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import meshes  # noqa: E402
from meshes import R, T, around, export  # noqa: E402

meshes.OUT = HERE.parents[1] / "Client/art/SpacePackAssets"
meshes.OUT.mkdir(parents=True, exist_ok=True)

# meters per picture. Windows: 8 rows, so a row every 1.5 m with its windows at 0.75, 2.25, ...
UV = {"sp_windows": 12.0, "sp_deck": 12.0, "sp_deck_light": 14.0, "sp_hazard": 2.4, "sp_hull": 14.0, "sp_hull_gray": 12.0, "sp_hull_dark": 14.0, "sp_tank": 9.0}


class Mesh(meshes.Mesh):
    """Box mapped with the picture size of each material"""

    def add(self, verts, faces, mats, uv=None, matrix=None, uvs=None, disc=None):
        if not uvs and not disc:
            points = [matrix @ Vector(v) for v in verts] if matrix else [Vector(v) for v in verts]
            uvs = []
            for index, f in enumerate(faces):
                size = UV.get(mats if isinstance(mats, str) else mats[index], 4.0)
                n = [0.0, 0.0, 0.0]
                for i in range(len(f)):
                    p, q = points[f[i]], points[f[(i + 1) % len(f)]]
                    n[0] += (p.y - q.y) * (p.z + q.z)
                    n[1] += (p.z - q.z) * (p.x + q.x)
                    n[2] += (p.x - q.x) * (p.y + q.y)
                axis = max(range(3), key=lambda k: abs(n[k]))
                a, b = ((1, 2), (0, 2), (0, 1))[axis]
                uvs.append([(points[i][a] / size, points[i][b] / size) for i in f])
        super().add(verts, faces, mats, matrix=matrix, uvs=uvs, disc=disc)


# ---------------------------------------------------------------- helpers

def both(m, c, method, *args, **kw):
    """The same shape in the visual and the collision mesh"""
    for mesh in (m, c):
        getattr(mesh, method)(*args, **kw)


def inset(outline, d):
    """Moves the sides of a counter clockwise outline inwards (or outwards when negative)"""
    points = []
    for i, (x, y) in enumerate(outline):
        (ax, ay), (bx, by) = outline[i - 1], outline[(i + 1) % len(outline)]
        l0, l1 = hypot(x - ax, y - ay), hypot(bx - x, by - y)
        n0, n1 = (-(y - ay) / l0, (x - ax) / l0), (-(by - y) / l1, (bx - x) / l1)
        k = d / (1 + n0[0] * n1[0] + n0[1] * n1[1])
        points.append((x + (n0[0] + n1[0]) * k, y + (n0[1] + n1[1]) * k))
    return points


def octagon(h, w=None, cut=None):
    """h, w: half sizes along x and y"""
    w = w or h
    k = cut if cut is not None else h * (2 - 2 ** 0.5)
    return [(h, -w + k), (h, w - k), (h - k, w), (-h + k, w), (-h, w - k), (-h, -w + k), (-h + k, -w), (h - k, -w)]


def circle(r, n=48):
    return [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n)) for i in range(n)]


def stack(m, rings, mats, matrix=None):
    """rings: outlines of the same length from the bottom up; mats: bottom, one per band, top"""
    n = len(rings[0])
    faces, names = [tuple(range(n))[::-1]], [mats[0]]
    for r in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
            names.append(mats[r + 1])
    faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    names.append(mats[-1])
    m.add([p for ring in rings for p in ring], faces, names, matrix=matrix)


def level(outline, z, sx=1.0, sy=1.0):
    return [(x * sx, y * sy, z) for x, y in outline]


def platform(m, c, outline, keel, top="sp_deck", edge="sp_hazard", stripe="sp_blue", glow="sp_glow_blue", rows=1, z=0.0, border=1.0):
    """The deck of a ship or station: a slightly rounded edge without a lip, a painted border, white armour, windows and a
    dark keel. keel: (depth below the windows, scale along x, scale along y) from top to bottom"""
    low = -1.5 - 1.5 * rows
    under = [level(outline, z + low - d, sx, sy) for d, sx, sy in keel][::-1]
    rings = under + [level(outline, z + h) for h in (low, -1.5, -1.1, -0.3)] + [level(inset(outline, 0.35), z), level(inset(outline, 0.35 + border), z)]
    stack(m, rings, ["sp_hull_dark"] * (len(under) + 1) + ["sp_windows", stripe, "sp_hull", "sp_hull", edge, top])
    stack(c, under + [level(outline, z + low), level(outline, z - 0.3), level(inset(outline, 0.35), z)], ["sp_deck"] * (len(under) + 4))
    strip = inset(outline, -0.05)
    stack(m, [level(strip, z - 1.36), level(strip, z - 1.24)], [glow] * 3)


def revolve(m, profile, mats, n=96, start=0.0, stop=2 * pi, matrix=None):
    """A closed outline (distance, height) turned all the way around: a ring"""
    k = len(profile)
    verts = [(r * cos(a), r * sin(a), z) for a in (start + (stop - start) * i / n for i in range(n)) for r, z in profile]
    faces, names = [], []
    for i in range(n):
        for p in range(k):
            q, j = (p + 1) % k, (i + 1) % n
            faces.append((i * k + p, j * k + p, j * k + q, i * k + q))
            names.append(mats if isinstance(mats, str) else mats[p])
    m.add(verts, faces, names, matrix=matrix)


def body(m, stations, top, bottom=None, n=20, matrix=None, power=0.72):
    """A smooth hull along x. stations: (x, half width, lowest, highest)"""
    rings = []
    for x, w, z0, z1 in stations:
        ring = []
        for i in range(n):
            a = 2 * pi * i / n
            co, si = cos(a), sin(a)
            ring.append((x, w * abs(co) ** power * (1 if co > 0 else -1), (z0 + z1) / 2 + (z1 - z0) / 2 * abs(si) ** power * (1 if si > 0 else -1)))
        rings.append(ring)
    mats = [bottom if bottom and i >= n / 2 else top for i in range(n)]
    m.loft(rings, mats, matrix=matrix)


def slab(m, outline, z0, z1, mats, matrix=None, thin=0.0):
    """A flat plate seen from above, like a wing. thin: how much smaller the top and bottom are than the middle"""
    if thin:
        rings = [level(inset(outline, thin), z0), level(outline, (z0 + z1) / 2), level(inset(outline, thin), z1)]
        stack(m, rings, [mats] * 4 if isinstance(mats, str) else mats, matrix)
    else:
        stack(m, [level(outline, z0), level(outline, z1)], [mats] * 3 if isinstance(mats, str) else mats, matrix)


BACK = R(-pi / 2, 4, "Y")  # turns up (+z) into backwards (-x)
FRONT = R(pi / 2, 4, "Y")


def engine(m, x, y, z, r, matrix=None, glow="sp_glow_blue", bell="sp_hull_dark"):
    """A nozzle that points backwards, burning"""
    frame = (matrix or Matrix()) @ T((x, y, z)) @ BACK
    revolve(m, [(r * 0.72, -r * 0.5), (r * 0.8, r * 0.2), (r, r * 1.1), (r * 0.9, r * 1.1), (r * 0.66, r * 0.25), (r * 0.6, -r * 0.5)], bell, n=28, matrix=frame)
    m.lathe([(r * 0.7, r * 0.08), (r * 0.64, r * 0.3)], glow, n=28, matrix=frame)
    m.lathe([(r * 0.42, r * 0.2), (r * 0.3, r * 0.42)], "sp_glow_core", n=24, matrix=frame)
    revolve(m, [(r * 1.0, r * 0.62), (r * 1.06, r * 0.62), (r * 1.06, r * 0.74), (r * 1.0, r * 0.74)], "sp_metal", n=28, matrix=frame)


def light(m, p, color, r=0.22, matrix=None):
    m.ball(p, r, f"sp_glow_{color}", n=10, matrix=matrix)


def truss(m, base, width, height, step, mat, thick=0.22, matrix=None, brace=0.12):
    """A square lattice tower"""
    x, y, z = base
    corners = [(x + a * width / 2, y + b * width / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, b in corners:
        m.box((a, b, z + height / 2), (thick * 2, thick * 2, height), mat, matrix=matrix)
    count = max(1, round(height / step))
    for i in range(count + 1):
        h = z + height * i / count
        for k in range(4):
            p, q = corners[k], corners[(k + 1) % 4]
            m.tube([(*p, h), (*q, h)], brace * 1.2, mat, n=4, matrix=matrix)
            if i < count:
                p, q = (p, q) if (i + k) % 2 else (q, p)
                m.tube([(*p, h), (*q, h + height / count)], brace, mat, n=4, matrix=matrix)


def greebles(m, seed, count, xs, zs, wall, mats=("sp_hull_gray", "sp_hull_dark", "sp_metal")):
    """Pipes, boxes and vents on both sides of a hull. wall(x, z): how far out the side is there"""
    pick = random.Random(seed)
    for _ in range(count):
        x, z = pick.uniform(*xs), pick.uniform(*zs)
        long, high, out = pick.uniform(1.2, 6), pick.uniform(0.4, 1.5), pick.uniform(0.25, 0.8)
        mat = pick.choice(mats)
        for s in (-1, 1):
            m.box((x, s * (wall(x, z) + out / 2 - 1.0), z), (long, out + 2.0, high), mat)


def arch(a, half, height, power=0.55):
    co, si = cos(a), sin(a)
    return half * abs(co) ** power * (1 if co > 0 else -1), height * abs(si) ** power


def arch_shell(m, x0, x1, half, height, thick, mat, start=0.0, stop=pi, steps=24, foot=0.0):
    """A curved wall over the deck, from x0 to x1"""
    angles = [start + (stop - start) * i / steps for i in range(steps + 1)]
    outer = [arch(a, half, height) for a in angles]
    inner = [arch(a, half - thick, height - thick) for a in angles][::-1]
    outline = [(y, z + foot) for y, z in outer + inner]
    m.loft([[(x, y, z) for y, z in outline] for x in (x0, x1)], mat)


# ---------------------------------------------------------------- bridges and ramps

def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def link(name, length, rise=0.0, width=7.0):
    """A bridge along x that climbs `rise`, its origin halfway. The ends are level and lie 1.5 cm low, so they tuck in
    under the decks. A low painted lip warns you but does not stop a car that is pushed off"""
    m, c = Mesh(), Mesh()
    steps, w, reach = int(length * 2), width / 2, length / 2 - 2.4
    lip = [(1.9, 0), (1.3, 0.05), (0.8, 0.12), (0.5, 0.14), (0.25, 0.11), (0.1, 0.03), (0, -0.12)]

    def top(x):
        return rise * (smooth((x + length / 2 - 2.2) / (length - 4.4)) - 0.5) - 0.015

    xs = [-length / 2 + length * i / steps for i in range(steps + 1)]
    rings = []
    for x in xs:
        k = smooth((reach - abs(x)) / 2.5)
        side = [(w - d, h * k if h > 0 else h) for d, h in lip]
        rings.append([(x, y, top(x) + h) for y, h in [(-w, -0.5), (w, -0.5)] + side[::-1] + [(-y, h) for y, h in side]])
    slopes = ["sp_hazard" if d <= 0.8 else "sp_deck_light" for d, _ in lip[:-1]]
    m.loft(rings, ["sp_hull_dark", "sp_hull"] + slopes[::-1] + ["sp_deck_light"] + slopes + ["sp_hull"])
    c.loft(rings, "sp_deck")
    inner = [x for x in xs if abs(x) < length / 2 - 2.1]
    for s in (-1, 1):  # a glowing line along both sides, and a girder below
        a, b = sorted((s * (w - 0.1), s * (w + 0.05)))
        m.loft([[(x, a, top(x) - 0.36), (x, b, top(x) - 0.36), (x, b, top(x) - 0.26), (x, a, top(x) - 0.26)] for x in inner], "sp_glow_blue")
        beam = [(x, s * (w - 1.2), top(x) - 0.5 - 1.3 * sin(pi * i / (len(inner) - 1)) ** 0.5) for i, x in enumerate(inner)]
        m.tube(beam[::2] + [beam[-1]], 0.2, "sp_yellow", n=6)
        for i in range(4, len(inner) - 4, 8):
            m.tube([beam[i], (inner[i], s * (w - 1.2), top(inner[i]) - 0.4)], 0.12, "sp_yellow", n=5)
            m.tube([beam[i], (inner[min(i + 4, len(inner) - 1)], s * (w - 1.2), top(inner[min(i + 4, len(inner) - 1)]) - 0.4)], 0.1, "sp_yellow", n=5)
    export(name, m, c)


def jump_ramp():
    """Rises 1.7 m along +x, from x = 0 to 11, the same curve as the ramps of MoonBase"""
    m, c = Mesh(), Mesh()
    curve = [(11 * i / 14, 1.7 * (i / 14) ** 1.6) for i in range(15)]
    for mesh in (m, c):
        mesh.loft([[(x, -3, -1.0), (x, 3, -1.0), (x, 3, z), (x, -3, z)] for x, z in curve], ["sp_hull_dark", "sp_hull", "sp_deck_light", "sp_hull", "sp_hull"])
    for s in (-1, 1):
        y0, y1 = sorted((s * 2.5, s * 3.04))
        m.loft([[(x, y0, z - 0.1), (x, y1, z - 0.1), (x, y1, z + 0.015), (x, y0, z + 0.015)] for x, z in curve[:-1] + [(11.03, 1.7)]], "sp_hazard")
    for i in (4, 7, 10):  # arrows
        (x, z), (x1, z1) = curve[i], curve[i + 1]
        tilt = T((x, 0, z)) @ R(-atan2(z1 - z, x1 - x), 4, "Y")
        for s in (-1, 1):
            m.box((0.3, 0, 0.04), (0.35, 1.6, 0.05), "sp_glow_blue", matrix=tilt @ T((0, s * 0.62, 0)) @ R(s * 0.6, 4, "Z"))
    export("spJumpRamp", m, c)


# ---------------------------------------------------------------- ships

def orbiter(m, c=None, matrix=None):
    """A shuttle of 26 m, nose along +x, belly on z = 0"""
    hull = [(-12.5, 2.2, 0.35, 4.2), (-11, 2.5, 0.1, 4.7), (5, 2.5, 0, 4.7), (7.5, 2.35, 0.08, 4.35), (9.8, 1.8, 0.4, 3.5), (11.6, 1.1, 0.8, 2.7), (12.7, 0.5, 1.2, 2.1), (13, 0.12, 1.5, 1.8)]
    body(m, hull, "sp_white", "sp_black", n=28, matrix=matrix)
    m.ball((7.7, 0, 3.35), 1.0, "sp_canopy", n=20, scale=(2.3, 1.75, 1.12), matrix=matrix)
    for s in (-1, 1):
        wing = [(6.5, s * 2.0), (-1.5, s * 5.0), (-8.6, s * 11.4), (-11.4, s * 11.4), (-12, s * 2.0)]
        wing = wing if s > 0 else wing[::-1]
        slab(m, wing, 0.35, 0.95, ["sp_black", "sp_black", "sp_orange", "sp_white"], matrix, thin=0.3)
        m.prism([(-8.4, 0.6), (-11.7, 0.6), (-13.2, 3.4), (-11.9, 3.4)], 0.26, "sp_orange", matrix=(matrix or Matrix()) @ T((0, s * 11.3, 0)))
        light(m, (-8.3, s * 11.3, 0.65), "red" if s > 0 else "green", 0.24, matrix)
        m.box((-3, s * 2.49, 2.55), (15, 0.09, 0.4), "sp_blue", matrix=matrix)
        m.box((-3, s * 2.49, 2.15), (15, 0.07, 0.1), "sp_glow_blue", matrix=matrix)
        m.ball((-10.3, s * 1.75, 4.2), 1.0, "sp_hull_gray", n=14, scale=(2.6, 1.0, 1.0), matrix=matrix)
        engine(m, -12.4, s * 1.15, 1.6, 0.95, matrix)
        if c:
            slab(c, wing, 0.35, 0.95, "sp_white", matrix)
    engine(m, -12.4, 0, 3.3, 0.95, matrix)
    fin = [(-5.0, 4.4), (-11.8, 4.4), (-14.2, 10.8), (-11.6, 10.8)]
    m.prism(fin, 0.42, "sp_white", matrix=matrix)
    m.prism([(-10.95, 9.5), (-13.75, 9.5), (-14.3, 11.0), (-11.6, 11.0)], 0.5, "sp_orange", matrix=matrix)
    m.box((-1.5, 0, 4.67), (12.5, 0.1, 0.12), "sp_hull_dark", matrix=matrix)
    for x in (-7.7, -3.5, 0.6, 4.7):  # cargo doors
        m.box((x, 0, 4.62), (0.1, 2.6, 0.16), "sp_hull_dark", matrix=matrix)
    if c:
        body(c, hull, "sp_white", n=12, matrix=matrix)


def shuttle():
    """In flight, for the background"""
    m = Mesh()
    orbiter(m)
    export("spShuttle", m)


def fighter(name, parked):
    m, c = Mesh(), Mesh()
    up = T((0, 0, 1.0))
    body(m, [(-5.6, 0.9, 0.2, 1.7), (-3, 1.25, 0, 2.0), (1.5, 1.05, 0.1, 1.9), (4.5, 0.7, 0.3, 1.4), (7.6, 0.12, 0.6, 0.85)], "sp_hull", "sp_hull_gray", n=16, matrix=up)
    m.ball((1.6, 0, 1.65), 1.0, "sp_canopy", n=16, scale=(2.1, 0.62, 0.72), matrix=up)
    for s in (-1, 1):
        wing = [(2.2, s * 0.8), (-1.2, s * 3.0), (-2.2, s * 6.6), (-4.6, s * 6.6), (-4.9, s * 0.8)]
        slab(m, wing if s > 0 else wing[::-1], 0.65, 0.98, ["sp_hull_gray", "sp_hull_gray", "sp_blue", "sp_hull"], up, thin=0.2)
        m.prism([(-2.6, 0.8), (-4.8, 0.8), (-6.4, 3.6), (-5.2, 3.6)], 0.16, "sp_blue", matrix=up @ T((0, s * 1.7, 0)) @ R(-s * 0.32, 4, "X"))
        body(m, [(-6.0, 0.62, 0.2, 1.4), (-1, 0.75, 0.05, 1.55), (0.6, 0.55, 0.25, 1.3)], "sp_hull_dark", n=12, matrix=up @ T((0, s * 1.55, 0)))
        engine(m, -6.0, s * 1.55, 0.8, 0.62, up)
        m.tube([(-3.5, s * 6.6, 0.8), (1.8, s * 6.6, 0.8)], 0.13, "sp_metal", n=8, matrix=up)
        light(m, (-4.5, s * 6.6, 0.95), "red" if s > 0 else "green", 0.16, up)
    for x, y in ((-3, 1.6), (-3, -1.6), (3.2, 0)) if parked else ():  # wheels
        m.tube([(x, y, 0.3), (x, y, 1.3)], 0.1, "sp_metal", n=6)
        m.lathe([(0.34, -0.12), (0.34, 0.12)], "sp_black", n=14, matrix=T((x, y, 0.34)) @ R(pi / 2, 4, "X"))
    c.box((0.2, 0, 1.4), (13, 2.8, 2.8), "sp_hull")
    c.box((-2.7, 0, 1.2), (4.2, 13.2, 1.6), "sp_hull")
    export(name, m, c if parked else None)


HAULER, HAULER_W = 20.0, 8.0  # half the length and width of its cargo deck


def hauler():
    """A cargo ship you can drive on: a flat deck between the cockpit and the engines"""
    m, c = Mesh(), Mesh()
    platform(m, c, octagon(HAULER, HAULER_W, 2.5), [(0.8, 0.98, 0.92), (2.4, 0.9, 0.62)], stripe="sp_orange", glow="sp_glow_orange")
    nose = [(19.0, 5.8, -4.2, 1.6), (21, 6.0, -4.4, 3.4), (25, 5.2, -4.0, 3.6), (29, 3.4, -3.2, 2.0), (31.5, 1.2, -2.2, 0.2)]
    body(m, nose, "sp_hull", "sp_hull_gray", n=24)
    body(c, nose, "sp_hull", n=12)
    m.ball((25.6, 0, 2.3), 1.0, "sp_canopy", n=20, scale=(3.2, 3.3, 1.5))
    for s in (-1, 1):
        pod = [(-31, 2.2, -4.4, 0.6), (-28, 2.8, -4.9, 1.1), (-20, 2.7, -4.8, 1.0), (-17.4, 1.6, -4.0, 0.0)]
        shift = T((0, s * 4.6, 0))
        body(m, pod, "sp_hull", "sp_hull_dark", n=20, matrix=shift @ T((-2.2, 0, 0)))
        body(c, pod, "sp_hull", n=10, matrix=shift @ T((-2.2, 0, 0)))
        engine(m, -33, s * 4.6, -1.9, 2.1, glow="sp_glow_orange")
        light(m, (24.5, s * 5.35, 0.2), "red" if s > 0 else "green", 0.3)
        for x in (-12, -4, 4, 12):  # containers hang under the deck
            m.box((x, s * 3.0, -6.6), (6.6, 4.6, 2.6), ("sp_orange", "sp_blue")[(x // 8 + s) % 2])
        m.box((-22, s * 4.6, 0), (3.4, 0.9, 1.6), "sp_orange", matrix=T((-3, 0, 1.0)))
    m.box((0, 0, 0), (0.35, 9, 0.03), "sp_white")
    for x in (-13, 13):
        m.box((x, 0, 0), (0.35, 11, 0.03), "sp_yellow")
    export("spHauler", m, c)


def frigate():
    """A warship of 76 m, for the background"""
    m = Mesh()
    body(m, [(-30, 6, -5, 5), (-26, 7.4, -6, 6), (0, 7, -5.4, 5.6), (20, 5, -4, 4.4), (36, 2.2, -2.4, 2.2), (41, 0.6, -1, 0.6)], "sp_hull", "sp_hull_gray", n=12, power=0.5)
    for x, w, h in ((-20, 9.2, 5.5), (-6, 8.8, 4.5), (8, 7.8, 3.8)):  # armour belts
        m.box((x, 0, -0.4), (9, 2 * w - 1.6, h), "sp_hull_dark")
        m.box((x, 0, -0.75), (8.4, 2 * w - 1.48, 1.5), "sp_windows")
    m.box((0, 0, 2.6), (44, 13.4, 0.5), "sp_blue", matrix=T((-6, 0, 0)))
    stack(m, [level(octagon(7, 3.6, 1.2), 5), level(octagon(6, 3, 1), 9)], ["sp_hull"] * 3, T((-14, 0, 0)))
    stack(m, [level(octagon(3, 6, 1), 9), level(octagon(3.2, 6.2, 1), 10.5), level(octagon(2.4, 5, 1), 11.4)], ["sp_hull", "sp_windows", "sp_hull", "sp_hull"], T((-14, 0, 0)))
    m.tube([(-15, 0, 11), (-15, 0, 16)], [0.3, 0.08], "sp_metal", n=8)
    light(m, (-15, 0, 16), "red", 0.3)
    for x, z in ((6, 5.6), (16, 4.9), (-26, 6.2)):  # gun turrets
        m.lathe([(1.7, -0.6), (1.7, 0.5), (1.1, 1.3)], "sp_hull_gray", n=12, matrix=T((x, 0, z)))
        for s in (-1, 1):
            m.tube([(x + 0.5, s * 0.5, z + 0.7), (x + 4.6, s * 0.5, z + 1.0)], 0.17, "sp_metal", n=8)
    for s in (-1, 1):
        wing = [(-6, s * 6), (-20, s * 15), (-29, s * 15), (-29, s * 6)]
        slab(m, wing if s > 0 else wing[::-1], -1.2, -0.2, ["sp_hull_gray", "sp_hull_gray", "sp_blue", "sp_hull"], thin=0.35)
        light(m, (-20.5, s * 15, -0.7), "red" if s > 0 else "green", 0.4)
        body(m, [(-33, 2.2, -3, 1.6), (-20, 2.4, -3.2, 1.8), (-15, 1.2, -2, 0.6)], "sp_hull_dark", n=14, matrix=T((0, s * 15, 0)))
        engine(m, -33, s * 15, -0.7, 2.0)
    for y, z in ((-3, 0), (3, 0)):
        engine(m, -30, y, z, 2.7)
    greebles(m, 4, 16, (-24, 14), (-3.6, 2.4), lambda x, z: 6.9 - max(0, x) * 0.1)
    export("spFrigate", m)


# ---------------------------------------------------------------- StarCarrier

CARRIER = [(118, -7), (118, 7), (70, 22), (40, 28), (-55, 28), (-62, 34), (-104, 34), (-108, 30), (-108, -30), (-104, -34), (-62, -34), (-55, -28), (40, -28), (70, -22)]
UPPER = 4.0  # height of the raised stern
STERN = [(-66, -26), (-66, 26), (-101, 26), (-104, 23), (-104, -23), (-101, -26)]


def carrier():
    m, c = Mesh(), Mesh()
    platform(m, c, CARRIER, [(2, 0.985, 0.97), (6, 0.94, 0.78), (11, 0.85, 0.45), (14, 0.74, 0.2)], rows=2)
    # the raised stern and its two ramps
    rings = [level(STERN, -0.5), level(STERN, UPPER - 1.0), level(STERN, UPPER - 0.6), level(STERN, UPPER - 0.25), level(inset(STERN, 0.3), UPPER), level(inset(STERN, 1.3), UPPER)]
    stack(m, rings, ["sp_hull", "sp_hull", "sp_glow_blue", "sp_hull", "sp_hull", "sp_hazard", "sp_deck_light"])
    stack(c, [rings[0], rings[3], rings[4]], ["sp_deck"] * 4)
    curve = [(-42 - 25 * i / 30, UPPER * smooth(i / 28.8) - 0.012) for i in range(31)]
    for s in (-1, 1):
        for mesh in (m, c):
            mesh.loft([[(x, s * 16 - 6, -0.4), (x, s * 16 + 6, -0.4), (x, s * 16 + 6, z), (x, s * 16 - 6, z)] for x, z in curve], ["sp_hull_dark", "sp_hull", "sp_deck_light", "sp_hull", "sp_hull"])
        for t in (-1, 1):  # painted sides
            a, b = sorted((s * 16 + t * 5.3, s * 16 + t * 6.04))
            m.loft([[(x, a, z - 0.1), (x, b, z - 0.1), (x, b, z + 0.02), (x, a, z + 0.02)] for x, z in curve[2:28]], "sp_hazard")
    # the bridge tower
    at = T((-88, 0, UPPER))
    base = octagon(8, 9, 2.5)
    stack(m, [level(base, -0.3), level(base, 1.5), level(base, 3), level(base, 4.5), level(inset(base, 1.2), 6)], ["sp_hull", "sp_hull", "sp_windows", "sp_hull", "sp_hull_gray", "sp_hull"], at)
    stack(c, [level(base, -0.3), level(base, 4.5), level(inset(base, 1.2), 6)], ["sp_hull"] * 4, at)
    neck = octagon(5, 6, 1.6)
    stack(m, [level(neck, 5.5), level(neck, 14)], ["sp_hull", "sp_hull_gray", "sp_hull"], at)
    for s in (-1, 1):
        m.box((0, s * 6, 9.7), (3, 0.5, 7), "sp_blue", matrix=at)
        m.box((5.02, s * 3, 9.7), (0.3, 0.35, 7), "sp_glow_blue", matrix=at)
    cross = [(6, -9), (6, 9), (1, 19), (-5, 19), (-6, 17), (-6, -17), (-5, -19), (1, -19)]
    stack(m, [level(inset(cross, 1.5), 12.5), level(cross, 14), level(cross, 17), level(cross, 17.6), level(inset(cross, 1.2), 19)],
          ["sp_hull_dark", "sp_hull_dark", "sp_windows", "sp_blue", "sp_hull", "sp_hull"], at)
    stack(m, [level(octagon(3.6, 5, 1.2), 18.8), level(octagon(3, 4, 1), 21.5)], ["sp_hull", "sp_hull_gray", "sp_hull"], at)
    for s in (-1, 1):
        m.ball((-1.5, s * 13, 20.4), 1.9, "sp_white", n=18, matrix=at)
        m.lathe([(1.2, 18.5), (1.0, 19.2)], "sp_metal", n=12, matrix=at @ T((-1.5, s * 13, 0)))
        light(m, (-2, s * 19, 16), "red" if s > 0 else "green", 0.5, at)
    m.tube([(0, 0, 21), (0, 0, 33)], [0.5, 0.12], "sp_metal", n=8, matrix=at)
    for h, w in ((25, 5), (28, 3.2)):
        m.box((0, 0, h), (0.25, w, 0.25), "sp_metal", matrix=at)
    m.lathe([(0.15, 0), (2.4, 0.9), (2.3, 1.05), (0.1, 0.3)], "sp_white", n=20, matrix=at @ T((2.2, 0, 23)) @ R(1.1, 4, "Y"))
    light(m, (0, 0, 33.1), "red", 0.45, at)
    # engines
    for y in (-20, 0, 20):
        engine(m, -106, y, -9.5, 6.6)
        m.lathe([(6.2, -6), (6.6, 0)], "sp_hull_gray", n=28, matrix=T((-103, y, -9.5)) @ BACK)
    # runway: middle line, two launch tracks, edge lights and the number
    for x in range(-34, 66, 8):
        m.box((x, 0, 0), (4, 0.5, 0.03), "sp_white")
    for s in (-1, 1):
        m.box((28, s * 9.5, 0), (124, 0.35, 0.03), "sp_yellow")
        for x in range(-30, 90, 8):
            m.box((x, s * 9.5, 0.01), (0.7, 0.7, 0.07), "sp_glow_white")
        for x in range(-50, 40, 9):
            m.box((x, s * 26.2, 0), (0.6, 0.35, 0.09), "sp_glow_blue")
        for k in range(4):  # arrows at the bow
            m.box((94 + k * 4, s * 1.5, 0), (0.55, 3.9, 0.04), "sp_glow_blue", matrix=T((94 + k * 4, s * 1.5, 0)) @ R(s * 0.6, 4, "Z") @ T((-94 - k * 4, -s * 1.5, 0)))
        disc = circle(7.5)
        m.add(level(disc, 0.018) + level(disc, -0.05), [tuple(range(48)), tuple(range(48, 96))[::-1]] + [(i, i + 48, (i + 1) % 48 + 48, (i + 1) % 48) for i in range(48)], "sp_pad",
              matrix=T((-22, s * 18.4, 0)), disc=7.5)
    square = [(5, -5), (5, 5), (-5, 5), (-5, -5)]
    m.add(level(square, 0.018) + level(square, -0.05), [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, i + 4, (i + 1) % 4 + 4, (i + 1) % 4) for i in range(4)], "sp_number", matrix=T((78, 0, 0)) @ R(-pi / 2, 4, "Z"), disc=5)
    greebles(m, 7, 46, (-50, 36), (-9.5, -5.2), lambda x, z: 28 * (1 - max(0, -z - 6.5) * 0.055))
    for s in (-1, 1):  # gun batteries under the edge
        for x in (-40, -10, 20):
            m.ball((x, s * 28, -6.4), 1.7, "sp_hull_gray", n=14)
            for t in (-0.45, 0.45):
                m.tube([(x + t, s * 29, -6.2), (x + t, s * 33, -5.4)], 0.2, "sp_metal", n=8)
    export("spCarrier", m, c)


def hangar():
    """A pod next to the carrier: a landing deck with a hangar over the middle that you can drive through"""
    m, c = Mesh(), Mesh()
    platform(m, c, octagon(28, 11, 3), [(1.5, 0.97, 0.9), (4.5, 0.86, 0.5)], stripe="sp_orange", glow="sp_glow_orange")
    for mesh in (m, c):
        arch_shell(mesh, -12, 12, 10.6, 8.6, 0.7, "sp_hull", foot=-0.1)
    for x in (-12, 0, 12):
        arch_shell(m, x - 0.6, x + 0.6, 10.9, 8.9, 0.9, "sp_orange", foot=-0.12)
    for x in (-12.7, 12.7):
        arch_shell(m, x - 0.12, x + 0.12, 10.5, 8.5, 0.25, "sp_glow_orange", foot=-0.1)
    for s in (-1, 1):
        m.box((0, s * 5, 8.0), (20, 0.5, 0.2), "sp_glow_white", matrix=T((0, 0, -0.35)))
        m.box((0, s * 9.86, 2.25), (20, 0.1, 1.5), "sp_windows")
    disc = circle(6.5)
    m.add(level(disc, 0.018) + level(disc, -0.05), [tuple(range(48)), tuple(range(48, 96))[::-1]] + [(i, i + 48, (i + 1) % 48 + 48, (i + 1) % 48) for i in range(48)], "sp_pad", disc=6.5)
    for x in (-27, 27):
        for s in (-1, 1):
            light(m, (x, s * 8.2, -0.8), "orange", 0.3)
    engine(m, -26, 5, -3.6, 1.5, glow="sp_glow_orange")
    engine(m, -26, -5, -3.6, 1.5, glow="sp_glow_orange")
    export("spHangar", m, c)


# ---------------------------------------------------------------- ShuttleLaunch

PAD, SERVICE, LANDING = 40.0, 14.0, 11.0


def launch_pad():
    m, c = Mesh(), Mesh()
    platform(m, c, octagon(PAD), [(2, 0.97, 0.97), (5, 0.7, 0.7), (9, 0.35, 0.35)], rows=2, border=1.4)
    for k in range(4):  # guide lines to the ramps and lights along them
        turn = R(pi / 2 * k, 4, "Z")
        m.box((32.75, 0, 0), (9.5, 0.5, 0.03), "sp_yellow", matrix=turn)
        for s in (-1, 1):
            m.box((31.5, s * 4.2, 0), (14, 0.25, 0.04), "sp_glow_blue", matrix=turn)
    revolve(m, [(26.5, -0.05), (27.2, -0.05), (27.2, 0.016), (26.5, 0.016)], "sp_white", n=72)
    export("spLaunchPad", m, c)


def launch_stack():
    """A shuttle on its tank and boosters, ready for launch, with the launch table and the service tower. The table is 3 m high"""
    m, c = Mesh(), Mesh()
    table = [(24, -9), (24, 9), (21, 12), (-10, 12), (-13, 9), (-13, -9), (-10, -12), (21, -12)]
    stack(m, [level(table, -0.3), level(table, 1.2), level(table, 1.6), level(table, 2.6), level(inset(table, 0.5), 3)], ["sp_hull_gray", "sp_hull_gray", "sp_glow_orange", "sp_hull_gray", "sp_hazard", "sp_deck"])
    stack(c, [level(table, -0.3), level(table, 2.6), level(inset(table, 0.5), 3)], ["sp_deck"] * 4)
    m.box((3, 0, 2.95), (14, 16, 0.3), "sp_black")
    # tank and boosters
    tank = [(3.0, 8.5), (4.2, 10.5), (4.2, 40), (3.8, 44), (2.7, 48), (1.2, 51), (0.3, 52.5)]
    m.lathe(tank, "sp_tank", n=36, matrix=T((5, 0, 0)))
    for z in (14, 24.5, 38):
        revolve(m, [(4.1, z), (4.28, z), (4.28, z + 0.5), (4.1, z + 0.5)], "sp_hull_gray", n=36, matrix=T((5, 0, 0)))
    for s in (-1, 1):
        at = T((5, s * 6.5, 0))
        m.lathe([(2.0, 6.5), (2.0, 36), (1.7, 38.5), (0.9, 41), (0.15, 42.5)], "sp_white", n=28, matrix=at)
        for z, mat in ((9, "sp_black"), (20, "sp_orange"), (32, "sp_black")):
            revolve(m, [(1.9, z), (2.05, z), (2.05, z + 0.9), (1.9, z + 0.9)], mat, n=28, matrix=at)
        m.lathe([(1.9, 4.2), (1.2, 6.6)], "sp_hull_dark", n=24, matrix=at)
        m.lathe([(1.5, 4.0), (1.4, 4.4)], "sp_glow_orange", n=24, matrix=at)
        for z in (12, 34):
            m.box((5, s * 4.4, z), (0.7, 1.6, 0.7), "sp_metal")
    upright = T((-0.9, 0, 24.5)) @ Matrix.Scale(1.35, 4) @ R(-pi / 2, 4, "Y")
    orbiter(m, None, upright)
    for z in (13, 32):
        m.box((0, 0, z), (2.6, 0.8, 0.8), "sp_metal")
    # service tower
    truss(m, (17.5, 0, 2.8), 7, 58, 5.8, "sp_orange", thick=0.28, brace=0.16)
    m.box((17.5, 0, 31.5), (2.8, 2.8, 57), "sp_hull_gray")
    m.box((16.06, 0, 31.5), (0.1, 0.4, 56), "sp_glow_white")
    for i in range(1, 10):
        m.box((17.5, 0, 2.8 + 5.8 * i), (6.7, 6.7, 0.18), "sp_hull_dark")
    for z, reach in ((20, 7.8), (32, 7.8), (47, 9.0)):  # swing arms
        for s in (-1, 1):
            m.box((14 - reach / 2 + 0.8, s * 1.1, z), (reach, 0.25, 0.4), "sp_yellow")
            m.box((14 - reach / 2 + 0.8, s * 1.1, z + 2.2), (reach, 0.25, 0.3), "sp_yellow")
        m.box((14 - reach / 2 + 0.8, 0, z - 0.1), (reach, 2.0, 0.15), "sp_hull_dark")
        for s in (-1, 1):
            light(m, (14 - reach + 1.2, s * 1.1, z + 2.6), "red", 0.25)
    m.box((14, 0, 61.5), (15, 1.4, 1.4), "sp_yellow")  # crane on top
    m.tube([(17.5, 0, 60), (17.5, 0, 70)], [0.35, 0.1], "sp_metal", n=8)
    light(m, (17.5, 0, 70), "red", 0.5)
    for s in (-1, 1):
        light(m, (17.5 + 3.5, s * 3.5, 61), "red", 0.35)
        for t in (-1, 1):  # floodlights at the foot
            m.box((5 + t * 12, s * 10.2, 3.6), (1.6, 0.5, 1.0), "sp_glow_white", matrix=Matrix())
            m.box((5 + t * 12, s * 10.6, 3.5), (1.9, 0.5, 1.3), "sp_hull_dark")
    export("spLaunchStack", m, c)


def service_platform():
    m, c = Mesh(), Mesh()
    platform(m, c, octagon(SERVICE), [(0.8, 0.95, 0.95), (3, 0.55, 0.55), (8, 0.22, 0.22)], stripe="sp_orange", glow="sp_glow_orange")
    revolve(m, [(8.6, -0.05), (9.0, -0.05), (9.0, 0.016), (8.6, 0.016)], "sp_yellow", n=48)
    for k in range(8):
        m.box((11.6, 0, 0), (0.5, 0.5, 0.09), "sp_glow_orange", matrix=R(pi / 4 * k + pi / 8, 4, "Z"))
    export("spServicePlatform", m, c)


def landing_pad():
    m, c = Mesh(), Mesh()
    platform(m, c, circle(LANDING), [(0.8, 0.92, 0.92), (3, 0.4, 0.4), (6, 0.15, 0.15)])
    disc = circle(8.6)
    m.add(level(disc, 0.018) + level(disc, -0.05), [tuple(range(48)), tuple(range(48, 96))[::-1]] + [(i, i + 48, (i + 1) % 48 + 48, (i + 1) % 48) for i in range(48)], "sp_pad", disc=8.6)
    for _, _, (x, y) in around(8, 11.02, pi / 8):
        light(m, (x, y, -0.6), "white", 0.22)
    export("spLandingPad", m, c)


def light_mast():
    """A mast of 26 m with floodlights that look along +x, for beside the platforms"""
    m, c = Mesh(), Mesh()
    truss(m, (0, 0, -14), 2.4, 38, 3.2, "sp_hull_gray", thick=0.15, brace=0.09)
    m.box((0.3, 0, 25), (0.6, 8.4, 4.4), "sp_hull_dark")
    for y in (-3, -1, 1, 3):
        for z in (24, 26):
            m.lathe([(0.8, 0), (0.75, 0.25)], "sp_glow_white", n=16, matrix=T((0.55, y, z)) @ FRONT)
    light(m, (0, 0, 27.6), "red", 0.3)
    export("spLightMast", m)


def fuel_farm():
    """Three round tanks on a frame"""
    m = Mesh()
    for i, x in enumerate((-9, 0, 9)):
        m.ball((x, 0, 5), 3.8, "sp_white", n=28)
        revolve(m, [(3.75, 4.6), (3.9, 4.6), (3.9, 5.4), (3.75, 5.4)], ("sp_blue", "sp_orange", "sp_blue")[i], n=28, matrix=T((x, 0, 0)))
        for _, a, (u, v) in around(6, 3.1):
            m.tube([(x + u, v, 0), (x + u, v, 4)], 0.16, "sp_metal", n=6)
        m.tube([(x, 0, 8.6), (x, 0, 10), (x + 1.5, 0, 10.4)], 0.2, "sp_metal", n=8)
    m.tube([(-9, 0, 10), (9, 0, 10)], 0.25, "sp_metal", n=8)
    slab(m, octagon(15, 6, 2), -1.2, 0, ["sp_hull_dark", "sp_hull", "sp_deck"])
    stack(m, [level(octagon(4, 3, 1), -7), level(octagon(10, 4, 1), -1.2)], ["sp_hull_dark"] * 3)
    export("spFuelFarm", m)


# ---------------------------------------------------------------- RingStation

HUB, RING_IN, RING_OUT = 30.0, 58.0, 76.0


def ring():
    m, c = Mesh(), Mesh()
    a, b = RING_IN, RING_OUT
    profile = [(a, -0.3), (a, -1.1), (a, -1.5), (a, -3), (a + 3, -5.6), (b - 3, -5.6), (b, -3), (b, -1.5), (b, -1.1), (b, -0.3), (b - 0.35, 0), (b - 1.35, 0), (a + 1.35, 0), (a + 0.35, 0)]
    mats = ["sp_hull", "sp_blue", "sp_windows", "sp_hull_dark", "sp_hull_dark", "sp_hull_dark", "sp_windows", "sp_blue", "sp_hull", "sp_hull", "sp_hazard", "sp_deck", "sp_hazard", "sp_hull"]
    revolve(m, profile, mats, n=120)
    revolve(c, [(a, -0.3), (a, -3), (a + 3, -5.6), (b - 3, -5.6), (b, -3), (b, -0.3), (b - 0.35, 0), (a + 0.35, 0)], "sp_deck", n=120)
    for r in (a - 0.05, b - 0.35):
        revolve(m, [(r, -1.36), (r + 0.4, -1.36), (r + 0.4, -1.24), (r, -1.24)], "sp_glow_blue", n=120)
    mid = (a + b) / 2
    for i in range(48):  # middle line, and a light in every gap
        turn = R(2 * pi * i / 48, 4, "Z")
        m.box((mid, 0, 0), (0.4, 4.6, 0.03), "sp_white" if i % 2 else "sp_yellow", matrix=turn)
        m.box((b - 2.2, 0, 0), (0.5, 0.5, 0.09), "sp_glow_white", matrix=turn)
    for i in range(24):  # ribs around the underside
        m.box((mid, 0, -5.7), (13, 1.2, 1.0), "sp_hull_gray", matrix=R(2 * pi * (i + 0.5) / 24, 4, "Z"))
    export("spRing", m, c)


def hub():
    m, c = Mesh(), Mesh()
    outline = circle(HUB, 64)
    platform(m, c, outline, [(2, 0.93, 0.93), (6, 0.5, 0.5), (12, 0.28, 0.28), (17, 0.12, 0.12)], rows=2)
    revolve(m, [(14.6, -0.05), (15.1, -0.05), (15.1, 0.016), (14.6, 0.016)], "sp_glow_blue", n=64)
    for i in range(24):
        m.box((22, 0, 0), (0.4, 3, 0.03), "sp_white", matrix=R(2 * pi * i / 24, 4, "Z"))
    # the tower
    tower = [(7, -0.3), (7, 1.5), (7, 4.5), (6, 6), (4.4, 8), (4.4, 18), (4.4, 21), (8.5, 23), (8.5, 26), (6, 28), (3, 29.5), (3, 36), (3, 39), (1.6, 42)]
    m.lathe(tower, ["sp_hull", "sp_windows", "sp_blue", "sp_hull", "sp_hull", "sp_windows", "sp_hull_dark", "sp_windows", "sp_blue", "sp_hull", "sp_hull", "sp_windows", "sp_hull", "sp_hull", "sp_hull"], n=40)
    c.lathe([(7, -0.3), (7, 4.5), (4.4, 8), (4.4, 20)], "sp_hull", n=24)
    for _, a, (x, y) in around(6, 4.4):
        m.box((4.45, 0, 13), (0.3, 0.45, 9.5), "sp_glow_blue", matrix=R(a, 4, "Z"))
    m.tube([(0, 0, 41), (0, 0, 54)], [0.6, 0.1], "sp_metal", n=8)
    light(m, (0, 0, 54), "red", 0.5)
    for k in range(2):
        m.lathe([(0.15, 0), (2.6, 1.0), (2.5, 1.15), (0.1, 0.3)], "sp_white", n=20, matrix=R(pi * k + 0.6, 4, "Z") @ T((3.4, 0, 33)) @ R(1.0, 4, "Y"))
    # the reactor below
    m.lathe([(2.6, -26), (3.4, -24)], "sp_glow_core", n=24)
    revolve(m, [(3.2, -24.5), (4.4, -24.5), (4.4, -22), (3.2, -22)], "sp_metal", n=24)
    export("spHub", m, c)


def habitat_ring():
    """The part of the station that turns: a ring of cabins around the tower"""
    m = Mesh()
    r, w = 27.0, 2.6
    revolve(m, [(r - w, -1.5), (r - w, 0), (r - w, 1.5), (r - 1.2, 2.6), (r + 1.2, 2.6), (r + w, 1.5), (r + w, 0), (r + w, -1.5), (r + 1.2, -2.6), (r - 1.2, -2.6)],
            ["sp_windows", "sp_windows", "sp_hull", "sp_hull", "sp_hull", "sp_windows", "sp_windows", "sp_hull", "sp_hull_dark", "sp_hull"], n=96)
    for k in range(4):
        turn = R(pi / 2 * k, 4, "Z")
        m.tube([(7.5, 0, 0), (r - w + 0.4, 0, 0)], 0.9, "sp_hull_gray", n=14, matrix=turn)
        m.box((r, 0, 0), (6.6, 4.4, 6.4), "sp_hull", matrix=turn)
        m.box((r, 0, 0), (6.8, 1.2, 6.6), "sp_blue", matrix=turn)
        light(m, (r + 3.5, 0, 0), "white", 0.4, turn)
    export("spHabitatRing", m)


def jump_arm():
    """A pier for the jumps, 12 m long from x = 0. It lies 1.5 cm lower than the deck it sticks out of"""
    m, c = Mesh(), Mesh()
    outline = [(12, -8), (12, 8), (0, 8), (0, -8)]
    stack(m, [level(outline, -3.4, 0.6, 0.8), level(outline, -1.2), level(outline, -0.3), level([(11.7, -7.7), (11.7, 7.7), (0, 7.7), (0, -7.7)], 0)], ["sp_hull_dark", "sp_hull_dark", "sp_hull", "sp_hull", "sp_deck_light"], T((0, 0, -0.015)))
    stack(c, [level(outline, -1.2), level(outline, -0.3), level([(11.7, -7.7), (11.7, 7.7), (0, 7.7), (0, -7.7)], 0)], ["sp_deck"] * 4, T((0, 0, -0.015)))
    m.box((11.3, 0, -0.015), (0.8, 15.3, 0.05), "sp_hazard")
    m.box((12.0, 0, -0.7), (0.12, 15, 0.14), "sp_glow_orange")
    export("spJumpArm", m, c)


# ---------------------------------------------------------------- Shipyard

DOCK, HULL_LONG, SECTION = 15.0, 80.0, 22.0


def ribs(m, c, places, half=14.5, height=12.0, start=0.0, stop=pi):
    for x in places:
        both(m, c, "loft", *rib_rings(x, half, height, start, stop))


def rib_rings(x, half, height, start, stop, steps=24):
    angles = [start + (stop - start) * i / steps for i in range(steps + 1)]
    outline = [arch(a, half, height) for a in angles] + [arch(a, half - 0.9, height - 0.9) for a in angles][::-1]
    return [[(x + d, y, z - 0.1) for y, z in outline] for d in (-0.45, 0.45)], "sp_orange"


def hull_frame():
    """A ship of 160 m that is being built: the deck is there, of the rest only frames and a few plates. The sides are open
    where cars float in, 33 to 63 m from the middle"""
    m, c = Mesh(), Mesh()
    outline = [(HULL_LONG, -DOCK + 7), (HULL_LONG, DOCK - 7), (HULL_LONG - 14, DOCK), (-HULL_LONG + 3, DOCK), (-HULL_LONG, DOCK - 3), (-HULL_LONG, -DOCK + 3), (-HULL_LONG + 3, -DOCK), (HULL_LONG - 14, -DOCK)]
    platform(m, c, outline, [(1.5, 0.99, 0.94), (5, 0.93, 0.6), (7.5, 0.85, 0.25)], stripe="sp_orange", glow="sp_glow_orange")
    ribs(m, c, (-76, -71, -66, -23, -16, -9, 9, 16, 23))
    for x0, x1, start, stop in ((-76, -71, 0.0, 1.9), (-71, -66, 1.2, pi), (-23, -16, 0.0, 1.35), (-16, -9, 1.75, pi), (9, 16, 0.0, 1.5), (16, 23, 1.1, 2.6)):
        for mesh in (m, c):
            arch_shell(mesh, x0 + 0.4, x1 - 0.4, 14.8, 12.3, 0.25, "sp_hull", start, stop, 16, foot=-0.1)
    for s in (-1, 1):
        for x0, x1 in ((-76, -66), (-23, -9), (9, 23)):  # beams that join the frames
            for a in (0.35, 0.9, pi / 2 - 0.12):
                y, z = arch(a, 14.0, 11.5)
                m.tube([(x0, s * y, z - 0.1), (x1, s * y, z - 0.1)], 0.16, "sp_yellow", n=6)
        for x in range(-60, 64, 6):
            m.box((x, s * 1.6, 0), (3, 0.25, 0.03), "sp_yellow")
        for x in (36, 48, 60, -36, -48, -60):  # lights where cars float in
            m.box((x, s * 12.6, 0), (3.5, 0.35, 0.09), "sp_glow_white")
    for x in (-23, -9, 9, 23, -76, -66):
        arch_shell(m, x - 0.08, x + 0.08, 13.55, 11.05, 0.12, "sp_glow_white", 0.5, pi - 0.5, 16, foot=-0.1)
    for y in (-6, 6):
        engine(m, -HULL_LONG + 1, y, -4.8, 2.6, glow="sp_hull_gray")
    export("spHullFrame", m, c)


def hull_section():
    """A piece of a ship in a dock, 44 x 30 m. The side at -y is partly built, the other one is open"""
    m, c = Mesh(), Mesh()
    platform(m, c, octagon(SECTION, DOCK, 3), [(1.5, 0.98, 0.94), (5, 0.9, 0.6)])
    for x in (-17, -10, 10, 17):
        both(m, c, "loft", *rib_rings(x, 14.5, 12.0, pi * 0.62, pi))
    for x0, x1, start in ((-17, -10, pi * 0.72), (10, 17, pi * 0.64)):
        for mesh in (m, c):
            arch_shell(mesh, x0 + 0.4, x1 - 0.4, 14.8, 12.3, 0.25, "sp_hull", start, pi, 12, foot=-0.1)
    for a in (pi - 0.35, pi - 0.9):
        y, z = arch(a, 14.0, 11.5)
        m.tube([(-17, y, z - 0.1), (17, y, z - 0.1)], 0.16, "sp_yellow", n=6)
    for x in (-12, 0, 12):
        m.box((x, 12.6, 0), (3.5, 0.35, 0.09), "sp_glow_white")
    square = [(4, -4), (4, 4), (-4, 4), (-4, -4)]
    m.add(level(square, 0.018) + level(square, -0.05), [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, i + 4, (i + 1) % 4 + 4, (i + 1) % 4) for i in range(4)], "sp_pad", disc=4.35)
    export("spHullSection", m, c)


def dock_node():
    m, c = Mesh(), Mesh()
    platform(m, c, octagon(9, 9, 4), [(0.8, 0.94, 0.94), (3, 0.5, 0.5), (8, 0.2, 0.2)], stripe="sp_orange", glow="sp_glow_orange")
    revolve(m, [(5.6, -0.05), (5.9, -0.05), (5.9, 0.016), (5.6, 0.016)], "sp_yellow", n=40)
    export("spDockNode", m, c)


def crane():
    """A dock crane: a tower at x = 0 and a boom that carries a hull plate at x = 26"""
    m = Mesh()
    truss(m, (0, 0, -20), 4, 52, 4, "sp_yellow", thick=0.25, brace=0.14)
    m.box((0, 0, 33.4), (5, 4.6, 3), "sp_hull")
    m.box((2.4, 0, 33.8), (0.4, 3.6, 1.5), "sp_canopy")
    boom = T((-8, 0, 36)) @ R(pi / 2, 4, "Y")
    truss(m, (0, 0, 0), 2.2, 42, 3.2, "sp_yellow", thick=0.16, brace=0.1, matrix=boom)
    m.box((-7, 0, 35.4), (4, 3.4, 3), "sp_hull_dark")
    m.tube([(0, 0, 35), (0, 0, 42), (0.2, 0, 42)], 0.3, "sp_yellow", n=6)
    for x in (30, -7):
        m.tube([(0, 0, 42), (x, 0, 37)], 0.07, "sp_metal", n=5)
    for s in (-1, 1):
        m.tube([(26, s * 0.5, 35), (26, s * 3, 20.4)], 0.06, "sp_metal", n=5)
    m.box((26, 0, 20), (5, 8, 0.5), "sp_hull")
    m.box((26, 0, 19.7), (5.2, 1.0, 0.3), "sp_blue")
    light(m, (34, 0, 36), "red", 0.35)
    light(m, (0, 0, 42.2), "red", 0.35)
    for x in (8, 16):
        m.box((x, 0, 34.7), (1.4, 1.4, 0.3), "sp_glow_white")
    export("spCrane", m)


# ---------------------------------------------------------------- background

def planet():
    """A gas giant of 32 m, its rings are a bit see-through"""
    m = Mesh()
    n, rows, r = 72, 36, 16.0
    verts, faces, uvs = [], [], []
    for j in range(rows + 1):
        t = -pi / 2 + pi * j / rows
        for i in range(n + 1):
            a = 2 * pi * i / n
            q = max(cos(t), 0.002) * r
            verts.append((q * cos(a), q * sin(a), r * 0.96 * sin(t)))
    for j in range(rows):
        for i in range(n):
            k = j * (n + 1) + i
            faces.append((k, k + 1, k + n + 2, k + n + 1))
            uvs.append([(i / n, j / rows), ((i + 1) / n, j / rows), ((i + 1) / n, (j + 1) / rows), (i / n, (j + 1) / rows)])
    m.add(verts, faces, "sp_planet", uvs=uvs)
    for a, b in ((20, 24.5), (25.2, 28), (28.4, 29.2)):
        revolve(m, [(a, -0.03), (b, -0.03), (b, 0.03), (a, 0.03)], "sp_planet_ring", n=96)
    export("spPlanet", m)


BUILDS = {
    "spFighter": lambda: fighter("spFighter", True),
    "spFighterFlying": lambda: fighter("spFighterFlying", False),
    "spLink12": lambda: link("spLink12", 12.0),
    "spLink21": lambda: link("spLink21", 21.0),
    "spLink32": lambda: link("spLink32", 32.0),
    "spLink55": lambda: link("spLink55", 55.0),
    "spLink30Up3": lambda: link("spLink30Up3", 30.0, 3.0, 9.0),
    "spLink30Up6": lambda: link("spLink30Up6", 30.0, 6.0, 9.0),
    "spLink35": lambda: link("spLink35", 35.6, 1.5),
}
for build in (jump_ramp, shuttle, hauler, frigate, carrier, hangar, launch_pad, launch_stack, service_platform, landing_pad,
              light_mast, fuel_farm, ring, hub, habitat_ring, jump_arm, hull_frame, hull_section, dock_node, crane, planet):
    BUILDS[build.__name__] = build

if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for name in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(BUILDS):
        BUILDS[name]()
