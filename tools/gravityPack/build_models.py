"""Builds the gravity pack models and exports them as .dae for BeamNG.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/gravityPack/build_models.py [-- <model or function name> ...]
Without names it builds everything. Names are the keys of BUILDS at the bottom.

Everything you drive on has its origin on the driving surface (z = 0), props stand on z = 0.
Collision meshes keep their materials: those decide the grip.
"""
import random
import sys
from collections import Counter
from math import cos, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import skull  # noqa: E402
from meshes import OUT, R, T, Mesh, around, export  # noqa: E402

OUT.mkdir(parents=True, exist_ok=True)

# sizes build_arenas.py relies on
MOON_HUB, MOON_PLATEAU = 26.0, 15.0
ASTEROID = 15.0  # half the size of an asteroid and of the station's deck
CITY, CITY_GAP = 55.0, 24.0  # half the size of a city, and the distance between the two
CAP, CAP_GAP = 32.0, 18.0  # radius of the hourglass caps, and the distance between them
VOLCANO, SUMMIT, POOL = 98.0, 34.0, 10.0
ISLAND, SKULL_ISLAND, SHIP = 14.0, 20.0, 22.0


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


# ---------------------------------------------------------------- shared pieces

# across the edge of a road: (distance from the edge, height), a lip that warns you but lets a pushed car slide off
LIP = [(1.9, 0), (1.3, 0.06), (0.8, 0.15), (0.5, 0.18), (0.25, 0.15), (0.1, 0.05), (0, -0.12)]


def road(m, c, xs, top, w, below, reach, deck, rail, paint, uv):
    """A bridge in one piece with its lips, so nothing flickers or catches cars. below: the underside, from the left edge
    to the right. The lips fade out before reach, and are painted up to `paint` from the edge"""
    rings = []
    for x in xs:
        k = max(0, min(1, (reach - abs(x)) / 2.5))
        k = k * k * (3 - 2 * k)
        side = [(w - d, h * k if h > 0 else h) for d, h in LIP]
        outline = below + side[::-1] + [(-y, h) for y, h in side]
        rings.append([(x, y, top(x) + h) for y, h in outline])
    slopes = [rail if d <= paint else deck for d, _ in LIP[:-1]]
    m.loft(rings, [deck] * (len(below) - 1) + [rail] + slopes[::-1] + [deck] + slopes + [rail], uv=uv)
    c.loft(rings, deck)


def bridge(name, length, rise, deck, rail, width=6.4, posts=None, uv=3.2):
    """A bridge along x, arched up or (negative rise) sagging. The last 4 m are level
    and lie 1.5 cm low, so they tuck in under the edges"""
    m, c = Mesh(), Mesh()
    steps = int(length * 2)

    def top(x):
        return rise * (1 + cos(pi * min(1, abs(x) / (length / 2 - 4)))) / 2 - 0.015

    w, reach = width / 2, length / 2 - 1.8
    road(m, c, [-length / 2 + length * i / steps for i in range(steps + 1)], top, w, [(-w, -0.45), (w, -0.45)], reach, deck, rail, 0.8, uv)
    for s in (-1, 1):
        y = s * (w - 0.15)
        if posts:
            count = max(2, round(2 * reach / 5))
            xs = [-reach + 2 * reach * i / count for i in range(count + 1)]
            for x in xs:
                m.tube([(x, y, top(x) - 0.7), (x, y, top(x) + 1.25)], 0.13, posts, n=8)
                m.ball((x, y, top(x) + 1.3), 0.19, posts, n=8)
            for a, b in zip(xs, xs[1:]):  # ropes hang between the posts
                m.tube([(a + (b - a) * k / 6, y, top(a + (b - a) * k / 6) + 1.2 - 0.35 * sin(pi * k / 6)) for k in range(7)], 0.05, "ga_rope", n=5)
    export(name, m, c)


def ramp(name, length, height, width, deck, trim):
    """Rises along +x, from x = 0"""
    m, c = Mesh(), Mesh()
    steps = 14
    curve = [(length * i / steps, height * (i / steps) ** 1.6) for i in range(steps + 1)]
    for mesh in (m, c):
        mesh.loft([[(x, -width / 2, -1.2), (x, width / 2, -1.2), (x, width / 2, z), (x, -width / 2, z)] for x, z in curve], deck, uv=4)
    for s in (-1, 1):
        y = s * (width / 2 - 0.3)
        y0, y1 = sorted((y - s * 0.3, y + s * 0.34))  # sticks out 4 cm, in line with the deck it would flicker
        m.loft([[(x, y0, z - 0.1), (x, y1, z - 0.1), (x, y1, z + 0.015), (x, y0, z + 0.015)] for x, z in curve[:-1] + [(length + 0.03, height)]], trim, uv=2)
    export(name, m, c)


def loop(name, radius, width, deck, rail, back, ribs):
    """Half a loop: starts at the origin along +x and comes back above it, upside down. You drive on the inside"""
    m, c = Mesh(), Mesh()
    steps = 56
    inner = radius + 0.015  # tucks in 1.5 cm under the floor and above the ceiling

    def path(r, end=0.6):  # a point on the loop at distance r from its middle, with short straight ends
        points = [(-end, radius - r)]
        points += [(r * cos(a), radius + r * sin(a)) for a in (-pi / 2 + pi * i / steps for i in range(steps + 1))]
        return points + [(-end, radius + r)]

    def strip(mesh, r0, r1, y0, y1, mats, uv=4, end=0.6):
        mesh.loft([[(a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1])] for a, b in zip(path(r0, end), path(r1, end))], mats, uv=uv)

    strip(m, inner, inner + 0.6, -width / 2, width / 2, [deck, back, back, back])
    strip(c, inner, inner + 0.6, -width / 2, width / 2, deck)
    for s in (-1, 1):
        y = sorted((s * (width / 2 - 0.35), s * width / 2))
        strip(m, inner - 0.7, inner + 0.1, *sorted((s * (width / 2 - 0.35), s * (width / 2 + 0.04))), rail, end=0.56)  # not in line with the deck, that flickers
        strip(c, inner - 0.7, inner + 0.1, *y, deck)
    for i in range(ribs):
        a = -pi / 2 + pi * (i + 0.5) / ribs
        frame = T((0, 0, radius)) @ R(-a, 4, "Y")
        m.box((inner + 0.85, 0, 0), (0.6, width + 0.6, 0.7), back, matrix=frame)
        m.box((inner - 0.02, 0, 0), (0.05, width * 0.45, 0.35), rail, matrix=frame)
    export(name, m, c)


