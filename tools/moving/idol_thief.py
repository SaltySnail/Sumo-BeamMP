"""Makes the arena Idol Thief: a jungle temple where a gigantic round boulder rolls after whoever comes for the golden idol.

Run from the repo root: blender -b --factory-startup --python tools/moving/idol_thief.py

                 [ N ]           [ ]  alcoves with a temple gate behind them, radius 41 to 54, floor at 0
           (l)   =====   (l)     (l)  ledges on the diagonals, the other places to dodge the boulder
              /    |    \\        ring track, radius 30.5 to 41.5: the boulder goes round on it, faster and faster
       [ W ]||--x- O -x--||[ E ]  O   court, radius 20, 1.5 m higher, the altar with the idol in the middle, along the diagonal
              \\    |    /        |-  bridges of 8 m wide: north and south are free, a giant axe swings over west and east (x)
           (l)   =====   (l)     pit with spikes everywhere else
                 [ S ]
Five parts that cars touch: the boulder, two axes (swing), two stone serpents that shoot out of the altar towards the pit (punch).
The boulder is two parts with the same motion: a decor ball that really rolls, and a barrel with a skirt of rubble that cars bump
into, because a ball would press them under itself.
"""
import sys
from math import asin, atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bmesh  # noqa: E402
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector, at  # noqa: E402
from looks import X, Y, cloud, noise, rbox, tint  # noqa: E402

A = "IdolThief_"
k = kit.Kit("IdolThief")
rng = np.random.default_rng(1936)
UP = 1.5  # m, the court
COURT, INNER, OUTER = 20.0, 30.5, 41.5  # m, radius of the court and of both edges of the track
BRIDGE, ALCOVE, LEDGE = 4.0, 8.0, 6.0  # m, half their width
GATE, BACK, LEDGE_END = 54.0, 56.6, 49.5  # m from the middle: the front of the gates, the end of an alcove and of a ledge
PIT = -13.0  # m
ROLL_AT, BALL = 36.0, 4.6  # m, where the boulder rolls and its radius
ALTAR, SHAFT_Y, ALTAR_X, ALTAR_Y = 45.0, 1.9, 7.5, 4.6  # degrees, m from its middle line to a serpent, m half its length and width
HEAD_X, STRIKE = 7.2, 10.4  # m, the nose of a serpent at rest, and how far it shoots
AXE_AT, AXE_Z, AXE = 25.4, 11.6, 10.4  # m, where an axe hangs, how high its axle is and how long it is


def d(v):
    return radians(v)


def polar(r, a, z=0.0):
    return (r * cos(d(a)), r * sin(d(a)), z)


# ---------------------------------------------------------------- textures and materials: 7 pictures

def flat(v, steps=28):
    return np.round(np.clip(v, 0, 1) * steps) / steps


def cells(count):
    """Seamless cells: the distance to the edge between the two closest of count points, 0 on the cracks"""
    first, second = np.full((512, 512), 9.0), np.full((512, 512), 9.0)
    wx, wy = X + 0.03 * (cloud(6) - 0.5), Y + 0.03 * (cloud(6) - 0.5)
    for px, py in rng.random((count, 2)):
        q = np.hypot((wx - px + 0.5) % 1 - 0.5, (wy - py + 0.5) % 1 - 0.5)
        second = np.where(q < first, first, np.minimum(second, q))
        first = np.minimum(first, q)
    return second - first


def blocks():
    """Weathered temple blocks with moss in their joints"""
    rgb, h = looks.stone((0.86, 0.76, 0.58), rows=6, columns=4, joint=0.06)
    moss = np.clip((cloud(3) - 0.52) * 5 + 0.5 * (1 - np.clip(h, 0, 1)), 0, 1) * 0.85
    return flat(looks.mix(rgb, tint(0.55 + 0.6 * noise(90), (0.33, 0.42, 0.14)), moss)), h


def rock():
    """Rough stone with cracks and pale veins"""
    crack, vein, rough = np.clip(cells(26) * 34, 0, 1), np.clip(1 - cells(9) * 60, 0, 1), cloud(5)
    value = (0.45 + 0.55 * rough + 0.18 * noise(110)) * (0.4 + 0.6 * crack)
    return flat(looks.mix(tint(value, (1.0, 0.93, 0.83)), (0.95, 0.88, 0.72), vein * 0.75)), crack * 0.6 + rough * 0.6


def glyphs():
    """Four by four slabs, each with a carved sign of its own: rings, a face, a stepped spiral, a sun"""
    i, j = np.floor(X * 4).astype(int), np.floor(Y * 4).astype(int)
    u, v = (X * 4 % 1) * 2 - 1, 1 - (Y * 4 % 1) * 2
    r, box, dia, a = np.hypot(u, v), np.maximum(np.abs(u), np.abs(v)), np.abs(u) + np.abs(v), np.arctan2(v, u)
    signs = [
        (np.abs(r - 0.55) < 0.09) | (r < 0.2),
        (np.hypot(np.abs(u) - 0.32, v - 0.28) < 0.17) | ((np.abs(v + 0.3) < 0.14) & (np.abs(u) < 0.5) & (np.abs((u * 5) % 1 - 0.5) < 0.36)) | ((np.abs(u) < 0.07) & (np.abs(v) < 0.1)),
        ((np.abs(box - 0.6) < 0.08) & ~((u > 0.3) & (np.abs(v + 0.25) < 0.14))) | ((np.abs(box - 0.27) < 0.09) & ~(v > 0.15)),
        (r < 0.26) | ((r > 0.38) & (r < 0.7) & (np.cos(8 * a) > 0.45)),
        (np.abs(dia - 0.72) < 0.1) | (box < 0.16),
        ((np.abs(v - 0.42) < 0.1) | (np.abs(v) < 0.1) | (np.abs(v + 0.42) < 0.1)) & (np.abs(u) < 0.62) & ~(np.abs(u - 0.2 * np.sign(v)) < 0.08)]
    pick = np.array([[0, 2, 1, 4], [3, 5, 0, 2], [1, 4, 3, 5], [2, 0, 5, 1]])[j % 4, i % 4]
    cut = np.choose(pick, signs)
    frame = np.clip((0.95 - box) / 0.06, 0, 1)
    rough = cloud(6)
    h = 0.35 + 0.65 * frame * np.where(cut, 0.35, 1.0)
    moss = np.clip((cloud(3) - 0.56) * 5, 0, 1) * 0.7
    rgb = tint((0.55 + 0.55 * rough) * (0.45 + 0.55 * h), (0.95, 0.85, 0.68))
    return flat(looks.mix(rgb, (0.3, 0.38, 0.14), moss)), h + 0.15 * rough


def water():
    streak = noise(40, 3) * 0.6 + noise(90, 5) * 0.4
    return flat(tint(0.45 + 0.6 * streak, (0.75, 0.95, 1.0)), 20)


rgb, bump = blocks()
BLOCKS, BLOCKS_NM = k.texture("blocks", rgb), k.normal("blocks", flat(bump, 40), 2.5)
rgb, bump = rock()
ROCK, ROCK_NM = k.texture("rock", rgb), k.normal("rock", flat(bump, 40), 3.0)
rgb, bump = glyphs()
GLYPH, GLYPH_NM = k.texture("glyph", rgb), k.normal("glyph", flat(bump, 40), 2.5)
WATER = k.texture("water", water())

stone = k.material("stone", (0.9, 0.86, 0.78), texture=BLOCKS, normal=BLOCKS_NM, rough=0.85)
dark = k.material("dark", (0.5, 0.47, 0.42), texture=BLOCKS, normal=BLOCKS_NM, rough=0.9)
slab = k.material("slab", (1.0, 0.92, 0.75), texture=GLYPH, normal=GLYPH_NM, rough=0.75)
frieze = k.material("frieze", (1.0, 0.72, 0.42), texture=GLYPH, normal=GLYPH_NM, rough=0.7)
track = k.material("track", (0.95, 0.74, 0.5), texture=ROCK, normal=ROCK_NM, rough=0.85)
worn = k.material("worn", (0.52, 0.37, 0.24), texture=ROCK, normal=ROCK_NM, rough=0.7)
rocky = k.material("rocky", (0.62, 0.56, 0.5), texture=ROCK, normal=ROCK_NM, rough=0.9)
granite = k.material("granite", (0.8, 0.72, 0.62), texture=ROCK, normal=ROCK_NM, rough=0.8)
moss = k.material("moss", (0.2, 0.36, 0.08), texture=ROCK, normal=ROCK_NM, rough=0.95)
jungle = k.material("jungle", (0.13, 0.27, 0.07), texture=ROCK, normal=ROCK_NM, rough=0.95)
leaf = k.material("leaf", (0.12, 0.38, 0.07), texture=ROCK, rough=0.7)
leaf_light = k.material("leaflight", (0.33, 0.55, 0.1), texture=ROCK, rough=0.7)
bark = k.material("bark", (0.42, 0.28, 0.17), texture=ROCK, normal=ROCK_NM, rough=0.9)
wood = k.material("wood", (0.34, 0.19, 0.09), rough=0.75)
rope_ = k.material("rope", (0.62, 0.48, 0.26), rough=0.9)
gold = k.material("gold", (1.0, 0.66, 0.12), rough=0.22, metal=0.85, glow=(0.34, 0.19, 0.02))
steel = k.material("steel", (0.6, 0.62, 0.64), rough=0.25, metal=0.8, glow=(0.05, 0.05, 0.055))
bone = k.material("bone", (0.88, 0.82, 0.66), rough=0.6)
black = k.material("black", (0.012, 0.01, 0.009), rough=0.9)
ochre = k.material("ochre", (1.0, 0.55, 0.08), rough=0.5, glow=(0.5, 0.24, 0.03))
jade = k.material("jade", (0.05, 0.75, 0.5), rough=0.3, glow=(0.02, 0.4, 0.26))
paint = k.material("paint", (0.75, 0.08, 0.03), rough=0.6, glow=(0.3, 0.02, 0.005))
omen = k.material("omen", (1.0, 0.1, 0.02), rough=0.5, glow=(1.0, 0.08, 0.01))
ember = k.material("ember", (1.0, 0.25, 0.03), rough=0.5, glow=(1.0, 0.22, 0.02))
flame = k.material("flame", (1.0, 0.7, 0.15), rough=0.5, glow=(1.0, 0.6, 0.12))
fall = k.material("fall", (0.7, 0.92, 1.0), texture=WATER, rough=0.15, glow=(0.09, 0.13, 0.15), scroll=(0, 1, 0.45))
foam = k.material("foam", (0.85, 0.95, 1.0), rough=0.6, glow=(0.12, 0.16, 0.18))
beam = k.material("beam", (1.0, 0.85, 0.45), rough=1.0, glow=(0.5, 0.38, 0.14), opacity=0.1)
red = k.material("red", (0.85, 0.05, 0.03), rough=0.5, glow=(0.12, 0.004, 0.002))
blue = k.material("blue", (0.03, 0.2, 0.8), rough=0.5, glow=(0.0, 0.02, 0.1))


