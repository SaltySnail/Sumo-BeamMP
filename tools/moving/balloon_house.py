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
import struct
import sys
import zlib
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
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
HOUSE = (-7.5, 7.5, -9.0, 3.0)
TURRET = (6.2, -8.2, 2.7)  # x, y of its middle, its radius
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
CHIMNEY, CHIMNEY_TOP = (3.4, 0.2), 19.2  # before the house is made crooked
KNOT_UP, ROCK_KNOT = 12.0, ROCK[2] * 0.7  # m above a patch where the ropes of its bunch meet, m from the rocking garden's hinge
BEDS = ((-16.1, 7.9, 1), (-16.1, 3.85, 1), (0.0, 11.2, 0), (16.1, 8.8, 1), (16.1, 4.75, 1), (-11.4, -17.15, 0), (-47.6, -6.75, 0), (-43.55, -6.75, 0), (47.6, -6.75, 0),
        (43.55, -6.75, 0))  # raised flower beds: x, y, along y
TREES = ((-15.8, 10.9, 0), (-51.0, -6.95, 140), (51.0, -6.95, 220))  # x, y, turned
PANELS = []  # fences and rope rails: model, x, y, z, turn, scale, tilt
PALMS = ((-6, 52.4), (6, 52.6), (14, 52.3), (24.4, 52.5), (24.6, 35.0), (-24.7, 38.5), (-13, 52.5))


def d(v):
    return radians(v)


def flat(v, steps=40):
    return np.round(np.clip(v, 0, 1) * steps) / steps


UP_X = R(d(90), 4, "Y")  # what is made along z then points to +x


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def cbox(m, xs, ys, zs, mat):
    m.box(((xs[0] + xs[1]) / 2, (ys[0] + ys[1]) / 2, (zs[0] + zs[1]) / 2), (xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0]), mat)


def normal_map(name, height, strength, steps=24):
    """k.normal in fewer shades: a third of the size"""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    return picture(name + "_nm", n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5, steps)


def picture(name, rgb, steps=40):
    """k.texture in fewer shades, packed as tightly as png can: Blender hardly packs"""
    file = k.texture(name, flat(rgb, steps))
    rows = (flat(rgb, steps) * 255 + 0.5).astype(np.uint8)
    h, w = rows.shape[:2]
    flatrows, raw, zero = rows.reshape(h, w * 3).astype(int), b"", np.zeros(w * 3, int)
    for y in range(h):
        row, up = flatrows[y], flatrows[y - 1] if y else zero
        left = np.concatenate([[0, 0, 0], row[:-3]])
        tries = [row, row - left, row - up]
        best = min(range(3), key=lambda i: np.abs((tries[i] + 128) % 256 - 128).sum())
        raw += bytes([best]) + (tries[best] % 256).astype(np.uint8).tobytes()

    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    (kit.TEXTURES / file).write_bytes(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))
    return file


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
    return flat(rgb, 48), noise(64) * 0.6 + patches * 0.4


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
GRASS, GRASS_NM = picture("grass", rgb ** 0.85, 24), normal_map("grass", height, 5.0, 12)
rgb, height = rock()
ROCK_T, ROCK_NM = picture("rock", rgb ** 0.7, 24), normal_map("rock", height, 4.0, 12)
rgb, height = looks.planks((0.9, 0.86, 0.78), count=6, worn=0.15)
PLANK, PLANK_NM = picture("planks", rgb ** 0.55, 24), normal_map("planks", height, 1.6, 12)
WATER = picture("water", water(), 24)

lawn = k.material("lawn", texture=GRASS, normal=GRASS_NM, rough=0.85)
meadow = k.material("meadow", (1.0, 0.95, 0.7), texture=GRASS, normal=GRASS_NM, rough=0.85)  # the small gardens, more yellow
patch = k.material("patch", (0.8, 1.05, 0.9), texture=GRASS, normal=GRASS_NM, rough=0.85)  # the ones that move
moss = k.material("moss", (0.42, 0.9, 0.62), texture=GRASS, normal=ROCK_NM, rough=0.8, glow=(0.03, 0.06, 0.01))
cliff = k.material("cliff", (1.0, 0.8, 0.62), texture=ROCK_T, normal=ROCK_NM, rough=0.85, glow=(0.1, 0.075, 0.055))
soil = k.material("soil", (0.75, 0.48, 0.3), texture=ROCK_T, normal=ROCK_NM, rough=0.9, glow=(0.07, 0.042, 0.025))
stone = k.material("stone", (0.95, 0.9, 0.88), texture=ROCK_T, normal=ROCK_NM, rough=0.8, glow=(0.07, 0.065, 0.06))
deckwood = k.material("deckwood", (0.62, 0.38, 0.2), texture=PLANK, normal=PLANK_NM, rough=0.6)
bridgewood = k.material("bridgewood", (0.8, 0.52, 0.26), texture=PLANK, normal=PLANK_NM, rough=0.7)
fall = k.material("fall", (0.85, 0.95, 1.0), texture=WATER, rough=0.1, glow=(0.28, 0.38, 0.46), scroll=(0, 1, 0.5))
stream = k.material("stream", (0.8, 0.92, 1.0), texture=WATER, rough=0.1, glow=(0.12, 0.2, 0.26), scroll=(0, 1, 0.25))
siding = k.material("siding", (0.3, 0.78, 1.0), texture=PLANK, normal=PLANK_NM, rough=0.55, glow=(0.02, 0.09, 0.14))
butter = k.material("butter", (1.0, 0.86, 0.3), texture=PLANK, normal=PLANK_NM, rough=0.55, glow=(0.24, 0.17, 0.02))
lilac = k.material("lilac", (0.74, 0.46, 1.0), texture=PLANK, normal=PLANK_NM, rough=0.55, glow=(0.1, 0.05, 0.16))
coral = k.material("coral", (1.0, 0.3, 0.28), rough=0.55, glow=(0.06, 0.015, 0.015))
pink = k.material("pink", (1.0, 0.5, 0.62), rough=0.5, glow=(0.06, 0.03, 0.035))
blossom = k.material("blossom", (1.0, 0.68, 0.8), rough=0.7, glow=(0.08, 0.05, 0.06))
mint = k.material("mint", (0.4, 0.92, 0.66), rough=0.5, glow=(0.02, 0.05, 0.035))
teal = k.material("teal", (0.02, 0.42, 0.45), rough=0.45)
tealdark = k.material("tealdark", (0.04, 0.56, 0.56), rough=0.45)
cream = k.material("cream", (0.95, 0.85, 0.62), rough=0.45)
shingle = k.material("shingle", (0.16, 0.17, 0.5), rough=0.6)
shingle2 = k.material("shinglelight", (0.24, 0.28, 0.66), rough=0.6)
brick = k.material("brick", (0.8, 0.2, 0.12), rough=0.8)
brick2 = k.material("bricklight", (0.92, 0.32, 0.2), rough=0.8)
white = k.material("white", (0.95, 0.95, 0.92), rough=0.4, glow=(0.05, 0.05, 0.05))
leaf = k.material("leaf", (0.16, 0.6, 0.1), rough=0.6)
darkleaf = k.material("darkleaf", (0.05, 0.38, 0.1), rough=0.6)
pale = k.material("pale", (1.0, 0.95, 0.85), texture=ROCK_T, normal=ROCK_NM, rough=0.8)
cliff2 = k.material("clifflight", (1.0, 0.92, 0.72), texture=ROCK_T, normal=ROCK_NM, rough=0.85, glow=(0.14, 0.11, 0.08))
cloudy = k.material("cloud", (1.0, 1.0, 1.0), rough=1.0, glow=(0.72, 0.76, 0.84))
trim_white = k.material("trimwhite", (1.0, 0.98, 0.9), rough=0.4, glow=(0.35, 0.34, 0.3))
trim_pink = k.material("trimpink", (1.0, 0.35, 0.6), rough=0.4, glow=(0.5, 0.15, 0.28))
trim_orange = k.material("trimorange", (1.0, 0.5, 0.08), rough=0.4, glow=(0.5, 0.22, 0.03))
trim_red = k.material("trimred", (0.95, 0.12, 0.1), rough=0.4, glow=(0.45, 0.05, 0.04))
trim_yellow = k.material("trimyellow", (1.0, 0.85, 0.1), rough=0.4, glow=(0.45, 0.38, 0.03))
trim_cyan = k.material("trimcyan", (0.1, 0.85, 1.0), rough=0.4, glow=(0.04, 0.38, 0.45))
red = k.material("red", (0.85, 0.08, 0.06), rough=0.4)
yellow = k.material("yellow", (1.0, 0.8, 0.1), rough=0.45)
bark = k.material("bark", (0.6, 0.38, 0.2), texture=ROCK_T, normal=ROCK_NM, rough=0.9, glow=(0.05, 0.03, 0.015))
wood = k.material("wood", (0.42, 0.25, 0.12), texture=PLANK, normal=PLANK_NM, rough=0.7)
rope = k.material("rope", (0.75, 0.62, 0.42), rough=0.9)
string = k.material("string", (0.95, 0.95, 0.95), rough=0.6, glow=(0.15, 0.15, 0.15))
glass = k.material("glass", (0.55, 0.42, 0.2), rough=0.2, glow=(0.9, 0.65, 0.3))
dark = k.material("dark", (0.04, 0.03, 0.03), rough=0.8)
brass = k.material("brass", (0.9, 0.68, 0.3), rough=0.25, metal=0.85)
iron = k.material("iron", (0.2, 0.2, 0.22), rough=0.5, metal=0.6)
leather = k.material("leather", (0.42, 0.24, 0.12), rough=0.6)
orange = k.material("orange", (1.0, 0.45, 0.05), rough=0.4)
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


def chunk(m, box, top, depth, mat, seed, n=32, roots=8, root_mat=None, pipes=0):
    """The torn-out earth below a floor: lumps that hang from just inside its outline, with roots and broken pipes"""
    r = np.random.default_rng(seed)
    x0, x1, y0, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    outline = perimeter(x0, x1, y0, y1, n)
    levels = ((0.0, 0.985), (0.1, 0.93), (0.24, 0.82), (0.42, 0.66), (0.62, 0.45), (0.84, 0.22), (1.0, 0.05))
    rib = [0.86 + 0.28 * r.random() for _ in outline]
    rings = []
    for li, (t, s) in enumerate(levels):
        ring = []
        for i, (px, py) in enumerate(outline):
            j = min(1.0 / max(s, 0.01) * 0.98, 1 + (rib[i] - 1 + (r.random() - 0.5) * 0.12) * (0 < t < 1))
            ring.append((cx + (px - cx) * s * j, cy + (py - cy) * s * j, top - depth * t * (0.8 + 0.2 * rib[i] if t else 1) + (r.random() - 0.5) * depth * 0.06 * (0 < t < 1)))
        rings.append(ring)
    m.loft(rings, mat, uv=4.0)
    for i in range(roots):
        p = Vector(rings[2 + i % 2][int((i + r.random()) / roots * n) % n])
        out = Vector((p.x - cx, p.y - cy, 0)).normalized()
        side, bend, long = Vector((-out.y, out.x, 0)), (r.random() - 0.5) * 1.6, depth * (0.35 + 0.3 * r.random())
        pts = [p - out * 0.5 + out * (0.5 * q - 0.1 * q * q) + side * bend * sin(q * 0.9) + Vector((0, 0, -long * q * q / 25)) for q in range(6)]
        m.tube(pts, [0.26, 0.2, 0.16, 0.11, 0.07, 0.02], root_mat or bark, n=4)
    for i in range(pipes):
        p = Vector(rings[2][int(r.random() * n)])
        out = Vector((p.x - cx, p.y - cy, 0)).normalized()
        a, b = p - out * 0.6, p + out * 1.4 + Vector((0, 0, -0.3))
        m.tube([a, b], 0.28, iron, n=7)
        turn = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        looks.annulus(m, 0.22, 0.4, -0.1, 0.1, brass, n=8, matrix=T(b) @ turn)


