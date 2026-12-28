"""Makes the arena CodeRain, "Red or Blue": rooftops at night inside a computer dream, with a red and a blue pill as big as houses.

Run from the repo root: blender -b --factory-startup --python tools/moving/code_rain.py

              NW ==red pill== NE          six hexagonal roofs around a street, all sides that face each other are parallel and 14 m apart
             //  \\          ^  \\         =  a pill: a drum that turns slowly, driven along its axis
        W  ##----- street -----##  E      // a sky bridge, and beside it a ski jump that only goes down
             \\  v          \\  //         \\ from NW and SE a ramp to the street, at NE and SW a dock with a launch pad (^ v) that throws
              SW =blue pill== SE             cars up to the roof
Heights: W and E on top of the metro tunnels, N and S lower, the street in the middle lowest. Everything can be driven, the jumps, the
pads and the street are the short cuts. The metro (slide) comes out of one tunnel, sweeps the street and goes into the other one.
Low gravity, so nothing is steeper than 8 degrees.
"""
import sys
from math import atan2, cos, degrees, hypot, pi, radians, sin, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, cloud, rbox, tint  # noqa: E402

A = "CodeRain_"
k = kit.Kit("CodeRain")
RING, HALF, GAP = 40.0, 13.0, 14.0  # m from the middle to a roof, from its middle to a side, and between two roofs
SIDE = HALF / cos(radians(30))  # m, a side of a roof and from its middle to a corner
WEST, EAST, NORTH, SOUTH, STREET = 2.8, 2.9, 1.0, 1.2, -1.3  # m, the floors
ROOFS = {"W": (180, WEST), "E": (0, EAST), "NE": (60, NORTH), "NW": (120, NORTH), "SW": (240, SOUTH), "SE": (300, SOUTH)}  # degrees, height
SLAB = 0.75  # m, a roof
LANE = 6.0  # m, how wide the bridges and ski jumps are, 3 m between them
JUMP, KICK = 4.0, 8.0  # m and degrees, the ski jumps
RAMP_W, RAMP_AT = 7.0, 9.1  # m: the ramps to the street, and how far from the middle they end
END = 19.0  # m, where the street ends
DOCK_W, DOCK_AT = 10.0, 21.0  # m, the docks: their width, and how far from the middle they reach
PAD, PAD_AT, PAD_DEEP, PITCH = 5.0, 17.15, 2.4, 65  # m, m from the middle, m, degrees
PILL_R, PILL = 4.7, GAP / 2 - 0.3  # m, radius and half the length
TRAIN, TRAIN_AT = (14.0, 3.0, 2.85), 30.0  # m, its size and where it waits: its nose then is 4 m beyond the end of the street, the rest in the tunnel. A slide goes at most 60 m
TUNNEL_W, TUNNEL_TO = 2.6, 44.5  # m, half its width, and how far from the middle it goes
WAIT, MOVE = 4.8, 12.0  # s, the train: at most 7.9 m/s
LOWEST = -33.0
CRADLE = 11.5  # m, how long the cradles of the pills are: 8 degrees at most, for low gravity
BEACON = (26.6, 4.4, 0.25)  # x, y, z of the warning light at the eastern tunnel mouth, the other one lies opposite


def d(v):
    return radians(v)


def polar(angle, r):
    return Vector((r * cos(d(angle)), r * sin(d(angle))))


def middle(name):
    return polar(ROOFS[name][0], RING)


def side(name, angle, s, out=0.0):
    """A place on the side of a roof that faces angle: s m along it from its middle, counterclockwise"""
    return middle(name) + polar(angle, HALF + out) + polar(angle + 90, s)


def hexagon(center, half=HALF):
    return [tuple(Vector(center) + polar(30 + 60 * i, half / cos(d(30)))) for i in range(6)]


def clip(outline, angle, dist, origin=(0, 0)):
    """What of a convex outline lies less than dist m from origin in the direction angle"""
    n, o, out = polar(angle, 1), Vector(origin), []
    for a, b in zip(outline, outline[1:] + outline[:1]):
        a, b = Vector(a), Vector(b)
        da, db = (a - o).dot(n) - dist, (b - o).dot(n) - dist
        if da <= 0:
            out.append(tuple(a))
        if da * db < 0:
            out.append(tuple(a.lerp(b, da / (da - db))))
    return out


# ---------------------------------------------------------------- textures and materials: 7 pictures

rng = np.random.default_rng(99)
S = looks.S


def flat(v, steps=32):
    return np.round(np.clip(v, 0, 1) * steps) / steps