# ---------------------------------------------------------------- MoonBase

def plateau(name, radius, seed, n=64):
    """A flat topped piece of moon with a soft rim, like a crater"""
    m, c = Mesh(), Mesh()
    rough = wobble(seed)
    low = [(0.12, -13), (0.4, -10.5), (0.66, -7), (0.86, -3.4), (0.97, -1.2)]
    profile = [(k * radius, z * radius / 20) for k, z in low]
    profile += [(radius, 0), (radius - 1.3, 0.4), (radius - 2.6, 0.55), (radius - 3.9, 0.35), (radius - 5.2, 0.0), (radius * 0.4, 0), (0.05, 0)]

    def wave(k, a, r, z):
        return (r * (1 + 0.10 * rough(a, z * 2)), z + 0.7 * rough(a + 1, z)) if k < 4 else (r, z)

    both(m, c, "lathe", profile, "ga_regolith", n=n, wave=wave, uv=9)
    export(name, m, c)


def lander():
    m, c = Mesh(), Mesh()
    m.lathe([(1.9, 1.5), (2.3, 1.8), (2.3, 3.2), (1.9, 3.5)], "ga_foil", n=8)
    m.lathe([(1.2, 3.5), (1.75, 3.9), (1.85, 5.0), (1.3, 5.9), (0.7, 6.2)], "ga_panel", n=10)
    m.lathe([(0.9, 0.6), (0.5, 1.5)], "ga_panel_dark", n=16)
    m.tube([(0.6, 0.6, 6.1), (0.6, 0.6, 7.6)], 0.05, "ga_panel_dark", n=6)
    m.lathe([(0.1, 0), (0.75, 0.35), (0.7, 0.36), (0.05, 0.05)], "ga_panel", n=16, matrix=T((0.6, 0.6, 7.5)) @ R(0.7, 4, "Y"))
    for s in (-1, 1):
        m.box((1.55, s * 0.55, 4.7), (0.25, 0.6, 0.6), "ga_dark", matrix=R(0.05, 4, "Z"))
    for _, a, (x, y) in around(4, 1, pi / 4):
        m.tube([(x * 2.1, y * 2.1, 3.0), (x * 3.7, y * 3.7, 0.25)], 0.14, "ga_foil", n=8)
        m.tube([(x * 2.0, y * 2.0, 1.8), (x * 3.4, y * 3.4, 0.7)], 0.09, "ga_foil", n=6)
        m.lathe([(0.55, 0), (0.6, 0.12), (0.2, 0.25)], "ga_foil", n=14, matrix=T((x * 3.7, y * 3.7, 0)))
    c.lathe([(3.4, -0.2), (3.0, 1.6), (2.3, 3.3), (1.6, 6.0)], "ga_foil", n=12)
    export("gaLander", m, c)


def habitat():
    """A glass dome with a garden, and an airlock"""
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(4.3, -0.3), (4.3, 0.7), (3.9, 0.9)], "ga_panel", n=32)
    m.lathe([(3.7 * cos(a), 0.9 + 3.4 * sin(a)) for a in (pi / 2 * i / 8 for i in range(9))][:-1] + [(0.05, 4.3)], "ga_glass", n=32)
    for _, a, _ in around(8, 1):
        m.tube([(3.75 * cos(t) * cos(a), 3.75 * cos(t) * sin(a), 0.9 + 3.45 * sin(t)) for t in (pi / 2 * i / 8 for i in range(9))], 0.07, "ga_panel", n=6)
    m.lathe([(3.5, 0.9), (3.2, 1.1), (0.1, 1.4)], "ga_palm", n=24)
    for i, a, (x, y) in around(5, 1.9, 0.4):
        m.ball((x, y, 1.9), 0.55 + 0.12 * (i % 2), "ga_palm", n=10)
    m.box((4.7, 0, 1.1), (1.9, 2.0, 2.2), "ga_panel")
    m.box((5.67, 0, 1.0), (0.06, 1.2, 1.7), "ga_neon_cyan")
    c.lathe([(3.9, 0.8), (3.4, 2.6), (1.8, 4.0)], "ga_panel", n=20)
    c.box((4.7, 0, 1.1), (1.9, 2.0, 2.2), "ga_panel")
    export("gaHabitat", m, c)


def rover():
    m, c = Mesh(), Mesh()
    m.box((0, 0, 0.85), (3.1, 1.6, 0.25), "ga_foil")
    m.box((-0.9, 0, 1.25), (0.9, 1.4, 0.6), "ga_panel")
    m.box((0.35, 0, 1.15), (0.6, 1.3, 0.35), "ga_panel_dark")
    m.tube([(1.3, 0.5, 0.95), (1.3, 0.5, 2.5)], 0.05, "ga_panel", n=6)
    m.lathe([(0.06, 0), (0.6, 0.28), (0.56, 0.3), (0.05, 0.06)], "ga_foil", n=18, matrix=T((1.3, 0.5, 2.5)) @ R(0.9, 4, "Y"))
    for x in (-1.15, 1.15):
        for y in (-1.0, 1.0):
            m.lathe([(0.5, -0.17), (0.55, -0.1), (0.55, 0.1), (0.5, 0.17)], "ga_panel_dark", n=18, matrix=T((x, y, 0.55)) @ R(pi / 2, 4, "X"))
    c.box((0, 0, 0.75), (3.5, 2.3, 1.5), "ga_panel")
    export("gaRover", m, c)


def solar_array():
    m, c = Mesh(), Mesh()
    m.tube([(0, 0, -0.3), (0, 0, 2.6)], 0.16, "ga_panel", n=10)
    tilt = T((0, 0, 2.7)) @ R(radians(35), 4, "Y")
    for s in (-1, 1):
        m.box((0, s * 1.75, 0), (2.4, 3.1, 0.1), "ga_solar", matrix=tilt, uv=2.4)
    m.tube([(0, -3.35, 0), (0, 3.35, 0)], 0.09, "ga_panel", n=8, matrix=tilt)
    c.box((0, 0, 1.2), (0.6, 0.6, 3.0), "ga_panel")
    export("gaSolarArray", m, c)


