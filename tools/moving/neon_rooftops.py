"""Makes the arena NeonRooftops ("Neon Rooftops"): a fight across the flat roofs of skyscrapers, at night under storm clouds, high above the city.

Run from the repo root: blender -b --factory-startup --python tools/moving/neon_rooftops.py

              NW 2.5 ======= N 4 ===cc=== NE 3         the roofs are the tops of towers, seen from above; the number is the height in m
               ||   \\        ##         //   ||         == // \\  sky bridges and ramps, 8 m wide, always there: the ring joins every
               ||    \\  +----##----+   //    ||                 roof, and two ramps go up from it to the middle
               ||     \\/           \\ //     ||         ##  the sliding bridge between the middle and N (part)
              SW 1    | C 4  (koi)  |     SE 2          C   the central tower, two huge koi of light swim up around its projector
              (pad)  ,,            /    <<ram          ::  the window cleaner's gondola from S up to the middle (part)
                \\  ,,   +----::----+        //           pad  the helipad, turns flush in the roof of SW (part)
                 \\========  S 0  =========//            ram  a billboard on a magnet sled strikes across SE, off its far edge (part)
              ,, the jump: low gravity between C and SW  cc   a tower crane swings a cooling unit across the bridge N - NE (part)
Every roof is a hexagon, its edges face its neighbours: what is not bridged is an abyss of 10 m or more with the street glowing far below.
Five moving parts:
    bridge    (slide)      lies across the gap between the middle and N, touching both, and glides along it to its other stop: always a
                           bridge, but where it was a moment ago there is only the abyss
    gondola   (lift)       in the gap between S and the middle: at S's height, then up to the middle's
    helipad   (turntable)  flush in the roof of SW, carries cars around
    billboard (punch)      waits on its dock off SE's inner edge, sounds the alarm, winds up and sweeps across the roof towards its open far edge
    cooler    (swing)      hangs from the crane, 0.4 m above the bridge, and knocks cars off its open sides
The jump: a ramp at the edge of the middle roof throws a car off towards SW, over 10.5 m of nothing. Gravity is -6 in there, so it floats
across along the hoops of light. Too slow and it falls out of the arena. The dry way is over NW, or down the gondola and over S.
What only looks: the koi, a halo of glyphs, flying cars, searchlights, a radar, fans, a drone, the city in its clouds.
"""
import sys
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import neon  # noqa: E402
from kit import Mesh, R, T, Vector  # noqa: E402
from looks import rbox  # noqa: E402
from neon import COLORS, DOCK, rect  # noqa: E402

A = "NeonRooftops_"
c = neon.City("NeonRooftops")
m = c.m
m["dusk"] = c.material("dusk", (0.5, 0.5, 0.62), texture="mv_neon_facade.png", glowmap="mv_neon_facadeglow.png", rough=0.5, glow=(0.4, 0.4, 0.5))  # houses far below
m["field"] = c.material("field", COLORS["cyan"], rough=0.6, glow=tuple(0.35 * q for q in COLORS["cyan"]), opacity=0.13)  # light one sees through
for name in ("cyan", "magenta", "amber", "white"):  # the koi: brighter than the holograms of the city
    m["koi_" + name] = c.material("koi_" + name, COLORS[name], rough=0.4, glow=COLORS[name], opacity=0.6)
m["ray"] = c.material("ray", COLORS["violet"], rough=0.6, glow=tuple(0.35 * q for q in COLORS["violet"]), opacity=0.13)
m["cloud"] = c.material("cloud", (0.12, 0.12, 0.2), rough=1.0, glow=(0.008, 0.006, 0.02), opacity=0.4)
m["puddle"] = c.material("puddle", (0.04, 0.07, 0.13), rough=0.04, metal=0.7)
FLAT = R(radians(-90), 4, "X")  # letters() that lie on a floor
STREET = -31.0  # z of the street far below
GAP = 0.06  # m one sees between the helipad and its roof
WIDE = 8.0  # m, the bridges and ramps


def d(v):
    return radians(v)


def u(a):
    return Vector((cos(d(a)), sin(d(a)), 0))


def hexagon(at, z, deep, floor, crown, apothems=None):
    """A roof: the planes of its edges, dot(p, u(angle)) <= distance"""
    ap = apothems or {}
    return dict(z=z, deep=deep, floor=floor, crown=crown, center=at, planes={a: u(a).dot(Vector((*at, 0))) + ap.get(a, 10.0) for a in (30, 90, 150, 210, 270, 330)})


def polar(r, a):
    return (r * cos(d(a)), r * sin(d(a)))


RING = 34.5  # m from the middle to the middles of the outer roofs
ROOFS = {
    "C": dict(z=4.0, deep=7.5, floor="asphalt", crown="cyan", center=(0.0, 0.0), planes={90: 12.5, 270: 12.5, 30: 14.0, 150: 14.0, 210: 14.0, 330: 14.0}),
    "N": hexagon((0.0, 33.0), 4.0, 7.5, "tile", "violet", {30: 13.0, 150: 13.0, 210: 13.0, 330: 13.0}),
    "S": hexagon((0.0, -33.0), 0.0, 4.0, "tile", "magenta", {30: 11.0, 150: 11.0, 210: 11.0, 330: 11.0}),
    "NE": hexagon(polar(RING, 30), 3.0, 4.0, "asphalt", "magenta"),
    "NW": hexagon(polar(RING, 150), 2.5, 4.0, "tile", "cyan"),
    "SE": hexagon(polar(RING, 330), 2.0, 4.0, "tile", "violet"),
    "SW": hexagon(polar(RING, 210), 1.0, 4.0, "asphalt", "cyan"),
}
ROADS = [("N", "NE", 330), ("NE", "SE", 270), ("SE", "S", 210), ("S", "SW", 150), ("SW", "NW", 90), ("NW", "N", 30), ("C", "NE", 30), ("C", "NW", 150)]
GUSSETS = {"NE": ((150, 210), (210, 270)), "NW": ((270, 330), (330, 30))}  # corners between two roads, by the edges that meet there
MOUTH = 2.5  # m that the floor goes on there
PAD, PAD_R = ROOFS["SW"]["center"], 7.0
SLIDE_Y, LIFT_Y = 17.75, -17.75  # the middles of the gaps between the middle and N, and S
BRIDGE = (7.5, 10.5 - 2 * DOCK)
STOP = 3.8  # x of the bridge's middle at its two stops
CAB = (8.0, 10.5 - 2 * DOCK)  # the gondola
CAB_DEEP = 4.45  # its way up and more, so no car gets its nose under it, and 45 cm below the lower roof while up: no joint there
RAM_FACE = 150  # the edge of SE that the billboard waits off
RAM_HEADING = 330
RAM_W, RAM_TRAVEL = 7.0, 13.0
DOCK_X = -3.4  # its posts, m behind its front while it waits
BUSY = {("C", 210), ("SW", 30), ("C", 90), ("C", 270), ("N", 270), ("S", 90), ("SE", 150)}  # faces of towers that parts move along: nothing sticks out there
JUMP, JUMP_SIDE = 210, -3.8  # which way the jump goes, and how far beside the middle of the edge
EDGE = 14.0  # m from the middle to the edge it leaves from; SW begins at 24.5
KICK = dict(long=4.5, over=0.5, high=0.55, flat=4.4, slope=1.2)  # the ramp
LOW = -6.0  # m/s2, gravity in the jump
CRANE_AT, HANG, SWING, BEAT = 330, 12.0, 48, 6.4  # the way of the bridge it hangs over, m from its pivot to its bottom, degrees, s
RAM = tuple(Vector((*ROOFS["SE"]["center"], 0)) + u(RAM_FACE) * 10.35)[:2]  # its front, while it waits


def outline(name):
    """Corners of a roof, counterclockwise"""
    pts = [(-90.0, -90.0), (90.0, -90.0), (90.0, 90.0), (-90.0, 90.0)]
    for a, dist in ROOFS[name]["planes"].items():
        n, out = u(a), []
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            fp, fq = n.x * p[0] + n.y * p[1] - dist, n.x * q[0] + n.y * q[1] - dist
            if fp <= 1e-9:
                out.append(p)
            if (fp < -1e-9 and fq > 1e-9) or (fp > 1e-9 and fq < -1e-9):
                t = fp / (fp - fq)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        pts = [p for i, p in enumerate(out) if hypot(p[0] - out[i - 1][0], p[1] - out[i - 1][1]) > 1e-4]
    return pts


def floor_outline(name):
    """The roof with a level triangle more at the corners where two roads leave close to each other: a car that cuts the corner
    has floor under it, up to where the roads are 5.5 m apart. The roads lie over its sides"""
    out = []
    for p in outline(name):
        for a, b in GUSSETS.get(name, ()):
            if all(abs(u(q).x * p[0] + u(q).y * p[1] - ROOFS[name]["planes"][q]) < 1e-5 for q in (a, b)):
                k, along_a, along_b = Vector((*p, 0)), u(a + 90), u(b + 90)
                p0, p1 = k - along_a * 2.27, k + along_b * 2.27
                out += [tuple(q.xy) for q in (p0, p0 + u(a) * MOUTH, p1 + u(b) * MOUTH, p1)]
                break
        else:
            out.append(p)
    return out


def level(name, a):
    """m that a road goes on level beyond that edge of a roof"""
    return MOUTH + 0.4 if any(a % 360 in pair for pair in GUSSETS.get(name, ())) else 1.0


def slope(a_name, b_name, a):
    """The middle of the slope of a road (x, y, height), and m that the slope is long"""
    p, q = (Vector(e) for e in link(a_name, b_name, a))
    long, l0, l1 = (q.xy - p.xy).length, level(a_name, a), level(b_name, a + 180)
    at_ = p.lerp(q, (l0 + long - l1) / 2 / long)
    return Vector((at_.x, at_.y, (p.z + q.z) / 2)), long - l0 - l1, q.z - p.z


def span(name, a, side):
    """From where to where the edge with that normal goes, measured along side"""
    n, dist = u(a), ROOFS[name]["planes"][a]
    ts = sorted(side.x * p[0] + side.y * p[1] for p in outline(name) if abs(n.x * p[0] + n.y * p[1] - dist) < 1e-5)
    return ts[0], ts[-1]