def balloon(m, p, r, mat, n=10, knot=True):
    m.ball(p, r, mat, n=n, scale=(1, 1, 1.18))
    if knot:
        m.lathe([(0.02, -r * 1.36), (r * 0.16, -r * 1.26), (0.02, -r * 1.12)], mat, n=4, matrix=T(p))


def bunch(v, far, center, radii, count, r, strings=0, seed=1, spread=0.6):
    """A full cloud of balloons with its strings from the origin. Behind the balloons a core in patches of the same colors, so no hole looks through"""
    g = np.random.default_rng(seed)
    placed = []
    for i in range(count):
        u, w = 1 - (2 * i + 1) / count, i * pi * (3 - sqrt(5)) + (g.random() - 0.5) * 0.12
        p = pear(center, radii, u, w, 1 - 0.09 * g.random())
        out = (pear(center, radii, u, w, 1.0) - Vector(center)).normalized()
        near = sorted(placed, key=lambda q: (q[0] - p).length)[:6]
        colors = [c for c in range(len(BALLOON)) if c not in [q[1] for q in near]] or list(range(len(BALLOON)))
        c = colors[int(g.random() * len(colors))]
        dome(v, p, out, r * (0.9 + 0.22 * g.random()), BALLOON[c])
        if u < -0.45:  # the knots one sees from below
            v.lathe([(0.02, -r * 1.42), (r * 0.17, -r * 1.3), (0.05, -r * 1.05)], BALLOON[c], n=4, matrix=T(p))
        placed.append((p, c))
    for m, s, n in ((v, 0.9, 14), (far, 1.05, 10)):
        rings = [[pear(center, radii, -cos(pi * j / (n - 4)) * 0.995, 2 * pi * i / n, s) for i in range(n)] for j in range(n - 3)]
        faces, mats = [], []
        for j in range(n - 4):
            faces += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
            mats += [BALLOON[int(g.random() * 8)] for i in range(n)]
        faces += [tuple(range(n))[::-1], tuple(range((n - 4) * n, (n - 3) * n))]
        m.add([p for ring in rings for p in ring], faces, mats + [BALLOON[0], BALLOON[4]])
    for i in range(strings):
        u, w = -0.98 + 0.55 * (i + 0.5) / strings, i * pi * (3 - sqrt(5))
        a = Vector((spread * sqrt((i + 0.5) / strings) * cos(w), spread * sqrt((i + 0.5) / strings) * sin(w), 0))
        v.tube([a, pear(center, radii, u, w, 0.95)], 0.022 + 0.012 * (radii[0] > 8), string, n=3)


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


def palm():
    v, far = Mesh(), Mesh()
    g = np.random.default_rng(63)
    pts = [Vector((1.5 * (i / 5) ** 2, 0.5 * (i / 5) ** 2, 7.4 * i / 5)) for i in range(6)]
    v.tube(pts, [0.45, 0.37, 0.33, 0.3, 0.27, 0.24], bark, n=7)
    for i in range(1, 6):
        v.lathe([(0.3 - 0.02 * i, -0.8), (0.46 - 0.03 * i, -0.6), (0.3 - 0.02 * i, -0.55)], wood, n=7, matrix=T(pts[i]))
    for i in range(9):
        leafy(v, pts[-1] + Vector((0, 0, 0.025 * i)), 40 * i + g.random() * 20, 4.0 + g.random(), 1.3, 0.55, 0.9, leaf if i % 2 else darkleaf, parts=5)
        far.box(pts[-1] + Vector((1.6 * cos(i * 0.7), 1.6 * sin(i * 0.7), 0)), (1, 1, 0.3), leaf)
    for i in range(4):
        v.ball(pts[-1] + Vector((0.35 * cos(i * 1.6), 0.35 * sin(i * 1.6), -0.35)), 0.24, wood, n=5)
    far.tube(pts[::5], 0.35, bark, n=4)
    static("Palm", v, far=far)


def lean(*meshes_):
    """Materials without a picture need no places in one: that saves a third of a file"""
    for m in meshes_:
        if m is None:
            continue
        bare = {i for i, name in enumerate(m.materials) if not any(key in k.materials[name]["Stages"][0] for key in ("baseColorMap", "normalMap"))}
        for face in m.bm.faces:
            if face.material_index in bare:
                for loop in face.loops:
                    loop[m.uv].uv = (0, 0)


def static(name, v, c=None, far=None, **kw):
    lean(v, far)
    if name != "Ground":  # a centimeter is precise enough where nobody drives
        for vert in v.bm.verts:
            vert.co = [round(q, 2) for q in vert.co]
    k.static(A + name, v, c, far=far, **kw)


def decor(name, v, far=None, **kw):
    lean(v, far)
    for vert in v.bm.verts:
        vert.co = [round(q, 2) for q in vert.co]
    k.decor(A + name, v, far=far, **kw)


def prop(name, title, v, c, **kw):
    lean(v)
    k.prop("sumo_film_sky_" + name, "Balloon House " + title, v, c, **kw)


def dome(m, p, out, r, mat, n=8):
    """The half of a balloon that one sees when it hangs at the outside of a bunch: open at its back"""
    turn = Vector(out).to_track_quat("Z", "Y").to_matrix().to_4x4()
    rings = [[(r * sin(d(a)) * cos(2 * pi * i / n), r * sin(d(a)) * sin(2 * pi * i / n), r * cos(d(a))) for i in range(n)] for a in (112, 78, 42)]
    verts = [q for ring in rings for q in ring] + [(0, 0, r)]
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(2) for i in range(n)]
    faces += [(2 * n + i, 2 * n + (i + 1) % n, 3 * n) for i in range(n)]
    m.add(verts, faces, mat, matrix=T(p) @ M.Diagonal((1, 1, 1.18, 1)) @ turn)


def pear(center, radii, u, w, s=1.0):
    """A point on a slightly pear-shaped egg: u -1 (below) to 1, w around"""
    wide = sqrt(max(0, 1 - u * u)) * (1 + 0.2 * u) * s
    return Vector((center[0] + radii[0] * wide * cos(w), center[1] + radii[1] * wide * sin(w), center[2] + radii[2] * s * (u if u > 0 else u * 1.22)))


def turf(v, a, b, seed, low=-0.42, mat=None):
    """Ragged turf that hangs over an edge from a to b, below the trim and outside of it (to the right of a -> b): no straight outline"""
    g = np.random.default_rng(seed)
    a, b = Vector((*a, 0)), Vector((*b, 0))
    way = (b - a).normalized()
    a, b = a + way * 0.05, b - way * 0.05  # its ends are not in the plane of the floor's sides
    out = Vector((way.y, -way.x, 0))
    n = max(3, round((b - a).length / 1.15))
    rings = []
    for i in range(n + 1):
        w = (0.3 + 0.9 * g.random()) * (0.25 if i in (0, n) else 1)
        p = a.lerp(b, i / n)
        deep = 0.5 + 1.3 * g.random()
        rings.append([p - out * 0.2 + Vector((0, 0, low)), p - out * 0.2 + Vector((0, 0, low - deep * 0.8)), p + out * w * 0.7 + Vector((0, 0, low - deep)),
                      p + out * w + Vector((0, 0, low - 0.35)), p + out * w * 0.6 + Vector((0, 0, low - 0.03))])
    v.loft(rings, mat or lawn, uv=5.0)


def rope_rails(xs, y0, y1, z0, z1):
    """Posts, hand ropes and netting just outside a plank bridge, where its collision has the rails"""
    long = hypot(y1 - y0, z1 - z0)
    count = round(long / 2.5)
    for x in (xs[0] - 0.11, xs[1] + 0.11):
        for q in range(count):
            t = q / count
            PANELS.append(("Rail", x, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t, 90, long / count / 2.5, degrees(atan2(z1 - z0, y1 - y0))))


def bed():
    """A raised flower bed of 4 x 1.1 m, along x"""
    v = Mesh()
    g = np.random.default_rng(61)
    looks.plate(v, looks.rounded((4.0, 1.1), 0.3, n=2), 0.5, 0.52, soil, stone, trim=stone, width=0.18, band=0.5)
    for i in range(7):
        p = Vector((-1.6 + 3.2 * i / 6, (g.random() - 0.5) * 0.3, 0.55))
        v.ball(p, 0.36 + 0.1 * g.random(), leaf if i % 2 else darkleaf, n=6, scale=(1.1, 0.9, 0.9))
    for i in range(22):
        p = Vector((-1.75 + 3.5 * i / 21, (g.random() - 0.5) * 0.75, 0.9 + 0.3 * g.random()))
        v.ball(p, 0.15 + 0.05 * g.random(), BALLOON[int(g.random() * 8)], n=5, scale=(1, 1, 0.7))
        if i % 4 == 0:
            v.ball(p + Vector((0, 0, 0.1)), 0.07, white, n=4)
    static("Bed", v)


def tree():
    """A round tree in blossom, 7 m high, a bit crooked"""
    v, far = Mesh(), Mesh()
    g = np.random.default_rng(62)
    v.tube([(0, 0, -0.1), (0.15, 0.1, 1.4), (-0.15, 0, 2.8), (0.2, -0.1, 4.4)], [0.5, 0.36, 0.3, 0.2], bark, n=7)
    v.tube([(0, 0, 2.4), (1.0, 0.3, 3.6)], [0.18, 0.08], bark, n=5)
    v.tube([(0, 0, 2.8), (-1.0, -0.4, 3.9)], [0.18, 0.08], bark, n=5)
    blobs = ((0, 0, 5.6, 1.9), (1.4, 0.5, 4.4, 1.35), (-1.4, -0.4, 4.6, 1.4), (0.2, 1.3, 4.5, 1.3), (0.1, -1.3, 4.7, 1.3))
    for i, (x, y, z, r) in enumerate(blobs):
        v.ball((x, y, z), r, blossom if i % 2 else pink, n=9, scale=(1, 1, 0.85))
        for q in range(9):
            way = Vector((g.random() - 0.5, g.random() - 0.5, g.random() - 0.3)).normalized()
            v.ball(Vector((x, y, z)) + Vector((way.x * r, way.y * r, way.z * r * 0.85)), 0.2, white if q % 2 else trim_pink, n=4)
        far.ball((x, y, z), r, pink, n=5)
    far.tube([(0, 0, 0), (0.2, 0, 4.4)], 0.4, bark, n=4)
    static("Tree", v, far=far)


