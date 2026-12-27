"""Makes the arena BalloonHouse: a crooked little wooden house that hundreds of balloons pull into a bright sky, in low gravity.

Run from the repo root: blender -b --factory-startup --python tools/moving/balloon_house.py

                 M M M M M M M M M M M M M M M M M        M  the table mountain, z 2.7, waterfalls down its sides
                 M M M M M M M M M M M M M M M M M           and a big rainbow bird at its back
                         |r|          S S S S             S  a rock ledge of the mountain
                         |r|          L L L L             r  the rope bridge, a ramp of 7.7 degrees with rails
                         |r|          L L L L             L  LIFT: a garden patch under a balloon bunch
              G G G G G G G G G G G G G G                 G  the house garden, z 0, the house in its middle
      W W W   G G G G G   house   G G G G G               H  the porch: a giant party horn shoots out of the door
      W W W R R G G G G G G H G G G G G F F >> F F  E E E R  ROCK: a garden hung at the edge of the garden, it rocks
      W W W R R G G G G G G H G G G G G F F >> F F  E E E    8 degrees, its far end flings cars over 8 m to W
        |w|           horn path   |g|            |e|      F  FERRY: a garden patch that drifts from G to E and back
  A A A A A A A A A A A A A A A A A A A A A A A A A A A   W, E  small gardens hung from their own balloons, z 0
  A A A A A A A A cups A A A A A A A A A A A A A A A A A  w g e  plank ramps to the airship's back, z -1.5
                                                          A  the airship, its flat back a road; cups: its anemometer
Low gravity, -5.5. Five parts that cars touch: the lift, the ferry, the rocking garden, the anemometer (turntable, it sweeps
over the airship's road) and the party horn (punch, honks before it strikes, towards the open south edge of the garden).
Decor: the big bunch above the chimney and smaller ones over every patch, loose balloons, clouds, the bird's wings, a kite,
the weather vane and the airship's propeller.
"""
import sys
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, cloud, noise, rbox, tint  # noqa: E402

A = "BalloonHouse_"
k = kit.Kit("BalloonHouse")
rng = np.random.default_rng(1909)

MZ, AZ = 2.7, -1.5  # m, the top of the mountain and the airship's back
GARDEN = (-17.0, 17.0, -18.0, 12.0)  # x0, x1, y0, y1 of the house garden
MOUNT = (-26.0, 26.0, 32.0, 54.0)
SPUR = (5.0, 17.0, 24.0, 32.0)  # the ledge the lift rises to
BRIDGE = (-12.0, -5.0)  # x of the rope bridge, from the garden (y 12) to the mountain (y 32)
WEST, EAST = (-52.0, -38.0, -22.0, -6.0), (38.0, 52.0, -22.0, -6.0)
DECK = (-51.0, 51.0, -47.5, -36.5)  # the airship's back
GANG = (9.0, 16.0)  # x of the gangway from the garden down to the airship
SIDE_RAMP = (41.5, 48.5)  # |x| of the ramps from W and E down to the airship
HOUSE = (-6.0, 6.0, -9.0, 1.0)
DOOR = (-3.9, -1.1, 3.0)  # x0, x1 and height of the door the horn comes out of
HORN_X, HORN_Z, HORN_Y, HORN_LONG, HORN_R, HORN_TRAVEL = -2.5, 1.45, -9.3, 9.0, 1.1, 7.0
LIFT = (11.0, 18.0, 12.0, 11.92)  # x, y of its middle, its size along x and y
LIFT_DEEP = 4.0
FERRY = (22.54, -12.0, 11.0, 11.0)  # x, y of its middle when it lies at the garden, size along x and y
FERRY_TRAVEL = EAST[0] - kit.SEAM - FERRY[2] / 2 - FERRY[0]
ROCK = (-17.0, -11.0, 13.0, 12.0)  # x, y of its hinge, how far it reaches to the west, how wide
ROCK_ANGLE, ROCK_PERIOD = 8.0, 10.0
CUPS = (-24.0, -49.1)  # the anemometer's axis, beside the airship's road
CUP_ARM, CUP_R, CUP_Z = 7.0, 1.2, 1.62
HULL_Z, HULL_R, HULL_L = AZ - 0.2 - 5.5, 5.5, 58.0  # the axis of the airship, its radius and half its length
KNOT = (3.0, -2.5, 21.0)  # where the strings of the big bunch meet, above the chimney
CHIMNEY = (3.0, -2.5)


def d(v):
    return radians(v)


def flat(v, steps=40):
    return np.round(np.clip(v, 0, 1) * steps) / steps


UP_X = R(d(90), 4, "Y")  # what is made along z then points to +x


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def cbox(m, xs, ys, zs, mat):
    m.box(((xs[0] + xs[1]) / 2, (ys[0] + ys[1]) / 2, (zs[0] + zs[1]) / 2), (xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0]), mat)


# ---------------------------------------------------------------- textures: 7 pictures

def grass():
    blades = noise(128) * 0.5 + noise(256) * 0.5
    patches = cloud(3)
    stripe = 0.9 + 0.1 * (np.floor(X * 2) % 2)  # mown
    rgb = tint((0.5 + 0.35 * patches + 0.3 * blades) * stripe, (0.3, 0.62, 0.14))
    for _ in range(70):  # daisies and buttercups
        px, py = rng.random(2)
        dist = np.hypot(((X - px + 0.5) % 1 - 0.5) * 512, ((Y - py + 0.5) % 1 - 0.5) * 512)
        rgb[dist < 2.6] = (1.0, 0.95, 0.85) if rng.random() < 0.6 else (1.0, 0.82, 0.1)
        rgb[dist < 1.0] = (1.0, 0.75, 0.1)
    return flat(rgb, 48), blades * 0.6 + patches * 0.4


def rock():
    """Sandstone in soft layers with cracks, and moss in patches"""
    c = cloud(4)
    layers = 0.5 + 0.5 * np.sin(2 * pi * (Y * 5 + 0.5 * noise(3)))
    cracks = 1 - np.clip(1 - np.abs(noise(6, 2) - 0.5) * 30, 0, 1) * 0.6
    rgb = tint((0.6 + 0.15 * layers + 0.4 * c) * cracks, (0.62, 0.5, 0.4))
    mossy = np.clip((cloud(3) - 0.42) * 6, 0, 1)
    rgb = looks.mix(rgb, tint(0.5 + 0.6 * noise(90), (0.25, 0.5, 0.12)), mossy)
    return flat(rgb, 48), layers * 0.25 + c * 0.6 * cracks + 0.2 * mossy * noise(90)


def water():
    streak = noise(24, 3) * 0.6 + noise(48, 6) * 0.4
    foam = np.clip(streak * 2.2 - 1.1, 0, 1)
    return flat(looks.mix(tint(0.7 + 0.3 * streak, (0.35, 0.68, 0.95)), (1, 1, 1), foam), 32)


rgb, height = grass()
GRASS, GRASS_NM = k.texture("grass", rgb), k.normal("grass", height, 2.5)
rgb, height = rock()
ROCK_T, ROCK_NM = k.texture("rock", rgb), k.normal("rock", height, 3.0)
rgb, height = looks.planks((0.9, 0.86, 0.78), count=6, worn=0.15)
PLANK, PLANK_NM = k.texture("planks", flat(rgb, 48)), k.normal("planks", height, 2.5)
WATER = k.texture("water", water())

