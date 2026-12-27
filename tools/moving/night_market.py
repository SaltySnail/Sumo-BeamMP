"""Makes the arena NightMarket ("Neon Night Market"): hovering market barges in the rain, watched over by a giant robot cat.

Run from the repo root: blender -b --factory-startup --python tools/moving/night_market.py

    Q Q / N N N C N N N / Q Q      C  the cat on its gate, the north boulevard runs through between its legs
    Q Q   | |  arm  | |   Q Q      Q  four quays, floor at 1.2, everything else is at 0
     /    v v  \\ /   v v    /       N  north boulevard, 9 m wide     B  south boulevard, 12 m wide
    W W W 1 1 S P S 2 2 E E E      W, E  west and east market, 18 x 24 m
    W W W     S S S     E E E      S  the square, 24 x 24 m, P is where the paw comes down
    W W W 4 4 S S S 3 3 E E E      /  ramps of 8 m wide: with the boulevards a ring that needs no moving part
     /    ^ ^   #   ^ ^    /       #  the only fixed way from the ring to the square
    Q Q   | |   #   | |   Q Q      1-4  barges, a stall each: noodles, fish, gadgets, umbrellas
    Q Q / B B B B B B B / Q Q
Five moving parts:
    barges  (slide) against the square they lie between it and a market, touching both: a bridge. Then they glide off to a boulevard and
            stay there for a while: a ferry. They leave clockwise, a quarter of the cycle after each other, so there is always a pair
            that still joins the square to the markets, and always a pair that doesn't
    paw     (snap) the cat slams it down on the north of the square, on the hazard stripes. Whoever is under it is out. It hangs 14 m up, out
            of a driver's sight, so a red frame (decor) drops to 3 m above the stripes as soon as the alarm sounds
Everything else that moves is decor: the other arm beckons, bell, tail, lanterns, a robot that cooks noodles, fish, drones, traffic.
"""
import sys
from math import cos, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import neon  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import rbox, rope  # noqa: E402
from neon import DOCK, rect  # noqa: E402

A = "NightMarket_"
c = neon.City("NightMarket")
n = c.m
n["steam"] = c.material("steam", (0.8, 0.75, 0.85), rough=1.0, glow=(0.1, 0.07, 0.1), opacity=0.13)
n["paper"] = c.material("paper", (1.0, 0.42, 0.12), rough=0.7, glow=(0.75, 0.2, 0.03))
n["paper_rose"] = c.material("paper_rose", (1.0, 0.2, 0.45), rough=0.7, glow=(0.7, 0.05, 0.25))

SQUARE = 12.0  # half the square
MARKET = 24.0, 42.0  # x of the inner and outer edge of the west and east market
NORTH, SOUTH = (25.0, 34.0), (-37.0, -25.0)  # y of the boulevards
SIDE = 25.0  # x of their ends
QUAY = (33.0, 51.0), (22.0, 38.0), 1.2  # x, y, height
BARGE = 10.0, MARKET[0] - SQUARE - 2 * DOCK  # along its way, across
BERTH = 1.6  # y of the edge of a barge against the square that is nearest to the middle
TRAVEL = NORTH[0] - DOCK - BERTH - BARGE[0]
MOVE, WAIT = 5.4, 5.0
HINGE = Vector((8.0, 23.5, 13.0))  # the shoulder of the arm that strikes
PAW = -4.4, 4.4, 4.0, 11.6  # x and y it covers when it lies on the square
SOLE, PAW_UP = 0.2, 3.0  # z of its underside and its top, then
FRAME, FRAME_LOW, FRAME_UP = (-6.2, 6.2, 1.9, 12.3), 3.35, 9.6  # the warning around it: x and y, z of its underside when down and up
LEG = 2.2  # m along y of a leg of the gate
FACE = -pi / 2


def side(m, x0, x1, section, mat, parts=1):
    """A bar along x with this section of (y, z)"""
    m.loft([[(x0 + (x1 - x0) * i / parts, y, z) for y, z in section] for i in range(parts + 1)], mat)


def pod(v, x, y, z, r, lamp="cyan"):
    """A hover engine that hangs under a floor"""
    at, n_ = T((x, y, z)), 14 if r > 2 else 10
    v.lathe([(r * 0.45, 0), (r * 0.6, -0.5), (r, -0.9), (r, -1.7), (r * 0.8, -2.0)][::-1], n["steel"], n=n_, matrix=at)
    looks.revolve(v, [(r * 0.99, -1.4), (r + 0.06, -1.4), (r + 0.06, -1.15), (r * 0.99, -1.15)], n[lamp], n=n_, matrix=at)
    v.lathe([(r * 0.68, -2.12), (r * 0.7, -1.95)], n[lamp], n=n_, matrix=at)


# ---------------------------------------------------------------- small things of a market

def lantern(v, p, r, mat="paper"):
    m = T(p)
    v.lathe([(r * 0.45, -r * 1.05), (r * 0.8, -r * 0.8), (r, -r * 0.3), (r, r * 0.3), (r * 0.8, r * 0.8), (r * 0.45, r * 1.05)], n[mat], n=12, matrix=m)
    for s in (-1, 1):
        v.lathe([(r * 0.5, s * r * 1.12 - r * 0.1), (r * 0.5, s * r * 1.12 + r * 0.1)], n["black"], n=10, matrix=m)
    v.tube([Vector(p) - Vector((0, 0, r * 1.2)), Vector(p) - Vector((0, 0, r * 1.9))], r * 0.12, n["rose"], n=5)


def small_lantern(v, p, r, mat):
    """One of the many on a rope: the same shape with few sides"""
    v.lathe([(r * 0.5, -r * 1.1), (r, -r * 0.4), (r, r * 0.4), (r * 0.5, r * 1.1)], [n[mat]] * 3 + [n["black"]] * 2, n=8, matrix=T(p))
    v.tube([Vector(p) - Vector((0, 0, r * 1.05)), Vector(p) - Vector((0, 0, r * 1.9))], r * 0.12, n["rose"], n=3)


def bulbs(v, points, r, mat):
    for p in points:
        v.ball(p, r, n[mat], n=4)


def string(v, a, b, sag=1.2, every=2.6, r=0.32):
    """Paper lanterns on a rope"""
    a, b = Vector(a), Vector(b)
    rope(v, a, b, sag, 0.05, n["black"], parts=10, n=4)
    count = int((b - a).length / every)
    for i in range(1, count):
        t = i / count
        small_lantern(v, a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t) + r * 1.2)), r, ("paper", "paper_rose")[i % 2])


def umbrella(v, matrix, r, a, b, stick=1.8):
    """Open, its top at the origin, ribs of light"""
    for q in range(8):
        lo, hi = 2 * pi * q / 8, 2 * pi * (q + 1) / 8
        rim = [(r * cos(t), r * sin(t), -r * 0.45) for t in (lo, hi)]
        mid = [(r * 0.55 * cos(t), r * 0.55 * sin(t), -r * 0.13) for t in (lo, hi)]
        up = [(0, 0, 0), *mid, *rim]
        verts = up + [(x, y, z - 0.06) for x, y, z in up]
        faces = [(0, 1, 2), (1, 3, 4, 2), (5, 7, 6), (6, 7, 9, 8), (0, 5, 6, 1), (1, 6, 8, 3), (3, 8, 9, 4), (4, 9, 7, 2), (2, 7, 5, 0)]
        v.add(verts, faces, n[(a, b)[q % 2]], matrix=matrix)
        v.tube([(0, 0, 0.02), Vector(mid[0]) + Vector((0, 0, 0.02)), Vector(rim[0]) + Vector((0, 0, 0.02))], 0.035, n["magenta"], n=4, matrix=matrix)
    v.tube([(0, 0, 0.25), (0, 0, -stick)], 0.05, n["chrome"], n=6, matrix=matrix)


def fish(v, matrix, long, body, fin, eye="white"):
    """+x is its head"""
    x = long / 2
    rings = []
    for f, w, h in ((-0.75, 0.05, 0.1), (-0.45, 0.12, 0.22), (0.0, 0.23, 0.4), (0.4, 0.25, 0.42), (0.75, 0.18, 0.3), (1.0, 0.05, 0.1)):
        rings.append([(f * x, w * x * cos(2 * pi * q / 8), h * x * sin(2 * pi * q / 8)) for q in range(8)])
    v.loft(rings, n[body], matrix=matrix)
    for outline in (((-0.7, 0.0), (-1.25, 0.5), (-1.1, 0.0), (-1.25, -0.5)), ((-0.25, 0.28), (0.4, 0.38), (0.05, 0.75), (-0.4, 0.62)), ((-0.1, -0.33), (0.25, -0.36), (-0.15, -0.68))):
        v.prism([(a * x, b * x) for a, b in outline], 0.05 * x, n[fin], matrix=matrix)
    for s in (-1, 1):
        v.ball((0.68 * x, s * 0.19 * x, 0.1 * x), 0.06 * x, n[eye], n=6 if long > 2 else 4, matrix=matrix)