# ---------------------------------------------------------------- shapes

class Net:
    """A floor made of triangles that share their corners, so there is no seam in it that a wheel could feel"""

    def __init__(self):
        self.ids, self.points, self.faces = {}, [], []

    def corner(self, p):
        key = tuple(round(c, 4) for c in p)
        if key not in self.ids:
            self.ids[key] = len(self.points)
            self.points.append(key)
        return self.ids[key]

    def add(self, *corners):
        a, b, c = corners
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
            b, c = c, b
        self.faces.append(tuple(self.corner(p) for p in (a, b, c)))

    def zip(self, one, two, closed=False):
        """The strip between two lines of points that run the same way, whatever number of points each has"""
        if closed:
            one, two = one + one[:1], two + two[:1]
        i = j = 0
        while i < len(one) - 1 or j < len(two) - 1:
            step_one = i < len(one) - 1 and (j == len(two) - 1 or (Vector(one[i + 1]) - Vector(two[j])).length <= (Vector(two[j + 1]) - Vector(one[i])).length)
            if step_one:
                self.add(one[i], one[i + 1], two[j])
                i += 1
            else:
                self.add(one[i], two[j + 1], two[j])
                j += 1

    def solid(self, m, mat, deep, uv=6.0, uvs=None):
        """Closed: with an underside deep m lower and walls along its edges"""
        n, sides = len(self.points), {}
        faces = list(self.faces) + [tuple(n + i for i in f[::-1]) for f in self.faces]
        for f in self.faces:
            for a, b in zip(f, f[1:] + f[:1]):
                sides[a, b] = 1
        faces += [(b, a, n + a, n + b) for a, b in sides if (b, a) not in sides]
        verts = self.points + [(x, y, z - deep) for x, y, z in self.points]
        given = [[uvs(*verts[i]) for i in f] for f in faces] if uvs else None
        m.add(verts, faces, mat, uv=uv, uvs=given)


def sweep(m, line, profile, mats, **kw):
    """Pushes a closed profile (m outwards, m up) along a line of points. Outwards is to the right"""
    line = [Vector(p) for p in line]
    rings = []
    for i, p in enumerate(line):
        ways = [(line[j + 1] - line[j]).to_2d().normalized() for j in (i - 1, i) if 0 <= j < len(line) - 1]
        n = sum((Vector((w.y, -w.x)) for w in ways), Vector((0, 0)))
        n = n / max(0.4, n.dot(Vector((ways[0].y, -ways[0].x)))) if n.length > 1e-6 else n
        rings.append([(p.x + n.x * o, p.y + n.y * o, p.z + z) for o, z in profile])
    m.loft(rings, mats, **kw)


def between(r, a0, a1, step=4.5, z=0.0):
    """Points of an arc without its ends"""
    n = max(1, round((a1 - a0) / step))
    return [polar(r, a0 + (a1 - a0) * i / n, z) for i in range(1, n)]


def turned(points, a):
    c, s = cos(d(a)), sin(d(a))
    return [(x * c - y * s, x * s + y * c, z) for x, y, z in points]


def bumps(count, size):
    """A smooth random function of a place, about -1..1"""
    ways, shifts = rng.normal(size=(count, 3)) / size, rng.random(count) * 2 * pi
    return lambda p: float(np.sin(ways @ np.array(tuple(p)) + shifts).sum()) / sqrt(count) * 0.8


def lump(m, center, size, mat, detail=2, rough=0.12, seed=None, matrix=None, mats=None):
    """A rock or a cloud of leaves: a ball with bumps. mats: a function of the direction that picks a material"""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    f, g = bumps(8, 0.75), bumps(8, 0.28)
    verts = [v.co * (1 + rough * f(v.co) + rough * 0.45 * g(v.co)) for v in bm.verts]
    faces = [tuple(v.index for v in q.verts) for q in bm.faces]
    names = [mats(sum((bm.verts[i].co for i in q), Vector()) / 3) for q in faces] if mats and not bm.verts.ensure_lookup_table() else mat
    bm.free()
    m.add(verts, faces, names, uv=4.0, matrix=(matrix or M()) @ T(center) @ M.Diagonal((*size, 1)))


def skull(m, matrix, s=1.0):
    m.ball((0, 0, 0.5 * s), 0.5 * s, bone, n=10, scale=(1.1, 0.9, 1), matrix=matrix)
    m.box((0.32 * s, 0, 0.12 * s), (0.45 * s, 0.5 * s, 0.4 * s), bone, matrix=matrix)
    for y in (-0.2, 0.2):
        m.ball((0.46 * s, y * s, 0.52 * s), 0.14 * s, black, n=6, matrix=matrix)


def face(m, matrix, s=1.0, depth=0.5):
    """A carved face on a wall: x points out of the wall, z up, about 5 x 5 m at s = 1. Heavy brows, round eyes, bared teeth"""
    q = matrix @ M.Diagonal((s, s, s, 1))
    rbox(m, (0.0, 0, 0), (depth, 5.0, 5.0), stone, r=0.25, matrix=q)
    rbox(m, (0.25, 0, 2.35), (depth, 5.6, 0.9), frieze, r=0.12, matrix=q)
    for y in (-1, 1):
        rbox(m, (0.38, y * 1.25, 1.55), (0.75, 1.9, 0.5), stone, r=0.12, matrix=q @ T((0, 0, 0)) @ T((0, y * 1.25, 1.55)) @ R(d(-14 * y), 4, "X") @ T((0, -y * 1.25, -1.55)))
        looks.revolve(m, [(0.42, 0.2), (0.8, 0.2), (0.8, 0.5), (0.42, 0.5)], stone, n=14, matrix=q @ T((0, y * 1.25, 0.75)) @ R(d(90), 4, "Y"))
        m.ball((0.3, y * 1.25, 0.75), 0.4, ember, n=10, matrix=q)
        rbox(m, (0.3, y * 2.0, -0.7), (0.6, 0.9, 1.6), stone, r=0.2, matrix=q)
        looks.revolve(m, [(0.25, 0.0), (0.75, 0.0), (0.75, 0.45), (0.25, 0.45)], frieze, n=12, matrix=q @ T((0.1, y * 2.95, 0.2)) @ R(d(90), 4, "Y"))
    m.loft([[(0.2, -0.35, 1.6), (0.2, 0.35, 1.6), (0.5, 0.2, 1.6), (0.5, -0.2, 1.6)], [(0.2, -0.75, -0.3), (0.2, 0.75, -0.3), (1.0, 0.45, -0.3), (1.0, -0.45, -0.3)]], stone, matrix=q)
    m.box((0.2, 0, -1.35), (0.3, 3.2, 1.2), black, matrix=q)
    for i in range(6):
        y = -1.25 + 0.5 * i
        for z, high in ((-0.98, 1), (-1.72, -1)):
            m.loft([[(0.3, y - 0.2, z + 0.2 * high), (0.3, y + 0.2, z + 0.2 * high), (0.55, y + 0.2, z + 0.2 * high), (0.55, y - 0.2, z + 0.2 * high)],
                    [(0.36, y - 0.08, z - 0.32 * high), (0.36, y + 0.08, z - 0.32 * high), (0.46, y + 0.08, z - 0.32 * high), (0.46, y - 0.08, z - 0.32 * high)]], bone, matrix=q)


# ---------------------------------------------------------------- the floors: one solid net, and what one sees with the same outlines

XC, XI = sqrt(COURT ** 2 - BRIDGE ** 2), sqrt(INNER ** 2 - BRIDGE ** 2)  # where a bridge begins and ends
XA, XL = sqrt(OUTER ** 2 - ALCOVE ** 2), sqrt(OUTER ** 2 - LEDGE ** 2)
AC, AI, AA, AL = (degrees(asin(w / r)) for w, r in ((BRIDGE, COURT), (BRIDGE, INNER), (ALCOVE, OUTER), (LEDGE, OUTER)))


def across(x, half, z=0.0, count=4):
    """A straight line from right to left, seen from the middle"""
    return [(x, -half + 2 * half * i / count, z) for i in range(count + 1)]


def slope(x):
    """Height of a bridge"""
    return UP * (XI - x) / (XI - XC)


def floors():
    """Per area: its net and the lines along which one can fall off, with the void to the right"""
    out = {name: (Net(), []) for name in ("court", "bridges", "ring", "alcoves", "ledges")}
    rim, inner, outer = [], [], []
    for q in range(4):
        a = 90 * q
        rim += turned(across(XC, BRIDGE, UP), a) + between(COURT, a + AC, a + 90 - AC, z=UP)
        inner += turned(across(XI, BRIDGE), a) + between(INNER, a + AI, a + 90 - AI)
        outer += turned(across(XA, ALCOVE), a) + between(OUTER, a + AA, a + 45 - AL) + turned(across(XL, LEDGE), a + 45) + between(OUTER, a + 45 + AL, a + 90 - AA)
        out["court"][1].append([polar(COURT, a + AC, UP), *between(COURT, a + AC, a + 90 - AC, z=UP), polar(COURT, a + 90 - AC, UP)])
        out["ring"][1].append([polar(INNER, a + 90 - AI), *between(INNER, a + AI, a + 90 - AI)[::-1], polar(INNER, a + AI)])
        out["ring"][1].append([polar(OUTER, a + AA), *between(OUTER, a + AA, a + 45 - AL), polar(OUTER, a + 45 - AL)])
        out["ring"][1].append([polar(OUTER, a + 45 + AL), *between(OUTER, a + 45 + AL, a + 90 - AA), polar(OUTER, a + 90 - AA)])
        net, lines = out["bridges"]
        net.zip(turned(across(XC, BRIDGE, UP), a), turned(across(XI, BRIDGE), a))
        x0, x1 = XC + 0.04, XI - 0.04  # the trims of the court and the ring stick out 4 cm over their edge: this one butts against their side
        lines += [turned([(x0, -BRIDGE, slope(x0)), (x1, -BRIDGE, slope(x1))], a), turned([(x1, BRIDGE, slope(x1)), (x0, BRIDGE, slope(x0))], a)]
        net, lines = out["alcoves"]
        net.zip(turned(across(XA, ALCOVE), a), turned(across(BACK, ALCOVE), a))
        lines.append(turned([(XA, -ALCOVE, 0), (BACK, -ALCOVE, 0), (BACK, ALCOVE, 0), (XA, ALCOVE, 0)], a))
        net, lines = out["ledges"]
        end = [(LEDGE_END - 2.5, -LEDGE, 0), (LEDGE_END, -LEDGE + 2.5, 0), (LEDGE_END, LEDGE - 2.5, 0), (LEDGE_END - 2.5, LEDGE, 0)]
        net.zip(turned(across(XL, LEDGE), a + 45), turned(end, a + 45))
        lines.append(turned([(XL, -LEDGE, 0), *end, (XL, LEDGE, 0)], a + 45))
    middle = [polar(9, 15 * i, UP) for i in range(24)]
    out["court"][0].zip(middle, rim, closed=True)
    for i in range(24):
        out["court"][0].add((0, 0, UP), middle[i], middle[(i + 1) % 24])
    out["ring"][0].zip(inner, outer, closed=True)
    return out