lawn = k.material("lawn", texture=GRASS, normal=GRASS_NM, rough=0.85)
meadow = k.material("meadow", (1.0, 0.95, 0.7), texture=GRASS, normal=GRASS_NM, rough=0.85)  # the small gardens, more yellow
patch = k.material("patch", (0.8, 1.05, 0.9), texture=GRASS, normal=GRASS_NM, rough=0.85)  # the ones that move
moss = k.material("moss", (0.8, 1.0, 0.65), texture=ROCK_T, normal=ROCK_NM, rough=0.8)
cliff = k.material("cliff", (1.0, 0.82, 0.7), texture=ROCK_T, normal=ROCK_NM, rough=0.85)
soil = k.material("soil", (0.55, 0.38, 0.26), texture=ROCK_T, normal=ROCK_NM, rough=0.9)
stone = k.material("stone", (0.75, 0.75, 0.78), texture=ROCK_T, normal=ROCK_NM, rough=0.8)
deckwood = k.material("deckwood", (0.72, 0.5, 0.32), texture=PLANK, normal=PLANK_NM, rough=0.6)
bridgewood = k.material("bridgewood", (0.85, 0.65, 0.42), texture=PLANK, normal=PLANK_NM, rough=0.7)
siding = k.material("siding", (0.62, 0.98, 1.0), texture=PLANK, normal=PLANK_NM, rough=0.55)
gable = k.material("gable", (1.0, 0.82, 0.42), texture=PLANK, normal=PLANK_NM, rough=0.55)
baywall = k.material("baywall", (0.85, 0.65, 0.95), texture=PLANK, normal=PLANK_NM, rough=0.55)
shingle = k.material("shingle", (0.42, 0.4, 0.62), texture=PLANK, normal=PLANK_NM, rough=0.7)
brick = k.material("brick", (0.85, 0.35, 0.25), texture=PLANK, normal=PLANK_NM, rough=0.8)
fall = k.material("fall", (0.85, 0.95, 1.0), texture=WATER, rough=0.1, glow=(0.12, 0.16, 0.2), scroll=(0, 1, 0.5))
stream = k.material("stream", (0.8, 0.92, 1.0), texture=WATER, rough=0.1, glow=(0.08, 0.1, 0.14), scroll=(0, 1, 0.25))
white = k.material("white", (0.95, 0.95, 0.92), rough=0.4)
trim_white = k.material("trimwhite", (1.0, 0.98, 0.9), rough=0.4, glow=(0.35, 0.34, 0.3))
trim_orange = k.material("trimorange", (1.0, 0.5, 0.08), rough=0.4, glow=(0.5, 0.22, 0.03))
trim_pink = k.material("trimpink", (1.0, 0.35, 0.6), rough=0.4, glow=(0.5, 0.15, 0.28))
trim_red = k.material("trimred", (0.95, 0.12, 0.1), rough=0.4, glow=(0.45, 0.05, 0.04))
trim_yellow = k.material("trimyellow", (1.0, 0.85, 0.1), rough=0.4, glow=(0.45, 0.38, 0.03))
trim_cyan = k.material("trimcyan", (0.1, 0.85, 1.0), rough=0.4, glow=(0.04, 0.38, 0.45))
red = k.material("red", (0.85, 0.08, 0.06), rough=0.4)
pink = k.material("pink", (0.95, 0.4, 0.55), rough=0.5)
yellow = k.material("yellow", (1.0, 0.8, 0.1), rough=0.45)
green = k.material("green", (0.15, 0.6, 0.15), rough=0.6)
leaf = k.material("leaf", (0.12, 0.55, 0.12), normal=GRASS_NM, rough=0.6)
darkleaf = k.material("darkleaf", (0.05, 0.32, 0.1), normal=GRASS_NM, rough=0.6)
bark = k.material("bark", (0.45, 0.3, 0.18), texture=ROCK_T, normal=ROCK_NM, rough=0.9)
wood = k.material("wood", (0.55, 0.36, 0.2), texture=PLANK, normal=PLANK_NM, rough=0.7)
rope = k.material("rope", (0.75, 0.62, 0.42), rough=0.9)
string = k.material("string", (0.95, 0.95, 0.95), rough=0.6, glow=(0.15, 0.15, 0.15))
glass = k.material("glass", (1.0, 0.85, 0.55), rough=0.2, glow=(0.9, 0.65, 0.3))
dark = k.material("dark", (0.04, 0.03, 0.03), rough=0.8)
brass = k.material("brass", (0.9, 0.68, 0.3), rough=0.25, metal=0.85)
iron = k.material("iron", (0.2, 0.2, 0.22), rough=0.5, metal=0.6)
silver = k.material("silver", (0.78, 0.8, 0.84), rough=0.35, metal=0.4)
silver2 = k.material("silverb", (0.62, 0.64, 0.7), rough=0.4, metal=0.4)
leather = k.material("leather", (0.42, 0.24, 0.12), rough=0.6)
cloudy = k.material("cloud", (1.0, 1.0, 1.0), rough=0.9, glow=(0.45, 0.47, 0.52))
orange = k.material("orange", (1.0, 0.45, 0.05), rough=0.4)
BALLOON_COLORS = ((1.0, 0.08, 0.08), (1.0, 0.45, 0.02), (1.0, 0.88, 0.05), (0.15, 0.85, 0.15), (0.05, 0.75, 1.0), (0.12, 0.25, 1.0),
                  (0.6, 0.15, 1.0), (1.0, 0.3, 0.7))
BALLOON = [k.material(f"balloon{chr(97 + i)}", c, rough=0.25, glow=tuple(v * 0.32 for v in c)) for i, c in enumerate(BALLOON_COLORS)]
FEATHER = [BALLOON[i] for i in (5, 6, 7, 0, 1, 2, 3, 4)]


# ---------------------------------------------------------------- shapes

def slab(m, x0, x1, y0, y1, z0, z1, mat, t=0.6, inset=0.0):
    """A closed block, its top sloped from z0 at y0 to z1 at y1, t thick. inset: its bottom is that much shorter at both ends"""
    verts = [(x0, y0 + inset, z0 - t), (x1, y0 + inset, z0 - t), (x1, y1 - inset, z1 - t), (x0, y1 - inset, z1 - t),
             (x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)]
    m.add(verts, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)


def ramp(m, x0, x1, y0, y1, z0, z1, floor, side, trim, t=0.6, w=0.35, inset=0.4):
    """A ramp along y with a trim along both sides; its ends lie exactly on the floors it joins, its bottom is shorter so no face
    lies in the plane of theirs"""
    xs = [x0, x0 + w, x1 - w, x1]
    verts = [(x, y0, z0) for x in xs] + [(x, y1, z1) for x in xs]
    verts += [(x0, y0 + inset, z0 - t), (x1, y0 + inset, z0 - t), (x1, y1 - inset, z1 - t), (x0, y1 - inset, z1 - t)]
    faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (0, 4, 11, 8), (3, 9, 10, 7), (8, 9, 3, 2, 1, 0), (4, 5, 6, 7, 10, 11), (8, 11, 10, 9)]
    m.add(verts, faces, [trim, floor, trim, side, side, side, side, side], uv=3.0)


def perimeter(x0, x1, y0, y1, n):
    corners, out = rect(x0, x1, y0, y1), []
    total = 2 * ((x1 - x0) + (y1 - y0))
    for i in range(n):
        left = total * i / n
        for a, b in zip(corners, corners[1:] + corners[:1]):
            seg = hypot(b[0] - a[0], b[1] - a[1])
            if left <= seg:
                out.append((a[0] + (b[0] - a[0]) * left / seg, a[1] + (b[1] - a[1]) * left / seg))
                break
            left -= seg
    return out


def chunk(m, box, top, depth, mat, seed, n=36, roots=8, root_mat=None, pipes=0):
    """The torn-out earth below a floor: from just inside its outline down to a ragged point, with roots and broken pipes"""
    r = np.random.default_rng(seed)
    x0, x1, y0, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    outline = perimeter(x0, x1, y0, y1, n)
    levels = ((0.0, 0.985), (0.1, 0.9), (0.28, 0.74), (0.48, 0.55), (0.68, 0.36), (0.86, 0.18), (1.0, 0.04))
    rings = []
    for li, (t, s) in enumerate(levels):
        ring = []
        for px, py in outline:
            j = 1 + (r.random() - 0.5) * 0.3 * (0 < t < 1)
            ring.append((cx + (px - cx) * s * j, cy + (py - cy) * s * j, top - depth * t + (r.random() - 0.5) * depth * 0.08 * (0 < t < 1)))
        rings.append(ring)
    m.loft(rings, mat, uv=4.0)
    for i in range(roots):
        a = r.random() * 2 * pi
        p = rings[1][int(r.random() * n)]
        out = Vector((p[0] - cx, p[1] - cy, 0)).normalized()
        start = Vector(p) - out * 0.3
        pts = [start + out * (0.6 * q) + Vector((cos(a) * 0.3 * q, sin(a) * 0.3 * q, -depth * 0.12 * q - 0.2 * q * q)) for q in range(5)]
        m.tube(pts, [0.22, 0.17, 0.12, 0.08, 0.03], root_mat or bark, n=5)
    for i in range(pipes):
        p = Vector(rings[2][int(r.random() * n)])
        out = Vector((p.x - cx, p.y - cy, 0)).normalized()
        a, b = p - out * 0.6, p + out * 1.4 + Vector((0, 0, -0.3))
        m.tube([a, b], 0.28, iron, n=8)
        turn = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        looks.annulus(m, 0.22, 0.4, -0.1, 0.1, brass, n=10, matrix=T(b) @ turn)


def balloon(m, p, r, mat, n=8, knot=True):
    m.ball(p, r, mat, n=n, scale=(1, 1, 1.2))
    if knot:
        m.lathe([(0.02, -r * 1.36), (r * 0.16, -r * 1.24), (0.02, -r * 1.12)], mat, n=4, matrix=T(p))


def bunch(v, far, center, radii, count, r, knot, strings=0, seed=1, inner=0.25):
    """Balloons on an egg around center, strings from the lowest to the knot. far gets bigger, simpler ones"""
    g = np.random.default_rng(seed)
    placed = []
    for i in range(count):
        u, w = g.random() * 2 - 1, g.random() * 2 * pi
        s = 1 - inner * g.random() ** 3
        p = Vector((center[0] + radii[0] * s * sqrt(1 - u * u) * cos(w), center[1] + radii[1] * s * sqrt(1 - u * u) * sin(w), center[2] + radii[2] * s * u))
        mat = BALLOON[int(g.random() * len(BALLOON))]
        rr = r * (0.85 + 0.3 * g.random())
        balloon(v, p, rr, mat)
        placed.append((p, rr, mat))
    if far is not None:
        for p, rr, mat in placed[::3]:
            far.ball(p, rr * 1.5, mat, n=6, scale=(1, 1, 1.15))
    for p, rr, mat in sorted(placed, key=lambda q: q[0].z)[:strings]:
        v.tube([Vector(knot), p - Vector((0, 0, rr * 1.3))], 0.025, string, n=3)
    return placed


def leafy(m, base, heading, length, width, rise, droop, mat, parts=6, thick=0.05):
    """A palm frond, fern or feather: a thin strip that rises and droops, widest in its middle"""
    base, a = Vector(base), d(heading)
    way, up = Vector((cos(a), sin(a), 0)), Vector((0, 0, 1))
    side = Vector((-sin(a), cos(a), 0))
    rings = []
    for i in range(parts + 1):
        t = i / parts
        p = base + way * length * t + up * (rise * length * t - droop * length * t * t)
        w = width * sin(pi * min(t, 0.97)) * 0.5 + 0.02
        rings.append([p + side * w, p + up * thick, p - side * w, p - up * thick])
    m.loft(rings, mat)


def palm(m, c, base, lean=(0.0, 0.0), high=7.0, seed=3):
    g = np.random.default_rng(seed)
    base = Vector(base)
    pts = [base + Vector((lean[0] * (i / 5) ** 2, lean[1] * (i / 5) ** 2, high * i / 5)) for i in range(6)]
    m.tube(pts, [0.42, 0.36, 0.32, 0.28, 0.25, 0.22], bark, n=8)
    for i in range(1, 6):
        looks.annulus(m, 0.2, 0.38 - 0.03 * i, -0.06, 0.06, bark, n=8, matrix=T(pts[i] - Vector((0, 0, 0.6))))
    top = pts[-1]
    for i in range(9):
        leafy(m, top, 40 * i + g.random() * 20, 4.2 + g.random(), 1.1, 0.55, 0.9, leaf if i % 2 else darkleaf)
    for i in range(4):
        m.ball(top + Vector((0.35 * cos(i * 1.6), 0.35 * sin(i * 1.6), -0.35)), 0.22, wood, n=6)
    if c is not None:
        c.box((base.x, base.y, base.z + 2.5), (0.9, 0.9, 5.0), bark)


