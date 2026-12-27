"""Makes the arena HoverStation: a maglev station in the sky, where the trains cross the floor by the timetable.

Run from the repo root: blender -b --factory-startup --python tools/moving/hover_station.py

              C C C C C C C C / / / / B      C  concourse, floor at 3.5       /  ramps, always there
                L L                   B      L  the lift up to it (part)
    A N N N N N N N N N N N N N N N N B      N M S  the platforms north, middle and south, floor at 0
    A  >>express>>>   X               B      X  the level crossing over the bed of the express
    T M M M c M M M M X M M M M M M M B      T  the turntable that joins the platforms in the west (part), A the aprons to it
    A   [ sled ]          [      ]    B      B  boulevard, joins them in the east: the long way without any part
    A S S S S S S S S S S S S S S S S B      Y  service yard, floor at -3
         \\ \\ \\ Y Y Y Y / / /                 c  the mail crane
Everything that stands still and joins is one floor with the beds of the express and the sled as holes, only the roads and the parts have joints.
Five moving parts:
    express    (punch)      waits beside the crossing, sounds the alarm, shoots over it and comes back slower: sweeps cars into its bed
    sled       (slide)      a freight sled as wide as its track: a bridge at two stops, in between a ride, and a trap for who is halfway
    turntable  (turntable)  with a shunter in the middle
    crane      (swing)      a mail container that swings across the middle platform
    lift       (lift)       from the north platform to the concourse
What only looks: booms and holograms at the crossing in the beat of the express, trains on a loop around the station, the clock, drones.
"""
import sys
from math import atan2, cos, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import neon  # noqa: E402
from kit import Mesh, R, T, Vector  # noqa: E402
from looks import rbox  # noqa: E402
from mathutils.geometry import tessellate_polygon  # noqa: E402
from neon import COLORS, DOCK, LAP, rect  # noqa: E402

A = "HoverStation_"
k = neon.City("HoverStation")
m = k.m
FLAT = R(radians(-90), 4, "X")  # letters() that lie on a floor
WEST, EAST, BOULEVARD = -53.0, 42.0, 52.0  # x: the west end, where the platforms end and the east edge of the boulevard
NORTH, MIDDLE, SOUTH = (24.0, 38.0), (-6.0, 10.0), (-38.0, -24.0)  # y from, to of the platforms
APRON = -41.0  # x of its east edge
TABLE, TABLE_R, SLIT = (-47.0, 2.0), 11.0, 0.06  # the turntable, m between its edge and the platforms
COLLAR = 15.2  # radius of the floor around it, from apron to apron: no notch between them where a nose drops in
CROSS = 5.5  # m from the middle of the crossing to its sides
POST = 0.2  # m from the edges to the middle of the posts beside the crossing, half of one is 0.25: they stand against it
BED = (MIDDLE[1] + NORTH[0]) / 2  # y of the middle of the express track
TRAIN, TRAIN_W, TRAIN_H, HOVER, RUN = 7.5, 3.25, 4.6, 0.33, 20.0  # m: half its length and width, its top, its bottom, and from 0 to where it waits
SLED, SLED_STOP = (20.0, SOUTH[1] * -1 + MIDDLE[0] - 2 * DOCK), 18.0
FREIGHT = (SOUTH[1] + MIDDLE[0]) / 2
UPPER, HALL = 3.5, (-30.0, 14.0, 44.0, 56.0)  # the concourse
LIFT_X, LIFT = -20.0, (9.0, HALL[2] - NORTH[1] - 2 * DOCK)
YARD, PIT = -3.0, (-12.0, 12.0, -54.0, -41.0)
CRANE, PIVOT, HANG = (-17.0, 2.0), 13.0, 12.58  # the pivot of the mail crane, and m from there to the bottom of the container
TRUSSES, RIBS, ROOF_R, ROOF_H, ROOF_LOW = (-49, -35, -21, -7, 7, 21, 35, 49), (-49, -35, 35, 49), 70.0, 35.0, -8.0
SIGN = (-6.0, 62.0, 15.0)
CLOCK = (57.0, 2.0, 21.5)
LOOP = ((90.0, 1, "orange"), (97.0, -1, "teal"))  # radius, way and color of the trains around the station
LOOP_Z = 12.0


def d(v):
    return radians(v)


