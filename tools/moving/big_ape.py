"""Makes the arena BigApe: a giant ape, 30 m tall, clings to the spire of an art deco skyscraper at night and pounds its roof, biplanes all around.

Run from the repo root: blender -b --factory-startup --python tools/moving/big_ape.py

    B . . . . . . . . . . B      B  balconies on the corners, over short bridges, an eagle on each, floor at 0
      . . . . . . . . . .        .  the low terrace around the tower, art deco tiles, floor at 0
      . L L / / / / / / .        L  landings of the high terrace, floor at 6; / the ramps up to them, along the tower, 12 deg at most
      . w w F  (A) . . e .       w e  the high terrace, the tower's roof, floor at 6. (A) the ape, on a plinth of 1.5 m, the spire behind him
    P . w C w  (A) . . e U .     F  his fists: one holds on to the spire's ring while the other pounds the roof
      . w w F  (A) . . e .       C  a revolving searchlight with a girder that sweeps the west wing
      . / / / / / / L L .        U  a window cleaner's lift between the low terrace and the east wing
      . . . . . . . . . .        P  a biplane on a long wire from the airship, it dives over the west terrace
    B . . . . . . . . . . B      spawns: along the east side, facing the ape
Short ways with a risk: over the roof past the fists, or up the lift. The long safe way: down a ramp, round the low terrace, up the other.
"""
import sys
from math import asin, cos, degrees, hypot, pi, radians, sin, sqrt, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, cloud, noise, rbox, tint  # noqa: E402

A = "BigApe_"
k = kit.Kit("BigApe")
rng = np.random.default_rng(1933)
LOW, HIGH = 0.0, 6.0  # m, the floors
O, CUT = 38.0, 12.0  # m, half the low terrace and how much its corners are cut off
HX, HY = 22.0, 16.0  # m, half the high terrace (the tower's roof)
RW = 8.4  # m, the band along the tower north and south with a ramp and a landing
YR = HY + RW
BOTTOM = -2.0  # m, how deep the collision of the floors goes
PIT = (22.0, 30.0, -4.0, 4.0)  # the lift's shaft in the low terrace
LIFT_X, LIFT_HALF, LIFT_DEEP = 26.0, 3.96, 8.0
PLINTH, PLINTH_TOP = (-5.5, 7.0, -6.0, 6.0), 7.5  # where the ape crouches
G, TR = tan(radians(11.5)), 4.0  # the slope of the ramps, and how long it takes to get there at both ends
RISE_T = G * TR / 2
MID = (HIGH - 2 * RISE_T) / G
RAMP_L = 2 * TR + MID
X_TOP = -4.0  # where the north ramp meets its landing, it goes down to the east
STEPS = [i * 0.5 for i in range(9)] + [TR + MID + i * 0.5 for i in range(9)]


def drop(s):
    if s <= TR:
        return G * s * s / (2 * TR)
    if s <= TR + MID:
        return RISE_T + G * (s - TR)
    t = RAMP_L - s
    return HIGH - G * t * t / (2 * TR)


PROFILE = [(round(X_TOP + s, 4), round(HIGH - drop(s), 4)) for s in STEPS]
X_END = PROFILE[-1][0]
HINGE = (0.4, 6.0, 21.5)  # the north shoulder, the south one is mirrored
ARM, FIST = 14.7, 2.1  # m from the shoulder to the middle of the fist, and half the fist
UP, WINDUP = 94.0, 12  # degrees: the fist is at the ring around the spire, and how far it goes back from there as a warning
DOWN = -degrees(asin((HINGE[2] - HIGH - 0.4 - FIST) / ARM))  # it hangs 0.4 m above the roof when it lands
FIST_AT = HINGE[1] + ARM * cos(radians(DOWN))  # y where it lands
RING_Z = HINGE[2] + ARM * sin(radians(UP))  # the ring he holds on to
BEAT = 18.0  # s from pound to pound of one fist, the other one is half of that later
CRANE, CRANE_R = (-15.5, 0.0), 7.0
LANE = -31.0  # x of the diving biplane: nearer to the open edge than to the wall
PIVOT = (LANE, 0.0, 42.2)  # under the airship's gondola: the biplane's wire
WIRE = PIVOT[2] - 1.5  # m from there to the middle of the plane's body
SWING = 28.0  # degrees to each side
SX = -2.9  # x of the spire
SOUTH = R(pi, 4, "Z")
U0 = (O - CUT / 2) * sqrt(2)  # m along the diagonal to the middle of a cut corner
U1 = U0 + 4.0  # where a balcony begins


def d(v):
    return radians(v)


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def turned(points, q):
    c, s = cos(d(q)), sin(d(q))
    return [(round(u * c - v * s, 4), round(u * s + v * c, 4)) for u, v in points]


def flipped(points):
    return [(-x, -y) for x, y in points]


# ---------------------------------------------------------------- textures: 7 pictures

def flat(v, steps=40):
    return np.round(np.clip(v, 0, 1) * steps) / steps


def grout():
    return looks.groove(X, 4, 0.025) * looks.groove(Y, 4, 0.025)


def deco():
    """Terrazzo, 4 x 4 tiles: a green diamond inlaid in brass in each, black squares where four tiles meet"""
    g = grout()
    u, v = (X * 4) % 1 - 0.5, (Y * 4) % 1 - 0.5
    dist = np.abs(u) + np.abs(v)
    speck = noise(200) * 0.5 + noise(90) * 0.5
    rgb = tint(0.72 + 0.2 * speck + 0.08 * cloud(3), (0.86, 0.79, 0.64))
    rgb = np.where((dist < 0.22)[..., None], tint(0.6 + 0.4 * speck, (0.06, 0.2, 0.15)), rgb)
    rgb = np.where(((dist > 0.26) & (dist < 0.31))[..., None], tint(0.85 + 0.2 * speck, (0.8, 0.56, 0.2)), rgb)
    rgb = np.where(((np.abs(u) > 0.4) & (np.abs(v) > 0.4))[..., None], tint(0.5 + 0.5 * speck, (0.08, 0.07, 0.07)), rgb)
    return flat(looks.mix(rgb, (0.22, 0.2, 0.17), 1 - g), 40)


def crown():
    """Black and gold sunbursts around every other place where four tiles meet"""
    g = grout()
    cu, cv = (X * 2) % 1 - 0.5, (Y * 2) % 1 - 0.5
    r, a = np.hypot(cu, cv) * 2, np.arctan2(cv, cu)
    rays = (np.floor(a / (2 * pi) * 32) % 2).astype(bool)
    rgb = np.where(rays[..., None], tint(0.85 + 0.15 * noise(60), (0.82, 0.6, 0.22)), tint(1 + 0.6 * noise(80), (0.05, 0.05, 0.06)))
    rgb = np.where(((np.abs(r - 0.36) < 0.04) | (np.abs(r - 0.84) < 0.03))[..., None], tint(1.0, (0.92, 0.85, 0.7)), rgb)
    rgb = np.where((r < 0.3)[..., None], tint(0.9 + 0.1 * noise(40), (0.6, 0.08, 0.06)), rgb)
    rgb = np.where((r > 0.88)[..., None], tint(0.75 + 0.2 * noise(120), (0.85, 0.8, 0.68)), rgb)
    return flat(looks.mix(rgb, (0.12, 0.1, 0.08), 1 - g), 40)


def windows():
    """A facade of 28 x 28 m: 16 windows across, 8 floors, about half of them lit"""
    cols, rows = 16, 8
    i, j = np.floor(X * cols).astype(int), np.floor(Y * rows).astype(int)
    fu, fv = X * cols % 1, Y * rows % 1
    glass = (fu > 0.2) & (fu < 0.8) & (fv > 0.2) & (fv < 0.84)
    lit = rng.random((rows, cols)) < 0.45
    warm = rng.random((rows, cols))
    light = np.stack([np.ones_like(warm), 0.6 + 0.28 * warm, 0.22 + 0.35 * warm], -1)[j, i]
    blind = np.where(fv < 0.2 + 0.45 * rng.random((rows, cols))[j, i], 0.55, 1.0)
    pane = np.where(lit[j, i][..., None], light * blind[..., None] * 0.95, tint(0.05 + 0.04 * cloud(8), (0.5, 0.6, 0.9)))
    pier = (np.floor(X * cols / 2) % 1 == 0) & (fu < 0.12)
    wall = tint(0.1 + 0.05 * cloud(6), (1.0, 0.9, 0.78))
    wall = np.where(pier[..., None], wall * 1.6, wall)
    return flat(np.where(glass[..., None], pane, wall), 32)


def fur():
    """Long grey-brown hair, falling down"""
    strands = noise(32, 3) * 0.4 + noise(80, 6) * 0.35 + noise(190, 10) * 0.25
    rgb = tint(0.35 + 1.1 * strands, (0.47, 0.40, 0.355))
    rgb = looks.mix(rgb, (0.85, 0.77, 0.69), np.clip(strands * 3 - 1.9, 0, 1) * 0.8)
    return flat(rgb, 32), strands


def street():
    """Seen from high above: a dark street with cars' lights, made to slide along u"""
    h, w = 64, 512
    yy, xx = (np.mgrid[0:h, 0:w] + 0.5) / np.array([h, w])[:, None, None]
    rgb = np.zeros((h, w, 3)) + 0.025
    rgb[np.abs(yy - 0.5) < 0.02] = (0.5, 0.4, 0.05)
    gen = np.random.default_rng(5)
    for lane, color in ((0.3, (1.0, 0.92, 0.7)), (0.7, (1.0, 0.08, 0.04))):
        for x in gen.random(18):
            for dy in (-0.07, 0.07):
                dot = np.hypot(((xx - x + 0.5) % 1 - 0.5) * w, (yy - lane - dy) * h)
                rgb += np.asarray(color) * np.clip(1 - dot / 2.6, 0, 1)[..., None]
    return np.clip(rgb, 0, 1)