def picket_fence(v, c, a, b, z=0.0, every=2.4, lamps=False):
    """White pickets from a to b on a floor, with posts and two rails; its collision a wall 1.05 m high"""
    a, b = Vector((*a, z)), Vector((*b, z))
    way = (b - a).normalized()
    turn = R(atan2(way.y, way.x), 4, "Z")
    long = (b - a).length
    for i in range(int(long / 0.3) + 1):
        p = a + way * min(long, 0.15 + 0.3 * i)
        if (p - a).length > long - 0.1:
            break
        v.box((0, 0, 0), (0.11, 0.04, 0.94), white, matrix=T(p + Vector((0, 0, 0.47))) @ turn)
        v.lathe([(0.075, 0.0), (0.01, 0.13)], white, n=4, matrix=T(p + Vector((0, 0, 0.94))) @ turn @ R(d(45), 4, "Z"))
    posts = max(1, round(long / every))
    for i in range(posts + 1):
        p = a + way * long * i / posts
        rbox(v, p + Vector((0, 0, 0.55)), (0.16, 0.16, 1.1), white, r=0.03)
        if lamps and i in (0, posts):
            rbox(v, p + Vector((0, 0, 1.4)), (0.1, 0.1, 0.6), iron, r=0.02)
            v.ball(p + Vector((0, 0, 1.92)), 0.24, glass, n=10)
            v.lathe([(0.05, 2.12), (0.3, 2.18), (0.05, 2.3)], iron, n=8, matrix=T(p))
        else:
            v.ball(p + Vector((0, 0, 1.16)), 0.1, white, n=6)
    for h in (0.3, 0.75):
        v.tube([a + Vector((0, 0, h)) + way * 0.05, b + Vector((0, 0, h)) - way * 0.05], 0.035, white, n=4)
    if c is not None:
        mid = (a + b) / 2
        c.box((0, 0, 0), (long, 0.24, 1.05), white, matrix=T(mid + Vector((0, 0, 0.525))) @ turn)


# ---------------------------------------------------------------- the floors: one collision for all fixed ones