def glyph():
    """A character of our own, 24 x 24: a few strokes on a grid, never one of an alphabet on purpose"""
    g = np.zeros((24, 24))
    grid = [3, 9, 15, 20]
    for _ in range(rng.integers(3, 6)):
        kind, a, (b, c) = rng.integers(0, 4), rng.choice(grid), sorted(rng.choice(grid, 2, replace=False))
        if kind == 0:
            g[a - 1:a + 2, b:c + 2] = 1
        elif kind == 1:
            g[b:c + 2, a - 1:a + 2] = 1
        elif kind == 2:
            for q in range(c - b + 1):
                x = min(21, a // 2 + q)
                g[b + q, x:x + 3] = 1
        else:
            g[a - 1:a + 3, b:b + 4] = 1
    return g


def code():
    """Columns of characters: a white head at the bottom of every trail, that fades upwards. Seamless both ways"""
    count, cell = 16, S // 16
    kinds, rgb = [glyph() for _ in range(48)], np.zeros((S, S, 3))
    for x in range(count):
        heads = sorted(rng.choice(count, rng.integers(1, 3), replace=False))
        for y in range(count):
            after = min((h - y) % count for h in heads)
            light = max(0.0, 1 - after / rng.integers(7, 12)) ** 1.2
            color = (0.75, 1.0, 0.82) if after == 0 else (0.05 * light, light, 0.3 * light)
            px, py = x * cell + 4, y * cell + 4
            rgb[py:py + 24, px:px + 24] = kinds[rng.integers(48)][..., None] * np.asarray(color)
    halo = sum(np.roll(rgb, (a, b), (0, 1)) for a in (-2, 0, 2) for b in (-2, 0, 2)) / 9
    return flat(np.maximum(rgb, halo * 0.5), 16)


def windows():
    """A facade of 8 x 8 m: windows between concrete, some lit"""
    n = 8
    i, j = np.floor(X * n).astype(int), np.floor(Y * n).astype(int)
    u, v = X * n % 1, Y * n % 1
    pane = (np.abs(u - 0.5) < 0.33) & (np.abs(v - 0.5) < 0.36) & (np.abs(u - 0.5) > 0.03)
    level = rng.choice([0.03, 0.05, 0.08, 0.35, 0.65, 1.0], (n, n), p=[0.3, 0.22, 0.16, 0.12, 0.12, 0.08])[j, i]
    blind = np.where(v < 0.14 + 0.5 * rng.random((n, n))[j, i], 0.65, 1.0)
    rgb = np.where(pane[..., None], tint(level * blind, (0.5, 1.0, 0.55)), tint(0.05 + 0.03 * cloud(5), (0.8, 1.0, 0.85)))
    return flat(rgb, 24)


def circuit():
    """Steel plates with the lines of a circuit in them"""
    rgb, h = np.zeros((S, S, 3)), np.ones((S, S))
    rgb[:] = tint(0.24 + 0.1 * cloud(4), (0.75, 1.0, 0.85))
    seam = looks.groove(X, 2, 0.012) * looks.groove(Y, 2, 0.012)
    rgb *= (0.35 + 0.65 * seam)[..., None]
    for _ in range(26):
        x, y = (int(v) * 16 + 8 for v in rng.integers(0, 32, 2))
        for q in range(rng.integers(2, 5)):
            long, way = int(rng.integers(2, 9)) * 16, (0, 1) if q % 2 else (1, 0)
            for s in range(long):
                px, py = (x + way[0] * s) % S, (y + way[1] * s) % S
                rgb[py - 1:py + 2, px - 1:px + 2] = (0.1, 0.75, 0.3)
            x, y = (x + way[0] * long) % S, (y + way[1] * long) % S
        dot = np.hypot((X * S - x + S / 2) % S - S / 2, (Y * S - y + S / 2) % S - S / 2)
        rgb[(dot < 7) & (dot > 3)] = (0.2, 1.0, 0.45)
    return flat(rgb, 24)


CODE = k.texture("code", code())
WINDOWS = k.texture("windows", windows())
CIRCUIT = k.texture("circuit", circuit())
rgb, bump = looks.tiles(((0.47, 0.56, 0.5), (0.41, 0.5, 0.45)), count=4, joint=0.02, joint_color=(0.13, 0.18, 0.15))
ROOF, ROOF_NM = k.texture("roof", flat(rgb, 40)), k.normal("roof", flat(bump, 24), 2.5)
rgb, bump = looks.stone((0.5, 0.58, 0.53), rows=8, columns=4, joint=0.03)
PAVING, PAVING_NM = k.texture("paving", flat(rgb, 32)), k.normal("paving", flat(bump, 24), 2.5)

GREEN, WHITE = (0.08, 1.0, 0.3), (0.75, 1.0, 0.85)
north = k.material("north", (0.8, 1.0, 0.88), texture=ROOF, normal=ROOF_NM, rough=0.55)
south = k.material("south", (0.62, 0.86, 0.95), texture=ROOF, normal=ROOF_NM, rough=0.55)
plates = k.material("plates", texture=CIRCUIT, glowmap=CIRCUIT, glow=(0.35, 0.35, 0.35), rough=0.4, metal=0.3)
street = k.material("street", (0.75, 0.9, 0.8), texture=PAVING, normal=PAVING_NM, rough=0.35)
steel = k.material("steel", (0.3, 0.38, 0.34), normal=ROOF_NM, rough=0.45, metal=0.4)
facade = k.material("facade", texture=WINDOWS, glowmap=WINDOWS, glow=(0.55, 0.55, 0.55), rough=0.4)
dark = k.material("dark", (0.035, 0.05, 0.042), rough=0.4)
gloss = k.material("gloss", (0.01, 0.014, 0.012), rough=0.08, metal=0.3)
chrome = k.material("chrome", (0.75, 0.85, 0.8), rough=0.12, metal=0.9)
rubber = k.material("rubber", (0.05, 0.06, 0.055), rough=0.8)
trim = k.material("trim", GREEN, glow=(0.05, 0.85, 0.22), rough=0.4)
faint = k.material("faint", (0.05, 0.4, 0.15), glow=(0.02, 0.22, 0.07), rough=0.5)
white = k.material("white", WHITE, glow=(0.6, 0.85, 0.7), rough=0.4)
amber = k.material("amber", (1.0, 0.6, 0.05), glow=(0.9, 0.45, 0.02), rough=0.4)
alarm = k.material("alarm", (1.0, 0.05, 0.03), glow=(1.0, 0.04, 0.02), rough=0.4)
red = k.material("red", (0.85, 0.012, 0.015), glow=(0.32, 0.0, 0.003), rough=0.12)
blue = k.material("blue", (0.01, 0.09, 0.9), glow=(0.0, 0.04, 0.42), rough=0.12)
shell = k.material("shell", (0.85, 0.92, 0.88), glow=(0.1, 0.13, 0.11), rough=0.15)
BEAMS = [k.material("beam" + "abcd"[i], (0.7, 1.0, 0.8), glow=(0.35, 0.55, 0.4), opacity=o) for i, o in enumerate((0.1, 0.06, 0.03, 0.012))]
glass = k.material("glass", (0.1, 0.6, 0.28), glow=(0.01, 0.12, 0.04), rough=0.05, opacity=0.35)
blur = k.material("blur", (0.35, 0.5, 0.42), opacity=0.25)
RAIN = [k.material("rain" + name, (0.6, 1.0, 0.7), texture=CODE, glowmap=CODE, glow=(1.0, 1.0, 1.0), opacity=0.9, scroll=(0, -1, speed))
        for name, speed in (("slow", 0.06), ("mid", 0.1), ("fast", 0.17))]
for name in RAIN:
    k.materials[name]["translucentBlendOp"] = "AddAlpha"  # black is nothing: only the characters show
spoon_mat = k.material("spoon", (0.8, 0.9, 0.85), glow=(0.1, 0.18, 0.13), rough=0.15, metal=0.6)
code_wall = k.material("codewall", texture=CODE, glowmap=CODE, glow=(0.7, 0.7, 0.7), rough=0.3, scroll=(0, -1, 0.08))


# ---------------------------------------------------------------- shapes

ALONG_X = R(d(90), 4, "Y")


def block(m, outline, top, low, mat):
    """A closed block on any outline (counterclockwise). mat: one name, or a list with one per side and then the top"""
    n = len(outline)
    verts = [(*p[:2], z) for z in (low, top) for p in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mats = mat if isinstance(mat, str) else [mat[-1], mat[-1], *mat[:n]]
    m.add(verts, faces, mats, uv=8.0)


def slope(m, a, b, width, za, zb, deep, mat, under=None):
    """A ramp or bridge from a to b (x, y), its ends upright and exactly at za and zb. Each side of a square counts 8 m of the picture"""
    a, b = Vector(a), Vector(b)
    s = Vector((a.y - b.y, b.x - a.x)).normalized() * width / 2
    verts = [(*(p + q), z + h) for h in (-deep, 0) for p, z, q in ((a, za, -s), (b, zb, -s), (b, zb, s), (a, za, s))]
    under = under or mat
    m.add(verts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], [under, mat, under, under, under, under], uv=8.0)


def frame(a, b, za=0.0, zb=0.0):
    """Origin on a, +x along the way from a to b, +z away from that surface"""
    a, b = Vector((*Vector(a)[:2], za)), Vector((*Vector(b)[:2], zb))
    x = (b - a).normalized()
    y = Vector((0, 0, 1)).cross(x).normalized()
    z = x.cross(y)
    return M(((x.x, y.x, z.x, a.x), (x.y, y.y, z.y, a.y), (x.z, y.z, z.z, a.z), (0, 0, 0, 1)))


def edge(m, a, b, za, zb=None, mat=None):
    """The lit edge of a floor one can fall off, a and b counterclockwise: 1 cm above the floor and 4 cm outside of it"""
    zb = za if zb is None else zb
    a, b = Vector(a), Vector(b)
    if (b - a).length < 0.05:
        return
    f = frame(a, b, za, zb)
    long = Vector((*(b - a), zb - za)).length
    m.box((long / 2, 0.155, -0.135), (long, 0.39, 0.29), mat or trim, matrix=f)


def mark(m, outline, mat, matrix, up=0.01):
    """Paint: 1 cm above the floor"""
    looks.plate(m, outline, up, 0.07, mat, matrix=matrix)


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def chevron(x, wide, long=1.0, thick=0.9):
    """Points to +x, its tip at x"""
    return [(x - thick, 0), (x - thick - long, -wide / 2), (x - long, -wide / 2), (x, 0), (x - long, wide / 2), (x - thick - long, wide / 2)]


def chevrons(m, places, wide, mat, matrix):
    for x in places:
        c = chevron(x, wide)
        mark(m, c[:4], mat, matrix)
        mark(m, [c[3], c[4], c[5], c[0]], mat, matrix)


# ---------------------------------------------------------------- the floors

LINKS = []  # from a high roof to a low one: names, direction, where the middle of the bridge is along that side, and that of the ski jump
for high, low in (("W", "NW"), ("W", "SW"), ("E", "NE"), ("E", "SE")):
    way = middle(low) - middle(high)
    angle = degrees(atan2(way.y, way.x))
    outside = 1 if polar(angle + 90, 1).dot(middle(high) + middle(low)) > 0 else -1
    LINKS.append((high, low, angle, outside * (SIDE / 2 - LANE / 2), -outside * (SIDE / 2 - LANE / 2)))
FLOOR_OF = {"W": plates, "E": plates, "NW": north, "NE": north, "SW": south, "SE": south}
PILL_SIDE = {"NW": 0, "NE": 180, "SW": 0, "SE": 180}


def dock(angle):
    """The corners of the filler and the dock on that side: the dock's own x points away from the middle"""
    u, s = polar(angle, 1), polar(angle - 90, 1)  # s: clockwise
    ramp = polar(angle + 60, 1)
    left = (RAMP_AT + DOCK_W / 2 * s.dot(ramp)) / u.dot(ramp)
    left = (RAMP_AT - (-s * DOCK_W / 2).dot(ramp)) / u.dot(ramp)  # where its left side meets the line on which the ramp ends
    corner = polar(angle + 60, RAMP_AT) + polar(angle + 150, RAMP_W / 2)  # the far end of the ramp
    right = (abs(corner.y) - (s * DOCK_W / 2).y * (1 if angle < 180 else -1)) / abs(u.y)
    return u, s, left, right, corner


H = abs(dock(60)[4].y)  # half the width of the street


def floors():
    v, c = Mesh(), Mesh()
    for name, (_, z) in ROOFS.items():
        o = middle(name)
        block(c, hexagon(o), z, z - SLAB, FLOOR_OF[name])
        block(v, hexagon(o), z, z - SLAB, [steel] * 6 + [FLOOR_OF[name]])
        taken = {round(PILL_SIDE[name]) % 360: [(-kit.drum_use(PILL_R), kit.drum_use(PILL_R))]} if name in PILL_SIDE else {}
        for high, low, angle, bridge, jump in LINKS:
            if name == high:
                taken[round(angle) % 360] = [(bridge - LANE / 2, bridge + LANE / 2), (jump - LANE / 2, jump + LANE / 2)]
            if name == low:
                taken[round(angle + 180) % 360] = [(-bridge - LANE / 2, -bridge + LANE / 2)]
        if name in ("NW", "SE"):
            taken[(ROOFS[name][0] + 180) % 360] = [(-RAMP_W / 2, RAMP_W / 2)]
        for angle in range(0, 360, 60):
            at = -SIDE / 2
            for a, b in sorted(taken.get(angle, [])) + [(SIDE / 2, SIDE / 2)]:
                edge(v, side(name, angle, at), side(name, angle, a), z)
                at = b
        ring = T((*o, z))
        for a in range(6):  # a big ring of segments in the middle of every roof
            mark(v, looks.sector(5.2, 5.55, 60 * a + 6, 60 * a + 54, 8), trim if a % 2 else white, ring)
        for a in range(6):
            mark(v, looks.sector(3.9, 4.05, 60 * a + 2, 60 * a + 58, 8), faint, ring)
    for high, low, angle, bridge, jump in LINKS:
        zh, zl = ROOFS[high][1], ROOFS[low][1]
        a, b = side(high, angle, bridge), side(high, angle, bridge, GAP)
        slope(c, a, b, LANE, zh, zl, 0.5, steel)
        slope(v, a, b, LANE, zh, zl, 0.5, plates, steel)
        f = frame(a, b, zh, zl)
        long = hypot(GAP, zh - zl)
        for s in (-1, 1):
            p, q = side(high, angle, bridge + s * LANE / 2), side(high, angle, bridge + s * LANE / 2, GAP)
            edge(v, *((p, q, zh, zl) if s < 0 else (q, p, zl, zh)))
            y = s * (LANE / 2 - 0.35)  # a truss below it
            v.tube([(long * i / 8, y, -0.5 - 2.0 * sin(pi * i / 8)) for i in range(9)], 0.14, steel, n=6, matrix=f)
            for i in range(1, 8):
                v.tube([(long * i / 8, y, -0.4), (long * i / 8, y, -0.5 - 2.0 * sin(pi * i / 8))], 0.08, steel, n=5, matrix=f)
                v.tube([(long * i / 8, y, -0.4), (long * (i + (1 if i < 4 else -1)) / 8, y, -0.5 - 2.0 * sin(pi * (i + (1 if i < 4 else -1)) / 8))], 0.06, steel, n=5, matrix=f)
        # the ski jump, it starts level with the roof
        a, b, up = side(high, angle, jump), side(high, angle, jump, JUMP), JUMP * tan(d(KICK))
        slope(c, a, b, LANE, zh, zh + up, 0.5, steel)
        slope(v, a, b, LANE, zh, zh + up, 0.5, plates, steel)
        for s in (-1, 1):
            p, q = side(high, angle, jump + s * LANE / 2), side(high, angle, jump + s * LANE / 2, JUMP)
            edge(v, *((p, q, zh, zh + up) if s < 0 else (q, p, zh + up, zh)), amber)
            v.tube([(0.2, s * 2.4, -2.2), (JUMP - 0.4, s * 2.4, -0.45)], 0.16, steel, n=6, matrix=frame(a, b, zh, zh + up))
        edge(v, side(high, angle, jump - LANE / 2, JUMP), side(high, angle, jump + LANE / 2, JUMP), zh + up, mat=amber)
        chevrons(v, (1.9, 3.3), 3.6, amber, frame(a, b, zh, zh + up))
        chevrons(v, (-1.2, -2.8, -4.4), 3.6, amber, frame(a, b, zh, zh))
    # ---- the street and its docks
    ends = []
    for angle in (60, 240):
        u, s, left, right, corner = dock(angle)
        o, w, hole = Vector((0, 0)), DOCK_W / 2, PAD / 2 + kit.SEAM
        p = lambda x, y: u * x + s * -y  # noqa: E731  x away from the middle, y to the left
        back, front, cot = PAD_AT - hole, PAD_AT + hole, 1 / tan(d(PITCH))
        filler = [corner, p(right, -w), p(left, w)]
        for m in (c, v):
            block(m, filler, STREET, STREET - 1.2, street if m is c else [steel] * 3 + [street])
            block(m, [p(front, -w), p(DOCK_AT, -w), p(DOCK_AT, w), p(front, w)], STREET, STREET - 1.2, street if m is c else [steel] * 4 + [street])
            for y0, y1 in ((-w, -hole), (hole, w)):
                block(m, [p(back, y0), p(front, y0), p(front, y1), p(back, y1)], STREET, STREET - 1.2, street if m is c else [steel] * 4 + [street])
            # behind the pad: its front leans like the pad's own back
            top, low = [p(right, -w), p(back, -w), p(back, w), p(left, w)], [p(right, -w), p(back - 1.2 * cot, -w), p(back - 1.2 * cot, w), p(left, w)]
            verts = [(*q, STREET - 1.2) for q in low] + [(*q, STREET) for q in top]
            m.add(verts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], [steel, street, steel, steel, steel, steel], uv=8.0)
        edge(v, p(right, -w), p(DOCK_AT, -w), STREET)
        edge(v, p(DOCK_AT, -w - 0.03), p(DOCK_AT, w + 0.03), STREET, mat=amber)
        edge(v, p(DOCK_AT, w), p(left, w), STREET)
        edge(v, p(left, w), polar(angle + 60, RAMP_AT) - polar(angle + 150, RAMP_W / 2), STREET)
        ends.append((p(right, -w), corner))
        f = T((*(u * PAD_AT), STREET)) @ R(d(angle), 4, "Z")
        out_, in_ = hole + 0.55, hole + 0.05  # the reach of the pad, painted around its hole
        for x0, x1, y0, y1 in ((-out_, -in_, -out_, out_), (in_, out_, -out_, out_), (-in_, in_, -out_, -in_), (-in_, in_, in_, out_)):
            mark(v, rect(x0, x1, y0, y1), amber, f)
        chevrons(v, (-3.7, -5.3), 3.6, amber, f)
    road = rect(-END, END, -H, H)
    block(c, road, STREET, STREET - 1.2, street)
    block(v, road, STREET, STREET - 1.2, [steel] * 4 + [street])
    (r0, c0), (r1, c1) = ends
    edge(v, (END, H), r0, STREET)
    edge(v, c0, (-END, H), STREET)
    edge(v, (-END, -H), r1, STREET)
    edge(v, c1, (END, -H), STREET)
    edge(v, (END, -H), (END, H), STREET, mat=alarm)
    edge(v, (-END, H), (-END, -H), STREET, mat=alarm)
    f = T((0, 0, STREET))
    for s in (-1, 1):  # the metro's way: rails, and red lines and hatching beside them
        y = 0.75 * s
        mark(v, rect(-END + 0.36, END - 0.36, y - 0.09, y + 0.09), chrome, f)
        mark(v, rect(-END + 0.36, END - 0.36, 1.9 * s - 0.1, 1.9 * s + 0.1), alarm, f)
        for i in range(17):
            x = -END + 1.6 + 2.1 * i
            mark(v, [(x, 1.05), (x + 0.5, 1.05), (x + 1.1, 1.65), (x + 0.6, 1.65)] if s > 0 else [(x + 0.6, -1.65), (x + 1.1, -1.65), (x + 0.5, -1.05), (x, -1.05)], amber, f)
    for i in range(19):
        x = -END + 1.0 + 2.0 * i
        mark(v, rect(x - 0.12, x + 0.12, -0.6, 0.6), dark, f)
    for name in ("NW", "SE"):
        z, angle = ROOFS[name][1], ROOFS[name][0]
        a, b = polar(angle, RAMP_AT), polar(angle, RING - HALF)
        slope(c, a, b, RAMP_W, STREET, z, 0.5, steel)
        slope(v, a, b, RAMP_W, STREET, z, 0.5, FLOOR_OF[name], steel)
        f, long = frame(a, b, STREET, z), hypot(RING - HALF - RAMP_AT, z - STREET)
        for s in (-1, 1):
            p, q = a + polar(angle + 90, s * RAMP_W / 2), b + polar(angle + 90, s * RAMP_W / 2)
            edge(v, *((p, q, STREET, z) if s < 0 else (q, p, z, STREET)))
            v.tube([(0.3, s * 2.9, -1.6), (long - 0.2, s * 2.9, -1.6)], 0.15, steel, n=6, matrix=f)  # a truss, like a fire escape
            for i in range(10):
                x0, x1 = 0.3 + (long - 0.6) * i / 10, 0.3 + (long - 0.6) * (i + 1) / 10
                v.tube([(x0, s * 2.9, -0.45 if i % 2 else -1.6), (x1, s * 2.9, -1.6 if i % 2 else -0.45)], 0.08, steel, n=5, matrix=f)
        for i in range(5):  # rungs
            mark(v, rect(2.5 + 3.2 * i, 2.75 + 3.2 * i, -2.4, 2.4), faint, f)
    k.static(A + "Floors", v, c)
    for name, mat in (("Red", red), ("Blue", blue), ("White", shell)):  # in the color of the end of the pill they lead onto
        k.static(A + "Cradle" + name, *kit.cradle(PILL_R, GAP / 2 - PILL, mat, trim, length=CRADLE))