def normal(name, height, strength):
    """kit's normal map in fewer steps, so the picture is a lot smaller"""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    return k.texture(name + "_nm", flat(n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5, 24))


DECO = k.texture("deco", deco())
CROWN = k.texture("crown", crown())
TILE_NM = normal("tile", grout() * 0.8 + 0.05 * noise(100), 3.0)
WIN = k.texture("windows", windows())
rgb, strands = fur()
FUR, FUR_NM = k.texture("fur", rgb), normal("fur", strands, 2.5)
STREET = k.texture("street", street())

deco_m = k.material("deco", texture=DECO, normal=TILE_NM, rough=0.55)
crown_m = k.material("crown", texture=CROWN, normal=TILE_NM, rough=0.35, metal=0.2)
ramp_m = k.material("ramp", (0.7, 0.58, 0.48), texture=DECO, normal=TILE_NM, rough=0.6)
stone = k.material("stone", (0.6, 0.56, 0.5), normal=TILE_NM, rough=0.7)
facade = k.material("facade", texture=WIN, glowmap=WIN, glow=(0.95, 0.9, 0.8), rough=0.4)
citym = k.material("city", (0.8, 0.85, 1.0), texture=WIN, glowmap=WIN, glow=(0.75, 0.72, 0.7), rough=0.5)
roof = k.material("roof", (0.06, 0.06, 0.065), normal=TILE_NM, rough=0.85)
street_m = k.material("street", texture=STREET, glowmap=STREET, glow=(1, 1, 1), rough=0.6, scroll=(1, 0, 0.04))
ground = k.material("ground", (0.02, 0.02, 0.025), rough=0.9)
amber = k.material("amber", (1.0, 0.62, 0.15), glow=(1.0, 0.55, 0.12), rough=0.3)
crimson = k.material("crimson", (1.0, 0.1, 0.08), glow=(1.0, 0.08, 0.05), rough=0.3)
gold = k.material("gold", (0.85, 0.62, 0.25), normal=TILE_NM, rough=0.25, metal=0.85)
steel = k.material("steel", (0.13, 0.14, 0.16), normal=TILE_NM, rough=0.45, metal=0.7)
silver = k.material("silver", (0.62, 0.64, 0.68), normal=TILE_NM, rough=0.35, metal=0.6)
fur_m = k.material("fur", texture=FUR, normal=FUR_NM, glowmap=FUR, glow=(0.14, 0.135, 0.16), rough=0.8)
skin = k.material("skin", (0.125, 0.115, 0.12), normal=FUR_NM, glow=(0.022, 0.02, 0.025), rough=0.42)
chest_m = k.material("chest", (0.24, 0.225, 0.22), normal=FUR_NM, glow=(0.02, 0.018, 0.02), rough=0.55)
eye = k.material("eye", (1.0, 0.7, 0.15), glow=(1.0, 0.55, 0.06), rough=0.2)
teeth = k.material("teeth", (0.95, 0.92, 0.8), glow=(0.22, 0.2, 0.15), rough=0.3)
mouth = k.material("mouth", (0.5, 0.03, 0.04), glow=(0.08, 0.004, 0.004), rough=0.4)
black = k.material("black", (0.015, 0.015, 0.018), rough=0.5)
body_m = k.material("body", (0.85, 0.07, 0.04), glow=(0.12, 0.008, 0.004), rough=0.4)
wing_m = k.material("wing", (1.0, 0.62, 0.06), glow=(0.2, 0.11, 0.008), rough=0.5)
red = k.material("red", (0.72, 0.06, 0.04), rough=0.5)
leather = k.material("leather", (0.3, 0.16, 0.07), rough=0.6)
blur = k.material("blur", (0.75, 0.75, 0.78), opacity=0.25, rough=0.5)
glass = k.material("glass", (1.0, 0.86, 0.55), glow=(1.0, 0.8, 0.45), rough=0.2)
BEAMS = [k.material("beam_" + "abcde"[i], (1.0, 0.66, 0.3), glow=(1.0, 0.6, 0.22), opacity=o) for i, o in enumerate((0.03, 0.021, 0.014, 0.008, 0.004))]
redlamp = k.material("redlamp", (1.0, 0.05, 0.03), glow=(1.0, 0.05, 0.03), rough=0.3)
hazard = k.material("hazard", (1.0, 0.72, 0.05), glow=(0.45, 0.3, 0.02), rough=0.4)
cloth = k.material("cloth", (0.6, 0.05, 0.06), rough=0.8)


# ---------------------------------------------------------------- shapes

def prism(m, outline, z0, z1, mat, uv=6.0):
    """A closed block of an outline (counterclockwise) from z0 to z1"""
    n = len(outline)
    verts = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    m.add(verts, faces, mat, uv=uv)


def building(m, x0, x1, y0, y1, z0, z1, side=None, top=None, uv=28.0):
    verts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    m.add(verts, faces, [top or roof, top or roof] + [side or citym] * 4, uv=uv)


def trim(v, a, b, z, mat, inward=1, wide=0.4):
    """A lit band along an edge one can fall off: wide m of the top, 0.8 cm above it, and 0.3 m of the side, 2 cm in front of it"""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    way = b - a
    length = way.length
    way.normalize()
    n = Vector((-way.y, way.x, 0)) * inward
    middle = (a + b) / 2 + n * (wide - 0.02) / 2
    angle = np.arctan2(way.y, way.x)
    v.box((0, 0, 0), (length, wide + 0.02, 0.308), mat, matrix=T((middle.x, middle.y, z - 0.146)) @ R(angle, 4, "Z"))


def bar(c, axis, stations, a, b, mat, matrix=None):
    """Collision of a long bar as one closed shape with a ring of corners at every station along axis (0 is x, 1 is y).
    a, b: from and to, across it and up. Boxes end to end would share corners and hide faces between them"""
    ring = [(a[0], b[0]), (a[1], b[0]), (a[1], b[1]), (a[0], b[1])]
    c.loft([[(t, q, z) if axis == 0 else (q, t, z) for q, z in ring] for t in stations], mat, matrix=matrix)


def cell_block(m, size, deep, mat, cell=2.4, high=2.8, matrix=None):
    """Collision of a square block with its top at 0: squares of at most cell m on top and on its sides, one closed shape"""
    n, levels = max(1, round(size / cell)), max(1, round(deep / high))
    xs = [size * (i / n - 0.5) for i in range(n + 1)]
    rim = [(xs[i], xs[0]) for i in range(n)] + [(xs[n], xs[j]) for j in range(n)] + [(xs[i], xs[n]) for i in range(n, 0, -1)] + [(xs[0], xs[j]) for j in range(n, 0, -1)]
    verts = [(x, y, 0.0) for y in xs for x in xs]
    faces = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    top = {(round(x, 6), round(y, 6)): k for k, (x, y, _) in enumerate(verts)}
    rings = [[top[round(x, 6), round(y, 6)] for x, y in rim]]
    for level in range(1, levels + 1):
        start = len(verts)
        verts += [(x, y, -deep * level / levels) for x, y in rim]
        rings.append(list(range(start, start + len(rim))))
    for a, b in zip(rings, rings[1:]):
        faces += [(b[i], b[(i + 1) % len(rim)], a[(i + 1) % len(rim)], a[i]) for i in range(len(rim))]
    faces.append(tuple(rings[-1][::-1]))
    m.add(verts, faces, mat, matrix=matrix)


def edge_trims(v, outline, z, mat, skip=()):
    """Trims along all edges of an outline (counterclockwise), but those with an index in skip"""
    for i, a in enumerate(outline):
        if i not in skip:
            trim(v, a, outline[(i + 1) % len(outline)], z, mat)


def rings_along(x_z, section):
    """Cross sections along a ramp profile: section(z) gives (y, z) points"""
    return [[(x, y, h) for y, h in section(z)] for x, z in x_z]


def ramp_body(m, y0, y1, mats, bottom=BOTTOM, matrix=None):
    m.loft(rings_along(PROFILE, lambda z: [(y0, bottom), (y1, bottom), (y1, z), (y0, z)]), mats, matrix=matrix, uv=6.0)


def balustrade(m, ya, yb, mat, matrix=None):
    """A low wall along a ramp, 0.8 m wide and 1 m high, with a steep top no wheel stands on"""
    mid = (ya + yb) / 2
    m.loft(rings_along(PROFILE, lambda z: [(ya, z - 1.0), (yb, z - 1.0), (yb, z + 0.5), (mid, z + 1.0), (ya, z + 0.5)]), mat, matrix=matrix, uv=3.0)


def tuft(m, p, normal, length, width, mat, down=0.45, spin=0.0):
    """A pointed tuft of hair standing on a surface at p"""
    n = Vector(normal).normalized()
    tip = (n * (1 - down) + Vector((0, 0, -down))).normalized()
    a = n.orthogonal().normalized()
    b = n.cross(a)
    base = [Vector(p) - n * 0.12 + (a * cos(spin + q) + b * sin(spin + q)) * width for q in (0, 2.094, 4.189)]
    m.add([tuple(c) for c in base] + [tuple(Vector(p) + tip * length)], [(0, 1, 2), (0, 1, 3), (1, 2, 3), (2, 0, 3)], mat, uv=1.5)