def ground():
    v, c = Mesh(), Mesh()
    # collision: closed blocks whose edges meet exactly
    x0, x1, y0, y1 = GARDEN
    # its west side goes in below the top: the rocking garden's hinge is right there, and its underside swings towards it
    verts = [(x0 + 0.4, y0, -1.2), (x1, y0, -1.2), (x1, y1, -1.2), (x0 + 0.4, y1, -1.2), (x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)]
    c.add(verts, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], lawn)
    for box in (WEST, EAST):
        cbox(c, box[:2], box[2:], (-1.0, 0.0), meadow)
    cbox(c, MOUNT[:2], MOUNT[2:], (MZ - 4.0, MZ), moss)
    cbox(c, SPUR[:2], SPUR[2:], (MZ - 4.0, MZ), moss)
    cbox(c, DECK[:2], DECK[2:], (AZ - 0.6, AZ), deckwood)
    slab(c, BRIDGE[0], BRIDGE[1], GARDEN[3], MOUNT[2], 0.0, MZ, bridgewood)
    slab(c, GANG[0], GANG[1], DECK[3], GARDEN[2], AZ, 0.0, bridgewood)
    for s, box in ((-1, WEST), (1, EAST)):
        xs = sorted((s * SIDE_RAMP[0], s * SIDE_RAMP[1]))
        slab(c, xs[0], xs[1], DECK[3], box[2], AZ, 0.0, bridgewood)
    for x in (BRIDGE[0] - 0.22, BRIDGE[1]):  # the rope bridge's rails, outside it
        slab(c, x, x + 0.22, GARDEN[3], MOUNT[2], 1.05, MZ + 1.05, rope, t=1.05)

    # what one sees, with the same outlines
    looks.plate(v, rect(*GARDEN), 0.0, 1.2, lawn, soil, trim=trim_white, uv=6.0)
    chunk(v, GARDEN, -1.0, 13.0, soil, 11, n=44, roots=14, pipes=3)
    for box, seed in ((WEST, 12), (EAST, 13)):
        looks.plate(v, rect(*box), 0.0, 1.0, meadow, soil, trim=trim_pink, uv=6.0)
        chunk(v, box, -0.8, 7.0, soil, seed, n=28, roots=7, pipes=1)
        knot = Vector(((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, 12.0))
        for x in box[:2]:  # the strings of its bunch, from stakes under its corners
            for y in box[2:]:
                stake = Vector((x + 0.25 * (1 if x > knot.x else -1), y + 0.25 * (1 if y > knot.y else -1), -0.5))
                v.tube([stake, knot], 0.03, string, n=3)
                v.tube([stake - Vector((0, 0, 0.6)), stake + Vector((0, 0, 0.1))], 0.1, wood, n=5)
    ramp(v, BRIDGE[0], BRIDGE[1], GARDEN[3], MOUNT[2], 0.0, MZ, bridgewood, wood, trim_yellow)
    ramp(v, GANG[0], GANG[1], DECK[3], GARDEN[2], AZ, 0.0, bridgewood, wood, trim_yellow)
    for s, box in ((-1, WEST), (1, EAST)):
        xs = sorted((s * SIDE_RAMP[0], s * SIDE_RAMP[1]))
        ramp(v, xs[0], xs[1], DECK[3], box[2], AZ, 0.0, bridgewood, wood, trim_yellow)
        for x in xs:  # rope hand lines low under the edge, posts below the floor
            for q in range(6):
                y = DECK[3] + (box[2] - DECK[3]) * q / 5
                z = AZ + (0.0 - AZ) * q / 5
                v.tube([(x, y, z - 1.2), (x, y, z - 0.25)], 0.12, wood, n=6)
    # the rope bridge: posts, hand ropes and netting outside its edges, where its collision has the rails
    for x in (BRIDGE[0] - 0.11, BRIDGE[1] + 0.11):
        for q in range(9):
            y = GARDEN[3] + (MOUNT[2] - GARDEN[3]) * q / 8
            z = MZ * q / 8
            rbox(v, (x, y, z + 0.1), (0.24, 0.24, 2.4), wood, r=0.04)
            v.ball((x, y, z + 1.32), 0.14, wood, n=6)
        for h, sag in ((1.05, 0.35), (0.55, 0.25)):
            looks.rope(v, (x, GARDEN[3], h), (x, MOUNT[2], MZ + h), sag, 0.06, rope, parts=16)
        for q in range(16):
            y = GARDEN[3] + (MOUNT[2] - GARDEN[3]) * (q + 0.5) / 16
            z = MZ * (q + 0.5) / 16
            v.tube([(x, y - 0.6, z + 0.05), (x, y + 0.6, z + 0.85)], 0.025, rope, n=3)
            v.tube([(x, y + 0.6, z + 0.12), (x, y - 0.6, z + 0.8)], 0.025, rope, n=3)
    # the party horn's path: red and yellow chevrons, flush
    for q in range(6):
        y = HORN_Y - 0.9 - 1.15 * q
        pts = [(HORN_X - 1.2, y), (HORN_X, y - 0.7), (HORN_X + 1.2, y), (HORN_X + 1.2, y - 0.55), (HORN_X, y - 1.25), (HORN_X - 1.2, y - 0.55)]
        looks.plate(v, pts[::-1], 0.01, 0.03, red if q % 2 else yellow)
    # a stone path from the porch to the gangway, flush
    for q in range(9):
        looks.plate(v, looks.circle(0.55 + 0.1 * (q % 3), 9, 1.5 + 1.6 * q, -13.5 - 0.4 * (q % 2), start=q), 0.01, 0.03, stone)
    # the anemometer's reach on the airship's back
    for q in range(-7, 8):
        a0 = 90 + 7 * q
        if q % 2 == 0:
            arc = looks.sector(CUP_ARM + CUP_R - 0.25, CUP_ARM + CUP_R, a0 - 3.5, a0 + 3.5, 1.0)
            looks.plate(v, [(CUPS[0] + px, CUPS[1] + py) for px, py in arc], AZ + 0.01, 0.03, trim_yellow)
    # the airship's back: planks between red trims
    looks.plate(v, rect(*DECK), AZ, 0.6, deckwood, leather, trim=trim_red, uv=5.0)
    # picket fences with wide openings
    for a, b in (((GARDEN[0], -1.0), (GARDEN[0], GARDEN[3])), ((GARDEN[0], GARDEN[3]), (BRIDGE[0] - 1.5, GARDEN[3])),
                 ((-3.5, GARDEN[3]), (3.5, GARDEN[3])), ((GARDEN[1], 0.0), (GARDEN[1], GARDEN[3])), ((GARDEN[0], GARDEN[2]), (-8.0, GARDEN[2])),
                 ((WEST[0], -19.5), (WEST[0], -8.5)), ((EAST[1], -19.5), (EAST[1], -8.5))):
        sx = 0.12 if a[0] == b[0] and a[0] < 0 else -0.12 if a[0] == b[0] else 0
        sy = 0.12 if a[1] == b[1] and a[1] < 0 else -0.12 if a[1] == b[1] else 0
        picket_fence(v, c, (a[0] + sx, a[1] + sy), (b[0] + sx, b[1] + sy), lamps=True)
    # dressing at the edges of the small gardens: a bird bath, a bench; lamps at the corners of the airship's back
    looks.revolve(v, [(0.05, 0.0), (0.5, 0.0), (0.5, 0.15), (0.2, 0.3), (0.2, 0.75), (0.6, 0.85), (0.65, 1.0), (0.05, 0.92)], stone, n=16,
                  matrix=T((WEST[0] + 0.75, -8.0, 0)))
    v.lathe([(0.55, 0.9), (0.55, 0.93)], stream, n=16, matrix=T((WEST[0] + 0.75, -8.0, 0)))
    c.box((WEST[0] + 0.75, -8.0, 0.5), (1.3, 1.3, 1.0), stone)
    bench = T((EAST[1] - 0.65, -14.0, 0)) @ R(d(90), 4, "Z")
    rbox(v, (0, 0, 0.5), (2.6, 0.55, 0.08), wood, r=0.02, matrix=bench)
    for q in range(3):
        rbox(v, (0, 0.28, 0.65 + 0.16 * q), (2.6, 0.06, 0.1), wood, r=0.02, matrix=bench)
    for x in (-1.15, 1.15):
        rbox(v, (x, 0, 0.42), (0.1, 0.55, 0.84), iron, r=0.02, matrix=bench)
        rbox(v, (x, 0.28, 0.7), (0.1, 0.06, 0.65), iron, r=0.02, matrix=bench)
    c.box((0, 0.05, 0.53), (2.7, 0.65, 1.05), wood, matrix=bench)
    for x in (DECK[0] + 0.5, DECK[1] - 0.5, 24.0):
        p = Vector((x, DECK[2] + 0.5, AZ))
        looks.revolve(v, [(0.05, 0.0), (0.35, 0.0), (0.3, 0.3), (0.12, 0.4), (0.12, 2.3), (0.05, 2.35)], brass, n=10, matrix=T(p))
        v.ball(p + Vector((0, 0, 2.6)), 0.3, glass, n=10)
        v.lathe([(0.05, 2.85), (0.4, 2.9), (0.05, 3.1)], brass, n=8, matrix=T(p))
        c.box(p + Vector((0, 0, 1.2)), (0.7, 0.7, 2.4), brass)
    k.static(A + "Ground", v, c)


# ---------------------------------------------------------------- the house

def window(v, p, facing, w, h, shutter=pink, box=True):
    """A lit window on a wall at p, looking to facing (degrees)"""
    m = T(p) @ R(d(facing), 4, "Z")
    rbox(v, (0.07, 0, 0), (0.14, w + 0.3, h + 0.3), white, r=0.04, matrix=m)
    v.box((0.15, 0, 0), (0.04, w, h), glass, matrix=m)
    v.box((0.19, 0, 0), (0.03, 0.08, h), white, matrix=m)
    v.box((0.19, 0, h * 0.1), (0.03, w, 0.08), white, matrix=m)
    if shutter:
        for s in (-1, 1):
            rbox(v, (0.06, s * (w / 2 + 0.5), 0), (0.08, 0.6, h + 0.1), shutter, r=0.03, matrix=m)
            for q in range(5):
                v.box((0.11, s * (w / 2 + 0.5), -h / 2 + 0.2 + q * (h - 0.4) / 4), (0.03, 0.5, 0.05), white, matrix=m)
    if box:
        rbox(v, (0.28, 0, -h / 2 - 0.35), (0.4, w + 0.3, 0.32), wood, r=0.04, matrix=m)
        for q in range(6):
            v.ball((0.3, -w / 2 + w * q / 5, -h / 2 - 0.12), 0.14, BALLOON[(q * 3) % 8], n=6, matrix=m)


def house():
    v, c, far = Mesh(), Mesh(), Mesh()
    x0, x1, y0, y1 = HOUSE
    dx0, dx1, dz = DOOR
    eave, ridge = 5.0, 10.2
    # collision: the walls around the passage of the horn, the roof, the bay, the porch roof
    for xs, ys, zs in (((x0, dx0), (y0, y1), (0, eave)), ((dx1, x1), (y0, y1), (0, eave)), ((dx0, dx1), (y0, y1), (dz, eave)), ((dx0, dx1), (0.5, y1), (0, dz)),
                       ((1.0, 4.5), (-10.2, y0), (0, 4.7)), ((-6.3, 0.3), (-11.3, y0), (3.4, 3.8))):
        cbox(c, xs, ys, zs, siding)
    c.loft([[(x, y0 - 0.6, eave - 0.2), (x, y1 + 0.6, eave - 0.2), (x, (y0 + y1) / 2, ridge)] for x in (x0 - 0.5, x1 + 0.5)], shingle)
    # walls, the same blocks, a stone foundation
    for xs, ys, zs in (((x0, dx0), (y0, y1), (0.7, eave)), ((dx1, x1), (y0, y1), (0.7, eave)), ((dx0, dx1), (y0, y1), (dz, eave)), ((dx0, dx1), (0.5, y1), (0.0, dz))):
        cbox(v, xs, ys, zs, siding)
        far.box(((xs[0] + xs[1]) / 2, (ys[0] + ys[1]) / 2, (zs[0] + zs[1]) / 2), (xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0]), siding)
    for xs in ((x0 - 0.15, dx0), (dx1, x1 + 0.15)):
        cbox(v, xs, (y0 - 0.15, y1 + 0.15), (-0.2, 0.7), stone)
    cbox(v, (dx0 + 0.02, dx1 - 0.02), (0.46, 0.48), (0.0, dz - 0.02), dark)  # inside, dark
    for x in (dx0 + 0.03, dx1 - 0.05):
        cbox(v, (x, x + 0.02), (y0 + 0.05, 0.46), (0.0, dz - 0.02), dark)
    cbox(v, (dx0 + 0.02, dx1 - 0.02), (y0 + 0.05, 0.46), (dz - 0.05, dz - 0.03), dark)
    # the door frame, open: the horn lives in there
    for xs in ((dx0 - 0.25, dx0 + 0.03), (dx1 - 0.03, dx1 + 0.25)):
        cbox(v, xs, (y0 - 0.12, y0 + 0.02), (0.0, dz + 0.25), red)
    cbox(v, (dx0 - 0.25, dx1 + 0.25), (y0 - 0.12, y0 + 0.02), (dz - 0.03, dz + 0.3), red)
    looks.plate(v, rect(dx0 - 0.3, dx1 + 0.3, y0 - 0.95, y0 - 0.05), 0.01, 0.03, wood)  # porch boards, flush
    # corner boards and the band under the eaves
    for x in (x0, x1):
        for y in (y0, y1):
            cbox(v, (x - 0.12, x + 0.12), (y - 0.12, y + 0.12), (0.6, eave), white)
    cbox(v, (x0 - 0.1, x1 + 0.1), (y0 - 0.1, y1 + 0.1), (eave - 0.3, eave - 0.04), white)
    # the gable: a triangle of yellow siding, a bit crooked
    crooked = T((0, 0, eave)) @ R(d(-1.5), 4, "Y") @ T((0, 0, -eave))
    v.loft([[(x, y0, eave), (x, y1, eave), (x, (y0 + y1) / 2, ridge - 0.3)] for x in (x0, x1)], gable, matrix=crooked, uv=1.5)
    far.loft([[(x, y0, eave), (x, y1, eave), (x, (y0 + y1) / 2, ridge - 0.3)] for x in (x0, x1)], gable, matrix=crooked)
    # the roof: two slabs of shingles with white fascia
    mid = (y0 + y1) / 2
    for s, edge in ((-1, y0 - 0.6), (1, y1 + 0.6)):
        top0, top1 = (mid, ridge), (edge, eave - 0.2)
        outline = [(top0[0], top0[1]), (top1[0], top1[1]), (top1[0], top1[1] - 0.3), (top0[0], top0[1] - 0.42)]
        for m_ in (v, far):
            m_.loft([[(x, y, z) for y, z in outline] for x in (x0 - 0.5, x1 + 0.5)], shingle, matrix=crooked, uv=1.2)
        v.tube([(x0 - 0.5, edge, eave - 0.32), (x1 + 0.5, edge, eave - 0.32)], 0.12, white, n=6, matrix=crooked)
        for x in (x0 - 0.52, x1 + 0.52):
            v.tube([(x, mid, ridge + 0.02), (x, edge, eave - 0.18)], 0.1, white, n=5, matrix=crooked)
    v.tube([(x0 - 0.6, mid, ridge + 0.05), (x1 + 0.6, mid, ridge + 0.05)], 0.16, red, n=8, matrix=crooked)
    # the dormer on the south slope, with a round window
    dorm = crooked @ T((-2.5, -6.7, 7.45))
    rbox(v, (0, 0, 0), (2.4, 2.6, 2.2), gable, r=0.06, matrix=dorm)
    v.loft([[(x, -1.5, 1.0), (x, 1.3, 1.0), (x, -0.1, 2.1)] for x in (-1.45, 1.45)], shingle, matrix=dorm)
    looks.annulus(v, 0.45, 0.62, 0.0, 0.12, white, n=16, matrix=dorm @ T((0, -1.3, 0.1)) @ R(d(90), 4, "X"))
    v.lathe([(0.46, 0.0), (0.46, 0.06)], glass, n=16, matrix=dorm @ T((0, -1.31, 0.1)) @ R(d(90), 4, "X"))
    # the chimney, leaning, and the strings of the bunch from it
    lean = T((CHIMNEY[0], CHIMNEY[1], 7.6)) @ R(d(4), 4, "X") @ R(d(-3), 4, "Y")
    rbox(v, (0, 0, 2.5), (1.3, 1.3, 5.0), brick, r=0.05, matrix=lean)
    rbox(v, (0, 0, 5.05), (1.6, 1.6, 0.35), stone, r=0.05, matrix=lean)
    top = lean @ Vector((0, 0, 5.25))
    g = np.random.default_rng(5)
    for i in range(26):
        a = Vector(top) + Vector(((g.random() - 0.5) * 1.0, (g.random() - 0.5) * 1.0, 0))
        v.tube([a, Vector(KNOT) + Vector(((g.random() - 0.5) * 0.3, (g.random() - 0.5) * 0.3, 0))], 0.025, string, n=3)
    v.ball(KNOT, 0.25, string, n=6)
    # windows: south, east, west, north
    window(v, (5.2, y0, 2.9), -90, 0.9, 1.6, shutter=None)
    for y in (-6.5, -1.5):
        window(v, (x1, y, 2.9), 0, 1.3, 1.8)
        window(v, (x0, y, 2.9), 180, 1.3, 1.8)
    for x in (-3.5, 0.0, 3.5):
        window(v, (x, y1, 2.9), 90, 1.3, 1.8)
    window(v, (x1, mid, 7.0), 0, 1.0, 1.2, shutter=None, box=False)
    window(v, (x0, mid, 7.0), 180, 1.0, 1.2, shutter=None, box=False)
    # the bay window, lilac, three sides of glass
    bay = [(1.0, y0), (4.5, y0), (4.0, -10.2), (1.5, -10.2)]
    v.loft([[(x, y, z) for x, y in bay] for z in (0.0, 4.4)], baywall, uv=1.5)
    v.loft([[(x + (0.2 if x > 2.7 else -0.2), y - 0.2 * (y < y0 - 0.1), z) for x, y in bay] for z in (4.4, 4.75)], shingle)
    for (ax, ay), (bx, by) in zip(bay[1:], bay[2:] + bay[:1]):
        if ay == by == y0:
            continue
        mx, my = (ax + bx) / 2, (ay + by) / 2
        length = hypot(bx - ax, by - ay)
        window(v, (mx, my, 2.6), degrees(atan2(bx - ax, -(by - ay))), max(0.6, length - 0.6), 2.2, shutter=None, box=False)  # the bay goes clockwise
    # the porch roof on brackets
    rbox(v, (-3.0, -10.15, 3.6), (6.6, 2.3, 0.3), shingle, r=0.05)
    cbox(v, (-6.3, 0.3), (-11.35, -11.25), (3.3, 3.5), white)
    for x in (-6.0, -4.3, -0.65, 0.0):
        v.prism([(0.0, 3.45), (-1.9, 3.45), (0.0, 2.0)], 0.14, white, matrix=T((x, y0, 0)) @ R(d(-90), 4, "Z"))
    for x in (-5.2, -0.6):  # porch lamps
        v.ball((x, y0 - 0.3, 3.0), 0.2, glass, n=8)
    # bushes with flowers along the walls, inside the collision of the house
    g = np.random.default_rng(8)
    for xs, ys in (((x1 + 0.05, x1 + 0.75), (y0 + 0.6, y1)), ((x0 - 0.75, x0 - 0.05), (y0 + 0.6, y1)), ((x0, x1), (y1 + 0.05, y1 + 0.75))):
        cbox(c, (xs[0] - 0.05, xs[1]), (ys[0], ys[1] + (0.75 if ys[1] == y1 else 0)), (0, 1.2), leaf)
        count = int(max(xs[1] - xs[0], ys[1] - ys[0]) / 0.9)
        for q in range(count):
            t = (q + 0.5) / count
            p = Vector((xs[0] + (xs[1] - xs[0]) * (t if xs[1] - xs[0] > 1 else 0.5), ys[0] + (ys[1] - ys[0]) * (t if ys[1] - ys[0] > 1 else 0.5), 0.45))
            v.ball(p, 0.55 + 0.1 * g.random(), leaf if q % 2 else darkleaf, n=8, scale=(1, 1, 0.9))
            for f in range(3):
                v.ball(p + Vector(((g.random() - 0.5) * 0.7, (g.random() - 0.5) * 0.7, 0.42 + 0.1 * g.random())), 0.09, BALLOON[(q + f) % 8], n=4)
    k.static(A + "House", v, c, far=far)