def link(a_name, b_name, a, offset=0.0):
    """The middles of the edges of two roofs that face each other, (x, y, height) on both"""
    n = u(a)
    side = Vector((-n.y, n.x, 0))
    (a0, a1), (b0, b1) = span(a_name, a, side), span(b_name, (a + 180) % 360, side)
    t = (max(a0, b0) + min(a1, b1)) / 2 + offset
    p = n * ROOFS[a_name]["planes"][a] + side * t
    q = n * -ROOFS[b_name]["planes"][(a + 180) % 360] + side * t
    return (p.x, p.y, ROOFS[a_name]["z"]), (q.x, q.y, ROOFS[b_name]["z"])


def on(name, a, inward, along=0.0):
    """A place on a roof: inward m from the middle of its edge with normal a, along m sideways"""
    r = ROOFS[name]
    n = u(a)
    p = Vector((*r["center"], 0)) + n * (r["planes"][a] - n.dot(Vector((*r["center"], 0))) - inward) + Vector((-n.y, n.x, 0)) * along
    return p.x, p.y


def jump(s, along=0.0):
    """A place on the way of the jump: s m from the middle of the arena, along m sideways of its middle line"""
    n = u(JUMP)
    p = n * s + Vector((-n.y, n.x, 0)) * (JUMP_SIDE + along)
    return p.x, p.y


def flight(speed):
    """The jump of a car that comes off the ramp with that speed: m it goes, highest point above the roof of C, s, m/s down at the end"""
    a = atan2(1.5 * KICK["high"], KICK["long"] + KICK["over"])
    up, fall, z0 = speed * sin(a), ROOFS["C"]["z"] - ROOFS["SW"]["z"] + KICK["high"], KICK["high"]
    t = (up + (up * up - 2 * LOW * fall) ** 0.5) / -LOW
    return speed * cos(a) * t, z0 + up * up / -LOW / 2, t, -LOW * t - up


def arc(speed, s):
    """The height of that car above the arena's 0 when it is s m from the middle"""
    a = atan2(1.5 * KICK["high"], KICK["long"] + KICK["over"])
    q = (s - EDGE - KICK["over"]) / (speed * cos(a))
    return ROOFS["C"]["z"] + KICK["high"] + speed * sin(a) * q + LOW / 2 * q * q


def paint(v, outline_, z, mat, up=0.0, uv=3.0, matrix=None):
    """On a floor: 1 cm high, no collision. up: 5 mm more for every layer of paint under it"""
    looks.plate(v, outline_, z + 0.01 + up, 0.05, m[mat], uv=uv, matrix=matrix)


def write(v, text, size, x, y, z, turn=0, mat="white", up=0.0):
    looks.letters(v, text, size, 0.02, m[mat], T((x, y, z + 0.002 + up)) @ R(d(turn), 4, "Z") @ FLAT)


def grid(s, counts, place, mat):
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
    s.add(verts, faces, mat)


def block(s, center, size, counts, mat):
    grid(s, counts, lambda *at: tuple(center[q] + size[q] * (at[q] / counts[q] - 0.5) for q in range(3)), mat)


def holed(v, outline_, x, y, r, top, deep, mats, width=0.35, band=0.3):
    """A floor with a round hole. mats: floor, side, trim or None (then it is collision)"""
    corners = [atan2(q - y, p - x) % (2 * pi) for p, q in outline_]
    angles = sorted([round(a, 5) for a in corners] + [a for a in (2 * pi * i / 72 for i in range(72)) if all(abs((a - b + pi) % (2 * pi) - pi) > 0.06 for b in corners)])
    edge = []
    for a in angles:
        dx, dy = cos(a), sin(a)
        for (ax, ay), (bx, by) in zip(outline_, outline_[1:] + outline_[:1]):
            ex, ey = bx - ax, by - ay
            det = dx * -ey + dy * ex
            if abs(det) < 1e-9:
                continue
            t, s_ = ((ax - x) * -ey + (ay - y) * ex) / det, (dx * (ay - y) - dy * (ax - x)) / det
            if t > 0 and -1e-4 <= s_ <= 1 + 1e-4:
                edge.append((x + dx * t, y + dy * t))
                break
    assert len(edge) == len(angles)
    inner = lambda q: [(x + q * cos(a), y + q * sin(a)) for a in angles]  # noqa: E731
    floor, side, trim = mats
    if trim:
        rings = [(inner(r), top - deep), (edge, top - deep), (edge, top - band), (edge, top), (looks.inset(edge, width), top), (inner(r + width), top), (inner(r), top)]
        names = [side, side, trim, trim, floor, trim, side]
    else:
        rings, names = [(inner(r), top - deep), (edge, top - deep), (edge, top), (inner(r), top)], [floor] * 4
    n = len(angles)
    verts = [(*p, z) for ring, z in rings for p in ring]
    faces, used = [], []
    for k in range(len(rings)):
        j = (k + 1) % len(rings)
        for i in range(n):
            q = (i + 1) % n
            faces.append((k * n + i, k * n + q, j * n + q, j * n + i))
            used.append(names[k])
    v.add(verts, faces, used, uv=6.0)


def danger_turned(v, x0, x1, y0, y1, z, matrix, border=0.7):
    """neon.danger in the frame of matrix"""
    for r in (rect(x0, x1, y0, y0 + border), rect(x0, x1, y1 - border, y1), rect(x0, x0 + border, y0 + border, y1 - border), rect(x1 - border, x1, y0 + border, y1 - border)):
        paint(v, r, z, "hazard", uv=3.0, matrix=matrix)
    b = border + 0.25
    for r in (rect(x0 + b, x1 - b, y0 + b, y0 + b + 0.15), rect(x0 + b, x1 - b, y1 - b - 0.15, y1 - b), rect(x0 + b, x0 + b + 0.15, y0 + b + 0.15, y1 - b - 0.15), rect(x1 - b - 0.15, x1 - b, y0 + b + 0.15, y1 - b - 0.15)):
        paint(v, r, z, "red", matrix=matrix)


# ---------------------------------------------------------------- the roofs and what joins them

def puddles(v, name, spots):
    z = ROOFS[name]["z"]
    for i, (x, y, size) in enumerate(spots):
        angles = [2 * pi * j / 20 for j in range(20)]
        paint(v, [(x + size * (1 + 0.16 * sin(2 * a + i)) * cos(a), y + size * 0.6 * (1 + 0.16 * cos(3 * a + 2 * i)) * sin(a)) for a in angles], z, "puddle")


def kicker(v, s):
    """The ramp of the jump, at the edge of C: it begins level, its sides slope down to the roof, so no wheel meets a step"""
    k, z0 = KICK, ROOFS["C"]["z"]
    total, steps = k["long"] + k["over"], 8
    half, foot = k["flat"] / 2, k["flat"] / 2 + k["slope"]
    ys = [-foot, -half, -half + 0.3, half - 0.3, half, foot]
    verts, faces, mats = [], [], []
    for i in range(steps + 1):
        d_ = total * i / steps
        h = k["high"] * (d_ / total) ** 1.5
        x = EDGE + k["over"] - total + d_
        row = [z0 + neon.LAP + (h if 0 < j < 5 else 0) for j in range(6)]
        verts += [(*jump(x, y), z) for y, z in zip(ys, row)] + [(*jump(x, y), z0 - 0.5) for y in (foot, -foot)]
    n = 8
    names = [m["steel"], m["cyan"], m["tile"], m["cyan"], m["steel"], m["dark"], m["dark"], m["dark"]]
    for i in range(steps):
        for j in range(n):
            q = (j + 1) % n
            faces.append((i * n + j, (i + 1) * n + j, (i + 1) * n + q, i * n + q))
            mats.append(names[j])
    for corners in (tuple(range(n)), tuple(range((steps + 1) * n - 1, steps * n - 1, -1))):
        faces.append(corners)
        mats.append(m["cyan"])
    v.add(verts, faces, mats, uv=6.0)
    s.add(verts, faces, m["tile"])
    for q, size in ((1.6, 1.5), (3.6, 1.7)):  # arrows up it
        h, tilt = k["high"] * (q / total) ** 1.5, atan2(1.5 * k["high"] * (q / total) ** 0.5, total)
        x, y = jump(EDGE + k["over"] - total + q)
        looks.plate(v, [(-0.5 * size, 0.7 * size), (0.0, 0), (-0.5 * size, -0.7 * size), (-0.1 * size, -0.7 * size), (0.4 * size, 0), (-0.1 * size, 0.7 * size)][::-1], 0.022, 0.05, m["green"],
                    matrix=T((x, y, z0 + h)) @ R(d(JUMP), 4, "Z") @ R(-tilt, 4, "Y"))
    write(v, "JUMP", 1.5, *jump(7.9), z0, JUMP - 90, "green")
    for i in range(3):  # and towards it, all the way over the roof
        neon.arrow(c, v, *jump(5.6 - 3.0 * i), z0, JUMP, 1.5)
    # where it comes down
    z1 = ROOFS["SW"]["z"]
    for q in (-1, 1):
        for a_, b_ in (((25.3, q * 1.9), (27.6, q * 1.9)),):
            paint(v, [jump(a_[0], a_[1] - 0.15), jump(b_[0], b_[1] - 0.15), jump(b_[0], b_[1] + 0.15), jump(a_[0], a_[1] + 0.15)], z1, "green")
    neon.arrow(c, v, *jump(26.8), z1, JUMP, 1.6)