def fern():
    """A tuft of leaves and flowers that hangs out of a cliff or over an edge, to +x"""
    v = Mesh()
    g = np.random.default_rng(64)
    for q in range(8):
        leafy(v, (0, 0, 0), -80 + 160 * q / 7 + g.random() * 12, 1.7 + g.random(), 0.65, 0.7, 0.95, leaf if q % 2 else darkleaf, parts=4)
    v.ball((0, 0, 0), 0.5, darkleaf, n=6, scale=(1, 1.3, 0.8))
    for q in range(3):
        v.ball((0.5 + 0.3 * q, 0.5 * (q - 1), 0.35), 0.17, BALLOON[(q * 3 + 2) % 8], n=5)
    static("Fern", v)


def warp(p):
    """What makes the house crooked: everything above the ground floor is turned, tilted and leans. Flat things stay flat, so windows stay on their walls"""
    x, y, z = p
    if z < 4.995:
        return Vector((x, y, z))
    a, t = d(-2.2), z - 5
    x, y = x * cos(a) - (y + 3) * sin(a), x * sin(a) + (y + 3) * cos(a) - 3
    return Vector((x - 0.075 * t, y + 0.025 * t, z + 0.03 * x))


def scallops(m, place, u0, u1, v0, v1, count, lift0, lift1, mat, thick=0.08):
    """A row of round shingles, without its back and the side under the row above. place(u, v, out): u along the row, v down the slope"""
    w = (u1 - u0) / count
    h = min(w * 0.5, (v1 - v0) * 0.6)
    pts = [(u0, v0), (u1, v0)]
    for i in reversed(range(count)):
        mid = u0 + w * (i + 0.5)
        pts += [(mid + w * 0.5, v1 - h), (mid + w * 0.36, v1 - h * 0.32), (mid, v1), (mid - w * 0.36, v1 - h * 0.32)]
    pts.append((u0, v1 - h))
    n = len(pts)
    verts = [place(u, s, lift0 + (lift1 - lift0) * (s - v0) / (v1 - v0) + q) for q in (-thick, 0) for u, s in pts]
    m.add(verts, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(1, n)] + [tuple(range(n, 2 * n))], mat)


def window_at(v, matrix, w, h):
    v.box((0.02, 0, 0), (0.14, w + 0.4, h + 0.4), white, matrix=matrix)
    v.box((0.07, 0, 0), (0.12, w, h), glass, matrix=matrix)
    v.box((0.11, 0, 0), (0.12, 0.09, h), white, matrix=matrix)
    v.box((0.10, 0, 0), (0.12, w, 0.09), white, matrix=matrix)