def mailbox():
    v, c = Mesh(), Mesh()
    p = Vector((-8.2, GARDEN[2] + 0.4, 0))
    rbox(v, p + Vector((0, 0, 0.6)), (0.3, 0.3, 1.2), wood, r=0.04)
    v.prism([(-0.35, 0.0), (0.35, 0.0), (0.35, 0.35), (0.0, 0.55), (-0.35, 0.35)], 0.9, red, matrix=T(p + Vector((0, 0, 1.2))) @ R(d(90), 4, "Z"))
    v.box(p + Vector((0.3, 0.3, 1.65)), (0.05, 0.3, 0.4), yellow)
    c.box(p + Vector((0, 0, 0.88)), (0.9, 0.7, 1.75), wood)
    k.static(A + "Mailbox", v, c)


# ---------------------------------------------------------------- the mountain, the bird, around it

MOUNT_OUTLINE = [(MOUNT[0], MOUNT[2]), (SPUR[0], MOUNT[2]), (SPUR[0], SPUR[2]), (SPUR[1], SPUR[2]), (SPUR[1], MOUNT[2]), (MOUNT[1], MOUNT[2]),
                 (MOUNT[1], MOUNT[3]), (MOUNT[0], MOUNT[3])]
FALLS = (((MOUNT[1], 42.0), 0, 5.0), ((MOUNT[0], 44.0), 180, 4.0), ((-21.0, MOUNT[2]), -90, 4.5), ((0.0, MOUNT[3]), 90, 6.0), ((MOUNT[1], 50.0), 0, 2.5))


def waterfall(v, at, facing, wide):
    """Over the edge at, falling outwards to facing, with its stream on top of the mountain, flush"""
    a = d(facing)
    out, side = Vector((cos(a), sin(a), 0)), Vector((-sin(a), cos(a), 0))
    base = Vector((at[0], at[1], 0))
    profile = [(0.02, MZ - 0.04), (0.35, MZ - 0.18), (0.8, MZ - 1.0), (1.3, MZ - 3.5), (1.9, MZ - 8), (2.6, -12), (3.4, -18), (4.2, -24)]
    rings = []
    for i, (o, z) in enumerate(profile):
        w = wide / 2 * (1 + 0.6 * i / len(profile))
        p = base + out * o + Vector((0, 0, z))
        rings.append([p + side * w, p + out * 0.1 + side * w * 0.5, p + out * 0.12, p + out * 0.1 - side * w * 0.5, p - side * w,
                      p - out * 0.06 - side * w * 0.5, p - out * 0.08, p - out * 0.06 + side * w * 0.5])
    v.loft(rings, fall, uv=5.0)
    inner = base - out * 6.0
    pts = [inner + side * wide / 2, base + side * wide / 2 + out * 0.05, base - side * wide / 2 + out * 0.05, inner - side * wide / 2]
    looks.plate(v, [(p.x, p.y) for p in pts[::-1]], MZ + 0.012, 0.03, stream)
    for q in range(10):  # spray at the bottom
        v.ball(base + out * 4.3 + side * (q - 4.5) * wide * 0.2 + Vector((0, 0, -24 + (q % 3))), 1.2 + 0.4 * (q % 2), cloudy, n=8)


def mountain():
    v, c, far = Mesh(), Mesh(), Mesh()
    looks.plate(v, MOUNT_OUTLINE, MZ, 3.0, moss, cliff, trim=trim_orange, uv=6.0)
    far.add([(x, y, MZ) for x, y in MOUNT_OUTLINE], [tuple(range(len(MOUNT_OUTLINE)))], moss)
    g = np.random.default_rng(21)
    # the rock below: a ragged, layered mass that narrows to a point, with ledges of ferns
    chunk(v, MOUNT, MZ - 2.85, 26.0, cliff, 22, n=60, roots=10, root_mat=bark)
    chunk(v, SPUR, MZ - 2.85, 8.0, cliff, 23, n=24, roots=4, root_mat=bark)
    far.loft([[(px * s, 43 + (py - 43) * s, z) for px, py in rect(MOUNT[0], MOUNT[1], MOUNT[2] - 43, MOUNT[3] - 43)] for s, z in ((1, MZ), (0.05, -24))], cliff)
    for i in range(34):
        side = i % 4
        t = g.random()
        x = {0: MOUNT[0] + t * 52, 1: MOUNT[1] + 0.4, 2: MOUNT[0] + t * 52, 3: MOUNT[0] - 0.4}[side]
        y = {0: MOUNT[2] - 0.4, 1: MOUNT[2] + t * 22, 2: MOUNT[3] + 0.4, 3: MOUNT[2] + t * 22}[side]
        if side == 0 and SPUR[0] - 1 < x < SPUR[1] + 1 or side == 0 and BRIDGE[0] - 1 < x < BRIDGE[1] + 1:
            continue
        z = MZ - 3.4 - g.random() * 4
        facing = {0: -90, 1: 0, 2: 90, 3: 180}[side]
        for q in range(6):
            leafy(v, (x, y, z), facing + q * 60 - 150 + g.random() * 30, 1.6 + g.random(), 0.6, 0.7, 0.9, leaf if q % 2 else darkleaf)
    for at, facing, wide in FALLS:
        waterfall(v, at, facing, wide)
    # palms and boulders at the back, solid
    for i, (x, y, lx, ly) in enumerate(((-6, 52.4, 1.2, 0.8), (6, 52.6, -1.0, 1.0), (14, 52.3, 0.6, 1.2), (24.4, 52.5, 1.4, 0.4), (24.6, 36.0, 1.5, -0.6),
                                        (-24.6, 36.5, -1.5, -0.4), (-13, 52.5, -0.8, 1.2))):
        palm(v, c, (x, y, MZ), (lx, ly), 6.5 + (i % 3), seed=30 + i)
    for x, y, r in ((-2.5, 52.6, 1.1), (19.5, 52.8, 0.9), (25.0, 44.5, 0.8), (-25.0, 49.0, 0.8)):
        v.ball((x, y, MZ + r * 0.3), r, stone, n=10, scale=(1.3, 1, 0.8))
        c.box((x, y, MZ + r * 0.25), (r * 2.4, r * 1.8, r * 1.3), stone)
    # a signpost at the bridge, out of the way
    rbox(v, (BRIDGE[0] - 1.5, MOUNT[2] + 1.2, MZ + 1.2), (0.25, 0.25, 2.4), wood, r=0.04)
    rbox(v, (BRIDGE[0] - 1.5, MOUNT[2] + 1.2, MZ + 2.1), (1.8, 0.12, 0.5), yellow, r=0.04)
    c.box((BRIDGE[0] - 1.5, MOUNT[2] + 1.2, MZ + 1.2), (0.6, 0.6, 2.4), wood)
    v.tube([(MOUNT[0] + 1.0, MOUNT[3] - 0.5, MZ + 0.3), (-36, 60, 22)], 0.025, string, n=3)  # the kite's string, tied to a palm
    k.static(A + "Mountain", v, c, far=far)