def icon(v, theme, matrix, k=1.0, color="magenta"):
    """The sign of a stall in tubes of light, around the origin, 2 m high, readable from both sides"""
    m = matrix @ M.Scale(k, 4)

    def line(points, mat=color):
        v.tube([(x, 0, z) for x, z in points], 0.075, n[mat], n=4, matrix=m)

    def arc(x, z, r, a, b, squash=1.0, count=9):
        return [(x + r * cos(radians(a + (b - a) * i / count)), z + squash * r * sin(radians(a + (b - a) * i / count))) for i in range(count + 1)]
    if theme == "noodles":
        line(arc(0, 0.0, 1.2, 180, 360))
        line([(-1.4, 0), (1.4, 0)])
        for x in (-0.6, 0, 0.6):
            line([(x + 0.13 * sin(q * 1.6), 0.2 + q * 0.17) for q in range(6)], "white")
        line([(0.3, 0.1), (1.6, 1.1)], "amber")
        line([(0.6, 0.1), (1.8, 0.9)], "amber")
    elif theme == "fish":
        line([(-1.7, 0.6), (-0.9, 0.0), *arc(0.15, -0.35, 1.2, 160, 25, 0.8), *arc(0.15, 0.35, 1.2, -25, -160, 0.8), (-0.9, 0.0), (-1.7, -0.6), (-1.7, 0.6)], "cyan")
        v.ball((0.8, 0, 0.12), 0.13, n["white"], n=8, matrix=m)
        line(arc(0.35, 0, 0.45, 120, 240), "white")
    elif theme == "flowers":
        line(arc(0, 0.0, 1.3, 180, 0))
        for x in (-0.87, 0, 0.87):
            line(arc(x, 0.0, 0.43, 180, 0, 0.6, 8))
        line([(0, 1.45), (0, -0.8), *arc(0.25, -0.8, 0.25, 180, 360, count=6)], "white")
    else:
        line([(-0.8, -0.8), (0.8, -0.8), (0.8, 0.8), (-0.8, 0.8), (-0.8, -0.8)], "amber")
        line([(-0.35, -0.35), (0.35, -0.35), (0.35, 0.35), (-0.35, 0.35), (-0.35, -0.35)], "white")
        for q in (-0.5, 0, 0.5):
            for s in (-1, 1):
                line([(q, s * 0.85), (q, s * 1.2)], "cyan")
                line([(s * 0.85, q), (s * 1.2, q)], "cyan")


COUNTER = [(-0.5, -0.3), (0.5, -0.3), (0.5, 1.4), (-0.1, 1.4), (-0.1, 1.0), (-0.5, 1.0)]
AWNING = [(-1.0, 3.05), (-1.0, 3.15), (0.5, 3.7), (0.5, 3.55)]
CLOTH = {"noodles": ("rose", "armor"), "fish": ("teal", "armor"), "flowers": ("violet", "rose"), "gadgets": ("steel", "orange")}