def furry(m, center, radii, mat, count=0, length=0.9, matrix=None, n=20, down=0.45, seed=0, where=None, far=None):
    """An ellipsoid with tufts of hair. matrix places it, where(direction) says on which part of it tufts grow"""
    full = (matrix or M()) @ T(center)
    m.ball((0, 0, 0), 1.0, mat, n=n, scale=radii, matrix=full)
    if far is not None:
        far.ball((0, 0, 0), 1.0, mat, n=8, scale=radii, matrix=full)
    gen = np.random.default_rng(seed)
    turn = full.to_3x3()
    made = 0
    for _ in range(count * 4):
        if made >= count:
            break
        q = Vector(gen.normal(size=3)).normalized()
        if where and not where(q):
            continue
        p = full @ Vector((q.x * radii[0], q.y * radii[1], q.z * radii[2]))
        normal = turn @ Vector((q.x / radii[0], q.y / radii[1], q.z / radii[2]))
        tuft(m, p, normal, length * gen.uniform(0.7, 1.2), length * 0.32, mat, down, gen.uniform(0, 6.3))
        made += 1


def hairy_tube(m, a, b, r0, r1, mat, count, length, seed=0, down=0.55, n=14, far=None):
    """A limb from a to b, r0 to r1 thick, with tufts that hang down"""
    a, b = Vector(a), Vector(b)
    m.tube([a, a.lerp(b, 0.5), b], [r0, (r0 + r1) / 2, r1], mat, n=n)
    if far is not None:
        far.tube([a, b], [r0, r1], mat, n=6)
    axis = (b - a).normalized()
    e1 = axis.orthogonal().normalized()
    e2 = axis.cross(e1)
    gen = np.random.default_rng(seed)
    for _ in range(count):
        t, f = gen.uniform(0.05, 0.95), gen.uniform(0, 2 * pi)
        normal = e1 * cos(f) + e2 * sin(f)
        p = a.lerp(b, t) + normal * (r0 + (r1 - r0) * t)
        tuft(m, p, normal, length * gen.uniform(0.7, 1.25), length * 0.3, mat, down, gen.uniform(0, 6.3))


def blob(center, radii, tilt=0.0, axis="Y"):
    return T(center) @ R(d(tilt), 4, axis) @ M.Diagonal((*radii, 1))


def limb(points, radii, step=0.35):
    """Balls close together along a line: a limb whose thickness follows radii"""
    out = []
    for a, b, ra, rb in zip(points, points[1:], radii, radii[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, round((b - a).length / step / min(ra, rb)))
        out += [blob(a.lerp(b, i / n), [ra + (rb - ra) * i / n] * 3) for i in range(n + 1)]
    return out


def sculpt(blobs, voxel, triangles, smooth=6):
    """One smooth skin around all blobs, as (points, triangles): what makes him a body and not a pile of balls"""
    bm = bmesh.new()
    for b in blobs:
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0, matrix=b)
    mesh = bpy.data.meshes.new("sculpt")
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new("sculpt", mesh)
    bpy.context.scene.collection.objects.link(o)
    re = o.modifiers.new("r", "REMESH")
    re.mode, re.voxel_size = "VOXEL", voxel
    sm = o.modifiers.new("s", "SMOOTH")
    sm.factor, sm.iterations = 0.5, smooth

    def made():
        bpy.context.view_layer.update()
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        e.calc_loop_triangles()
        return e
    count = len(made().loop_triangles)
    de = o.modifiers.new("d", "DECIMATE")
    de.ratio = min(1.0, triangles / count)
    e = made()
    points, faces = [v.co.copy() for v in e.vertices], [tuple(t.vertices) for t in e.loop_triangles]
    bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.meshes.remove(mesh)
    return points, faces


def hide(m, shape, mat, matrix=None, count=0, length=1.0, seed=0, where=None, down=0.72, uv=4.0, way=None):
    """Puts a sculpted shape in a mesh. mat: a material, or what gives the material of a place on it. Tufts grow where it is fur.
    way: where the hair points to, down if left out"""
    points, faces = shape
    middles = [(points[a] + points[b] + points[c]) / 3 for a, b, c in faces]
    mats = [mat(p) if callable(mat) else mat for p in middles]
    uvs = None
    if way and way[1]:  # an arm along y: its hair runs along it too
        uvs = [[(((q.z if abs(n.x) > abs(n.z) else q.x) / uv), q.y / uv) for q in (points[i] for i in f)]
               for f, n in ((f, (points[f[1]] - points[f[0]]).cross(points[f[2]] - points[f[0]])) for f in faces)]
    m.add(points, faces, mats, uv=uv, matrix=matrix, uvs=uvs)
    if not count:
        return
    gen = np.random.default_rng(seed)
    normals = [(points[b] - points[a]).cross(points[c] - points[a]) for a, b, c in faces]
    areas = np.array([n.length if q == fur_m and (where is None or where(p)) else 0.0 for n, q, p in zip(normals, mats, middles)])
    fall = Vector(way or (0, 0, -1))
    turn = (matrix or M()).to_3x3()
    for i in gen.choice(len(faces), count, p=areas / areas.sum()):
        n = normals[i].normalized()
        flat_ = (fall - n * fall.dot(n))
        tip = (n * (1 - down) + (flat_.normalized() if flat_.length > 0.2 else n.orthogonal()) * down).normalized()
        long, side = length * gen.uniform(0.7, 1.3), n.cross(tip).normalized()
        a, p = long * 0.3, middles[i]
        u, w = gen.random(2)
        verts = [p + side * a - n * 0.1, p - side * a - n * 0.1, p + n * a * 0.7 - n * 0.02, p + tip * long]
        m.add([(matrix @ q if matrix else q) for q in verts], [(0, 1, 2), (0, 1, 3), (1, 2, 3), (2, 0, 3)], fur_m,
              uvs=[[(u + (0.0, 2 * a, a, a)[q] / uv, w + (0, 0, 0, long)[q] / uv) for q in f] for f in ((0, 1, 2), (0, 1, 3), (1, 2, 3), (2, 0, 3))])


# ---------------------------------------------------------------- the floors: everything one drives on is in one model

LOW_PIECES = {
    "N1": [(-O, YR), (O, YR), (O, O - CUT), (O - CUT, O), (-O + CUT, O), (-O, O - CUT)],
    "N2": rect(-O, -HX, HY, YR),
    "N3": rect(X_END, O, HY, YR),
    "W": rect(-O, -HX, -HY, HY),
    "E1": rect(PIT[1], O, -HY, HY),
    "E2": rect(HX, PIT[1], PIT[3], HY),
    "E3": rect(HX, PIT[1], -HY, PIT[2]),
}
for name in ("N1", "N2", "N3"):
    LOW_PIECES["S" + name[1]] = flipped(LOW_PIECES[name])
HIGH_PIECES = {"HB": rect(-HX, HX, -HY, HY), "LN": rect(-HX, X_TOP, HY, YR)}
HIGH_PIECES["LS"] = flipped(HIGH_PIECES["LN"])
OCTAGON = [(O, -O + CUT), (O, O - CUT), (O - CUT, O), (-O + CUT, O), (-O, O - CUT), (-O, -O + CUT), (-O + CUT, -O), (O - CUT, -O)]
CORNERS = (45, 135, 225, 315)
BRIDGE = [(U0, -3.5), (U1, -3.5), (U1, 3.5), (U0, 3.5)]
BALCONY = [(U1, -5.5), (U1 + 7, -5.5), (U1 + 10, -2.5), (U1 + 10, 2.5), (U1 + 7, 5.5), (U1, 5.5)]
LAMPS = [(20.9, 14.9), (-20.9, YR - 0.8), (-20.9, -14.9), (20.9, -YR + 0.8)]  # searchlights on the roof
DAVIT = [(20.6, 4.65), (20.6, -4.65)]