# ---------------------------------------------------------------- the buildings under them

def blocks():
    v, c = Mesh(), Mesh()
    for name, (at, z) in ROOFS.items():
        o, top = middle(name), z - SLAB
        whole = hexagon(o, HALF - 0.25)
        if name in PILL_SIDE:  # set back where the pill's round end goes in
            pieces = [(clip(whole, PILL_SIDE[name], HALF - 4.8, o), "")]
        else:
            inward = at + 180
            rear = TUNNEL_TO - RING
            pieces = [(clip(whole, 90, -TUNNEL_W), "tunnel"), (clip(whole, 270, -TUNNEL_W), "tunnel"),
                      (clip(clip(clip(whole, 90, TUNNEL_W), 270, TUNNEL_W), inward, -rear, o), "tunnel")]
        for outline, kind in pieces:
            mats = []
            for a, b in zip(outline, outline[1:] + outline[:1]):
                n = Vector((b[1] - a[1], a[0] - b[0])).normalized()
                inside = kind and (abs(n.y) > 0.99 and abs(abs(a[1]) - TUNNEL_W) < 0.01 or abs(abs(a[0]) - TUNNEL_TO) < 0.01)
                outer = n.dot(o.normalized()) > 0.4  # code pours down on the side away from the street
                mats.append(dark if inside else code_wall if outer else facade)
            block(v, outline, top, LOWEST, [*mats, dark])
            block(c, outline, top, -9.0, facade)
        for h in (-6.0, -14.0, -22.0):  # ledges
            for i, (a, b) in enumerate(zip(whole, whole[1:] + whole[:1])):
                n = Vector((b[1] - a[1], a[0] - b[0])).normalized()
                if n.dot(o.normalized()) < 0.4 and not (name in PILL_SIDE and n.dot(polar(PILL_SIDE[name], 1)) > 0.9) and not (name not in PILL_SIDE and abs(n.x) > 0.99):
                    edge(v, a, b, h, mat=faint)
    for s, z in ((-1, WEST), (1, EAST)):  # the tunnel mouths
        x, top = s * (RING - HALF), z - SLAB
        for y in (-1, 1):
            rbox(v, (x + s * 0.1, y * (TUNNEL_W + 0.45), (top - 6.0) / 2), (0.9, 0.9, top + 6.0), steel, r=0.1)
            for q in range(5):
                v.box((x - s * 0.37, y * (TUNNEL_W + 0.45), -3.6 + 1.2 * q), (0.06, 0.55, 0.5), amber if q % 2 else trim)
            v.tube([(x + s * 0.5, y * (TUNNEL_W - 0.08), 1.2), (s * (TUNNEL_TO - 0.1), y * (TUNNEL_W - 0.08), 1.2)], 0.07, trim, n=6)
            for q in range(8):  # ribs inside
                v.box((x + s * (1.5 + 2.1 * q), y * (TUNNEL_W - 0.06), -2.0), (0.35, 0.12, 8.0), steel)
        v.box((s * (TUNNEL_TO - 0.05), 0, -1), (0.1, 3.4, 4.0), alarm)
    k.static(A + "Blocks", v, c)