def stall(v, theme, wide, matrix=M(), sign=True):
    """Its counter along x, the customers at -y. What is on it stays inside of the shape of COUNTER and AWNING, the sign stands on the roof"""
    s, h = Mesh(), wide / 2
    a, b = CLOTH[theme]
    side(s, -h, h, [(-0.5, 0.0), (0.5, 0.0), (0.5, 1.0), (-0.5, 1.0)], n["dark"])
    side(s, -h, h, [(0.38, 1.0), (0.5, 1.0), (0.5, 1.4), (0.38, 1.4)], n["dark"])
    for z, lamp in ((0.12, "amber"), (0.92, "magenta")):
        side(s, -h + 0.05, h - 0.05, [(-0.53, z - 0.04), (-0.49, z - 0.04), (-0.49, z + 0.04), (-0.53, z + 0.04)], n[lamp])
    panels = max(3, round(wide / 1.7))
    for i in range(panels):  # what is in front: glass with goods behind it, and shutters
        x = -h + wide * (i + 0.5) / panels
        rbox(s, (x, -0.5, 0.52), (wide / panels - 0.25, 0.05, 0.55), n[(a, "black")[i % 2]], r=0.02)
        for q in range(3):
            s.box((x - 0.35 + 0.35 * q, -0.53, 0.52), (0.08, 0.05, 0.08), n["amber"])
    strips = max(6, round(wide / 1.0) // 2 * 2)
    for i in range(strips):
        x0, x1 = -h + wide * i / strips, -h + wide * (i + 1) / strips
        side(s, x0, x1, AWNING, n[(a, b)[i % 2]])
        side(s, x0 + 0.04, x1 - 0.04, [(-1.0, 2.86), (-0.96, 2.86), (-0.96, 3.1), (-1.0, 3.1)], n[(a, b)[i % 2]])
    side(s, -h - 0.02, h + 0.02, [(-1.03, 3.1), (-0.99, 3.1), (-0.99, 3.17), (-1.03, 3.17)], n["amber"])
    for x in (-h + 0.15, h - 0.15):
        s.box((x, 0.35, 2.3), (0.2, 0.2, 2.6), n["steel"])
    bulbs(s, looks.spread((-h + 0.4, -0.7, 3.05), (h - 0.4, -0.7, 3.05), int(wide)), 0.1, "white")
    spots = [-h + wide * (i + 0.5) / 5 for i in range(5)]
    for i, x in enumerate(spots):
        if theme == "noodles":
            s.lathe([(0.3, 1.0), (0.34, 1.05), (0.34, 1.32), (0.37, 1.35)], [n["chrome"]] * 4 + [n["amber"]], n=10, matrix=T((x, 0.1, 0)))
            if i % 2 == 0:
                s.lathe([(0.2, 1.4), (0.42, 1.9), (0.3, 2.4), (0.5, 2.8), (0.1, 3.0)], n["steam"], n=8, matrix=T((x, 0.05, 0)))
            s.lathe([(0.1, 1.0), (0.2, 1.13)], n["white"], n=8, matrix=T((x + 0.7, -0.2, 0)))
        elif theme == "fish":
            if i % 2:
                s.box((x, 0.12, 1.2), (1.6, 0.42, 0.4), n["holo_cyan"])
                for q in (-0.4, 0.35):
                    fish(s, T((x + q, 0.12, 1.2)) @ R(0.3 * q, 4, "Z"), 0.5, "orange", "amber")
            else:
                s.box((x, -0.05, 1.04), (1.7, 0.7, 0.08), n["armor"])
                for q in (-0.5, 0, 0.5):
                    fish(s, T((x + q, -0.05, 1.13)) @ R(pi / 2, 4, "Z") @ R(pi / 2, 4, "X"), 0.55, "chrome", "teal")
        elif theme == "flowers":
            s.lathe([(0.3, 1.0), (0.4, 1.12)], n["orange"], n=10, matrix=T((x, 0.1, 0)))
            for q in range(7):
                s.ball((x + 0.27 * cos(q * 0.9), 0.1 + 0.2 * sin(q * 0.9), 1.2 + 0.07 * (q % 3)), 0.11, n[("magenta", "amber", "violet", "white")[(q + i) % 4]], n=4)
            if i in (0, 2, 4):
                umbrella(s, T((x, -0.2, 4.35)) @ R(0.35 * (i - 2) / 2, 4, "Y") @ R(0.25, 4, "X"), 1.0, ("rose", "teal", "violet")[i // 2], "armor", stick=1.0)
        else:
            rbox(s, (x, 0.15, 1.2), (1.1, 0.35, 0.38), n["black"], r=0.04)
            s.box((x, -0.035, 1.2), (0.95, 0.03, 0.28), n[("circuit_cyan", "sign_green", "circuit_violet")[i % 3]], uv=0.8)
            s.lathe([(0.1, 1.0), (0.14, 1.03), (0.14, 1.1), (0.05, 1.12)], n["cyan"], n=10, matrix=T((x + 0.85, -0.2, 0)))
    if sign:
        for x in (-0.8, 0.8):
            s.tube([(x, 0.3, 3.5), (x, 0.3, 4.3)], 0.05, n["steel"], n=6)
        icon(s, theme, T((0, 0.3, 5.1)), 0.95)
    place(v, s, matrix)


def place(v, s, matrix):
    """Puts a copy of the Mesh s into v, with its materials and its uvs"""
    s.bm.verts.index_update()
    verts = [p.co.copy() for p in s.bm.verts]
    faces = [tuple(p.index for p in f.verts) for f in s.bm.faces]
    uvs = [[tuple(l[s.uv].uv) for l in f.loops] for f in s.bm.faces]
    made = [v.bm.verts.new(matrix @ p) for p in verts]
    for f, uv, old in zip(faces, uvs, s.bm.faces):
        face = v.bm.faces.new([made[i] for i in f])
        name = s.materials[old.material_index]
        if name not in v.materials:
            v.materials.append(name)
        face.material_index, face.smooth = v.materials.index(name), True
        for loop, q in zip(face.loops, uv):
            loop[v.uv].uv = q


def crates(v, x, y, z, seed):
    for i, (dx, dy, dz, s) in enumerate(((0, 0, 0, 1.3), (1.5, 0.2, 0, 1.1), (0.6, 0.1, 1.3, 1.0), (-1.4, -0.1, 0, 1.0))):
        m = T((x + dx, y + dy, z + dz + s / 2)) @ R(0.35 * sin(seed * 3 + i * 2), 4, "Z")
        body = n[("orange", "teal", "steel", "rose")[(i + seed) % 4]]
        rbox(v, (0, 0, 0), (s, s, s), body, r=0.07, matrix=m)
        for q in (-1, 1):
            v.box((0, q * s * 0.51, 0), (s * 0.7, 0.04, 0.12), n["amber" if i % 2 else "cyan"], matrix=m)
            v.box((q * s * 0.51, 0, 0), (0.04, s * 0.7, 0.12), n["amber" if i % 2 else "cyan"], matrix=m)


# ---------------------------------------------------------------- the floors

def floor():
    v, s = Mesh(), Mesh()
    neon.deck(c, v, s, rect(-SQUARE, SQUARE, -SQUARE, SQUARE), 0, 2.4, "asphalt")
    (x0, x1), (y0, y1), up = QUAY
    for q in (-1, 1):
        a, b = sorted((q * MARKET[0], q * MARKET[1]))
        neon.deck(c, v, s, rect(a, b, -SQUARE, SQUARE), 0, 2.4, "tile")
        for w in (-1, 1):
            (a, b), (e, f) = sorted((q * x0, q * x1)), sorted((w * y0, w * y1))
            neon.deck(c, v, s, rect(a, b, e, f), up, 2.6, "tile")
            neon.road(c, v, s, (q * 37.6, w * SQUARE, 0), (q * 37.6, w * y0, up), 8, "asphalt")
            y = sum(NORTH if w > 0 else SOUTH) / 2
            neon.road(c, v, s, (q * SIDE, y, 0), (q * x0, y, up), 8, "asphalt")
            neon.arrow(c, v, q * 37.6, w * 9.3, 0, 90 * w)  # the way around
            neon.arrow(c, v, q * 22.5, y, 0, 90 - 90 * q)
            for x in (37, 47):
                pod(v, q * x, w * 30, up - 3.6, 2.6, "magenta")
        pod(v, q * 33, -6, -3.4, 2.8)
        pod(v, q * 33, 6, -3.4, 2.8)
    neon.deck(c, v, s, rect(-SIDE, SIDE, *NORTH), 0, 2.0, "asphalt")
    neon.deck(c, v, s, rect(-SIDE, SIDE, *SOUTH), 0, 2.4, "asphalt")
    neon.road(c, v, s, (0, -SQUARE, 0), (0, SOUTH[1], 0), 8, "tile")
    neon.arrow(c, v, 0, -26.8, 0, 90)
    neon.danger(c, v, PAW[0] - 1.3, PAW[1] + 1.3, PAW[2] - 1.3, SQUARE - 0.4, 0)
    # a cat's paw painted on the place where it lands
    looks.plate(v, looks.circle(1.35, 24, 0, 6.6), 0.012, 0.05, n["magenta"])
    for x, y in ((-2.1, 8.4), (-0.75, 9.4), (0.75, 9.4), (2.1, 8.4)):
        looks.plate(v, looks.circle(0.6, 16, x, y), 0.012, 0.05, n["magenta"])
    # a ring of light in the middle, half of it within reach of the paw's stripes would be too much: only a disc at its south
    for r in (5.2, 4.2):
        for q in range(10):
            looks.plate(v, looks.sector(r, r + 0.2, 190 + q * 16.4, 202 + q * 16.4), 0.012, 0.05, n["violet"], matrix=T((0, 1.6, 0)))
    for x, y in ((-7, -7), (7, -7), (-7, 7), (7, 7)):
        pod(v, x, y, -3.4, 2.6, "magenta")
    for x in (-20, 0, 20):
        pod(v, x, -31, -3.4, 2.8)
    # cables that hang from floor to floor below, with lamps
    for q in (-1, 1):
        for a, b in (((q * 12, -9, -2), (q * 24, -7, -2)), ((q * 12, 9, -2), (q * 24, 7, -2)), ((q * 8, -12, -2), (q * 9, -25, -2)), ((q * 36, 12, -2), (q * 40, 22, -1))):
            for d in (0, 0.5, 0.9):
                rope(v, Vector(a) + Vector((0, d, 0)), Vector(b) + Vector((0, d, 0)), 2.5 + d, 0.09, n[("black", "rubber", "rose")[int(d * 2.3)]], parts=9, n=5)
    # pipes and lamps along the sides of the floors
    for y in (-1, 1):
        for x in range(-22, 23, 4):
            v.box((x, SOUTH[0] - 0.06, -1.1), (1.6, 0.14, 0.5), n["circuit_violet"], uv=2.0)
    for q in (-1, 1):
        for y in range(-10, 11, 4):
            v.box((q * (MARKET[1] + 0.06), y, -1.1), (0.14, 1.6, 0.5), n["circuit_cyan"], uv=2.0)
    c.static(A + "Floor", v, s)


STALLS = {"noodles": 0, "fish": 1, "flowers": 2, "gadgets": 3}
EAVES = MARKET[1] + 4.4, SOUTH[0] - 4.4  # x of the stalls in the west and east, y of those in the south
MAST = QUAY[0][1] + 4.2


def bracket(s, wide, deep):
    """Carries what stands at the origin, the floor it hangs on is 3.6 m away at -y"""
    looks.plate(s, rect(-wide / 2, wide / 2, -1.2, deep), 0.01, 0.35, n["steel"], n["dark"], trim=n["magenta"], width=0.12, band=0.1)
    for x in (-wide / 2 + 0.5, wide / 2 - 0.5):
        s.tube([(x, 0.6, -0.5), (x, -4.0, -0.7)], 0.16, n["steel"], n=6)
        s.tube([(x, 1.2, -0.5), (x, -4.0, -2.0)], 0.12, n["dark"], n=6)
    pod(s, 0, deep / 2 - 0.5, -0.3, 0.9, "amber")


def outside():
    """Stalls, crates and masts on brackets beyond the edges, more than 3 m away so no car gets stuck on them. Each stall is a model that stands
    in two places, the mast in four, see arena()"""
    for theme, i in STALLS.items():
        v = Mesh()
        bracket(v, 8.2, 3.4)
        stall(v, theme, 6.8)
        crates(v, 0.7 * (-1) ** i, 2.4, -0.02, i)
        c.static(A + "Stall_" + theme, v)
    v = Mesh()
    bracket(v, 7.0, 2.6)
    v.tube([(0, 0, -0.2), (0, 0, 10.4)], [0.3, 0.2], n["steel"], n=8)
    v.tube([(0, 0, 10.0), (0, -2.4, 10.6)], 0.12, n["steel"], n=6)
    neon.signboard(c, v, T((2.6, 0, 3.0)), 1.8, 5.4, "magenta")
    v.tube([(2.6, 0.35, -0.1), (2.6, 0.35, 0.4)], 0.12, n["steel"], n=6)
    crates(v, -1.9, 0.9, -0.02, 1)
    c.static(A + "Mast", v)
    v = Mesh()
    for q in (-1, 1):
        for w in (-1, 1):  # strings of lanterns from mast to mast, high above the road
            x, y = q * MAST, w * 30
            string(v, (x, y, 10.8), (q * (MARKET[1] + 5.6), w * 11.4, 6.4), 1.0)
            v.tube([(q * (MARKET[1] + 5.6), w * 11.4, -0.7), (q * (MARKET[1] + 5.6), w * 11.4, 6.6)], 0.13, n["steel"], n=6)
            if w < 0:
                string(v, (x, y, 10.8), (q * 24, SOUTH[0] - 5.4, 6.8), 1.4)
                v.tube([(q * 24, SOUTH[0] - 5.4, -0.7), (q * 24, SOUTH[0] - 5.4, 7.0)], 0.13, n["steel"], n=6)
            else:  # to the gate of the cat
                string(v, (x, y, 10.8), (q * 10.6, 37.5, 8.2), 1.6)
    for x0_, x1_ in ((-24, -12.6), (-12.6, 0), (0, 12.6), (12.6, 24)):
        string(v, (x0_, SOUTH[0] - 5.4, 6.8), (x1_, SOUTH[0] - 5.4, 6.8), 0.8)
    for x in (-12.6, 0, 12.6):
        v.tube([(x, SOUTH[0] - 5.4, -0.7), (x, SOUTH[0] - 5.4, 7.0)], 0.13, n["steel"], n=6)
        v.tube([(x, SOUTH[0] - 5.4, -0.9), (x, SOUTH[0] + 0.1, -1.3)], 0.16, n["steel"], n=6)
    c.static(A + "Strings", v)


ROBOT = MARKET[1] + 6.6, 3.4  # m west of the middle, height of its shoulders


def noodle_robot():
    """West, between two stalls: a robot cook of 7 m behind its cauldron. Its arms are decor parts"""
    v = Mesh()
    at = T((-ROBOT[0], 0, 0)) @ R(pi / 2, 4, "Z")  # it looks to +x, its own front is -y
    s = Mesh()
    looks.plate(s, looks.circle(3.4, 32), -1.4, 0.4, n["steel"], n["dark"], trim=n["magenta"], width=0.15, band=0.1)
    pod(s, 0, 0, -1.7, 1.8, "amber")
    for x in (-1.6, 1.6):
        s.tube([(x, 0, -1.7), (x, 5.2 - 9.9, -1.9)], 0.2, n["steel"], n=6)
    s.lathe([(1.1, -1.4), (1.3, -0.8), (0.7, -0.4), (0.7, 0.6), (1.5, 1.2), (1.75, 2.6), (1.6, 3.8), (0.6, 4.2), (0.5, 4.6)],
            [n[q] for q in ("dark", "steel", "rubber", "steel", "armor", "rose", "armor", "dark", "dark", "dark")], n=24)
    s.lathe([(1.3, 4.6), (1.45, 5.0), (1.45, 5.7), (1.1, 6.1)], n["armor"], n=20)
    s.box((0, -1.3, 5.35), (1.9, 0.5, 0.7), n["black"])
    for x in (-0.45, 0.45):
        s.ball((x, -1.55, 5.4), 0.22, n["amber"], n=10)
    s.lathe([(2.3, 6.0), (2.2, 6.2), (0.25, 7.2)], n["orange"], n=20)  # a hat like a bowl upside down
    looks.revolve(s, [(2.28, 5.95), (2.36, 5.95), (2.36, 6.1), (2.28, 6.1)], n["amber"], n=20)
    s.box((0, -1.72, 3.1), (1.5, 0.1, 1.1), n["sign_amber"], uv=3.0)
    for x in (-1.9, 1.9):
        s.ball((x, 0, ROBOT[1]), 0.6, n["dark"], n=12)
    s.lathe([(0.9, -1.4), (1.5, -0.9), (1.7, 0.2), (1.8, 0.3)], [n["dark"], n["chrome"], n["chrome"], n["dark"], n["amber"]], n=24, matrix=T((0, -2.9, 0)) @ M.Scale(0.8, 4))
    for x, y in ((-0.5, -2.8), (0.5, -3.1), (0, -2.5)):
        s.lathe([(0.35, 0.3), (0.7, 1.4), (0.5, 2.6), (0.9, 3.8), (0.15, 4.8)], n["steam"], n=10, matrix=T((x, y, 0)))
    place(v, s, at)
    c.static(A + "NoodleRobot", v)
    v = Mesh()  # an arm, its shoulder at the origin, forward is -y
    v.tube([(0, 0, 0), (0, -1.3, -0.5)], 0.32, n["steel"], n=10)
    v.ball((0, -1.4, -0.5), 0.42, n["rose"], n=10)
    v.tube([(0, -1.4, -0.5), (0, -2.8, 0.1)], 0.26, n["armor"], n=10)
    v.ball((0, -2.9, 0.1), 0.34, n["dark"], n=10)
    for x in (-0.15, 0.15):
        v.tube([(x, -2.9, 0.4), (x * 0.4, -3.5, -1.6)], 0.05, n["amber"], n=6)
    for q in range(7):
        x = -0.3 + 0.1 * q
        v.tube([(x * 0.6, -3.3, -0.6), (x, -3.2 - 0.05 * q, -1.4), (x * 1.3, -3.3, -2.1)], 0.045, n["white"], n=4)
    c.decor(A + "CookArm", v)


# ---------------------------------------------------------------- the cat

CAT, SEAT = 34.0, 7.6  # y of its middle, z of what it sits on
HEAD, HEAD_R = Vector((0, CAT - 1.0, 27.0)), Vector((9.4, 8.2, 7.4))


def gate():
    """What the cat sits on: a platform on four legs with engines, the boulevard runs through"""
    v, s = Mesh(), Mesh()
    y0, y1 = 22.0, 45.0
    legs = NORTH[0] - LEG / 2 + 0.05, NORTH[1] + LEG / 2 - 0.05  # against the edges of the boulevard: no slot where a car hangs
    top = looks.rounded((23.4, y1 - y0), 2.5, y=(y0 + y1) / 2)
    looks.plate(v, top, SEAT, 2.0, n["dark"], n["rose"], trim=n["magenta"], width=0.4, band=0.35)
    looks.plate(s, top, SEAT, 2.0, n["dark"])
    looks.plate(v, looks.inset(top, 1.6), SEAT - 1.95, 0.35, n["dark"], n["steel"])
    for q in (-1, 1):
        for y in legs:
            rbox(v, (q * 9, y, -1.2), (2.0, LEG, 14.4), n["steel"], r=0.25)
            s.box((q * 9, y, -1.2), (2.0, LEG, 14.4), n["steel"])
            for z in (0.6, 2.4, 4.2):
                for w in (-1, 1):
                    v.box((q * 9, y + w * 1.1, z), (1.3, 0.1, 0.9), n["sign_amber" if (z > 2) == (w > 0) else "sign_magenta"], uv=3.6)
                v.box((q * 9 - q * 1.0, y, z), (0.1, 1.3, 0.9), n["sign_cyan"], uv=3.6)
            for w in (-1, 1):
                v.box((q * 9 + w * 1.01, y - 0.95, -1), (0.08, 0.12, 12), n["magenta"])
            v.lathe([(1.0, -11.2), (2.6, -10.4), (2.8, -9.0), (2.0, -8.2), (1.5, -7.6)], n["dark"], n=16, matrix=T((q * 9, y, 0)))
            v.lathe([(1.9, -11.0), (2.0, -10.8)], n["magenta"], n=16, matrix=T((q * 9, y, 0)))
            looks.revolve(v, [(2.7, -9.9), (2.95, -9.9), (2.95, -9.6), (2.7, -9.6)], n["magenta"], n=16, matrix=T((q * 9, y, 0)))
        v.tube([(q * 9, legs[0], -5), (q * 9, legs[1], -5)], 0.5, n["steel"], n=8)
    for x in (-6, -2, 2, 6):  # lamps above the road
        v.box((x, 29.5, SEAT - 2.4), (0.3, 9.0, 0.14), n["white" if abs(x) < 3 else "amber"])
    for x in (-7, -4.2, -1.4, 1.4, 4.2, 7):
        lantern(v, (x, 21.7, 4.55), 0.62, "paper" if round(x * 5) % 4 else "paper_rose")
        v.tube([(x, 21.7, 5.2), (x, 22.3, 6.0)], 0.05, n["black"], n=4)
    # rows of glyphs along the front of the platform, and a row of coins of light
    for x in range(-9, 10, 3):
        v.lathe([(1.0, 0), (1.0, 0.16)], [n["dark"], n["amber"], n["sign_amber"]], n=20, matrix=T((x, y0 + 0.02, SEAT - 1.05)) @ R(pi / 2, 4, "X") @ M.Scale(0.72, 4))
    c.static(A + "Gate", v, s)


def patch(v, az, el, mat, out=1.02, inside=0.9, n_=(14, 8), round_=0.0):
    """A plate that follows the head: az and el from .. to in radians, 0, 0 is straight ahead. round_: how much its corners are cut"""
    a, b = n_
    verts, faces = [], []
    for f in (out, inside):
        for i in range(a + 1):
            t = 2 * i / a - 1
            mid, half = (el[0] + el[1]) / 2, (el[1] - el[0]) / 2 * (1 - round_ * abs(t) ** 4)
            for j in range(b + 1):
                verts.append(on_head(az[0] + (az[1] - az[0]) * i / a, mid + half * (2 * j / b - 1), f))
    k, row = (a + 1) * (b + 1), b + 1
    for i in range(a):
        for j in range(b):
            p = i * row + j
            faces += [(p, p + row, p + row + 1, p + 1), (k + p, k + p + 1, k + p + row + 1, k + p + row)]
    rim = [i * row for i in range(a + 1)] + [a * row + j for j in range(1, b + 1)] + [i * row + b for i in range(a - 1, -1, -1)] + [j for j in range(b - 1, 0, -1)]
    for p, q in zip(rim, rim[1:] + rim[:1]):
        faces.append((q, p, k + p, k + q))
    v.add(verts, faces, mat)


def on_head(az, el, out=1.0):
    return HEAD + Vector((HEAD_R.x * cos(el) * sin(az), -HEAD_R.y * cos(el) * cos(az), HEAD_R.z * sin(el))) * out


def cat():
    v, far = Mesh(), Mesh()
    flat = T((0, CAT, 0)) @ M.Diagonal((1, 0.9, 1, 1))
    outline = [(9.4, 7.6), (10.4, 8.6), (10.9, 10.6), (10.8, 13.0), (10.7, 13.15), (10.7, 13.45), (10.75, 13.6), (9.9, 16.4), (8.6, 18.9), (8.5, 19.0), (8.4, 19.25), (8.35, 19.4), (7.2, 21.4), (6.6, 22.4)]
    mats = [n[q] for q in ("dark", "armor", "armor", "dark", "magenta", "dark", "armor", "armor", "dark", "magenta", "dark", "armor", "dark", "dark", "dark")]
    v.lathe(outline, mats, n=44, matrix=flat)
    far.lathe([outline[i] for i in (0, 2, 6, 13)], n["armor"], n=16, matrix=flat)
    for a in range(12):  # seams from top to bottom
        t = radians(15 + 30 * a)
        v.tube([flat @ Vector(((r + 0.02) * cos(t), (r + 0.02) * sin(t), z)) for r, z in outline[1:-1]], 0.09, n["dark"], n=3)
    # the screen on its belly
    face = T((0, 25.2, 14.2)) @ R(pi / 2, 4, "X")
    v.lathe([(5.0, -1.5), (5.0, 0.55), (4.7, 0.8), (4.3, 0.8), (4.25, 0.6)], [n["steel"], n["steel"], n["amber"], n["steel"], n["dark"], n["circuit_violet"]], n=36, matrix=face)
    m = T((0, 24.52, 14.2))
    looks.letters(v, "LUCK", 1.5, 0.16, n["amber"], m @ T((0, 0, 0.9)))
    looks.letters(v, "24 H", 1.1, 0.16, n["magenta"], m @ T((0, 0, -1.4)))
    # collar
    looks.revolve(v, [(6.6, 21.0), (8.3, 21.0), (8.5, 21.5), (8.3, 22.1), (6.6, 22.1)], [n["rose"], n["rose"], n["rose"], n["rose"], n["dark"]], n=36, matrix=flat)
    for i, a, (x, y) in kit.around(24, 8.5):
        v.ball(flat @ Vector((x, y, 21.5)), 0.26, n["amber"], n=6)
    # head
    v.ball(HEAD, 1.0, n["armor"], n=36, matrix=T(HEAD) @ M.Diagonal((*HEAD_R, 1)) @ T(-HEAD))
    far.ball(HEAD, 1.0, n["armor"], n=16, matrix=T(HEAD) @ M.Diagonal((*HEAD_R, 1)) @ T(-HEAD))
    patch(v, (-0.95, 0.95), (-0.12, 0.5), n["black"], out=1.025, round_=0.45, n_=(18, 6))
    for q in (-1, 1):
        eye = []
        for i in range(13):
            t = i / 6 - 1
            eye.append(on_head(q * 0.45 + 0.27 * t, 0.06 + 0.28 * (1 - t * t), 1.035))
        v.tube(eye, 0.36, n["cyan"], n=6)
        far.tube(eye[::3], 0.36, n["cyan"], n=4)
        cheek = on_head(q * 0.82, -0.34, 1.0)
        v.ball(cheek, 1.0, n["magenta"], n=16, matrix=T(cheek) @ R(q * 0.82, 4, "Z") @ M.Diagonal((1.0, 0.22, 0.7, 1)) @ T(-cheek))
        for i, el in enumerate((-0.12, -0.27, -0.42)):  # whiskers
            a = on_head(q * 0.98, el, 0.99)
            b = a + Vector((q * 6.2, -1.6, 1.3 - 1.5 * i))
            v.tube([a, a.lerp(b, 0.5) + Vector((0, 0, 0.35)), b], [0.16, 0.13, 0.07], n["magenta"], n=6)
            v.ball(a, 0.32, n["dark"], n=8)
        mouth = [on_head(q * t, el, 1.03) for t, el in ((0.0, -0.3), (0.05, -0.38), (0.13, -0.43), (0.22, -0.41), (0.28, -0.34))]
        v.tube(mouth, 0.17, n["magenta"], n=6)
        # ears
        for mesh, k, mat, back in ((v, 1.0, "armor", 0), (v, 0.66, "magenta", -0.75), (far, 1.0, "armor", 0)):
            base = Vector((q * 5.7, HEAD.y - 0.4 + back, 32.0 + (0.1 if back else 0)))  # the inner one starts higher: their ends would flicker
            tip = Vector((q * 7.6, HEAD.y - 0.4 + back * 0.9, 38.8 if k == 1 else 36.8))
            rings = []
            for t, w in ((0, 1), (0.35, 0.78), (0.75, 0.36), (1, 0.05)):
                p = base.lerp(tip, t)
                rings.append([(p.x + 2.9 * k * w * cos(2 * pi * i / 16), p.y + 1.6 * k * w * sin(2 * pi * i / 16), p.z - q * 0.9 * k * w * cos(2 * pi * i / 16)) for i in range(16)])
            mesh.loft(rings, n[mat])
        v.lathe([(1.2, 0), (1.5, 0.3), (1.3, 0.9)], [n["steel"], n["steel"], n["steel"], n["cyan"]], n=20, matrix=T((q * 9.0, HEAD.y, 26.5)) @ R(q * pi / 2, 4, "Y"))
        # feet, with cushions of light
        foot = (q * 5.6, 25.3, SEAT + 1.25)
        looks.cushion(v, foot, (5.0, 5.6, 2.5), n["armor"], round_=4, n=24)
        v.ball((q * 5.6, 22.75, SEAT + 1.0), 1.0, n["magenta"], n=16, matrix=T((q * 5.6, 22.75, SEAT + 1.0)) @ M.Diagonal((0.9, 0.35, 0.55, 1)) @ T((-q * 5.6, -22.75, -SEAT - 1.0)))
        for x in (-1.25, 0, 1.25):
            v.ball((q * 5.6 + x, 22.8, SEAT + 1.9 - 0.12 * abs(x)), 0.33, n["magenta"], n=8)
        # knees
        looks.cushion(v, (q * 8.0, 30.0, 11.0), (6.4, 9.0, 6.6), n["armor"], round_=3, n=24)
    nose = on_head(0, -0.2, 1.02)
    v.ball(nose, 1.0, n["amber"], n=12, matrix=T(nose) @ M.Diagonal((0.75, 0.4, 0.5, 1)) @ T(-nose))
    v.tube([on_head(0, -0.23, 1.03), on_head(0, -0.31, 1.03)], 0.15, n["magenta"], n=6)
    patch(v, (-0.24, 0.24), (0.62, 1.05), n["rose"], out=1.03, n_=(6, 6))  # a mark on its forehead
    for w in (-0.13, 0, 0.13):
        v.tube([on_head(w * 1.4, 0.68 + abs(w) * 0.6, 1.04), on_head(w * 1.6, 0.98, 1.04)], 0.16, n["amber"], n=6)
    # shoulders: sockets for both arms
    turned = R(pi / 2, 4, "Y")
    v.tube([(5.0, 28.0, 14.0), HINGE + Vector((-0.6, 1.2, 0))], [3.0, 2.2], n["steel"], n=16)
    for w in (-1.75, 1.35):
        v.lathe([(2.0, 0), (2.4, 0.08), (2.4, 0.32), (2.0, 0.4)], [n["dark"], n["red"], n["dark"], n["dark"], n["steel"]], n=28, matrix=T(HINGE + Vector((w, 0, 0))) @ turned)
    v.tube([(-7.0, 31.5, 15.5), WAVE + Vector((1.4, 0, 0))], [3.0, 2.0], n["steel"], n=16)
    v.lathe([(1.8, -1.6), (2.3, -1.4), (2.3, -1.1), (1.8, -0.9)], [n["dark"], n["magenta"], n["dark"], n["dark"], n["steel"]], n=24, matrix=T(WAVE) @ turned)
    # its back: vents and a pack of cables
    for z in (11, 13, 15, 17):
        rbox(v, (0, CAT + 9.2 - (z - 11) * 0.1, z), (7.0, 1.2, 0.8), n["steel"], r=0.1)
    for x in (-3, -1, 1, 3):
        v.tube([(x, CAT + 8.6, 18), (x * 1.3, CAT + 9.6, 14), (x * 1.6, CAT + 9.8, 7.6), (x * 2, CAT + 9, 5)], 0.28, n["rubber"], n=6)
    c.static(A + "Cat", v, far=far)


WAVE = Vector((-12.4, 31.0, 16.5))


def waving_arm():
    """Its shoulder at the origin, standing up, the paw beckons to -y"""
    v = Mesh()
    v.ball((0, 0, 0), 1.7, n["dark"], n=20)
    v.loft([[(r * cos(2 * pi * i / 16), y + r * sin(2 * pi * i / 16), z) for i in range(16)] for r, y, z in ((1.2, 0, 0.8), (1.6, 0, 2.0), (1.75, -0.1, 5.0), (1.5, -0.3, 8.0), (1.3, -0.5, 9.0))], n["armor"])
    for z in (2.6, 7.4):
        looks.revolve(v, [(1.6, -0.15), (1.92, -0.15), (1.92, 0.15), (1.6, 0.15)], n["magenta"], n=20, matrix=T((0, -0.05 - (z > 5) * 0.2, z)))
    looks.cushion(v, (0, -1.3, 10.6), (4.4, 4.6, 3.6), n["armor"], round_=3.2)
    v.ball((0, 0, 0), 1.0, n["magenta"], n=14, matrix=T((0, -3.45, 10.2)) @ M.Diagonal((0.95, 0.35, 0.75, 1)))
    for x, z in ((-1.3, 11.1), (-0.45, 11.6), (0.45, 11.6), (1.3, 11.1)):
        v.ball((x, -3.25, z), 0.36, n["magenta"], n=10)
    c.decor(A + "Wave", v)


def bell():
    v = Mesh()
    v.tube([(0, 0, 0), (0, 0, -0.6)], 0.2, n["chrome"], n=8)
    v.ball((0, 0, -2.1), 1.6, n["orange"], n=24)
    looks.revolve(v, [(1.5, -2.25), (1.72, -2.25), (1.72, -1.95), (1.5, -1.95)], n["amber"], n=28)
    v.box((0, -1.35, -2.9), (0.3, 0.7, 0.9), n["black"])
    c.decor(A + "Bell", v)
    v = Mesh()  # the tail, its root at the origin, curls up
    way = [Vector((3.6 * sin(t * 2.6), 0, 14 * t)) for t in [i / 16 for i in range(17)]]
    for i, (a, b) in enumerate(zip(way, way[1:])):
        r = 1.35 - 0.035 * i
        v.tube([a, b], r, n[("armor", "rose")[(i // 2) % 2] if i < 14 else "rose"], n=10)
        v.ball(b, r * 0.98, n["dark"], n=8)
        if i % 4 == 1:
            looks.revolve(v, [(r - 0.1, -0.12), (r + 0.1, -0.12), (r + 0.1, 0.12), (r - 0.1, 0.12)], n["magenta"], n=10, matrix=T((a + b) / 2) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4())
    v.ball(way[-1], 1.0, n["magenta"], n=14)
    c.decor(A + "Tail", v)


def grid_box(m, x, y, z, cells, mat, cut=0.0):
    """A closed box with corners every cell on all of its sides. x, y, z: from, to. cut: how much smaller its lowest and highest layers are"""
    nx, ny, nz = cells
    ids, verts, faces = {}, [], []

    def p(i, j, k):
        if (i, j, k) not in ids:
            ids[i, j, k] = len(verts)
            f = cut if k in (0, nz) else 0
            verts.append((min(x[1] - f, max(x[0] + f, x[0] + (x[1] - x[0]) * i / nx)), min(y[1] - f, max(y[0] + f, y[0] + (y[1] - y[0]) * j / ny)), z[0] + (z[1] - z[0]) * k / nz))
        return ids[i, j, k]
    for i in range(nx):
        for j in range(ny):
            faces += [(p(i, j, 0), p(i, j + 1, 0), p(i + 1, j + 1, 0), p(i + 1, j, 0)), (p(i, j, nz), p(i + 1, j, nz), p(i + 1, j + 1, nz), p(i, j + 1, nz))]
    for k in range(nz):
        for i in range(nx):
            faces += [(p(i, 0, k), p(i + 1, 0, k), p(i + 1, 0, k + 1), p(i, 0, k + 1)), (p(i, ny, k), p(i, ny, k + 1), p(i + 1, ny, k + 1), p(i + 1, ny, k))]
        for j in range(ny):
            faces += [(p(0, j, k), p(0, j, k + 1), p(0, j + 1, k + 1), p(0, j + 1, k)), (p(nx, j, k), p(nx, j + 1, k), p(nx, j + 1, k + 1), p(nx, j, k + 1))]
    m.add(verts, faces, mat)


def paw():
    """The arm that strikes, its shoulder at the origin, as it lies on the square: heading 0, a negative angle lifts it"""
    v, s = Mesh(), Mesh()
    x0, x1, y0, y1 = PAW[0] - HINGE.x, PAW[1] - HINGE.x, PAW[2] - HINGE.y, PAW[3] - HINGE.y
    low, high = SOLE - HINGE.z, PAW_UP - HINGE.z
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    way = [Vector(p) for p in ((0, 0, 0), (-0.6, -4.2, -0.9), (-3.0, -8.4, -4.4), (-6.2, -11.9, -7.6), (x, y + 0.9, high + 0.5), (x, y + 0.2, high - 0.5))]
    v.ball((0, 0, 0), 1.6, n["dark"], n=24)
    v.tube(way[:3], [1.2, 1.55, 1.5], n["armor"], n=20)
    v.ball(way[2], 1.75, n["dark"], n=20)
    v.tube(way[2:], [1.4, 1.5, 1.9, 2.4], n["armor"], n=20)
    for a, b, t, r in ((way[0], way[1], 0.55, 1.44), (way[1], way[2], 0.45, 1.56), (way[2], way[3], 0.5, 1.5), (way[3], way[4], 0.35, 1.68)):
        looks.revolve(v, [(r - 0.2, -0.16), (r + 0.12, -0.16), (r + 0.12, 0.16), (r - 0.2, 0.16)], n["red"], n=24, matrix=T(a.lerp(b, t)) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4())
    for q in (-1, 1):  # pistons and cables beside the elbow
        v.tube([way[1] + Vector((q * 1.6, 0.4, 0.5)), way[2] + Vector((q * 1.7, 0.2, 1.0))], 0.3, n["steel"], n=10)
        v.tube([way[2] + Vector((q * 1.7, 0.2, 1.0)), way[3] + Vector((q * 1.4, 0.2, 0.7))], 0.17, n["chrome"], n=8)
    v.tube([way[0] + Vector((0, -1, 1.7)), way[1] + Vector((0, 0, 1.9)), way[2] + Vector((0, -0.4, 2.1)), way[3] + Vector((0, -0.5, 1.8)), way[4] + Vector((0, 0.3, 1.2))], 0.16, n["rubber"], n=6)
    # the paw: a flat sole with a red edge, a back and four toes
    rbox(v, (x, y, low + 0.45), (x1 - x0, y1 - y0, 0.9), n["dark"], r=0.12)
    for a, b in (((x, y0 - 0.02, low + 0.5), (x1 - x0 - 0.3, 0.1, 0.34)), ((x, y1 + 0.02, low + 0.5), (x1 - x0 - 0.3, 0.1, 0.34)), ((x0 - 0.02, y, low + 0.5), (0.1, y1 - y0 - 0.3, 0.34)), ((x1 + 0.02, y, low + 0.5), (0.1, y1 - y0 - 0.3, 0.34))):
        v.box(a, b, n["red"])
    looks.cushion(v, (x, y + 1.0, (low + high) / 2 + 0.3), (x1 - x0 - 0.1, y1 - y0 - 2.0, high - low - 0.6), n["armor"], round_=7, n=32)
    for i in range(4):
        w = (x1 - x0) / 4
        looks.cushion(v, (x0 + w * (i + 0.5), y0 + 1.75, (low + high) / 2 + 0.2), (w - 0.06, 3.4, high - low - 0.8), n["armor"], round_=6, n=24)
        rbox(v, (x0 + w * (i + 0.5), y0 + 0.1, low + 1.35), (0.5, 0.3, 0.5), n["chrome"], r=0.08)  # claws, drawn in
        looks.plate(v, looks.circle(0.72, 16, x0 + w * (i + 0.5), y0 + 1.6), low + 0.04, 0.1, n["magenta"])  # cushions under it, one sees them when it is up
    looks.plate(v, looks.circle(1.9, 24, x, y + 1.0), low + 0.04, 0.1, n["magenta"])
    grid_box(s, (x0, x1), (y0, y1), (low, high), (4, 4, 1), n["armor"])
    s.loft([[p + Vector((a * r, b * r, 0)) for a, b in ((-1, -0.75), (1, -0.75), (1, 0.75), (-1, 0.75))] for p, r in ((way[4], 1.5), (way[3], 1.3), (way[2], 1.4), (way[1] + Vector((0, 0.8, 0.2)), 1.3))], n["armor"])
    c.prop("sumo_nm_paw", "Night market paw", v, s, ground="metal", friction=0.4)


def warning():
    """A red frame around the place where the paw lands, its underside at 0: it comes down before the paw does. Open in the middle, the paw goes through"""
    v = Mesh()
    x0, x1, y0, y1 = FRAME
    for z, r in ((0.12, 0.12), (1.3, 0.07)):
        v.tube([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (x0, y0, z)], r, n["red"], n=6)
    for x in (x0, x1):
        for y in (y0, y1):
            rbox(v, (x, y, 0.7), (0.5, 0.5, 1.4), n["dark"], r=0.08)
            v.ball((x, y, 1.6), 0.32, n["red"], n=10)
    for i, (wide, m) in enumerate(((x1 - x0, T(((x0 + x1) / 2, y0, 0))), (y1 - y0, T((x1, (y0 + y1) / 2, 0)) @ R(pi / 2, 4, "Z")),
                                   (x1 - x0, T(((x0 + x1) / 2, y1, 0)) @ R(pi, 4, "Z")), (y1 - y0, T((x0, (y0 + y1) / 2, 0)) @ R(-pi / 2, 4, "Z")))):
        v.box((0, 0, 0.7), (wide - 0.6, 0.05, 1.0), n["black"], matrix=m)
        for side_ in (0, pi):  # chevrons that point down, and what to do, to both sides
            at = m @ R(side_, 4, "Z")
            text = Mesh()
            looks.letters(text, "LOOK UP", 0.8, 0.06, n["white"])
            text.bm.normal_update()
            for face in [f for f in text.bm.faces if f.normal.y > -0.5]:  # only the front, the rest is against the board
                text.bm.faces.remove(face)
            for vert in [p for p in text.bm.verts if not p.link_faces]:
                text.bm.verts.remove(vert)
            place(v, text, at @ T((0, -0.06, 0.7)))
            for x in (-4.6, -3.6, 3.6, 4.6) if wide > 11 else (-4.1, -3.2, 3.2, 4.1):
                v.prism([(x - 0.4, 1.1), (x - 0.4, 0.75), (x, 0.3), (x + 0.4, 0.75), (x + 0.4, 1.1), (x, 0.65)][::-1], 0.06, n["red"], matrix=at @ T((0, -0.06, 0)))
    c.decor(A + "Warning", v)


# ---------------------------------------------------------------- the barges

def barge(theme):
    """Its middle at the origin, +x is the way it leaves the square. The stall stands along its stern, the side that never lies against a floor"""
    v, s = Mesh(), Mesh()
    x, y = BARGE[0] / 2, BARGE[1] / 2
    neon.ride(c, v, s, BARGE)
    at = T((-x + 0.5, 0, 0)) @ R(pi / 2, 4, "Z")
    stall(v, theme, BARGE[1] - 0.1, at)
    solid = Mesh()
    w = y - 0.05
    solid.loft([[(-w + 2 * w * i / 5, a, b) for a, b in COUNTER] for i in range(6)], n["ride"], matrix=at)
    solid.loft([[(-w + 2 * w * i / 4, a, b) for a, b in AWNING] for i in range(5)], n["ride"], matrix=at)
    for q in (-1, 1):
        solid.box((q * (w - 0.15), 0.35, 2.3), (0.2, 0.2, 2.6), n["ride"], matrix=at)
    place(s, solid, M())
    for q in (0.6, 2.9):  # which way it goes
        neon.arrow(c, v, q - 0.6, 0, 0, 0, 1.6, "amber")
    for q in (-1, 1):
        looks.plate(v, rect(-3.4, 4.2, q * (y - 0.95) - 0.12, q * (y - 0.95) + 0.12), 0.012, 0.05, n["hazard"], uv=1.5)
        pod(v, 2.2, q * 3.3, -1.55, 1.7, "amber")
        pod(v, -2.6, q * 3.3, -1.55, 1.7, "amber")
        rope(v, (-4, q * 4.6, -1.6), (4, q * 4.6, -1.6), 0.7, 0.07, n["black"], n=5)
        bulbs(v, [(-3 + 1.5 * i, q * 4.6, -1.6 - 0.7 * (1 - ((i - 2) / 2.7) ** 2)) for i in range(5)], 0.18, "amber")
    side(v, -2.2, 2.2, [(-1.0, -2.3), (1.0, -2.3), (1.5, -1.5), (-1.5, -1.5)], n["steel"])
    c.prop("sumo_nm_" + theme, f"Night market barge {theme}", v, s, ground="asphalt_wet", friction=0.6)


# ---------------------------------------------------------------- what only has to look alive

def flying_car(v, body, lamp):
    """neon.flyer with fewer sides: these are never closer than 60 m"""
    v.loft([[(x, y * w, z * h + up) for y, z in ((-1, -0.5), (1, -0.5), (1.1, 0), (0.7, 0.5), (-0.7, 0.5), (-1.1, 0))] for x, w, h, up in ((-2.5, 0.8, 0.7, 0.1), (-1.6, 1.0, 1.1, 0.15), (0.2, 1.0, 1.2, 0.15), (1.5, 0.95, 0.7, 0.0), (2.6, 0.6, 0.35, -0.1))], n[body])
    v.box((2.42, 0, -0.05), (0.5, 1.1, 0.16), n["white"])
    v.box((-2.5, 0, 0.1), (0.2, 1.4, 0.16), n["red"])
    for x in (-1.6, 1.6):
        for y in (-1.15, 1.15):
            v.lathe([(0.5, -0.5), (0.6, -0.2), (0.5, -0.1)], [n["dark"], n["dark"], n[lamp], n["dark"]], n=8, matrix=T((x, y, 0)))


def small_parts():
    v = Mesh()  # three lanterns below each other
    v.tube([(0, 0, 0), (0, 0, -5.6)], 0.05, n["black"], n=5)
    for i, z in enumerate((-1.6, -3.5, -5.2)):
        lantern(v, (0, 0, z), 0.95 - 0.12 * i, ("paper", "paper_rose", "paper")[i])
    c.decor(A + "Lanterns", v)
    for name, r, long, count, mats in (("FishRing", 14.0, 6.0, 5, ("holo_cyan", "holo_magenta")), ("FishSchool", 7.0, 2.8, 5, ("holo_magenta", "holo_violet"))):
        v = Mesh()
        for i, a, (x, y) in kit.around(count, r):
            fish(v, T((x, y, 1.0 * (i % 2))) @ R(a + pi / 2, 4, "Z"), long, mats[i % 2], mats[(i + 1) % 2])
        c.decor(A + name, v)
    v = Mesh()  # a drone with a parcel
    rbox(v, (0, 0, 0), (1.6, 1.0, 0.5), n["armor"], r=0.12)
    v.box((0.82, 0, 0), (0.06, 0.6, 0.2), n["cyan"])
    for a in (-1, 1):
        for b in (-1, 1):
            v.tube([(0.5 * a, 0.3 * b, 0.1), (1.3 * a, 1.1 * b, 0.3)], 0.08, n["dark"], n=6)
            looks.revolve(v, [(0.62, 0.25), (0.72, 0.25), (0.72, 0.4), (0.62, 0.4)], n["cyan" if a > 0 else "magenta"], n=16, matrix=T((1.3 * a, 1.1 * b, 0)))
            v.lathe([(0.6, 0.31), (0.6, 0.34)], n["holo_cyan"], n=12, matrix=T((1.3 * a, 1.1 * b, 0)))
    for b in (-0.4, 0.4):
        v.tube([(0, b, -0.2), (0, b * 0.6, -1.1)], 0.03, n["black"], n=4)
    rbox(v, (0, 0, -1.6), (1.1, 1.1, 1.0), n["orange"], r=0.06)
    v.box((0, 0, -1.6), (1.13, 0.16, 1.03), n["amber"])
    c.decor(A + "Drone", v)
    v = Mesh()  # a sign that turns: four boards of glyphs
    v.lathe([(0.3, -3.4), (0.3, 3.4)], n["steel"], n=10)
    for q in range(4):
        neon.signboard(c, v, R(q * pi / 2, 4, "Z") @ T((0, -2.0, 0)), 3.0, 4.4, ("magenta", "cyan", "amber", "green")[q])
    for z in (-2.6, 2.6):
        looks.annulus(v, 0.25, 2.5, z - 0.1, z + 0.1, n["dark"], n["violet"], n=24)
    c.decor(A + "TurningSign", v)
    for name, r, count, way in (("TrafficA", 66.0, 9, 1), ("TrafficB", 72.0, 8, -1)):  # around the whole arena
        v = Mesh()
        for i, a, (x, y) in kit.around(count, r):
            a += 0.17 * sin(i * 2.3)
            s = Mesh()
            flying_car(s, ("rose", "teal", "armor", "orange")[i % 4], ("cyan", "magenta")[i % 2])
            place(v, s, T((r * cos(a), r * sin(a), 2.5 * sin(i * 1.7))) @ R(a + way * pi / 2, 4, "Z") @ M.Scale(1.15, 4))
        c.decor(A + name, v)


def city():
    v, far = Mesh(), Mesh()
    for i, (x, y, w, d, high, crown) in enumerate(((-34, 128, 24, 20, 66, "magenta"), (6, 146, 26, 22, 69, "violet"), (44, 122, 22, 20, 66, "cyan"), (-98, 92, 26, 24, 60, "cyan"),
                                                   (100, 88, 26, 26, 68, "magenta"), (-112, 8, 24, 28, 46, "violet"), (112, -8, 22, 26, 54, "amber"))):
        neon.tower(c, v, far, x, y, w, d, -33, high, crown, steps=2 + i % 2)
        text = (None, "RAMEN", None, "OPEN", None, None, "TEA")[i]
        turn = R(radians({3: 45, 4: -45, 5: 90, 6: -90}.get(i, 0)), 4, "Z")
        out = {3: (w / 2 + 0.6, -d / 2 - 0.6), 4: (-w / 2 - 0.6, -d / 2 - 0.6), 5: (w / 2 + 0.6, 0), 6: (-w / 2 - 0.6, 0)}.get(i, (0, -d / 2 - 0.6))
        neon.signboard(c, v, T((x + out[0], y + out[1], 24 + 5 * (i % 3))) @ turn, 15 if text else 7, 6 if text else 18, ("magenta", "amber", "cyan")[i % 3], text)
    c.static(A + "City", v, far=far)


def arena():
    a = c.arena(deep=16)
    a.put(A + "Floor", 0, 0)
    a.put(A + "Gate", 0, 0)
    for name in ("Strings", "NoodleRobot", "Cat", "City"):
        a.put(A + name, 0, 0, solid=False)
    x, y = EAVES
    for theme, *at in (("noodles", -x, -8, 90), ("fish", -x, 8, 90), ("flowers", x, -8, -90), ("gadgets", x, 8, -90),
                       ("fish", -19, y, 180), ("flowers", -6.5, y, 180), ("gadgets", 6.5, y, 180), ("noodles", 19, y, 180)):
        a.put(A + "Stall_" + theme, *at[:2], -0.6, at[2], solid=False)
    for q in (-1, 1):
        for w in (-1, 1):
            a.put(A + "Mast", q * MAST, w * 30, 0.6, -90 * q, solid=False)
    up = QUAY[2]
    white, amber, cyan, magenta, violet = (1.0, 0.92, 0.85), (1.0, 0.6, 0.22), (0.3, 0.8, 1.0), (1.0, 0.25, 0.7), (0.6, 0.35, 1.0)
    for q in (-1, 1):
        for w in (-1, 1):
            a.goal(q * 43, w * 31, up)
            a.spawn(q * 48, w * 25.5, 90 + 90 * q, up)
            a.spawn(q * 42, w * 34.5, 90 + 90 * q, up)
            a.light(q * 42, w * 30, up + 12, (amber if q < 0 else magenta) if w < 0 else (violet if q < 0 else cyan), 11, 42)
            a.light(q * 18, w * 14, 12, white, 9, 36)
        for y in (-6, 6):
            a.spawn(q * 38.5, y, 90 + 90 * q)
        a.spawn(q * 21, -33.5, 90)
        a.goal(q * 34, -q * 5)
        a.light(q * 36, 0, 12, magenta if q < 0 else amber, 11, 42)
    a.light(0, -4, 14, white, 10, 38)
    a.light(0, -33, 12, amber, 11, 42)
    a.light(0, 17, 5, magenta, 9, 32)
    a.light(0, 14, 27, white, 14, 42)  # the cat's face
    a.light(-12, 13, 15, magenta, 10, 36)
    for x, y in ((0, 0), (0, 29.5), (0, -31), (-7.5, -8), (18, -31)):
        a.goal(x, y)
    return a


floor()
outside()
noodle_robot()
gate()
cat()
waving_arm()
bell()
paw()
warning()
THEMES = ("noodles", "fish", "gadgets", "flowers")  # clockwise from the north west
for name in THEMES:
    barge(name)
small_parts()
city()
CYCLE = 2 * (WAIT + MOVE)
print(f"barges: {TRAVEL:.2f} m, {TRAVEL / 2 * pi / MOVE:.2f} m/s, {TRAVEL / 2 * (pi / MOVE) ** 2:.2f} m/s2, {CYCLE:g} s per cycle")
parts = []
for i, theme in enumerate(THEMES):
    q, w = (-1, 1, 1, -1)[i], (1, 1, -1, -1)[i]
    parts.append(dict(type="slide", model="sumo_nm_" + theme, position=kit.world(q * (SQUARE + MARKET[0]) / 2, w * (BERTH + BARGE[0] / 2), 0), heading=90 * w, travel=round(TRAVEL, 4),
                      wait=WAIT, move=MOVE, phase=round(-CYCLE * i / 4 % CYCLE, 3), deck=True, reach=9))
LIFT, WINDUP, OUT = 44, 5, 2.7
beat = dict(wait=3.6, warn=1.5, out=OUT, hold=0.8, back=3.0)
tip = hypot(HINGE.y - PAW[2], HINGE.z - SOLE)
print(f"paw: up to {radians(LIFT + WINDUP) / 2 * pi / OUT * tip:.1f} m/s")
parts.append(dict(type="snap", model="sumo_nm_paw", position=kit.world(*HINGE), heading=0, **{"from": -LIFT, "to": 0}, windup=WINDUP, phase=0, **beat,
                  warnSound="alarm", hitSound="gong", reach=24, crush={"from": kit.world(PAW[0] + 0.1, PAW[2] + 0.1, -0.5), "to": kit.world(PAW[1] - 0.1, PAW[3] - 0.1, 2.6)}))


def add(name, *at, **motion):
    parts.append(kit.decor(A + name, position=kit.world(*at), **motion))


# the frame falls in the first 0.9 s of the paw's warning, stays until the paw is on its way up again and follows it
falls = dict(warn=0.8, out=0.9, back=2.2)
falls["wait"] = round(beat["wait"] - falls["warn"], 3)
falls["hold"] = round(sum(beat.values()) - sum(falls.values()), 3)
add("Warning", 0, 0, FRAME_UP, type="punch", heading=0, pitch=-90, travel=round(FRAME_UP - FRAME_LOW, 3), windup=0.4, phase=0, warnSound="bell", **falls)
add("Wave", *WAVE, type="swing", heading=0, angle=17, period=2.6, phase=0)
add("Bell", 0, 24.6, 21.6, type="swing", heading=90, angle=9, period=2.6, phase=0.6)
add("Tail", 11.5, 43.0, 9.4, type="swing", heading=90, angle=8, period=5.2, phase=0)
for i, (q, w) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
    add("Lanterns", q * (QUAY[0][1] + 1.8), w * 30, 11.1, type="swing", heading=90 * (i % 2), angle=7, period=3.4 + 0.4 * i, phase=0.7 * i)
for w in (-1, 1):
    add("CookArm", -ROBOT[0], w * 1.9, ROBOT[1], type="swing", heading=90, angle=16, period=2.2, phase=1.1 * (w > 0))
turning = dict(type="turntable", startAngle=0, speedUpTime=60)
add("FishRing", 0, CAT, 42.5, speedStart=0.35, speedEnd=0.35, **turning)
add("FishSchool", 40, 0, 15, speedStart=0.6, speedEnd=0.6, **turning)
add("TurningSign", 49.5, 0, 4.0, speedStart=0.7, speedEnd=0.7, **turning)
add("TrafficA", 0, 0, 22, speedStart=0.16, speedEnd=0.16, **turning)
add("TrafficB", 0, 0, -13, speedStart=-0.13, speedEnd=-0.13, **turning)
add("Drone", -58, -20, 16, type="slide", heading=60, travel=52, wait=1.5, move=12, phase=0)
add("Drone", 26, -47, 14, type="slide", heading=180, travel=52, wait=2, move=13, phase=7)
add("Drone", 57, 8, 18, type="slide", heading=115, travel=36, wait=1, move=10, phase=3)
c.save(arena(), parts, safezone=45, environment={"theme": "night", "time": 0.5, "fog": 0.004, "clouds": 0.45})