BIRD = (-19.5, 50.0)


def bird():
    """A tall flightless bird of the jungle in every color, at the back of the mountain, looking south. Its wings are decor"""
    v, c = Mesh(), Mesh()
    bx, by, z = BIRD[0], BIRD[1], MZ
    for s in (-1, 1):  # legs
        v.tube([(bx + s * 0.45, by + 0.2, z + 0.05), (bx + s * 0.5, by - 0.1, z + 1.2), (bx + s * 0.45, by + 0.15, z + 2.4)], 0.13, orange, n=6)
        for q in (-30, 0, 30):
            leafy(v, (bx + s * 0.45, by + 0.2, z + 0.06), -90 + q, 0.7, 0.18, 0.0, 0.0, orange)
    v.ball((bx, by, z + 3.4), 1.25, FEATHER[1], n=16, scale=(0.95, 1.35, 0.95))  # body
    v.ball((bx, by - 0.4, z + 3.1), 1.05, FEATHER[0], n=12, scale=(0.95, 1.2, 0.85))  # chest
    neck = [Vector((bx, by - 1.1, z + 3.8)), Vector((bx, by - 1.5, z + 4.8)), Vector((bx, by - 1.4, z + 5.8)), Vector((bx, by - 1.7, z + 6.6))]
    v.tube(neck, [0.55, 0.42, 0.36, 0.34], FEATHER[2], n=10)
    for i, q in enumerate((0.25, 0.5, 0.75)):  # rings of other colors around the neck
        p = neck[0].lerp(neck[-1], q)
        v.ball(p, 0.44 - 0.04 * i, FEATHER[3 + i], n=8, scale=(1, 1, 0.5))
    head = neck[-1] + Vector((0, -0.2, 0.3))
    v.ball(head, 0.55, FEATHER[2], n=12, scale=(0.9, 1.15, 0.95))
    v.lathe([(0.24, 0.0), (0.18, 0.5), (0.02, 1.05)], orange, n=8, matrix=T(head + Vector((0, -0.45, -0.05))) @ R(d(100), 4, "X"))
    for s in (-1, 1):
        v.ball(head + Vector((s * 0.42, -0.25, 0.12)), 0.11, white, n=6)
        v.ball(head + Vector((s * 0.53, -0.28, 0.12)), 0.06, dark, n=6)
    for q in range(5):  # crest
        leafy(v, head + Vector(((q - 2) * 0.09, 0.1 + 0.05 * q, 0.38)), 90 + (q - 2) * 9, 0.9, 0.22, 1.2 - 0.25 * q, 0.6, FEATHER[q], parts=4)
    for q in range(7):  # a fan of tail plumes
        a = 90 + (q - 3) * 16
        leafy(v, (bx + (q - 3) * 0.12, by + 1.3, z + 3.6 + 0.05 * q), a, 3.2 - abs(q - 3) * 0.3, 0.75, 0.75 + 0.03 * q, 0.45, FEATHER[q], parts=6)
    c.box((bx, by - 0.2, z + 2.25), (2.4, 3.2, 4.5), FEATHER[1])
    c.box((bx, by - 1.5, z + 5.7), (1.2, 1.4, 2.4), FEATHER[2])
    k.static(A + "Bird", v, c)


def wing():
    """One wing of the bird, from its shoulder to +y: three fans of feathers"""
    v = Mesh()
    for q in range(6):
        leafy(v, (0.3 - 0.25 * q, 0, 0), 90 - 8 * q, 2.7 - 0.25 * q, 0.75, 0.2, 0.25, FEATHER[(q + 4) % 8], parts=5, thick=0.06)
    v.ball((0, 0.4, 0), 0.5, FEATHER[1], n=8, scale=(1.2, 1, 0.6))
    k.decor(A + "Wing", v)


# ---------------------------------------------------------------- the airship

def airship():
    v, far = Mesh(), Mesh()
    axis = T((0, (DECK[2] + DECK[3]) / 2, HULL_Z)) @ UP_X
    steps = 24
    profile = []
    for i in range(steps + 1):
        x = -HULL_L + 2 * HULL_L * i / steps
        r = HULL_R * max(0.03, (1 - (x / HULL_L) ** 2)) ** 0.5
        profile.append((r, x))
    v.lathe(profile, [silver if i % 2 else silver2 for i in range(steps)] + [silver, silver], n=28, matrix=axis)
    far.lathe(profile[::3] + [profile[-1]], silver, n=12, matrix=axis)
    for x in (-40, -25, -10, 5, 20, 35):  # leather straps
        r = HULL_R * (1 - (x / HULL_L) ** 2) ** 0.5
        looks.revolve(v, [(r - 0.05, x - 0.3), (r + 0.08, x - 0.3), (r + 0.08, x + 0.3), (r - 0.05, x + 0.3)], leather, n=28, matrix=axis)
    for q in range(8):  # seams along it
        a = 2 * pi * q / 8 + pi / 8
        pts = [(x, (DECK[2] + DECK[3]) / 2 + sin(a) * (HULL_R * (1 - (x / HULL_L) ** 2) ** 0.5 + 0.03), HULL_Z + cos(a) * (HULL_R * (1 - (x / HULL_L) ** 2) ** 0.5 + 0.03))
               for x in range(-54, 56, 6)]
        if cos(a) < 0.5:
            v.tube(pts, 0.05, leather, n=4)
    # four fins at the tail, red and white
    yc = (DECK[2] + DECK[3]) / 2
    for q in range(4):
        turn = T((0, yc, HULL_Z)) @ R(d(45 + 90 * q), 4, "X")
        v.prism([(40, 3.6), (55, 2.0), (57.5, 6.5), (50, 8.5)], 0.35, red if q % 2 else trim_white, matrix=turn @ R(d(-90), 4, "X"))
    # the gondola below, of wood and brass, its windows lit
    rbox(v, (0, yc, HULL_Z - HULL_R - 2.2), (22, 5.2, 3.2), wood, r=0.5)
    v.box((0, yc, HULL_Z - HULL_R - 2.0), (21.4, 5.25, 1.1), glass)
    rbox(v, (0, yc, HULL_Z - HULL_R - 0.45), (23, 5.8, 0.4), brass, r=0.1)
    for x in (-9, -3, 3, 9):
        for s in (-1, 1):
            v.tube([(x, yc + s * 2.4, HULL_Z - HULL_R - 0.5), (x, yc + s * 3.6, HULL_Z - 1.6)], 0.1, brass, n=5)
    for s in (-1, 1):  # engine pods with small propellers that stand still
        pod = T((-14, yc + s * 7.0, HULL_Z - 3.0))
        v.lathe([(0.05, -2.2), (0.7, -1.6), (0.8, 0.8), (0.5, 1.8), (0.05, 2.0)], silver, n=12, matrix=pod @ UP_X)
        v.tube([(-14, yc + s * 6.4, HULL_Z - 3.0), (-14, yc + s * 4.6, HULL_Z - 1.6)], 0.15, brass, n=5)
        for q in range(3):
            v.box((-2.3, 0, 1.0), (0.1, 0.35, 2.0), wood, matrix=pod @ R(d(120 * q + 30), 4, "X"))
    # the anemometer's mount: a strut from the hull and a bearing below its axis
    v.tube([(CUPS[0], yc - HULL_R * 0.7, HULL_Z + 0.5), (CUPS[0], CUPS[1], AZ - 4.6)], 0.35, brass, n=8)
    v.lathe([(0.3, AZ - 4.9), (1.4, AZ - 4.2), (1.4, AZ - 3.65), (0.6, AZ - 3.6)], brass, n=16, matrix=T((CUPS[0], CUPS[1], 0)))
    looks.letters(v, "SUMO", 4.0, 0.2, trim_red, T((-30, yc - HULL_R - 0.02, HULL_Z)))
    looks.letters(v, "SUMO", 4.0, 0.2, trim_red, T((-30, yc + HULL_R + 0.02, HULL_Z)) @ R(d(180), 4, "Z"))
    # the propeller's shaft at the tail
    v.lathe([(0.5, 57.0), (0.35, 61.0)], brass, n=10, matrix=T((0, yc, HULL_Z)) @ UP_X)
    k.static(A + "Airship", v, far=far)


def propeller():
    """The airship's propeller, along x: four wooden blades with brass tips"""
    v = Mesh()
    v.lathe([(0.05, -0.6), (0.7, -0.4), (0.7, 0.4), (0.05, 0.8)], brass, n=12, matrix=UP_X)
    for q in range(4):
        turn = R(d(90 * q), 4, "X")
        v.loft([[(0.1 * cos(d(a)) * (1 - z / 6) - 0.15, w * sin(d(a)) * (0.5 + 0.5 * sin(pi * min(z, 5.8) / 6.0)), z) for a in range(0, 360, 45)]
                for z, w in ((0.5, 0.45), (2.0, 0.65), (4.0, 0.6), (5.6, 0.35))], wood, matrix=turn)
        v.ball((0, 0, 5.7), 0.38, brass, n=6, scale=(0.4, 1, 0.5), matrix=turn)
    k.decor(A + "Propeller", v)


# ---------------------------------------------------------------- what cars touch

def patch_visual(v, size, deep, floor, trim, seed, below=6.0, roots=6):
    """A garden patch: grass with a trim, soil sides as deep as its collision, a ragged point below"""
    sx, sy = size
    looks.plate(v, rect(-sx / 2, sx / 2, -sy / 2, sy / 2), 0.0, deep, floor, soil, trim=trim, uv=6.0)
    chunk(v, (-sx / 2, sx / 2, -sy / 2, sy / 2), -deep + 0.2, below, soil, seed, n=24, roots=roots)