def light_rails():
    """Between the street and the tunnels the metro runs on rails of light: nothing holds a car there"""
    v = Mesh()
    low = STREET - 1.2
    for y in (-H + 1.2, 0.0, H - 1.2):  # girders under the street, inside its outline: no car falls onto them
        v.box((0, y, low - 0.9), (2 * END - 1.0, 0.5, 1.8), steel)
        v.box((0, y, low - 1.85), (2 * END - 1.0, 1.2, 0.1), steel)
    for i in range(9):
        v.box((-END + 1.0 + (2 * END - 2.0) * i / 8, 0, low - 0.6), (0.4, 2 * H - 2.6, 1.2), steel)
    for i in range(16):
        v.box((-END + 2.4 * i + 1.0, H - 1.2, low - 1.0), (0.12, 0.6, 0.12), trim)
        v.box((-END + 2.4 * i + 1.0, -H + 1.2, low - 1.0), (0.12, 0.6, 0.12), trim)
    for s in (-1, 1):
        for y in (-0.75, 0.75):
            v.tube([(s * (END + 0.1), y, STREET - 0.05), (s * TUNNEL_TO, y, STREET - 0.05)], 0.07, trim, n=6)
        for i in range(12):
            x = s * (END + 0.8 + 2.0 * i)
            v.box((x, 0, STREET - 0.12), (0.16, 2.0, 0.06), faint)
    for s in (-1, 1):  # the brackets of the warning lights
        v.box((s * (BEACON[0] + 0.35), s * BEACON[1], BEACON[2] - 0.32), (0.75, 0.5, 0.14), steel)
        # the housing the departure signal rises out of
        rbox(v, (s * (BEACON[0] + 0.1), -s * BEACON[1], BEACON[2] + 0.3), (0.8, 0.8, 0.8), dark, r=0.05)
        v.box((s * (BEACON[0] + 0.1), -s * BEACON[1], BEACON[2] + 0.72), (0.6, 0.6, 0.04), amber)
    k.static(A + "LightRails", v)


# ---------------------------------------------------------------- the city around it, out of reach

NORTH_TOWER, SOUTH_TOWER, WEST_TOWER, EAST_TOWER = (0, 66, -8.0), (0, -66, -8.0), (-65, 0, -8.0), (66, 0, -8.0)  # x, y, top: the four landmarks.
# Below -6, where a car is out: one that flies so far never comes to rest on them. All that stands higher is close by, so the vote picture stays close
MAST = 13.0  # m, the platform of the dishes above the east tower
DISHES = [(66.0, -2.4), (66.0, 2.4)]
SPOON = (-65.0, 0.0, -8.0)
NECK = 15.0  # m above the tower, where the spoon bends
GROUND = -34.0


def tower(m, x, y, w, d, top, turn=0.0, far=None):
    """A building far below or beside the arena: windows on its sides, a lit rim on its roof"""
    f = T((x, y, 0)) @ R(d_(turn), 4, "Z")
    outline = [tuple(f @ Vector((px, py, 0)))[:2] for px, py in rect(-w / 2, w / 2, -d / 2, d / 2)]
    block(m, outline, top, GROUND, [facade] * 4 + [dark])
    for a, b in zip(outline, outline[1:] + outline[:1]):
        edge(m, a, b, top, mat=faint)
    if far is not None:
        block(far, outline, top, GROUND, [facade] * 4 + [dark])


def d_(v):
    return radians(v)