def flag():
    m = Mesh()
    m.tube([(0, 0, -0.3), (0, 0, 4.6)], 0.06, "ga_panel", n=8)
    m.tube([(0, 0, 4.5), (2.5, 0, 4.5)], 0.035, "ga_panel", n=6)
    m.loft([[(x, y - 0.02, 2.9), (x, y + 0.02, 2.9), (x, y + 0.02, 4.47), (x, y - 0.02, 4.47)]
            for x, y in ((2.5 * i / 12, 0.09 * sin(i * 1.1)) for i in range(13))], "ga_neon_pink")
    m.box((1.25, 0, 3.7), (0.7, 0.26, 0.7), "ga_panel", matrix=T((0, 0, 0)))
    export("gaFlag", m)


def earth():
    m = Mesh()
    n, rows, r = 64, 32, 13.0
    verts, faces, uvs = [], [], []
    for j in range(rows + 1):
        t = -pi / 2 + pi * j / rows
        for i in range(n + 1):
            a = 2 * pi * i / n
            q = max(cos(t), 0.002) * r
            verts.append((q * cos(a), q * sin(a), r * sin(t)))
    for j in range(rows):
        for i in range(n):
            k = j * (n + 1) + i
            faces.append((k, k + 1, k + n + 2, k + n + 1))
            uvs.append([(i / n, j / rows), ((i + 1) / n, j / rows), ((i + 1) / n, (j + 1) / rows), (i / n, (j + 1) / rows)])
    m.add(verts, faces, "ga_earth", uvs=uvs)
    export("gaEarth", m)


# ---------------------------------------------------------------- AsteroidBelt

def asteroid(name, seed):
    """Square with round corners seen from above, so a car floating in straight finds a wide edge"""
    m, c = Mesh(), Mesh()
    rough = wobble(seed)
    r = ASTEROID
    profile = [(0.08 * r, -15), (0.35 * r, -13), (0.62 * r, -9.5), (0.84 * r, -5.5), (0.97 * r, -2.2),
               (r, -0.5), (r - 0.4, -0.08), (r - 0.9, 0), (0.45 * r, 0), (0.05, 0)]  # flat up to the edge, so cars do not dive off

    def wave(k, a, q, z):
        square = (abs(cos(a)) ** 4 + abs(sin(a)) ** 4) ** -0.25
        if k < 5:
            return q * (1 + (square - 1) * q / r) * (1 + 0.16 * rough(a, z * 0.6)), z + 1.6 * rough(a + 2, z)
        return q * (1 + (square - 1) * min(1, q / r)), z

    both(m, c, "lathe", profile, "ga_asteroid", n=64, wave=wave, uv=10)
    pick = random.Random(seed)
    for k in range(5):  # crystals grow out of the sides, out of reach
        a = pick.random() * 6.3
        for _ in range(4):
            b, z = a + pick.uniform(-0.18, 0.18), pick.uniform(-7, -4)
            size = pick.uniform(1.4, 3.0)
            tilt = R(b, 4, "Z") @ T((r * 0.72, 0, z)) @ R(radians(pick.uniform(70, 110)), 4, "Y")
            m.lathe([(0.32 * size / 2, 0), (0.42 * size / 2, size * 1.2), (0.02, size * 1.9)], "ga_crystal", n=6, matrix=tilt)
    export(name, m, c)


def boulder():
    m = Mesh()
    rough = wobble(5)
    m.lathe([(max(0.05, sin(pi * i / 10)) * 2.2, -cos(pi * i / 10) * 1.7) for i in range(11)], "ga_asteroid", n=20,
            wave=lambda k, a, r, z: (r * (1 + 0.22 * rough(a, z)), z + 0.3 * rough(a + 1, z)), uv=5)
    export("gaBoulder", m)


def station():
    """The deck of a wrecked space station, with its reactor still running in the middle"""
    m, c = Mesh(), Mesh()
    r, cut = ASTEROID, 5.0

    def octagon(h, z, k=cut):
        return [(h, -h + k, z), (h, h - k, z), (h - k, h, z), (-h + k, h, z), (-h, h - k, z), (-h, -h + k, z), (-h + k, -h, z), (h - k, -h, z)]

    both(m, c, "loft", [octagon(r - 0.6, -1.6), octagon(r, -0.5), octagon(r - 0.5, 0)], "ga_panel", uv=6)
    m.loft([octagon(r - 0.5, -0.05), octagon(r - 0.5, 0.012)], "ga_hazard", uv=3)
    m.loft([octagon(r - 1.7, -0.05), octagon(r - 1.7, 0.024)], "ga_panel", uv=6)
    m.loft([octagon(7, -7, 3), octagon(11, -1.6, 4)], "ga_panel_dark", uv=5)
    m.lathe([(2.0, -12), (3.4, -9), (3.4, -7)], "ga_panel_dark", n=16)
    m.lathe([(1.8, -13.5), (2.1, -12)], "ga_neon_cyan", n=16)
    m.lathe([(2.4, 0), (2.4, 0.7), (1.8, 1.0)], "ga_hazard", n=20, uv=2)
    m.lathe([(1.25, 1.0), (1.25, 5.0)], "ga_neon_cyan", n=20)
    for _, a, (x, y) in around(4, 1.7):
        m.tube([(x, y, 0.8), (x, y, 5.2)], 0.16, "ga_panel_dark", n=8)
    m.lathe([(1.9, 5.0), (2.2, 5.4), (0.7, 6.4)], "ga_panel_dark", n=20)
    c.lathe([(2.4, -0.3), (2.4, 0.7), (1.9, 1.0), (1.9, 6.0)], "ga_panel", n=16)
    export("gaStation", m, c)