def arc(r, a0, a1, x, y, step=4.0):
    n = max(2, round(abs(a1 - a0) / step))
    return [(x + r * cos(d(a0 + (a1 - a0) * i / n)), y + r * sin(d(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def towards(x=None, y=None, side=1, r=TABLE_R + SLIT):
    """The angle on the edge around the turntable, or the circle r, where it crosses that x (side: north or south) or that y (always east)"""
    if x is not None:
        return atan2(side * sqrt(r * r - (x - TABLE[0]) ** 2), x - TABLE[0]) / pi * 180
    return atan2(y - TABLE[1], sqrt(r * r - (y - TABLE[1]) ** 2)) / pi * 180


def paint(v, outline, z, mat, matrix=None, uv=3.0, up=0.0):
    """On a floor: 1 cm high, no collision"""
    looks.plate(v, outline, z + 0.01 + up, 0.05, m[mat], matrix=matrix, uv=uv)


def write(v, text, size, x, y, z, turn=0, mat="white"):
    looks.letters(v, text, size, 0.02, m[mat], T((x, y, z + 0.002)) @ R(d(turn), 4, "Z") @ FLAT)


def grid(c, counts, place, mat):
    """A closed box of counts = (nx, ny, nz) cells, place(i, j, k) says where its corners are: collision with small triangles"""
    ids, verts, faces = {}, [], []

    def p(*at):
        if at not in ids:
            ids[at] = len(verts)
            verts.append(place(*at))
        return ids[at]
    for axis in range(3):
        a, b = (axis + 1) % 3, (axis + 2) % 3
        for end in (0, counts[axis]):
            for i in range(counts[a]):
                for j in range(counts[b]):
                    corners = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        at = [0, 0, 0]
                        at[axis], at[a], at[b] = end, i + di, j + dj
                        corners.append(p(*at))
                    faces.append(tuple(corners if end else corners[::-1]))
    c.add(verts, faces, mat)


def block(c, center, size, counts, mat):
    grid(c, counts, lambda *at: tuple(center[q] + size[q] * (at[q] / counts[q] - 0.5) for q in range(3)), mat)


# ---------------------------------------------------------------- trains

def hull(x, half, wide, high, nose=4.0, tip=1.9):
    """Half its width and its top at x: a bullet at both ends, blunt enough to push a car and not lift it"""
    t = max(0.0, (abs(x) - half + nose) / nose)
    return wide - 0.5 * t * t, high - (high - tip) * t ** 1.7


def train(v, half, wide, high, base, body="orange", trim="armor", front=(True, True), matrix=None):
    """A carriage along x, bullet-nosed where front says so (west, east)"""
    xs = [-half + 2 * half * i / 24 for i in range(25)]
    rings = []
    for x in xs:
        w, h = hull(x, half, wide, high) if front[x > 0] else (wide, high)
        rings.append([(x, y * w, base + (h - base) * z) for y, z in ((1, 0.5), (1, 0.76), (0.8, 0.94), (0.4, 1), (-0.4, 1), (-0.8, 0.94), (-1, 0.76), (-1, 0.5), (-1, 0.1), (-0.86, 0), (0.86, 0), (1, 0.1))])
    v.loft(rings, [m[q] for q in ("black", trim, body, trim, body, trim, "black", body, "cyan", "dark", "cyan", body)], matrix=matrix)
    z0, z1 = base + (high - base) * 0.53, base + (high - base) * 0.73
    straight = half - 4.3
    count = max(2, int(2 * straight / 1.5))
    for s in (-1, 1):
        for i in range(count):  # lit windows, a door in the middle
            x = -straight + 2 * straight * (i + 0.5) / count
            v.box((x, s * wide, (z0 + z1) / 2), (2 * straight / count - 0.35, 0.08, z1 - z0), m["amber" if i % 4 else "white"], matrix=matrix)
        v.box((0, s * wide, base + 0.95), (2 * straight, 0.06, 0.12), m["amber"], matrix=matrix)
        for i in range(4):
            v.box((-straight + 2 * straight * i / 3, s * (wide - 0.02), base + 0.55), (0.12, 0.08, 0.7), m["dark"], matrix=matrix)
    for i in range(3):  # fins on its roof
        rbox(v, (-2.4 + 2.4 * i, 0, high + 0.12), (1.5, 1.6, 0.35), m["dark"], r=0.12, matrix=matrix)
    for s, bullet in zip((-1, 1), front):
        if not bullet:
            continue
        w, h = hull(half, half, wide, high)
        for y in (-0.62, 0.62):  # headlamps, and red bars: it strikes
            v.box((s * (half - 0.02), y * w, base + (h - base) * 0.72), (0.16, 1.0, 0.26), m["white"], matrix=matrix)
        v.box((s * (half + 0.02), 0, base + 0.25), (0.16, 2 * w * 0.84, 0.2), m["red"], matrix=matrix)
        v.box((s * (half + 0.01), 0, base + (h - base) * 0.45), (0.12, 2 * w * 0.9, 0.12), m["red"], matrix=matrix)
        for i in range(3):  # the windscreen: dark bars over the slope of the nose
            x = half - 1.5 - 0.62 * i
            a, b = hull(x, half, wide, high), hull(x - 0.5, half, wide, high)
            v.loft([[(s * q, y * e[0] * 0.38, z) for y, z in ((-1, e[1] - 0.12), (1, e[1] - 0.12), (1, e[1] + 0.04), (-1, e[1] + 0.04))] for q, e in ((x, a), (x - 0.5, b))], m["black"], matrix=matrix)


def express():
    v, c = Mesh(), Mesh()
    train(v, TRAIN, TRAIN_W, TRAIN_H, HOVER)
    for s in (-1, 1):
        looks.letters(v, "EXPRESS", 0.62, 0.04, m["white"], T((0, s * (TRAIN_W + 0.02), 1.75)) @ R(d(0 if s < 0 else 180), 4, "Z"))
        for i in range(4):  # the magnets under it
            v.box((-5.4 + 3.6 * i, s * 1.9, HOVER - 0.02), (2.6, 1.3, 0.1), m["cyan"])
    xs = (-7.5, -6.2, -4.9, -3.6, -1.2, 1.2, 3.6, 4.9, 6.2, 7.5)

    def place(i, j, n):
        w, h = hull(xs[i], TRAIN, TRAIN_W, TRAIN_H)
        return xs[i], w * (0.78 if n == 2 else 1) * (-1 + 2 * j / 3), HOVER + (h - HOVER) * (0, 0.55, 0.97)[n]
    grid(c, (9, 3, 2), place, m["orange"])
    k.prop("sumo_hs_express", "Maglev express", v, c, ground="metal", friction=0.3)


# ---------------------------------------------------------------- the floor

def outline():
    r = TABLE_R + SLIT
    x, y = TABLE
    return [(BOULEVARD - 4, SOUTH[0]), (BOULEVARD, SOUTH[0] + 4), (BOULEVARD, 52), (BOULEVARD - 3, 55), (40, 55), (40, NORTH[1]), (WEST + 4, NORTH[1]), (WEST, NORTH[1] - 4),
            *arc(r, towards(x=WEST), towards(x=WEST, side=-1), x, y), (WEST, SOUTH[0] + 4), (WEST + 4, SOUTH[0]),
            (-40, SOUTH[0]), (-40, -53), (-28, -53), (-28, SOUTH[0]), (28, SOUTH[0]), (28, -53), (40, -53), (40, SOUTH[0])]


def beds():
    """The holes in the floor, clockwise: where the express and the sled go. In the west they end at the collar around the turntable"""
    x, y, r = *TABLE, COLLAR
    return [[(APRON, NORTH[0]), (EAST, NORTH[0]), (EAST, MIDDLE[1]), *arc(r, towards(y=MIDDLE[1], r=r), towards(x=APRON, r=r), x, y)],
            [(EAST, MIDDLE[0]), (EAST, SOUTH[1]), (APRON, SOUTH[1]), *arc(r, towards(x=APRON, side=-1, r=r), towards(y=MIDDLE[0], r=r), x, y)]]


def pierced(c, rings, layers, mats):
    """looks.plate with holes. rings: the outline counterclockwise, the holes clockwise. layers: (m inwards, z) from below to the top, mats: of the bottom, between the layers, of the top"""
    verts, faces, names, caps = [], [], [], []
    for n, (inwards, z) in enumerate(layers):
        starts = []
        for ring in rings:
            starts.append(len(verts))
            verts += [(*p, z) for p in (looks.inset(ring, inwards) if inwards else ring)]
        caps.append(starts)
    for a, b, mat in zip(caps, caps[1:], mats[1:]):
        for ring, s0, s1 in zip(rings, a, b):
            for i in range(len(ring)):
                j = (i + 1) % len(ring)
                faces.append((s0 + i, s0 + j, s1 + j, s1 + i))
                names.append(mat)
    size = sum(len(ring) for ring in rings)
    for start, up, mat in ((0, False, mats[0]), (caps[-1][0], True, mats[-1])):
        flat, at = [], start
        for ring in rings:
            flat.append([Vector((*verts[at + i][:2], 0)) for i in range(len(ring))])
            at += len(ring)
        for t in tessellate_polygon(flat):
            p, q, r = (verts[start + i] for i in t)
            turn = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
            if abs(turn) > 1e-9:
                faces.append(tuple(start + i for i in (t if (turn > 0) == up else t[::-1])))
                names.append(mat)
    assert len(verts) == size * len(layers)
    c.add(verts, faces, names, uv=6.0)


def lamp(v, s, x, y, turn, z=0.0, color="cyan"):
    """A lamp post against an edge, turn: where the floor is"""
    at = T((x, y, z)) @ R(d(turn), 4, "Z")
    v.box((0.25, 0, -0.74), (0.9, 0.5, 0.4), m["dark"], matrix=at)
    v.tube([(0, 0, -0.9), (0, 0, 4.6), (0.4, 0, 5.4), (1.5, 0, 5.7)], [0.16, 0.12, 0.1, 0.08], m["steel"], n=6, matrix=at)
    v.box((1.7, 0, 5.62), (1.3, 0.42, 0.14), m[color], matrix=at)
    v.box((0, 0, 1.2), (0.34, 0.34, 0.5), m["dark"], matrix=at)
    s.box((0, 0, 1.8), (0.3, 0.3, 5.4), m["dark"], matrix=at)


def kiosk(v, s, x, y, turn, z, color, text):
    """A stall on brackets against an edge, 5 cm into it so nothing falls between, its counter to the floor (turn: where that is)"""
    at = T((x, y, z)) @ R(d(turn), 4, "Z")
    s.box((0, 0, 1.2), (2.2, 5.0, 3.6), m["dark"], matrix=at)
    rbox(v, (0, 0, -0.33), (2.2, 5.0, 0.6), m["dark"], matrix=at)
    rbox(v, (-0.95, 0, 1.4), (0.3, 5.0, 2.9), m["teal"], matrix=at)
    for q in (-1, 1):
        rbox(v, (0, q * 2.36, 1.4), (2.2, 0.28, 2.9), m["teal"], matrix=at)
        v.tube([(-0.9, q * 1.8, -0.5), (1.2, q * 1.8, -2.0)], 0.12, m["steel"], n=6, matrix=at)
    rbox(v, (0.7, 0, 0.55), (0.75, 4.6, 1.1), m["steel"], matrix=at)
    v.box((1.09, 0, 0.55), (0.04, 4.0, 0.12), m[color], matrix=at)
    rbox(v, (0.1, 0, 2.9), (2.7, 5.3, 0.2), m["dark"], matrix=at)
    for i in range(6):  # what it sells
        v.lathe([(0.2, 1.1), (0.2, 1.45), (0.08, 1.6)], m[("amber", "magenta", "green")[i % 3]], n=8, matrix=at @ T((0.6, -1.9 + 0.75 * i, 0)))
    for i in range(3):
        v.box((-0.74, -1.5 + 1.5 * i, 1.75), (0.08, 1.2, 1.1), m["circuit_cyan"], matrix=at)
    neon.signboard(k, v, at @ T((1.1, 0, 3.6)) @ R(d(90), 4, "Z"), 4.4, 1.0, color, text)


def thruster(v, x, y, top, r):
    """What keeps the station in the air"""
    v.lathe([(r * 0.5, top - 4.6), (r * 0.95, top - 4.4), (r, top - 3.2), (r * 0.7, top - 2.2), (r * 0.8, top - 1.0), (r * 0.55, top)], [m[q] for q in ("dark", "steel", "steel", "dark", "steel", "dark", "dark")], n=16, matrix=T((x, y, 0)))
    v.lathe([(r * 0.12, top - 7.6), (r * 0.72, top - 4.55)], m["holo_cyan"], n=16, matrix=T((x, y, 0)))
    v.lathe([(r * 0.8, top - 4.52), (r * 0.8, top - 4.38)], m["cyan"], n=16, matrix=T((x, y, 0)))
    looks.annulus(v, r * 0.98, r * 1.06, top - 3.9, top - 3.6, m["amber"], n=16, matrix=T((x, y, 0)))


def floor():
    v, s = Mesh(), Mesh()
    rings, deep = [outline(), *beds()], 2.2  # the same looks as neon.deck
    pierced(v, rings, [(0, -deep), (0, -0.3), (0, 0), (0.35, 0)], [m[q] for q in ("dark", "dark", "cyan", "cyan", "tile")])
    pierced(s, rings, [(0, -deep), (0, 0)], [m["tile"]] * 3)
    pierced(v, [looks.inset(ring, 0.55) for ring in rings], [(0, -deep - 1.25), (0, -deep + 0.05)], [m["dark"]] * 3)
    neon.road(k, v, s, (0, MIDDLE[1], 0), (0, NORTH[0], 0), 2 * CROSS, "asphalt")
    # the concourse, the yard and the ramps to them
    neon.deck(k, v, s, rect(*HALL), UPPER, 4.7, "tile", side="facade", uv=8.0)
    neon.road(k, v, s, (HALL[1], 50, UPPER), (40, 50, 0), 9)
    neon.deck(k, v, s, rect(*PIT), YARD, 1.8, "asphalt")
    for q in (-1, 1):
        neon.road(k, v, s, (q * 28, -46.5, 0), (q * 12, -46.5, YARD), 9)
        for i in range(3):
            neon.arrow(k, v, q * (37.5 - 2.6 * i), -46.5, 0, 90 + 90 * q, 1.8)
    for i in range(3):
        neon.arrow(k, v, 47.5 - 2.6 * i, 50, 0, 180, 1.8)
    # on the platforms: a line along the tracks, their numbers, and where the sled stops
    for y, spans in ((MIDDLE[1] - 1.5, ((-33, -7), (7, 41))), (NORTH[0] + 1.5, ((-40, -7), (7, 41))), (MIDDLE[0] + 1.5, ((-33, 41),)), (SOUTH[1] - 1.5, ((-40, 41),))):
        for x0, x1 in spans:
            paint(v, rect(x0, x1, y - 0.3, y + 0.3), 0, "hazard")
    for y, side in ((MIDDLE[0] + 2.6, 90), (SOUTH[1] - 2.6, -90)):
        for x in (-SLED_STOP, SLED_STOP):
            for q in (-1, 1):  # corners around the place, arrows onto it
                paint(v, rect(x - 0.25 + q * 9.2, x + 0.25 + q * 9.2, y - 0.5, y + 0.5), 0, "amber")
                neon.arrow(k, v, x + 5 * q, y, 0, side + 180, 1.4)
    for text, x, y in (("1", 16, 31), ("1", -34, 31), ("2", 21, 2), ("2", -29.5, 2), ("3", 17, -31), ("3", -17, -31)):
        looks.annulus(v, 2.5, 2.75, -0.03, 0.01, m["blue"], n=36, matrix=T((x, y, 0)))
        write(v, text, 2.6, x, y, 0, 0, "cyan")
    write(v, "LEVEL CROSSING", 0.8, 0, NORTH[0] + 3.6, 0, 180, "amber")
    write(v, "LEVEL CROSSING", 0.8, 0, MIDDLE[1] - 3.6, 0, 0, "amber")
    write(v, "CONCOURSE", 0.9, LIFT_X, NORTH[1] - 2.2, 0, 0, "green")
    write(v, "CONCOURSE", 1.6, 0, 50, UPPER, 0, "cyan")
    write(v, "SERVICE YARD", 1.3, 0, -47.5, YARD, 0, "cyan")
    for y in (-14, 17):  # the boulevard: the way that always works
        for i in range(3):
            neon.arrow(k, v, 47, y - 2.4 + 2.4 * i, 0, 90 if y > 0 else -90, 1.8)
    for x0, x1, y0, y1 in ((EAST + 1.2, EAST + 1.45, -34, 34), (BOULEVARD - 1.45, BOULEVARD - 1.2, -32, 48)):
        paint(v, rect(x0, x1, y0, y1), 0, "blue")
    for x, y0, y1 in ((-47, 16, 21.5), (-47, -17.5, -12)):  # tracks painted towards the turntable
        for q in (-1, 1):
            paint(v, rect(x + q * 0.9 - 0.15, x + q * 0.9 + 0.15, y0, y1), 0, "cyan")
        for i in range(5):
            paint(v, rect(x - 1.7, x - 1.2, y0 + 0.4 + i, y0 + 0.75 + i), 0, "white")
            paint(v, rect(x + 1.2, x + 1.7, y0 + 0.4 + i, y0 + 0.75 + i), 0, "white")
    neon.danger(k, v, -CROSS + 0.5, CROSS - 0.5, BED - TRAIN_W - 0.8, BED + TRAIN_W + 0.8, LAP)
    for q in (-1, 1):
        for y, turn in ((BED - TRAIN_W - 2, 90), (BED + TRAIN_W + 2, -90)):
            neon.arrow(k, v, 2.6 * q, y, LAP, turn, 1.4)
    neon.danger(k, v, CRANE[0] - 2.9, CRANE[0] + 2.9, MIDDLE[0] + 0.45, MIDDLE[1] - 0.45, 0.006)  # over the lines along the platform
    write(v, "MAIL DROP", 0.9, CRANE[0], CRANE[1], 0, 90, "red")
    k.static(A + "Floor", v, s)


def below():
    """Tracks, trusses, engines, pipes: all under the floor, no car gets there"""
    v = Mesh()
    for y, z, half in ((BED, -1.35, 1.9), (FREIGHT, -3.0, 5.5)):  # the glowing rails, from the apron to under the boulevard
        for q in (-1, 1):
            v.box((0.5, y + q * half, z - 0.55), (86, 0.9, 1.1), m["dark"])
            v.box((0.5, y + q * half, z + 0.02), (86, 0.34, 0.1), m["cyan" if y > 0 else "amber"])
            for i in range(29):
                v.box((-42 + 3 * i, y + q * half, z - 0.3), (0.5, 1.15, 0.5), m["steel"])
        for i in range(15):
            x = -41 + 6 * i
            v.box((x, y, z - 0.85), (0.6, 2 * half, 0.4), m["steel"])
        for i in range(8):  # cross beams that hold it
            v.box((-38 + 11 * i, y, z - 1.5), (0.8, 24 if y > 0 else 28, 0.7), m["dark"])
    for x in TRUSSES:  # what carries the station, the arches of the roof stand on four of them
        v.tube([(x, -ROOF_R, ROOF_LOW), (x, ROOF_R, ROOF_LOW)], 0.6, m["steel"], n=6)
        for y in (-31, 2, 31):
            if hypot(x - TABLE[0], y - TABLE[1]) > 9 or y != 2:
                v.lathe([(0.5, ROOF_LOW), (0.55, -5.5), (1.4, -3.3)], m["dark"], n=10, matrix=T((x, y, 0)))
    v.lathe([(1.2, -13), (2.2, -9), (2.2, -4), (5.0, -2.2)], [m[q] for q in ("dark", "steel", "dark", "dark", "dark")], n=20, matrix=T((*TABLE, 0)))  # the bearing of the turntable
    looks.annulus(v, 2.2, 2.35, -7, -6.6, m["cyan"], n=20, matrix=T((*TABLE, 0)))
    for x, y in ((-47, 31), (-47, -31), (-10, 31), (24, 31), (47, 31), (47, 2), (47, -31), (14, -31), (-20, -31), (14, 2)):
        thruster(v, x, y, -3.3, 2.7)
    thruster(v, *TABLE, -12, 3.2)
    for x, y in ((-22, 50), (4, 50)):
        thruster(v, x, y, -1.3, 2.5)
    thruster(v, 0, -47.5, -6.0, 2.5)
    for i in range(7):  # cables that hang between the platforms' undersides
        x = -36 + 12 * i
        for y0, y1, z in ((-24, -6, -3.6), (10, 24, -3.4), (-41, -38, -3.0)):
            looks.rope(v, (x + 2, y0 - 1, z), (x + 3, y1 + 1, z), 1.6, 0.09, m["rubber"], n=5)
            looks.rope(v, (x + 2.4, y0 - 1, z), (x + 2.7, y1 + 1, z), 2.3, 0.07, m["rose"], n=5)
    for y, z in ((SOUTH[0] + 0.03, -1.1), (NORTH[1] - 0.03, -1.1)):  # pipes and vents along the outer faces
        q = 1 if y > 0 else -1
        for x0, x1 in (((-26, 26),) if y < 0 else ((-48, -26), (-14, 39))):
            v.tube([(x0, y + q * 0.25, z), (x1, y + q * 0.25, z)], 0.17, m["orange"], n=6)
            v.tube([(x0 + 1, y + q * 0.2, z - 0.5), (x1 - 1, y + q * 0.2, z - 0.5)], 0.1, m["steel"], n=6)
            for i in range(int((x1 - x0) / 7)):
                rbox(v, (x0 + 4 + 7 * i, y + q * 0.35, z - 0.25), (1.6, 0.6, 1.1), m["steel"], r=0.1)
                v.box((x0 + 4 + 7 * i, y + q * 0.66, z - 0.25), (1.1, 0.04, 0.5), m["circuit_cyan"])
    k.static(A + "Below", v)


# ---------------------------------------------------------------- the station

def arch(y):
    return ROOF_LOW + ROOF_H * sqrt(max(0.0, 1 - (y / ROOF_R) ** 2))


def roof():
    """A hall of light: two arches at both ends, open sky in between so the floor stays in sight, one rail along the ridge"""
    v, far = Mesh(), Mesh()
    n = 32
    for x in RIBS:
        curve = [(x, ROOF_R * -cos(pi * i / n), ROOF_LOW + ROOF_H * sin(pi * i / n)) for i in range(n + 1)]
        v.tube(curve, 0.6, m["armor"], n=8)
        far.tube(curve[::2], 0.7, m["cyan"], n=4)
        out = 1 if x > 0 else -1
        for q in (-1, 1):  # light along both of its sides
            v.tube([(x + 0.52 * q, y, z) for _, y, z in curve[1:-1]], 0.17, m["cyan" if q == out else "blue"], n=5)
        for i in range(2, n - 1, 2):
            looks.revolve(v, [(0.55, -0.3), (0.74, -0.3), (0.74, 0.3), (0.55, 0.3)], m["dark"], n=8, matrix=T(curve[i]) @ (Vector(curve[i + 1]) - Vector(curve[i - 1])).to_track_quat("Z", "Y").to_matrix().to_4x4())
        for q in (-1, 1):  # its foot stands on an engine
            v.lathe([(1.0, ROOF_LOW - 1.5), (1.7, ROOF_LOW - 0.8), (1.5, ROOF_LOW + 1.0), (0.6, ROOF_LOW + 2.2)], [m[e] for e in ("steel", "dark", "dark", "dark", "dark")], n=12, matrix=T((x, q * ROOF_R, 0)))
            v.lathe([(0.2, ROOF_LOW - 4), (1.2, ROOF_LOW - 1.45)], m["holo_cyan"], n=12, matrix=T((x, q * ROOF_R, 0)))
    for i in (4, 9, 23, 28):  # beams between the two arches of an end
        y, z = ROOF_R * -cos(pi * i / n), ROOF_LOW + ROOF_H * sin(pi * i / n)
        for a, b in (RIBS[:2], RIBS[2:]):
            v.tube([(a - 1.5, y, z), (b + 1.5, y, z)], 0.24, m["steel"], n=6)
            for x in (a - 1.5, b + 1.5):
                v.ball((x, y, z), 0.42, m["red"], n=8)
    ridge = ROOF_LOW + ROOF_H
    v.tube([(RIBS[0] - 3, 0, ridge), (RIBS[-1] + 3, 0, ridge)], 0.32, m["steel"], n=6)
    far.tube([(RIBS[0] - 3, 0, ridge), (RIBS[-1] + 3, 0, ridge)], 0.4, m["steel"], n=4)
    for x, y in ((RIBS[0], -31), (RIBS[0], 31), (RIBS[1], 31), (RIBS[2], -31), (RIBS[-1], -31), (RIBS[-1], 31)):  # lamps that hang from the arches
        z = arch(y) - 0.5
        v.tube([(x, y, z), (x, y, z - 6)], 0.05, m["rubber"], n=4)
        v.lathe([(0.9, z - 6.7), (0.8, z - 6.4), (0.2, z - 6)], m["dark"], n=10, matrix=T((x, y, 0)))
        v.lathe([(0.75, z - 6.8), (0.75, z - 6.68)], m["white"], n=10, matrix=T((x, y, 0)))
    # the name of the station, behind the concourse on its own masts
    x, y, z = SIGN
    v.box((x, y, z), (47, 0.4, 5.6), m["black"])  # between the two sides: else one reads the back one mirrored through it
    for q, turn in ((-1, 0), (1, 180)):
        looks.letters(v, "MAGLEV STATION", 4.2, 0.5, m["cyan"], T((x, y + q * 0.5, z)) @ R(d(turn), 4, "Z"))
    for e in (-3.0, 3.0):
        v.tube([(x - 24, y, z + e), (x + 24, y, z + e)], 0.2, m["magenta"], n=6)
    for q in (-1, 1):
        rbox(v, (x + q * 23.8, y, z), (0.9, 0.9, 6.6), m["dark"], r=0.15)
        v.tube([(x + q * 23.8, y, z - 3), (x + q * 23.8, y, ROOF_LOW)], 0.45, m["steel"], n=8)
        v.tube([(x + q * 23.8, y, ROOF_LOW + 1), (x + q * 12, y, z - 3)], 0.2, m["steel"], n=6)
        v.lathe([(0.3, ROOF_LOW - 3.4), (1.2, ROOF_LOW - 0.9)], m["holo_cyan"], n=12, matrix=T((x + q * 23.8, y, 0)))
        v.lathe([(0.9, ROOF_LOW - 1), (1.6, ROOF_LOW - 0.4), (1.4, ROOF_LOW + 0.8), (0.5, ROOF_LOW + 1.6)], m["dark"], n=12, matrix=T((x + q * 23.8, y, 0)))
    # the beam the mail crane hangs from
    x, y = CRANE
    top = arch(y) - 1.6
    for q in (-1, 1):
        v.tube([(x + q * 2.6, y, top), (x + q * 2.6, 0, ROOF_LOW + ROOF_H)], 0.22, m["orange"], n=6)
        v.tube([(x + 2.9 * q, y, top), (x + 2.9 * q, y, PIVOT - 0.2)], 0.34, m["orange"], n=8)
        v.tube([(x + 2.9 * q, y - 2.8, top), (x + 2.9 * q, y, PIVOT + 1.6)], 0.16, m["steel"], n=6)
        v.tube([(x + 2.9 * q, y + 2.8, top), (x + 2.9 * q, y, PIVOT + 1.6)], 0.16, m["steel"], n=6)
        rbox(v, (x + 2.9 * q, y, PIVOT), (0.5, 1.5, 1.7), m["steel"], r=0.15)
        v.ball((x + 2.9 * q, y, PIVOT + 1.2), 0.42, m["red"], n=10)
    rbox(v, (x, y, top), (6.6, 6.4, 0.9), m["dark"], r=0.2)
    for i in range(4):
        v.tube([(x - 2.9, y, PIVOT + 2 + 2.6 * i), (x + 2.9, y, PIVOT + 4.6 + 2.6 * i)], 0.12, m["steel"], n=5)
    k.static(A + "Roof", v, far=far)


def board(v, matrix, w, h, title):
    """A departure board facing -y of its matrix: rows of a writing nobody can read"""
    rbox(v, (0, 0.35, 0), (w + 0.8, 0.6, h + 0.8), m["dark"], matrix=matrix)
    v.box((0, 0.03, 0), (w, 0.1, h), m["black"], matrix=matrix)
    looks.letters(v, title, h * 0.15, 0.08, m["white"], matrix @ T((0, -0.05, h * 0.37)))
    v.box((0, -0.04, h * 0.25), (w * 0.94, 0.05, 0.08), m["cyan"], matrix=matrix)
    rows = max(3, int(h * 0.7 / 1.0))
    for i in range(rows):
        z = h * 0.25 - h * 0.7 * (i + 0.65) / rows
        high = h * 0.7 / rows * 0.62
        for x0, x1, color in ((-0.46, -0.28, "amber"), (-0.22, 0.26 - 0.07 * (i * 5 % 3), "cyan"), (0.36, 0.46, "green" if i % 3 else "magenta")):
            a, b = x0 * w, x1 * w
            u = (b - a) / high / 4
            verts = [(a, -0.03, z - high / 2), (b, -0.03, z - high / 2), (b, -0.03, z + high / 2), (a, -0.03, z + high / 2)]
            verts += [(p[0], 0.02, p[2]) for p in verts]
            row = (i % 4) / 4
            v.add(verts, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], [m["sign_" + color]] + [m["black"]] * 5,
                  uvs=[[(i * 0.25, row), (i * 0.25 + u, row), (i * 0.25 + u, row + 0.25), (i * 0.25, row + 0.25)]] + [[(0, 0)] * 4] * 5, matrix=matrix)


def dressing():
    v, s = Mesh(), Mesh()
    # the crossing: posts of the booms in the corners beside it, against both edges, see boom()
    for q in (-1, 1):
        for y, face in ((MIDDLE[1] + POST, -1), (NORTH[0] - POST, 1)):
            x = q * (CROSS + POST)
            rbox(v, (x, y, 1.0), (0.5, 0.5, 5.6), m["dark"], r=0.08)
            s.box((x, y, 1.0), (0.5, 0.5, 5.6), m["dark"])
            for i in range(4):
                v.box((x, y, 0.4 + 0.9 * i), (0.54, 0.54, 0.3), m["amber"])
            v.ball((x, y, 4.0), 0.3, m["red"], n=10)
            sign = T((x + q * 0.3, y + face * 0.32, 2.75)) @ R(d(0 if face < 0 else 180), 4, "Z")
            for turn in (45, -45):  # the cross that every level crossing has
                v.box((0, 0, 0), (1.7, 0.08 + 0.02 * (turn > 0), 0.28), m["white"], matrix=sign @ R(d(turn), 4, "Y"))
    for x, y, turn in ((-40.1, -46, 0), (52.1, -22, 180), (52.1, 12, 180), (52.1, 38, 180), (-53.1, -31, 0), (-53.1, 31, 0), (22, -38.1, 90)):
        lamp(v, s, x, y, turn)
    for x, y, turn, z in ((-30.1, 47, 0, UPPER), (-12, 56.1, -90, UPPER), (10, 56.1, -90, UPPER), (-6, -54.1, 90, YARD), (6, -54.1, 90, YARD)):
        lamp(v, s, x, y, turn, z, "magenta")
    for args in ((53.05, -8, 180, 0, "magenta", "NOODLES"), (53.05, 24, 180, 0, "green", "TICKETS"), (-12, -39.05, 90, 0, "amber", "COFFEE"), (-22, 57.05, -90, UPPER, "magenta", "SNACKS"),
                 (0, 57.05, -90, UPPER, "cyan", "LOUNGE"), (-34, -54.05, 90, 0, "cyan", "TOOLS")):
        kiosk(v, s, *args)
    # the big board and the clock over the boulevard, boards over the platforms
    west = R(d(-90), 4, "Z")  # turns what faces -y to -x
    x, y, z = CLOCK
    board(v, T((x, y, 10.5)) @ west, 22, 6.5, "DEPARTURES")
    dial = T((x, y, z)) @ R(d(-90), 4, "Y")  # +z points to -x, +x up
    v.lathe([(6.3, -1.2), (6.5, -0.9), (6.5, 0.0), (6.1, 0.12)], m["dark"], n=40, matrix=dial)
    looks.annulus(v, 6.0, 6.35, 0.05, 0.3, m["cyan"], n=40, matrix=dial)
    v.lathe([(5.95, 0.1), (5.95, 0.16)], m["teal"], n=40, matrix=dial)
    for i in range(12):
        v.box((5.2 if i % 3 else 4.9, 0, 0.2), (0.9 if i % 3 else 1.6, 0.25 if i % 3 else 0.5, 0.12), m["white"], matrix=dial @ R(i * pi / 6, 4, "Z"))
    neon.signboard(k, v, T((x + 1.2, y, z)) @ R(d(90), 4, "Z"), 9, 3.0, "magenta", "EAST GATE")  # its back
    for q in (-1, 1):
        v.tube([(x + 1.0, y + q * 9, -8), (x + 1.0, y + q * 9, 14), (x + 1.0, y + q * 5.5, 19)], 0.5, m["steel"], n=8)
        v.tube([(49, y + q * 9, -8), (x + 1.0, y + q * 9, -8)], 0.5, m["steel"], n=6)
    for x, y, title in ((RIBS[2], 31, "PLATFORM 1"), (RIBS[1], -31, "PLATFORM 3")):
        for turn in (90, -90):
            board(v, T((x + (0.36 if turn == 90 else -0.36), y, 9.6)) @ R(d(turn), 4, "Z"), 9, 3.6, title)
        for q in (-1, 1):
            v.tube([(x, y + q * 3.5, 11.5), (x, y + q * 3.5, arch(y + q * 3.5) - 0.6)], 0.09, m["steel"], n=5)
    k.static(A + "Dressing", v, s)


def city():
    v, far = Mesh(), Mesh()
    for r, _, _ in LOOP:  # the loop line around the station
        for mesh, n in ((v, 72), (far, 24)):
            looks.annulus(mesh, r - 1.3, r + 1.3, LOOP_Z - 1.3, LOOP_Z - 0.3, m["steel"], n=n)
        for q in (-1, 1):
            looks.annulus(v, r + q * 0.8 - 0.12, r + q * 0.8 + 0.12, LOOP_Z - 0.32, LOOP_Z - 0.2, m["cyan"], n=72)
    for i in range(10):
        a = d(18 + 36 * i)
        x, y = 93.5 * cos(a), 93.5 * sin(a)
        v.tube([(x, y, -33), (x, y, LOOP_Z - 2.4)], [2.2, 1.0], m["dark"], n=8)
        rbox(v, (0, 0, LOOP_Z - 1.9), (11, 2.2, 1.2), m["dark"], r=0.3, matrix=T((x, y, 0)) @ R(a, 4, "Z"))
        far.tube([(x, y, -33), (x, y, LOOP_Z - 1.3)], 1.5, m["dark"], n=4)
    for i, (x, y, w, t, high, crown) in enumerate(((-121, 30, 17, 20, 52, "magenta"), (-112, -72, 18, 18, 38, "cyan"), (-50, 134, 24, 16, 62, "violet"), (44, 138, 18, 16, 44, "cyan"),
                                                   (119, 62, 18, 22, 58, "magenta"), (118, -52, 16, 16, 40, "violet"), (24, -134, 24, 16, 34, "magenta"))):
        neon.tower(k, v, far, x, y, w, t, -33, high, crown, 2 + i % 2)
    neon.signboard(k, v, T((-50, 125.5, 20)), 5, 25, "cyan")
    neon.signboard(k, v, T((-112, 30, 22)) @ R(d(90), 4, "Z"), 5, 25, "amber")
    neon.signboard(k, v, T((109.6, 62, 24)) @ R(d(-90), 4, "Z"), 6, 24, "magenta")
    # a siding with trains that wait for tomorrow
    for y, x, z, body in ((-66, -14, -2.6, "teal"), (-66, 14.5, -2.6, "teal"), (66, 24, -1.6, "rose")):
        train(v, 13.5, 3.0, 4.4, 0, body, matrix=T((x, y, z)))
        v.box((x, y, z - 1.1), (29, 2.4, 1.4), m["dark"])
        for q in (-1, 1):
            v.box((x, y + q * 1.35, z - 0.7), (29, 0.2, 0.2), m["cyan"])
        far.box((x, y, z + 1.9), (27, 5.8, 4), m[body])  # inside the sides of the near model
    k.static(A + "City", v, far=far)


# ---------------------------------------------------------------- what cars can ride

def sled():
    v, c = Mesh(), Mesh()
    neon.ride(k, v, c, SLED, 1.5, cell=2.5)
    x, y = SLED[0] / 2, SLED[1] / 2
    v.loft([[(px * f, py * f, z) for px, py in looks.rounded((SLED[0] - 1.0, SLED[1] - 1.6), 2.5)] for f, z in ((0.72, -2.45), (0.96, -1.9), (1.0, -1.45))], m["dark"])
    for q in (-1, 1):
        paint(v, rect(*sorted((q * (x - 0.7), q * (x - 1.6))), -y + 0.8, y - 0.8), 0, "hazard")
        for i in range(2):  # chevrons that point off it, to both platforms
            for e in (-1, 1):
                neon.arrow(k, v, e * 5, q * (4.2 + 1.6 * i), 0, 90 * q, 1.4)
        for i in range(4):
            v.box((q * (x + 0.03), -6 + 4 * i, -0.75), (0.12, 2.2, 0.3), m["amber" if i % 3 else "white"])
            v.lathe([(0.9, -2.75), (1.0, -2.3)], m["amber"], n=12, matrix=T((-6 + 4 * i, q * 5.5, 0)))
    looks.annulus(v, 2.6, 2.85, -0.03, 0.01, m["white"], n=36)
    write(v, "CARGO", 1.15, 0, 0, 0, 0, "white")
    k.prop("sumo_hs_sled", "Freight sled", v, c, ground="asphalt", friction=0.9)


def lift():
    v, c = Mesh(), Mesh()
    neon.ride(k, v, c, LIFT, 3.9, cell=2.3)
    for i in range(2):
        neon.arrow(k, v, 0, -1.6 + 1.6 * i, 0, 90, 1.5)
    for q in (-1, 1):
        paint(v, rect(q * 3.6 - 0.3, q * 3.6 + 0.3, -2.3, 2.3), 0, "hazard")
        for e in (-1, 1):
            v.box((q * 2.6, e * LIFT[1] / 2, -2.0), (0.4, 0.03, 2.8), m["amber"])
        v.box((q * LIFT[0] / 2, 0, -2.0), (0.06, 4.4, 0.3), m["amber"])
    v.lathe([(0.8, -5.4), (1.4, -4.6), (2.2, -3.88)], [m[q] for q in ("cyan", "steel", "dark", "dark")], n=16)
    k.prop("sumo_hs_lift", "Station lift", v, c, ground="asphalt", friction=0.9)


def turntable():
    """Flush with the platforms: its solid rim goes on under their edge, see flush() in turntables.py"""
    v, c = Mesh(), Mesh()
    r, n = TABLE_R, 72
    v.lathe([(8.0, -1.6), (r - 0.4, -1.4), (r, -0.9), (r, -0.32), (r, 0), (r - 0.45, 0)], [m[q] for q in ("dark", "steel", "dark", "amber", "amber", "dark", "ride")], n=n, uv=5.0)
    looks.annulus(v, 8.6, 9.2, -0.03, 0.01, m["hazard"], n=n, uv=3.0)
    for q in (-1, 1):  # the rails of the shunter
        for e in (-1, 1):
            paint(v, rect(*sorted((q * 3.7, q * 8.4)), e * 0.95 - 0.14, e * 0.95 + 0.14), 0, "cyan")
        for i in range(4):
            paint(v, rect(q * (4.4 + 1.15 * i) - 0.2, q * (4.4 + 1.15 * i) + 0.2, -0.7, 0.7), 0, "steel")
        for i in range(3):  # which way it turns
            a = d(90 * q - 32 + 32 * i)
            neon.arrow(k, v, 6.6 * cos(a), 6.6 * sin(a), 0, a / pi * 180 + 90, 1.6, "amber")
    # the shunter: low, blunt, with a cab
    rbox(v, (0, 0, 0.55), (6.4, 2.9, 1.0), m["dark"], r=0.15)
    rbox(v, (0, 0, 1.45), (6.2, 2.7, 1.0), m["orange"], r=0.3)
    rbox(v, (-0.6, 0, 2.35), (2.4, 2.5, 1.1), m["orange"], r=0.25)
    v.box((-0.6, 0, 2.42), (2.5, 2.1, 0.5), m["black"])
    v.box((-0.6, 0, 2.42), (1.9, 2.56, 0.5), m["black"])
    rbox(v, (1.8, 0, 2.05), (1.7, 1.5, 0.3), m["steel"], r=0.1)
    v.ball((-0.6, 0, 3.05), 0.26, m["amber"], n=10)
    for q in (-1, 1):
        for e in (-1, 1):
            v.box((q * 3.1, e * 0.9, 1.45), (0.12, 0.5, 0.25), m["white" if q > 0 else "red"])
        v.box((q * 3.22, 0, 0.55), (0.1, 2.5, 0.7), m["hazard"])
        v.box((0, q * 1.36, 1.2), (5.6, 0.06, 0.1), m["cyan"])
    rings = [(3.0, 0, 8), (5.8, 0, 14), (8.5, 0, 22), (r + SLIT + 0.07, 0.008, 36), (r + SLIT + 0.16, -0.012, 36), (r - 1.2, -1.3, 12)]
    verts, faces, starts = [], [], []
    for radius, z, count in rings:
        starts.append(len(verts))
        verts += [(radius * cos(2 * pi * i / count), radius * sin(2 * pi * i / count), z) for i in range(count)]
    for (_, _, n0), (_, _, n1), s0, s1 in zip(rings, rings[1:], starts, starts[1:]):
        i = j = 0
        while i < n0 or j < n1:
            if j < n1 and (i >= n0 or (j + 0.5) / n1 <= (i + 0.5) / n0):
                faces.append((s0 + i % n0, s1 + j % n1, s1 + (j + 1) % n1))
                j += 1
            else:
                faces.append((s0 + i % n0, s1 + j % n1, s0 + (i + 1) % n0))
                i += 1
    faces += [tuple(range(rings[0][2])), tuple(range(starts[-1], starts[-1] + rings[-1][2]))[::-1]]
    c.add(verts, faces, m["ride"])
    block(c, (0, 0, 0.8), (6.4, 2.8, 2.4), (3, 2, 1), m["orange"])
    block(c, (-0.6, 0, 2.2), (2.4, 2.4, 1.4), (1, 1, 1), m["orange"])
    k.prop("sumo_hs_turntable", "Locomotive turntable", v, c, ground="asphalt_wet", friction=0.6)


def crane():
    """The pivot at the origin, the container hangs down"""
    v, c = Mesh(), Mesh()
    z = -HANG + 1.4
    v.tube([(-2.55, 0, 0), (2.55, 0, 0)], 0.35, m["chrome"], n=12)
    for q in (-1, 1):
        for e in (-1, 1):
            v.tube([(q * 1.7, 0, 0), (q * 1.7, e * 1.0, z + 1.5)], 0.13, m["steel"], n=6)
        v.tube([(q * 1.7, -0.6, z / 2), (q * 1.7, 0.6, z / 2)], 0.1, m["steel"], n=5)
    v.tube([(-1.7, 0, z / 2), (1.7, 0, z / 2)], 0.12, m["steel"], n=6)
    rbox(v, (0, 0, z), (4.0, 2.6, 2.8), m["rose"], r=0.1)
    for q in (-1, 1):
        for i in range(9):  # corrugated
            v.box((-1.6 + 0.4 * i, q * 1.3, z + 0.1), (0.2, 0.1, 1.9), m["rose"])
        v.box((0, q * 1.31, z - 1.2), (3.8, 0.1, 0.24), m["red"])
        v.box((0, q * 1.31, z + 1.2), (3.8, 0.1, 0.24), m["hazard"], uv=1.5)
        for e in (-1, 1):
            v.box((e * 2.0, q * 1.15, z), (0.1, 0.24, 2.6), m["steel"])
            v.ball((e * 1.8, q * 1.0, z + 1.55), 0.22, m["red"], n=8)
        looks.letters(v, "MAIL", 1.0, 0.06, m["white"], T((0, q * 1.38, z + 0.1)) @ R(d(0 if q < 0 else 180), 4, "Z"))
        v.box((q * 2.01, 0, z), (0.06, 1.8, 0.12), m["amber"])
    block(c, (0, 0, z), (4.0, 2.6, 2.8), (2, 2, 2), m["rose"])
    k.prop("sumo_hs_crane", "Mail crane", v, c, ground="metal", friction=0.4)


# ---------------------------------------------------------------- what only looks

def boom():
    """Hinge at the origin, along +y. Its lamps hang 3 m above the road when it is down"""
    v = Mesh()
    v.tube([(0, -1.2, 0), (0, 5.4, 0)], [0.2, 0.12], m["armor"], n=8)
    rbox(v, (0, -1.3, 0), (0.6, 0.9, 0.6), m["dark"])
    for i in range(5):
        v.tube([(0, 0.5 + i, 0), (0, 1.0 + i, 0)], 0.21, m["red"], n=8)
    v.ball((0, 5.4, 0), 0.24, m["red"], n=8)
    k.decor(A + "Boom", v)


def warner():
    """Red chevrons that run over the crossing ahead of the train, +x is their way when it comes back"""
    v = Mesh()
    for i in range(3):
        for q in (0, 1):
            looks.plate(v, [(0.4, 0), (-0.9, 1.7), (-1.7, 1.7), (-0.4, 0), (-1.7, -1.7), (-0.9, -1.7)][::-1], 0.1, 0.2, m["holo_red" if q else "red"], matrix=T((2.2 - 2.2 * i, 0, 0.8 * q)))
    v.box((0, 0, -0.35), (6.4, 0.16, 0.16), m["dark"])
    k.decor(A + "Warner", v)


def marker():
    """Floats high above the sled, so everyone sees where it is"""
    v = Mesh()
    looks.annulus(v, 2.3, 2.6, 0, 0.16, m["amber"], n=32)
    looks.annulus(v, 1.7, 2.1, 0.04, 0.12, m["holo_amber"], n=32)
    for q in range(4):
        v.lathe([(0.03, -1.7), (0.42, -0.5), (0.42, -0.35)], m["amber"], n=4, matrix=T((2.45 * cos(q * pi / 2), 2.45 * sin(q * pi / 2), 0)))
    k.decor(A + "Marker", v)


def hands():
    for name, long, wide, mat, x in (("Minute", 4.8, 0.34, "amber", -0.55), ("Hour", 3.2, 0.5, "white", -0.4)):
        v = Mesh()
        v.loft([[(x + e, y, z) for y, z in ((-wide, -0.9), (wide, -0.9), (wide * 0.7, long - 0.7), (0, long), (-wide * 0.7, long - 0.7))] for e in (-0.05, 0.05)], m[mat])
        v.lathe([(0.55, 0), (0.55, 0.14)], m["dark"], n=16, matrix=T((x - 0.07, 0, 0)) @ R(d(90), 4, "Y"))
        k.decor(A + name, v)


def loop_trains():
    """Two trains of three carriages on opposite sides, bent along the track: a turntable around the middle of the station"""
    section = ((1, 0.5), (1, 0.76), (0.8, 0.94), (0.4, 1), (-0.4, 1), (-0.8, 0.94), (-1, 0.76), (-1, 0.5), (-1, 0.1), (-0.86, 0), (0.86, 0), (1, 0.1))
    for n, (r, way, body) in enumerate(LOOP):
        v, far = Mesh(), Mesh()
        for start in (0, 180):
            for i in range(3):
                deg = 15 / r / pi * 180
                a0 = start + (i - 1.5) * deg
                rings = []
                for j in range(9):
                    f = j / 8
                    end = 1 - f if i == 0 else f if i == 2 else 0
                    t = max(0, (0.32 - (1 - end)) / 0.32) if end else 0
                    a, w, h = d(a0 + deg * (0.02 + 0.96 * f)), 1.9 - 0.7 * t * t, 3.6 - 2.0 * t ** 1.7
                    rings.append([((r + y * w) * cos(a), (r + y * w) * sin(a), z * h) for y, z in section])
                v.loft(rings, [m[q] for q in ("amber", "armor", body, "armor", body, "armor", "amber", body, "cyan", "dark", "cyan", body)])
                far.loft(rings[::4], m[body])
            for e in (-1, 1):
                a = d(start + e * 1.5 * 15 / r / pi * 180)
                v.box((0, 0, 0.9), (1.8, 0.3, 0.3), m["white" if e == way else "red"], matrix=T((r * cos(a), r * sin(a), 0)) @ R(a, 4, "Z"))
        k.decor(A + "Loop" + "AB"[n], v, far=far)


def flyers():
    v, far = Mesh(), Mesh()
    for i, (r, z) in enumerate(((104, 0), (106, 6), (103, 3), (107, -4), (105, 9))):
        a = d(72 * i + 17 * (i % 2))
        at = T((r * cos(a), r * sin(a), z)) @ R(a + pi / 2, 4, "Z")
        far.box((0, 0, 0), (5, 2.2, 1.0), m["rose"], matrix=at)
        body = ("rose", "teal", "armor")[i % 3]
        v.loft([[(x, y * w, q * h + up) for y, q in ((-1, -0.5), (1, -0.5), (1.1, 0), (0.7, 0.5), (-0.7, 0.5), (-1.1, 0))] for x, w, h, up in ((-2.5, 0.8, 0.7, 0.1), (-1.6, 1.0, 1.1, 0.15), (0.2, 1.0, 1.2, 0.15), (1.5, 0.95, 0.7, 0.0), (2.6, 0.6, 0.35, -0.1))], m[body], matrix=at)
        v.box((2.45, 0, -0.05), (0.4, 1.0, 0.18), m["white"], matrix=at)
        v.box((-2.5, 0, 0.1), (0.2, 1.4, 0.18), m["red"], matrix=at)
        v.box((0, 0, -0.55), (3.4, 1.3, 0.12), m[("cyan", "magenta")[i % 2]], matrix=at)
    k.decor(A + "Flyers", v, far=far)


def drone():
    v = Mesh()
    v.ball((0, 0, 0), 0.6, m["armor"], n=12, scale=(1.3, 1, 0.7))
    v.box((0.7, 0, 0), (0.2, 0.7, 0.16), m["cyan"])
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        v.tube([(0, 0, 0.1), (x * 0.95, y * 0.95, 0.3)], 0.07, m["dark"], n=5)
        looks.annulus(v, 0.4, 0.55, 0.22, 0.36, m["dark"], n=14, matrix=T((x * 0.95, y * 0.95, 0)))
        v.lathe([(0.38, 0.27), (0.38, 0.3)], m["holo_cyan"], n=12, matrix=T((x * 0.95, y * 0.95, 0)))
    v.tube([(0, 0, -0.4), (0, 0, -1.0)], 0.04, m["rubber"], n=4)
    v.box((0, 0, -1.6), (1.6, 0.12, 1.1), m["black"])
    for q in (-1, 1):
        looks.letters(v, "GO", 0.7, 0.05, m["green"], T((0, q * 0.08, -1.6)) @ R(d(0 if q < 0 else 180), 4, "Z"))
    k.decor(A + "Drone", v)


def pillar():
    """A turning column with advertisements, on a bracket outside the floor"""
    v = Mesh()
    v.lathe([(0.6, -1.4), (1.7, -0.5), (1.7, 0)], m["dark"], n=12)
    for q in range(3):
        side = R(q * 2 * pi / 3, 4, "Z") @ T((0, -1.0, 4.0))
        neon.signboard(k, v, side, 3.0, 7.2, ("magenta", "cyan", "amber")[q])
    v.lathe([(1.7, 8.0), (1.7, 8.3), (0.4, 8.9)], m["dark"], n=12)
    v.ball((0, 0, 9.1), 0.3, m["red"], n=8)
    k.decor(A + "Pillar", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=15)
    for name in ("Floor", "Dressing"):
        a.put(A + name, 0, 0)
    for name in ("Below", "Roof", "City"):
        a.put(A + name, 0, 0, solid=False)
    for x, facing in ((-38, 0), (-27, 0), (-8, 0), (8, 180), (27, 180), (37, 180)):
        a.spawn(x, 30, facing)
    for x, facing in ((-38, 0), (-22, 0), (-6, 0), (9, 180), (24, 180)):
        a.spawn(x, -31.5, facing)
    for x in (15, 27, 37):
        a.spawn(x, 2.5, 180)
    for x, y, z in ((-25, 2, 0), (10, 3, 0), (32, 2, 0), (-32, 31, 0), (2, 32, 0), (30, 32, 0), (-31, -31, 0), (16, -31, 0), (47, -8, 0), (46, 45, 0), (-7, 50, UPPER), (0, -47.5, YARD)):
        a.goal(x, y, z)
    soft = {name: tuple(0.45 + 0.55 * q for q in COLORS[name]) for name in COLORS}
    white, cyan, amber, magenta, red = soft["white"], soft["cyan"], soft["amber"], soft["magenta"], soft["red"]
    for x, y, z, color, bright in ((-47, 27, 12, cyan, 10), (-20, 31, 12, white, 10), (12, 31, 12, cyan, 10), (40, 30, 13, white, 10), (-47, 2, 12, amber, 10), (-25, 3, 11, white, 9), (0, 15, 12, red, 9),
                                   (24, 4, 12, white, 10), (47, -4, 13, cyan, 10), (-46, -28, 12, cyan, 10), (-16, -28, 12, white, 10), (14, -28, 12, cyan, 10), (40, -32, 12, white, 10),
                                   (-10, 50, 14, magenta, 9), (32, 50, 13, white, 9), (0, -48, 8, white, 9), (0, FREIGHT, 9, amber, 8), (0, -80, 12, cyan, 12)):
        a.light(x, y, z, color, bright, 40)
    return a


floor()
below()
roof()
dressing()
city()
express()
sled()
lift()
turntable()
crane()
boom()
warner()
marker()
hands()
loop_trains()
flyers()
drone()
pillar()

beat = dict(wait=9.0, warn=1.6, out=5.4, hold=3.0, back=7.0)
period = sum(beat.values())
print(f"express: {(2 * RUN + 0.4) / 2 * pi / beat['out']:.1f} m/s there, {RUN * pi / beat['back']:.1f} m/s back, every {period:g} s")
START = 3.0  # s: how far into its wait the express is at GO
move, wait = 9.5, 6.0
print(f"sled: {SLED_STOP * pi / move:.1f} m/s, {SLED_STOP * (pi / move) ** 2:.2f} m/s2, every {2 * (move + wait):g} s")
parts = [
    dict(type="punch", model="sumo_hs_express", position=kit.world(-RUN, BED, 0), heading=0, travel=2 * RUN, windup=0.4, phase=START, warnSound="alarm", hitSound="whoosh", reach=9, **beat),
    dict(type="slide", model="sumo_hs_sled", position=kit.world(-SLED_STOP, FREIGHT, 0), heading=0, travel=2 * SLED_STOP, wait=wait, move=move, phase=0, reach=14),
    dict(type="turntable", model="sumo_hs_turntable", position=kit.world(*TABLE), startAngle=20, speedStart=0.18, speedEnd=0.32, speedUpTime=120, reach=12, deck=True, things=[[-1.8, 0, 2.0], [1.8, 0, 2.0]]),
    dict(type="swing", model="sumo_hs_crane", position=kit.world(*CRANE, PIVOT), heading=0, angle=38, period=5.6, phase=0, reach=14),
    dict(type="lift", model="sumo_hs_lift", position=kit.world(LIFT_X, (NORTH[1] + HALL[2]) / 2, 0), travel=UPPER, wait=3.5, move=4.0, phase=0, reach=8)]
# the booms are down from the first alarm until the train is back
down = dict(warn=0.8, out=1.0, hold=beat["warn"] - 1.0 + beat["out"] + beat["hold"] + beat["back"], back=1.5)
down["wait"] = round(period - sum(down.values()), 3)
early = beat["wait"] - down["wait"] - down["warn"]
for q in (-1, 1):
    for y in (MIDDLE[1] + POST, NORTH[0] - POST):
        parts.append(kit.decor(A + "Boom", type="snap", position=kit.world(q * (CROSS + POST), y, 3.55), heading=90 * q, **{"from": 78, "to": 0}, windup=4, phase=round((START - early) % period, 3), warnSound="bell", **down))
# chevrons over the crossing that run ahead of the train: before it comes back, and back again before it goes
run = 2.2
ahead = dict(warn=1.0, out=run, hold=beat["back"] + beat["wait"] + beat["warn"] - 1.0 - run, back=run)
ahead["wait"] = round(period - sum(ahead.values()), 3)
first = beat["wait"] + beat["warn"] + beat["out"] + 0.2 - ahead["wait"]  # its warning sounds while the train stands at the far end
parts.append(kit.decor(A + "Warner", type="punch", position=kit.world(7, BED, 8.0), heading=180, travel=14, windup=0.3, phase=round((START - first) % period, 3), warnSound="alarm", **ahead))
parts.append(kit.decor(A + "Marker", type="slide", position=kit.world(-SLED_STOP, FREIGHT, 7.5), heading=0, travel=2 * SLED_STOP, wait=wait, move=move, phase=0))
for name, speed in (("Minute", 0.5), ("Hour", 0.0417)):
    parts.append(kit.decor(A + name, type="roll", position=kit.world(*CLOCK), heading=0, startAngle=40, speedStart=speed, speedEnd=speed, speedUpTime=60))
for n, (r, way, _) in enumerate(LOOP):
    parts.append(kit.decor(A + "Loop" + "AB"[n], type="turntable", position=kit.world(0, 0, LOOP_Z), startAngle=70 * n, speedStart=way * 0.14, speedEnd=way * 0.14, speedUpTime=60))
for z, speed, angle in ((40, 0.09, 0), (54, -0.11, 40)):
    parts.append(kit.decor(A + "Flyers", type="turntable", position=kit.world(0, 0, z), startAngle=angle, speedStart=speed, speedEnd=speed, speedUpTime=60))
for x, y, z, heading, travel, move_ in ((-24, BED, 13, 0, 50, 11), (26, -34, 14, 180, 55, 13), (56.5, -30, 9, 90, 25, 8)):
    parts.append(kit.decor(A + "Drone", type="slide", position=kit.world(x, y, z), heading=heading, travel=travel, wait=2.5, move=move_, phase=0))
for x, y, z in ((-57, 14, 0), (-57, -14, 0), (57, -35, 0), (34, 60, -1)):
    parts.append(kit.decor(A + "Pillar", type="turntable", position=kit.world(x, y, z), startAngle=0, speedStart=0.4, speedEnd=0.4, speedUpTime=60))
k.save(arena(), parts, safezone=45, environment={"theme": "night", "time": 0.5, "fog": 0.004, "clouds": 0.4})