def decal(m, outline, mat, z=0.012, matrix=None, uv=4.0):
    """Paint on a floor: only its upper side. outline counterclockwise, x and y, or with a height of its own"""
    points = [(p[0], p[1], (p[2] if len(p) > 2 else 0) + z) for p in outline]
    m.add([*points, *[(x, y, h - 0.05) for x, y, h in points]], [tuple(range(len(points)))] + [tuple(range(len(points), 2 * len(points)))[::-1]] +
          [(i, len(points) + i, len(points) + (i + 1) % len(points), (i + 1) % len(points)) for i in range(len(points))], mat, matrix=matrix, uv=uv)


def painted_ring(m, r0, r1, mat, z, n=120, polar_uv=None):
    verts = [polar(r, 360 * i / n, z) for r in (r0, r1) for i in range(n)]
    faces = [(i, n + i, n + (i + 1) % n, (i + 1) % n)[::-1] for i in range(n)]  # an open surface: Mesh turns what has no inside over
    uvs = [[(i / n * polar_uv, 0), (i / n * polar_uv, (r1 - r0) / 6), ((i + 1) / n * polar_uv, (r1 - r0) / 6), ((i + 1) / n * polar_uv, 0)][::-1] for i in range(n)] if polar_uv else None
    m.add(verts, faces, mat, uvs=uvs)


def stage():
    v, c, whole = Mesh(), Mesh(), Net()
    looks_of = {"court": (slab, jade, 6.0), "bridges": (stone, ochre, 6.0), "ring": (track, ochre, 7.0), "alcoves": (slab, ochre, 6.0), "ledges": (stone, ochre, 5.0)}
    for name, (net, lines) in floors().items():
        mat, trim, uv = looks_of[name]
        net.solid(v, mat, 0.6, uv=uv, uvs=(lambda x, y, z: (hypot(x, y) / 7.0, round(atan2(y, x) * 36 / 7.0, 5))) if name == "" else None)
        for f in net.faces:
            whole.add(*(net.points[i] for i in f))
        for line in lines:
            sweep(v, line, [(-0.45, 0.012), (0.04, 0.012), (0.04, -0.32), (-0.45, -0.32)], trim)
            sweep(v, line, [(-1.2, -0.3), (0.02, -0.3), (0.02, -0.75), (0.28, -0.85), (0.28, -1.25), (-0.1, -1.45), (-0.5, -2.1), (-1.2, -2.3)], dark)
    whole.solid(c, stone, 2.2)
    print(f"floor: {len(whole.faces)} triangles")
    # the court stands on a tower of steps, the bridges on arches
    v.lathe([(17.5, PIT), (17.5, PIT + 3), (16.6, PIT + 3), (16.6, PIT + 7), (17.4, PIT + 7.3), (17.4, PIT + 8), (18.0, -1.2), (19.4, -0.6), (19.4, UP - 0.7)], dark, n=48)
    for q in range(4):
        turn = R(d(90 * q), 4, "Z")
        arch = [(XC - 2.2, -6.5), (XC - 2.2, slope(XC) - 0.7), (XI + 1.5, -0.7), (XI + 1.5, -6.5), (XI - 0.4, -6.0)]
        arch += [((XC + XI) / 2 + 4.6 * cos(d(180 * i / 8)), -6.0 + 4.3 * sin(d(180 * i / 8))) for i in range(9)] + [(XC + 0.4, -6.0)]
        v.prism(arch, 6.8, stone, matrix=turn, uv=6.0)
        # the alcove rests on a block with a carved band
        rbox(v, (48.6, 0, -4.0), (14.6, 14.2, 5.0), stone, r=0.4, matrix=turn, uv=6.0)
        rbox(v, (48.6, 0, -9.5), (12.6, 12.0, 7.4), dark, r=0.4, matrix=turn, uv=6.0)
        rbox(v, (48.6, 0, -1.9), (15.2, 15.0, 0.9), frieze, r=0.1, matrix=turn, uv=3.6)
        turn = R(d(90 * q + 45), 4, "Z")
        rbox(v, (45.0, 0, -5.0), (6.0, 8.6, 7.0), dark, r=0.4, matrix=turn, uv=6.0)
        rbox(v, (45.0, 0, -11.0), (4.6, 6.6, 6.0), dark, r=0.4, matrix=turn, uv=6.0)
    # the track: worn dark where the boulder rolls, and a painted line on both sides as far as it reaches
    painted_ring(v, 34.0, 38.0, worn, 0.012, polar_uv=34)
    for r in (31.5, 40.3):
        for i in range(60):
            decal(v, looks.sector(r, r + 0.3, 6 * i, 6 * i + 3.4, 3.4), paint)
    # the court: rings of jade around the altar, and where the serpents strike
    for r0, r1, mat in ((9.4, 9.8, jade), (18.2, 18.5, ochre)):
        for i in range(36):
            decal(v, looks.sector(r0, r1, 10 * i, 10 * i + 8.6, 4.3), mat, z=UP + 0.012)
    for q in range(2):
        turn = T((0, 0, UP)) @ R(d(ALTAR + 180 * q), 4, "Z") @ T((0, SHAFT_Y, 0))
        for i in range(5):  # chevrons towards the pit
            x = ALTAR_X + 0.6 + 1.9 * i
            decal(v, [(x, -1.35), (x + 0.8, -1.35), (x + 1.7, 0), (x + 0.8, 1.35), (x, 1.35), (x + 0.9, 0)], paint, z=0.022, matrix=turn)
        for y in (-1.6, 1.6):
            decal(v, [(ALTAR_X + 0.2, y - 0.09), (HEAD_X + STRIKE, y - 0.09), (HEAD_X + STRIKE, y + 0.09), (ALTAR_X + 0.2, y + 0.09)], paint, z=0.022, matrix=turn)
    # where the axes swing: a scratched red strip across the bridge
    for q in (0, 2):
        for i in range(8):
            y0 = -3.55 + 0.89 * i
            x0, x1 = AXE_AT - 0.55, AXE_AT + 0.55
            decal(v, [(x0, y0, slope(x0)), (x1, y0, slope(x1)), (x1, y0 + 0.55, slope(x1)), (x0, y0 + 0.55, slope(x0))], paint, z=0.015, matrix=R(d(90 * q), 4, "Z"))
    k.static(A + "Temple", v, c)


# ---------------------------------------------------------------- the altar and the idol

def altar():
    """Local: x along the serpents, z = 0 is the court. Two shafts beside each other, one open to each end"""
    v, c = Mesh(), Mesh()
    lx, ly, top = ALTAR_X, ALTAR_Y, 3.7
    blocks = [((0, 0, top / 2), (2 * lx, 0.6, top)), ((0, 0, 3.4), (2 * lx, 2 * ly, 0.7))]
    for s in (-1, 1):
        blocks += [((0, s * (3.5 + ly) / 2, top / 2 - 0.2), (2 * lx, ly - 3.5, top - 0.3)), ((-s * (lx - 0.25), s * 1.9, 1.6), (0.5, 3.4, 3.4))]
    for center, size in blocks:
        c.box(center, size, stone)
        v.box(center, size, stone, uv=6.0)
    for s in (-1, 1):  # carved bands, and a frame around every mouth
        v.box((0, s * (ly + 0.02), 1.9), (2 * lx - 1.6, 0.12, 1.5), frieze, uv=6.0)
        rbox(v, (0, s * (ly - 0.05), 0.25), (2 * lx + 0.3, 0.5, 0.6), dark, r=0.08)
        q = R(0 if s > 0 else pi, 4, "Z") @ T((lx, SHAFT_Y, 0))
        for y in (-1.78, 1.78):
            rbox(v, (0.02, y, 1.55), (0.3, 0.34, 3.1), gold, r=0.06, matrix=q)
        rbox(v, (0.02, 0, 3.32), (0.36, 4.1, 0.5), gold, r=0.08, matrix=q)
        v.box((-1.4, 0, 0.012), (2.9, 3.18, 0.02), black, matrix=q)
        for y in (-1.2, -0.4, 0.4, 1.2):  # stone teeth above the mouth
            v.loft([[(-0.1, y - 0.28, 3.12), (0.14, y - 0.28, 3.12), (0.14, y + 0.28, 3.12), (-0.1, y + 0.28, 3.12)],
                    [(0.0, y - 0.05, 2.86), (0.06, y - 0.05, 2.86), (0.06, y + 0.05, 2.86), (0.0, y + 0.05, 2.86)]], bone, matrix=q)
    rbox(v, (0, 0, 3.98), (2 * lx + 0.4, 2 * ly + 0.4, 0.5), dark, r=0.1, uv=6.0)
    v.box((0, 0, 3.98), (2 * lx - 0.6, 2 * ly + 0.46, 0.3), frieze, uv=2.8)  # low, so drivers see the idol over it
    rbox(v, (0, 0, 4.45), (8.0, 5.6, 0.5), dark, r=0.1, uv=6.0)
    v.lathe([(2.5, 4.6), (2.5, 4.85), (1.9, 5.05), (1.75, 5.85), (2.1, 6.1), (2.1, 6.45)], [stone, stone, slab, stone, gold, stone, gold], n=24, uv=3.0)
    c.box((0, 0, 4.45), (8, 5.6, 1.4), stone)
    for x in (-6.2, 6.2):  # fire bowls on the corners
        for y in (-3.5, 3.5):
            v.lathe([(0.35, 4.2), (0.28, 5.0), (0.75, 5.5), (0.8, 5.7)], gold, n=12, matrix=T((x, y, 0)))
            v.lathe([(0.55, 5.6), (0.4, 6.1), (0.02, 6.9)], [ember, flame, ember, flame], n=8, matrix=T((x, y, 0)))
    for x, y, s in ((-3.6, 2.2, 1.0), (3.5, -2.1, 1.1), (3.2, 2.0, 0.8), (-3.4, -1.9, 0.9)):
        skull(v, T((x, y, 4.7)) @ R(atan2(y, x), 4, "Z"), s)
    k.static(A + "Altar", v, c)