def station_ring():
    """A broken habitat ring that drifts above the station"""
    m = Mesh()
    start, stop, n = radians(20), radians(318), 60
    rings = []
    for i in range(n + 1):
        a = start + (stop - start) * i / n
        rings.append([((24 + 2.1 * cos(t)) * cos(a), (24 + 2.1 * cos(t)) * sin(a), 2.1 * sin(t)) for t in (2 * pi * k / 12 for k in range(12))])
    m.loft(rings, "ga_panel", uv=5)
    for i in range(22):
        a = start + (stop - start) * (i + 0.5) / 22
        m.box((24 + 2.1, 0, 0), (0.12, 2.2, 0.8), "ga_neon_yellow" if i % 5 else "ga_dark", matrix=R(a, 4, "Z"))
    for a in (radians(45), radians(135), radians(225)):
        m.tube([(cos(a) * 3, sin(a) * 3, 0), (cos(a) * 22, sin(a) * 22, 0)], 0.5, "ga_panel_dark", n=10)
    m.lathe([(2.2, -3.2), (3.2, -2.2), (3.2, 2.2), (2.2, 3.2)], "ga_panel", n=20)
    for s, bend in ((-1, 0.0), (1, 0.35)):  # solar wings, one of them bent
        frame = T((0, 0, 3.2)) @ R(bend, 4, "X")
        m.tube([(0, 0, 0), (0, s * 17, 0.0)], 0.22, "ga_panel_dark", n=8, matrix=frame)
        for i in range(4):
            m.box((0, s * (5 + i * 3.4), 0), (7.5, 3.0, 0.12), "ga_solar", matrix=frame, uv=3)
    export("gaStationRing", m)


# ---------------------------------------------------------------- MirrorCity

def city():
    """One of the two cities. It looks the same after half a turn around x, so it also fits the ceiling"""
    m, c = Mesh(), Mesh()
    h = CITY
    square = lambda s, z: [(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)]
    m.loft([square(h - 2.5, -3.2), square(h, -1.4), square(h, 0)], ["ga_concrete"] * 4 + ["ga_asphalt"], uv=7)
    c.loft([square(h - 2.5, -3.2), square(h, -1.4), square(h, 0)], "ga_asphalt")
    for z in (-0.5, -0.9):  # neon band around the edge
        color = "ga_neon_pink" if z == -0.5 else "ga_neon_cyan"
        m.loft([square(h + 0.06, z - 0.1), square(h + 0.06, z + 0.1)], color)

    def paint(x, y, wide, long, color):
        m.box((x, y, 0.0), (wide, long, 0.03), color)

    for s in (-1, 1):
        for along in range(-4, 5):  # lane markings: the ring road and the cross
            if abs(along) != 4 or True:
                paint(s * 43, along * 9.5, 0.3, 4.2, "ga_neon_yellow")
                paint(along * 9.5, s * 43, 4.2, 0.3, "ga_neon_yellow")
        for k in range(3):
            paint(0, s * (15 + k * 9), 0.3, 4.2, "ga_neon_yellow")
            paint(s * (15 + k * 9), 0, 4.2, 0.3, "ga_neon_yellow")
        for k in range(3):  # arrows towards the curved walls
            for t in (-1, 1):
                frame = R(0 if s > 0 else pi, 4, "Z")
                for turn in (0, pi / 2):
                    m.box((48 + k * 2, t * 1.4, 0), (0.45, 3.6, 0.04), "ga_neon_cyan", matrix=R(turn, 4, "Z") @ frame @ T((0, 0, 0)) @ T((48 + k * 2, t * 1.4, 0)) @ R(t * 0.6, 4, "Z") @ T((-48 - k * 2, -t * 1.4, 0)))
    for r0, color in ((9.0, "ga_neon_pink"), (5.5, "ga_neon_cyan")):  # rings on the central square
        n = 64
        ring = lambda r, z: [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for i in range(n)]
        verts = ring(r0, 0.015) + ring(r0 + 0.35, 0.015) + ring(r0 + 0.35, -0.05) + ring(r0, -0.05)
        faces = [(k * n + i, k * n + (i + 1) % n, ((k + 1) % 4) * n + (i + 1) % n, ((k + 1) % 4) * n + i) for k in range(4) for i in range(n)]
        m.add(verts, faces, color)

    def tower(x, y, w, d, height, wall, color, crown=None):
        m.box((x, y, height / 2), (w, d, height), ["ga_windows_" + wall] * 4 + ["ga_concrete"], uv=8)
        c.box((x, y, height / 2 - 0.2), (w + 0.1, d + 0.1, height + 0.4), "ga_concrete")
        for z in (0.35, height):
            m.box((x, y, z), (w + 0.3, d + 0.3, 0.22), color)
        if crown:
            m.box((x, y, height + 0.7), (w * 0.5, d * 0.5, 1.4), "ga_concrete")
            m.box((x, y, height + 1.45), (w * 0.52, d * 0.52, 0.15), color)

    for sx in (-1, 1):
        for sy in (-1, 1):  # four blocks of three towers, turned so half a turn gives the same city
            k = sx * sy
            m.box((sx * 23, sy * 23, 0.0), (21, 21, 0.1), "ga_concrete")
            tower(sx * 19, sy * 19, 9, 9, 9.0, "cool" if k > 0 else "warm", "ga_neon_pink" if k > 0 else "ga_neon_cyan", True)
            tower(sx * 28.5, sy * 18, 7, 7, 6.0, "warm" if k > 0 else "cool", "ga_neon_yellow")
            tower(sx * 18, sy * 28.5, 7, 7, 7.2, "warm" if k > 0 else "cool", "ga_neon_yellow")
            tower(sx * 28.5, sy * 28.5, 5, 5, 4.2, "cool", "ga_neon_cyan")
            for lx, ly in ((36, 14), (14, 36)):  # street lights
                x, y = sx * lx, sy * ly
                m.tube([(x, y, 0), (x, y, 4.6)], 0.12, "ga_concrete", n=8)
                m.ball((x, y, 4.8), 0.42, "ga_neon_pink", n=12)
                c.tube([(x, y, -0.2), (x, y, 4.6)], 0.2, "ga_concrete", n=6)
    export("gaCity", m, c)


def portal():
    """Floats halfway between the cities, where gravity turns around"""
    m = Mesh()
    for r, color, tilt in ((5.0, "ga_neon_pink", 0.0), (4.1, "ga_neon_cyan", 0.5), (3.2, "ga_neon_yellow", 1.05)):
        m.tube([(r * cos(a), r * sin(a), 0) for a in (2 * pi * i / 48 for i in range(49))], 0.16, color, n=8, matrix=R(tilt, 4, "X"))
    m.ball((0, 0, 0), 1.3, "ga_crystal", n=24)
    export("gaPortal", m)