def roofs():
    v, s = Mesh(), Mesh()
    for name, roof in ROOFS.items():
        o, z = outline(name), roof["z"]
        if name == "SW":
            holed(v, o, *PAD, PAD_R + GAP, z, 1.2, (m[roof["floor"]], m["dark"], m["cyan"]))
            holed(s, o, *PAD, PAD_R + GAP, z, roof["deep"], (m[roof["floor"]], None, None))
        else:
            neon.deck(c, v, None, floor_outline(name), z, 1.2, roof["floor"], ribs=False)
            if name in GUSSETS:
                looks.plate(s, floor_outline(name), z, 1.2, m[roof["floor"]])
            looks.plate(s, o, z, roof["deep"], m[roof["floor"]])
    for a_name, b_name, a in ROADS:
        p, q = link(a_name, b_name, a)
        neon.road(c, v, s, p, q, WIDE, "tile" if a_name != "C" else "asphalt", ends=(level(a_name, a), level(b_name, a + 180)))
        for name, at, way in ((a_name, p, a), (b_name, q, a + 180)):  # arrows onto every bridge
            n = u(way)
            inward, size = (1.5, 1.5) if name == "SW" else (2.6, 1.8)  # there the helipad begins
            neon.arrow(c, v, at[0] - n.x * inward, at[1] - n.y * inward, at[2], way, size)
    kicker(v, s)
    # the crane: stripes across the bridge that its load passes over, they lie on the slope
    at_, run, rise = slope("N", "NE", CRANE_AT)
    tilt = atan2(rise / 0.8, run)  # of the straight part of road()
    turn = T(at_ + Vector((0, 0, neon.LAP))) @ R(d(CRANE_AT), 4, "Z") @ R(-tilt, 4, "Y")
    for e in (-1, 1):
        looks.plate(v, rect(*sorted((e * 2.0, e * 1.35)), -WIDE / 2 + 0.45, WIDE / 2 - 0.45), 0.012, 0.05, m["hazard"], uv=3.0, matrix=turn)
        looks.plate(v, rect(*sorted((e * 1.12, e * 0.98)), -WIDE / 2 + 0.45, WIDE / 2 - 0.45), 0.012, 0.05, m["red"], matrix=turn)
    looks.letters(v, "LOOK UP", 0.8, 0.02, m["red"], turn @ T((0, 0, 0.012)) @ R(d(90), 4, "Z") @ FLAT)
    # the gondola: amber marks where it stops, arrows onto it
    for y, z, way in ((-12.5, 4.0, -90), (-23.0, 0.0, 90)):
        q = 1 if way > 0 else -1
        for x in (-4.3, 4.3):
            paint(v, rect(x - 0.18, x + 0.18, *sorted((y - q * 0.4, y - q * 4.0))), z, "amber")
        for i in range(2):
            neon.arrow(c, v, 0, y - q * (2.2 + 1.8 * i), z, way, 1.5)
    write(v, "GONDOLA", 1.1, 0, -30.0, 0.0, 0, "amber")
    write(v, "GONDOLA", 1.1, 0, -5.4, 4.0, 180, "amber")
    # the sliding bridge: corners of both stops on the middle and on N
    for y, way in ((12.5, 90), (23.0, -90)):
        q = 1 if way > 0 else -1
        for x in (-STOP, STOP):
            edge = x + (BRIDGE[0] / 2 if x > 0 else -BRIDGE[0] / 2)
            paint(v, rect(edge - 0.2, edge + 0.2, *sorted((y - q * 0.4, y - q * 2.4))), 4.0, "amber")
            neon.arrow(c, v, x, y - q * 2.4, 4.0, way, 1.4)
    write(v, "SKY BRIDGE", 0.9, 0, 6.4, 4.0, 0, "amber")
    write(v, "SKY BRIDGE", 0.9, 0, 28.6, 4.0, 180, "amber")
    # the billboard sweeps over SE: stripes over all it reaches
    turn = T((*RAM, 0)) @ R(d(RAM_HEADING), 4, "Z")
    danger_turned(v, 0.45, RAM_TRAVEL + 0.8, -RAM_W / 2 - 0.9, RAM_W / 2 + 0.9, 2.0, turn)
    for y in (-1.6, 1.6):  # the magnet track it runs on
        paint(v, rect(1.2, RAM_TRAVEL, y - 0.12, y + 0.12), 2.0, "circuit_violet", matrix=turn)
    looks.letters(v, "KEEP CLEAR", 0.9, 0.02, m["red"], turn @ T((7.0, 0, 2.012)) @ R(d(-90), 4, "Z") @ FLAT)
    # what is written on the roofs, and the rain on them
    for name, text, mat in (("N", "01", "violet"), ("NE", "02", "magenta"), ("SE", "03", "violet"), ("S", "04", "magenta"), ("SW", "05", "cyan"), ("NW", "06", "cyan")):
        x, y = on(name, {"N": 90, "NE": 30, "SE": 270, "S": 270, "SW": 210, "NW": 150}[name], 1.6 if name == "SW" else 3.2)
        write(v, text, 1.2 if name == "SW" else 1.6, x, y, ROOFS[name]["z"], {"N": 0, "NE": -60, "SE": 0, "S": 0, "SW": -60, "NW": 60}[name], mat)
    looks.annulus(v, 2.3, 2.6, 4.0 - 0.03, 4.01, m["cyan"], n=36)  # around the mast
    puddles(v, "C", ((-6, 5, 1.6), (7, -4, 1.3), (-12, -3, 1.0), (10.6, 0.4, 1.0)))
    puddles(v, "N", ((-9, 37, 1.4), (6, 39, 1.0)))
    puddles(v, "S", ((-7, -38, 1.3), (6, -30, 1.0)))
    puddles(v, "NE", (((ROOFS["NE"]["center"][0] + 4, ROOFS["NE"]["center"][1] + 5, 1.2)),))
    puddles(v, "NW", (((ROOFS["NW"]["center"][0] - 1, ROOFS["NW"]["center"][1] + 0.5, 1.3)),))
    puddles(v, "SW", (((PAD[0] - 8.6, PAD[1] - 1, 0.8)),))
    c.static(A + "Roofs", v, s)


def towers():
    """The towers under the roofs, down to the street: windows, ledges, lines of light. Out of reach"""
    v, far = Mesh(), Mesh()
    for name, roof in ROOFS.items():
        o, z = outline(name), roof["z"]
        top = z - 1.2
        v.loft([[(*p, h) for p in o] for h in (top, STREET)], m["facade"], uv=16.0)
        far.loft([[(*p, h) for p in o] for h in (top, STREET)], m["facade"], uv=16.0)
        wider = looks.inset(o, -0.3)
        for h in (top - 8.5, top - 16.0, top - 24.0):  # ledges, below what moves beside the towers
            v.loft([[(*p, q) for p in wider] for q in (h - 0.6, h)], m["dark"])
        v.loft([[(*p, top - 0.45) for p in looks.inset(o, -0.02)], [(*p, top - 0.3) for p in looks.inset(o, -0.02)]], m[roof["crown"]])
        for p in o:  # lines of light down the corners
            v.box((p[0], p[1], (top - 0.7 + STREET) / 2), (0.3, 0.3, top - 0.7 - STREET), m[roof["crown"]])
        for i, p in enumerate(o):  # air conditioners and signs on the facade, a little below the edge
            q = o[(i + 1) % len(o)]
            mid, way = Vector(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0)), Vector((q[1] - p[1], p[0] - q[0], 0)).normalized()
            turn = T((*mid.xy, 0)) @ R(atan2(way.y, way.x), 4, "Z")
            long = hypot(q[0] - p[0], q[1] - p[1])
            if (name, round(atan2(way.y, way.x) / pi * 180) % 360) in BUSY:
                continue
            for k in range(-1, 2):
                if (i + k) % 3 == 0:
                    rbox(v, (0.45, k * long / 3.2, top - 3.2), (0.9, 1.6, 1.1), m["steel"], r=0.08, matrix=turn)
                    v.box((0.92, k * long / 3.2, top - 3.2), (0.04, 1.1, 0.7), m["black"], matrix=turn)
                    v.lathe([(0.4, 0.9), (0.4, 0.97)], m["dark"], n=10, matrix=turn @ T((0, k * long / 3.2, top - 3.2)) @ R(d(90), 4, "Y"))
            if i % 2 == (1 if name in ("C", "S") else 0):
                neon.signboard(c, v, turn @ T((0.5, 0, top - 7.5)) @ R(d(90), 4, "Z"), 2.4, 6.0, ("magenta", "cyan", "amber")[(i + len(name)) % 3])
    # cables that hang between the towers, below the roofs
    for a_name, b_name, a in ROADS + [("C", "N", 90), ("C", "SE", 330), ("C", "SW", 210)]:
        p, q = link(a_name, b_name, a)
        n = u(a)
        side = Vector((-n.y, n.x, 0))
        for k, (off, low, sag, mat) in enumerate(((-4.8, 3.4, 1.4, "rubber"), (-4.4, 3.8, 2.1, "orange"), (4.6, 4.0, 1.7, "rubber"), (5.0, 3.2, 1.0, "teal"))):
            a_ = Vector(p) + side * off - n * 0.2
            b_ = Vector(q) + side * off + n * 0.2
            looks.rope(v, (a_.x, a_.y, p[2] - low - 1.5), (b_.x, b_.y, q[2] - low - 1.5), sag, 0.07 + 0.03 * (k % 2), m[mat], parts=8, n=5)
    c.static(A + "Towers", v, far=far)


# ---------------------------------------------------------------- what stands on the roofs and beside them

def tank(v, s, x, y, z):
    """A water tank on stilts, on a bracket off a roof"""
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        v.tube([(x + sx * 1.1, y + sy * 1.1, z - 6.0), (x + sx * 1.1, y + sy * 1.1, z + 1.0)], 0.12, m["steel"], n=6)
    v.box((x, y, z + 1.0), (2.9, 2.9, 0.25), m["dark"])
    v.lathe([(1.5, z + 1.1), (1.55, z + 1.2), (1.55, z + 4.1), (1.2, z + 4.6), (0.2, z + 4.8)], m["teal"], n=20, matrix=T((x, y, 0)))
    for h in (1.6, 2.6, 3.6):
        looks.annulus(v, 1.53, 1.64, z + h, z + h + 0.12, m["dark"], n=20, matrix=T((x, y, 0)))
    looks.annulus(v, 1.56, 1.6, z + 2.0, z + 2.3, m["cyan"], n=20, matrix=T((x, y, 0)))
    v.tube([(x, y - 1.5, z + 1.6), (x, y - 1.5, z - 0.8), (x, y - 4.0, z - 1.5)], 0.13, m["steel"], n=6)
    s.box((x, y, z + 2.4), (3.0, 3.0, 4.4), m["teal"])


def dish(v, s, x, y, z, turn):
    """A satellite dish on a post"""
    at = T((x, y, z)) @ R(d(turn), 4, "Z")
    v.tube([(0, 0, -5.0), (0, 0, 2.4)], 0.18, m["steel"], n=8, matrix=at)
    v.lathe([(0.15, 0), (1.1, 0.25), (1.6, 0.6), (1.62, 0.7)], m["armor"], n=20, matrix=at @ T((0.2, 0, 2.9)) @ R(d(65), 4, "Y"))
    v.tube([(0.2, 0, 2.9), (1.1, 0, 3.3)], 0.05, m["steel"], n=5, matrix=at)
    v.ball((1.15, 0, 3.32), 0.12, m["red"], n=8, matrix=at)
    s.box((0, 0, 1.8), (0.5, 0.5, 3.8), m["steel"], matrix=at)


def antenna(v, s, x, y, z, high=9.0):
    v.lathe([(0.9, z - 0.6), (0.6, z + 0.4), (0.22, z + 1.0)], m["dark"], n=10, matrix=T((x, y, 0)))
    v.tube([(x, y, z - 5.0), (x, y, z + high)], [0.2, 0.06], m["steel"], n=6)
    for h in (0.45, 0.65, 0.85):
        v.tube([(x - 1.3, y, z + high * h), (x + 1.3, y, z + high * h)], 0.04, m["steel"], n=4)
    v.ball((x, y, z + high + 0.1), 0.22, m["red"], n=8)
    s.box((x, y, z + 2.0), (0.6, 0.6, 4.4), m["steel"])