def floors():
    v, c = Mesh(), Mesh()
    for outline in LOW_PIECES.values():
        looks.plate(v, outline, LOW, 2.0, deco_m, stone, uv=6.0)
        prism(c, outline, BOTTOM, LOW, deco_m)
    for outline in HIGH_PIECES.values():
        looks.plate(v, outline, HIGH, 0.4, crown_m, gold, uv=6.0)
        prism(c, outline, BOTTOM, HIGH, crown_m)
    for q in CORNERS:
        for outline in (BRIDGE, BALCONY):
            looks.plate(v, turned(outline, q), LOW, 1.0, deco_m, stone, uv=6.0)
            prism(c, turned(outline, q), BOTTOM, LOW, deco_m)
    for matrix in (M(), SOUTH):
        ramp_body(v, HY, YR, [stone, stone, ramp_m, stone], matrix=matrix)
        ramp_body(c, HY, YR, ramp_m, matrix=matrix)
        for ya, yb in ((HY, HY + 0.8), (YR - 0.8, YR)):
            balustrade(c, ya, yb, stone, matrix=matrix)
            balustrade(v, ya + (0.02 if ya > HY else 0), yb - (0.02 if ya > HY else 0), stone, matrix=matrix)
        for x, z in PROFILE[::2][1:-1] + [((PROFILE[8][0] + PROFILE[9][0]) / 2, (PROFILE[8][1] + PROFILE[9][1]) / 2)]:
            for y in (HY + 0.4, YR - 0.4):
                v.ball((x, y, z + 1.02), 0.2, glass, n=8, matrix=matrix)
                v.lathe([(0.24, z + 0.8), (0.24, z + 0.9), (0.12, z + 0.95)], gold, n=8, matrix=matrix @ T((x, y, 0)))
    # the plinth the ape crouches on
    x0, x1, y0, y1 = PLINTH
    rbox(v, ((x0 + x1) / 2, 0, (HIGH + PLINTH_TOP) / 2 - 0.3), (x1 - x0, y1 - y0, PLINTH_TOP - HIGH + 0.6), stone, r=0.15)
    for h in (6.55, 7.05):
        rbox(v, ((x0 + x1) / 2, 0, h), (x1 - x0 + 0.06, y1 - y0 + 0.06, 0.16), gold, r=0.04)
    prism(c, rect(*PLINTH), HIGH - 1.0, PLINTH_TOP, stone)
    looks.letters(v, "64", 0.75, 0.06, glass, T((x1 + 0.05, 0, 6.8)) @ R(d(90), 4, "Z"))
    # searchlights in the corners of the roof: their beams are decor parts
    for x, y in LAMPS:
        rbox(v, (x, y, HIGH + 0.5), (1.6, 1.6, 1.0), steel, r=0.12)
        v.lathe([(0.75, HIGH + 1.0), (0.85, HIGH + 1.3), (0.85, HIGH + 1.9), (0.7, HIGH + 2.0)], [steel, steel, gold, gold, glass], n=16, matrix=T((x, y, 0)))
        prism(c, rect(x - 0.8, x + 0.8, y - 0.8, y + 0.8), HIGH - 0.5, HIGH + 1.9, steel)
    # the davit of the window cleaner's lift, its cables go down through the lift's rails into its block
    for x, y in DAVIT:
        rbox(v, (x, y, HIGH + 2.0), (0.7, 0.7, 4.0), steel, r=0.08)
        prism(c, rect(x - 0.35, x + 0.35, y - 0.35, y + 0.35), HIGH - 0.5, HIGH + 4.0, steel)
        rbox(v, (x + 3.9, y, HIGH + 3.75), (8.6, 0.5, 0.6), steel, r=0.08)
        v.tube([(x, y, HIGH + 2.4), (x + 1.4, y, HIGH + 3.5)], 0.1, steel, n=6)
    for x in (24.0, 28.0):
        rbox(v, (x, 0, HIGH + 3.45), (0.45, 9.8, 0.4), steel, r=0.06)
        for y in (-3.76, 3.76):
            v.lathe([(0.32, -0.25), (0.32, 0.25)], gold, n=12, matrix=T((x, y, HIGH + 2.95)) @ R(d(90), 4, "X"))
            v.tube([(x, y, HIGH + 3.0), (x, y, -1.5)], 0.035, black, n=4)
    # trims along every edge one can fall off
    edge_trims(v, OCTAGON, LOW, amber, skip=(1, 3, 5, 7))
    for i in (1, 3, 5, 7):  # the cut corners, around the bridge
        a, b = Vector((*OCTAGON[i], 0)), Vector((*OCTAGON[(i + 1) % 8], 0))
        middle, way = (a + b) / 2, (b - a).normalized()
        trim(v, a[:2], (middle - way * 3.5)[:2], LOW, amber)
        trim(v, (middle + way * 3.5)[:2], b[:2], LOW, amber)
    for q in CORNERS:
        bridge, balcony = turned(BRIDGE, q), turned(BALCONY, q)
        trim(v, bridge[0], bridge[1], LOW, amber)
        trim(v, bridge[2], bridge[3], LOW, amber)
        edge_trims(v, balcony, LOW, amber, skip=(5,))
        trim(v, balcony[5], turned([(U1, 3.5)], q)[0], LOW, amber)
        trim(v, turned([(U1, -3.5)], q)[0], balcony[0], LOW, amber)
    trim(v, (-HX, HY), (-HX, -HY), HIGH, crimson)
    trim(v, (HX, -HY), (HX, HY), HIGH, crimson)
    for s in (1, -1):
        trim(v, (s * HX, s * HY), (s * X_TOP, s * HY), HIGH, crimson)
        trim(v, (s * X_TOP, s * YR), (-s * HX, s * YR), HIGH, crimson)
        trim(v, (-s * HX, s * YR), (-s * HX, s * HY), HIGH, crimson)
    # where the fists land: a target with cracks; where the girder sweeps: a ring
    for s in (1, -1):
        x, y = HINGE[0], s * FIST_AT
        for r0, r1, mat in ((2.05, 2.4, crimson), (1.25, 1.6, crimson), (0.05, 0.7, crimson)):
            looks.annulus(v, r0, r1, HIGH - 0.03, HIGH + 0.005, mat, n=40, matrix=T((x, y, 0)))
        for q in range(9):
            a = 2 * pi * q / 9 + 0.3 * sin(q * 7)
            long = 2.0 + 0.4 * cos(q * 3)
            v.box((long / 2, 0, 0), (long, 0.09, 0.04), black, matrix=T((x, y, HIGH - 0.0102)) @ R(a, 4, "Z"))
        for q in (-1, 1):  # and the way the fist comes in: a frame open to the edge, with arrows from there
            v.box((x + q * 2.65, s * 12.95, HIGH - 0.0125), (0.3, 5.2, 0.035), crimson)
            for y in (15.3, 14.7):
                v.box((x + q * 2.0, s * y, HIGH - 0.0125), (0.9, 0.22, 0.035), hazard)
        v.box((x, s * 10.2, HIGH - 0.0125), (5.6, 0.3, 0.035), crimson)
    prism(v, [(CRANE[0] + x, CRANE[1] + y) for x, y in looks.sector(CRANE_R, CRANE_R + 0.25, -146, 146)], HIGH - 0.03, HIGH + 0.005, amber)  # the rest is over the edge
    for x in (LANE - 5.2, LANE + 5.2):  # the lane of the diving biplane
        v.box((x, 0, LOW - 0.0125), (0.3, 20, 0.035), hazard)
    for y in (-10, -5, 0, 5, 10):
        for q in (-1, 1):
            v.box((LANE + q * 2.0, y, LOW - 0.0125), (3.2, 0.3, 0.035), hazard if y % 2 else crimson)
    # a sign on the west wall, above the biplane's terrace
    looks.letters(v, "OBSERVATION DECK", 1.3, 0.06, glass, T((-HX - 0.05, 0, 3.0)) @ R(d(-90), 4, "Z"))
    k.static(A + "Floors", v, c)


# ---------------------------------------------------------------- the tower: walls, what is below the terraces, the spire