def billboard():
    m = Mesh()
    m.box((0, 0, 0), (0.5, 15, 8), "ga_concrete")
    for s in (-1, 1):
        m.box((s * 0.28, 0, 0), (0.06, 14.2, 7.2), "ga_windows_cool", uv=14)
        for i, color in enumerate(("ga_neon_pink", "ga_neon_cyan", "ga_neon_yellow")):
            m.box((s * 0.36, 0, 2.0 - i * 2.0), (0.08, 11 - i * 2.4, 0.7), color)
    for y in (-7.4, 7.4):
        m.box((0, y, 0), (0.7, 0.3, 8.3), "ga_neon_pink")
    export("gaBillboard", m)


# ---------------------------------------------------------------- Hourglass

def hour_cap():
    m, c = Mesh(), Mesh()
    r = CAP
    m.lathe([(r, -0.35), (r, 0)], "ga_walnut", n=96, disc=r)
    m.lathe([(r - 4, -4.2), (r - 2.6, -3.6), (r - 2.2, -2.6), (r - 0.4, -2.0), (r + 0.25, -1.3), (r, -0.35)], "ga_wood", n=96, uv=5)
    m.lathe([(r + 0.05, -0.62), (r + 0.3, -0.5), (r + 0.3, -0.3), (r + 0.02, -0.18)], "ga_brass", n=96)
    c.lathe([(r - 4, -4.2), (r - 0.4, -2.0), (r, -0.6), (r, 0)], "ga_walnut", n=96)
    export("gaHourCap", m, c)


def hour_glass():
    m, c = Mesh(), Mesh()
    h = CAP_GAP
    half = [(8.6, 0.5), (9.0, 2.0), (8.8, 3.8), (7.6, 5.6), (4.6, 7.2), (1.8, 8.3), (1.1, h / 2)]
    glass = half + [(r, h - z) for r, z in half[-2::-1]]
    m.lathe(glass, "ga_glass", n=48)
    m.lathe([(8.2, 0.5), (8.5, 2.0), (7.6, 2.9), (4.0, 4.4), (0.3, 6.2)], "ga_sand", n=40, uv=5)
    m.lathe([(0.75, h / 2), (1.5, h - 8.4), (4.2, h - 7.2), (7.0, h - 5.8), (7.6, h - 5.0), (3.5, h - 5.6), (0.2, h - 6.4)], "ga_sand", n=40, uv=5)
    m.tube([(0, 0, 6.0), (0, 0, h / 2 + 0.3)], 0.22, "ga_sand", n=10)
    for z in (0, h - 0.6):
        m.lathe([(9.8, z), (9.9, z + 0.1), (9.9, z + 0.5), (9.8, z + 0.6)], "ga_brass", n=64)
    m.lathe([(1.4, h / 2 - 0.35), (1.75, h / 2 - 0.2), (1.75, h / 2 + 0.2), (1.4, h / 2 + 0.35)], "ga_brass", n=32)
    c.lathe([(9.9, -0.2), (9.9, 0.6), *half[1:], *[(r, h - z) for r, z in half[-2:0:-1]], (9.9, h - 0.6), (9.9, h + 0.2)], "ga_brass", n=32)
    export("gaHourGlass", m, c)


def hour_pillar():
    m, c = Mesh(), Mesh()
    h = CAP_GAP
    for z, turned in ((0, False), (h, True)):
        s = -1 if turned else 1
        rings = [(1.15, z), (1.15, z + s * 0.5), (0.85, z + s * 0.9), (0.95, z + s * 1.5), (0.6, z + s * 1.9)]
        m.lathe(rings[::s], "ga_brass", n=24)
    n, steps = 24, 60
    rows = []
    for i in range(steps + 1):
        z = 1.8 + (h - 3.6) * i / steps
        rows.append([((0.58 + 0.13 * cos(4 * a - z * 1.6)) * cos(a), (0.58 + 0.13 * cos(4 * a - z * 1.6)) * sin(a), z) for a in (2 * pi * k / n for k in range(n))])
    m.loft(rows, "ga_wood")
    c.lathe([(1.15, -0.2), (1.15, 0.6), (0.75, 1.6), (0.75, h - 1.6), (1.15, h - 0.6), (1.15, h + 0.2)], "ga_brass", n=12)
    export("gaHourPillar", m, c)


def gear():
    m = Mesh()
    teeth, r = 18, 9.0
    outline = []
    for i in range(teeth):
        for off, k in ((-0.32, 0.88), (-0.2, 1.0), (0.2, 1.0), (0.32, 0.88)):
            a = 2 * pi * (i + off) / teeth
            outline.append((cos(a) * r * k, sin(a) * r * k))
    n = len(outline)
    hole = [(cos(2 * pi * (i - 1.5) / n) * r * 0.62, sin(2 * pi * (i - 1.5) / n) * r * 0.62) for i in range(n)]
    verts = [(x, y, z) for ring, z in ((outline, -0.6), (outline, 0.6), (hole, 0.6), (hole, -0.6)) for x, y in ring]
    faces = [(k * n + i, k * n + (i + 1) % n, ((k + 1) % 4) * n + (i + 1) % n, ((k + 1) % 4) * n + i) for k in range(4) for i in range(n)]
    m.add(verts, faces, "ga_brass", uv=4)
    for i in range(5):
        a = 2 * pi * i / 5
        m.box((r * 0.36, 0, 0), (r * 0.6, 1.1, 0.7), "ga_brass", matrix=R(a, 4, "Z"))
    m.lathe([(1.9, -0.9), (1.9, 0.9)], "ga_brass", n=32)
    m.lathe([(0.9, -1.0), (0.9, 1.0)], "ga_wood", n=24)
    export("gaGear", m)


# ---------------------------------------------------------------- VolcanoClimb