def mesa(v, box, top, bottom, seed, foot=1.05, n=64, uv=7.0):
    """Cliffs in columns below a floor: ledges, ribs, a wider foot in the clouds"""
    g = np.random.default_rng(seed)
    cx, cy = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2
    outline = perimeter(*box, n)
    column = [0.0]
    for i in range(1, n):
        column.append(g.random() if g.random() < 0.55 else column[-1])
    levels = ((0, 0.0), (0.05, 1.0), (0.17, 1.3), (0.2, 0.2), (0.38, 1.0), (0.42, 2.2), (0.62, 2.6), (0.66, 1.2), (0.85, 1.6), (1.0, 0.0))
    rings = []
    for t, back in levels:
        ring = []
        for i, (px, py) in enumerate(outline):
            way = Vector((px - cx, py - cy))
            far_ = way.length
            in_ = 0.2 if t == 0 else back + 1.9 * column[i] + 0.5 * g.random()
            s = max(0.1, 1 - in_ / far_) * (1 + (foot - 1) * max(0, t - 0.6) / 0.4)
            ring.append((cx + way.x * s, cy + way.y * s, top + (bottom - top) * t + (0 if t in (0, 1) else (column[i] - 0.5) * 2.2 + 0.6 * g.random())))
        rings.append(ring)
    mats = []
    faces = []
    for r in range(len(levels) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
            mats.append(moss if r in (2, 6) else cliff2 if column[i] > 0.6 else cliff)
    faces += [tuple(range(n))[::-1], tuple(range((len(levels) - 1) * n, len(levels) * n))]
    v.add([p for ring in rings for p in ring], faces, mats + [cliff, cliff], uv=uv)


def merge(m, other):
    """Puts the shapes of another Mesh in m"""
    for face in list(other.bm.faces):
        made = m.bm.faces.new([m.bm.verts.new(q.co) for q in face.verts])
        name = other.materials[face.material_index]
        if name not in m.materials:
            m.materials.append(name)
        made.material_index, made.smooth = m.materials.index(name), True
        for a, b in zip(made.loops, face.loops):
            a[m.uv].uv = b[other.uv].uv
    other.bm.free()


def carried(v, corners, knot):
    """The ropes of a patch that hangs from a bunch"""
    for p in corners:
        v.tube([Vector(p), Vector(knot)], 0.045, rope, n=3)
        v.tube([Vector(p) - Vector((0, 0, 0.8)), Vector(p) + Vector((0, 0, 0.35))], 0.11, wood, n=5)
    v.ball(knot, 0.22, trim_red, n=6)


def flower_ring(v, x, y, r):
    """A painted flower on the grass, flush"""
    for q in range(6):
        a = d(60 * q)
        looks.plate(v, looks.circle(r * 0.34, 10, x + r * 0.62 * cos(a), y + r * 0.62 * sin(a)), 0.01, 0.03, BALLOON[[0, 2, 4, 6, 1, 7][q]])
    looks.plate(v, looks.circle(r * 0.33, 12, x, y), 0.016, 0.03, white)


def small_bunch():
    """Carries a patch, its strings meet at the origin"""
    v, far = Mesh(), Mesh()
    bunch(v, far, (0, 0, 6.6), (4.6, 4.6, 4.2), 72, 1.18, strings=20, seed=9, spread=0.1)
    v.ball((0, 0, 0), 0.2, string, n=6)
    decor("Bunch", v, far=far, sharp=80)


def rail_panel():
    """2.5 m of the rope rails of a plank bridge, along x from 0, seen from both sides"""
    v = Mesh()
    v.tube([(0, 0, -1.0), (0, 0, 1.3)], 0.13, wood, n=6)
    v.ball((0, 0, 1.38), 0.17, trim_yellow, n=6)
    for h in (1.05, 0.55):
        looks.rope(v, (0, 0, h), (2.5, 0, h), 0.14, 0.055, rope, parts=4, n=4)
    for q in range(2):
        for s in (-1, 1):
            v.tube([(0.625 + 1.25 * q - 0.625 * s, 0, 0.02), (0.625 + 1.25 * q + 0.625 * s, 0, 0.95)], 0.025, rope, n=3)
    static("Rail", v)


def fence_panel():
    """2.4 m of picket fence along x from 0, with one post"""
    v = Mesh()
    for i in range(7):
        top = 1.0 + 0.06 * sin(i * 2.1)
        v.prism([(-0.08, 0.02), (0.08, 0.02), (0.08, top - 0.14), (0, top), (-0.08, top - 0.14)], 0.05, white, matrix=T((2.4 * (i + 0.5) / 7, 0, 0)) @ R(0.05 * sin(i * 1.7), 4, "Y"))
    v.box((0, 0, 0.55), (0.16, 0.16, 1.1), white)
    v.ball((0, 0, 1.16), 0.12, white, n=6)
    for h in (0.3, 0.75):
        v.tube([(0.05, 0, h), (2.35, 0, h)], 0.045, white, n=4)
    static("Fence", v)


def chimney_at(z):
    """The middle of the chimney at a height: it leans the other way than the house"""
    return Vector((CHIMNEY[0] + 0.012 * (z - 11) ** 2, CHIMNEY[1] + 0.03 * (z - 11), z))


def picket_fence(v, c, a, b, every=2.4):
    """White pickets from a to b on a floor, with a lamp at both ends; its collision a wall 1.05 m high"""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    way, long = (b - a).normalized(), (b - a).length
    turn = atan2(way.y, way.x)
    count = max(1, round(long / every))
    for i in range(count):
        p = a + way * long * i / count
        PANELS.append(("Fence", p.x, p.y, 0.0, degrees(turn), long / count / every, 0))
    for p in (a, b):
        v.box(p + Vector((0, 0, 0.8)), (0.2, 0.2, 1.7), white)
        v.ball(p + Vector((0, 0, 1.88)), 0.26, glass, n=8)
        v.lathe([(0.05, 2.1), (0.32, 2.16), (0.05, 2.34)], trim_red, n=6, matrix=T(p))
    c.box((0, 0, 0), (long, 0.24, 1.05), white, matrix=T((a + b) / 2 + Vector((0, 0, 0.525))) @ R(turn, 4, "Z"))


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
    bridges = [(BRIDGE, GARDEN[3], MOUNT[2], 0.0, MZ), (GANG, DECK[3], GARDEN[2], AZ, 0.0)]
    bridges += [(tuple(sorted((s * SIDE_RAMP[0], s * SIDE_RAMP[1]))), DECK[3], WEST[2], AZ, 0.0) for s in (-1, 1)]
    for xs, ya, yb, za, zb in bridges:
        slab(c, xs[0], xs[1], ya, yb, za, zb, bridgewood)
        ramp(v, xs[0], xs[1], ya, yb, za, zb, bridgewood, wood, trim_yellow)
        for x in (xs[0] - 0.22, xs[1]):  # its rails, outside it
            slab(c, x, x + 0.22, ya, yb, za + 1.05, zb + 1.05, rope, t=1.05)
        rope_rails(xs, ya, yb, za, zb)
        for x in (xs[0] - 0.11, xs[1] + 0.11):  # their last posts
            v.tube([(x, yb, zb - 1.0), (x, yb, zb + 1.3)], 0.13, wood, n=6)
            v.ball((x, yb, zb + 1.38), 0.17, trim_yellow, n=6)

    # what one sees, with the same outlines
    looks.plate(v, rect(*GARDEN), 0.0, 1.2, lawn, soil, trim=trim_white, uv=6.0)
    chunk(v, GARDEN, -1.0, 14.0, soil, 11, n=38, roots=20, pipes=4)
    for i, (a, b) in enumerate((((x0, y0), (GANG[0] - 0.4, y0)), ((GANG[1] + 0.4, y0), (x1, y0)), ((x1, -5.5), (x1, y1)), ((4.4, y1), (BRIDGE[1] + 0.5, y1)),
                                ((BRIDGE[0] - 0.5, y1), (x0, y1)), ((x0, y1), (x0, -3.8)))):
        turf(v, a, b, 70 + i)
    for box, seed in ((WEST, 12), (EAST, 13)):
        looks.plate(v, rect(*box), 0.0, 1.0, meadow, soil, trim=trim_pink, uv=6.0)
        chunk(v, box, -0.8, 9.0, soil, seed, n=28, roots=10, pipes=1)
        s = 1 if box is EAST else -1
        ramp_x = sorted((s * SIDE_RAMP[0], s * SIDE_RAMP[1]))
        turf(v, (box[0], box[2]), (ramp_x[0] - 0.4, box[2]), seed * 10, mat=meadow)
        turf(v, (ramp_x[1] + 0.4, box[2]), (box[1], box[2]), seed * 10 + 1, mat=meadow)
        turf(v, (box[1], box[3]), (box[0], box[3]), seed * 10 + 2, mat=meadow)
        if box is EAST:
            turf(v, (box[1], box[2]), (box[1], box[3]), seed * 10 + 3, mat=meadow)
        else:
            turf(v, (box[0], box[3]), (box[0], box[2]), seed * 10 + 3, mat=meadow)
        knot = Vector(((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, KNOT_UP))
        for x in box[:2]:  # the strings of its bunch, from stakes under its corners
            for y in box[2:]:
                stake = Vector((x + 0.25 * (1 if x > knot.x else -1), y + 0.25 * (1 if y > knot.y else -1), -0.5))
                v.tube([stake, knot], 0.04, rope, n=3)
                v.tube([stake - Vector((0, 0, 0.6)), stake + Vector((0, 0, 0.1))], 0.1, wood, n=5)
    # the party horn's path: red and yellow chevrons, flush
    for q in range(6):
        y = HORN_Y - 0.9 - 1.15 * q
        pts = [(HORN_X - 1.2, y), (HORN_X, y - 0.7), (HORN_X + 1.2, y), (HORN_X + 1.2, y - 0.55), (HORN_X, y - 1.25), (HORN_X - 1.2, y - 0.55)]
        looks.plate(v, pts[::-1], 0.01, 0.03, red if q % 2 else yellow)
    # stepping stones: from the porch to the gangway and to the rope bridge, flush
    steps = [(0.6 + 1.5 * q, -13.2 - 0.35 * (q % 2) - 0.1 * q) for q in range(7)] + [(11.3 + 0.5 * (q % 2), -13.7 - 1.35 * q) for q in range(3)]
    steps += [(-9.8 + 0.7 * (q % 2), -12.0 + 1.75 * q) for q in range(14)]
    for q, (x, y) in enumerate(steps):
        looks.plate(v, [(x + (0.62 + 0.14 * sin(q * 3 + i * 2.2)) * cos(2 * pi * i / 8), y + (0.55 + 0.1 * sin(q + i * 3)) * sin(2 * pi * i / 8)) for i in range(8)], 0.01, 0.03,
                    stone if q % 3 else pale)
    # the anemometer's reach on the airship's back
    for q in range(-7, 8):
        a0 = 90 + 7 * q
        if q % 2 == 0:
            arc = looks.sector(CUP_ARM + CUP_R - 0.25, CUP_ARM + CUP_R, a0 - 3.5, a0 + 3.5, 1.0)
            looks.plate(v, [(CUPS[0] + px, CUPS[1] + py) for px, py in arc], AZ + 0.01, 0.03, trim_yellow)
    # the airship's back: planks between red trims, a compass and its hatches, flush
    looks.plate(v, rect(*DECK), AZ, 0.6, deckwood, leather, trim=trim_red, uv=5.0)
    yc = (DECK[2] + DECK[3]) / 2
    looks.plate(v, looks.circle(3.6, 28, 0, yc), AZ + 0.006, 0.05, teal)
    looks.plate(v, [(px, yc + py) for px, py in looks.star(3.3, 1.0, 8)], AZ + 0.012, 0.03, cream)
    looks.plate(v, [(px, yc + py) for px, py in looks.star(1.9, 0.7, 4, 45)], AZ + 0.018, 0.02, trim_red)
    for x in (-42, 20, 44):
        for q in range(3):
            pts = [(x + 1.3 * q, yc - 1.8), (x + 1.3 * q + 0.9, yc), (x + 1.3 * q, yc + 1.8), (x + 1.3 * q + 0.55, yc + 1.8), (x + 1.3 * q + 1.45, yc), (x + 1.3 * q + 0.55, yc - 1.8)]
            looks.plate(v, pts[::-1], AZ + 0.01, 0.03, cream)
    # picket fences with wide openings
    for a, b in (((GARDEN[0], -1.0), (GARDEN[0], GARDEN[3])), ((GARDEN[0], GARDEN[3]), (BRIDGE[0] - 1.5, GARDEN[3])),
                 ((-3.5, GARDEN[3]), (3.5, GARDEN[3])), ((GARDEN[1], 0.0), (GARDEN[1], GARDEN[3])), ((GARDEN[0], GARDEN[2]), (-8.0, GARDEN[2])),
                 ((WEST[0], -19.5), (WEST[0], -8.5)), ((EAST[1], -19.5), (EAST[1], -8.5))):
        sx = 0.12 if a[0] == b[0] and a[0] < 0 else -0.12 if a[0] == b[0] else 0
        sy = 0.12 if a[1] == b[1] and a[1] < 0 else -0.12 if a[1] == b[1] else 0
        picket_fence(v, c, (a[0] + sx, a[1] + sy), (b[0] + sx, b[1] + sy))
    # what the flower beds and trees along the edges are made of for a car
    for x, y, turn in BEDS:
        size = (1.2, 4.05, 1.1) if turn else (4.05, 1.2, 1.1)
        c.box((x, y, 0.55), size, stone)
    for x, y, turn in TREES:
        c.box((x, y, 1.6), (1.3, 1.3, 3.2), bark)
        looks.annulus(v, 0.55, 0.95, 0.0, 0.5, stone, n=10, matrix=T((x, y, 0)))
        v.lathe([(0.6, 0.3), (0.6, 0.4)], soil, n=10, matrix=T((x, y, 0)))
    # dressing at the edges of the small gardens: a bird bath, a bench; lamps at the corners of the airship's back
    looks.revolve(v, [(0.05, 0.0), (0.5, 0.0), (0.5, 0.15), (0.2, 0.3), (0.2, 0.75), (0.6, 0.85), (0.65, 1.0), (0.05, 0.92)], stone, n=12,
                  matrix=T((WEST[0] + 0.75, -14.0, 0)))
    v.lathe([(0.55, 0.9), (0.55, 0.96)], stream, n=12, matrix=T((WEST[0] + 0.75, -14.0, 0)))
    c.box((WEST[0] + 0.75, -14.0, 0.5), (1.3, 1.3, 1.0), stone)
    bench = T((EAST[1] - 0.65, -14.0, 0)) @ R(d(90), 4, "Z")
    v.box((0, 0, 0.5), (2.6, 0.55, 0.08), wood, matrix=bench)
    for q in range(3):
        v.box((0, 0.33, 0.65 + 0.16 * q), (2.6, 0.06, 0.1), wood, matrix=bench)
    for x in (-1.15, 1.15):
        v.box((x, 0, 0.22), (0.1, 0.45, 0.44), iron, matrix=bench)
        v.box((x, 0.27, 0.6), (0.1, 0.06, 0.8), iron, matrix=bench)
    c.box((0, 0.05, 0.53), (2.7, 0.65, 1.05), wood, matrix=bench)
    for x in (DECK[0] + 0.5, DECK[1] - 0.5, 24.0):
        p = Vector((x, DECK[2] + 0.5, AZ))
        looks.revolve(v, [(0.05, 0.0), (0.35, 0.0), (0.3, 0.3), (0.12, 0.4), (0.12, 2.3), (0.05, 2.35)], brass, n=8, matrix=T(p))
        v.ball(p + Vector((0, 0, 2.6)), 0.34, glass, n=8)
        v.lathe([(0.05, 2.85), (0.42, 2.9), (0.05, 3.12)], trim_red, n=8, matrix=T(p))
        c.box(p + Vector((0, 0, 1.2)), (0.7, 0.7, 2.4), brass)
    static("Ground", v, c)


# ---------------------------------------------------------------- the house

def window(v, p, facing, w, h, shutter=pink, box=True):
    """A lit window on a wall at p, looking to facing (degrees)"""
    m = T(p) @ R(d(facing), 4, "Z")
    for y, z, a, b in ((0, h / 2 + 0.1, w + 0.44, 0.22), (0, -h / 2 - 0.1, w + 0.56, 0.22), (-w / 2 - 0.1, 0, 0.2, h + 0.02), (w / 2 + 0.1, 0, 0.2, h + 0.02)):
        v.box((0.06, y, z), (0.3 if z < 0 else 0.24, a, b), white, matrix=m)
    v.box((0.02, 0, 0), (0.12, w, h), glass, matrix=m)
    v.box((0.09, 0, 0), (0.1, 0.09, h), white, matrix=m)
    v.box((0.08, 0, h * 0.12), (0.1, w, 0.09), white, matrix=m)
    if shutter:
        for s in (-1, 1):
            v.box((0.05, s * (w / 2 + 0.56), 0), (0.12, 0.64, h + 0.1), shutter, matrix=m)
            for q in range(3):
                v.box((0.11, s * (w / 2 + 0.56), -h / 2 + 0.3 + q * (h - 0.6) / 2), (0.08, 0.44, 0.12), white, matrix=m)
    if box:
        v.box((0.34, 0, -h / 2 - 0.42), (0.44, w + 0.3, 0.34), trim_red, matrix=m)
        for q in range(5):
            v.ball((0.36, -w / 2 + w * q / 4, -h / 2 - 0.17), 0.19, BALLOON[(q * 3) % 8] if q % 2 else leaf, n=5, matrix=m)


def house():
    v, c, far = Mesh(), Mesh(), Mesh()
    x0, x1, y0, y1 = HOUSE
    dx0, dx1, dz = DOOR
    floor1, floor2, top = 4.98, 9.3, 16.4  # m, where the upper floor and the gable begin, and the ridge
    ux0, ux1, uy0, uy1 = x0 - 0.35, x1 + 0.35, y0 - 0.45, y1 + 0.35  # the upper floor sticks out
    eave_x, eave_z = ux1 + 0.95, 8.35
    tx, ty, tr = TURRET

    def octagon(r, z):
        return [(tx + r * cos(d(22.5 + 45 * i)), ty + r * sin(d(22.5 + 45 * i)), z) for i in range(8)]
    blocks = (((x0, dx0), (y0, y1), (0, floor1)), ((dx1, x1), (y0, y1), (0, floor1)), ((dx0, dx1), (y0, y1), (dz, floor1)), ((dx0, dx1), (0.5, y1), (0, dz)))
    # ---- collision: the walls around the passage of the horn, the floors above, the turret and the porch roof
    for xs, ys, zs in (*blocks, ((ux0, ux1), (uy0, uy1), (floor1, floor2)), ((x0 - 0.4, 2.9), (-11.4, y0), (3.8, 4.55))):
        cbox(c, xs, ys, zs, siding)  # the porch roof's top stays well below the upper floor: no step a wheel could catch on
    c.loft([[(-eave_x, y, eave_z), (eave_x, y, eave_z), (0, y, top + 0.2)] for y in (uy0 - 0.8, uy1 + 0.6)], shingle)
    c.loft([octagon(tr, z) for z in (0, 11.3)], lilac)
    c.loft([octagon(tr + 0.7, 11.2), octagon(0.3, 18.0)], shingle)
    # ---- the ground floor: blue siding on a stone foundation
    for (xs, ys, zs) in blocks:
        cbox(v, xs, ys, (max(zs[0], 0.7) if xs != (dx0, dx1) else zs[0], zs[1]), siding)
        cbox(far, (xs[0] + 0.03, xs[1] - 0.03), (ys[0] + 0.03, ys[1] - 0.03), (zs[0], zs[1] - 0.03), siding)
    for xs in ((x0 - 0.15, dx0), (dx1, x1 + 0.15)):
        cbox(v, xs, (y0 - 0.15, y1 + 0.15), (-0.2, 0.7), stone)
    cbox(v, (dx0 + 0.02, dx1 - 0.02), (0.46, 0.48), (0.0, dz - 0.02), dark)  # inside, dark
    for x in (dx0 + 0.03, dx1 - 0.05):
        cbox(v, (x, x + 0.02), (y0 + 0.05, 0.46), (0.0, dz - 0.02), dark)
    cbox(v, (dx0 + 0.02, dx1 - 0.02), (y0 + 0.05, 0.46), (dz - 0.05, dz - 0.03), dark)
    # the door frame, and its door wide open against the wall: the horn lives in there
    for xs in ((dx0 - 0.28, dx0 + 0.03), (dx1 - 0.03, dx1 + 0.28)):
        cbox(v, xs, (y0 - 0.16, y0 + 0.02), (0.0, dz + 0.25), trim_red)
    cbox(v, (dx0 - 0.28, dx1 + 0.28), (y0 - 0.16, y0 + 0.02), (dz - 0.03, dz + 0.32), trim_red)
    rbox(v, (dx0 - 1.75, y0 - 0.11, 1.5), (2.4, 0.14, 2.9), teal, r=0.04)
    v.box((dx0 - 1.75, y0 - 0.2, 2.15), (1.5, 0.06, 1.0), glass)
    v.box((dx0 - 1.75, y0 - 0.2, 0.8), (1.5, 0.06, 0.9), cream)
    v.ball((dx0 - 2.75, y0 - 0.2, 1.4), 0.1, brass, n=6)
    looks.plate(v, rect(dx0 - 0.3, dx1 + 0.3, y0 - 0.95, y0 - 0.17), 0.01, 0.03, wood)  # porch boards, flush
    for x in (x0, x1):  # corner boards
        for y in (y0, y1):
            if (x, y) != (x1, y0):
                cbox(v, (x - 0.16, x + 0.16), (y - 0.16, y + 0.16), (0.6, floor1 - 0.1), white)
    # ---- the upper floor in yellow, with a white band and brackets below it
    cbox(v, (ux0, ux1), (uy0, uy1), (5.0, 8.75), butter)
    cbox(far, (ux0, ux1), (uy0, uy1), (5.0, 8.75), butter)
    cbox(v, (ux0 - 0.1, ux1 + 0.1), (uy0 - 0.1, uy1 + 0.1), (floor1 - 0.22, floor1 + 0.16), white)
    for x in (ux0, ux1):
        for y in (uy0, uy1):
            if (x, y) != (ux1, uy0):
                cbox(v, (x - 0.16, x + 0.16), (y - 0.16, y + 0.16), (5.08, 8.6), white)
    # ---- the gable, front and back, with round shingles in two pinks
    for m_ in (v, far):
        m_.loft([[(ux0, y, 8.72), (ux1, y, 8.72), (0, y, top - 0.55)] for y in (uy0 + 0.03, uy1 - 0.03)], coral, uv=1.5)
    slope = (top - 0.55 - floor2) / ux1
    for q in range(6):
        low = floor2 + 0.25 + 0.98 * q
        half = (top - 0.75 - low - 1.0) / slope
        if half > 0.6:
            scallops(v, lambda u, s, o: (u, uy0 - o, top - s), -half, half, top - low - 1.12, top - low, max(2, round(2 * half / 1.05)), 0.03, 0.14, pink if q % 2 else coral)
    for ys in ((uy0 - 0.16, uy0 + 0.1), (uy1 - 0.1, uy1 + 0.16)):
        cbox(v, (ux0 + 0.35, ux1 - 0.35), ys, (floor2 - 0.45, floor2 - 0.1), white)
    looks.annulus(v, 1.0, 1.32, 0.0, 0.3, white, n=18, matrix=T((0, uy0 - 0.1, 11.9)) @ R(d(90), 4, "X"))  # the round attic window
    v.lathe([(1.02, 0.0), (1.02, 0.12)], glass, n=18, matrix=T((0, uy0 - 0.12, 11.9)) @ R(d(90), 4, "X"))
    for q in range(2):
        v.box((0, uy0 - 0.27, 11.9), (0.1, 0.1, 2.02) if q else (2.02, 0.12, 0.1), white)
    # ---- the roof: two slabs with nine rows of round shingles each, white boards along its slopes
    long = hypot(eave_x, top - eave_z)
    ry0, ry1 = uy0 - 0.85, uy1 + 0.65
    for s in (-1, 1):
        along, out = Vector((s * eave_x, 0, eave_z - top)) / long, Vector((s * (top - eave_z), 0, eave_x)) / long
        for m_ in (v, far):
            for xa, xb, ya in ((0, 4.4, ry0), (4.4, eave_x, ry0 if s < 0 else ty)):  # the lower half begins at the turret
                za, zb = top - (top - eave_z) * xa / eave_x, top - (top - eave_z) * xb / eave_x
                m_.loft([[(s * xa, y, za), (s * xb, y, zb), (s * xb, y, zb - 0.28), (s * xa, y, za - 0.4)] for y in (ya, ry1)], shingle, uv=2.0)
        rows = 9
        for q in range(rows):
            step = long / rows
            scallops(v, lambda u, t, o: Vector((0, u, top)) + along * t + out * o, (ty if s > 0 and q > 3 else ry0) + 0.05, ry1 - 0.05, step * q, step * (q + 1) + 0.12 if q < rows - 1 else long + 0.1, 9 if s > 0 and q > 3 else 11,
                     0.03, 0.17, shingle if q % 2 else shingle2)
        for y in (ry0 - 0.02, ry1 + 0.02):
            cut = 0.42 if s > 0 and y < 0 else 1.0  # up to the turret
            v.tube([Vector((0, y, top + 0.05)), Vector((0, y, top + 0.05)).lerp(Vector((s * eave_x, y, eave_z - 0.05)), cut)], 0.2, white, n=5)
            for q in range(1, 7 if cut == 1 else 3):  # wooden lace under the boards
                p = Vector((0, y, top)) + along * (long * q / 7) - out * 0.42
                v.ball(p, 0.24, trim_red if q % 2 else white, n=6, scale=(1, 0.4, 1))
        v.tube([(s * eave_x, ry0 if s < 0 else ty, eave_z - 0.15), (s * eave_x, ry1, eave_z - 0.15)], 0.16, white, n=5)
    v.tube([(0, ry0 - 0.1, top + 0.14), (0, ry1 + 0.1, top + 0.14)], 0.22, red, n=6)
    for y in (ry0 - 0.1, ry1 + 0.1):
        v.lathe([(0.14, 0.0), (0.3, 0.35), (0.12, 0.6), (0.02, 1.5)], brass, n=8, matrix=T((0, y, top + 0.1)))
    # a dormer on each slope with its own little roof
    for s, y in ((-1, -4.6), (1, -2.9)):
        dorm = T((s * 5.1, y, 11.55)) @ R(d(90 if s > 0 else -90), 4, "Z") @ T((0, 0.3, 0))
        v.box((0, 0.6, 0), (2.5, 3.4, 2.4), butter if s < 0 else mint, matrix=dorm)
        v.loft([[(-1.7, yy, 1.05), (1.7, yy, 1.05), (0, yy, 2.7)] for yy in (-1.5, 2.4)], shingle2, matrix=dorm)
        for q in (-1, 1):
            v.tube([(q * 1.75, -1.52, 1.05), (0, -1.52, 2.75)], 0.13, white, n=4, matrix=dorm)
        window_at(v, dorm @ T((0, -1.1, 0.05)) @ R(d(-90), 4, "Z"), 1.3, 1.4)
    # ---- the turret at the corner: a bay window of two floors in lilac, its own pointed roof
    v.loft([octagon(tr, z) for z in (0.0, 4.9, 5.0, 11.3)], lilac, uv=1.5)
    far.loft([octagon(tr, 0), octagon(tr, 11.3)], lilac)
    far.loft([octagon(tr + 0.7, 11.2), octagon(0.05, 18.0)], teal)
    v.loft([octagon(tr + 0.14, -0.1), octagon(tr + 0.14, 0.7)], stone)
    for z, r, high in ((4.75, 0.2, 0.4), (9.15, 0.16, 0.3), (11.0, 0.3, 0.45)):
        v.loft([octagon(tr + r, z), octagon(tr + r, z + high)], white)
    flat_r = tr * cos(d(22.5))
    for facing in (-135, -90, -45, 0):
        for z, h in ((2.7, 2.6), (7.1, 2.4)):
            p = Vector((tx + flat_r * cos(d(facing)), ty + flat_r * sin(d(facing)), z))
            if z < 5 or facing != -135:
                window(v, p, facing, 1.1, h, shutter=None, box=False)
                v.box((0.05, 0, -h / 2 - 0.62), (0.12, 1.5, 0.6), mint, matrix=T(p) @ R(d(facing), 4, "Z"))
    for q in range(16):
        a = d(22.5 * q + 11)
        v.ball((tx + (tr + 0.2) * cos(a), ty + (tr + 0.2) * sin(a), 10.35), 0.2, trim_yellow if q % 2 else trim_pink, n=5)
    rows, rr, zt = 7, tr + 0.95, 18.0
    v.lathe([(rr - 0.35, 11.3), (0.05, zt)], teal, n=16, matrix=T((tx, ty, 0)))
    for q in range(rows):
        za, zb = 11.15 + (zt - 11.15) * q / rows, 11.15 + (zt - 11.15) * (q + 1) / rows + 0.1
        ra, rb = rr * (1 - q / rows) + 0.06, max(0.04, rr * (1 - (q + 1) / rows) - 0.02)
        v.lathe([(max(0.03, ra - 0.12), za), (ra, za), (rb, zb)], teal if q % 2 else tealdark, n=32,
                wave=lambda j, a, r, z: (r, z + (0.34 * (abs(sin(a * 4)) < 0.5) if j < 2 else 0)), matrix=T((tx, ty, 0)))
    v.lathe([(0.14, zt - 0.4), (0.26, zt), (0.1, zt + 0.25), (0.05, zt + 1.3)], brass, n=8, matrix=T((tx, ty, 0)))
    # ---- the chimney, wide and crooked: all strings come out of it
    cx, cy = CHIMNEY
    zc = CHIMNEY_TOP
    for q in range(8):  # courses of bricks, a little out of line
        z = 10.6 + (zc - 0.9 - 10.6) * q / 8
        rbox(v, chimney_at(z + (zc - 11.5) / 16) + Vector((0.05 * sin(q * 2.3), 0.05 * cos(q * 3.1), 0)), (2.1, 2.1, (zc - 11.5) / 8 - 0.04), brick if q % 2 else brick2, r=0.07)
    rbox(v, chimney_at(zc - 0.72), (2.6, 2.6, 0.4), white, r=0.08)
    rbox(v, chimney_at(zc - 0.3), (2.3, 2.3, 0.44), brick, r=0.08)
    v.box(chimney_at(zc - 0.06), (1.7, 1.7, 0.08), dark)
    far.box((cx, cy, 14.8), (2.2, 2.2, zc - 10.8), brick)
    c.loft([[(p.x + a, p.y + b, p.z) for a, b in ((-1.1, -1.1), (1.1, -1.1), (1.1, 1.1), (-1.1, 1.1))] for p in (chimney_at(12.0), chimney_at(15.5), chimney_at(zc - 0.1))], brick)
    # ---- windows with shutters: front, east, west, north
    for x in (-4.9, -0.6):
        window(v, (x, uy0, 7.1), -90, 1.4, 2.1, shutter=teal)
    window(v, (1.3, y0, 2.5), -90, 1.3, 2.0, shutter=pink)
    for y in (-6.0, -0.6):
        window(v, (x0, y, 2.9), 180, 1.4, 2.0)
        window(v, (ux0, y, 7.1), 180, 1.4, 2.0, shutter=teal, box=False)
    window(v, (x1, 0.0, 2.9), 0, 1.4, 2.0)
    window(v, (ux1, -1.6, 7.1), 0, 1.6, 2.0, shutter=teal, box=False)
    for x in (-4.6, 0.0, 4.6):
        window(v, (x, y1, 2.9), 90, 1.4, 2.0)
        if x:
            window(v, (x, uy1, 7.1), 90, 1.4, 2.0, shutter=teal, box=False)
    window(v, (0, uy1, 11.6), 90, 1.4, 1.6, shutter=None, box=False)
    # ---- the porch roof on brackets, with a hem of white lace
    px0, px1 = x0 - 0.4, 2.9
    v.loft([[(x, y0, 4.68), (x, y0, 4.3), (x, -11.45, 3.74), (x, -11.45, 4.0)] for x in (px0, px1)], shingle2)
    down = Vector((0, -11.45 - y0, 4.0 - 4.68))
    for q in range(2):
        scallops(v, lambda u, t, o: Vector((u, y0, 4.68 + o)) + down * t, px0 + 0.02, px1 - 0.02, 0.47 * q, 0.47 * q + 0.56, 10, 0.03, 0.13, mint if q else teal)
    cbox(v, (px0 - 0.06, px1 + 0.06), (-11.56, -11.42), (3.6, 3.9), white)
    for q in range(17):
        v.ball((px0 + 0.3 + (px1 - px0 - 0.6) * q / 16, -11.49, 3.55), 0.2, white if q % 2 else trim_pink, n=6, scale=(1, 0.4, 1))
    for x in (px0 + 0.25, -4.7, -0.3, px1 - 0.3):
        v.prism([(0.0, 3.95), (-2.1, 3.62), (-1.9, 3.35), (-0.55, 2.7), (0.0, 1.7)], 0.18, white, matrix=T((x, y0, 0)) @ R(d(90), 4, "Z"))
    for x in (-5.6, 0.0):  # porch lamps
        v.tube([(x, -10.4, 3.9), (x, -10.4, 3.5)], 0.03, brass, n=4)
        v.ball((x, -10.4, 3.32), 0.24, glass, n=8)
    # ---- bushes with flowers along the walls, inside the collision of the house
    g = np.random.default_rng(8)
    for xs, ys in (((x1 + 0.05, x1 + 0.8), (-4.8, y1)), ((x0 - 0.8, x0 - 0.05), (y0 + 0.6, y1)), ((x0, x1), (y1 + 0.05, y1 + 0.8))):
        cbox(c, (xs[0] - 0.05, xs[1]), (ys[0], ys[1] + (0.8 if ys[1] == y1 else 0)), (0, 1.3), leaf)
        count = int(max(xs[1] - xs[0], ys[1] - ys[0]) / 1.05)
        for q in range(count):
            t = (q + 0.5) / count
            p = Vector((xs[0] + (xs[1] - xs[0]) * (t if xs[1] - xs[0] > 1 else 0.5), ys[0] + (ys[1] - ys[0]) * (t if ys[1] - ys[0] > 1 else 0.5), 0.5))
            v.ball(p, 0.64 + 0.12 * g.random(), leaf if q % 2 else darkleaf, n=7, scale=(1, 1, 0.95))
            for f in range(4):
                v.ball(p + Vector(((g.random() - 0.5) * 0.9, (g.random() - 0.5) * 0.9, 0.5 + 0.12 * g.random())), 0.13, BALLOON[(q + f * 3) % 8], n=4)
    for m_ in (v, c, far):
        for vert in m_.bm.verts:
            vert.co = warp(vert.co)
    static("House", v, c, far=far)


def mailbox():
    v, c = Mesh(), Mesh()
    p = Vector((-8.6, GARDEN[2] + 0.6, 0))
    rbox(v, p + Vector((0, 0, 0.6)), (0.3, 0.3, 1.2), white, r=0.04)
    v.prism([(-0.42, 0.0), (0.42, 0.0), (0.42, 0.4), (0.28, 0.65), (0.0, 0.76), (-0.28, 0.65), (-0.42, 0.4)], 1.1, red, matrix=T(p + Vector((0, 0, 1.2))))
    v.box(p + Vector((0.46, 0.2, 1.75)), (0.06, 0.1, 0.7), yellow)
    v.box(p + Vector((0.46, 0.38, 2.0)), (0.05, 0.3, 0.22), yellow)
    for q in range(2):  # the handprints of whoever lives there, in paint
        looks.plate(v, looks.circle(0.13, 7), 0.02, 0.03, yellow if q else BALLOON[4], matrix=T(p + Vector((-0.15 + 0.3 * q, -0.56, 1.55))) @ R(d(90), 4, "X"))
    c.box(p + Vector((0, 0, 1.0)), (1.0, 1.1, 2.0), wood)
    static("Mailbox", v, c)


# ---------------------------------------------------------------- the mountain, the bird, around it

MOUNT_OUTLINE = [(MOUNT[0], MOUNT[2]), (SPUR[0], MOUNT[2]), (SPUR[0], SPUR[2]), (SPUR[1], SPUR[2]), (SPUR[1], MOUNT[2]), (MOUNT[1], MOUNT[2]),
                 (MOUNT[1], MOUNT[3]), (MOUNT[0], MOUNT[3])]
FALLS = (((MOUNT[1], 42.0), 0, 5.0), ((MOUNT[0], 44.0), 180, 4.0), ((-20.8, MOUNT[2]), -90, 6.0), ((0.0, MOUNT[2]), -90, 7.0), ((21.0, MOUNT[2]), -90, 5.0))


def waterfall(v, at, facing, wide):
    """Over the edge at, falling outwards to facing, with its stream on top of the mountain, flush"""
    a = d(facing)
    out, side = Vector((cos(a), sin(a), 0)), Vector((-sin(a), cos(a), 0))
    base = Vector((at[0], at[1], 0))
    profile = [(0.02, MZ - 0.04), (0.5, MZ - 0.2), (1.1, MZ - 1.0), (1.7, MZ - 3.5), (2.2, MZ - 8), (2.7, -12), (3.3, -19), (4.0, -28)]
    rings = []
    for i, (o, z) in enumerate(profile):
        w = wide / 2 * (1 + 0.5 * i / len(profile))
        p = base + out * o + Vector((0, 0, z))
        rings.append([p + side * w, p + out * 0.3 + side * w * 0.5, p + out * 0.12, p + out * 0.3 - side * w * 0.5, p - side * w, p - out * 0.1])
    v.loft(rings, fall, uv=6.0)
    inner = base - out * 6.0
    pts = [inner + side * wide * 0.3, inner + out * 3 + side * wide * 0.36, base + side * wide / 2 + out * 0.05, base - side * wide / 2 + out * 0.05, inner + out * 3 - side * wide * 0.42, inner - side * wide * 0.2]
    looks.plate(v, [(p.x, p.y) for p in pts[::-1]], MZ + 0.012, 0.03, stream)
    for s in (-1, 1):  # wet stones on both sides, below the edge
        for q in range(3):
            v.ball(base + side * s * (wide / 2 + 0.4 + 0.5 * q) + out * 0.3 + Vector((0, 0, MZ - 1.2 - 0.9 * q)), 0.7, stone, n=6, scale=(1, 1.2, 0.8))


def mountain():
    v, c, far = Mesh(), Mesh(), Mesh()
    looks.plate(v, MOUNT_OUTLINE, MZ, 3.0, moss, cliff, trim=trim_orange, uv=6.0)
    far.add([(x, y, z) for z in (MZ - 1, MZ - 0.01) for x, y in looks.inset(MOUNT_OUTLINE, 0.06)], [tuple(range(8))[::-1], tuple(range(8, 16))] + [(i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i) for i in range(8)], moss)
    mesa(v, MOUNT, MZ - 2.85, -31.0, 22)
    mesa(v, (SPUR[0], SPUR[1], SPUR[2], SPUR[3] + 5), MZ - 2.85, -20.0, 23, foot=0.7, n=28)
    far.loft([[(px * s, 43 + py * s, z) for px, py in rect(MOUNT[0], MOUNT[1], -11, 11)] for s, z in ((0.98, MZ - 1), (0.9, -31))], cliff)
    for i, (a, b) in enumerate((((MOUNT[0], MOUNT[2]), (-24.5, MOUNT[2])), ((-17.0, MOUNT[2]), (BRIDGE[0] - 0.5, MOUNT[2])), ((24.0, MOUNT[2]), (MOUNT[1], MOUNT[2])),
                                ((MOUNT[1], MOUNT[2]), (MOUNT[1], 39.0)), ((MOUNT[1], 45.0), (MOUNT[1], MOUNT[3])), ((MOUNT[1], MOUNT[3]), (MOUNT[0], MOUNT[3])),
                                ((MOUNT[0], MOUNT[3]), (MOUNT[0], 46.5)), ((MOUNT[0], 41.5), (MOUNT[0], MOUNT[2])))):
        shifted = Mesh()
        turf(shifted, a, b, 90 + i, mat=moss)
        for vert in shifted.bm.verts:
            vert.co.z += MZ
        merge(v, shifted)
    for at_, facing, wide in FALLS:
        waterfall(v, at_, facing, wide)
    for x, y in PALMS:
        c.box((x, y, MZ + 2.5), (0.9, 0.9, 5.0), bark)
    for x, y, r in ((-2.5, 52.6, 1.1), (19.5, 52.8, 0.9), (25.0, 46.5, 0.8), (-25.0, 49.0, 0.8)):
        v.ball((x, y, MZ + r * 0.3), r, stone, n=8, scale=(1.3, 1, 0.8))
        c.box((x, y, MZ + r * 0.25), (r * 2.4, r * 1.8, r * 1.3), stone)
    # a signpost at the bridge, out of the way
    rbox(v, (BRIDGE[0] - 1.5, MOUNT[2] + 1.2, MZ + 1.2), (0.25, 0.25, 2.4), wood, r=0.04)
    rbox(v, (BRIDGE[0] - 1.5, MOUNT[2] + 1.0, MZ + 2.1), (1.8, 0.12, 0.5), yellow, r=0.04)
    c.box((BRIDGE[0] - 1.5, MOUNT[2] + 1.2, MZ + 1.2), (0.6, 0.6, 2.4), wood)
    v.tube([(MOUNT[0] + 1.0, MOUNT[3] - 0.5, MZ + 0.3), (-36, 60, 22)], 0.025, string, n=3)  # the kite's string, tied to a palm
    static("Mountain", v, c, far=far)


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
    static("Bird", v, c)


def wing():
    """One wing of the bird, from its shoulder to +y: three fans of feathers"""
    v = Mesh()
    for q in range(6):
        leafy(v, (0.3 - 0.25 * q, 0, 0), 90 - 8 * q, 2.7 - 0.25 * q, 0.75, 0.2, 0.25, FEATHER[(q + 4) % 8], parts=5, thick=0.06)
    v.ball((0, 0.4, 0), 0.5, FEATHER[1], n=8, scale=(1.2, 1, 0.6))
    decor("Wing", v)


# ---------------------------------------------------------------- the airship

def airship():
    v, far = Mesh(), Mesh()
    yc = (DECK[2] + DECK[3]) / 2
    axis = T((0, yc, HULL_Z)) @ UP_X
    steps, n = 20, 24
    profile = []
    for i in range(steps + 1):
        x = -HULL_L + 2 * HULL_L * i / steps
        profile.append((HULL_R * max(0.03, (1 - (x / HULL_L) ** 2)) ** 0.5, x))
    # gores in cream and teal along it, a red nose and tail
    rings = [[(r * cos(2 * pi * (i + 0.5) / n), r * sin(2 * pi * (i + 0.5) / n), z) for i in range(n)] for r, z in profile]
    faces, mats = [], []
    for j in range(steps):
        for i in range(n):
            faces.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
            mats.append(red if j < 2 or j > steps - 3 else cream if (i + 1) // 3 % 2 == 0 else teal)
    faces += [tuple(range(n))[::-1], tuple(range(steps * n, (steps + 1) * n))]
    v.add([p for ring in rings for p in ring], faces, mats + [brass, brass], matrix=axis)
    far.lathe([(r * 0.97, z * 0.995) for r, z in profile[::3] + [profile[-1]]], cream, n=10, matrix=axis)
    for x in (-40, -30, -18, -6, 6, 38):  # leather straps
        r = HULL_R * (1 - (x / HULL_L) ** 2) ** 0.5
        looks.revolve(v, [(r - 0.05, x - 0.25), (r + 0.1, x - 0.25), (r + 0.1, x + 0.25), (r - 0.05, x + 0.25)], leather, n=n, matrix=axis)
    for q in range(4):  # four fins at the tail
        turn = T((0, yc, HULL_Z)) @ R(d(45 + 90 * q), 4, "X")
        v.prism([(40, 3.6), (55, 2.0), (57.5, 6.5), (50, 8.5)], 0.35, trim_red if q % 2 else trim_yellow, matrix=turn @ R(d(-90), 4, "X"))
    # the gondola below, of wood and brass, its windows lit
    rbox(v, (0, yc, HULL_Z - HULL_R - 2.2), (22, 5.2, 3.2), wood, r=0.5)
    for q in range(9):
        v.box((-9.2 + 2.3 * q, yc, HULL_Z - HULL_R - 2.0), (1.6, 5.3, 1.2), glass)
    rbox(v, (0, yc, HULL_Z - HULL_R - 0.45), (23, 5.8, 0.4), brass, r=0.1)
    for x in (-9, -3, 3, 9):
        for s in (-1, 1):
            v.tube([(x, yc + s * 2.4, HULL_Z - HULL_R - 0.5), (x, yc + s * 3.6, HULL_Z - 1.6)], 0.1, brass, n=5)
    for s in (-1, 1):  # engine pods with small propellers that stand still
        pod = T((-14, yc + s * 7.0, HULL_Z - 3.0))
        v.lathe([(0.05, -2.2), (0.7, -1.6), (0.8, 0.8), (0.5, 1.8), (0.05, 2.0)], brass, n=10, matrix=pod @ UP_X)
        v.tube([(-14, yc + s * 6.4, HULL_Z - 3.0), (-14, yc + s * 4.6, HULL_Z - 1.6)], 0.15, brass, n=5)
        for q in range(3):
            v.box((-2.3, 0, 1.0), (0.1, 0.35, 2.0), wood, matrix=pod @ R(d(120 * q + 30), 4, "X"))
    # the anemometer's mount: a strut from the hull and a bearing below its axis
    v.tube([(CUPS[0], yc - HULL_R * 0.7, HULL_Z + 0.5), (CUPS[0], CUPS[1], AZ - 4.6)], 0.35, brass, n=8)
    v.lathe([(0.3, AZ - 4.9), (1.4, AZ - 4.2), (1.4, AZ - 3.65), (0.6, AZ - 3.6)], brass, n=14, matrix=T((CUPS[0], CUPS[1], 0)))
    # its name on a white board and its mark, a sun that whistles, away from the cups
    for s in (-1, 1):
        side = T((21.5, yc + s * (HULL_R - 0.35), HULL_Z)) @ R(0 if s < 0 else pi, 4, "Z")
        looks.plate(v, looks.rounded((25, 4.0), 1.6, n=3), 0.62, 1.2, white, trim_red, trim=trim_red, width=0.3, matrix=side @ R(d(90), 4, "X"))
        looks.letters(v, "MERRY GALE", 2.3, 0.3, teal, side @ T((0.4, -0.62, 0.05)))
        mark = T((-4.0, yc + s * (HULL_R - 0.05), HULL_Z)) @ R(0 if s < 0 else pi, 4, "Z") @ R(d(90), 4, "X")
        looks.plate(v, looks.star(3.1, 2.1, 12), 0.25, 0.8, trim_yellow, matrix=mark)
        looks.plate(v, looks.circle(1.8, 20), 0.34, 0.5, orange, matrix=mark)
        for x in (-0.6, 0.6):
            looks.plate(v, looks.circle(0.24, 8, x, 0.45), 0.4, 0.2, dark, matrix=mark)
        looks.annulus(v, 0.22, 0.45, 0.2, 0.42, red, n=12, matrix=mark @ T((0, -0.6, 0)))
    v.lathe([(0.5, 57.0), (0.35, 61.0)], brass, n=10, matrix=T((0, yc, HULL_Z)) @ UP_X)  # the propeller's shaft at the tail
    static("Airship", v, far=far)


def propeller():
    """The airship's propeller, along x: four wooden blades with brass tips"""
    v = Mesh()
    v.lathe([(0.05, -0.6), (0.7, -0.4), (0.7, 0.4), (0.05, 0.8)], brass, n=12, matrix=UP_X)
    for q in range(4):
        turn = R(d(90 * q), 4, "X")
        v.loft([[(0.1 * cos(d(a)) * (1 - z / 6) - 0.15, w * sin(d(a)) * (0.5 + 0.5 * sin(pi * min(z, 5.8) / 6.0)), z) for a in range(0, 360, 45)]
                for z, w in ((0.5, 0.45), (2.0, 0.65), (4.0, 0.6), (5.6, 0.35))], wood, matrix=turn)
        v.ball((0, 0, 5.7), 0.38, brass, n=6, scale=(0.4, 1, 0.5), matrix=turn)
    decor("Propeller", v)


# ---------------------------------------------------------------- what cars touch

def patch_visual(v, size, deep, floor, trim, seed, below=6.0, roots=6):
    """A garden patch: grass with a trim, soil sides as deep as its collision, a ragged point below"""
    sx, sy = size
    looks.plate(v, rect(-sx / 2, sx / 2, -sy / 2, sy / 2), 0.0, deep, floor, soil, trim=trim, uv=6.0)
    chunk(v, (-sx / 2, sx / 2, -sy / 2, sy / 2), -deep + 0.2, below, soil, seed, n=24, roots=roots)


def lift():
    v, c = Mesh(), Mesh()
    patch_visual(v, LIFT[2:], LIFT_DEEP, patch, trim_cyan, 41, roots=8)
    sx, sy = LIFT[2] / 2 - 0.18, LIFT[3] / 2 - 0.18
    carried(v, [(a * sx, b * sy, 0) for a in (-1, 1) for b in (-1, 1)], (0, 0, KNOT_UP))
    flower_ring(v, 0, 0, 3.2)
    kit.floor_cells(c, LIFT[2:], LIFT_DEEP, patch, cell=2.4)
    prop("lift", "garden lift", v, c, ground="asphalt", friction=0.9)


def ferry():
    v, c = Mesh(), Mesh()
    patch_visual(v, FERRY[2:], 3.0, patch, trim_cyan, 42, roots=8)
    sx, sy = FERRY[2] / 2 - 0.18, FERRY[3] / 2 - 0.18
    carried(v, [(a * sx, b * sy, 0) for a in (-1, 1) for b in (-1, 1)], (0, 0, KNOT_UP))
    flower_ring(v, 0, 0, 2.9)
    kit.floor_cells(c, FERRY[2:], 3.0, patch, cell=2.4)
    prop("ferry", "drifting garden", v, c, ground="asphalt", friction=0.9)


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
    chunk(v, (-width / 2 + 1, width / 2 - 1, 4.0, length - 0.5), -2.3, 6.0, soil, 43, n=24, roots=8)
    w = width / 2 - 0.18
    carried(v, [(s * w, y, 0) for s in (-1, 1) for y in (length * 0.4, length - 0.18)], (0, ROCK_KNOT, KNOT_UP))
    flower_ring(v, 0, length * 0.55, 3.0)
    prop("rock", "rocking garden", v, c, ground="asphalt", friction=0.9)


def horn():
    """A giant party horn, striped, its padded mouth at x = 0 pointing to +x"""
    v, c = Mesh(), Mesh()
    looks.barber(v, (-HORN_LONG, 0, 0), (-1.2, 0, 0), 0.92, [trim_pink, trim_yellow, trim_cyan], turns=4.0, n=18)
    v.lathe([(0.92, -1.25), (HORN_R, -0.35), (HORN_R * 0.98, -0.28)], brass, n=24, matrix=UP_X)
    looks.cushion(v, (-0.18, 0, 0), (0.42, 2 * HORN_R - 0.05, 2 * HORN_R - 0.05), trim_red, round_=3, n=20, rings=8)
    for q in range(12):  # a fringe of paper around the mouth
        a = 2 * pi * q / 12
        v.box((0, 0, 0), (0.5, 0.06, 0.22), BALLOON[q % 8], matrix=R(a, 4, "X") @ T((-0.55, 0, 1.0)))
    c.lathe([(0.92, -HORN_LONG), (0.92, -6.8), (0.92, -4.6), (0.92, -2.4), (HORN_R, -0.8), (HORN_R, 0.0)], red, n=8, matrix=UP_X)
    prop("horn", "party horn", v, c, ground="rubber", friction=0.5)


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
    prop("cups", "anemometer", v, c, ground="rubber", friction=0.5)


# ---------------------------------------------------------------- decor

def big_bunch():
    v, far = Mesh(), Mesh()
    bunch(v, far, (-2.0, -0.6, 25.5), (14.8, 13.6, 14.2), 330, 1.88, strings=64, seed=7, spread=0.75)
    decor("BunchBig", v, far=far, sharp=80)






def loose():
    v = Mesh()
    balloon(v, (0, 0, 0), 1.0, BALLOON[0])
    v.tube([(0, 0, -1.3), (0.2, 0, -2.5), (-0.1, 0, -3.6), (0.1, 0, -4.6)], 0.025, string, n=3)
    decor("Loose", v, sharp=80)


def loose_blue():
    v = Mesh()
    balloon(v, (0, 0, 0), 1.0, BALLOON[5])
    balloon(v, (0.9, 0.3, -0.3), 0.9, BALLOON[2])
    v.tube([(0, 0, -1.3), (0.4, 0, -2.6), (0.2, 0, -4.0)], 0.025, string, n=3)
    v.tube([(0.9, 0.3, -1.4), (0.4, 0, -2.6)], 0.025, string, n=3)
    decor("LooseTwo", v, sharp=80)


def cloud_shape():
    v, far = Mesh(), Mesh()
    g = np.random.default_rng(31)
    for i in range(11):
        x = -9 + 18 * i / 10
        r = 2.4 + 2.4 * (1 - abs(x) / 9.5) * (0.6 + 0.5 * g.random())
        p = (x, (g.random() - 0.5) * 5, r * 0.45 - 1)
        v.ball(p, r, cloudy, n=10, scale=(1.15, 1, 0.8))
        if i % 2 == 0:
            far.ball(p, r * 1.2, cloudy, n=6, scale=(1.2, 1, 0.75))
    decor("Cloud", v, far=far, sharp=100)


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
    decor("Kite", v)


def vane():
    """The weather vane on the roof: an arrow with a little balloon, it turns slowly"""
    v = Mesh()
    v.tube([(-1.4, 0, 0), (1.4, 0, 0)], 0.05, brass, n=5)
    v.prism([(1.4, -0.3), (2.0, 0.0), (1.4, 0.3)], 0.06, brass)
    v.prism([(-1.4, -0.45), (-0.8, -0.1), (-0.8, 0.1), (-1.4, 0.45), (-1.7, 0.0)], 0.06, brass)
    balloon(v, (0, 0, 0.9), 0.35, BALLOON[0])
    v.ball((0, 0, 0), 0.12, brass, n=6)
    decor("Vane", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=4.5)
    kit.gravity(a, (0, 0, 20), (260, 260, 90), -5.5)
    for name in ("Ground", "House", "Mountain", "Bird", "Mailbox"):
        a.put(A + name, 0, 0)
    a.put(A + "Airship", 0, 0, solid=False)  # no sky dome: render.py would show it from outside, and it hid the arena in the vote picture
    for x, y, turn in BEDS:
        a.put(A + "Bed", x, y, turn=90 * turn, solid=False)
    for x, y, turn in TREES:
        a.put(A + "Tree", x, y, turn=turn, solid=False)
    for i, (x, y) in enumerate(PALMS):
        a.put(A + "Palm", x, y, MZ, turn=degrees(atan2(y - 43, x)) + 20 * (i % 3 - 1), scale=0.9 + 0.12 * (i % 3), solid=False)
        a.put(A + "Fern", x, y, MZ + 0.15, turn=-90 if y > 45 else degrees(atan2(43 - y, -x)), scale=0.95, solid=False)
    for name, x, y, z, turn, size, tilt in PANELS:
        a.put(A + name, x, y, z, turn=turn, scale=size, tilt=tilt, solid=False)
    # ferns out of the cliffs and below the edges of the gardens: x, y, z, facing, scale
    for x, y, z, turn, size in ((-14.5, 32.6, -1.5, -90, 1.3), (-24.8, 32.7, -2.5, -120, 1.4), (-2.9, 32.9, -7.0, -90, 1.5), (4.3, 32.5, -2.0, -60, 1.2), (18.3, 32.6, -3.0, -90, 1.4),
                                (25.4, 33.4, -1.6, -45, 1.5), (25.3, 47.5, -2.0, 0, 1.5), (-25.4, 38.6, -2.4, 180, 1.5), (-25.2, 50.0, -5.5, 180, 1.6), (24.6, 32.8, -11.0, -60, 1.7),
                                (6.0, 24.8, -2.6, -90, 1.0), (16.0, 24.8, -3.4, -70, 1.1),
                                (-14.0, -17.9, -1.2, -90, 1.0), (-6.0, -17.9, -1.3, -80, 1.0), (5.2, -17.9, -1.2, -100, 1.1), (16.8, -4.0, -1.3, 0, 1.0), (16.8, 6.0, -1.3, 0, 1.1),
                                (-16.8, 7.0, -1.3, 180, 1.1), (-52.0, -10.3, -1.1, 180, 1.0), (52.0, -10.3, -1.1, 0, 1.0), (51.6, -19.6, -1.1, -30, 0.9)):
        a.put(A + "Fern", x, y, z, turn=turn, scale=size, solid=False)
    # clouds: around the horizon, a sea of them below, mist where the waterfalls end
    for x, y, z, turn, size in ((-70, 28, -25, 20, 2.5), (-64, -34, -26, 80, 2.4), (-8, -4, -27, 30, 2.4), (66, 12, -26, 70, 2.5), (30, -78, -25, 10, 2.6), (-30, -76, -26, -20, 2.5), (76, -44, -26, 30, 2.3),
                                (-24, 24, -26, 10, 1.7), (2, 22, -27, 0, 1.6), (27, 22, -26, -15, 1.7), (38, 44, -26, 80, 1.7), (-38, 46, -26, 95, 1.7)):
        a.put(A + "Cloud", x, y, z, turn=turn, scale=size, solid=False)
    white_, warm, pinkish, aqua = (0.94, 0.97, 1.0), (1.0, 0.94, 0.84), (1.0, 0.86, 0.92), (0.82, 0.96, 1.0)
    for x, y, z, color, r in ((-13, 2, 12, warm, 42), (13, -6, 12, warm, 42), (0, -18, 12, white_, 42), (11, 18, 13, aqua, 38), (-9, 21, 13, white_, 38),
                              (-16, 44, 14, white_, 45), (14, 44, 14, white_, 45), (-25, -12, 10, aqua, 38), (28, -12, 10, aqua, 38),
                              (-45, -14, 10, pinkish, 40), (45, -14, 10, pinkish, 40), (-34, -42, 11, white_, 42), (0, -42, 11, white_, 42),
                              (34, -42, 11, white_, 42), (-10, -32, 32, white_, 45), (22, -26, 40, white_, 45), (0, 14, -10, white_, 45), (0, -54, -8, white_, 45)):
        a.light(x, y, z, color, 10, r)
    for x, y in ((-12.2, 8), (-12.2, 3), (-12.2, -2), (12.2, 8), (12.2, 3), (12.2, -2)):
        a.spawn(x, y, -90, 0.0)
    for i in range(8):
        a.spawn(-17.5 + 5 * i, 42, -90, MZ)
    for x, y, z in ((-13, -14, 0.0), (4, -15.5, 0.0), (11, 28, MZ), (-18, 37.5, MZ), (19, 47, MZ), (-45, -14, 0.0), (45, -14, 0.0),
                    (-38, -42, AZ), (-15, -40, AZ), (32, -42, AZ)):
        a.goal(x, y, z)
    return a


for make in (ground, rail_panel, fence_panel, bed, tree, palm, fern, house, mailbox, mountain, bird, wing, airship, propeller, lift, ferry, rocker, horn, anemometer, big_bunch, small_bunch, loose,
             loose_blue, cloud_shape, kite, vane):
    make()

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
    kit.decor(A + "BunchBig", type="swing", position=kit.world(*warp(chimney_at(CHIMNEY_TOP - 0.05))), heading=0, angle=2.5, period=11.0, phase=0.0),
    kit.decor(A + "Bunch", type="lift", position=kit.world(LIFT[0], LIFT[1], KNOT_UP), **lift_motion),
    kit.decor(A + "Bunch", type="slide", position=kit.world(FERRY[0], FERRY[1], KNOT_UP), **ferry_motion),
    kit.decor(A + "Bunch", type="swing", position=kit.world(ROCK[0], ROCK[1], 0.0), offset=[0, ROCK_KNOT, KNOT_UP], **rock_motion),
]
for box, phase in ((WEST, 0.0), (EAST, 4.0)):
    parts.append(kit.decor(A + "Bunch", type="swing", position=kit.world((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, KNOT_UP), heading=90, angle=4.0, period=9.0, phase=phase))
for name, (x, y, z), phase in (("Loose", (-29, 20, -8), 0.0), ("LooseTwo", (32, 24, -6), 7.0), ("Loose", (-6, -28, -10), 13.0), ("LooseTwo", (30, -30, -9), 3.0)):
    parts.append(kit.decor(A + name, type="lift", position=kit.world(x, y, z), travel=20, wait=0.5, move=10, phase=phase))
for (x, y, z), heading, phase in (((-48, 22, -14), 0, 0.0), ((70, 10, -14), 180, 9.0), ((-20, -30, -18), 0, 17.0)):  # below the islands
    parts.append(kit.decor(A + "Cloud", type="slide", position=kit.world(x, y, z), heading=heading, travel=20, wait=3, move=20, phase=phase))
for side, heading in ((1, 270), (-1, 90)):
    parts.append(kit.decor(A + "Wing", type="swing", position=kit.world(BIRD[0] + side * 0.95, BIRD[1] - 0.2, MZ + 3.7), heading=heading, angle=28, period=2.4, phase=0.0))
parts.append(kit.decor(A + "Kite", type="swing", position=kit.world(-36, 60, 22), heading=0, angle=12, period=5.0, phase=0.0))
parts.append(kit.decor(A + "Vane", type="turntable", position=kit.world(*warp((TURRET[0], TURRET[1], 19.35))), startAngle=0, speedStart=0.3,
                       speedEnd=0.3, speedUpTime=60))
parts.append(kit.decor(A + "Propeller", type="roll", position=kit.world(61.5, (DECK[2] + DECK[3]) / 2, HULL_Z), heading=0, startAngle=0, speedStart=2.0,
                       speedEnd=2.0, speedUpTime=60))
k.save(arena(), parts, safezone=45, environment={"theme": "day", "clouds": 0.4})