def lift():
    v, c = Mesh(), Mesh()
    patch_visual(v, LIFT[2:], LIFT_DEEP, patch, trim_cyan, 41)
    for q in range(5):  # a flower bed, flush
        looks.plate(v, looks.circle(0.7, 10, -3 + 1.5 * q, 4.5), 0.01, 0.03, BALLOON[q])
    kit.floor_cells(c, LIFT[2:], LIFT_DEEP, patch, cell=2.4)
    k.prop("sumo_film_sky_lift", "Balloon House garden lift", v, c, ground="asphalt", friction=0.9)


def ferry():
    v, c = Mesh(), Mesh()
    patch_visual(v, FERRY[2:], 3.0, patch, trim_cyan, 42)
    for q in range(4):
        looks.plate(v, looks.circle(0.6, 10, 3.5, -3.5 + 2.3 * q), 0.01, 0.03, BALLOON[q + 3])
    kit.floor_cells(c, FERRY[2:], 3.0, patch, cell=2.4)
    k.prop("sumo_film_sky_ferry", "Balloon House drifting garden", v, c, ground="asphalt", friction=0.9)


def rock_floor(m, length, width, deep, lean, top, side, cell=2.5, seam=kit.SEAM):
    """kit.hinged_floor with grass on top and soil on its sides: the same corners and faces"""
    from math import tan
    nx, ny = max(1, round(width / cell)), max(1, round((length - seam) / cell))
    xs, ys = [width * (i / nx - 0.5) for i in range(nx + 1)], [seam + (length - seam) * j / ny for j in range(ny + 1)]
    low = [-min(deep, 0.08 + (y - seam) / tan(radians(lean))) for y in ys]
    verts = [(x, y, 0.0) for y in ys for x in xs] + [(x, y, z) for y, z in zip(ys, low) for x in (xs[0], xs[-1])]
    row, below = nx + 1, (nx + 1) * (ny + 1)
    faces = [(j * row + i, j * row + i + 1, (j + 1) * row + i + 1, (j + 1) * row + i) for j in range(ny) for i in range(nx)]
    mats = [top] * len(faces)
    for j in range(ny):
        a, b = below + 2 * j, below + 2 * j + 2
        faces += [(a, b, b + 1, a + 1), (j * row, (j + 1) * row, b, a), (j * row + nx, a + 1, b + 1, (j + 1) * row + nx)]
        mats += [side] * 3
    faces.append((below, below + 1, *[i for i in range(nx, -1, -1)]))
    faces.append((below + 2 * ny + 1, below + 2 * ny, *[ny * row + i for i in range(nx + 1)]))
    mats += [side, side]
    m.add(verts, faces, mats, uv=6.0)


def rocker():
    """The garden that rocks: its hinge is the model's x axis at the edge of the house garden, it reaches to +y"""
    v, c = Mesh(), Mesh()
    length, width = ROCK[2], ROCK[3]
    rock_floor(v, length, width, 2.5, ROCK_ANGLE + 2, patch, soil)
    kit.hinged_floor(c, length, width, 2.5, ROCK_ANGLE + 2, patch)
    for s in (-1, 1):  # trims along the open sides and the far end, flush on top
        looks.plate(v, rect(s * width / 2 - 0.35 * (s > 0), s * width / 2 + 0.35 * (s < 0), 0.6, length), 0.01, 0.03, trim_cyan)
    looks.plate(v, rect(-width / 2 + 0.36, width / 2 - 0.36, length - 0.35, length), 0.01, 0.03, trim_cyan)
    chunk(v, (-width / 2 + 1, width / 2 - 1, 4.0, length - 0.5), -2.3, 6.0, soil, 43, n=24, roots=6)
    k.prop("sumo_film_sky_rock", "Balloon House rocking garden", v, c, ground="asphalt", friction=0.9)


def horn():
    """A giant party horn, striped, its padded mouth at x = 0 pointing to +x"""
    v, c = Mesh(), Mesh()
    looks.barber(v, (-HORN_LONG, 0, 0), (-1.2, 0, 0), 0.92, [pink, yellow, trim_cyan], turns=4.0, n=18)
    v.lathe([(0.92, -1.25), (HORN_R, -0.35), (HORN_R * 0.98, -0.28)], brass, n=24, matrix=UP_X)
    looks.cushion(v, (-0.18, 0, 0), (0.42, 2 * HORN_R - 0.05, 2 * HORN_R - 0.05), red, round_=3, n=20, rings=8)
    for q in range(12):  # a fringe of paper around the mouth
        a = 2 * pi * q / 12
        v.box((0, 0, 0), (0.5, 0.06, 0.22), BALLOON[q % 8], matrix=R(a, 4, "X") @ T((-0.55, 0, 1.0)))
    c.lathe([(0.92, -HORN_LONG), (0.92, -6.8), (0.92, -4.6), (0.92, -2.4), (HORN_R, -0.8), (HORN_R, 0.0)], red, n=8, matrix=UP_X)
    k.prop("sumo_film_sky_horn", "Balloon House party horn", v, c, ground="rubber", friction=0.5)


def anemometer():
    """The airship's anemometer: three padded cups on arms that sweep over its back. 0 is the height of the deck"""
    v, c = Mesh(), Mesh()
    v.lathe([(1.1, -3.2), (1.1, 1.0), (0.95, 2.1), (0.3, 2.5)], [brass, brass, brass, brass, brass], n=20)
    looks.annulus(v, 1.08, 1.18, -0.6, -0.3, trim_red, n=20)
    v.ball((0, 0, 2.7), 0.35, trim_red, n=8)
    c.lathe([(1.1, -3.2), (1.1, -1.0), (1.1, 1.0), (0.95, 2.5)], brass, n=10)
    for q in range(3):
        turn = R(d(120 * q), 4, "Z")
        v.tube([(0.9, 0, CUP_Z), (CUP_ARM - 0.5, 0, CUP_Z)], 0.21, brass, n=8, matrix=turn)
        v.tube([(0.9, 0, CUP_Z - 0.55), (3.2, 0, CUP_Z - 0.08)], 0.09, brass, n=6, matrix=turn)
        cup = turn @ T((CUP_ARM, 0, CUP_Z)) @ R(d(90), 4, "X")  # opens to -y, it turns counterclockwise: its round back goes first
        looks.revolve(v, [(0.05, -CUP_R * 0.98), (CUP_R * 0.7, -CUP_R * 0.7), (CUP_R, 0.0), (CUP_R * 0.92, 0.0), (CUP_R * 0.62, -CUP_R * 0.6), (0.05, -CUP_R * 0.85)],
                      [BALLOON[q * 3], BALLOON[q * 3], white, BALLOON[q * 3], BALLOON[q * 3], BALLOON[q * 3]], n=16, matrix=cup @ R(d(180), 4, "X"))
        rings = []
        for r_ in (0.9, 3.0, 5.2, CUP_ARM - 0.6):
            rings.append([(r_, -0.2, CUP_Z - 0.2), (r_, 0.2, CUP_Z - 0.2), (r_, 0.2, CUP_Z + 0.2), (r_, -0.2, CUP_Z + 0.2)])
        rings[0] = [(0.9, -0.2, CUP_Z - 0.6), (0.9, 0.2, CUP_Z - 0.6), (0.9, 0.2, CUP_Z + 0.2), (0.9, -0.2, CUP_Z + 0.2)]
        c.loft(rings, brass, matrix=turn)
        c.lathe([(CUP_R * 0.5, -CUP_R), (CUP_R, -0.35), (CUP_R, 0.15)], BALLOON[0], n=6, matrix=cup @ R(d(180), 4, "X"))
    k.prop("sumo_film_sky_cups", "Balloon House anemometer", v, c, ground="rubber", friction=0.5)


# ---------------------------------------------------------------- decor

def big_bunch():
    v, far = Mesh(), Mesh()
    knot = Vector((0, 0, 0))
    bunch(v, far, (0, 0, 20.0), (14.0, 12.5, 17.0), 330, 1.35, knot, strings=60, seed=7)
    k.decor(A + "BunchBig", v, far=far, sharp=80)


def patch_bunch(name, corners, center, radii, count, seed):
    """A bunch that holds a patch up: strings from its knot to the corners of the patch. Made in the patch's own frame"""
    v, far = Mesh(), Mesh()
    knot = Vector(center) - Vector((0, 0, radii[2] + 1.5))
    bunch(v, far, center, radii, count, 1.1, knot, strings=18, seed=seed)
    for p in corners:
        v.tube([knot, Vector(p)], 0.03, string, n=3)
    v.ball(knot, 0.18, string, n=6)
    k.decor(A + name, v, far=far, sharp=80)


def garden_bunch():
    v, far = Mesh(), Mesh()
    bunch(v, far, (0, 0, 5.5), (4.5, 4.5, 4.5), 60, 1.1, (0, 0, 0), strings=20, seed=9)
    v.ball((0, 0, 0), 0.18, string, n=6)
    k.decor(A + "BunchGarden", v, far=far, sharp=80)


def loose():
    v = Mesh()
    balloon(v, (0, 0, 0), 1.0, BALLOON[0])
    v.tube([(0, 0, -1.3), (0.2, 0, -2.5), (-0.1, 0, -3.6), (0.1, 0, -4.6)], 0.025, string, n=3)
    k.decor(A + "Loose", v, sharp=80)


def loose_blue():
    v = Mesh()
    balloon(v, (0, 0, 0), 1.0, BALLOON[5])
    balloon(v, (0.9, 0.3, -0.3), 0.9, BALLOON[2])
    v.tube([(0, 0, -1.3), (0.4, 0, -2.6), (0.2, 0, -4.0)], 0.025, string, n=3)
    v.tube([(0.9, 0.3, -1.4), (0.4, 0, -2.6)], 0.025, string, n=3)
    k.decor(A + "LooseTwo", v, sharp=80)