def volcano_section(t, seed=3):
    """Heights along a line from the edge to the pool, t = 0..1 for half a turn: (points, material per side).
    Two roads wind up around each other. In half a turn each comes 20 m closer to the middle and half the height up,
    so the end of a half (t = 1) is the start of the next one."""
    half = SUMMIT / 2
    rough = wobble(seed)
    points, mats = [(VOLCANO, 0.0)], []

    def flat(r, z, mat="ga_ash"):
        points.append((r, z))
        mats.append(mat)

    def cliff(r, z):
        r0, z0 = points[-1]
        k = min(1, (r0 - r) / 9)
        for f in (0.3, 0.65):
            points.append((r0 + (r - r0) * f + k * 1.1 * rough(t * pi * 6, z0 + f * 9), z0 + (z - z0) * f))
            mats.append("ga_basalt")
        flat(r, z, "ga_basalt")

    flat(79.5 - 11 * t, 0)
    cliff(79.5 - 20 * t, half * t) if t > 0 else [flat(79.5, 0) for _ in range(3)]
    flat(68.5 - 20 * t, half * t)
    cliff(59.5 - 20 * t, half + half * t)
    flat(48.5 - 20 * t, half + half * t)
    cliff(39.5 - 11 * t, SUMMIT) if t < 1 else [flat(28.5, SUMMIT) for _ in range(3)]
    flat(POOL + 1.2, SUMMIT)
    flat(POOL, SUMMIT - 1.0, "ga_basalt")
    flat(POOL, SUMMIT - 5, "ga_basalt")
    for r, z in ((58, -13), (84, -8), (95, -3)):
        points.append((r + 2.5 * rough(t * pi * 2, z), z + rough(t * pi * 2 + 2, z)))
        mats.append("ga_basalt")
    return points, mats + ["ga_basalt"]


def volcano():
    """Half of the volcano, the other half is the same one turned around"""
    m, c = Mesh(), Mesh()
    steps = 100
    ring = lambda t, over=0.0: [(r * cos(pi * t + over), r * sin(pi * t + over), z) for r, z in volcano_section(t)[0]]
    mats = volcano_section(0.5)[1]
    rows = [ring(i / steps) for i in range(steps + 1)]
    m.loft(rows, mats, uv=11)
    c.loft(rows, mats)
    for t in (0.14, 0.33, 0.52, 0.71, 0.9):  # lava runs down the cliffs, between the roads
        for first in (1, 5, 9):  # where the three cliffs start in the section
            width = 0.012 if first == 1 else 0.02
            a, b = volcano_section(t - width)[0], volcano_section(t + width)[0]
            if a[first][0] - a[first + 3][0] < 2:
                continue
            strips = []
            for k in range(4):
                (r0, z0), (r1, z1) = a[first + k], b[first + k]
                for r, z, s in ((r0, z0, -1), (r1, z1, 1)):
                    angle = pi * (t + s * width * (0.65 + 0.35 * (k % 2)))
                    lift = 0.35 if 0 < k < 3 else 0.05
                    strips.append(((r + lift) * cos(angle), (r + lift) * sin(angle), z + 0.03))
                    strips.append(((r - 0.6) * cos(angle), (r - 0.6) * sin(angle), z - 0.6))
            faces = []
            for k in range(3):
                i, j = k * 4, k * 4 + 4
                faces += [(i, i + 2, j + 2, j), (i + 1, j + 1, j + 3, i + 3), (i, j, j + 1, i + 1), (i + 2, i + 3, j + 3, j + 2)]
            m.add(strips, faces + [(0, 1, 3, 2), (12, 14, 15, 13)], "ga_lava", uv=5)
    export("gaVolcano", m, c)


def lava_pool():
    m, c = Mesh(), Mesh()
    z = SUMMIT - 3
    m.lathe([(POOL + 0.4, z - 0.6), (POOL + 0.4, z)], "ga_lava", n=48, uv=9)
    c.lathe([(POOL + 0.4, z - 1.6), (POOL + 0.4, z - 1.0)], "ga_lava", n=32)
    export("gaLavaPool", m, c)


def eruption():
    """Glowing rocks and a column of smoke above the crater"""
    m = Mesh()
    pick = random.Random(79)
    for i in range(34):
        a, k = pick.random() * 6.3, pick.random()
        r = 1 + 9 * k * pick.random()
        m.ball((r * cos(a), r * sin(a), 12 + 20 * (1 - k) + pick.random() * 4), pick.uniform(0.25, 0.8), "ga_lava", n=8)
    m.lathe([(2.2, 0), (1.2, 4), (0.8, 9), (1.3, 13), (0.1, 16)], "ga_lava", n=16, uv=4)
    for i in range(26):
        k = i / 25
        r = 2 + 9 * k
        a = i * 2.4
        spread = 1.5 + 7 * k
        m.ball((spread * cos(a) + 9 * k * k, spread * sin(a), 24 + 34 * k), r * pick.uniform(0.6, 0.85), "ga_smoke", n=14, scale=(1, 1, 0.8))
    export("gaEruption", m)


def basalt_columns():
    m, c = Mesh(), Mesh()
    pick = random.Random(4)
    for x, y in ((0, 0), (1.15, 0), (-1.15, 0), (0.57, 1), (-0.57, 1), (0.57, -1), (-0.57, -1), (1.72, 1), (-1.72, -1)):
        both(m, c, "lathe", [(0.66, -0.6), (0.66, pick.uniform(1.2, 4.4))], "ga_basalt", n=6, uv=3)
        for mesh in (m, c):
            verts = mesh.bm.verts[:]
            for v in verts[-12:]:
                v.co += Vector((x, y, 0))
    export("gaColumns", m, c)


# ---------------------------------------------------------------- PirateCove

def isle(name, radius, seed, top="ga_sand"):
    m, c = Mesh(), Mesh()
    rough = wobble(seed)
    profile = [(0.3 * radius, -10), (0.62 * radius, -7.5), (0.88 * radius, -3.5), (radius, -0.8), (radius, 0)]

    def wave(k, a, r, z):
        return (r * (1 + 0.09 * rough(a, z)), z + 0.8 * rough(a + 1, z)) if k < 3 else (r, z)

    both(m, c, "lathe", profile, ["ga_basalt"] * 3 + [top, "ga_basalt", top], n=56, wave=wave, uv=7)
    m.lathe([(radius + 2.6, -5.02), (radius + 2.4, -4.9)], "ga_bone", n=48, wave=lambda k, a, r, z: (r + 0.8 * rough(a), z))  # surf
    export(name, m, c)