def idol():
    """The golden idol: a squat toad king with a sun behind his head, the same from both sides. 5 m high, sits at z = 0"""
    v = Mesh()
    v.lathe([(1.75, 0.0), (1.75, 0.3), (1.45, 0.45)], gold, n=24)
    looks.cushion(v, (0, 0, 1.45), (2.5, 2.2, 2.3), gold, round_=2.6, n=20, rings=10)  # the belly
    looks.cushion(v, (0, 0, 3.2), (2.3, 1.9, 1.7), gold, round_=3, n=20, rings=10)  # the head
    v.lathe([(2.05, -0.1), (2.05, 0.1)], gold, n=32, matrix=T((0, 0, 3.4)) @ R(pi / 2, 4, "X"))  # the sun
    for i in range(16):
        a = 2 * pi * i / 16
        if sin(a) > -0.75:
            v.lathe([(0.3, 0.0), (0.02, 0.75 if i % 2 else 0.5)], gold, n=6, matrix=T((0, 0, 3.4)) @ R(-a + pi / 2, 4, "Y") @ T((0, 0, 1.95)))
    for s in (-1, 1):
        q = R(0 if s < 0 else pi, 4, "Z")  # this side looks to -y
        for x in (-1, 1):
            looks.revolve(v, [(0.16, 0.0), (0.4, 0.0), (0.4, 0.22), (0.16, 0.22)], gold, n=14, matrix=q @ T((x * 0.55, -0.78, 3.45)) @ R(pi / 2, 4, "X"))
            v.ball((x * 0.55, -0.86, 3.45), 0.2, jade, n=10, matrix=q)
            v.tube([(x * 1.15, -0.3, 2.2), (x * 1.6, -0.8, 1.6), (x * 1.0, -1.35, 1.35), (x * 0.45, -1.35, 1.5)], [0.34, 0.33, 0.28, 0.2], gold, n=10, matrix=q)  # an arm
            v.tube([(x * 0.8, -0.4, 0.75), (x * 1.55, -1.0, 1.05), (x * 1.3, -1.4, 0.45), (x * 1.3, -1.6, 0.38)], [0.5, 0.42, 0.33, 0.25], gold, n=10, matrix=q)  # a leg
            v.lathe([(0.42, 0.0), (0.42, 0.3), (0.2, 0.4)], gold, n=14, matrix=q @ T((x * 1.25, -0.05, 2.85)) @ R(pi / 2, 4, "X"))  # an ear
        rbox(v, (0, -0.98, 2.72), (1.35, 0.22, 0.34), black, r=0.08, matrix=q)
        for i in range(5):
            v.box((-0.48 + 0.24 * i, -1.08, 2.76), (0.17, 0.1, 0.22), gold, matrix=q)
        v.loft([[(-0.2, -0.8, 3.75), (0.2, -0.8, 3.75), (0.1, -0.98, 3.75), (-0.1, -0.98, 3.75)][::-1], [(-0.36, -0.8, 3.05), (0.36, -0.8, 3.05), (0.2, -1.25, 3.05), (-0.2, -1.25, 3.05)][::-1]], gold, matrix=q)
        rbox(v, (0, -0.85, 3.95), (1.9, 0.35, 0.3), gold, r=0.08, matrix=q)
        v.lathe([(0.42, 0.0), (0.3, 0.12)], jade, n=6, matrix=q @ T((0, -1.12, 1.95)) @ R(pi / 2, 4, "X"))
    k.static(A + "Idol", v)
    v = Mesh()
    v.lathe([(2.6, 0.0), (6.5, 40.0)], beam, n=24)
    k.static(A + "Beam", v)


# ---------------------------------------------------------------- gates, arches, pillars

def gate():
    """Behind an alcove, x = 0 is its front. A stepped facade with a dark door, a carved face and two torches"""
    v, c = Mesh(), Mesh()
    c.box((1.3, 0, 4.2), (2.6, 16, 9.0), stone)
    rbox(v, (1.4, 0, 3.2), (2.4, 15.9, 7.4), stone, r=0.15, uv=6.0)
    for y in (-6.7, 6.7, -3.5, 3.5):
        rbox(v, (0.6, y, 3.2), (1.2, 1.5, 7.3), stone, r=0.12, uv=6.0)
        v.box((0.02, y, 3.3), (0.1, 1.1, 5.4), frieze, uv=4.4)
        rbox(v, (0.44, y, 0.35), (1.12, 1.8, 0.9), dark, r=0.1)
    rbox(v, (1.2, 0, 7.4), (2.8, 16.6, 0.9), dark, r=0.12, uv=6.0)
    v.box((0.9, 0, 8.35), (2.4, 15.2, 1.2), frieze, uv=4.8)
    rbox(v, (1.2, 0, 9.3), (2.8, 16.2, 0.8), dark, r=0.12, uv=6.0)
    for i, w in enumerate((11.5, 8.6)):
        rbox(v, (1.6, 0, 10.3 + 1.3 * i), (2.0, w, 1.4), stone, r=0.12, uv=6.0)
    v.box((0.25, 0, 2.0), (0.2, 4.6, 4.0), black)  # the door, stones glow in its dark
    for s in (-1, 1):
        v.loft([[(0.0, s * 2.7, 0.0), (0.0, s * 1.8, 0.0), (0.7, s * 1.8, 0.0), (0.7, s * 2.7, 0.0)], [(0.0, s * 2.7, 4.2), (0.0, s * 1.35, 4.2), (0.7, s * 1.35, 4.2), (0.7, s * 2.7, 4.2)]], dark)
        v.ball((0.16, s * 0.5, 2.5), 0.16, ember, n=8)
        q = T((-0.65, s * 5.1, 3.4))  # a torch on a bracket
        v.tube([(0.9, 0, -0.5), (0.1, 0, -0.4), (0, 0, 0.1)], 0.13, gold, n=6, matrix=q)
        v.lathe([(0.16, 0.0), (0.42, 0.5), (0.46, 0.7)], gold, n=10, matrix=q)
        v.lathe([(0.34, 0.66), (0.36, 0.78)], ember, n=10, matrix=q)
        for i in range(3):  # moss and hanging plants on the ledge
            lump(v, (0.4, s * (3.2 + 2.0 * i), 9.75), (0.9, 1.2, 0.4), moss, detail=1, rough=0.2)
            v.tube([(-0.15, s * (2.6 + 2.0 * i), 9.7), (-0.4, s * (2.7 + 2.0 * i), 8.9), (-0.35, s * (2.7 + 2.0 * i), 8.0 - 0.5 * (i % 2))], [0.12, 0.1, 0.03], leaf, n=5)
    rbox(v, (0.5, 0, 4.5), (1.2, 5.6, 0.6), dark, r=0.1)
    face(v, T((0.0, 0, 6.6)) @ R(pi, 4, "Z"), 0.75)
    k.static(A + "Gate", v, c)


def column(v, c, x, y, r, low, high, mat=stone, top=None):
    """top: where its collision ends, when that lies inside something above it (a cap right under a beam is a step for joins.py)"""
    v.lathe([(r * 1.35, low), (r * 1.35, low + 1.2), (r, low + 1.6), (r * 0.94, high - 1.2), (r * 1.25, high - 0.7), (r * 1.25, high)], mat, n=14, matrix=T((x, y, 0)), uv=5.0)
    for z in [z for z in (0.5, 3.4) if z + 0.5 < high - 0.3]:
        looks.revolve(v, [(r * 0.8, z), (r * 1.07, z), (r * 1.07, z + 0.5), (r * 0.8, z + 0.5)], frieze, n=14, matrix=T((x, y, 0)), polar=(2, 1.0))
    c.lathe([(r, low), (r, top or high)], stone, n=8, matrix=T((x, y, 0)))


def axe_gate():
    """The gallows an axe hangs from, local x along the bridge. Its posts stand in the pit, 3 m beside the bridge"""
    v, c = Mesh(), Mesh()
    x = AXE_AT - 2.1
    for s in (-1, 1):
        column(v, c, x, s * 7.9, 0.85, PIT, 10.8, top=12.0)
        lump(v, (x, s * 8.4, 12.9), (1.3, 1.5, 0.5), moss, detail=1, rough=0.2)
        v.tube([(x - 0.9, s * 6.4, 12.6), (x - 1.05, s * 6.3, 11.0), (x - 1.0, s * 6.35, 8.6)], [0.14, 0.11, 0.03], leaf, n=5)
    rbox(v, (x, 0, 11.7), (1.7, 19.0, 1.9), stone, r=0.18, uv=6.0)
    c.box((x, 0, 11.7), (1.7, 19.0, 1.9), stone)
    v.box((x, 0, 11.7), (1.8, 16.0, 1.0), frieze, uv=4.0)
    rbox(v, (x, 0, 12.9), (2.1, 19.6, 0.5), dark, r=0.1, uv=6.0)
    face(v, T((x - 0.9, 0, 12.4)) @ R(pi, 4, "Z"), 0.75)
    face(v, T((x + 0.75, 0, 13.9)), 0.62)
    looks.revolve(v, [(0.4, 0.0), (1.0, 0.0), (0.75, 0.55), (0.4, 0.55)], gold, n=18, matrix=T((x + 0.85, 0, AXE_Z)) @ R(pi / 2, 4, "Y"))  # the socket of the axle
    k.static(A + "AxeGate", v, c)