def city():
    v, far = Mesh(), Mesh()
    v.box((0, 8, GROUND - 0.5), (270, 316, 1.0), dark)  # the ground, with glowing streets
    for i in range(-6, 7):
        v.box((22.0 * i, 8, GROUND + 0.02), (0.6, 316, 0.06), faint)
        v.box((0, 8 + 24.0 * i, GROUND + 0.04), (270, 0.6, 0.06), faint)
    for (x, y, top), w, dd in ((NORTH_TOWER, 24, 12), (SOUTH_TOWER, 24, 12), (WEST_TOWER, 12, 12), (EAST_TOWER, 12, 12)):
        tower(v, x, y, w, dd, top, far=far)
    gen = np.random.default_rng(7)
    for i in range(30):
        angle = 360 * i / 30 + gen.uniform(-3, 3)
        if min(abs((angle - a + 180) % 360 - 180) for a in (0, 90, 180, 270)) < 8:
            continue  # the landmarks stand there
        r = gen.uniform(72, 120)
        x, y = r * cos(d_(angle)), r * sin(d_(angle))
        w, dd = gen.uniform(12, 22), gen.uniform(12, 22)
        x, y = min(134 - w * 0.75, max(-137 + w * 0.75, x)), min(166 - w * 0.75, max(-150 + w * 0.75, y))
        tower(v, x, y, w, dd, gen.uniform(-28, -9), angle, far)
    k.static(A + "City", v, far=far)


def mast(v):
    """A lattice mast on the east tower, with a platform for the two dishes"""
    x, y, top = EAST_TOWER
    legs = [(x + sx * 2.2, y + sy * 4.0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i, (px, py) in enumerate(legs):
        v.tube([(px, py, top), (px, py, top + MAST)], 0.16, steel, n=6)
        qx, qy = legs[(i + 1) % 4]
        for h in range(4):
            z0, z1 = top + MAST * h / 4, top + MAST * (h + 1) / 4
            v.tube([(px, py, z0), (qx, qy, z1)], 0.07, steel, n=5)
    rbox(v, (x, y, top + MAST - 0.2), (6.0, 9.6, 0.4), steel, r=0.08)
    for s in (-1, 1):
        v.tube([(x + s * 3.0, y - 4.8, top + MAST + 1.0), (x + s * 3.0, y + 4.8, top + MAST + 1.0)], 0.05, trim, n=5)
    v.ball((x, y + 4.4, top + MAST + 0.3), 0.25, alarm, n=8)


CURTAINS = []  # (model, x, y, turn, scale) of the curtains close by, put in arena()


def rain():
    """Curtains of falling code: a ring around the arena (59-64 m out, never across a road) and, far below, more that pour into the deep.
    The ring is three sheets put many times: every one is its own object, so the vote picture can come close"""
    for name, mat in zip(("Slow", "Mid", "Fast"), RAIN):
        v = Mesh()
        v.box((0, 0, 30), (0.06, 12, 60), mat, uv=12.0)
        k.static(A + "Curtain" + name, v)
    gen = np.random.default_rng(11)
    for i in range(18):
        angle = 360 * i / 18 + 10 + gen.uniform(-3, 3)
        if min(abs((angle - a + 180) % 360 - 180) for a in (0, 90, 180, 270)) < 14 or 215 < angle < 285:
            continue  # leave the landmarks free, and the side the vote picture looks from
        r = gen.uniform(59, 64)
        CURTAINS.append((A + "Curtain" + ("Slow", "Mid", "Fast")[i % 3], r * cos(d_(angle)), r * sin(d_(angle)), angle, round(gen.uniform(0.9, 1.3), 2)))
    deep = Mesh()
    for i in range(26):
        angle, r, w = 360 * i / 26 + gen.uniform(-4, 4), gen.uniform(88, 122), gen.uniform(14, 24)
        x, y = min(130, max(-133, r * cos(d_(angle)))), min(162, max(-146, r * sin(d_(angle))))
        deep.box((0, 0, 0), (0.06, w, -6.0 - GROUND), RAIN[i % 3], matrix=T((x, y, (GROUND - 6.0) / 2)) @ R(d_(angle), 4, "Z"), uv=12.0)
    k.static(A + "Deep", deep)  # all of it below -4: the vote picture doesn't have to show it whole


def cone(m, r0, r1, long, matrix, n=14):
    """A beam of light along +z of matrix: open rings that fade out, so no lid shows at its end"""
    for i, mat in enumerate(BEAMS):
        z0, z1 = long * i / len(BEAMS), long * (i + 1) / len(BEAMS)
        verts = [((r0 + (r1 - r0) * z / long) * cos(2 * pi * j / n), (r0 + (r1 - r0) * z / long) * sin(2 * pi * j / n), z) for z in (z0, z1) for j in range(n)]
        m.add(verts, [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)], mat, matrix=matrix)


def neon(m, points, mat, radius=0.16, closed=True):
    m.tube(list(points) + ([points[0], points[1]] if closed else []), radius, mat, n=6)


def ellipse(cx, cz, rx, rz, n=28, y=0.0, a0=0.0, a1=360.0):
    return [Vector((cx + rx * cos(d_(a0 + (a1 - a0) * i / n)), y, cz + rz * sin(d_(a0 + (a1 - a0) * i / n)))) for i in range(n + (a1 - a0 < 360))]


def billboard(m, x, y, top, width, height, facing, L=10.0):
    """A dark panel on two legs on a tower, its front looks to facing (degrees). Returns the matrix of its front: x to the right, z up, -y out"""
    f = T((x, y, top)) @ R(d_(facing + 90), 4, "Z")
    for s in (-1, 1):
        rbox(m, (s * width * 0.3, 1.0, L / 2), (0.8, 0.8, L), steel, matrix=f)
        for q in (-1, 1):
            m.tube([(s * width * 0.3 + q * 2.4, 1.0, 0.0), (s * width * 0.3, 1.0, L * 0.6)], 0.1, steel, n=5, matrix=f)
    rbox(m, (0, 0.6, L + height / 2), (width, 0.8, height), dark, r=0.15, matrix=f)
    m.box((0, 1.03, L + height / 2), (width - 0.5, 0.06, height - 0.5), plates, matrix=f, uv=6.0)  # its back
    neon(m, [f @ Vector((sx * (width / 2 - 0.5), 0.15, L + height / 2 + sz * (height / 2 - 0.5))) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))], trim, 0.12)
    m.tube([(-width / 2 + 0.6, -0.2, L - 0.8), (width / 2 - 0.6, -0.2, L - 0.8)], 0.06, steel, n=5, matrix=f)  # the catwalk's rail
    for i in range(10):
        m.tube([(-width / 2 + width * (i + 0.5) / 10, -0.2, L - 0.8), (-width / 2 + width * (i + 0.5) / 10, 0.3, L - 0.1)], 0.05, steel, n=5, matrix=f)
        m.ball((-width / 2 + width * (i + 0.5) / 10, 0.2, L - 0.15), 0.18, white, n=6, matrix=f)
    return f @ T((0, 0, L + height / 2))