def skull_rock():
    """Sculpted in skull.py. The collision mesh is a coarse copy without the teeth"""
    m, c = Mesh(), Mesh()
    for mesh, step, rough, triangles in ((m, 0.08, True, 16000), (c, 0.2, False, 700)):
        verts, faces = skull.surface(step, rough)
        data = bpy.data.meshes.new("skull")
        data.from_pydata(verts.tolist(), [], faces.tolist())
        obj = bpy.data.objects.new("skull", data)
        bpy.context.scene.collection.objects.link(obj)
        less = obj.modifiers.new("less", "DECIMATE")
        less.ratio = triangles / (2 * len(faces))
        slim = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        verts = [tuple(p.co) for p in slim.vertices]
        faces = [tuple(p.vertices) for p in slim.polygons]
        same = Counter(frozenset(f) for f in faces)
        faces = [f for f in faces if same[frozenset(f)] == 1]  # thin spots can collapse into a face and its back
        bpy.data.objects.remove(obj, do_unlink=True)
        uvs = []
        for f in faces:
            u, w = skull.texture_place([verts[i] for i in f])
            if u.max() - u.min() > 0.5:  # crosses the seam at the back
                u = np.where(u < 0.5, u + 1, u)
            uvs.append(list(zip(u.tolist(), w.tolist())))
        middles = [[sum(verts[i][k] for i in f) / len(f) for k in range(3)] for f in faces]
        mesh.add(verts, faces, ["ga_dark" if skull.in_throat(p) else "ga_skull" for p in middles], uvs=uvs)
    export("gaSkullRock", m, c, sharp=radians(70))


def palm():
    m, c = Mesh(), Mesh()
    trunk = [(1.5 * (k / 8) ** 2, 0, 6.6 * k / 8 - 0.3) for k in range(9)]
    m.tube(trunk, [0.34 - 0.018 * k for k in range(9)], "ga_wood", n=10)
    for k in range(1, 8):
        m.tube([(trunk[k][0], 0, trunk[k][2] - 0.06), (trunk[k][0], 0, trunk[k][2] + 0.06)], 0.36 - 0.016 * k, "ga_hull", n=10)
    for i in range(9):
        a = 2 * pi * i / 9 + 0.2
        rows = []
        for k in range(9):
            q = k / 8
            r, z, w = 3.4 * q, 0.9 * sin(pi * q * 0.75) - 1.9 * q * q, 0.55 * sin(pi * min(1, q * 0.86 + 0.12)) + 0.02
            rows.append([(r, -w, z - w * 0.45), (r, 0, z + 0.03), (r, w, z - w * 0.45), (r, 0, z - 0.04)])
        m.loft(rows, "ga_palm", matrix=T(trunk[-1]) @ R(a, 4, "Z"))
    for i, a, (x, y) in around(3, 0.35):
        m.ball((1.5 + x, y, 6.0), 0.24, "ga_hull", n=10)
    c.tube(trunk[:7], 0.35, "ga_wood", n=6)
    export("gaPalm", m, c)


def chest():
    m, c = Mesh(), Mesh()
    m.box((0, 0, 0.6), (2.6, 1.6, 1.2), "ga_hull", uv=2)
    for x in (-1.1, 0, 1.1):
        m.box((x, 0, 0.62), (0.2, 1.68, 1.26), "ga_brass")
    lid = T((0, 0.8, 1.2)) @ R(radians(-62), 4, "X")
    m.loft([[(x, -0.8 + 0.8 * cos(a), 0.62 * sin(a)) for a in (pi * k / 8 for k in range(9))] for x in (-1.3, 1.3)], "ga_hull", matrix=lid, uv=2)
    m.ball((0, 0, 1.15), 1.0, "ga_foil", n=20, scale=(1.15, 0.68, 0.5))
    pick = random.Random(8)
    for _ in range(26):
        a, r = pick.random() * 6.3, 1.5 + pick.random() * 1.3
        m.lathe([(0.2, 0), (0.2, 0.06)], "ga_foil", n=10, matrix=T((r * cos(a) * 1.1, r * sin(a), 0.01)))
    c.box((0, 0, 0.8), (2.7, 1.7, 1.8), "ga_hull")
    export("gaChest", m, c)


def fort_tower():
    m, c = Mesh(), Mesh()
    both(m, c, "lathe", [(2.3, -0.4), (1.9, 0.8), (1.8, 4.6), (2.2, 5.0), (2.2, 5.5)], "ga_blocks", n=20, uv=4)
    for _, a, (x, y) in around(8, 2.0):
        m.box((2.0, 0, 5.85), (0.4, 0.8, 0.7), "ga_blocks", matrix=R(a, 4, "Z"))
    m.tube([(0, 0, 5.4), (0, 0, 10)], 0.09, "ga_wood", n=8)
    sheet(m, T((0, 1.55, 8.9)), 3.0, 2.0, 0.12)
    m.tube([(0.6, 0, 4.1), (3.0, 0, 4.3)], [0.42, 0.3], "ga_dark", n=12)
    export("gaFortTower", m, c)