def cloud_shape():
    v, far = Mesh(), Mesh()
    g = np.random.default_rng(31)
    for i in range(16):
        p = ((g.random() - 0.5) * 16, (g.random() - 0.5) * 6, (g.random() - 0.3) * 2.5)
        r = 2.2 + g.random() * 2.2
        v.ball(p, r, cloudy, n=12, scale=(1.2, 1, 0.75))
        if i % 3 == 0:
            far.ball(p, r * 1.4, cloudy, n=6, scale=(1.2, 1, 0.75))
    k.decor(A + "Cloud", v, far=far, sharp=80)


def kite():
    v = Mesh()
    pts = [(0, 0, 1.8), (1.1, 0, 0.4), (0, 0, -1.6), (-1.1, 0, 0.4)]
    for q, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1])):
        v.add([(0, 0, 0.4), a, b, (0, 0.06, 0.4)], [(0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)], BALLOON[(q * 2) % 8])
    v.tube([(0, 0, 1.8), (0, 0, -1.6)], 0.05, wood, n=4)
    v.tube([(-1.1, 0, 0.4), (1.1, 0, 0.4)], 0.05, wood, n=4)
    tail = [(0.3 * sin(q * 1.3), 0, -1.6 - 0.9 * q) for q in range(9)]
    v.tube(tail, 0.03, string, n=3)
    for q in range(1, 9):
        v.ball(tail[q], 0.2, BALLOON[q % 8], n=4, scale=(1.6, 0.3, 0.8))
    k.decor(A + "Kite", v)


def vane():
    """The weather vane on the roof: an arrow with a little balloon, it turns slowly"""
    v = Mesh()
    v.tube([(-1.4, 0, 0), (1.4, 0, 0)], 0.05, brass, n=5)
    v.prism([(1.4, -0.3), (2.0, 0.0), (1.4, 0.3)], 0.06, brass)
    v.prism([(-1.4, -0.45), (-0.8, -0.1), (-0.8, 0.1), (-1.4, 0.45), (-1.7, 0.0)], 0.06, brass)
    balloon(v, (0, 0, 0.9), 0.35, BALLOON[0])
    v.ball((0, 0, 0), 0.12, brass, n=6)
    k.decor(A + "Vane", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=4.5)
    kit.gravity(a, (0, 0, 20), (260, 260, 90), -5.5)
    for name in ("Ground", "House", "Mountain", "Bird", "Mailbox"):
        a.put(A + name, 0, 0)
    a.put(A + "Airship", 0, 0, solid=False)
    sky, warm, pinkish, aqua = (0.85, 0.92, 1.0), (1.0, 0.9, 0.75), (1.0, 0.75, 0.85), (0.7, 0.95, 1.0)
    for x, y, z, color, r in ((-11, 2, 12, warm, 40), (11, -9, 12, warm, 40), (0, -17, 11, pinkish, 38), (11, 18, 13, aqua, 38),
                              (-16, 44, 14, sky, 42), (14, 44, 14, sky, 42), (-24, -11, 11, aqua, 36), (28, -12, 11, aqua, 38),
                              (-45, -14, 11, pinkish, 38), (45, -14, 11, pinkish, 38), (-34, -42, 10, warm, 40), (0, -42, 10, warm, 40),
                              (34, -42, 10, warm, 40), (3, -2, 30, (1.0, 0.8, 0.9), 45)):
        a.light(x, y, z, color, 10, r)
    for x, y in ((-11.5, 8), (-11.5, 3), (-11.5, -2), (11.5, 8), (11.5, 3), (11.5, -2)):
        a.spawn(x, y, degrees(atan2(-4 - y, -x)), 0.0)
    for i in range(8):
        a.spawn(-17.5 + 5 * i, 42, -90, MZ)
    for x, y, z in ((-13, -14, 0.0), (4, -15.5, 0.0), (11, 28, MZ), (-18, 37.5, MZ), (19, 47, MZ), (-45, -14, 0.0), (45, -14, 0.0),
                    (-38, -42, AZ), (-15, -40, AZ), (32, -42, AZ)):
        a.goal(x, y, z)
    return a


ground()
house()
mailbox()
mountain()
bird()
wing()
airship()
propeller()
lift()
ferry()
rocker()
horn()
anemometer()
big_bunch()
lx, ly = LIFT[2] / 2, LIFT[3] / 2
patch_bunch("BunchLift", [(sx * lx, sy * ly, 0.0) for sx in (-1, 1) for sy in (-1, 1)], (0, 0, 13.0), (4.5, 4.5, 3.8), 55, 11)
fx, fy = FERRY[2] / 2, FERRY[3] / 2
patch_bunch("BunchFerry", [(sx * fx, sy * fy, 0.0) for sx in (-1, 1) for sy in (-1, 1)], (0, 0, 12.0), (4.2, 4.2, 3.6), 50, 12)
rw, rl = ROCK[3] / 2, ROCK[2]
patch_bunch("BunchRock", [(-rw, rl, 0.0), (rw, rl, 0.0), (-rw, rl * 0.55, 0.0), (rw, rl * 0.55, 0.0)], (0, rl * 0.7, 13.0), (4.5, 4.5, 3.8), 55, 13)
garden_bunch()
loose()
loose_blue()
cloud_shape()
kite()
vane()

ferry_speed = FERRY_TRAVEL / 2 * pi / 8
print(f"ferry travel {FERRY_TRAVEL:.2f} m, {ferry_speed:.2f} m/s, {FERRY_TRAVEL / 2 * (pi / 8) ** 2:.2f} m/s2; lift {2.7 / 2 * (pi / 5) ** 2:.2f} m/s2;"
      f" rock {ROCK[2] * d(ROCK_ANGLE) * (2 * pi / ROCK_PERIOD) ** 2:.2f} m/s2 at its end")
lift_motion = dict(travel=MZ, wait=4.0, move=5.0, phase=0.0)
ferry_motion = dict(heading=0, travel=round(FERRY_TRAVEL, 4), wait=4.0, move=8.0, phase=6.0)
rock_motion = dict(heading=90, angle=ROCK_ANGLE, period=ROCK_PERIOD, phase=2.5)
parts = [
    dict(type="lift", model="sumo_film_sky_lift", position=kit.world(LIFT[0], LIFT[1], 0.0), reach=9, joint=kit.JOINT, **lift_motion),
    dict(type="slide", model="sumo_film_sky_ferry", position=kit.world(FERRY[0], FERRY[1], 0.0), reach=9, joint=kit.JOINT, **ferry_motion),
    dict(type="swing", model="sumo_film_sky_rock", position=kit.world(ROCK[0], ROCK[1], 0.0), reach=14, joint=kit.JOINT, **rock_motion),
    dict(type="turntable", model="sumo_film_sky_cups", position=kit.world(CUPS[0], CUPS[1], AZ), startAngle=0, speedStart=0.55, speedEnd=0.8,
         speedUpTime=120, reach=9),
    dict(type="punch", model="sumo_film_sky_horn", position=kit.world(HORN_X, HORN_Y, HORN_Z), heading=270, travel=HORN_TRAVEL, windup=0.5,
         wait=3.0, warn=1.2, out=1.0, hold=0.8, back=1.9, phase=0.0, warnSound="honk", hitSound="boing", reach=10),
]
parts += [
    kit.decor(A + "BunchBig", type="swing", position=kit.world(*KNOT), heading=0, angle=2.5, period=11.0, phase=0.0),
    kit.decor(A + "BunchLift", type="lift", position=kit.world(LIFT[0], LIFT[1], 0.0), **lift_motion),
    kit.decor(A + "BunchFerry", type="slide", position=kit.world(FERRY[0], FERRY[1], 0.0), **ferry_motion),
    kit.decor(A + "BunchRock", type="swing", position=kit.world(ROCK[0], ROCK[1], 0.0), **rock_motion),
]
for box, phase in ((WEST, 0.0), (EAST, 4.0)):
    parts.append(kit.decor(A + "BunchGarden", type="swing", position=kit.world((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, 12.0), heading=90, angle=4.0, period=9.0, phase=phase))
for name, (x, y, z), phase in (("Loose", (-29, 20, -8), 0.0), ("LooseTwo", (32, 24, -6), 7.0), ("Loose", (-6, -28, -10), 13.0), ("LooseTwo", (30, -30, -9), 3.0)):
    parts.append(kit.decor(A + name, type="lift", position=kit.world(x, y, z), travel=34, wait=0.5, move=16, phase=phase))
for (x, y, z), heading, phase in (((-48, 22, -14), 0, 0.0), ((30, 10, -16), 180, 9.0), ((-20, -30, -18), 0, 17.0)):  # below the islands
    parts.append(kit.decor(A + "Cloud", type="slide", position=kit.world(x, y, z), heading=heading, travel=30, wait=3, move=28, phase=phase))
for side, heading in ((1, 270), (-1, 90)):
    parts.append(kit.decor(A + "Wing", type="swing", position=kit.world(BIRD[0] + side * 0.95, BIRD[1] - 0.2, MZ + 3.7), heading=heading, angle=28, period=2.4, phase=0.0))
parts.append(kit.decor(A + "Kite", type="swing", position=kit.world(-36, 60, 22), heading=0, angle=12, period=5.0, phase=0.0))
parts.append(kit.decor(A + "Vane", type="turntable", position=kit.world(HOUSE[0] + 0.6, (HOUSE[2] + HOUSE[3]) / 2, 10.9), startAngle=0, speedStart=0.3,
                       speedEnd=0.3, speedUpTime=60))
parts.append(kit.decor(A + "Propeller", type="roll", position=kit.world(61.5, (DECK[2] + DECK[3]) / 2, HULL_Z), heading=0, startAngle=0, speedStart=2.0,
                       speedEnd=2.0, speedUpTime=60))
k.save(arena(), parts, safezone=45, environment={"theme": "day", "clouds": 0.4})