def signs():
    """The glasses (north), the keyhole (south) and the handle of the spoon (west)"""
    v = Mesh()
    f = billboard(v, NORTH_TOWER[0], NORTH_TOWER[1] - 2, NORTH_TOWER[2], 44, 18, 270, 9.0) @ M.Diagonal((1.22, 1, 1.22, 1))
    for s in (-1, 1):  # round dark glasses
        lens = [Vector((s * 6.4 + 4.6 * cos(d_(a)), 0.0, 4.4 * sin(d_(a)))) for a in range(0, 360, 12)]
        v.loft([[(p.x, y, p.z) for p in lens] for y in (0.1, -0.15)], gloss, matrix=f)
        neon(v, [f @ Vector((p.x * 1.0 + (p.x - s * 6.4) * 0.06, -0.3, p.z * 1.06)) for p in lens], trim, 0.22)
        v.tube([f @ Vector((s * 6.4 - 2.6, -0.25, 1.8)), f @ Vector((s * 6.4 - 0.6, -0.25, 2.9))], 0.14, white, n=6)  # a glint
        v.tube([f @ Vector((s * 6.4 - 2.9, -0.25, 0.7)), f @ Vector((s * 6.4 - 2.3, -0.25, 1.1))], 0.14, white, n=6)
        v.tube([f @ Vector((s * 11.3, -0.3, 1.8)), f @ Vector((s * 16.2, -0.3, 2.6)), f @ Vector((s * 16.8, -0.3, 1.2))], 0.22, trim, n=6)  # the temples
    v.tube([f @ p for p in ellipse(0, 1.3, 1.45, 1.1, 10, -0.3, 20, 160)], 0.22, trim, n=6)  # the bridge
    for i in range(14):  # a falling row of glyph-like dashes under the glasses
        v.box((-13 + 2 * i, -0.25, -5.6 + 0.4 * (i % 3)), (0.9, 0.1, 0.22), trim if i % 4 else white, matrix=f)
    k.static(A + "Glasses", v)
    v = Mesh()
    f = billboard(v, SOUTH_TOWER[0], SOUTH_TOWER[1] + 2, SOUTH_TOWER[2], 30, 16, 90)
    # a keyhole of our own with an invented glyph in it, in neon
    hole = [Vector((3.2 * cos(d_(q)), -0.3, 2.2 + 3.2 * sin(d_(q)))) for q in range(-60, 241, 15)] + [Vector((-3.0, -0.3, -6.0)), Vector((3.0, -0.3, -6.0))]
    v.loft([[(3.0 * cos(d_(q)), y, 2.2 + 3.0 * sin(d_(q))) for q in range(0, 360, 15)] for y in (0.15, -0.12)], gloss, matrix=f)
    v.loft([[(x, y, z) for x, z in ((-1.5, 0.0), (-2.8, -5.8), (2.8, -5.8), (1.5, 0.0))] for y in (0.15, -0.16)], gloss, matrix=f)
    neon(v, [f @ p for p in hole], trim, 0.24)
    for stroke in (((0, 4.2), (0, -4.6)), ((-1.5, 3.0), (0, 1.8), (1.5, 3.0)), ((-1.4, -1.4), (1.3, -1.4), (1.3, -3.1)), ((-1.2, 0.4), (-1.2, -0.6))):
        v.tube([f @ Vector((x, -0.45, z)) for x, z in stroke], 0.2, white, n=6)
    v.ball(f @ Vector((0.9, -0.45, 0.2)), 0.3, white, n=8)
    gen = np.random.default_rng(5)
    for side in (-1, 1):  # columns of dashes beside it, like code
        for col in range(4):
            x = side * (6.0 + 1.8 * col)
            for row in range(int(gen.integers(3, 7))):
                v.box((x, -0.25, 5.8 - 1.1 * row - 0.5 * col), (0.9, 0.1, 0.24), white if row == 0 else trim, matrix=f)
    k.static(A + "Keyhole", v)
    v = Mesh()
    # the spoon's handle: a long blade on the west tower, its bowl is a decor part that bends at the neck
    x, y, top = SPOON
    rbox(v, (x, y, top + 0.6), (3.6, 3.6, 1.2), steel, r=0.2)
    v.loft([[(x + px * 0.6, y + w * cos(d_(a)), top + 1.0 + z) for a in range(0, 360, 30) for px in [sin(d_(a))]]
            for z, w in ((0, 1.3), (5, 1.0), (10, 0.75), (NECK - 1.4, 0.6), (NECK, 0.8))], spoon_mat)
    k.static(A + "Handle", v)
    v = Mesh()
    mast(v)
    k.static(A + "Mast", v)


def booth(m, c, f):
    """A phone box, 1.3 x 1.3 x 2.7, standing on the floor at the origin of f. It rings: light only, no sound"""
    rbox(m, (0, 0, 1.35), (1.3, 1.3, 2.7), dark, r=0.06, matrix=f)
    for turn in range(4):
        g = f @ R(d_(90 * turn), 4, "Z")
        for z in (0.95, 1.55, 2.1):
            m.box((0.655, 0, z), (0.03, 0.9, 0.48), glass, matrix=g)
        m.box((0.66, 0, 2.52), (0.03, 0.9, 0.2), white, matrix=g)
    m.box((0, 0, 2.56), (1.0, 1.0, 0.04), white, matrix=f)
    rbox(m, (-0.4, 0, 1.3), (0.4, 0.35, 0.5), gloss, matrix=f)
    m.box((-0.18, 0, 1.45), (0.04, 0.12, 0.3), alarm, matrix=f)
    c.box((0, 0, 1.3), (1.3, 1.3, 2.8), steel, matrix=f)


def roof_stuff():
    """Solid things at the outer edges of the roofs, set right on the edge so no car wedges behind them"""
    v, c = Mesh(), Mesh()
    o, z = middle("W"), WEST
    booth(v, c, T((o.x - HALF + 0.66, o.y, z)))  # between the two spawns, not behind one
    for name in ("E", "NE", "SW"):  # water tanks on solid bases, between the two spawns of the roof
        o, z, at = middle(name), ROOFS[name][1], ROOFS[name][0]
        p = o + polar(at, HALF - 1.6)
        f = T((p.x, p.y, z))
        rbox(v, (0, 0, 0.5), (3.2, 3.2, 1.0), steel, r=0.1, matrix=f)
        v.lathe([(1.5, 1.0), (1.5, 4.4), (1.25, 4.9), (0.2, 5.3)], [dark, dark, dark, steel, steel], n=20, matrix=f)
        for h in (1.8, 3.0, 4.2):
            looks.annulus(v, 1.49, 1.56, h, h + 0.08, trim, n=20, matrix=f)
        c.box((0, 0, 0.45), (3.2, 3.2, 1.1), steel, matrix=f)
        c.lathe([(1.5, 0.95), (1.5, 4.4), (0.4, 5.2)], steel, n=10, matrix=f)
    k.static(A + "RoofStuff", v, c)


# ---------------------------------------------------------------- decor parts: they move, no car reaches them

def heli():
    """A helicopter that circles the arena, its nose to +y (where a turntable carries it), its searchlight on the roofs"""
    v, far = Mesh(), Mesh()
    v.loft([[(rx * cos(d_(a)), y, z + rz * sin(d_(a))) for a in range(0, 360, 30)] for y, rx, rz, z in
            ((-2.6, 0.45, 0.5, 0.4), (-1.2, 1.2, 1.2, 0.1), (1.0, 1.4, 1.4, 0.0), (2.6, 1.1, 1.1, -0.1), (3.6, 0.4, 0.5, -0.2))], gloss)
    v.loft([[(0.95 * cos(d_(a)), y, 0.2 + 0.95 * sin(d_(a))) for a in range(-80, 100, 20)] + [(0.0, y, -0.2)] for y in (1.0, 3.3)], glass)
    v.tube([(0, -2.4, 0.4), (0, -8.0, 0.9)], [0.45, 0.2], gloss, n=8)
    v.box((0, -8.0, 1.6), (0.15, 1.2, 1.6), gloss)
    v.lathe([(1.0, -0.03), (1.0, 0.03)], blur, n=16, matrix=T((0.3, -8.0, 1.2)) @ R(d_(90), 4, "Y"))
    for s in (-1, 1):  # skids
        v.tube([(s * 1.1, -1.8, -1.6), (s * 1.1, 2.4, -1.6), (s * 1.1, 2.9, -1.3)], 0.08, steel, n=5)
        for y in (-1.0, 1.6):
            v.tube([(s * 1.1, y, -1.6), (s * 0.7, y, -0.8)], 0.07, steel, n=5)
    v.lathe([(0.25, 1.4), (0.25, 1.9)], steel, n=8)
    v.lathe([(6.0, 1.95), (6.0, 2.0)], blur, n=32)  # the rotor, a blur
    for a in (20, 110):
        v.box((0, 0, 1.97), (12.0, 0.35, 0.05), gloss, matrix=R(d_(a), 4, "Z"))
    v.ball((1.45, 0.5, 0.0), 0.12, trim, n=6)
    v.ball((-1.45, 0.5, 0.0), 0.12, alarm, n=6)
    v.ball((0, -8.1, 2.45), 0.12, white, n=6)
    cone(v, 0.3, 4.5, 18.0, T((0, 3.2, -1.2)) @ R(d_(210), 4, "Y"))  # the searchlight, down and inwards
    far.box((0, 0, 0), (2.6, 7, 2.6), gloss)
    far.lathe([(6.0, 1.95), (6.0, 2.0)], blur, n=12)
    k.decor(A + "Heli", v, far=far)


def spoon_bowl():
    """The bowl of the spoon above its neck (the origin), the hollow to +x: it swings to the sides, the spoon bends"""
    v = Mesh()
    v.tube([(0, 0, -0.3), (0, 0, 1.6)], [0.7, 0.9], spoon_mat, n=10)
    v.ball((0, 0, 6.2), 1.0, spoon_mat, n=20, scale=(0.5, 3.4, 5.0))
    v.ball((0.3, 0, 6.2), 1.0, chrome, n=20, scale=(0.3, 3.0, 4.5))
    k.decor(A + "Spoon", v)