def sheet(m, matrix, width, height, bulge):
    """A flag or sail in the y-z plane, with the skull readable from both sides"""
    n = 10
    verts, faces, uvs = [], [], []
    for s in (-1, 1):
        for j in range(n + 1):
            for i in range(n + 1):
                u, v = i / n, j / n
                verts.append((bulge * sin(pi * u) * sin(pi * (0.15 + 0.7 * v)) + s * 0.02, (u - 0.5) * width, (v - 0.5) * height))
    size = (n + 1) ** 2
    for j in range(n):
        for i in range(n):
            k = j * (n + 1) + i
            quad = (k, k + 1, k + n + 2, k + n + 1)
            uv = [((i + a) / n, (j + b) / n) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            faces += [quad, tuple(q + size for q in quad[::-1])]
            uvs += [[(1 - u, v) for u, v in uv], uv[::-1]]
    edge = [i for i in range(n + 1)] + [(j + 1) * (n + 1) - 1 for j in range(1, n + 1)] + [n * (n + 1) + i for i in range(n - 1, -1, -1)] + [j * (n + 1) for j in range(n - 1, 0, -1)]
    for a, b in zip(edge, edge[1:] + edge[:1]):
        faces.append((b, a, a + size, b + size))
        uvs.append([(0.01, 0.01)] * 4)
    m.add(verts, faces, "ga_sail", uvs=uvs, matrix=matrix)


def galleon():
    """Lies along x. The deck is flat and open at both ends, where the bridges start"""
    m, c = Mesh(), Mesh()
    n = 28

    def half(x):
        return 7.0 * (1 - 0.42 * abs(x / SHIP) ** 4)

    xs = [-SHIP + 2 * SHIP * i / n for i in range(n + 1)]
    rows = []
    for x in xs:
        w, lift = half(x), 1.6 * (abs(x) / SHIP) ** 3
        rows.append([(x, -w, 0), (x, w, 0), (x, w * 1.03, -1.6), (x, w * 0.8, -4.2 + lift), (x, w * 0.25, -6.4 + lift * 1.6),
                     (x, -w * 0.25, -6.4 + lift * 1.6), (x, -w * 0.8, -4.2 + lift), (x, -w * 1.03, -1.6)])
    both(m, c, "loft", rows, ["ga_planks"] + ["ga_hull"] * 7, uv=4)
    for s in (-1, 1):
        for x0, x1 in ((-SHIP + 1.5, -4.5), (4.5, SHIP - 1.5)):  # the railing has a gap in the middle, to be pushed through
            line = [x0 + (x1 - x0) * i / 10 for i in range(11)]
            band = lambda low, high, out, thick: [[(x, s * (half(x) + out), low), (x, s * (half(x) + out - thick), low), (x, s * (half(x) + out - thick), high), (x, s * (half(x) + out), high)] for x in line]
            m.loft(band(-0.6, 0.85, 0.12, 0.35), "ga_hull", uv=3)
            m.loft(band(0.85, 1.0, 0.2, 0.5), "ga_brass", uv=3)
            c.loft(band(-0.6, 1.0, 0.12, 0.35), "ga_hull")
        m.loft([[(x, s * half(x) * 1.035, z) for z in (-1.75, -1.45)] + [(x, s * half(x) * 0.98, z) for z in (-1.45, -1.75)] for x in (x * 1.002 for x in xs)], "ga_brass")
        for x in (-15, -10.5, -6, 6, 10.5, 15):  # gun ports
            w = half(x)
            m.box((x, s * w * 1.0, -2.6), (1.5, 0.7, 1.2), "ga_dark")
            m.tube([(x, s * (w - 0.6), -2.6), (x, s * (w + 1.5), -2.5)], [0.36, 0.27], "ga_dark", n=12)
    for x, tall in ((-9.5, 21), (9.5, 24)):
        m.tube([(x, 0, -0.5), (x, 0, tall)], [0.48, 0.2], "ga_wood", n=12)
        c.lathe([(0.55, -0.5), (0.5, 9)], "ga_wood", n=10, matrix=T((x, 0, 0)))
        for z, wide, high in ((10.2, 12.5, 7.4), (17.4, 8.6, 5.0)):
            for zz in (z - high / 2, z + high / 2):
                m.tube([(x + 0.35, -wide / 2 - 0.5, zz), (x + 0.35, wide / 2 + 0.5, zz)], 0.15, "ga_wood", n=8)
            sheet(m, T((x + 0.4, 0, z)), wide, high, 1.6)
        m.lathe([(0.6, tall - 2.6), (1.15, tall - 2.4), (1.25, tall - 1.5)], "ga_hull", n=14, matrix=T((x, 0, 0)))
        sheet(m, T((x, 1.0, tall + 0.1)), 1.9, 1.2, 0.1)
        for s in (-1, 1):
            for dx in (-3.6, 3.6):
                m.tube([(x + dx, s * half(x + dx), 0.9), (x, 0, tall - 2.8)], 0.05, "ga_rope", n=5)
    for x in (-SHIP + 1.2, SHIP - 1.2):
        for s in (-1, 1):
            m.tube([(x, s * half(x), -0.3), (x, s * half(x), 2.0)], 0.12, "ga_brass", n=8)
            m.ball((x, s * half(x), 2.3), 0.42, "ga_neon_yellow", n=12)
    export("gaGalleon", m, c)


def sea():
    m = Mesh()
    m.lathe([(116, -0.4), (118, -0.2), (118, 0)], "ga_water", n=96)
    export("gaSea", m)


BUILDS = {
    "gaMoonHub": lambda: plateau("gaMoonHub", MOON_HUB, 1, 80),
    "gaMoonPlateauA": lambda: plateau("gaMoonPlateauA", MOON_PLATEAU, 2),
    "gaMoonPlateauB": lambda: plateau("gaMoonPlateauB", MOON_PLATEAU, 7),
    "gaCauseway17": lambda: bridge("gaCauseway17", 17.4, 0.5, "ga_panel", "ga_hazard", width=7),
    "gaCauseway29": lambda: bridge("gaCauseway29", 29.4, 0.9, "ga_panel", "ga_hazard", width=7),
    "gaMoonRamp": lambda: ramp("gaMoonRamp", 11, 1.7, 7, "ga_panel", "ga_hazard"),
    "gaAsteroidA": lambda: asteroid("gaAsteroidA", 11),
    "gaAsteroidB": lambda: asteroid("gaAsteroidB", 23),
    "gaCityLoop": lambda: loop("gaCityLoop", CITY_GAP / 2, 16, "ga_asphalt", "ga_neon_cyan", "ga_concrete", 9),
    "gaHourLoop": lambda: loop("gaHourLoop", CAP_GAP / 2, 12, "ga_brass_plate", "ga_brass", "ga_wood", 7),
    "gaIsle": lambda: isle("gaIsle", ISLAND, 31),
    "gaFortIsle": lambda: isle("gaFortIsle", ISLAND, 32, "ga_blocks"),
    "gaSkullIsle": lambda: isle("gaSkullIsle", SKULL_ISLAND, 33),
    "gaRopeBridge33": lambda: bridge("gaRopeBridge33", 33.6, -1.0, "ga_planks", "ga_hull", posts="ga_wood"),
    "gaRopeBridge51": lambda: bridge("gaRopeBridge51", 51.0, -1.6, "ga_planks", "ga_hull", posts="ga_wood"),
}
for build in (lander, habitat, rover, solar_array, flag, earth, boulder, station, station_ring, city, portal, billboard,
              hour_cap, hour_glass, hour_pillar, gear, volcano, lava_pool, eruption, basalt_columns,
              skull_rock, palm, chest, fort_tower, galleon, sea):
    BUILDS[build.__name__] = build

if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for name in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(BUILDS):
        BUILDS[name]()