def ac_unit(v, s, x, y, z, turn):
    """A cooling block with two fans on top (decor Fan), on a bracket"""
    at = T((x, y, z)) @ R(d(turn), 4, "Z")
    rbox(v, (0, 0, 0.8), (2.6, 5.0, 1.6), m["steel"], r=0.12, matrix=at)
    for e in (-1, 1):
        looks.annulus(v, 0.95, 1.12, 1.55, 1.75, m["dark"], n=16, matrix=at @ T((0, e * 1.25, 0)))
        v.lathe([(0.95, 1.5), (0.95, 1.52)], m["black"], n=16, matrix=at @ T((0, e * 1.25, 0)))
    v.box((1.32, 0, 0.8), (0.04, 4.0, 0.12), m["cyan"], matrix=at)
    v.box((0, 0, -0.2), (3.2, 5.4, 0.3), m["dark"], matrix=at)
    v.tube([(-1.0, 0, -0.4), (-1.0, 0, -6.0)], 0.14, m["steel"], n=6, matrix=at)
    s.box((0, 0, 0.8), (2.6, 5.0, 1.6), m["steel"], matrix=at)


FANS = []  # (x, y, z) of the fans, for the decor parts
CLUTTER = []  # what stands off the edges: (roof, edge, kind)


def crane_pivot():
    at_, run, rise = slope("N", "NE", CRANE_AT)
    return at_.x, at_.y, at_.z + 0.42 + abs(rise) / 0.8 / run * 2.2 + HANG  # the bridge rises under its long side


def out_of(name, a, far):
    """far m outside the middle of a roof's edge"""
    x, y = on(name, a, -far)
    return x, y, ROOFS[name]["z"]


def clutter():
    v, s = Mesh(), Mesh()
    # the projector in the middle, the koi swim around its light
    v.lathe([(1.9, 3.7), (1.9, 4.35), (1.5, 4.6), (1.2, 5.0), (1.0, 7.4), (1.7, 8.6), (1.9, 9.4), (1.6, 9.5), (1.3, 9.1)], [m["cyan"], m["dark"], m["dark"], m["steel"], m["steel"], m["cyan"], m["dark"], m["white"], m["dark"], m["white"]], n=20)
    for i in range(4):
        a = 90 * i + 45
        v.tube([1.6 * u(a) + Vector((0, 0, 4.4)), 1.25 * u(a) + Vector((0, 0, 6.8)), 1.8 * u(a) + Vector((0, 0, 8.8))], 0.12, m["steel"], n=6)
        v.box((1.02, 0, 6.2), (0.2, 0.5, 0.9), m["circuit_cyan"], matrix=R(d(a + 45), 4, "Z"))
    s.lathe([(1.9, 3.7), (1.9, 4.35), (1.3, 5.0), (1.1, 7.4), (1.8, 9.4)], m["steel"], n=10)
    # the tower crane beside the bridge N - NE, its load is the part
    x, y, z = crane_pivot()
    way = u(CRANE_AT + 90)
    turn = T((x, y, 0)) @ R(d(CRANE_AT + 90), 4, "Z")  # +x points away from the bridge
    foot, top = 13.5, z + 5.0
    for sx in (-0.7, 0.7):
        for sy in (-0.7, 0.7):
            v.tube([(foot + sx, sy, STREET), (foot + sx, sy, top - 1.8)], 0.13, m["orange"], n=5, matrix=turn)
    h, e = -8.0, 1
    while h < top - 3.5:  # its lattice
        for sy in (-0.7, 0.7):
            v.tube([(foot - 0.7 * e, sy, h), (foot + 0.7 * e, sy, h + 1.7)], 0.07, m["orange"], n=4, matrix=turn)
            v.tube([(foot + sy, 0.7 * e, h), (foot + sy, -0.7 * e, h + 1.7)], 0.07, m["orange"], n=4, matrix=turn)
        h, e = h + 1.7, -e
    v.box((foot, 0, z + 1.1), (1.9, 1.9, 0.5), m["dark"], matrix=turn)
    for sy in (-0.55, 0.55):  # the jib, its counterweight and what holds them
        v.tube([(-1.6, sy, z + 1.0), (foot + 6.0, sy, z + 1.0)], 0.13, m["orange"], n=5, matrix=turn)
    v.tube([(-1.4, 0, z + 2.0), (foot - 1.0, 0, z + 2.3)], 0.12, m["orange"], n=5, matrix=turn)
    for i in range(10):
        q = -1.2 + i * 1.4
        for sy in (-0.55, 0.55):
            v.tube([(q, sy, z + 1.0), (q + 0.7, 0, z + 2.1), (q + 1.4, sy, z + 1.0)], 0.06, m["orange"], n=4, matrix=turn)
    v.tube([(-0.5, 0, z + 2.1), (foot, 0, top), (foot + 5.6, 0, z + 1.1)], 0.06, m["steel"], n=5, matrix=turn)
    rbox(v, (foot + 4.8, 0, z + 0.3), (2.0, 1.7, 1.9), m["dark"], r=0.1, matrix=turn)
    v.box((foot + 4.8, 0, z + 0.6), (2.04, 1.74, 0.3), m["hazard"], matrix=turn)
    rbox(v, (foot - 1.6, -1.2, z + 0.1), (1.8, 1.3, 1.9), m["armor"], r=0.12, matrix=turn)  # its cabin
    v.box((foot - 2.5, -1.2, z + 0.2), (0.06, 1.0, 0.9), m["cyan"], matrix=turn)
    v.ball(turn @ Vector((foot, 0, top + 0.1)), 0.3, m["red"], n=8)
    v.ball(turn @ Vector((-1.7, 0, z + 1.0)), 0.28, m["red"], n=8)
    for sy in (-2.35, 2.35):  # the bearings its load hangs in
        v.box((0, sy, z + 0.35), (0.5, 0.3, 1.3), m["dark"], matrix=turn)
    v.box((0, 0, z + 1.05), (0.8, 5.0, 0.35), m["dark"], matrix=turn)
    b = turn @ Vector((foot, 0, 0))
    e_ = Vector((*on("N", 330, 0.0, 6.5), 0))
    for low in (1.6, -4.0):
        v.tube([(e_.x, e_.y, low), (b.x, b.y, low)], 0.16, m["steel"], n=6)
    s.box((foot, 0, (top - 8) / 2), (1.6, 1.6, top + 8), m["orange"], matrix=turn)
    # the gantry the gondola hangs from, in the gap between S and the middle
    for x in (-5.6, 5.6):
        rbox(v, (x, LIFT_Y, (STREET + 10.6) / 2), (0.6, 0.6, 10.6 - STREET), m["dark"], r=0.06)
        s.box((x, LIFT_Y, (-14 + 10.6) / 2), (0.6, 0.6, 10.6 + 14), m["dark"])
        for h in range(-26, 10, 4):
            v.box((x, LIFT_Y, h), (0.7, 0.7, 0.12), m["amber"] if h > -10 else m["dark"])
        for e, low in ((12.6, 2.2), (22.9, -1.6)):  # braces to both towers, below the floors
            v.tube([(x, -e, low), (x, LIFT_Y, low - 2.5)], 0.16, m["steel"], n=6)
        for e in (-1.25, 1.25):  # cables through the hoists of the gondola
            v.tube([(x * 0.78, LIFT_Y + e, 10.2), (x * 0.78, LIFT_Y + e, -24.0)], 0.035, m["rubber"], n=4)
    rbox(v, (0, LIFT_Y, 10.9), (13.0, 1.4, 0.8), m["orange"], r=0.1)
    v.box((0, LIFT_Y - 0.72, 10.9), (12.0, 0.06, 0.2), m["amber"])
    v.box((0, LIFT_Y + 0.72, 10.9), (12.0, 0.06, 0.2), m["amber"])
    for x in (-4.37, 4.37):
        rbox(v, (x, LIFT_Y, 10.25), (1.0, 3.2, 0.6), m["dark"], r=0.08)
    # the dock of the billboard, off the inner edge of SE
    turn = T((*RAM, 2.0)) @ R(d(RAM_HEADING), 4, "Z")
    for e in (-1, 1):  # posts and beam 3 m from the edge: what the billboard drags along on its way back falls
        rbox(v, (DOCK_X, e * (RAM_W / 2 + 0.75), (STREET - 2.0 + 5.2) / 2), (0.6, 0.6, 5.2 - STREET + 2.0), m["dark"], r=0.06, matrix=turn)
        s.box((DOCK_X, e * (RAM_W / 2 + 0.75), (-10 + 5.2) / 2), (0.6, 0.6, 15.2), m["dark"], matrix=turn)
        for h in (0.5, 1.5, 2.5, 3.5):
            v.box((DOCK_X, e * (RAM_W / 2 + 0.75), h), (0.68, 0.68, 0.3), m["red"] if h % 2 > 1 else m["hazard"], matrix=turn)
        v.tube([(DOCK_X, e * 2.2, 5.5), (-1.0, e * 2.2, 5.0)], 0.12, m["steel"], n=6, matrix=turn)  # magnets that hold it, over its top
        v.lathe([(0.3, 4.5), (0.5, 4.65), (0.5, 4.95), (0.2, 5.1)], m["dark"], n=12, matrix=turn @ T((-0.8, e * 2.2, 0)))
        v.lathe([(0.42, 4.42), (0.42, 4.48)], m["violet"], n=12, matrix=turn @ T((-0.8, e * 2.2, 0)))
    rbox(v, (DOCK_X, 0, 5.4), (0.9, RAM_W + 2.4, 0.6), m["dark"], r=0.08, matrix=turn)
    v.box((DOCK_X + 0.47, 0, 5.4), (0.04, RAM_W + 1.6, 0.16), m["red"], matrix=turn)
    # tanks, dishes, antennas and coolers on brackets, all at least 3 m off an edge
    for name, a, kind in (("NE", 90, "tank"), ("NE", 30, "antenna"), ("NW", 150, "tank"), ("NW", 90, "dish"), ("N", 150, "antenna"), ("N", 30, "dish"),
                          ("S", 270, "tank"), ("S", 330, "cooler"), ("SE", 270, "dish"), ("SE", 30, "cooler"), ("SW", 210, "tank"), ("SW", 270, "cooler")):
        x, y, z = out_of(name, a, 4.6)
        bx, by, _ = out_of(name, a, 0.3)
        v.tube([(bx, by, z - 1.4), (x, y, z - 1.4)], 0.14, m["steel"], n=6)  # the bracket
        v.tube([(bx, by, z - 3.6), (x, y, z - 1.5)], 0.11, m["steel"], n=6)
        if kind == "tank":
            tank(v, s, x, y, z)
        elif kind == "dish":
            dish(v, s, x, y, z, a + 180)
        elif kind == "antenna":
            antenna(v, s, x, y, z)
        else:
            ac_unit(v, s, x, y, z, a)
            n = u(a)
            for e in (-1, 1):
                FANS.append((x - n.y * e * 1.25, y + n.x * e * 1.25, z + 1.52))
    c.static(A + "Clutter", v, s)