def cube():
    """A cube of light that floats and sinks"""
    v, far = Mesh(), Mesh()
    s = 1.6
    v.box((0, 0, 0), (2 * s - 0.1, 2 * s - 0.1, 2 * s - 0.1), glass)
    for a in range(3):
        for p in (-1, 1):
            for q in (-1, 1):
                e = [0, 0, 0]
                e[(a + 1) % 3], e[(a + 2) % 3] = p * s, q * s
                b, c = list(e), list(e)
                b[a], c[a] = -s - 0.09, s + 0.09
                v.tube([b, c], 0.09, trim, n=5)
    for i in range(5):
        v.box((0, -s + 0.02, -1.0 + 0.5 * i), (1.6 - 0.25 * (i % 3), 0.04, 0.16), white)
    far.box((0, 0, 0), (2 * s, 2 * s, 2 * s), faint)
    k.decor(A + "Cube", v, far=far)


def dish():
    """A satellite dish that turns slowly, its origin on the roof"""
    v = Mesh()
    v.lathe([(0.5, 0), (0.35, 0.6), (0.2, 3.0)], steel, n=10)
    f = T((0, 0, 3.2)) @ R(d_(55), 4, "Y")
    v.lathe([(0.3, -0.2), (1.2, 0.05), (2.2, 0.35), (2.9, 0.75), (2.9, 0.82), (2.2, 0.45), (1.2, 0.15), (0.3, -0.1)], [white] * 3 + [trim] + [steel] * 5, n=24, matrix=f)
    for a in (0, 120, 240):
        v.tube([f @ Vector((2.6 * cos(d_(a)), 2.6 * sin(d_(a)), 0.7)), f @ Vector((0, 0, 3.0))], 0.05, steel, n=5)
    v.ball(f @ Vector((0, 0, 3.0)), 0.3, alarm, n=8)
    k.decor(A + "Dish", v)


def signal():
    """The departure signal: hidden in its housing, it rises and shines 3 s before the metro leaves that tunnel, until it has passed"""
    v = Mesh()
    v.tube([(0, 0, 0.0), (0, 0, 0.5)], 0.06, steel, n=6)
    rbox(v, (0, 0, 0.42), (0.36, 0.36, 0.3), alarm, r=0.05)
    v.ball((0, 0, 0.62), 0.12, white, n=8)
    for s in (-1, 1):
        cone(v, 0.12, 1.0, 3.5, T((0, 0, 0.42)) @ R(d_(90 * s), 4, "Y"))
    k.decor(A + "Signal", v)


def beacon():
    """A rotating warning light at a tunnel mouth: the metro is coming. Two beams turn with it"""
    v = Mesh()
    v.lathe([(0.32, -0.25), (0.32, 0.05), (0.26, 0.4), (0.05, 0.5)], [steel, amber, amber, amber, amber], n=14)
    for s in (-1, 1):
        cone(v, 0.15, 1.4, 5.0, T((0, 0, 0.2)) @ R(d_(90 * s), 4, "Y"))
    k.decor(A + "Beacon", v)


# ---------------------------------------------------------------- what moves and cars touch

def pill_collision(m, r, half, mat, n=36, rings=5, inner=9):
    """Like kit.drum, but its corners lie so far out that the drum is on average as high as the cradle (which lies kit's 8 mm up), and its
    round ends are split by a ring at half the radius: no triangle longer than 4 m, cars don't sink into them. 200 corners"""
    big = (r + 0.008) * 2 / (1 + cos(pi / n))
    xs = [-half + 2 * half * i / (rings - 1) for i in range(rings)]
    verts = [(x, big * cos(2 * pi * j / n), big * sin(2 * pi * j / n)) for x in xs for j in range(n)]
    out = lambda i, j: i * n + j % n  # noqa: E731
    faces = [(out(i, j), out(i, j + 1), out(i + 1, j + 1), out(i + 1, j)) for i in range(rings - 1) for j in range(n)]
    step = n // inner
    for x, i, turn in ((xs[0], 0, 1), (xs[-1], rings - 1, -1)):
        centre = len(verts)
        verts.append((x, 0.0, 0.0))
        ring = len(verts)
        verts += [(x, big / 2 * cos(2 * pi * q / inner), big / 2 * sin(2 * pi * q / inner)) for q in range(inner)]
        for q in range(inner):
            a, b = ring + q, ring + (q + 1) % inner
            faces.append((centre, b, a)[::turn])
            faces.append(tuple([b] + [out(i, step * q + s) for s in range(step, -1, -1)] + [a])[::turn])
    m.add(verts, faces, mat)


def pill(name, mat):
    """A capsule along x: half in color, half white. Its round ends go in under the roofs"""
    v, c = Mesh(), Mesh()
    r, dome = PILL_R, 3.6
    ring = [(sin(pi / 2 * i / 8), cos(pi / 2 * i / 8)) for i in range(8)]
    right = [(r, 0.0), (r, PILL)] + [(r * cos(pi / 2 * i / 8), PILL + dome * sin(pi / 2 * i / 8)) for i in range(1, 8)] + [(0.05, PILL + dome)]
    del ring
    v.lathe([(q - 0.012, x) for q, x in right], shell, n=64, matrix=ALONG_X)
    v.lathe([(q, x) for q, x in right], mat, n=64, matrix=R(d(-90), 4, "Y"))
    looks.revolve(v, [(r - 0.2, -0.12), (r + 0.012, -0.12), (r + 0.012, 0.12), (r - 0.2, 0.12)], white, n=64, matrix=ALONG_X)
    for q in range(6):  # dents and prints, so one sees it turn
        turn = R(q * pi / 3, 4, "X")
        for x, m in ((-3.6, white), (3.6, mat)):
            v.box((x, 0, r - 0.03), (3.6, 0.32, 0.08), m, matrix=turn)
    pill_collision(c, r, PILL, mat)
    k.prop("sumo_film_code_" + name, f"Code Rain {name} pill", v, c, ground="asphalt_wet", friction=0.6, rolls=True)


def grid_box(m, x0, x1, y0, y1, z0, z1, n, mat):
    """Collision of a box with n = (x, y, z) squares on its sides"""
    size, low = (x1 - x0, y1 - y0, z1 - z0), (x0, y0, z0)
    ids, verts, faces = {}, [], []

    def at(*i):
        if i not in ids:
            ids[i] = len(verts)
            verts.append(tuple(low[a] + size[a] * i[a] / n[a] for a in range(3)))
        return ids[i]
    for a in range(3):
        b, e = (a + 1) % 3, (a + 2) % 3
        for q in (0, n[a]):
            for i in range(n[b]):
                for j in range(n[e]):
                    square = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [0, 0, 0]
                        p[a], p[b], p[e] = q, i + di, j + dj
                        square.append(at(*p))
                    faces.append(tuple(square if q else square[::-1]))
    m.add(verts, faces, mat)


def train():
    """The metro, along x with its origin on the ground in the middle. The same at both ends, for it goes both ways"""
    v, c = Mesh(), Mesh()
    lx, ly, lz = (s / 2 for s in TRAIN)
    v.loft([[(x, y, z) for y, z in ((-ly + 0.1, 0.35), (ly - 0.1, 0.35), (ly, 0.6), (ly, lz * 1.55), (ly - 0.45, 2 * lz), (-ly + 0.45, 2 * lz), (-ly, lz * 1.55), (-ly, 0.6))]
            for x in (-lx + 0.3, lx - 0.3)], steel)
    v.box((0, 0, 0.22), (12.6, 2.5, 0.4), dark)
    for s in (-1, 1):
        v.box((0, s * ly, 0.75), (12.8, 0.05, 0.22), trim)
        for q in range(6):  # windows and doors
            x = -5.3 + 2.12 * q
            if q in (1, 4):
                for w in (-0.4, 0.4):
                    v.box((x + w, s * ly, 1.32), (0.74, 0.06, 1.7), chrome)
                    v.box((x + w, s * (ly + 0.01), 1.6), (0.46, 0.08, 0.8), white)
            else:
                v.box((x, s * ly, 1.58), (1.7, 0.06, 0.85), white)
                v.box((x, s * (ly + 0.01), 1.58), (0.08, 0.08, 0.85), dark)
        # the nose
        rbox(v, (s * (lx - 0.2), 0, 1.45), (0.4, 2.9, 2.3), dark, r=0.12)
        v.box((s * lx, 0, 1.75), (0.06, 2.3, 0.85), gloss)
        v.box((s * lx, 0, 2.42), (0.08, 1.7, 0.3), amber)
        for w in (-0.95, 0.95):
            v.lathe([(0.3, 0), (0.3, 0.08), (0.2, 0.12)], [chrome, white, white, white], n=16, matrix=T((s * (lx - 0.02), w, 1.02)) @ R(d(90 * s), 4, "Y"))
            cone(v, 0.25, 1.5, 9.0, T((s * lx, w * 1.0, 1.02)) @ R(d(92 * s), 4, "Y"))  # its light, so one sees it come
        rbox(v, (s * (lx - 0.12), 0, 0.5), (0.3, 2.95, 0.55), rubber, r=0.1)  # the pad in front
        for q in range(5):
            v.prism([(-1.35 + 0.6 * q, 0.3), (-1.1 + 0.6 * q, 0.3), (-0.85 + 0.6 * q, 0.7), (-1.1 + 0.6 * q, 0.7)], 0.05, amber, matrix=T((s * (lx + 0.02), 0, 0)) @ R(d(90), 4, "Z"))
        rbox(v, (s * 3.6, 0, 2 * lz - 0.04), (2.6, 1.5, 0.16), dark, r=0.04)
        for q in (-1, 1):
            v.lathe([(0.42, -0.1), (0.42, 0.1)], dark, n=14, matrix=T((s * 4.6 + q * 0.7, 0, 0.42)) @ R(d(90), 4, "X"))
    grid_box(c, -lx, lx, -ly, ly, 0.0, 2 * lz, (6, 2, 2), steel)
    k.prop("sumo_film_code_metro", "Code Rain metro", v, c, ground="metal", friction=0.4)