def axe():
    """Hangs from the origin, its axle is the x axis. Swings along y"""
    v, c = Mesh(), Mesh()
    along = R(pi / 2, 4, "Y")
    v.lathe([(0.32, -1.1), (0.32, 0.75)], steel, n=14, matrix=along)
    v.lathe([(0.62, -0.42), (0.62, 0.42)], gold, n=18, matrix=along)
    v.tube([(0, 0, 0), (0, 0, -8.2)], [0.27, 0.27], wood, n=10)
    for z in (-1.4, -3.4, -5.4):  # rope around the handle
        for i in range(5):
            looks.revolve(v, [(0.2, z - 0.17 * i), (0.35, z - 0.17 * i), (0.35, z - 0.17 * i - 0.13), (0.2, z - 0.17 * i - 0.13)], rope_, n=10)
    a = [d(-38 + 76 * i / 14) for i in range(15)]
    outline = [(3.2 * sin(q), 3.2 - AXE - 3.2 * cos(q)) for q in a] + [(1.35, -8.75), (0.55, -8.1), (0.5, -7.5), (-0.5, -7.5), (-0.55, -8.1), (-1.35, -8.75)]
    mid = (0.0, -8.9)

    def ring(x, s):
        return [(x, mid[0] + (y - mid[0]) * s, mid[1] + (z - mid[1]) * s) for y, z in outline]
    v.loft([ring(-0.3, 0.72), ring(-0.27, 0.82), ring(0, 1.0), ring(0.27, 0.82), ring(0.3, 0.72)], steel)
    for s in (-1, 1):
        looks.plate(v, looks.circle(0.62, 16), 0.09, 0.1, gold, matrix=T((s * 0.27, 0, -8.95)) @ R(pi / 2 * s, 4, "Y"))
        looks.plate(v, looks.star(0.45, 0.2, 8), 0.13, 0.1, paint, matrix=T((s * 0.27, 0, -8.95)) @ R(pi / 2 * s, 4, "Y"))
        for z in (-7.4, -7.0):
            looks.revolve(v, [(0.2, z), (0.42, z), (0.42, z + 0.2), (0.2, z + 0.2)], gold, n=12)
    outline = [(3.2 * sin(d(q)), 3.2 - AXE - 3.2 * cos(d(q))) for q in (-38, -19, 0, 19, 38)] + [(1.35, -8.75), (0.5, -7.5), (-0.5, -7.5), (-1.35, -8.75)]
    c.loft([[(x, y, z) for y, z in outline] for x in (-0.27, 0.27)], steel)
    c.loft([[(-0.27, -0.27, z), (0.27, -0.27, z), (0.27, 0.27, z), (-0.27, 0.27, z)] for z in (-7.6, -5.2, -2.8, -0.4)], wood)
    k.prop("sumo_film_idol_axe", "Idol Thief swinging axe", v, c, ground="metal", friction=0.4)


def serpent():
    """A stone serpent, its nose at the origin and pointing to +x. The neck is long enough to stay in the altar"""
    v, c = Mesh(), Mesh()
    tail = -HEAD_X - 6.3

    def section(x, w, z0, z1, r=0.3):
        return [(x, y, z) for y, z in ((-w + r, z0), (w - r, z0), (w, z0 + r), (w, z1 - r), (w - r, z1), (-w + r, z1), (-w, z1 - r), (-w, z0 + r))]
    v.loft([section(-3.5, 1.0, -0.2, 1.05), section(-3.1, 1.28, -0.2, 1.22), section(-1.7, 1.25, -0.15, 1.18), section(-0.5, 0.95, -0.05, 0.75), section(0.0, 0.7, 0.05, 0.5, 0.15)], granite, uv=3.0)
    v.loft([section(-3.4, 1.05, -1.2, -0.35), section(-1.8, 1.12, -1.2, -0.55), section(-0.4, 0.85, -1.18, -0.75, 0.15), section(-0.08, 0.6, -1.05, -0.8, 0.1)], granite, uv=3.0)
    v.box((-2.1, 0, -0.4), (2.4, 1.9, 0.7), black)
    v.tube([(-2.6, 0, -0.45), (-1.0, 0, -0.55), (-0.25, 0, -0.35)], [0.3, 0.28, 0.12], red, n=8)
    for s in (-1, 1):
        for i, (x, y, long) in enumerate(((-0.25, 0.5, 0.75), (-0.75, 0.86, 0.45), (-1.2, 0.98, 0.45), (-1.65, 1.02, 0.4))):  # teeth
            v.lathe([(0.14, 0.0), (0.02, -long)], bone, n=6, matrix=T((x, s * y, 0.02)))
            v.lathe([(0.12, 0.0), (0.02, long * 0.7)], bone, n=6, matrix=T((x - 0.25, s * y * 0.94, -0.72)))
        looks.revolve(v, [(0.2, 0), (0.42, 0), (0.42, 0.16), (0.2, 0.16)], gold, n=14, matrix=T((-1.75, s * 1.14, 0.55)) @ R(d(-90 * s), 4, "X"))
        v.ball((-1.75, s * 1.16, 0.55), 0.24, ember, n=10)
        rbox(v, (-1.75, s * 1.0, 1.12), (1.3, 0.55, 0.3), frieze, r=0.08)
        v.ball((-0.3, s * 0.38, 0.55), 0.13, black, n=6)
    for i in range(7):  # the feathers of its collar
        a = d(-20 + 220 * i / 6)
        v.loft([[(-3.3, 0.8 * cos(a) - 0.25 * sin(a), 0.7 * sin(a) + 0.25 * cos(a)), (-3.3, 0.8 * cos(a) + 0.25 * sin(a), 0.7 * sin(a) - 0.25 * cos(a)), (-3.6, 0.8 * cos(a), 0.7 * sin(a))],
                [(-3.7, 1.28 * cos(a) - 0.1 * sin(a), 1.2 * sin(a) + 0.1 * cos(a)), (-3.7, 1.28 * cos(a) + 0.1 * sin(a), 1.2 * sin(a) - 0.1 * cos(a)), (-3.8, 1.26 * cos(a), 1.18 * sin(a))]], (jade, gold)[i % 2])
    count = 8
    for i in range(count):  # the neck: drums of stone with gold between them
        x1 = -3.4 + (tail + 3.4) * i / count
        x0 = -3.4 + (tail + 3.4) * (i + 1) / count
        v.loft([section(x0 + 0.02, 0.92, -1.0, 0.9), section(x0 + 0.2, 1.02, -1.1, 1.0), section(x1 - 0.2, 1.02, -1.1, 1.0), section(x1 - 0.02, 0.92, -1.0, 0.9)], slab if i % 2 else granite, uv=3.0)
        v.loft([section(x0 - 0.06, 0.96, -1.04, 0.94), section(x0 + 0.06, 0.96, -1.04, 0.94)], gold)

    def ring(x, w, z0, z1):
        return [(x, -w, z0), (x, w, z0), (x, w, z1), (x, -w, z1)]
    c.loft([ring(-3.4, 1.2, -1.18, 1.15), ring(-1.7, 1.2, -1.18, 1.15), ring(0, 0.75, -1.12, 0.5)], granite)
    c.loft([ring(tail + (-3.45 - tail) * i / 4, 1.0, -1.08, 0.98) for i in range(5)], granite)
    k.prop("sumo_film_idol_serpent", "Idol Thief stone serpent", v, c, ground="metal", friction=0.4)


# ---------------------------------------------------------------- the boulder

def on_ball(way, r):
    return Vector(way).normalized() * r


def boulder():
    v, far = Mesh(), Mesh()
    lump(v, (0, 0, 0), (BALL,) * 3, granite, detail=4, rough=0.02)
    for i in range(22):  # moss and darker rock, balls that just come through the skin: round patches, so one sees it roll
        size = rng.uniform(1.2, 2.4)
        lump(v, on_ball(rng.normal(size=3), BALL + 0.1 - size), (size,) * 3, (moss, worn, moss, rocky)[i % 4], detail=2, rough=0.03)
    for i in range(26):  # stones that stick out of it
        lump(v, on_ball(rng.normal(size=3), BALL * 0.99), rng.uniform(0.35, 0.75, 3), rocky if i % 2 else granite, detail=1, rough=0.12)
    far.ball((0, 0, 0), BALL, granite, n=20)
    k.decor(A + "Boulder", v, far=far)
    v = Mesh()  # the warning: glowing chevrons on the track 6 to 19 m ahead of the boulder, a turntable with its motion, so they come before it
    for i, t in enumerate((10, 15, 20, 25, 30)):
        mat = omen if i < 3 else ember
        for quad in (((33.5, t), (36.0, t + 2.2), (36.0, t + 3.3), (33.5, t + 1.1)), ((36.0, t + 2.2), (38.5, t), (38.5, t + 1.1), (36.0, t + 3.3))):
            decal(v, [polar(r, a)[:2] for r, a in quad], mat, z=0.035)
    k.decor(A + "Omen", v)

    v, c = Mesh(), Mesh()  # what one bumps into: a barrel, and around its foot the rubble that the boulder pushes along
    lift = 0.35 - 0.3
    base = T((ROLL_AT, 0, 0))

    def ball(z):
        return sqrt(max(0.1, (BALL - 0.06) ** 2 - (z - BALL - lift) ** 2))
    c.lathe([(0.4, -0.5), (2.7, -0.4), (3.05, 0.2), (3.3, 1.5), (ball(3.0), 3.0), (ball(4.7), 4.7), (ball(6.4), 6.4), (ball(8.0), 8.0), (ball(8.9), 8.9)], granite, n=16, matrix=base)
    v.lathe([(3.0, 0.06), (3.05, 0.5), (2.9, 1.0), (2.4, 1.15)], worn, n=30, matrix=base, uv=4.0,
            wave=lambda ring, a, r, z: (r + 0.12 * sin(5 * a) + 0.08 * sin(11 * a + 2), z * (1 + 0.15 * sin(7 * a + 1))))
    for i in range(34):
        a, high = 2 * pi * i / 34, rng.uniform(0.25, 1.25)
        size = rng.uniform(0.32, 0.6)
        lump(v, (3.28 * cos(a) - 0.25 * size * cos(a), 3.28 * sin(a) - 0.25 * size * sin(a), max(high, size * 0.75 + 0.08)), (size, size * 0.9, size * 0.75), (rocky, granite, worn)[i % 3], detail=1, rough=0.15, matrix=base)
    k.prop("sumo_film_idol_boulder", "Idol Thief boulder", v, c, ground="metal", friction=0.4)


# ---------------------------------------------------------------- around it