# ---------------------------------------------------------------- the city around and below

def puffs(v, spots):
    for i, (x, y, z, size) in enumerate(spots):
        for k in range(3):
            a = 2.4 * k + i
            f = 1 - 0.17 * k
            v.ball((x + size * 0.75 * cos(a) * (k > 0), y + size * 0.5 * sin(a) * (k > 0), z + size * 0.12 * k), size * f, m["cloud"], n=10, scale=(1.25, 0.9, 0.36))


def city():
    """All of it ends below z = -4.5, so render.py doesn't count it for the size of the picture: one looks down on the city"""
    v, far = Mesh(), Mesh()
    for mesh in (v, far):
        mesh.box((0, 8, STREET - 1.0), (250, 290, 1.6), m["black"])
    for at, mat, across in ((-52, "amber", 0), (57, "magenta", 0), (-56, "cyan", 1), (62, "amber", 1)):  # four streets with light
        for off in (-1.7, 1.7):
            size, spot = ((250, 0.5, 0.3), (0, at + off, STREET + 0.15)) if across else ((0.5, 289, 0.3), (at + off, 8, STREET - 0.24))
            v.box(spot, size, m[mat if off < 0 else "white"])
            far.box(spot, size, m[mat])
    # other skyscrapers, lower than the arena: a ring of roofs that one looks down on
    for i, (x, y, w, t, high, crown) in enumerate(((-72, 20, 17, 20, -9, "violet"), (-76, -28, 20, 16, -14, "cyan"), (-40, -76, 18, 18, -11, "magenta"), (6, -80, 22, 16, -15, "violet"),
                                                   (44, -72, 16, 20, -9, "cyan"), (78, -24, 18, 18, -13, "magenta"), (76, 26, 20, 18, -10, "violet"), (-88, 74, 20, 20, -16, "cyan"),
                                                   (92, 78, 20, 20, -17, "magenta"), (-100, -80, 20, 20, -19, "violet"), (98, -78, 20, 20, -18, "cyan"), (-6, 112, 20, 18, -12, "cyan"))):
        v.box((x, y, (STREET + high) / 2), (w, t, high - STREET), m["dusk"], uv=16.0)
        far.box((x, y, (STREET + high) / 2), (w, t, high - STREET), m["dusk"], uv=16.0)
        v.box((x, y, high + 0.2), (w + 0.7, t + 0.7, 0.4), m["dark"])
        for q in (-1, 1):
            v.box((x + q * (w / 2 + 0.4), y, high + 0.2), (0.14, t, 0.16), m[crown])
            v.box((x, y + q * (t / 2 + 0.4), high + 0.2), (w, 0.14, 0.16), m[crown])
        rbox(v, (x + 3, y - 3, high + 1.1), (4.5, 3.5, 1.6), m["steel"], r=0.1)
        v.lathe([(1.5, high + 0.4), (1.5, high + 2.6), (0.2, high + 3.2)], m["teal"], n=12, matrix=T((x - 4, y + 4, 0)))
        if i % 3 == 0:
            neon.signboard(c, v, T((x, y - t / 2 - 0.4, high - 6)), 4, 9, ("magenta", "cyan", "amber")[i % 3])
    for i in range(26):  # dark blocks far down
        a, r = 137.5 * i, 58 + (i * 23) % 62
        x, y = r * cos(d(a)), 8 + r * sin(d(a))
        high = STREET + 3 + (i * 7) % 8
        v.box((x, y, (STREET + high) / 2), (12, 12, high - STREET), m["dark"])
        v.box((x, y - 6.05, high - 1.0), (8.0, 0.1, 0.4), m[("magenta", "cyan", "amber", "violet")[i % 4]])
    c.static(A + "City", v, far=far)
    v = Mesh()  # clouds between them
    puffs(v, ((-50, 6, -20, 13), (50, -2, -21, 14), (-22, -58, -20, 13), (30, -56, -22, 12), (-54, 44, -19, 14), (52, 52, -20, 13), (-14, 76, -12, 12), (24, 76, -13, 13), (52, 70, -14, 11), (-50, 72, -14, 12), (-40, 120, -18, 18), (10, 134, -18, 19), (60, 122, -18, 18), (-88, 118, -19, 17), (100, 112, -19, 17), (102, 56, -20, 15), (104, 22, -21, 14), (102, -20, -21, 14), (-104, 40, -19, 16), (-62, -52, -21, 15), (72, -50, -22, 14), (80, 4, -20, 14), (-92, -6, -20, 15)))
    c.static(A + "Clouds", v)
    # what stands higher than the arena: only behind it, seen from where the picture is taken
    v, far = Mesh(), Mesh()
    for i, (x, y, w, t, high, crown) in enumerate(SKYLINE):
        neon.tower(c, v, far, x, y, w, t, STREET, high, crown, 2 + i % 2)
    x, y, w, t, high, _ = SKYLINE[0]
    neon.signboard(c, v, T((x, y - t / 2 - 0.5, -11)), 5, 13, "cyan")
    x, y, w, t, high, _ = SKYLINE[1]
    neon.signboard(c, v, T((x, y - t / 2 - 0.5, 0)), 11, 4, "amber", "NOODLES")
    x, y, w, t, high, _ = SKYLINE[2]
    neon.signboard(c, v, T((x, y - t / 2 - 0.5, -12)), 5, 11, "magenta")
    c.static(A + "Skyline", v, far=far)


SKYLINE = ((-32, 60, 13, 12, 3, "magenta"), (5, 63, 15, 12, 8, "violet"), (39, 59, 12, 12, 0, "cyan"))


# ---------------------------------------------------------------- the jump

def zone():
    """Shows where gravity is low: hoops of light along the flight, two emitters below that shine up, arrows. No collision"""
    v = Mesh()
    turn = R(d(JUMP), 4, "Z") @ T((0, JUMP_SIDE, 0))
    for i, s_ in enumerate((16.0, 18.4, 20.8, 23.2)):
        z, w, h = arc(11, s_) + 1.0, 3.3, 2.3
        ring = [(s_, y, z + q) for y, q in looks.rounded((2 * w, 2 * h), 1.0, 3)]
        v.tube(ring + ring[:1], 0.1, m["violet" if i % 2 else "cyan"], n=6, matrix=turn)
        inner = [(s_, y, z + q) for y, q in looks.rounded((2 * w - 0.7, 2 * h - 0.7), 0.8, 3)]
        v.tube(inner + inner[:1], 0.04, m["white"], n=4, matrix=turn)
        for q in (-1, 1):  # arrows that point up, on both sides
            for k in range(2):
                y, b = q * (w + 0.75), z - 0.9 + 1.3 * k
                v.loft([[(s_ + e, y + dy, b + dz) for dy, dz in ((-0.5, 0), (0, 0.5), (0.5, 0), (0.5, 0.25), (0, 0.75), (-0.5, 0.25))] for e in (-0.04, 0.04)], m["green"], matrix=turn)
    for s_ in (17.2, 22.0):
        v.lathe([(0.9, -7.0), (1.5, -6.4), (1.5, -5.9), (1.1, -5.7)], [m["dark"], m["steel"], m["violet"], m["dark"], m["white"]], n=16, matrix=turn @ T((s_, 0, 0)))
        v.lathe([(1.0, -5.6), (3.0, 11.0)], m["ray"], n=20, matrix=turn @ T((s_, 0, 0)))
        for h in (-3.0, 0.5):
            r = 1.0 + 2.0 * (h + 5.6) / 16.6
            looks.annulus(v, r, r + 0.12, h, h + 0.08, m["violet"], n=24, matrix=turn @ T((s_, 0, 0)))
    v.tube([(13.6, 0, -6.6), (24.9, 0, -6.6)], 0.22, m["steel"], n=6, matrix=turn)  # the beam they sit on, between the towers
    at_, run, _ = slope("N", "NE", CRANE_AT)  # red light over both ends of the bridge that the crane swings across
    for (x, y, z), way in zip(link("N", "NE", CRANE_AT), (CRANE_AT, CRANE_AT + 180)):
        turn = T((x, y, z + 4.4)) @ R(d(way - 90), 4, "Z")
        v.box((0, 0.1, 0), (6.4, 0.06, 1.3), m["holo_red"], matrix=turn)
        for h in (-0.75, 0.75):
            v.tube([(-3.3, 0.1, h), (3.3, 0.1, h)], 0.07, m["red"], n=6, matrix=turn)
        looks.letters(v, "CRANE", 0.85, 0.06, m["red"], turn)
        for e in (-2.75, 2.75):  # an arrow down to what swings there
            v.loft([[(e + a_, b_, h) for a_, h in ((-0.4, 0.35), (0.0, -0.4), (0.4, 0.35))] for b_ in (-0.03, 0.04)], m["red"], matrix=turn)
    c.static(A + "Zone", v)


# ---------------------------------------------------------------- what cars ride and what strikes

def bridge():
    v, s = Mesh(), Mesh()
    neon.ride(c, v, s, BRIDGE, 1.4, cell=2.5)
    x, y = BRIDGE[0] / 2, BRIDGE[1] / 2
    for q in (-1, 1):
        paint(v, rect(*sorted((q * (x - 0.55), q * (x - 1.15))), -y + 0.8, y - 0.8), 0, "hazard")  # its open sides
        for i in range(2):  # chevrons that point off it, to both roofs
            neon.arrow(c, v, 0, q * (2.2 + 1.6 * i), 0, 90 * q, 1.4, "amber")
        v.box((q * (x + 0.03), 0, -0.75), (0.08, BRIDGE[1] - 1.4, 0.3), m["amber"])
        for e in (-1, 1):  # the magnets it floats on
            v.lathe([(0.7, -2.3), (0.95, -1.9), (0.95, -1.45)], [m["dark"], m["steel"], m["dark"], m["dark"]], n=12, matrix=T((q * 2.2, e * 3.0, 0)))
            v.lathe([(0.12, -3.6), (0.8, -2.32)], m["holo_cyan"], n=12, matrix=T((q * 2.2, e * 3.0, 0)))
    v.loft([[(px * f, py * f, z) for px, py in looks.rounded((BRIDGE[0] - 1.0, BRIDGE[1] - 1.4), 1.6)] for f, z in ((0.8, -2.0), (1.0, -1.42))], m["dark"])
    for e in (-1, 1):
        v.box((0, e * (y - 0.03), -0.8), (BRIDGE[0] - 1.0, 0.06, 0.2), m["amber"])
    c.prop("sumo_nr_bridge", "Sliding sky bridge", v, s, ground="asphalt", friction=0.9)