def launch_pad():
    """Its top at z = 0, it strikes along +x and up. Front and back lean that way, so the slit around it never changes"""
    v, c = Mesh(), Mesh()
    h, cot = PAD / 2, 1 / tan(d(PITCH))
    grid_box(c, -h, h, -h, h, -PAD_DEEP, 0.0, (3, 3, 1), dark)  # every side in squares of 1.7 m, also below
    band = (PAD_DEEP - 0.3) / 8
    for i in range(8):  # warning bands around it, they show when it springs up
        v.box((0, 0, -0.3 - band * (i + 0.5)), (PAD, PAD, band), amber if i % 2 else dark)
    looks.plate(v, rect(-h, h, -h, h), 0.0, 0.3, plates, dark, trim=trim, width=0.3, band=0.2)
    c_ = chevron(1.7, 3.4, 1.6, 1.1)
    for x in (0, -1.7):
        flat_ = T((x, 0, 0))
        mark(v, c_[:4], amber, flat_)
        mark(v, [c_[3], c_[4], c_[5], c_[0]], amber, flat_)
    for m in (v, c):
        for p in m.bm.verts:
            p.co.x += min(0.0, p.co.z) * cot
    k.prop("sumo_film_code_pad", "Code Rain launch pad", v, c, ground="asphalt", friction=0.8)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=6)
    kit.gravity(a, (0, 0, 20), (260, 260, 90), -4)
    a.put(A + "Floors", 0, 0)
    a.put(A + "Blocks", 0, 0)
    a.put(A + "LightRails", 0, 0, solid=False)
    a.put(A + "RoofStuff", 0, 0)
    for name in ("City", "Deep", "Glasses", "Keyhole", "Handle", "Mast"):
        a.put(A + name, 0, 0, solid=False)
    for name, x, y, turn, scale in CURTAINS:
        a.put(name, x, y, GROUND, turn=turn, scale=scale, solid=False)
    pale = (0.55, 1.0, 0.68)
    for s in (-1, 1):
        a.light(10 * s, 0, STREET + 11, pale, 10, 40)
        a.light(*polar(90 - 30 * s, 19), STREET + 11, pale, 9, 38)  # the docks
        a.light(24 * s, 0, 9, (0.9, 0.75, 0.35), 8, 35)  # the tunnel mouths
    a.light(0, RING * sin(d(60)), NORTH + 11, (1.0, 0.2, 0.15), 10, 40)
    a.light(0, -RING * sin(d(60)), SOUTH + 11, (0.25, 0.4, 1.0), 10, 40)
    for name, turn in PILL_SIDE.items():
        o = middle(name) + polar(turn, HALF)
        a.put(A + "Cradle" + ("White" if turn else "Red" if name[0] == "N" else "Blue"), *o, ROOFS[name][1], turn=turn + 180)
    for name, (at, z) in ROOFS.items():
        o = middle(name)
        for s in (-1, 1):
            if name in ("W", "E"):
                p = o + polar(at + 90, 6.5 * s) + polar(at, 2.5)
            else:
                p = o + polar(at + 90, 5.5 * s) + polar(at, 5.0)
            a.spawn(*p, degrees(atan2(-p.y, -p.x)), z)
        a.light(*(o + polar(at, 2)), z + 11, (0.55, 1.0, 0.68), 10, 42)
    for name, away, z in (("W", -1, WEST), ("E", 1, EAST), ("NW", 3, NORTH), ("NE", 1, NORTH), ("SW", 3, SOUTH), ("SE", 1, SOUTH)):
        a.goal(*(middle(name) + polar(ROOFS[name][0], away)), z)
    a.goal(0, 0, STREET)
    a.goal(13, -3.6, STREET)
    a.goal(-13, 3.6, STREET)
    a.goal(*(middle("NE") + polar(100, 8.5)), NORTH)
    a.goal(*(middle("SW") + polar(280, 8.5)), SOUTH)
    return a


def parts():
    out = [dict(type="roll", model="sumo_film_code_" + name, position=kit.world(0, s * RING * sin(d(60)), z + kit.drum_rise(PILL_R) - PILL_R), heading=0,
                startAngle=0, speedStart=0.1 * s, speedEnd=0.12 * s, speedUpTime=120, reach=9) for name, s, z in (("red", 1, NORTH), ("blue", -1, SOUTH))]
    out.append(dict(type="slide", model="sumo_film_code_metro", position=kit.world(-TRAIN_AT, 0, STREET + 0.15), heading=0, travel=2 * TRAIN_AT, wait=WAIT, move=MOVE, phase=0, reach=9))
    for angle, phase in ((60, 0), (240, 3.9)):
        out.append(dict(type="punch", model="sumo_film_code_pad", position=kit.world(*polar(angle, PAD_AT), STREET), heading=angle, pitch=PITCH, travel=2.0, windup=0.12,
                        wait=3.6, warn=1.3, out=0.4, hold=0.5, back=2.0, phase=phase, warnSound="zap", hitSound="boing", reach=5, joint=kit.JOINT))
    out.append(kit.decor(A + "Heli", type="turntable", position=kit.world(0, 0, 28), startAngle=40, speedStart=0.12, speedEnd=0.12, speedUpTime=10, offset=[52, 0, 0]))
    out.append(kit.decor(A + "Spoon", type="swing", position=kit.world(SPOON[0], SPOON[1], SPOON[2] + 1.0 + NECK), heading=0, angle=32, period=7.0, phase=0))
    for i, (angle, r, z, phase) in enumerate(((30, 63, -7, 0), (90, 62, -4, 2.5), (150, 64, -9, 5), (210, 63, -5, 1.5), (270, 62, -8, 4), (330, 64, -6, 6.5))):
        out.append(kit.decor(A + "Cube", type="lift", position=kit.world(*polar(angle, r), z), travel=5.0 + i % 3, wait=1.5, move=4.5, phase=phase))
    for i, (x, y) in enumerate(DISHES):
        out.append(kit.decor(A + "Dish", type="turntable", position=kit.world(x, y, EAST_TOWER[2] + MAST), startAngle=120 * i, speedStart=0.18 - 0.4 * i, speedEnd=0.18 - 0.4 * i, speedUpTime=10))
    for s in (-1, 1):
        out.append(kit.decor(A + "Beacon", type="turntable", position=kit.world(s * BEACON[0], s * BEACON[1], BEACON[2]), startAngle=0, speedStart=1.5, speedEnd=1.5, speedUpTime=2))
    cycle = 2 * (WAIT + MOVE)
    for s, leaves in ((-1, WAIT), (1, cycle / 2 + WAIT)):  # leaves: when the metro leaves the tunnel on that side
        wait, move = 11.0, cycle / 2 - 11.0
        shown = wait + move * 2 / 3  # from then on (in its own time) the signal stands out of its housing
        out.append(kit.decor(A + "Signal", type="lift", position=kit.world(s * (BEACON[0] + 0.1), -s * BEACON[1], BEACON[2] - 0.12), travel=1.2,
                             wait=wait, move=move, phase=round((shown - (leaves - 3.0)) % cycle, 3)))
    return out


floors()
blocks()
light_rails()
city()
rain()
signs()
roof_stuff()
heli()
spoon_bowl()
cube()
dish()
beacon()
signal()
pill("red", red)
pill("blue", blue)
train()
launch_pad()
k.save(arena(), parts(), safezone=50, environment={"theme": "night"})