def tower():
    v, far = Mesh(), Mesh()
    for outline in HIGH_PIECES.values():  # the walls of the high terrace, with windows
        xs, ys = [p[0] for p in outline], [p[1] for p in outline]
        building(v, min(xs), max(xs), min(ys), max(ys), -0.1, HIGH - 0.4, facade, roof)
    for outline, top, deep in ((looks.inset(OCTAGON, 1.2), -2.0, 1.5), (looks.inset(OCTAGON, 3.5), -3.5, 1.5)):  # stepped cornice
        looks.plate(v, outline, top, deep, stone, gold if top < -3 else stone, uv=6.0)
    building(v, -30, 30, -30, 30, -34.4, -5.0, facade, roof)
    for s in range(4):  # gold piers down the tower
        turn = R(d(90 * s), 4, "Z")
        for x in (-24, -12, 0, 12, 24):
            rbox(v, (x, 30.15, -19.6), (1.2, 0.5, 29.2), gold, r=0.1, matrix=turn)
    for q in CORNERS:  # under the bridges and balconies: corbels
        for u, deep in ((U0 + 2.0, 6.0), (U1 + 5.0, 3.0)):
            for vv in (-2.5, 2.5):
                c, s = cos(d(q)), sin(d(q))
                p = (u * c - vv * s, u * s + vv * c)
                v.prism([(-1.5, -1.0), (1.5, -1.0), (0.6, -1.0 - deep), (-0.6, -1.0 - deep)], 0.8, stone, matrix=T((*p, 0)) @ R(d(q), 4, "Z"))
    # flags on poles below the edge of the low terrace
    for q in (0, 90, 180, 270):
        for side in (-14, 14):
            turn = R(d(q), 4, "Z")
            base = Vector((O, side, -0.6))
            tip = base + Vector((5.2, 0, 1.2))
            v.tube([base, tip], 0.07, gold, n=6, matrix=turn)
            v.ball(tip, 0.16, gold, n=8, matrix=turn)
            pts = [base + Vector((1.0 + 0.9 * i, 0, 0.23 * (1.0 + 0.9 * i) - 0.05 - 1.4 + 0.18 * sin(i * 1.7))) for i in range(5)]
            v.add([tuple(p) for p in pts] + [tuple(p + Vector((0, 0.05, 1.3))) for p in pts] + [tuple(p + Vector((0, -0.05, 0))) for p in pts] + [tuple(p + Vector((0, -0.05, 1.3))) for p in pts],
                  [(0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (10, 15, 16, 11), (11, 16, 17, 12), (12, 17, 18, 13), (13, 18, 19, 14),
                   (0, 10, 11, 1), (1, 11, 12, 2), (2, 12, 13, 3), (3, 13, 14, 4), (5, 6, 16, 15), (6, 7, 17, 16), (7, 8, 18, 17), (8, 9, 19, 18),
                   (0, 5, 15, 10), (4, 14, 19, 9)], cloth, matrix=turn)
    # eagles on the balconies, looking out over the city: their bases are solid, see floors_extra
    for q in CORNERS:
        eagle(v, far, T((*turned([(U1 + 8.6, 0)], q)[0], LOW)) @ R(d(q), 4, "Z"))
    spire(v, far)
    k.static(A + "Tower", v)  # far too big to ever be small on screen: no simpler copy


def eagle(v, far, matrix):
    """An art deco eagle's head on a block, looking out along +x"""
    rbox(v, (0, 0, 0.7), (1.6, 2.4, 1.4), stone, r=0.12, matrix=matrix)
    far.box((0, 0, 0.7), (1.6, 2.4, 1.4), stone, matrix=matrix)
    rbox(v, (0, 0, 1.45), (1.7, 2.5, 0.12), gold, r=0.04, matrix=matrix)
    v.ball((0.5, 0, 2.3), 0.85, silver, n=14, scale=(1.3, 0.8, 0.9), matrix=matrix)
    v.prism([(1.4, 2.55), (2.6, 2.15), (2.35, 1.75), (1.4, 1.95)], 0.55, gold, matrix=matrix)  # the beak
    for s in (-1, 1):
        v.ball((1.25, s * 0.42, 2.55), 0.13, redlamp, n=8, matrix=matrix)
        for i in range(4):  # swept feathers
            v.prism([(-0.2 - 0.25 * i, 1.4), (0.4 - 0.25 * i, 1.4), (-1.6 - 0.4 * i, 3.4 - 0.25 * i), (-1.9 - 0.4 * i, 3.1 - 0.25 * i)], 0.12, silver,
                    matrix=matrix @ T((0, s * (0.75 + 0.18 * i), 0)))


def spire(v, far):
    """The spire behind the ape: stepped tiers with gold ribs, a lit crown and the mast the airship is moored to"""
    base = T((SX, 0, 0)) @ R(d(22.5), 4, "Z")
    tiers = ((3.0, PLINTH_TOP - 0.1, 12.0), (2.2, 12.0, 25.0), (1.75, 25.0, 34.0), (1.4, 34.0, 42.5))
    for r, z0, z1 in tiers:
        v.lathe([(r, z0), (r, z1 - 0.6), (r * 0.92, z1)], [stone, stone, stone, gold], n=8, matrix=base)
        far.lathe([(r, z0), (r, z1)], stone, n=8, matrix=base)
        for i in range(8):
            a = 2 * pi * i / 8
            v.box((r * cos(a), r * sin(a), (z0 + z1) / 2), (0.3, 0.3, z1 - z0 - 0.4), gold, matrix=base)
        for i in range(8):  # lit windows in the faces
            a = 2 * pi * (i + 0.5) / 8
            for h in np.arange(z0 + 1.5, z1 - 1.5, 2.6):
                v.box((0, 0, 0), (0.12, r * 0.45, 1.4), glass, matrix=base @ R(a, 4, "Z") @ T((r * cos(pi / 8) - 0.02, 0, h)))
    v.lathe([(1.3, 42.4), (1.3, 43.6), (1.2, 44.0)], [glass, gold, gold, gold], n=16, matrix=T((SX, 0, 0)))  # the lantern
    ring = [(4.4 * cos(a), 4.4 * sin(a), RING_Z) for a in np.linspace(0, 2 * pi, 33)]  # the ring the ape holds on to
    v.tube(ring, 0.3, gold, n=8)
    far.tube(ring[::4], 0.3, gold, n=4)
    for q in (22, 158, 202, 338):  # the hands pass between its spokes
        v.tube([(SX, 0, RING_Z - 1.6), (4.4 * cos(d(q)), 4.4 * sin(d(q)), RING_Z)], 0.16, steel, n=6)
    v.lathe([(1.2, 43.9), (0.55, 48.0), (0.35, 49.0)], silver, n=16, matrix=T((SX, 0, 0)))
    looks.annulus(v, 0.4, 1.7, 47.9, 48.2, gold, n=24, matrix=T((SX, 0, 0)))
    v.tube([(SX, 0, 48.5), (SX, 0, 57.0)], [0.3, 0.08], steel, n=8)
    far.lathe([(1.3, 42.4), (0.35, 49.0), (0.08, 57.0)], silver, n=8, matrix=T((SX, 0, 0)))


# ---------------------------------------------------------------- the ape: his body stands still, head, jaw and chest are decor parts, his arms are the fists

NECK = Vector((1.2, 0, 24.2))  # head and jaw both turn here
HEAD = T((0, 0, 0.9))  # the head was drawn this much lower


def ape():
    v, far = Mesh(), Mesh()
    body = [blob((-0.6, 0, 11.6), (3.7, 4.8, 3.2)), blob((0.1, 0, 16.4), (3.9, 5.4, 6.0), 8), blob((-0.4, 0, 20.6), (3.5, 6.4, 3.3)),
            blob((0.2, 0, 23.0), (3.0, 3.8, 2.6))]
    for s in (-1, 1):
        body += limb([(0.2, s * 3.2, 11.8), (4.6, s * 5.3, 14.2)], [2.7, 2.1]) + limb([(4.6, s * 5.3, 14.2), (3.7, s * 4.2, 9.2)], [2.1, 1.25])
        body += [blob((-0.8, s * 5.6, 21.6), (2.8, 2.4, 2.7))]
    hide(v, sculpt(body, 0.35, 4200), fur_m, count=520, length=1.5, seed=21, where=lambda p: not (p.x > 1.0 and abs(p.y) < 3.9 and 11.0 < p.z < 22))
    far_points = sculpt(body, 0.6, 700)
    far.add(*far_points, fur_m, uv=4.0)
    for s in (-1, 1):  # feet that hold on to the edge of the plinth
        foot = limb([(3.6, s * 4.1, 8.7), (5.8, s * 3.9, 8.35)], [1.25, 1.0])
        for i in range(4):
            y = s * (2.75 + 0.72 * i)
            foot += limb([(5.9, y, 8.35), (7.0, y, 8.2), (7.45, y, 7.55), (7.35, y, 7.0)], [0.5, 0.47, 0.42, 0.34])
        foot += limb([(4.6, s * 3.0, 8.2), (5.6, s * 1.7, 8.2), (6.3, s * 1.3, 7.9)], [0.6, 0.55, 0.42])  # the big toe stands apart
        hide(v, sculpt(foot, 0.14, 1100, 3), skin, uv=3.0)
        far.ball((5.4, s * 3.8, 8.2), 1.0, skin, n=8, scale=(2.2, 1.5, 0.9))
    k.static(A + "Ape", v, far=far, sharp=70)


def on_head():
    """From the ape's coordinates to those of a swing that points to +y and turns at the neck: a positive angle lowers the face"""
    return R(d(-90), 4, "Z") @ T(-NECK) @ HEAD


def head():
    """Crest, brow, deep lit eyes, broad nostrils, the upper lip and its teeth"""
    v, far, m = Mesh(), Mesh(), on_head()
    skull = [blob((1.6, 0, 26.0), (3.2, 3.0, 3.0)), blob((0.4, 0, 28.6), (2.5, 1.5, 2.5), -18), blob((0.8, 0, 23.6), (2.9, 3.6, 2.4)),
             blob((2.3, 0, 27.6), (2.2, 2.0, 1.8))]
    for s in (-1, 1):
        skull += [blob((2.2, s * 2.3, 24.3), (1.7, 1.3, 2.2))]
    # the mask of bare skin: a heavy brow over hollow eyes, cheekbones, a broad muzzle
    face = [blob((3.7, 0, 25.0), (1.5, 2.25, 2.0)), blob((4.4, 0, 23.75), (2.0, 2.15, 1.2)), blob((5.2, 0, 23.6), (1.6, 1.85, 0.95)), blob((4.9, 0, 25.4), (0.75, 0.55, 1.2), -25)]
    for s in (-1, 1):
        face += limb([(5.25, s * 0.25, 26.4), (5.2, s * 1.4, 26.8), (4.0, s * 2.35, 26.35)], [0.6, 0.72, 0.42], 0.3)
        face += [blob((4.3, s * 1.75, 24.9), (0.9, 0.7, 0.6))]
        face += limb([(6.15, s * 0.35, 24.95), (6.25, s * 0.95, 24.65), (5.7, s * 1.3, 24.25)], [0.55, 0.5, 0.36], 0.3)  # the wings of the nose
    hide(v, sculpt(skull, 0.25, 2200), fur_m, matrix=m, count=265, length=1.15, seed=31, way=(-0.75, 0, -0.65), where=lambda p: p.x < 3.4)
    hide(v, sculpt(face, 0.13, 2700, 3), skin, matrix=m, uv=3.0)
    far.add(*sculpt(skull, 0.5, 300), fur_m, matrix=m)
    far.add(*sculpt(face, 0.4, 260), skin, matrix=m)
    v.ball((4.3, 0, 22.75), 1.0, mouth, n=16, scale=(1.9, 1.75, 0.55), matrix=m)  # the palate
    for s in (-1, 1):
        v.ball((4.75, s * 1.12, 25.85), 0.66, black, n=14, scale=(0.75, 1.1, 0.75), matrix=m)
        v.ball((5.05, s * 1.08, 25.8), 0.37, eye, n=14, scale=(0.75, 1.1, 0.85), matrix=m)
        v.ball((5.31, s * 1.04, 25.8), 0.12, black, n=8, scale=(0.5, 1, 1), matrix=m)
        far.ball((5.05, s * 1.1, 25.85), 0.5, eye, n=6, matrix=m)
        v.ball((6.62, s * 0.62, 24.62), 0.36, black, n=10, scale=(0.55, 1.15, 0.8), matrix=m)  # nostrils
        v.ball((1.7, s * 3.35, 25.6), 1.0, skin, n=12, scale=(0.6, 0.4, 0.85), matrix=m)  # ears
    row(v, 22.95, -1, m)
    k.decor(A + "Head", v, far=far, sharp=70)


def row(v, z, up, m, front=6.45):
    """Teeth along the lip, with a fang on both sides"""
    for i in range(-5, 6):
        a = d(i * 13.5)
        fang = abs(i) == 3
        x, y = front - 1.75 * (1 - cos(a)), 1.62 * sin(a)
        long, w = (1.25, 0.27) if fang else (0.36 if abs(i) < 3 else 0.25, 0.185)
        v.loft([[(-0.16, -w, 0), (0.16, -w, 0), (0.16, w, 0), (-0.16, w, 0)], [(-0.05, -w * (0.25 if fang else 0.8), up * long), (0.08, -w * (0.25 if fang else 0.8), up * long),
                (0.08, w * (0.25 if fang else 0.8), up * long), (-0.05, w * (0.25 if fang else 0.8), up * long)]], teeth, matrix=m @ T((x, y, z - up * 0.2)) @ R(a, 4, "Z"))


def jaw():
    v, far, m = Mesh(), Mesh(), on_head()
    chin = limb([(1.6, 1.9, 23.0), (3.6, 1.6, 21.3), (5.2, 0.8, 20.8), (5.2, -0.8, 20.8), (3.6, -1.6, 21.3), (1.6, -1.9, 23.0)], [1.0, 0.85, 0.85, 0.85, 0.85, 1.0], 0.3)
    chin += [blob((3.4, 0, 20.6), (2.2, 1.7, 0.75))]
    shape = sculpt(chin, 0.16, 1500, 4)
    hide(v, shape, lambda p: skin if p.x > 3.0 else fur_m, matrix=m, count=60, length=0.8, seed=35, uv=3.0)
    far.add(*sculpt(chin, 0.4, 160), skin, matrix=m)
    v.ball((3.9, 0, 21.4), 1.0, mouth, n=14, scale=(1.7, 1.15, 0.45), matrix=m)  # the tongue
    row(v, 21.6, 1, m, front=6.0)
    k.decor(A + "Jaw", v, far=far, sharp=70)


def chest():
    """The bare grey chest in front of the body, it breathes. Made around its middle"""
    v, far = Mesh(), Mesh()
    m = T((-3.0, 0, -17.0))
    blobs = [blob((2.3, 0, 13.6), (2.3, 3.7, 3.3)), blob((2.2, 0, 17.4), (2.1, 4.4, 3.6))]
    for s in (-1, 1):
        blobs += [blob((2.35, s * 2.3, 18.9), (1.9, 2.6, 1.9), 10), blob((3.7, s * 1.3, 14.9), (1.1, 1.3, 0.9)), blob((3.6, s * 1.25, 13.0), (1.1, 1.25, 0.9))]
    hide(v, sculpt(blobs, 0.25, 1800, 4), lambda p: chest_m if abs(p.y) < 3.9 and p.z > 11.6 else fur_m, matrix=m, count=70, length=1.1, seed=41, uv=3.0)
    far.add(*sculpt(blobs, 0.6, 200), chest_m, matrix=m)
    k.decor(A + "Chest", v, far=far, sharp=70)


def fist():
    """A whole arm, hinged at the shoulder (the x axis), the fist at +y. It lands on its knuckles, 0.4 m above the roof. Raised, its fingers lie around the spire's ring"""
    v, c = Mesh(), Mesh()
    hand = T((0, ARM, 0)) @ R(d(-DOWN), 4, "X")  # level when the arm is down: z up, y away from the tower
    wrist = Vector((0, ARM - 1.9, 0))
    arm = [blob((0, 0, 0), (3.0, 3.1, 3.0))] + limb([(0, 0.5, 0), (0, 3.4, 0), (0, 6.8, -0.3), (0, 9.2, 0), (0, 11.4, 0), wrist], [2.8, 2.5, 1.7, 2.35, 1.9, 1.4])
    hide(v, sculpt(arm, 0.3, 2600), fur_m, count=300, length=1.5, seed=52, where=lambda p: p.y < 12.4, way=(0, 1, 0))
    grip = [hand @ blob((0, -0.35, 0.3), (1.95, 1.35, 1.45)), blob(wrist, (1.5, 1.6, 1.4))]
    for i in range(4):
        x = -1.5 + i
        grip += [hand @ b for b in limb([(x, 0.3, 1.45), (x, 1.45, 0.75), (x, 1.5, -0.85), (x, 0.4, -1.5), (x, -0.7, -1.2)], [0.6, 0.6, 0.58, 0.56, 0.5], 0.4)]
    hide(v, sculpt(grip, 0.17, 2100, 3), skin, uv=3.0)
    bar(c, 1, (0.0, 2.5, 5.0, 7.4, 9.8, 12.2), (-1.5, 1.5), (-1.5, 1.5), fur_m)
    cell_block(c, 2 * FIST, 2 * FIST, skin, cell=2.1, high=2.1, matrix=hand @ T((0, 0, FIST)))
    k.prop("sumo_film_ape_fist", "Big ape arm", v, c, ground="rubber", friction=0.6, reach=22, sharp=70)


# ---------------------------------------------------------------- the other parts

def biplane(v, c=None, far=None, matrix=None):
    """A biplane flying along +y, the middle of its body at the origin"""
    m = matrix or M()
    rings = [(-4.1, 0.18), (-2.6, 0.45), (-0.6, 0.72), (1.6, 0.78), (2.7, 0.8), (3.2, 0.72)]
    v.loft([[(r * cos(2 * pi * i / 12), y, r * sin(2 * pi * i / 12)) for i in range(12)] for y, r in rings], [body_m] * 12, matrix=m)
    v.lathe([(0.82, 2.2), (0.82, 3.3), (0.5, 3.5)], silver, n=12, matrix=m @ R(d(-90), 4, "X"))
    v.lathe([(0.12, 3.5), (0.3, 3.6), (0.05, 3.9)], silver, n=8, matrix=m @ R(d(-90), 4, "X"))
    v.lathe([(1.45, 3.6), (1.45, 3.64)], blur, n=20, matrix=m @ R(d(-90), 4, "X"))
    rbox(v, (0, 0.6, -0.6), (9.6, 1.6, 0.18), wing_m, r=0.06, matrix=m)
    rbox(v, (0, 0.9, 1.35), (10.2, 1.7, 0.18), wing_m, r=0.06, matrix=m)
    for x in (-4.6, 4.6):
        rbox(v, (x, 0.9, 1.36), (0.9, 1.72, 0.19), red, r=0.05, matrix=m)
    for x in (-3.4, 3.4):
        for y in (0.2, 1.2):
            v.tube([(x, y, -0.5), (x, y + 0.2, 1.3)], 0.05, silver, n=5, matrix=m)
        v.tube([(x, 0.2, -0.5), (x * 0.1, 0.9, 1.3)], 0.02, black, n=4, matrix=m)
    for x in (-0.5, 0.5):
        v.tube([(x, 0.4, 0.6), (x * 1.4, 0.9, 1.3)], 0.05, silver, n=5, matrix=m)
        v.tube([(x * 1.8, 1.0, -0.6), (x * 1.8, 1.1, -0.72)], 0.06, silver, n=5, matrix=m)
        v.lathe([(0.27, -0.08), (0.27, 0.08)], black, n=12, matrix=m @ T((x * 1.8, 1.1, -0.73)) @ R(d(90), 4, "Y"))
    rbox(v, (0, -3.75, 0.1), (3.4, 0.9, 0.08), wing_m, r=0.03, matrix=m)
    rbox(v, (0, -3.85, 0.8), (0.08, 0.8, 1.3), red, r=0.03, matrix=m)
    v.ball((0, -0.2, 0.85), 0.32, leather, n=10, matrix=m)  # the pilot
    looks.annulus(v, 0.6, 0.72, 0.62, 0.7, black, n=16, matrix=m @ T((0, -0.2, 0)))
    if far is not None:
        far.box((0, 0, 0), (1.4, 7.4, 1.4), body_m, matrix=m)
        far.box((0, 0.7, 0.4), (10, 1.6, 2.0), wing_m, matrix=m)
    if c is not None:
        bar(c, 1, (-4.0, -1.6, 0.8, 3.4), (-0.75, 0.75), (-0.75, 0.75), body_m, matrix=m)
        bar(c, 0, (-4.8, -2.4, 0.0, 2.4, 4.8), (-0.2, 1.4), (-0.76, -0.44), wing_m, matrix=m)
        c.box((0, 1.1, -0.8), (3.0, 0.8, 0.4), black, matrix=m)


def plane():
    """The biplane on its wire: the origin is where the wire hangs from the airship, it swings along y"""
    v, c = Mesh(), Mesh()
    body = T((0, 0, -WIRE))
    biplane(v, c, matrix=body)
    v.tube([(0, 0.9, -WIRE + 1.45), (0, 0, -WIRE * 0.5), (0, 0, 0)], 0.06, black, n=5)
    v.lathe([(0.25, -WIRE + 1.42), (0.25, -WIRE + 1.7)], gold, n=8, matrix=T((0, 0.9, 0)))
    k.prop("sumo_film_ape_plane", "Big ape biplane", v, c, ground="metal", friction=0.5, reach=WIRE + 8)


def crane():
    """A searchlight on an art deco column, with a girder that sweeps the roof at bumper height"""
    v, c = Mesh(), Mesh()
    v.lathe([(1.5, -0.05), (1.5, 0.3), (1.2, 0.5), (1.2, 3.2), (1.45, 3.4), (1.45, 3.6)], [gold, gold, stone, gold, gold, gold, gold], n=8)
    for h in (1.2, 2.2):
        looks.annulus(v, 1.19, 1.27, h, h + 0.12, amber, n=8)
    v.lathe([(1.1, 3.6), (1.1, 4.0)], steel, n=16)
    turn = T((0.3, 0, 4.9)) @ R(d(90), 4, "Y")
    v.lathe([(0.95, -1.4), (1.05, -1.2), (1.05, 0.9), (1.2, 1.1), (1.2, 1.25)], [steel, steel, steel, gold, gold, gold], n=20, matrix=turn)
    v.lathe([(1.05, 1.22), (1.05, 1.27)], glass, n=20, matrix=turn)
    for y in (-0.38, 0.38):  # the girder
        for z in (0.45, 1.15):
            v.box((4.0, y, z), (6.1, 0.12, 0.12), steel)
    for i in range(10):
        x = 1.15 + 0.6 * i
        for y in (-0.38, 0.38):
            v.tube([(x, y, 0.45), (x + 0.6, y, 1.15)], 0.04, steel, n=4)
            v.tube([(x, y, 1.15), (x + 0.6, y, 0.45)], 0.04, steel, n=4)
    looks.revolve(v, [(0.05, -0.4), (0.5, -0.4), (0.5, 0.4), (0.05, 0.4)], hazard, n=16, matrix=T((7.0 - 0.45, 0, 0.8)) @ R(d(90), 4, "Y"))
    for i in range(6):
        v.box((1.4 + i * 1.0, 0, 1.24), (0.5, 0.84, 0.03), hazard if i % 2 else black)
    rbox(v, (-2.2, 0, 2.6), (1.6, 1.4, 1.0), steel, r=0.1)  # counterweight
    v.box((-1.0, 0, 2.6), (1.0, 0.3, 0.3), steel)
    c.lathe([(1.2, -0.3), (1.2, 1.6), (1.2, 3.4)], stone, n=8)  # sunk into the roof: a turntable may touch it up to its own height
    bar(c, 0, (1.0, 3.0, 5.0, 7.0), (-0.45, 0.45), (0.4, 1.2), steel)
    k.prop("sumo_film_ape_crane", "Big ape searchlight girder", v, c, ground="metal", friction=0.5, reach=CRANE_R + 2)


def lift():
    """The window cleaner's platform on a deep block, so nobody gets under it. Its top is the origin; rails north and south"""
    v, c = Mesh(), Mesh()
    h = LIFT_HALF
    v.box((0, 0, -LIFT_DEEP / 2 - 0.1), (2 * h, 2 * h, LIFT_DEEP - 0.2), steel, uv=3.0)
    looks.plate(v, rect(-h, h, -h, h), 0.0, 0.2, ramp_m, steel, uv=6.0)
    for i in range(8):  # warning stripes along the open ends
        for x in (-h + 0.25, h - 0.25):
            v.box((x, -h + 0.5 + i * (2 * h - 1.0) / 7, 0.006), (0.5, 0.45, 0.02), hazard if i % 2 else black)
    for s in (-1, 1):
        y = s * (h - 0.2)
        rbox(v, (0, y, 0.95), (2 * h, 0.4, 0.12), hazard, r=0.04)
        for x in np.linspace(-h + 0.2, h - 0.2, 6):
            v.box((x, y, 0.45), (0.14, 0.14, 0.9), steel)
        v.box((0, y, 0.45), (2 * h - 0.1, 0.04, 0.5), steel)
        for x in (-2.0, 2.0):  # the hoists the cables run through
            rbox(v, (x, s * 3.76, 1.25), (0.6, 0.4, 0.6), red, r=0.08)
        bar(c, 0, [h * (i / 2 - 1) for i in range(5)], (y - 0.2, y + 0.2), (0.0, 1.0), steel)
    for i in range(4):  # braces on the block's sides
        for s in (-1, 1):
            v.tube([(s * (h + 0.03), -h + 2 * h * i / 4, -LIFT_DEEP + 0.3), (s * (h + 0.03), -h + 2 * h * (i + 1) / 4, -0.4)], 0.07, gold, n=4)
            v.tube([(-h + 2 * h * i / 4, s * (h + 0.03), -LIFT_DEEP + 0.3), (-h + 2 * h * (i + 1) / 4, s * (h + 0.03), -0.4)], 0.07, gold, n=4)
    looks.letters(v, "64", 1.6, 0.04, crimson, T((0, 0, 0.012)) @ R(d(90), 4, "Z") @ R(d(-90), 4, "X"))
    cell_block(c, 2 * h, LIFT_DEEP, ramp_m)
    k.prop("sumo_film_ape_lift", "Big ape window cleaner's lift", v, c, ground="asphalt", friction=0.9, reach=8)


# ---------------------------------------------------------------- decor: biplanes, beams, beacon, birds, airship

def circling():
    """A biplane banked into its circle: it flies along +y around a middle at -x"""
    v, far = Mesh(), Mesh()
    biplane(v, far=far, matrix=R(d(-22), 4, "Y") @ M.Scale(1.12, 4))
    k.decor(A + "Biplane", v, far=far)


def beam():
    """A searchlight's beam, leaning out along +x and swinging around x"""
    v = Mesh()
    way = Vector((sin(d(34)), 0, cos(d(34))))
    turn = Vector((0, 0, 1)).rotation_difference(way).to_matrix().to_4x4()
    n, zs = 20, (0.0, 9.0, 20.0, 34.0, 50.0, 70.0)
    for wide, start in ((1.0, 0.6), (0.55, 0.35)):  # a bright core in a faint cone, both fade out: open rings, so no lid shows
        for mat, z0, z1 in zip(BEAMS, zs, zs[1:]):
            verts = [((start + 0.045 * z) * wide * cos(2 * pi * i / n), (start + 0.045 * z) * wide * sin(2 * pi * i / n), z) for z in (z0, z1) for i in range(n)]
            v.add(verts, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, matrix=turn)
    k.decor(A + "Beam", v)


def beacon():
    v = Mesh()
    v.ball((0, 0, 0), 0.45, redlamp, n=12)
    v.lathe([(0.05, 0.0), (0.9, 0.0), (0.9, 0.1), (0.05, 0.1)], redlamp, n=12, matrix=R(d(90), 4, "Y") @ T((0, 0, 0.2)))
    v.lathe([(0.3, 0.0), (1.6, 7.0)], BEAMS[1], n=10, matrix=R(d(90), 4, "Y"))
    k.decor(A + "Beacon", v)


def birds():
    """A flock of dark birds, flying along +y around a middle at -x"""
    v = Mesh()
    gen = np.random.default_rng(9)
    for i in range(9):
        p = Vector((gen.uniform(-3, 3), gen.uniform(-6, 6), gen.uniform(-2, 2)))
        flap = gen.uniform(-0.4, 0.5)
        for s in (-1, 1):
            v.add([tuple(p), tuple(p + Vector((s * 0.9, -0.3, 0.35 + flap))), tuple(p + Vector((s * 1.6, -0.6, 0.1 + flap * 1.5))),
                   tuple(p + Vector((0, -0.45, 0.12)))], [(0, 1, 2), (0, 1, 3), (1, 2, 3), (2, 0, 3)], black)
        v.ball(tuple(p), 0.18, black, n=6, scale=(1, 2, 1))
    k.decor(A + "Birds", v)


def airship():
    """Moored at the spire, its nose at the mast: the biplane's wire hangs from its gondola"""
    v, far = Mesh(), Mesh()
    cx, cz, half, r = -26.0, 50.0, 20.0, 6.5
    profile = [(max(0.05, r * sqrt(max(0.0, 1 - (t * t) ** 1.2))), half * t) for t in np.linspace(-1, 1, 15)]
    v.lathe(profile, silver, n=28, matrix=T((cx, 0, cz)) @ R(d(-90), 4, "Y"))
    far.lathe(profile[::3] + [profile[-1]], silver, n=10, matrix=T((cx, 0, cz)) @ R(d(-90), 4, "Y"))
    for t in np.linspace(-0.8, 0.8, 9):  # the frame shows through the skin
        rr = r * sqrt(max(0.0, 1 - (t * t) ** 1.2)) + 0.03
        looks.annulus(v, rr - 0.12, rr, -0.15, 0.15, steel, n=28, matrix=T((cx + half * t, 0, cz)) @ R(d(90), 4, "Y"))
    for a in range(4):  # the fins
        v.prism([(-half + 1.0, 0), (-half + 7.0, 0), (-half + 5.0, 4.5), (-half + 1.0, 4.8)], 0.25, red,
                matrix=T((cx, 0, cz)) @ R(d(45 + 90 * a), 4, "X") @ T((0, 0, r * 0.35)) @ R(d(90), 4, "X") @ R(d(-90), 4, "X"))
    rbox(v, (-29.0, 0, cz - r - 0.4), (7.0, 2.4, 2.0), steel, r=0.3)
    for i in range(5):
        v.box((-31.6 + 1.3 * i, 1.21, cz - r - 0.3), (0.8, 0.04, 0.7), glass)
        v.box((-31.6 + 1.3 * i, -1.21, cz - r - 0.3), (0.8, 0.04, 0.7), glass)
    for s in (-1, 1):
        v.ball((-33.0, s * 7.4, cz - 3.4), 1.0, steel, n=12, scale=(1.8, 0.7, 0.7))
        v.tube([(-33.0, s * 4.5, cz - 2.5), (-33.0, s * 7.0, cz - 3.3)], 0.12, steel, n=5)
    v.tube([(-6.6, 0, cz + 0.5), (SX - 0.4, 0, 48.6)], 0.25, steel, n=6)
    k.static(A + "Airship", v, far=far)


def propeller():
    v = Mesh()
    for a in (0, pi):
        v.box((0, 0, 0.9), (0.12, 0.35, 1.8), black, matrix=R(a, 4, "X"))
    v.lathe([(0.25, -0.2), (0.25, 0.2)], silver, n=8, matrix=R(d(90), 4, "Y"))
    k.decor(A + "Propeller", v)


def city():
    """Blocks with lit windows all around and below, streets with cars' lights, water towers on the roofs"""
    v = Mesh()
    v.box((-1.5, 8.5, -34.75), (274, 320, 0.5), ground)
    pitch, wide = 24.0, 7.0
    gen = np.random.default_rng(42)
    lines = np.arange(-5, 6) * pitch
    for x in lines:  # the streets, their cars' lights slide along them
        quad = [(x - wide / 2, -150.0), (x + wide / 2, -150.0), (x + wide / 2, 167.0), (x - wide / 2, 167.0)]
        verts = [(px, py, -34.47) for px, py in quad] + [(px, py, -34.49) for px, py in quad]
        v.add(verts, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], street_m,
              uvs=[[(py / 48, (px - x) / wide + 0.5) for px, py, _ in (verts[i] for i in f)] for f in
                   [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]])
    for y in lines:
        quad = [(-137.0, y - wide / 2), (134.0, y - wide / 2), (134.0, y + wide / 2), (-137.0, y + wide / 2)]
        verts = [(px, py, -34.44) for px, py in quad] + [(px, py, -34.46) for px, py in quad]
        v.add(verts, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], street_m,
              uvs=[[(px / 48, (py - y) / wide + 0.5) for px, py, _ in (verts[i] for i in f)] for f in
                   [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]])
    for cx in np.arange(-6, 6) * pitch + pitch / 2:
        for cy in np.arange(-6, 7) * pitch + pitch / 2:
            if max(abs(cx), abs(cy)) < 50:
                continue
            half = (pitch - wide) / 2
            x0, x1, y0, y1 = max(-138.5, cx - half), min(135.5, cx + half), max(-151.5, cy - half), min(168.5, cy + half)
            r = hypot(cx, cy)
            top = -34.4 + gen.uniform(5, 17) if r < 85 else -34.4 + gen.uniform(12, 22)
            building(v, x0, x1, y0, y1, -34.5, top, citym, roof)
            if r >= 85 and gen.random() < 0.6:  # a setback and a crown
                inset = gen.uniform(2.5, 4.0)
                building(v, x0 + inset, x1 - inset, y0 + inset, y1 - inset, top - 0.2, min(-5.0, top + gen.uniform(3, 8)), citym, roof)
            elif gen.random() < 0.45:  # a water tower
                px, py = gen.uniform(x0 + 3, x1 - 3), gen.uniform(y0 + 3, y1 - 3)
                for qx, qy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    v.tube([(px + qx * 1.1, py + qy * 1.1, top - 0.1), (px + qx * 1.0, py + qy * 1.0, top + 2.6)], 0.1, steel, n=4)
                v.lathe([(1.5, top + 2.5), (1.5, top + 5.0), (1.6, top + 5.2), (0.1, top + 6.4)], [leather, leather, roof, roof, roof], n=10, matrix=T((px, py, 0)))
    k.static(A + "City", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=5)
    a.put(A + "Floors", 0, 0)
    for name in ("Tower", "Ape", "City", "Airship"):
        a.put(A + name, 0, 0, solid=False)
    warm, moon, red_, white = (1.0, 0.72, 0.42), (0.55, 0.65, 1.0), (1.0, 0.22, 0.12), (1.0, 0.95, 0.85)
    for x, y in [(34, 9), (34, 14.5), (34, 20), (34, 25.5), (30, 30), (34, -9), (34, -15), (34, -21),  # all in the east, from where one sees his face
                 *turned([(U1 + 3.5, -2.7), (U1 + 3.5, 2.7)], 45), *turned([(U1 + 3.5, -2.7), (U1 + 3.5, 2.7)], 315)]:
        a.spawn(x, y, round(degrees(np.arctan2(-y, 3 - x)), 1), LOW)
    for x, y, z in ((-6.5, 11.8, HIGH), (5.5, -11.8, HIGH), (-14.0, 12.5, HIGH), (15.0, 10.0, HIGH), (-13.0, 20.2, HIGH), (13.0, -20.2, HIGH),
                    (-30.0, 8.0, LOW), (0.0, 31.0, LOW)):
        a.goal(x, y, z)
    for x, y in ((10, 31), (20, -32)):
        a.goal(x, y, LOW)
    for q in (135, 225):
        a.goal(*turned([(U1 + 4.6, 0)], q)[0], LOW)
    for x, y in ((0, 31), (0, -31), (-30, -2), (34, -8), (34, 18)):
        a.light(x, y, 11, warm, 10, 40)
    for i, q in enumerate(CORNERS):
        a.light(*turned([(U1 + 3, 0)], q)[0], 10, moon if i % 2 else warm, 9, 36)
    for s in (1, -1):
        a.light(-9, s * 15, 25, moon, 14, 42)  # along his back and arms
        a.light(-13 * s, 20.2 * s, 16, warm, 10, 40)
    a.light(19, 5, 25, white, 14, 45)  # on his face
    a.light(16, -9, 12, warm, 11, 40)  # from the roof up to his chest
    a.light(CRANE[0], CRANE[1], 16, (1.0, 0.6, 0.25), 10, 38)
    a.light(LIFT_X, 0, 14, (1.0, 0.6, 0.25), 9, 36)
    return a