def gondola():
    v, s = Mesh(), Mesh()
    looks.plate(v, rect(-CAB[0] / 2, CAB[0] / 2, -CAB[1] / 2, CAB[1] / 2), 0, CAB_DEEP, m["ride"], m["dark"], trim=m["amber"], width=0.45, band=0.35, uv=5.0)
    block(s, (0, 0, -CAB_DEEP / 2), (*CAB, CAB_DEEP), (3, 4, 2), m["ride"])
    x, y = CAB[0] / 2, CAB[1] / 2
    for i in range(2):
        neon.arrow(c, v, -1.6, -1.0 + 2.0 * i, 0, 90, 1.5, "amber")
        neon.arrow(c, v, 1.6, 1.0 - 2.0 * i, 0, -90, 1.5, "amber")
    for q in (-1, 1):
        paint(v, rect(*sorted((q * (x - 0.55), q * (x - 1.05))), -y + 0.7, y - 0.7), 0, "hazard")
        # the hoists that climb its cables, beside the floor: solid
        rbox(v, (q * 4.27, 0, 0.6), (0.82, 3.2, 1.6), m["orange"], r=0.1)
        v.box((q * 4.2, 0, -0.75), (0.7, 2.9, 1.2), m["dark"])  # its foot, against the side of the floor
        v.box((q * 4.69, 0, 0.9), (0.04, 2.4, 0.2), m["amber"])
        for e in (-1.25, 1.25):
            v.lathe([(0.2, 1.4), (0.2, 1.9)], m["dark"], n=8, matrix=T((q * 4.37, e, 0)))
        block(s, (q * 4.27, 0, 0.0), (0.8, 3.2, 2.6), (1, 2, 2), m["orange"])
        for e in (-1, 1):  # buckets, brushes: it cleans windows
            v.box((q * (x + 0.25), e * (y - 1.3), -0.9), (0.5, 1.6, 1.0), m["teal"])
    # its body: a wall for the lower roof while it is up. 1 cm proud, there is only DOCK to the towers
    for q in (-1, 1):
        for h, high, mat in ((-0.9, 0.16, "amber"), (-3.75, 0.7, "hazard")):
            v.box((0, q * (y - 0.01), h), (CAB[0] - 0.5, 0.04, high), m[mat], uv=3.0)
        for e in (-1, 1):
            v.box((e * (x - 0.3), q * (y - 0.01), -2.25), (0.3, 0.04, 2.1), m["steel"])
        looks.letters(v, "WAIT", 1.7, 0.03, m["amber"], T((0, q * (y - 0.005), -2.25)) @ R(d(0 if q < 0 else 180), 4, "Z"))
        for e in (-3.6, -1.9, 1.9, 3.6):
            v.box((q * (x + 0.03), e, -2.5), (0.1, 0.25, 3.2), m["steel"])
        v.box((q * (x + 0.02), 0, -3.4), (0.08, CAB[1] - 1.0, 0.2), m["amber"])
    c.prop("sumo_nr_gondola", "Window cleaner's gondola", v, s, ground="asphalt", friction=0.9)


def web(mesh, rings, mat):
    """Collision of a turning floor (see turntables.py): rings of (radius, z, corners) from the middle of the top outwards and down"""
    verts, faces, starts = [], [], []
    for r, z, n in rings:
        starts.append(len(verts))
        verts += [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for i in range(n)]
    for (_, _, n0), (_, _, n1), s0, s1 in zip(rings, rings[1:], starts, starts[1:]):
        i = j = 0
        while i < n0 or j < n1:
            if j < n1 and (i >= n0 or (j + 0.5) / n1 <= (i + 0.5) / n0):
                faces.append((s0 + i % n0, s1 + j % n1, s1 + (j + 1) % n1))
                j += 1
            else:
                faces.append((s0 + i % n0, s1 + j % n1, s0 + (i + 1) % n0))
                i += 1
    faces.append(tuple(range(rings[0][2])))
    faces.append(tuple(range(starts[-1], starts[-1] + rings[-1][2]))[::-1])
    mesh.add(verts, faces, mat)


def helipad():
    """Flush with its roof: its solid rim goes on under the roof's edge, see flush() in turntables.py"""
    v, s = Mesh(), Mesh()
    r = PAD_R
    v.lathe([(4.4, -1.2), (5.6, -1.1), (r, -0.6), (r, 0.0), (r - 0.45, 0.0)], [m["dark"], m["dark"], m["amber"], m["amber"], m["dark"], m["ride"]], n=72, uv=5.0)
    looks.annulus(v, 5.2, 5.7, -0.03, 0.01, m["white"], n=64)
    looks.annulus(v, 4.6, 4.75, -0.03, 0.01, m["green"], n=64)
    write(v, "H", 4.0, 0, 0, 0, 0, "white")
    for i in range(12):  # lamps around it
        a = 2 * pi * (i + 0.5) / 12
        paint(v, looks.circle(0.22, 8, 6.1 * cos(a), 6.1 * sin(a)), 0, "white" if i % 2 else "green")
    for i in range(3):  # which way it turns
        a = 2 * pi * i / 3 + 0.5
        neon.arrow(c, v, 3.8 * cos(a), 3.8 * sin(a), 0, a / pi * 180 + 90, 1.1, "amber")
    web(s, [(2.4, 0, 8), (4.8, 0, 14), (r - 0.6, 0, 20), (r + GAP + 0.07, 0.015, 32), (r + GAP + 0.16, -0.05, 32), (4.6, -1.2, 10)], m["ride"])
    c.prop("sumo_nr_helipad", "Helipad turntable", v, s, ground="asphalt_wet", friction=0.6)


def billboard():
    """Its front at x = 0 pointing to +x, the bottom 0.3 m above the floor at the origin"""
    v, s = Mesh(), Mesh()
    h0, h1, w = 0.3, 3.5, RAM_W / 2
    rbox(v, (-0.6, 0, (h0 + h1) / 2), (1.0, RAM_W, h1 - h0), m["dark"], r=0.12)
    neon.signboard(c, v, T((0.0, 0, 2.3)) @ R(d(90), 4, "Z"), RAM_W - 1.4, 1.6, "magenta")
    for z in (h0 + 0.12, h1 - 0.12):
        v.box((0.02, 0, z), (0.1, RAM_W - 0.2, 0.2), m["red"])
    for e in (-1, 1):
        v.box((0.02, e * (w - 0.1), (h0 + h1) / 2), (0.1, 0.2, h1 - h0 - 0.2), m["red"])
        v.box((-0.6, e * (w + 0.02), (h0 + h1) / 2), (0.8, 0.06, h1 - h0 - 0.3), m["hazard"], uv=1.5)
        v.lathe([(0.35, 0.05), (0.42, 0.25), (0.3, 0.32)], m["steel"], n=12, matrix=T((-0.6, e * 1.6, 0)))
        v.lathe([(0.05, -0.25), (0.33, 0.06)], m["holo_violet"], n=12, matrix=T((-0.6, e * 1.6, 0)))
    v.box((0.02, 0, 0.95), (0.06, RAM_W - 1.0, 0.5), m["sign_amber"])
    v.box((-1.12, 0, (h0 + h1) / 2), (0.06, RAM_W - 1.0, h1 - h0 - 0.6), m["circuit_violet"])
    looks.letters(v, "SALE", 0.36, 0.04, m["white"], T((0.06, 0, 0.95)) @ R(d(90), 4, "Z"))
    for e in (-1, 1):  # warning lamps on top
        v.ball((-0.6, e * (w - 0.5), h1 + 0.15), 0.22, m["red"], n=10)
    block(s, (-0.6, 0, (h0 + h1) / 2), (1.2, RAM_W, h1 - h0), (1, 3, 2), m["dark"])
    c.prop("sumo_nr_billboard", "Billboard sled", v, s, ground="metal", friction=0.4)


def cooler():
    """The load of the crane: a cooling unit. The pivot at the origin, it hangs down and swings along y"""
    v, s = Mesh(), Mesh()
    long, wide, high = 4.4, 2.4, 2.3
    z = -HANG + high / 2
    v.tube([(-2.2, 0, 0), (2.2, 0, 0)], 0.22, m["chrome"], n=10)
    v.box((0, 0, 0), (0.7, 0.7, 0.7), m["orange"])
    v.lathe([(0.3, z + high / 2 - 0.05), (0.3, z + high / 2 + 0.2), (0.45, z + high / 2 + 0.25), (0.45, z + high / 2 + 0.7), (0.2, z + high / 2 + 0.95)], [m["dark"], m["dark"], m["red"], m["red"], m["dark"], m["red"]], n=14)  # its light
    for q in (-1, 1):
        for e in (-1, 1):
            v.tube([(q * 0.3, 0, 0), (q * (long / 2 - 0.25), e * (wide / 2 - 0.2), z + high / 2)], 0.08, m["steel"], n=5)
    rbox(v, (0, 0, z), (long, wide, high), m["armor"], r=0.12)
    for q in (-1, 1):
        for e in (-1, 1):  # its fans, on the sides that hit
            at = T((e * 1.05, q * (wide / 2 + 0.01), z + 0.05)) @ R(d(-90 * q), 4, "X")
            looks.annulus(v, 0.74, 0.88, -0.04, 0.09, m["dark"], n=20, matrix=at)
            v.lathe([(0.74, -0.02), (0.74, 0.02)], m["black"], n=20, matrix=at)
            for k in range(5):
                v.box((0.4, 0, 0.04), (0.62, 0.16, 0.04), m["steel"], matrix=at @ R(d(72 * k + 20 * e), 4, "Z"))
            v.lathe([(0.14, 0.0), (0.14, 0.09)], m["red"], n=10, matrix=at)
        v.box((0, q * (wide / 2 + 0.01), z - high / 2 + 0.13), (long - 0.1, 0.1, 0.16), m["red"])
        v.box((0, q * (wide / 2 + 0.01), z + high / 2 - 0.13), (long - 0.1, 0.1, 0.16), m["hazard"], uv=1.5)
        v.box((q * (long / 2 + 0.01), 0, z), (0.06, 1.7, 1.5), m["dark"])
        v.box((q * (long / 2 + 0.03), 0, z + 0.4), (0.06, 1.3, 0.12), m["red"])
        for e in (-1, 1):
            v.ball((q * (long / 2 - 0.3), e * (wide / 2 - 0.3), z + high / 2 + 0.1), 0.17, m["red"], n=8)
    block(s, (0, 0, z), (long, wide, high), (2, 2, 2), m["armor"])
    c.prop("sumo_nr_cooler", "Cooling unit on a crane", v, s, ground="metal", friction=0.4)