def track_arch():
    """An overgrown arch over the track, local x points outwards. Its feet stand in the pit, 3 m from every floor"""
    v, c = Mesh(), Mesh()
    x0, x1 = 26.3, 45.9
    for x in (x0, x1):
        column(v, c, x, 0, 1.0, PIT, 6.0)
    middle, half, count = (x0 + x1) / 2, (x1 - x0) / 2, 13
    for i in range(count):
        a, b = pi * i / count + 0.012, pi * (i + 1) / count - 0.012
        r0, r1 = half - 0.95, half + (1.15 if i != count // 2 else 1.7)
        ring = [(middle + r * cos(q), 6.0 + r * sin(q) * 0.92) for r, q in ((r0, a), (r1, a), (r1, b), (r0, b))]
        v.prism(ring, 2.2 if i % 2 else 2.4, stone if i % 2 else dark, uv=5.0)
    face(v, T((middle, -1.1, 15.2)) @ R(-pi / 2, 4, "Z"), 0.62)
    face(v, T((middle, 1.1, 15.2)) @ R(pi / 2, 4, "Z"), 0.62)
    for i in range(7):
        a = pi * (i + 0.7) / 8
        lump(v, (middle + (half + 1.1) * cos(a), 0.3 * (-1) ** i, 6.0 + (half + 1.0) * sin(a) * 0.92), (1.5, 1.3, 0.6), leaf if i % 2 else moss, detail=1, rough=0.25)
    k.static(A + "TrackArch", v, c)
    v = Mesh()  # a liana with leaves that swings on it
    v.tube([(0, 0, 0), (0.1, 0.1, -2), (-0.05, 0, -4), (0, 0, -6)], [0.12, 0.1, 0.09, 0.04], bark, n=5)
    for i in range(12):
        a = i * 2.4
        leaf_shape(v, (0, 0, -0.5 - 0.46 * i), a, 0.9, 0.45, -35, leaf if i % 3 else leaf_light)
    k.decor(A + "Liana", v)


def leaf_shape(m, foot, a, long, wide, up, mat, fold=0.12, matrix=None, parts=1):
    """One leaf: a closed, thin, pointed shape. up: degrees it points up. parts: more for one that bends down"""
    q = (matrix or M()) @ T(foot) @ R(a, 4, "Z")
    rings, x, z, tilt = [], 0.0, 0.0, up
    for i in range(parts + 2):
        t = i / (parts + 1)
        w = max(0.02, wide / 2 * sin(pi * min(1, 0.12 + 0.88 * t)))
        rings.append([(x, -w, z - fold * w * 2), (x, 0, z - 0.03), (x, w, z - fold * w * 2), (x, 0, z + 0.03)])
        x, z = x + long / (parts + 1) * cos(d(tilt)), z + long / (parts + 1) * sin(d(tilt))
        tilt -= 95 / (parts + 1) if parts > 1 else 0
    m.loft(rings, mat, matrix=q)


def plants():
    v, far = Mesh(), Mesh()  # a jungle giant with buttress roots, 24 m
    v.lathe([(2.6, -3), (1.5, 0.5), (0.95, 3), (0.8, 10), (0.7, 15), (0.4, 18)], bark, n=15, wave=lambda i, a, r, z: (r * (1 + (0.5 if i < 2 else 0.12) * cos(5 * a)), z), uv=3.0)
    for i in range(5):
        a = 2 * pi * i / 5 + 0.4
        v.tube([(0, 0, 13 + i * 0.6), (2.6 * cos(a), 2.6 * sin(a), 16 + i * 0.5), (5.0 * cos(a), 5.0 * sin(a), 17.5 + i * 0.4)], [0.4, 0.28, 0.12], bark, n=5)
    crowns = [((0, 0, 21), (5.0, 5.0, 2.8), leaf)] + [((5.0 * cos(a), 5.0 * sin(a), 17.8 + (i % 3)), (3.6, 3.4, 1.9), leaf_light if i % 3 == 0 else leaf) for i in range(6) for a in [2 * pi * i / 6 + 0.4]]
    for center, size, mat in crowns:
        lump(v, center, size, mat, detail=2, rough=0.2)
        far.ball(center, 1.0, mat, n=6, scale=size)
    far.tube([(0, 0, -3), (0, 0, 18)], 1.0, bark, n=5)
    for i in range(6):
        a = i * 1.05
        v.tube([(4.6 * cos(a), 4.6 * sin(a), 17.5), (4.7 * cos(a), 4.7 * sin(a), 11 - i % 3)], [0.09, 0.03], leaf, n=4)
    k.static(A + "Giant", v, far=far)
    v, far = Mesh(), Mesh()  # a palm, 13 m
    line = [(0, 0, -2), (0.2, 0, 3), (0.9, 0, 7.5), (2.1, 0, 12)]
    v.tube(line, [0.55, 0.4, 0.33, 0.28], bark, n=8)
    far.tube(line, 0.4, bark, n=4)
    for i in range(12):
        leaf_shape(v, (2.1, 0, 12), 2 * pi * i / 12 + 0.1, 6.0, 1.7, 48 if i % 2 else 22, leaf_light if i % 3 == 0 else leaf, fold=0.35, parts=4)
        leaf_shape(far, (2.1, 0, 12), 2 * pi * i / 12 + 0.1, 5.0, 1.7, 5, leaf, fold=0.3)
    for i in range(3):
        v.ball((2.1 + 0.4 * cos(i * 2.1), 0.4 * sin(i * 2.1), 11.6), 0.26, wood, n=8)
    k.static(A + "Palm", v, far=far)
    v = Mesh()  # big leaves close to the ground
    for i in range(11):
        leaf_shape(v, (0, 0, 0), i * 2.4, 2.6 + (i % 3) * 0.7, 1.2, 70 - 4 * i, leaf_light if i % 4 == 0 else leaf, fold=0.3, parts=3)
    k.static(A + "Fern", v)


def totem():
    """A pillar of stacked faces that stands in the pit beside the track, it looks to -x"""
    v, c = Mesh(), Mesh()
    column(v, c, 0, 0, 1.5, PIT, 1.0, dark)
    for i in range(3):
        rbox(v, (0, 0, 2.4 + 3.4 * i), (3.0, 3.0, 3.0), stone, r=0.2, uv=5.0)
        face(v, T((-1.35, 0, 2.4 + 3.4 * i)) @ R(pi, 4, "Z"), 0.6)
        rbox(v, (0, 0, 4.1 + 3.4 * i), (3.5, 3.5, 0.5), frieze, r=0.08, uv=3.0)
    for s in (-1, 1):  # wings
        for i in range(4):
            v.loft([[(0.2, s * 1.4, 9.2 + 0.7 * i), (0.6, s * 1.4, 9.2 + 0.7 * i), (0.6, s * 1.4, 9.8 + 0.7 * i), (0.2, s * 1.4, 9.8 + 0.7 * i)],
                    [(0.3, s * (4.4 - 0.5 * i), 10.6 + 0.9 * i), (0.5, s * (4.4 - 0.5 * i), 10.6 + 0.9 * i), (0.5, s * (4.4 - 0.5 * i), 10.9 + 0.9 * i), (0.3, s * (4.4 - 0.5 * i), 10.9 + 0.9 * i)]], (frieze, stone)[i % 2])
    lump(v, (0.3, 0, 11.5), (1.6, 1.6, 0.5), moss, detail=1, rough=0.2)
    c.box((0, 0, 6), (3.0, 3.0, 10.6), stone)
    k.static(A + "Totem", v, c)


def spikes():
    v = Mesh()
    for i in range(7):
        a = 2 * pi * i / 7 + rng.uniform(-0.3, 0.3)
        x, y = (1.9 * cos(a), 1.9 * sin(a)) if i else (0, 0)
        high = rng.uniform(4.6, 6.6)
        lean = R(rng.uniform(-0.12, 0.12), 4, "X") @ R(rng.uniform(-0.12, 0.12), 4, "Y")
        v.lathe([(0.42, -0.5), (0.36, high - 1.7), (0.03, high)], [wood, bone, wood, bone], n=6, matrix=T((x, y, 0)) @ lean)
        if i == 3:
            skull(v, T((x, y, high - 1.6)) @ lean @ R(i, 4, "Z"), 1.1)
    k.static(A + "Spikes", v)


def pier():
    v, c = Mesh(), Mesh()
    rbox(v, (0, 0, (PIT - 0.8) / 2), (5.6, 4.2, -PIT - 0.8), dark, r=0.3, uv=6.0)
    rbox(v, (0, 0, -1.6), (7.4, 5.6, 1.4), stone, r=0.3, uv=6.0)
    c.box((0, 0, (PIT - 0.8) / 2), (5.6, 4.2, -PIT - 0.8), stone)
    k.static(A + "Pier", v, c)


CLIFF = 62.0  # m, where the jungle around the pit begins


def cliff_high(a):
    """Height of the edge of the jungle at an angle (degrees): the same in every twelfth, and mirrored in it, see crater()"""
    return 3.6 + 1.1 * cos(d(12 * a)) + 0.5 * cos(d(24 * a))


def crater():
    """A twelfth of the pit and the cliffs around it, with jungle on top, around local +x. Twelve of them make the whole: each one only as big
    as it is, so the vote picture (which frames the boxes around the models) comes closer. Its edges are mirrored, so the copies fit"""
    v, n = Mesh(), 5
    f = bumps(8, 6.0)
    profile = [(0.02, PIT - 0.2), (40, PIT), (59.5, PIT + 0.5), (61.2, PIT + 5), (60.8, -3.0), (CLIFF, 1.0), (CLIFF + 0.8, 0.0), (CLIFF + 3.5, 0.0), (CLIFF + 6, 0.0), (CLIFF + 7.5, 0.0), (CLIFF + 9, -6.0), (CLIFF + 2, -17.0), (0.02, -19.0)]
    verts, faces, mats = [], [], []
    for j, (r, z) in enumerate(profile):
        for i in range(n + 1):
            a = -15 + 30 * i / n
            x, y = r * cos(d(a)), abs(r * sin(d(a)))
            q = r + (1.1 * f((x, y, z)) if 1 < j < 9 else 0)
            h = z + (0.25 * f((y, z, x)) if j < 5 else 0)
            if 5 <= j <= 9:
                h = cliff_high(a) + (-0.8, 0.3, 1.2, 2.2, 2.4)[j - 5] + (1.6 * f((x, 7, y)) if j > 6 else 0)
            verts.append(polar(q, a, h))
    for j in range(len(profile) - 1):
        for i in range(n):
            e = j * (n + 1) + i
            faces.append((e, e + 1, e + n + 2, e + n + 1))
            mats.append(rocky if j < 6 or j > 8 else jungle)
    v.add(verts, faces, mats, uv=7.0)
    for a in (-12, 12):  # bushes that hang over the edge
        lump(v, polar(CLIFF + 0.6, a, cliff_high(a) - 0.2), (2.6, 2.6, 1.3), leaf if a < 0 else moss, detail=2, rough=0.22)
    k.static(A + "Crater", v)


def cascade():
    """A waterfall that comes out of the jungle and drops into the pit, it falls along -x"""
    v = Mesh()
    line = [(7.0, 9.6), (2.5, 8.9), (0.6, 8.0), (-0.4, 6.0), (-0.9, 0.0), (-1.2, -6.0), (-1.4, PIT + 0.2)]
    for y, w, shift in ((-1.4, 3.6, 0.0), (1.7, 3.0, -0.25), (0.2, 2.0, -0.5)):
        v.loft([[(x + shift - 0.12, y - w / 2, z), (x + shift - 0.3, y, z), (x + shift - 0.12, y + w / 2, z), (x + shift + 0.3, y, z - 0.1)] for x, z in line], fall, uv=6.0)
    for s in (-1, 1):
        for i, z in enumerate((8.6, 4.5, -1.0, -7.0)):
            lump(v, (0.9 - 0.4 * i, s * (4.4 + 0.3 * (i % 2)), z), (2.2, 1.7, 2.6), rocky if i % 2 else moss, detail=2, rough=0.2)
    for i in range(9):
        a = 0.7 * i
        lump(v, (-2.0 + 1.6 * cos(a), 3.0 * sin(a), PIT + 0.6), (1.1, 1.2, 0.8), foam, detail=1, rough=0.2)
    k.static(A + "Cascade", v)


FACE_Y, FACE_Z = 66.0, 18.0  # m, the front of the great face and the height of its middle


def great_face():
    """The landmark, north: a face as high as a house in the foot of a stepped pyramid. Its jaw and its eyes are decor parts"""
    v, far = Mesh(), Mesh()
    q = T((0, FACE_Y, FACE_Z))  # it looks to -y
    for i in range(7):  # the pyramid behind it
        low, w = 1.0 + 5.6 * i, 40 - 4.6 * i
        front = FACE_Y + 6 + 4.0 * i
        for m in (v, far):
            m.box((0, (front + 108) / 2, low + 2.8), (2 * w, 108 - front, 5.6), stone, uv=6.0)
        rbox(v, (0, (front + 108) / 2, low + 5.1), (2 * w + 1.4, 109.4 - front, 0.9), dark, r=0.15, uv=6.0)
        for x in range(-int(w) + 4, int(w) - 3, 8):
            if abs(x) > 12 or i > 4:
                v.box((x, front - 0.12, low + 2.6), (4.6, 0.4, 3.0), frieze, uv=3.2)
        if i < 6:
            for s in (-1, 1):
                lump(v, (s * (w - 3 - 2 * (i % 3)), front + 1.5, low + 5.8), (3.2, 2.0, 0.9), (moss, leaf)[i % 2], detail=1, rough=0.25)
                v.tube([(s * (w - 7), front - 0.8, low + 5.6), (s * (w - 7.3), front - 1.0, low + 3.0), (s * (w - 7), front - 0.9, low + 0.7)], [0.3, 0.25, 0.05], leaf, n=5)
    for s in (-1, 1):
        rbox(v, (s * 5.6, 101, 45.2), (3.4, 5, 10), stone, r=0.2, uv=6.0)  # the temple on top
    rbox(v, (0, 101, 51.6), (17, 7, 3), dark, r=0.25, uv=6.0)
    v.box((0, 104.2, 45.2), (12, 2, 10), black)
    far.box((0, 102, 46.2), (15, 4.6, 13.6), stone)
    # the face itself
    rbox(v, (0, 3.5, 1.5), (25, 8, 20), stone, r=1.2, matrix=q, uv=8.0)
    far.box((0, 3.5, 0), (25, 8, 24), stone, matrix=q)
    rbox(v, (0, 1.2, 9.6), (28, 6, 3.4), frieze, r=0.4, matrix=q, uv=6.8)  # the band around its head
    looks.plate(v, looks.circle(1.7, 20), 0.5, 1.0, jade, matrix=q @ T((0, -1.8, 9.6)) @ R(pi / 2, 4, "X"))
    for i in range(9):  # its feathers
        a = d(90 + 17 * (i - 4))
        high = 9.5 - 0.35 * abs(i - 4)
        turn = q @ T((0, 1.5 + 0.05 * (i % 3) + 0.15 * (i % 2), 9.0)) @ R(pi / 2 - a, 4, "Y")
        v.loft([[(-1.5, -0.5, 2), (1.5, -0.5, 2), (1.5, 0.5, 2), (-1.5, 0.5, 2)], [(-1.9, -0.4, high), (1.9, -0.4, high), (1.9, 0.4, high), (-1.9, 0.4, high)],
                [(-0.5, -0.2, high + 2.2), (0.5, -0.2, high + 2.2), (0.5, 0.2, high + 2.2), (-0.5, 0.2, high + 2.2)]], (red, jade, ochre)[i % 3], matrix=turn)
    for s in (-1, 1):
        turn = q @ T((s * 5.6, 0, 6.4)) @ R(d(-11 * s), 4, "Y")
        rbox(v, (0, -1.5, 0), (9.6, 3.2, 2.0), stone, r=0.5, matrix=turn, uv=8.0)  # a brow
        looks.revolve(v, [(2.1, 0.0), (3.0, 0.0), (3.0, 1.4), (2.1, 1.4)], frieze, n=24, matrix=q @ T((s * 5.6, 0, 2.9)) @ R(pi / 2, 4, "X"))
        v.lathe([(2.2, 0.0), (2.2, 0.35)], black, n=24, matrix=q @ T((s * 5.6, 0, 2.9)) @ R(pi / 2, 4, "X"))
        looks.cushion(v, (s * 8.2, -0.6, -2.4), (6.4, 4.0, 5.6), stone, matrix=q, round_=2.6, uv=8.0)  # a cheek
        looks.revolve(v, [(1.2, 0), (3.2, 0), (3.2, 2.0), (1.2, 2.0)], frieze, n=20, matrix=q @ T((s * 14.2, 1.0, 1.0)) @ R(pi / 2, 4, "X"))  # an ear with its spool
        v.lathe([(1.25, 0), (1.25, 1.4)], gold, n=16, matrix=q @ T((s * 14.2, 1.0, 1.0)) @ R(pi / 2, 4, "X"))
        rbox(v, (s * 14.2, 2.0, -5.0), (3.2, 2.0, 8.0), frieze, r=0.3, matrix=q, uv=3.2)
    v.loft([[(-1.1, 0.5, 6.0), (1.1, 0.5, 6.0), (0.8, -1.8, 6.0), (-0.8, -1.8, 6.0)], [(-2.6, 0.5, -1.6), (2.6, 0.5, -1.6), (1.6, -4.2, -1.6), (-1.6, -4.2, -1.6)], [(-2.2, 0.5, -2.4), (2.2, 0.5, -2.4), (1.2, -3.4, -2.6), (-1.2, -3.4, -2.6)]], stone, matrix=q, uv=8.0)
    for s in (-1, 1):
        v.ball((s * 1.0, -3.0, -2.3), 0.55, black, n=8, matrix=q)
    rbox(v, (0, -0.8, -3.6), (13.6, 2.4, 1.4), stone, r=0.4, matrix=q, uv=8.0)  # the upper lip
    v.box((0, -0.35, -8.0), (12.6, 0.4, 9.0), black, matrix=q)
    v.box((0, -0.6, -8.4), (8.0, 0.2, 5.2), ember, matrix=q)  # fire deep in its mouth
    for i in range(8):
        x = -5.25 + 1.5 * i
        v.loft([[(x - 0.62, -1.9, -4.2), (x + 0.62, -1.9, -4.2), (x + 0.62, -0.8, -4.2), (x - 0.62, -0.8, -4.2)],
                [(x - 0.25, -1.7, -6.0 - 0.7 * (i in (1, 6))), (x + 0.25, -1.7, -6.0 - 0.7 * (i in (1, 6))), (x + 0.25, -1.2, -6.0 - 0.7 * (i in (1, 6))), (x - 0.25, -1.2, -6.0 - 0.7 * (i in (1, 6)))]], bone, matrix=q)
    k.static(A + "GreatFace", v, far=far)

    v = Mesh()  # the jaw, its origin is the middle of the lip
    rbox(v, (0, 0.2, -2.2), (13.4, 2.6, 4.4), stone, r=0.6, uv=8.0)
    rbox(v, (0, -0.7, -0.3), (12.4, 2.0, 1.2), frieze, r=0.3, uv=2.4)
    rbox(v, (0, -1.0, -3.6), (6.0, 2.4, 2.4), stone, r=0.5, uv=8.0)
    for i in range(7):
        x = -4.5 + 1.5 * i
        v.loft([[(x - 0.6, -1.2, 0.2), (x + 0.6, -1.2, 0.2), (x + 0.6, -0.1, 0.2), (x - 0.6, -0.1, 0.2)], [(x - 0.22, -1.0, 1.8), (x + 0.22, -1.0, 1.8), (x + 0.22, -0.5, 1.8), (x - 0.22, -0.5, 1.8)]], bone)
    k.decor(A + "Jaw", v)
    v = Mesh()  # both eyes
    for x in (-5.6, 5.6):
        v.ball((x, 0, 0), 1.35, flame, n=16, scale=(1, 0.6, 1))
        v.box((x, -0.72, 0), (0.42, 0.3, 1.9), black)
    k.decor(A + "Eyes", v)


def moving_scenery():
    v = Mesh()  # the two flames of a gate, its x axis runs through the feet of both
    for s in (-1, 1):
        for i, (r, high, mat) in enumerate(((0.36, 1.7, ember), (0.25, 1.15, flame))):
            v.lathe([(r * 0.6, 0.0), (r, high * 0.25), (r * 0.7, high * 0.55), (0.02, high)], mat, n=8, matrix=T((s * 5.1, -0.16 * i, 0)))
    k.decor(A + "Flames", v)
    v = Mesh()  # signs that float around the idol
    for i in range(10):
        q = R(2 * pi * i / 10, 4, "Z") @ T((3.5, 0, 0))
        rbox(v, (0, 0, 0), (0.22, 1.5, 1.5), frieze, r=0.06, matrix=q, uv=1.5)
        for z in (-0.82, 0.82):
            v.box((0, 0, z), (0.28, 1.6, 0.12), gold, matrix=q)
    looks.annulus(v, 3.35, 3.65, -1.05, -0.9, jade, n=40)
    k.decor(A + "Signs", v)
    v = Mesh()  # three parrots, they fly to +y
    for x, y, z, body, wing in ((0, 0, 0, red, blue), (3.0, -2.6, 0.9, blue, ochre), (-2.4, -3.4, -0.6, jade, red)):
        q = T((x, y, z))
        v.tube([(0, 1.0, 0.05), (0, 0.75, 0.12), (0, 0.2, 0.05), (0, -0.6, 0), (0, -2.2, -0.15)], [0.08, 0.24, 0.32, 0.2, 0.04], body, n=8, matrix=q)
        v.lathe([(0.12, 0), (0.01, 0.3)], black, n=6, matrix=q @ T((0, 0.95, 0.02)) @ R(d(-110), 4, "X"))
        for s in (-1, 1):
            up = 0.5 if x else 0.15
            v.loft([[(s * 0.15, 0.5, 0.1), (s * 0.15, -0.5, 0.05), (s * 0.15, 0.0, 0.17)], [(s * 1.2, 0.55, 0.1 + up), (s * 1.2, -0.6, 0.05 + up), (s * 1.2, 0.0, 0.15 + up)],
                    [(s * 2.3, 0.0, 0.1 + up * 0.8), (s * 2.3, -0.5, 0.08 + up * 0.8), (s * 2.3, -0.2, 0.12 + up * 0.8)]], wing, matrix=q)
    k.decor(A + "Parrots", v)
    v = Mesh()  # the stone sun on top of the pyramid, its axis is x and it shows its face to +x
    turn = R(pi / 2, 4, "Y")
    v.lathe([(4.4, -0.5), (4.4, 0.5)], gold, n=36, matrix=turn)
    looks.annulus(v, 1.7, 3.8, 0.4, 0.62, frieze, n=36, matrix=turn, uv=3.0)
    v.ball((0.4, 0, 0), 1.3, ember, n=14, scale=(0.6, 1, 1))
    for i in range(12):
        v.lathe([(0.75, 4.2), (0.03, 6.4 if i % 2 else 5.6)], gold, n=4, matrix=R(2 * pi * i / 12, 4, "X"))
    k.decor(A + "Sun", v)
    v = Mesh()  # a counterweight of the temple's machinery on its chains
    rbox(v, (0, 0, 0), (4.4, 2.6, 5.0), granite, r=0.3, uv=5.0)
    rbox(v, (0, -0.1, 1.9), (4.7, 2.8, 0.6), gold, r=0.1)
    face(v, T((0, -1.2, -0.5)) @ R(-pi / 2, 4, "Z"), 0.6)
    for x in (-1.5, 1.5):
        v.tube([(x, 0, 2.4), (x, 0, 16)], 0.14, rope_, n=6)
    k.decor(A + "Weight", v)


def cranes():
    """The beams the counterweights hang from"""
    v = Mesh()
    rbox(v, (0, 1.0, 0), (7.0, 5.0, 1.2), dark, r=0.2, uv=6.0)
    for x in (-1.5, 1.5):
        v.lathe([(0.8, -0.3), (0.65, -0.15), (0.65, 0.15), (0.8, 0.3)], wood, n=16, matrix=T((x, -0.1, -0.2)) @ R(pi / 2, 4, "Y"))
    for x in (-3.2, 3.2):
        rbox(v, (x, 1.8, -9.5), (1.4, 1.6, 18), stone, r=0.2, uv=6.0)
    k.static(A + "Crane", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=5.0)
    a.put(A + "Temple", 0, 0)
    for i in range(12):
        a.put(A + "Crater", 0, 0, turn=30 * i, solid=False)
    a.put(A + "Altar", 0, 0, UP, turn=ALTAR)
    a.put(A + "Beam", 0, 0, UP + 6.5, solid=False)
    a.put(A + "Idol", 0, 0, UP + 6.45, solid=False, scale=1.3)
    a.put(A + "GreatFace", 0, 0, solid=False)
    warm, amber, cool = (1.0, 0.8, 0.55), (1.0, 0.55, 0.2), (0.45, 0.8, 0.75)
    for q in range(4):
        t = 90 * q
        a.put(A + "Gate", *at(t, GATE), turn=t)
        a.put(A + "TrackArch", 0, 0, turn=t + 24)
        a.put(A + "Totem", *at(t - 23.5, 51), turn=t - 23.5)
        if q % 2 == 0:
            a.put(A + "AxeGate", 0, 0, turn=t)
        a.goal(*at(t, 44.0))  # in the mouth of an alcove: the dome reaches over the track, the boulder rolls through it
        a.goal(*at(t + 45, 45.2))
        if q % 2:  # at the end of a bridge without an axe, the dome reaches over the track too
            a.goal(*at(t, 28.0), slope(28.0))
        for y in (-5.2, 0, 5.2):
            x = 46.5
            a.spawn(*(hypot(x, y) * f(d(t) + atan2(y, x)) for f in (cos, sin)), t + 180)
        for s in (-22.5, 0, 22.5):
            a.put(A + "Pier", *at(t + 45 + s, ROLL_AT), turn=t + 45 + s)
            a.put(A + "Spikes", *at(t + 45 + s, 24.6), PIT, turn=77 * q + 50 * s, solid=False)
        for s, r in ((-26, 48), (-26, 56), (-13, 57), (13, 55), (27, 53)):
            a.put(A + "Spikes", *at(t + 45 + s, r), PIT, turn=40 * r + 90 * q, scale=1.1, solid=False)
        a.light(*at(t, 47), 10, amber, 10, 38)
        a.light(*at(t + 45, 36), 13, warm, 11, 42)
        a.light(*at(t + 45, 27), -5, (1.0, 0.35, 0.12), 9, 36)
    for s in (-1, 1):
        for t in (ALTAR + 90 * s - 13, ALTAR + 90 * s + 13):
            x, y = at(t, 14.8)
            bx, by = at(90 * round(t / 90), 25)  # the nearest bridge
            a.spawn(x, y, degrees(atan2(by - y, bx - x)), UP)
        x, y = at(ALTAR + 90 - 90 * s, 13.6)  # in the way of a serpent
        side = SHAFT_Y * s
        a.goal(x - side * sin(d(ALTAR)), y + side * cos(d(ALTAR)), UP)
        a.put(A + "Cascade", *at(90 + 32 * s, CLIFF - 0.4), turn=90 + 32 * s, solid=False)
        a.put(A + "Crane", s * 24, FACE_Y - 0.5, 24.5, solid=False)
        a.light(s * 11, FACE_Y - 9, 20, amber, 11, 42)
        a.light(s * 11, -s * 11, 13, (1.0, 0.86, 0.5), 10, 38)
    a.light(0, 0, 24, (1.0, 0.8, 0.35), 10, 36)
    a.light(0, 78, 58, (1.0, 0.6, 0.25), 12, 45)
    # the jungle
    for i in range(34):
        t = 360 * i / 34 + rng.uniform(-3, 3)
        r = CLIFF + (3.0 if i % 2 else 5.5) + rng.uniform(-0.6, 0.6)
        x, y = at(t, r)
        if y > 48 and abs(x) < 50 or 200 < t < 275:  # not in front of the great face, nor where the vote picture looks from
            continue
        a.put(A + ("Palm" if i % 4 == 1 else "Giant"), x, y, cliff_high(t) + (1.0 if i % 2 else 1.8), turn=rng.uniform(0, 360), scale=round(rng.uniform(0.75, 1.15), 2), solid=False)
    for i in range(40):
        t = 9 * i + rng.uniform(-3, 3)
        x, y = at(t, CLIFF + 2.0 + 2.0 * (i % 2))
        if not (y > 40 and abs(x) < 42):
            a.put(A + ("Palm" if i % 5 == 2 else "Fern"), x, y, cliff_high(t) + 0.2, turn=rng.uniform(0, 360), scale=round(rng.uniform(0.8, 1.5), 2) if i % 5 != 2 else 0.8, solid=False)
    return a


def moving():
    roll = dict(type="turntable", startAngle=190, speedStart=0.15, speedEnd=0.24, speedUpTime=120)
    parts = [dict(roll, model="sumo_film_idol_boulder", position=kit.world(0, 0, 0), reach=42)]
    for q, period, phase in ((0, 5.6, 0.0), (2, 6.2, 1.5)):
        parts.append(dict(type="swing", model="sumo_film_idol_axe", position=kit.world(*at(90 * q, AXE_AT), AXE_Z), heading=90 * q, angle=42, period=period, phase=phase, reach=11))
    beat = dict(wait=2.6, warn=1.4, out=1.7, hold=0.5, back=2.6)
    for q in range(2):
        t = d(ALTAR + 180 * q)
        parts.append(dict(type="punch", model="sumo_film_idol_serpent", heading=ALTAR + 180 * q, travel=STRIKE, windup=0.35, phase=sum(beat.values()) / 2 * q, warnSound="creak", hitSound="crack", reach=4,
                          position=kit.world(HEAD_X * cos(t) - SHAFT_Y * sin(t), HEAD_X * sin(t) + SHAFT_Y * cos(t), UP + 1.55), **beat))
    parts.append(kit.decor(A + "Omen", **roll, position=kit.world(0, 0, 0)))
    parts.append(kit.decor(A + "Boulder", **roll, position=kit.world(0, 0, BALL + 0.05), offset=[ROLL_AT, 0, 0], spin=round(-ROLL_AT / BALL, 4)))
    for z, speed in ((UP + 6.05, 0.35),):
        parts.append(kit.decor(A + "Signs", type="turntable", position=kit.world(0, 0, z), startAngle=0, speedStart=speed, speedEnd=speed, speedUpTime=60))
    parts.append(kit.decor(A + "Jaw", type="lift", position=kit.world(0, FACE_Y - 1.2, FACE_Z - 9.6), travel=2.6, wait=1.6, move=2.2, phase=0))
    parts.append(kit.decor(A + "Eyes", type="slide", position=kit.world(-0.6, FACE_Y - 1.0, FACE_Z + 2.9), heading=0, travel=1.2, wait=1.8, move=0.9, phase=0.7))
    parts.append(kit.decor(A + "Sun", type="roll", position=kit.world(0, 94.0, 46.0), heading=-90, startAngle=0, speedStart=0.3, speedEnd=0.3, speedUpTime=60))
    for i, (r, z, speed) in enumerate(((27, 17, 0.3), (47, 21, 0.2), (13, 24, 0.42))):
        parts.append(kit.decor(A + "Parrots", type="turntable", position=kit.world(0, 0, z), startAngle=130 * i, speedStart=speed, speedEnd=speed, speedUpTime=60, offset=[r, 0, 0]))
    for q in range(4):
        parts.append(kit.decor(A + "Liana", type="swing", position=kit.world(*at(90 * q + 24, 28.7), 10.8), heading=90 * q + 24, angle=13, period=round(4.1 + 0.4 * q, 1), phase=q))
        parts.append(kit.decor(A + "Flames", type="swing", position=kit.world(*at(90 * q, GATE - 0.65), 4.1), heading=90 * q - 90, angle=9, period=round(2.0 + 0.17 * q, 2), phase=0.4 * q))
    for s in (-1, 1):
        parts.append(kit.decor(A + "Weight", type="lift", position=kit.world(s * 24, FACE_Y - 0.6, 9.0), travel=8, wait=1.0, move=4.0, phase=2.5 + 2.5 * s))
    return parts


stage()
altar()
idol()
gate()
axe_gate()
axe()
serpent()
boulder()
track_arch()
plants()
totem()
spikes()
pier()
crater()
cascade()
great_face()
moving_scenery()
cranes()
k.save(arena(), moving(), safezone=45, environment={"theme": "sunset", "fog": 0.004})