floors()
tower()
ape()
head()
jaw()
chest()
fist()
plane()
crane()
lift()
circling()
beam()
beacon()
birds()
airship()
propeller()
city()

beat = dict(warn=1.8, out=4.2, hold=0.8, back=3.6)
beat["wait"] = round(BEAT - sum(beat.values()), 3)
parts = []
for s, phase in ((1, 3.0), (-1, 3.0 + BEAT / 2)):  # one hand always holds on
    x, y, z = HINGE[0], s * HINGE[1], HINGE[2]
    y0, y1 = sorted((s * (FIST_AT - FIST - 0.1), s * (FIST_AT + FIST + 0.1)))
    parts.append(dict(type="snap", model="sumo_film_ape_fist", position=kit.world(x, y, z), heading=0 if s > 0 else 180, **{"from": UP, "to": round(DOWN, 3)}, windup=WINDUP,
                      phase=phase, warnSound="roar", hitSound="stomp", reach=19,
                      crush={"from": kit.world(x - 2.2, y0, HIGH - 0.1), "to": kit.world(x + 2.2, y1, HIGH + 2.2)}, **beat))
parts.append(dict(type="swing", model="sumo_film_ape_plane", position=kit.world(*PIVOT), heading=0, angle=SWING, period=14.0, phase=0.0, reach=WIRE + 6))
parts.append(dict(type="turntable", model="sumo_film_ape_crane", position=kit.world(*CRANE, HIGH), startAngle=90, speedStart=0.7, speedEnd=1.05, speedUpTime=150,
                  reach=CRANE_R + 1))