# ---------------------------------------------------------------- what only looks

KOI_R, KOI_TURN = 9.5, 160  # m from the axis, degrees that a koi reaches around it


def koi(v, far, start, z0, body, patch, line):
    """A fish of light that swims up around the axis. e: 0 at its tail, 1 at its nose"""
    def frame(e):
        a = start + KOI_TURN * e
        up = 8.5 * e + 0.8 * sin(e * 2 * pi)
        p = u(a) * (KOI_R + 0.9 * sin(e * 2 * pi * 1.1)) + Vector((0, 0, z0 + up))
        t_ = (u(a + 90) * (KOI_R * d(KOI_TURN)) + Vector((0, 0, 8.5))).normalized()
        out = (u(a) - t_ * u(a).dot(t_)).normalized()
        return p, t_, out, t_.cross(out) * -1 if t_.cross(out).z < 0 else t_.cross(out)

    def size(e):  # half its height
        stops = ((0.0, 0.5), (0.1, 0.75), (0.25, 1.5), (0.45, 2.5), (0.62, 3.0), (0.78, 2.85), (0.9, 2.15), (0.97, 1.2), (1.0, 0.5))
        for (e0, s0), (e1, s1) in zip(stops, stops[1:]):
            if e <= e1:
                return s0 + (s1 - s0) * (e - e0) / (e1 - e0)
        return stops[-1][1]
    n, count = 14, 30
    for mesh, rows, sides in ((v, count, n), (far, 12, 8)):
        verts, faces, mats = [], [], []
        for i in range(rows + 1):
            p, _, out, up = frame(i / rows)
            h = size(i / rows)
            verts += [p + out * (0.72 * h * cos(2 * pi * j / sides)) + up * (h * sin(2 * pi * j / sides)) for j in range(sides)]
        for i in range(rows):
            for j in range(sides):
                q = (j + 1) % sides
                faces.append((i * sides + j, i * sides + q, (i + 1) * sides + q, (i + 1) * sides + j))
                back = sin(2 * pi * (j + 0.5) / sides) > -0.15 and sin(i * 19.0 / rows + start) + 0.5 * sin(2.4 * j + start) > 0.25
                mats.append(m[patch if back else body])
        faces += [tuple(range(sides)), tuple(range((rows + 1) * sides - 1, rows * sides - 1, -1))]
        mesh.add(verts, faces, mats + [m[body]] * 2)
    for i in range(2, count):  # lines of light around it
        p, _, out, up = frame(i / count)
        h = size(i / count) * 1.01
        ring = [p + out * (0.72 * h * cos(2 * pi * j / 12)) + up * (h * sin(2 * pi * j / 12)) for j in range(13)]
        v.tube(ring, 0.035, m[line], n=3)
    for j in (3, 9):  # its back and its belly
        v.tube([frame(e)[0] + frame(e)[3] * (size(e) * (1 if j == 3 else -1)) for e in (i / 24 for i in range(25))], 0.07, m[line], n=4)

    def fin(root, tips, mat):
        """Between points on the body and the points of its edge, with rays"""
        k = 0.03
        side = (tips[0] - root[0]).cross(tips[-1] - root[0]).normalized() * k
        loop = root + tips[::-1]
        for mesh in (v, far):
            mesh.loft([[q - side for q in loop], [q + side for q in loop]], mat)
        v.tube(tips, 0.07, m[line], n=4)
        for a_, b_ in zip(root, tips):
            v.tube([a_, b_], 0.045, m[line], n=3)
    p, t_, out, up = frame(0.03)
    for q in (-1, 1):  # tail
        fin([p + up * (0.3 * q * k) for k in (0, 0.4, 0.8, 1.0)], [p - t_ * a_ + up * (q * b_) + out * w for a_, b_, w in ((2.2, 0.3, 0.3), (4.4, 1.9, 0.8), (6.2, 3.7, 1.3), (5.2, 4.6, 1.3))], m[patch])
    back = [0.4 + 0.07 * i for i in range(6)]  # on its back
    fin([frame(e)[0] + frame(e)[3] * size(e) * 0.97 for e in back], [frame(e - 0.05)[0] + frame(e)[3] * (size(e) + h) for e, h in zip(back, (0.7, 1.9, 2.5, 2.7, 2.1, 0.4))], m[patch])
    for q in (-1, 1):  # beside its chest
        p, t_, out, up = frame(0.78)
        h = size(0.78)
        root = [p - t_ * (0.5 * i) + out * (q * 0.68 * h) - up * 0.5 for i in range(4)]
        fin(root, [r - t_ * a_ + out * (q * b_) - up * w for r, (a_, b_, w) in zip(root, ((1.1, 3.3, 0.9), (2.3, 3.6, 1.3), (2.7, 2.7, 1.6), (2.3, 1.6, 1.5)))], m[patch])
        p, t_, out, up = frame(0.93)
        v.ball(p + out * (q * 0.72 * size(0.93) * 0.9) + up * 0.6, 0.36, m["dark"], n=10)
        p, t_, out, up = frame(0.99)
        v.tube([p + out * (q * 0.4), p + out * (q * 1.2) + t_ * 0.9 - up * 0.4, p + out * (q * 2.0) + t_ * 0.6 - up * 1.4], 0.07, m[line], n=4)


def frame():
    """The landmark: two koi of light, 25 m long, that swim up around the light of the projector"""
    v, far = Mesh(), Mesh()
    koi(v, far, 0, 9.0, "koi_white", "koi_magenta", "cyan")
    koi(v, far, 180, 9.0, "koi_cyan", "koi_amber", "white")
    c.decor(A + "Koi", v, far=far)
    v = Mesh()  # its light, and bubbles in it
    v.lathe([(1.5, 5.5), (3.4, 27.0)], m["ray"], n=24)
    v.lathe([(0.5, 5.5), (1.2, 27.0)], m["field"], n=16)
    for i in range(22):
        a, h = 137.5 * i, 6.5 + 0.9 * i
        looks.annulus(v, 0.22 + 0.05 * (i % 4), 0.3 + 0.05 * (i % 4), -0.03, 0.03, m["cyan" if i % 3 else "white"], n=10, matrix=T((*((1.0 + 0.085 * i) * u(a)).xy, h)) @ R(d(90), 4, "X") @ R(d(a), 4, "Y"))
    c.decor(A + "Ray", v)
    v = Mesh()  # a ring of glyphs that turns the other way around the projector
    r = 4.3
    looks.annulus(v, r - 0.1, r + 0.1, 0.85, 1.0, m["cyan"], n=48)
    looks.annulus(v, r - 0.1, r + 0.1, -1.0, -0.85, m["magenta"], n=48)
    looks.annulus(v, 2.8, r - 0.3, -0.01, 0.01, m["ray"], n=48)
    looks.annulus(v, 2.65, 2.8, -0.06, 0.06, m["violet"], n=32)
    for i in range(12):
        p = u(30 * i) * r
        neon.signboard(c, v, T((p.x, p.y, 0)) @ R(d(30 * i + 90), 4, "Z"), 1.6, 1.0, ("cyan", "magenta")[i % 2])
    c.decor(A + "Halo", v)