parts.append(dict(type="lift", model="sumo_film_ape_lift", position=kit.world(LIFT_X, 0, LOW), travel=HIGH - LOW, wait=4.0, move=7.0, phase=0.0, reach=6,
                  joint=kit.JOINT, deck=True))
for i, (radius, height, speed, start) in enumerate(((22.0, 30.0, 4 * pi / BEAT, 20), (20.0, 35.5, 0.62, 150), (15.0, 41.0, 0.7, 265))):
    parts.append(kit.decor(A + "Biplane", type="turntable", position=kit.world(0, 0, height), startAngle=start, speedStart=speed, speedEnd=speed, speedUpTime=60,
                           offset=[radius, 0, 0]))
for (x, y), out, period in zip(LAMPS, (45, 135, 225, 315), (9.0, 11.0, 10.0, 12.5)):
    parts.append(kit.decor(A + "Beam", type="swing", position=kit.world(x, y, HIGH + 1.9), heading=out, angle=20, period=period, phase=period * 0.3))
parts.append(kit.decor(A + "Beacon", type="turntable", position=kit.world(SX, 0, 57.2), startAngle=0, speedStart=1.5, speedEnd=1.5, speedUpTime=60))
parts.append(kit.decor(A + "Birds", type="turntable", position=kit.world(SX, 0, 22.0), startAngle=40, speedStart=0.22, speedEnd=0.22, speedUpTime=60, offset=[36, 0, 0]))
for s in (-1, 1):
    parts.append(kit.decor(A + "Propeller", type="roll", position=kit.world(-31.15, s * 7.4, 46.6), heading=0, startAngle=0, speedStart=5, speedEnd=5, speedUpTime=60))
roar = BEAT / 8 - (beat["wait"] - 3.0 + 1.0)  # his head is back and his mouth open 1 s into every warning
for name, angle, later in (("Head", 5, BEAT / 4), ("Jaw", 7, 0)):
    parts.append(kit.decor(A + name, type="swing", position=kit.world(*NECK), heading=90, angle=angle, period=BEAT / 2, phase=round((roar + later) % (BEAT / 2), 3)))
parts.append(kit.decor(A + "Chest", type="slide", position=kit.world(3.0, 0, 17.0), heading=0, travel=0.35, wait=0.4, move=1.7, phase=0))
print(f"ramps {RAMP_L:.2f} m long, from x {X_TOP} to {X_END}; plane {WIRE * radians(SWING) * 2 * pi / 14.0:.1f} m/s at the bottom")
k.save(arena(), parts, safezone=45, environment={"theme": "lanterns"})