def small_decor():
    for name, body, lamp in (("FlyerA", "rose", "cyan"), ("FlyerB", "teal", "magenta"), ("FlyerC", "orange", "white")):
        v = Mesh()
        neon.flyer(c, v, body, lamp)
        c.decor(A + name, v)
    v = Mesh()  # a lane of traffic: three flyers, both ways
    for i, (x, y, body) in enumerate(((-9, 1.6, "armor"), (0, -1.6, "rose"), (11, 1.6, "teal"))):
        s = Mesh()
        neon.flyer(c, s, body, ("cyan", "magenta", "white")[i])
        s.bm.verts.index_update()
        v.add([vv.co.copy() for vv in s.bm.verts], [tuple(q.index for q in f.verts) for f in s.bm.faces], [s.materials[f.material_index] for f in s.bm.faces],
              matrix=T((x, y, 0.5 * i)) @ R(d(180 if y < 0 else 0), 4, "Z"))
        s.bm.free()
    c.decor(A + "Lane", v)
    v = Mesh()  # floats over the sliding bridge, so all see where it is
    looks.annulus(v, 2.3, 2.6, 0, 0.16, m["amber"], n=32)
    looks.annulus(v, 1.7, 2.1, 0.04, 0.12, m["holo_amber"], n=32)
    for q in range(4):
        v.lathe([(0.03, -1.7), (0.42, -0.5), (0.42, -0.35)], m["amber"], n=4, matrix=T((2.45 * cos(q * pi / 2), 2.45 * sin(q * pi / 2), 0)))
    c.decor(A + "Marker", v)
    v = Mesh()  # a beacon on the billboard's dock
    v.lathe([(0.4, 0), (0.4, 0.5), (0.25, 0.7)], m["red"], n=14)
    for e in (-1, 1):
        v.loft([[(e * x, y, z) for y, z in ((-w, 0.35 - h), (w, 0.35 - h), (w, 0.35 + h), (-w, 0.35 + h))] for x, w, h in ((0.3, 0.12, 0.1), (3.0, 0.8, 0.45))], m["holo_red"])
    c.decor(A + "Beacon", v)
    v = Mesh()  # the blades of a fan
    for i in range(5):
        v.loft([[(x, y + e, z) for e, z in ((-0.14, -0.03), (0.14, 0.03))] + [(x, y + 0.14, z + 0.05), (x, y - 0.14, z - 0.05)] for x, y, z in ((0.12, 0, 0), (0.9, 0.15, 0))], m["armor"],
               matrix=R(2 * pi * i / 5, 4, "Z"))
    v.lathe([(0.18, -0.05), (0.18, 0.08)], m["dark"], n=10)
    c.decor(A + "Fan", v)
    v = Mesh()  # a radar on the antenna of NE
    v.box((0, 0, 0), (0.3, 3.2, 0.5), m["armor"])
    v.box((0.17, 0, 0), (0.04, 2.8, 0.12), m["green"])
    v.lathe([(0.25, -0.6), (0.25, -0.2)], m["dark"], n=8)
    c.decor(A + "Radar", v)
    v = Mesh()  # a searchlight beam, tilted out of the vertical
    v.lathe([(0.6, 0), (2.6, 18)], m["holo_cyan"], n=12, matrix=R(d(28), 4, "Y"))
    v.lathe([(0.7, -0.6), (0.7, 0.2)], m["white"], n=12)
    c.decor(A + "Beam", v)
    v = Mesh()  # a drone that circles over the helipad
    v.ball((0, 0, 0), 0.6, m["armor"], n=12, scale=(1.3, 1, 0.7))
    v.box((0.7, 0, 0), (0.2, 0.7, 0.16), m["cyan"])
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        v.tube([(0, 0, 0.1), (x * 0.95, y * 0.95, 0.3)], 0.07, m["dark"], n=5)
        looks.annulus(v, 0.4, 0.55, 0.22, 0.36, m["dark"], n=14, matrix=T((x * 0.95, y * 0.95, 0)))
    v.loft([[(x * w, y * w, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, z in ((1.0, -4.0), (0.1, -0.4))], m["field"])
    c.decor(A + "Drone", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = c.arena(deep=14)
    for name in ("Roofs", "Clutter"):
        a.put(A + name, 0, 0)
    for name in ("Towers", "City", "Clouds", "Skyline", "Zone"):
        a.put(A + name, 0, 0, solid=False)
    # low gravity, in the frame of the jump: over the gap, and over SW as far as a fast car flies, but above the cars that stand there
    turned = [round(q, 9) for q in (cos(d(JUMP)), sin(d(JUMP)), 0, -sin(d(JUMP)), cos(d(JUMP)), 0, 0, 0, 1)]
    for name, s0, s1, z0, z1 in (("gravityJump", 14.0, 25.0, -3.0, 13.0), ("gravityLanding", 24.8, 37.0, 3.2, 13.0)):
        neon.gravity(a, name, (*jump((s0 + s1) / 2), (z0 + z1) / 2), (s1 - s0, 7.6, z1 - z0), LOW)
        a.lines[-1]["rotationMatrix"] = turned
    ne, nw = ROOFS["NE"], ROOFS["NW"]
    for x, y, z in ((0, 8, 4), (0, -8, 4), (-8, 36, 4), (8, 36, 4), (*ne["center"], 3), (nw["center"][0] - 3, nw["center"][1] + 4, 2.5), (nw["center"][0] + 2, nw["center"][1] - 5, 2.5),
                    (*(Vector((*RAM, 0)) + u(RAM_HEADING) * 16).xy, 2), (-7, -36, 0), (7, -36, 0), (PAD[0] - 9.5, PAD[1], 1)):
        a.goal(x, y, z)
    for x, y in ((-9.5, 5), (-6.5, -8.5), (9.5, 5), (9.5, -5)):
        a.spawn(x, y, 0 if x < 0 else 180, 4)
    for x in (-11, 11):
        a.spawn(x, 32, 0 if x < 0 else 180, 4)
    for name, z in (("NE", 3), ("NW", 2.5)):
        cx, cy = ROOFS[name]["center"]
        for k in ((60, 0) if name == "NE" else (120, 180)):
            p = Vector((cx, cy, 0)) + u(k) * 5
            a.spawn(p.x, p.y, k + 180, z)
    for e in (-1, 1):
        p = Vector((*RAM, 0)) + u(RAM_HEADING) * 8 + u(RAM_HEADING + 90) * 7.5 * e
        a.spawn(p.x, p.y, RAM_HEADING, 2)
        a.spawn(8 * e, -30, 90 + 90 * e, 0)
    soft = {name: tuple(0.45 + 0.55 * q for q in COLORS[name]) for name in COLORS}
    white = (1.0, 0.96, 0.92)
    for x, y, z, color, bright in ((0, 0, 16, white, 11), (-12, 0, 15, soft["cyan"], 9), (12, 0, 15, soft["magenta"], 9), (0, 34, 15, white, 10), (0, 17.75, 14.5, soft["amber"], 8),
                                   (29.9, 17.3, 15, white, 10), (-29.9, 17.3, 14, soft["cyan"], 10), (29.9, -17.3, 14, white, 10), (24, -14, 13, soft["red"], 8),
                                   (-29.9, -17.3, 13, white, 10), (-36, -20, 12, soft["green"], 8), (0, -33, 12, white, 10), (0, -18, 12, soft["amber"], 8),
                                   (-16, 26, 13, soft["violet"], 8), (16, 26, 14, soft["magenta"], 8), (-19, -11, 11, soft["violet"], 9), (15, 25, 11, soft["red"], 7)):
        a.light(x, y, z, color, bright, 40)
    return a


def moving():
    w = kit.world
    beat = dict(wait=3.6, warn=1.4, out=1.9, hold=0.8, back=5.5)
    print(f"billboard: {(RAM_TRAVEL + 0.4) / 2 * pi / beat['out']:.1f} m/s, back {RAM_TRAVEL / 2 * pi / beat['back']:.1f} m/s, every {sum(beat.values()):g} s")
    move, wait = 6.0, 4.5
    print(f"bridge: {STOP * pi / move:.1f} m/s, {STOP * (pi / move) ** 2:.2f} m/s2; gondola {4.0 / 2 * pi / 4.5:.2f} m/s")
    parts = [
        dict(type="slide", model="sumo_nr_bridge", position=w(-STOP, SLIDE_Y, 4.0), heading=0, travel=2 * STOP, wait=wait, move=move, phase=0, reach=6),
        dict(type="lift", model="sumo_nr_gondola", position=w(0, LIFT_Y, 0.0), travel=4.0, wait=3.5, move=4.5, phase=0, reach=7),
        dict(type="turntable", model="sumo_nr_helipad", position=w(*PAD, 1.0), startAngle=0, speedStart=0.2, speedEnd=0.4, speedUpTime=90, reach=8, deck=True),
        dict(type="punch", model="sumo_nr_billboard", position=w(*RAM, 2.0), heading=RAM_HEADING, travel=RAM_TRAVEL, windup=0.4, phase=1.0, warnSound="alarm", hitSound="whoosh", reach=5, **beat),
        dict(type="swing", model="sumo_nr_cooler", position=w(*crane_pivot()), heading=CRANE_AT, angle=SWING, period=BEAT, phase=0, reach=13)]
    print(f"cooler: {d(SWING) * 2 * pi / BEAT * (HANG - 1):.1f} m/s")
    for speed in (7, 8, 9, 10, 12, 14, 15, 16):
        far, top, t_, down = flight(speed)
        print(f"jump at {speed} m/s: {far:.1f} m far, {EDGE + KICK['over'] + far:.1f} m from the middle (SW is 24.5 to 44.5), {top:.1f} m above C, {t_:.1f} s, lands at {down:.1f} m/s down")
    d_ = kit.decor
    parts.append(d_(A + "Koi", type="turntable", position=w(0, 0, 4.0), startAngle=20, speedStart=0.22, speedEnd=0.22, speedUpTime=60))
    parts.append(d_(A + "Halo", type="turntable", position=w(0, 0, 4.0 + 6.6), startAngle=0, speedStart=-0.2, speedEnd=-0.2, speedUpTime=60))
    parts.append(d_(A + "Ray", type="turntable", position=w(0, 0, 4.0), startAngle=0, speedStart=-0.3, speedEnd=-0.3, speedUpTime=60))
    parts.append(d_(A + "Marker", type="slide", position=w(-STOP, SLIDE_Y, 4.0 + 8.0), heading=0, travel=2 * STOP, wait=wait, move=move, phase=0))
    beacon = Vector((*RAM, 0)) - u(RAM_HEADING) * -DOCK_X
    parts.append(d_(A + "Beacon", type="turntable", position=w(beacon.x, beacon.y, 2.0 + 5.7), startAngle=0, speedStart=1.5, speedEnd=1.5, speedUpTime=60))
    for i, (x, y, z) in enumerate(FANS):
        parts.append(d_(A + "Fan", type="turntable", position=w(x, y, z), startAngle=40 * i, speedStart=1.5, speedEnd=1.5, speedUpTime=60))
    x, y, z = out_of("NE", 30, 4.6)
    parts.append(d_(A + "Radar", type="turntable", position=w(x, y, z + 9.0 * 0.92), startAngle=0, speedStart=0.9, speedEnd=0.9, speedUpTime=60))
    for i, (x, y, z) in enumerate(((SKYLINE[0][0] - 4, SKYLINE[0][1], 4.2), (SKYLINE[2][0] + 4, SKYLINE[2][1], 1.2))):
        parts.append(d_(A + "Beam", type="turntable", position=w(x, y, z), startAngle=90 * i, speedStart=0.3 - 0.6 * i, speedEnd=0.3 - 0.6 * i, speedUpTime=60))
    parts.append(d_(A + "Drone", type="turntable", position=w(*PAD, 1.0 + 13.0), startAngle=0, speedStart=0.35, speedEnd=0.35, speedUpTime=60, offset=[0, -4.0, 0]))
    for i, (r, z, speed, name) in enumerate(((47, 14.5, 0.16, "FlyerA"), (50, 11, -0.14, "FlyerB"), (45, 17, 0.19, "FlyerC"))):
        parts.append(d_(A + name, type="turntable", position=w(0, 8, z), startAngle=70 * i, speedStart=speed, speedEnd=speed, speedUpTime=60, offset=[0, -r if speed > 0 else r, 0]))
    for i, (r, z, speed) in enumerate(((73, -5.9, 0.1), (84, -6.3, -0.09), (97, -7.8, 0.08))):  # lanes of traffic around the arena, below the roofs and above those of the city
        parts.append(d_(A + "Lane", type="turntable", position=w(0, 8, z), startAngle=100 * i, speedStart=speed, speedEnd=speed, speedUpTime=60, offset=[0, -r if speed > 0 else r, 0]))
    return parts


roofs()
towers()
zone()
clutter()
city()
bridge()
gondola()
helipad()
billboard()
cooler()
frame()
small_decor()
c.save(arena(), moving(), safezone=45, environment={"theme": "night", "time": 0.5, "fog": 0.006, "clouds": 0.8})
