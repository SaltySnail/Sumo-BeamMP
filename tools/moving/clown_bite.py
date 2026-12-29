"""Makes the arena ClownBite: a funhouse at night on a giant clown, who bites.

Run from the repo root: blender -b --factory-startup --python tools/moving/clown_bite.py
Seen from above, +y is up, the clown looks down (south). All floors are at 0, the tongue lies 0.35 m higher:

        Q ====== BACKSTAGE ====== o        Q, o     landings, all bridges (=, |) are fixed
        |             ||          |        TEETH    wind-up teeth over the bridge, they bite all the time
      TEETH       .-------.       |        HEAD     its upper half is one part: it tips back, laughs and bites.
        |       /   HEAD    \\     |                 The way through is the tongue, the mouth and a hole in the neck
      WEST DRUM|   (mouth)   |MIRROR EAST  the RUFF around the head is a road, WEST and EAST lie on the clown's hands
        |       \\  tongue  /      |        DRUM     rolls, MIRROR tilts
        |         ' - U - '       |
        o ======= SPIRAL ======= BOX       BOX      a glove jumps out of it, over the landing
"""
import random
import sys
from math import atan2, cos, degrees, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks as L  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector, around  # noqa: E402
from looks import X, Y, rbox  # noqa: E402

k = kit.Kit("ClownBite")
MID = 10.0  # y of the middle of the head
RX, RY = 14.6, 14.5  # m, half its width and depth where it is widest
CROWN = 32.0  # m, top of the head
RING = 25.0  # m, outside of the ruff
HINGE = (0, 22.9, 6.5)
ROAD, LANE = 0.35, 6.4  # m high and half the width of the way through the mouth
OPEN = 14.0  # degrees
FRONT = 28.0  # degrees from the front to where the cheeks begin
CORNER = 63.0  # degrees from the front to the corners of the mouth
HAND, TRAY = (46.0, 4.0), 10.5
PLAZA, PLAZA_AT = (38.0, 26.0), -42.5
SOUTH, NORTH = (36.0, -31.0), (45.0, 38.0)  # the landings, on both sides
SOUTH_R, NORTH_R = 7.5, 6.5
STAGE, STAGE_AT = (30.0, 14.5), 49.5
GAP = 0.35
LIP = 0.005  # m a piece that overlaps another lies above it: no wheel feels it
SEEN = 0.028  # m that it looks higher than what is below it, so it does not flicker
DOCK_IN, DOCK_OUT = 26.2, 35.3  # x where the drum and the mirror floor begin and end

# ---------------------------------------------------------------- pictures


def shrink(picture, times=2):
    n = picture.shape[0] // times
    return picture.reshape(n, times, n, times, *picture.shape[2:]).mean((1, 3))


def soft(v, edge):
    """0 where v < 0, 1 where v > edge"""
    return np.clip(v / edge, 0, 1)


FACE_A, FACE_Z = 100.0, (-2.0, 33.0)  # the picture goes from -100 to 100 degrees, and from -2 to 33 m


def lip_up(a):
    """Height of the upper lip at a degrees from the front, when the mouth is closed. It smiles"""
    t = min(1.0, abs(a) / CORNER)
    return 4.2 + 2.9 * t ** 2.2 + max(0, abs(a) - CORNER) * 0.003


def lip_low(a):
    t = min(1.0, max(0.0, (abs(a) - 20) / (CORNER - 20)))
    return 0.0 + 6.7 * t ** 1.35


def face_picture():
    n = 1024
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n
    a, z = (x * 2 - 1) * FACE_A, FACE_Z[1] - y * (FACE_Z[1] - FACE_Z[0])
    side = np.abs(a)
    m = radians(1) * 14.5  # m per degree
    big = lambda p: np.kron(p, np.ones((2, 2)))  # noqa: E731
    grime, fine = big(L.cloud(3)), big(L.noise(40))
    rgb = (np.array((0.93, 0.89, 0.81))[None, None] * (0.86 + 0.16 * grime + 0.05 * fine)[..., None])

    def paint(color, mask):
        nonlocal rgb
        mask = np.clip(mask, 0, 1)[..., None]
        rgb = rgb * (1 - mask) + np.asarray(color) * mask
    wob = (big(L.noise(9)) - 0.5) * 0.5
    # old paint: cracks and dirt that runs down
    web = np.minimum(np.abs(big(L.noise(11)) - 0.5), np.abs(big(L.noise(17)) - 0.5))
    paint((0.38, 0.3, 0.3), soft(0.014 - web, 0.014) * soft(grime - 0.47, 0.1) * 0.6)
    # around the eyes: dark sockets, a diamond in violet and turquoise
    ex, ez = (side - 23) * m, z - 18.6
    far = np.hypot(ex / 5.4, ez / 6.0)
    paint((0.2, 0.12, 0.24), soft(1.12 - far, 0.65) * 0.7)
    diamond = np.abs(ex + wob * 0.4) / 3.9 + np.abs(ez - 0.4) / 8.4
    paint((0.07, 0.02, 0.1), soft(1.09 - diamond, 0.02))
    paint((0.36, 0.05, 0.55), soft(1.0 - diamond, 0.02) * (0.8 + 0.4 * grime))
    paint((0.03, 0.5, 0.5), soft(0.8 - diamond, 0.02) * (z < 18.6) * 0.95)
    # cheeks
    cheek = np.hypot((side - 50) * m, (z - 12.2))
    paint((0.85, 0.07, 0.12), soft(2.9 - cheek + wob, 0.5) * (0.75 + 0.35 * grime))
    paint((0.98, 0.42, 0.45), soft(1.9 - np.hypot((side - 48) * m, z - 12.7), 1.8) * 0.5)
    # the painted grin: around the lips, and up to a point beside the cheeks
    t = np.clip(side / CORNER, 0, 1)
    up = 4.2 + 2.9 * t ** 2.2
    low = 6.7 * np.clip((side - 20) / (CORNER - 20), 0, 1) ** 1.35
    band = 1.6 + 0.45 * np.cos(radians(1) * np.minimum(side, 36) * 5)
    grin = np.where(side < CORNER, np.minimum(up + band - z, z - low + 1.35), -1)
    s = np.clip((side - CORNER) / 14, 0, 1)
    middle = 7.0 + 4.6 * s ** 1.6
    curl = np.where((side >= CORNER) & (side < 78), np.minimum(1.25 * (1 - s) ** 0.8 - (z - middle), 1.45 * (1 - s) ** 0.8 + z - middle), -1)
    grin = np.maximum(grin, curl)
    paint((0.16, 0.0, 0.02), soft(grin + 0.22 + wob * 0.2, 0.06))
    paint((0.72, 0.02, 0.04), soft(grin + wob * 0.2, 0.06))
    # wrinkles: forehead, beside the nose
    for h in (24.6, 26.0, 27.3):
        wave = z - (h + 0.7 * np.cos(np.radians(a) * 5.2) - 0.0012 * a * a)
        paint((0.42, 0.33, 0.36), soft(0.13 - np.abs(wave), 0.1) * soft(31 - side, 9) * 0.75)
    fold = (side - 21) * m - 2.8 * np.sin(np.clip((14.5 - z) / 8, 0, 1) * 2.2)
    paint((0.42, 0.33, 0.36), soft(0.16 - np.abs(fold), 0.14) * soft(z - 7.2, 1.5) * soft(14.2 - z, 1.5) * 0.8)
    # a tear below one eye
    tear = np.where(z < 9.0, 0.78 - np.hypot((a + 25.5) * m, z - 9.0), 0.78 * np.clip(1 - (z - 9.0) / 2.3, 0, 1) ** 1.3 - np.abs((a + 25.5) * m))
    paint((0.05, 0.02, 0.07), soft(tear + 0.13, 0.05))
    paint((0.05, 0.55, 0.6), soft(tear, 0.05))
    return np.round(rgb * 48) / 48  # fewer colors: a smaller file


FACE = k.texture("face", face_picture())

x, y = X * 2 - 1, Y * 2 - 1
r, a = np.hypot(x, y), np.arctan2(y, x)
wear = L.cloud(4)
swirl = np.sin(3 * a + 13 * r ** 0.75 * pi / 1.5)
rgb = L.mix(L.tint(0.8 + 0.3 * wear, (0.9, 0.84, 0.7)), L.tint(0.8 + 0.4 * wear, (0.27, 0.05, 0.38)), soft(swirl + 0.03, 0.06))
rgb = L.mix(rgb, (0.93, 0.45, 0.08), soft(0.13 - r, 0.01))
rgb = L.mix(rgb, L.tint(0.7 + 0.4 * wear, (0.03, 0.42, 0.42)), soft(r - 0.955, 0.01))
rgb = L.mix(rgb, (0.2, 0.17, 0.17), np.clip(L.cloud(7) * 3.2 - 1.9, 0, 1) * 0.55)
SPIRAL = k.texture("spiral", np.round(rgb * 60) / 60)
rgb, height = L.planks((0.75, 0.72, 0.74), count=6, worn=0.3)
PLANK, PLANK_NM = k.texture("plank", shrink(rgb)), k.normal("plank", shrink(height), 2.5)
# the costume: diamonds
u, v_ = (X + Y) * 2, (X - Y) * 2
pick = (np.floor(u) + np.floor(v_)).astype(int) % 2
line = np.minimum(L.groove(u, 1, 0.05), L.groove(v_, 1, 0.05))
rgb = np.asarray([(0.33, 0.05, 0.5), (0.95, 0.42, 0.05)])[pick] * (0.75 + 0.35 * L.cloud(5))[..., None]
HARLEQUIN = k.texture("harlequin", shrink(L.mix(L.tint(1, (0.95, 0.85, 0.5)), rgb, soft(line - 0.3, 0.3))))
# hair: curls
dice = np.random.default_rng(3)
far, turned = np.full((L.S, L.S), 9.0), np.zeros((L.S, L.S))
for i in range(6):
    for j in range(6):
        px, py, way = (i + 0.5 + dice.uniform(-0.3, 0.3)) / 6, (j + 0.5 + dice.uniform(-0.3, 0.3)) / 6, dice.choice((-1, 1))
        dx, dy = (X - px + 0.5) % 1 - 0.5, (Y - py + 0.5) % 1 - 0.5
        d = np.hypot(dx, dy)
        turned = np.where(d < far, d * 6 * 15 + way * np.arctan2(dy, dx), turned)
        far = np.minimum(far, d)
curl = (0.5 + 0.5 * np.sin(turned)) * np.clip(1.5 - far * 6 * 1.35, 0.15, 1)
CURLS, CURLS_NM = k.texture("curls", shrink(L.tint(0.32 + 0.68 * curl, (0.98, 1, 0.9)))), k.normal("curls", shrink(curl, 4), 3)
# tongue and gums: bumps
bumps = np.clip(L.noise(46) * 1.7 - 0.6, 0, 1) * 0.6 + L.noise(90) * 0.25 + L.cloud(3) * 0.4
FLESH, FLESH_NM = k.texture("flesh", shrink(L.tint(0.62 + 0.42 * bumps, (1.0, 0.92, 0.95)))), k.normal("flesh", shrink(bumps, 4), 1.6)
rgb, height = L.tiles(((0.38, 0.72, 0.24), (0.42, 0.18, 0.6)), count=4, joint=0.02, joint_color=(0.05, 0.04, 0.06))
TILES = k.texture("tiles", shrink(L.mix(rgb, (0.6, 0.62, 0.5), np.clip(L.cloud(5) * 3 - 1.9, 0, 1) * 0.5)))
# what one sees in the mirrors: oneself, almost
x, y = X * 2 - 1, 1 - Y * 2 + 0.12 * np.sin(X * 7)
rgb = L.mix(L.tint(0.75 + 0.3 * L.cloud(3), (0.3, 0.55, 0.68)), (0.35, 0.16, 0.55), np.clip(0.55 - 0.5 * y, 0, 1))
rgb = L.mix(rgb, (0.75, 0.92, 0.95), soft(0.16 - np.abs(x * 0.6 + y * 0.8 - 0.75), 0.05) * 0.5 + soft(0.05 - np.abs(x * 0.6 + y * 0.8 - 0.42), 0.03) * 0.5)
rgb = L.mix(rgb, (0.92, 0.9, 0.85), soft(1 - np.hypot(x / 0.62, (y + 0.05) / 0.66), 0.35) * 0.55)
for side in (-1, 1):
    far = np.hypot((x - 0.26 * side) / 0.14, (y - 0.16) / 0.2)
    rgb = L.mix(L.mix(rgb, (0.05, 0.02, 0.1), soft(1 - far, 0.25) * 0.9), (0.6, 1.0, 0.1), soft(0.35 - far, 0.1))
rgb = L.mix(rgb, (0.75, 0.05, 0.1), soft(0.12 - np.hypot(x, y + 0.08), 0.03) * 0.8)
grin = np.minimum(y + 0.52 - 0.9 * x * x, 0.62 * (0.5 - np.abs(x)) + -0.0 - (y + 0.52 - 0.9 * x * x) + 0.02)
rgb = L.mix(rgb, (0.08, 0.0, 0.05), soft(grin, 0.02) * 0.9)
rgb = L.mix(rgb, (0.95, 0.9, 0.7), soft(grin - 0.03, 0.02) * soft(np.abs((x * 9) % 1 - 0.5) - 0.08, 0.05) * 0.9)
GHOST = k.texture("ghost", np.round(shrink(rgb) * 60) / 60)
# cloth of the ruff: folds that run outwards (v), one picture is two folds wide
fold = 0.5 + 0.5 * np.cos(X * 4 * pi)
CLOTH = k.texture("cloth", shrink(L.tint(0.6 + 0.36 * fold ** 0.6 + 0.12 * L.cloud(4), (1, 0.98, 0.96))))
CLOTH_NM = k.normal("cloth", shrink(fold * 0.7 + 0.06 * L.noise(120)), 3)

# ---------------------------------------------------------------- materials

face = k.material("face", texture=FACE, rough=0.38)
back = k.material("back", (0.72, 0.65, 0.53), rough=0.38)
white = k.material("white", (0.88, 0.84, 0.76), rough=0.45)
glove_white = k.material("glove_white", (0.93, 0.9, 0.88), normal=CLOTH_NM, rough=0.8, glow=(0.03, 0.03, 0.045))
lip = k.material("lip", (0.72, 0.012, 0.025), rough=0.16, glow=(0.05, 0, 0))
nose = k.material("nose", (1.0, 0.02, 0.02), rough=0.12, glow=(0.75, 0.02, 0.015))
tongue_m = k.material("tongue", (0.92, 0.16, 0.24), texture=FLESH, normal=FLESH_NM, rough=0.4, ground="ASPHALT")
tongue_dark = k.material("tongue_dark", (0.5, 0.04, 0.1), texture=FLESH, normal=FLESH_NM, rough=0.4)
gum = k.material("gum", (0.8, 0.12, 0.2), texture=FLESH, normal=FLESH_NM, rough=0.3)
gum_dark = k.material("gum_dark", (0.32, 0.02, 0.05), texture=FLESH, normal=FLESH_NM, rough=0.4, glow=(0.03, 0, 0))
tooth = k.material("tooth", (0.95, 0.88, 0.62), rough=0.18, glow=(0.09, 0.08, 0.045))
tooth_old = k.material("tooth_old", (0.75, 0.6, 0.28), rough=0.25, glow=(0.05, 0.035, 0.01))
gold = k.material("gold", (1.0, 0.58, 0.1), rough=0.25, metal=0.8, glow=(0.16, 0.08, 0.005))
eyeball = k.material("eyeball", (1.0, 0.93, 0.62), rough=0.1, glow=(0.42, 0.36, 0.14))
iris = k.material("iris", (0.6, 1.0, 0.05), rough=0.1, glow=(0.5, 1.0, 0.03))
iris_dark = k.material("iris_dark", (0.8, 0.25, 0.0), rough=0.1, glow=(0.9, 0.2, 0.0))
black = k.material("black", (0.012, 0.008, 0.018), rough=0.35)
hair = k.material("hair", (0.12, 0.85, 0.08), texture=CURLS, normal=CURLS_NM, rough=0.75, glow=(0.0, 0.05, 0.0))
hair_light = k.material("hair_light", (0.42, 1.0, 0.12), texture=CURLS, normal=CURLS_NM, rough=0.75, glow=(0.01, 0.07, 0.0))
felt = k.material("felt", (0.21, 0.03, 0.34), normal=CLOTH_NM, rough=0.85, glow=(0.015, 0, 0.03))
violet = k.material("violet", (0.3, 0.05, 0.5), rough=0.5, glow=(0.03, 0.0, 0.06))
orange = k.material("orange", (1.0, 0.36, 0.03), rough=0.45, glow=(0.16, 0.05, 0))
teal = k.material("teal", (0.02, 0.45, 0.45), rough=0.45, glow=(0, 0.05, 0.05))
cream = k.material("cream", (0.92, 0.84, 0.66), rough=0.6, glow=(0.04, 0.035, 0.03))
red = k.material("red", (0.8, 0.02, 0.03), rough=0.35, glow=(0.1, 0, 0))
trim = k.material("trim", (1.0, 0.55, 0.08), rough=0.4, glow=(0.85, 0.32, 0.02))
ruff_a = k.material("ruff_a", (0.95, 0.9, 0.8), texture=CLOTH, normal=CLOTH_NM, rough=0.85)
ruff_b = k.material("ruff_b", (0.42, 0.1, 0.62), texture=CLOTH, normal=CLOTH_NM, rough=0.85)
ruff_c = k.material("ruff_c", (0.03, 0.55, 0.52), texture=CLOTH, normal=CLOTH_NM, rough=0.85)
harlequin = k.material("harlequin", texture=HARLEQUIN, rough=0.8)
harlequin_dark = k.material("harlequin_dark", (0.3, 0.28, 0.42), texture=HARLEQUIN, rough=0.9)
spiral = k.material("spiral", texture=SPIRAL, rough=0.45)
tiles = k.material("tiles", texture=TILES, rough=0.3)
wood = k.material("wood", (0.95, 0.72, 0.5), texture=PLANK, normal=PLANK_NM, rough=0.7)
wood_violet = k.material("wood_violet", (0.8, 0.36, 1.0), texture=PLANK, normal=PLANK_NM, rough=0.65)
wood_green = k.material("wood_green", (0.5, 1.0, 0.34), texture=PLANK, normal=PLANK_NM, rough=0.65)
wood_dark = k.material("wood_dark", (0.24, 0.15, 0.22), texture=PLANK, normal=PLANK_NM, rough=0.8)
mirror = k.material("mirror", (0.4, 0.88, 0.95), rough=0.05, metal=0.9, glow=(0.03, 0.14, 0.17))
ghost = k.material("ghost", texture=GHOST, rough=0.06, metal=0.35, glow=(0.22, 0.24, 0.26), glowmap=GHOST)
mirror_violet = k.material("mirror_violet", (0.45, 0.2, 0.75), rough=0.08, metal=0.9, glow=(0.09, 0.02, 0.17))
chewed = k.material("chewed", (1.0, 0.3, 0.52), normal=FLESH_NM, rough=0.2, glow=(0.08, 0.012, 0.035))
steel = k.material("steel", (0.55, 0.56, 0.62), rough=0.3, metal=0.8)
bulb = k.material("bulb", (1, 0.8, 0.4), glow=(1.0, 0.62, 0.2))
bulb_red = k.material("bulb_red", (1, 0.15, 0.1), glow=(1.0, 0.08, 0.04))
bulb_green = k.material("bulb_green", (0.4, 1, 0.2), glow=(0.25, 1.0, 0.08))


def lean(m):
    """Makes the files smaller: whole centimeters, no places in a picture for materials without one, and round ones where it doesn't show"""
    for q in m.bm.verts:
        q.co = [round(x, 2) for x in q.co]
    layer = m.bm.loops.layers.uv.active
    for f in m.bm.faces:
        name = m.materials[f.material_index]
        stage = k.materials[name]["Stages"][0]
        plain = not ("baseColorMap" in stage or "normalMap" in stage)
        if plain or name not in (face, ghost, spiral):
            for q in f.loops:
                q[layer].uv = (0, 0) if plain else (round(q[layer].uv.x, 2), round(q[layer].uv.y, 2))


def prop(model, title, v, c, **kw):
    lean(v)
    k.prop(model, title, v, c, **kw)


def static(name, v, c=None):
    lean(v)
    k.static("ClownBite_" + name, v, c, sharp=50 if name.startswith("Tray") else 38)


# ---------------------------------------------------------------- shapes

def around_head(a, f=1.0):
    """x and y at a degrees from the front, 90 is the clown's left (+x). f: part of the way from the middle to the skin"""
    return RX * f * sin(radians(a)), MID - RY * f * cos(radians(a))


def width(z):
    """How wide the head is at height z, 1 at its widest"""
    if z > 10:
        return max(0.0, 1 - ((z - 10) / (CROWN - 10)) ** 2.5) ** (1 / 2.1)
    return 1 - 0.0011 * (10 - z) ** 2


def bump(a, z, at, height, wide, high):
    d = ((abs(a) - at) / wide) ** 2 + ((z - height) / high) ** 2
    return np.exp(-d)


def skin(a, z, more=0.0):
    """The face: a point on the head at a degrees from the front and height z"""
    f = width(z)
    out = 1.9 * bump(a, z, 50, 12.0, 15, 4.2) - 1.5 * bump(a, z, 23, 18.6, 12, 4.4) + 1.0 * bump(a, z, 24, 24.5, 17, 2.0)
    out += 1.1 * bump(a, z, 0, 7.5, 26, 2.8) + 0.5 * bump(a, z, 0, 16, 7, 5)
    q = f + (out + more) / 14.5
    return Vector((*around_head(a, q), z))


def face_uv(p):
    a = degrees(atan2(p[0] / RX, (MID - p[1]) / RY))
    return min(0.995, max(0.005, a / FACE_A / 2 + 0.5)), (p[2] - FACE_Z[0]) / (FACE_Z[1] - FACE_Z[0])


def shell(m, rings, mats, matrix=None, uvs=None, uv=3.0):
    """A closed shape of rings, mats: one per band between them, the first and last also close it. uvs: material -> function of a point"""
    n = len(rings[0])
    faces, names = [], []
    for q in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((q * n + i, q * n + j, (q + 1) * n + j, (q + 1) * n + i))
            names.append(mats[q] if isinstance(mats[q], str) else mats[q][i % len(mats[q])])
    faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
    names += [names[0], names[-1]]
    points = [Vector(p) for ring in rings for p in ring]
    given = [[(uvs[name] if uvs and name in uvs else lambda p: (p[0] / uv, p[1] / uv))(points[i]) for i in f] for f, name in zip(faces, names)]
    m.add(points, faces, names, uvs=given, matrix=matrix)


def fang(m, a, top, low, wide, mat, f=0.92, matrix=None, thick=0.95, n=1.0):
    """A tooth that hangs (or stands) at a degrees from the front of the head"""
    at = T((*around_head(a, f), 0)) @ R(radians(a), 4, "Z")
    s, long = wide / 2, top - low
    rings = []
    for t, w, d in ((0, 0.86, 0.9), (0.35, 1.0, 1.0), (0.75, 1.0, 0.92), (0.93, 0.9, 0.7), (1.0, 0.6, 0.35)):
        rings.append([(s * w * cos(q) * (abs(cos(q)) ** -0.35 if abs(cos(q)) > 0.01 else 1), thick / 2 * d * sin(q) * (abs(sin(q)) ** -0.35 if abs(sin(q)) > 0.01 else 1), top - long * t) for q in (2 * pi * (i + 0.5) / 8 for i in range(8))])
    m.loft(rings, mat, matrix=(matrix or M()) @ at)


def stand(m, x, y, z=0.0, turn=0.0, scale=1.0):
    return T((x, y, z)) @ R(radians(turn), 4, "Z") @ M.Scale(scale, 4)


def bulbs(m, points, radius=0.2, mats=(bulb,)):
    for i, p in enumerate(points):  # 26 triangles
        m.lathe([(radius * 0.4, -radius), (radius, 0), (radius * 0.4, radius)], mats[i % len(mats)], n=5, matrix=T(p))


def spline(points, count):
    """count points on a smooth line through these"""
    p = [Vector(q) for q in points]
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out = []
    for i in range(count):
        s = i / (count - 1) * (len(p) - 3)
        a = min(int(s), len(p) - 4)
        t, q = s - a, p[a:a + 4]
        out.append(0.5 * (2 * q[1] + (q[2] - q[0]) * t + (2 * q[0] - 5 * q[1] + 4 * q[2] - q[3]) * t * t + (3 * q[1] - q[0] - 3 * q[2] + q[3]) * t ** 3))
    return out


# ---------------------------------------------------------------- the head

LIFT = T((-HINGE[0], -HINGE[1], -HINGE[2]))  # from the arena to the model of the part


def upper_teeth():
    """angle, bottom: the road is below the ones in the middle, the lower lip below the others"""
    n = 13
    for i in range(n):
        a = (i - (n - 1) / 2) * 8.6
        yield i, a, max(ROAD + GAP + 0.03, lip_low(abs(a) + 3.5) + 0.42)


def head():
    v, c = Mesh(), Mesh()
    n = 72
    angles = [360 * i / n - 180 for i in range(n)]
    rows = [0, 0.018, 0.05, 0.09, 0.13, 0.17, 0.21, 0.25, 0.29, 0.34, 0.39, 0.44, 0.49, 0.54, 0.6, 0.67, 0.74, 0.8, 0.86, 0.91, 0.95, 0.98, 0.995]

    def ring(t):
        out = []
        for a in angles:
            low = lip_up(a)
            z = low + (CROWN - low) * t
            out.append(skin(a, z))
        return out
    inside = [[(*around_head(a, f), z + (lip_up(a) - 4.2) * w) for a in angles] for f, z, w in ((0.05, 7.6, 0), (0.45, 7.2, 0), (0.7, 6.1, 0.25), (0.86, 5.3, 0.6), (0.9, 4.75, 1.0))]
    shell(v, inside + [ring(t) for t in rows], [gum_dark, gum_dark, gum, gum, lip] + [[face if abs(a + 2.5) < 95 else back for a in angles]] * (len(rows) - 1), matrix=LIFT, uvs={face: face_uv})
    for q in range(5):  # folds of the palate
        w = 5.2 - 0.25 * q
        v.tube([(-w, 1.5 + 3 * q + 1.6, 6.15), (-w * 0.5, 1.2 + 3 * q, 6.9), (0, 1.5 + 3 * q + 0.5, 7.1), (w * 0.5, 1.2 + 3 * q, 6.9), (w, 1.5 + 3 * q + 1.6, 6.15)], [0.15, 0.42, 0.3, 0.42, 0.15], gum, n=6, matrix=LIFT)
    v.lathe([(0.25, 7.6), (0.35, 6.4), (0.8, 5.6), (0.55, 5.05), (0.1, 4.95)][::-1], lip, n=10, matrix=LIFT @ T((0, 17.5, 0)))  # uvula
    # lips
    spots = [CORNER * (i / 12) for i in range(-12, 13)]
    v.tube([skin(a, lip_up(a) + 0.45, 0.15) for a in spots], [0.35] + [0.95 - 0.25 * abs(i) / 11 for i in range(-11, 12)] + [0.35], lip, n=9, matrix=LIFT)
    # teeth in their gums
    for i, a, low in upper_teeth():
        top = lip_up(a) + 0.5
        mat = gold if i == 9 else tooth_old if i in (2, 7) else tooth
        fang(v, a, top, low + (0.45 if i == 4 else 0), 2.02 if abs(i - 6) < 4 else 1.85, mat, matrix=LIFT)
        v.ball((*around_head(a, 0.915), top - 0.15), 0.95, gum, n=6, scale=(1.05, 0.75, 0.62), matrix=LIFT)
    # eyes
    for s in (-1, 1):
        e = skin(23 * s, 18.4, -0.9)
        look = Vector((-0.10 * s + 0.24 * s, -1, -0.34)).normalized()
        turn = LIFT @ T(e) @ look.to_track_quat("Z", "Y").to_matrix().to_4x4()
        r = 3.05
        v.ball(e, r, eyeball, n=16, matrix=LIFT)

        def cap(angle, more, mat, n=20):  # a round patch on the eye
            v.lathe([((r + more) * sin(q), (r + more) * cos(q)) for q in (radians(angle), radians(angle * 0.66), radians(angle * 0.33), 0.004)], mat, n=n, matrix=turn)
        cap(34, 0.03, black)
        cap(31, 0.06, iris_dark)
        cap(27, 0.09, iris)
        v.ball((0, 0, r + 0.04), 0.62, black, n=12, scale=(0.62, 1.55, 0.18), matrix=turn)
        v.ball((-0.75, 0.85, r - 0.12), 0.3, cream, n=8, matrix=turn)
        # heavy lids, lower towards the nose
        lid = LIFT @ T(e) @ R(radians(-24 * s), 4, "Y")
        rings = []
        for q in range(7):  # from behind over the top to the front
            b = radians(-35 + 90 * q / 6 + 10)
            rings.append([(1.10 * r * cos(w), -1.10 * r * sin(w) * sin(b), 1.10 * r * sin(w) * cos(b)) for w in (pi * i / 12 for i in range(13))])
        inner = [[(x * 0.9, y * 0.9, z * 0.9) for x, y, z in ring] for ring in rings]
        verts = [p for ring in rings + inner for p in ring]
        faces, w, h = [], 13, 7
        at = lambda q, i, deep=0: deep * w * h + q * w + i  # noqa: E731
        for q in range(h - 1):
            for i in range(w - 1):
                faces += [(at(q, i), at(q + 1, i), at(q + 1, i + 1), at(q, i + 1)), (at(q, i, 1), at(q, i + 1, 1), at(q + 1, i + 1, 1), at(q + 1, i, 1))]
        for i in range(w - 1):
            faces += [(at(0, i), at(0, i + 1), at(0, i + 1, 1), at(0, i, 1)), (at(h - 1, i + 1), at(h - 1, i), at(h - 1, i, 1), at(h - 1, i + 1, 1))]
        for q in range(h - 1):
            faces += [(at(q + 1, 0), at(q, 0), at(q, 0, 1), at(q + 1, 0, 1)), (at(q, w - 1), at(q + 1, w - 1), at(q + 1, w - 1, 1), at(q, w - 1, 1))]
        v.add(verts, faces, violet, matrix=lid)
        front = rings[-1]
        v.tube([Vector(p) * 0.985 for p in front[1:-1]], 0.2, black, n=6, matrix=lid)
        for i in (3, 5, 7, 9):  # lashes
            p = Vector(front[i])
            v.tube([p * 0.98, p * 1.13 + Vector((0, -0.5, 0.35)), p * 1.2 + Vector((0, -0.7, 0.95))], [0.17, 0.12, 0.03], black, n=4, matrix=lid)
        # brows
        line = [(8, 22.4), (15, 23.2), (23, 25.2), (31, 26.4), (39, 25.9), (45, 24.4)]
        v.tube([skin(a * s, z, 0.35) for a, z in line], [0.5, 0.95, 1.15, 1.0, 0.7, 0.15], black, n=8, matrix=LIFT)
    v.ball(skin(0, 12.4, 1.5), 3.0, nose, n=18, matrix=LIFT)
    for s in (-1, 1):  # ears
        v.ball(skin(83 * s, 14.0, 0.7), 2.3, white, n=14, scale=(0.75, 0.5, 1.15), matrix=LIFT)
        v.ball(skin(80 * s, 14.0, 1.1), 1.5, gum, n=10, scale=(0.7, 0.5, 1.15), matrix=LIFT)
    dice = random.Random(5)
    for s in (-1, 1):  # hair: two wild tufts that stick out
        for i in range(25):
            a = dice.uniform(92, 152)
            z = 10.5 + 15.5 * ((i * 0.618) % 1)
            up = (z - 10.5) / 15.5
            out = dice.uniform(0.2, 2.6) + 2.6 * sin(pi * (0.2 + 0.7 * up))
            if a > 135:
                out *= 0.5
            p = skin(a * s, z, out)
            size = dice.uniform(1.6, 2.9) * (1 - 0.25 * abs(up - 0.5))
            seed = dice.uniform(0, 6)
            v.lathe([(0.05, -1), (0.62, -0.78), (0.98, -0.2), (0.9, 0.42), (0.5, 0.86), (0.04, 1)], hair_light if i % 3 == 0 else hair, n=9, uv=2.6,
                    wave=lambda b, q, r, h: (r * (1 + 0.16 * sin(3 * q + 2.4 * h + seed)), h), matrix=LIFT @ T(p) @ R(dice.uniform(-1, 1), 4, "X") @ R(dice.uniform(-1, 1), 4, "Y") @ M.Scale(size, 4))
    for i in range(9):  # a thin fringe at the back
        a = 152 + 7 * i
        v.ball(skin(a, 9.6 + (i % 2) * 1.3, 0.2), 1.45, hair if i % 2 else hair_light, n=7, matrix=LIFT)
    # hat
    hat = LIFT @ T((3.0, MID + 0.5, CROWN - 1.8)) @ R(radians(15), 4, "Y") @ R(radians(7), 4, "X")
    v.lathe([(8.0, 0.35), (8.3, 0.1), (8.2, -0.1), (4.5, -0.6)][::-1], felt, n=28, matrix=hat, wave=lambda b, q, r, h: (r, h + (0.55 * (r / 8) ** 4) * cos(2 * q)))
    v.lathe([(4.9, -0.3), (4.75, 1.0), (4.8, 4.0), (5.2, 6.6), (5.8, 8.4), (5.5, 8.75), (4.6, 8.5), (0.3, 8.1)], felt, n=28, matrix=hat)
    v.lathe([(5.0, 0.3), (4.98, 2.3)], orange, n=28, matrix=hat)
    for h in (0.3, 2.3):
        L.revolve(v, [(4.8, h - 0.14), (5.12, h - 0.14), (5.12, h + 0.14), (4.8, h + 0.14)], cream, n=28, matrix=hat)
    for i, a, p in around(7, 1.15):  # a flower with an eye in it
        v.ball((-1.2 + p[0], -5.5, 2.9 + p[1]), 0.72, cream, n=8, scale=(1, 0.4, 1), matrix=hat)
    v.ball((-1.2, -5.65, 2.9), 0.85, eyeball, n=12, scale=(1, 0.6, 1), matrix=hat)
    v.ball((-1.2, -6.12, 2.85), 0.36, black, n=8, scale=(1, 0.3, 1), matrix=hat)
    for x, z, t in ((2.6, 5.4, 12), (-3.0, 6.0, -20)):  # patches
        d = -(5.05 ** 2 - x * x) ** 0.5
        rbox(v, (0, 0, 0), (1.9, 0.25, 1.9), teal if x > 0 else harlequin, matrix=hat @ T((x, d - 0.02, z)) @ R(atan2(x, -d), 4, "Z") @ R(radians(t), 4, "Y"), r=0.05)
    # the key of a wind-up toy in the back of the head
    key = LIFT @ T((0, MID + RY - 0.6, 16.5))
    v.lathe([(1.7, -0.5), (1.9, 0.3), (1.2, 0.8)], gold, n=16, matrix=key @ R(radians(-90), 4, "X"))
    v.lathe([(0.5, 0), (0.5, 4.6)], gold, n=10, matrix=key @ R(radians(-90), 4, "X"))
    for s in (-1, 1):
        L.revolve(v, [(1.25, -0.32), (2.15, -0.32), (2.15, 0.32), (1.25, 0.32)], gold, n=18, matrix=key @ T((2.1 * s, 5.4, 0.35)) @ R(radians(90), 4, "X"))
    note = LIFT @ T((-3.4, MID + RY + 0.35, 21.6)) @ R(pi, 4, "Z") @ R(radians(9), 4, "Y") @ R(radians(-12), 4, "X")  # somebody stuck this on him
    rbox(v, (0, 0, 0), (5.4, 0.12, 3.6), cream, matrix=note, r=0.03)
    L.letters(v, "BITE", 1.15, 0.08, red, matrix=note @ T((0, -0.08, 0.75)))
    L.letters(v, "ME", 1.15, 0.08, red, matrix=note @ T((0, -0.08, -0.75)))
    for x in (-2.5, 2.5):
        rbox(v, (x, -0.05, 1.75), (1.3, 0.1, 0.45), orange, matrix=note, r=0.02)
    for s in (-1, 1):  # the hinge
        for x, r, w in ((9.4, 2.0, 0.5), (9.75, 1.3, 0.5), (10.05, 0.6, 0.5)):
            v.lathe([(r, -w / 2), (r, w / 2)], gold if r != 1.3 else steel, n=16, matrix=T((s * x, 0, 0.2)) @ R(radians(90), 4, "Y"))

    # solid: the teeth, the palate and a rough skull that carries the rest
    rings = []
    for q in range(11):
        a = -50 + 10 * q
        low = max(ROAD + GAP, lip_low(abs(a) + 1) + 0.45)
        (x0, y0), (x1, y1) = around_head(a, 0.87), around_head(a, 0.96)
        rings.append([(x0, y0, low), (x1, y1, low), (x1, y1, lip_up(a) + 1), (x0, y0, lip_up(a) + 1)])
    c.loft(rings, tooth, matrix=LIFT)
    c.loft([[(x, y, z) for x, z in ((-5.9, 5.0), (0, 5.0), (5.9, 5.0), (5.9, 7.2), (-5.9, 7.2))] for y in (-0.6, 4, 9, 14, 19)], gum, matrix=LIFT)
    c.loft([[(*around_head(360 * i / 9, f), z) for i in range(9)] for f, z in ((0.93, 7.8), (0.98, 13), (0.85, 22), (0.42, 30.5), (0.35, 38.5))], face, matrix=LIFT)
    prop("sumo_clown_head", "Giant clown head", v, c, ground="rubber", friction=0.6, reach=26, sharp=64)


def jaw():
    """The lower half of the head, the inside of the mouth, the ruff and the body"""
    v, c = Mesh(), Mesh()
    for s in (-1, 1):
        spots = [FRONT + (152 - FRONT) * i / 26 for i in range(27)]
        rings, solid = [], []
        for i, a in enumerate(spots):
            top = lip_low(a) if a < CORNER else 6.7
            foot = [skin(s * a, z) for z in (-1.5, top * 0.35, top * 0.75, top)]
            y = foot[3].y
            deep = min(top, lip_low(degrees(atan2(LANE / RX, (MID - y) / RY))) if a < 100 else 6.7)  # the wall gets lower to the inside
            ring = [Vector((s * LANE, y, -1.5))]
            wide = abs(foot[3].x) - LANE
            x, part = s * (LANE + max(0.05, wide - 1.4)), max(0.05, wide - 1.4) / max(0.05, wide)
            bulge = LANE + 0.02
            rings.append([ring[0], *foot, Vector((x, y, deep + (top - deep) * part + 0.08)), Vector((s * bulge, y, max(-1.3, deep))), Vector((s * bulge, y, max(-1.4, deep * 0.4 - 0.6)))])
            if i % 2 == 0:
                solid.append([ring[0], foot[0], foot[3], Vector((s * LANE, y, max(-1.3, deep)))])
        n = 8
        faces, mats, points = [], [], [p for ring in rings for p in ring]
        for q in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                faces.append((q * n + i, q * n + j, (q + 1) * n + j, (q + 1) * n + i))
                mats.append((gum, face, face, face, lip, gum, gum, gum)[i])
        faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
        mats += [lip, gold]
        v.add(points, faces, mats, uvs=[[face_uv(points[i]) if mat == face else (points[i][1] / 3, points[i][2] / 3) for i in f] for f, mat in zip(faces, mats)])
        c.loft(solid, face)
        for i in range(5):  # lower teeth
            a = 31 + 6.3 * i
            low = lip_low(a)
            at = T((*around_head(s * a, 0.83), low - 0.5)) @ R(radians(s * a), 4, "Z")
            v.loft([[(w * cos(q), d * sin(q), z) for q in (2 * pi * (j + 0.5) / 8 for j in range(8))] for z, w, d in ((0, 0.75, 0.55), (1.0, 0.8, 0.55), (1.6, 0.68, 0.4), (1.85, 0.35, 0.2))], tooth_old if i in (1, 4) else tooth, matrix=at)
        teeth = []  # solid together: a wall, not something to drive through
        for i in range(6):
            a = 28.5 + 6 * i
            (x0, y0), (x1, y1) = around_head(s * a, 0.79), around_head(s * a, 0.85)
            teeth.append([(x0, y0, -0.6), (x1, y1, -0.6), (x1, y1, lip_low(a) + 1.0), (x0, y0, lip_low(a) + 1.0)])
        c.loft(teeth, tooth)
        # the way out in the neck
        for h in range(9):
            bulbs(v, [(s * (LANE + 0.35), MID + 13.35, 0.7 + 0.72 * h)], 0.24, (bulb, bulb_red)[h % 2:h % 2 + 1])
        L.barber(v, (s * 9.6, HINGE[1] + 0.2, -0.3), (s * 9.6, HINGE[1] + 0.2, 6.0), 0.95, (red, cream), turns=1.5, n=12, step=0.5)
        v.lathe([(1.35, -0.1), (1.3, 0.35), (1.0, 0.6)], gold, n=14, matrix=T((s * 9.6, HINGE[1] + 0.2, 0)))
        c.box((s * 9.2, HINGE[1] + 0.2, 2.6), (1.6, 2.6, 6.2), wood_dark)
    # the lower lip goes below the tongue
    spots = [CORNER * i / 16 for i in range(-16, 17)]
    v.tube([skin(a, lip_low(a) - (0.5 if abs(a) > 25 else 0.72), 0.25) for a in spots], [0.3] + [0.88] * 31 + [0.3], lip, n=10)
    # floor of the mouth
    v.box((0, MID, -0.55), (2 * LANE + 0.3, 27.4, 1.0), tongue_dark, uv=5)
    c.box((0, MID, -0.55), (2 * LANE, 28, 1.0), tongue_dark)
    # the ruff: pleats, a glowing seam and two layers of frills
    pleats = 48
    inner, outer = 12.4, RING
    for i in range(pleats):
        a0, a1 = 360 * i / pleats, 360 * (i + 1) / pleats
        mat = ruff_b if i % 4 in (0, 1) else ruff_a
        pts = [(inner, a0), (outer - 0.4, a0), (outer - 0.4, a1), (inner, a1)]
        flat = [(r_ * cos(radians(q)), MID + r_ * sin(radians(q))) for r_, q in pts]
        top = [(*p, 0.0) for p in flat]
        low = [(*p, -0.4) for p in flat]
        u0, u1 = i / 2, (i + 1) / 2
        way = [(u0, 0), (u0, 2.5), (u1, 2.5), (u1, 0)]
        v.add(low + top, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, uvs=[way[::-1], way, *[[(0, 0)] * 4] * 4])
    L.revolve(v, [(RING - 0.42, -0.3), (RING, -0.32), (RING + 0.04, -0.05), (RING - 0.08, 0.0), (RING - 0.42, 0.0)], trim, n=96, matrix=T((0, MID, 0)))
    for layer, (z0, r0, r1, z1, mats) in enumerate(((-0.28, RING - 0.6, RING + 1.5, -1.9, (ruff_a, ruff_b)), (-1.6, RING - 3, RING + 0.4, -3.9, (ruff_c, ruff_c)), (-3.4, RING - 7, RING - 2.6, -5.8, (ruff_b, ruff_a)))):
        n = 96 if layer else 192
        rings = []
        for t in (0, 0.45, 1):
            rings.append([])
            for i in range(n):
                q = 2 * pi * i / n
                w = cos(q * 24 + layer) * t
                r_, z = r0 + (r1 - r0) * t ** 0.8 + 0.55 * w, z0 + (z1 - z0) * t ** 1.3 + 0.35 * w * t
                rings[-1].append((r_ * cos(q), MID + r_ * sin(q), z))
        rings += [[(p[0] * 0.985, MID + (p[1] - MID) * 0.985, p[2] - 0.05) for p in rings[2]], [(p[0] * 0.8, MID + (p[1] - MID) * 0.8, z0 - 0.5) for p in rings[0]]]
        band = [mats[i * 24 // n % 2] for i in range(n)]
        shell(v, rings, [band, band, [trim if layer == 0 else cream], [wood_dark]], uvs=None)
    for a0 in (0, 90, 180, 270):
        L.plate(c, [(p[0], p[1] + MID) for p in L.sector(12.4, RING, a0, a0 + 90, 7.5)], 0.0, 0.9, ruff_a)
    # the body in its costume, with a button
    v.lathe([(21, -34), (20.5, -26), (19, -17), (15, -9), (12.5, -4), (12.5, -0.6)], [harlequin_dark, harlequin_dark, harlequin, harlequin, harlequin, black, black], n=40, matrix=T((0, MID, 0)), uv=9)
    for z, r_ in ((-10.5, 15.8), (-19.5, 19.4)):
        v.ball((0, MID - r_, z), 2.4, orange if z > -12 else ruff_c, n=14)
    static("Jaw", v, c)


def tongue():
    """From the spiral through the mouth to the neck. It lies on the ruff and the plaza, there are slopes on its sides"""
    v, c = Mesh(), Mesh()
    points = [(-36.8, 1.2, -0.03), (-36.2, 3.2, 0.05), (-35.0, 4.5, 0.18), (-33.0, 5.3, 0.3), (-31, 5.6, ROAD), (-27.5, 5.5, ROAD), (-24, 5.2, ROAD), (-20, 5.0, ROAD), (-16, 5.1, ROAD), (-12, 5.4, ROAD), (-8, 5.6, ROAD), (-4, 5.8, ROAD), (0, 5.8, ROAD),
              (4, 5.8, ROAD), (9, 5.8, ROAD), (14, 5.8, ROAD), (19, 5.8, ROAD), (23, 5.8, ROAD), (24.5, 5.6, 0.22), (26.2, 4.6, 0.02), (26.6, 4.2, -0.04)]
    rings, solid = [], []
    for y, w, z in points:
        thick = 0.5 if -28.5 < y < -15.5 else 0.12
        ring = [(-0.8 * w, z), (-0.32, z), (0, z - 0.06), (0.32, z), (0.8 * w, z), (0.95 * w, z - 0.12), (w, min(-0.02, z - 0.34) if thick < 0.2 else -0.05), (0.9 * w, -0.2 - thick), (0, -0.3 - thick * 1.6), (-0.9 * w, -0.2 - thick), (-w, min(-0.02, z - 0.34) if thick < 0.2 else -0.05), (-0.95 * w, z - 0.12)]
        rings.append([(x, y, h) for x, h in ring])
        solid.append([(x, y, h) for x, h in ((-0.85 * w, z), (0.85 * w, z), (w, -0.03), (0.9 * w, -0.8), (-0.9 * w, -0.8), (-w, -0.03))])
    m = tongue_m
    v.loft(rings, [m, tongue_dark, tongue_dark, m, m, m, m, tongue_dark, tongue_dark, m, m, m], uv=3.5)
    c.loft(solid, tongue_m)
    # where the teeth come down: the marks of earlier bites, and spit
    for s in (-1, 1):
        for i in range(5):
            x = -4.0 + 2.0 * i
            yy = around_head(degrees(np.arcsin(min(1, abs(x) / RX))), 1.0)[1]
            v.lathe([(0.62, -0.03), (0.55, 0.018)], tongue_dark, n=8, matrix=T((x, yy + 0.55 + 0.95 * s * 0.75, ROAD)) @ M.Diagonal((1.25, 0.75, 1, 1)))
    for y in (-5.9, 0.3):  # between these rows of lamps the teeth come down
        for i in range(8):
            v.lathe([(0.25, ROAD - 0.03), (0.2, ROAD + 0.02)], bulb_red, n=8, matrix=T((-3.85 + 1.1 * i, y, 0)))
    for i in range(4):  # arrows that ask you in
        y = -26.5 + 3.4 * i
        for s in (-1, 1):
            v.loft([[(s * 0.55, y, h), (s * 2.6, y - 1.5, h), (s * 2.6, y - 0.7, h), (s * 0.55, y + 0.8, h)] for h in (ROAD - 0.03, ROAD + 0.02)], cream if i % 2 else orange)
    static("Tongue", v, c)


# ---------------------------------------------------------------- the wind-up teeth

TEETH_AT = (-45.0, 27.5)  # its hinge. The front looks to -y, the lane is LANE_T to each side
LANE_T, TEETH_Z = 3.0, 3.7


def horseshoe(a, f=1.0):
    """a degrees from the front, seen from the hinge"""
    return 4.75 * f * sin(radians(a)), -2.6 - 4.6 * f * cos(radians(a))


def buck(m, at, top, low, wide, mat, thick=0.7):
    s, long = wide / 2, top - low
    rings = [[(s * w * cos(q), thick / 2 * d * sin(q), top - long * t) for q in (2 * pi * (i + 0.5) / 8 for i in range(8))] for t, w, d in ((0, 0.95, 1), (0.4, 1.12, 1.1), (0.85, 1.12, 0.9), (1, 0.85, 0.5))]
    m.loft(rings, mat, matrix=at)


def chatter():
    v, c = Mesh(), Mesh()
    # gum: a horseshoe with a dome over it
    spots = [-112 + 224 * i / 24 for i in range(25)]
    line = [(*horseshoe(a), -0.75) for a in spots]
    v.tube([(-4.0, 0.0, 0.1)] + line + [(4.0, 0.0, 0.1)], [0.9] + [1.0] * 25 + [0.9], gum, n=10)
    n = 32
    rings = []
    for f, z in ((0.96, -0.6), (0.93, 0.2), (0.78, 0.85), (0.5, 1.25), (0.15, 1.4)):
        rings.append([(4.6 * f * sin(q), -2.9 - 4.3 * f * cos(q), z) for q in (2 * pi * i / n for i in range(n))])
    v.loft(rings, gum)
    for i in range(6):  # teeth in front, down to the floor
        a = (i - 2.5) * 13.5
        x, y = horseshoe(a, 1.02)
        buck(v, T((x, y, 0)) @ R(radians(a), 4, "Z"), -0.8, -TEETH_Z + GAP + 0.04, 1.08, tooth if i != 4 else gold)
        v.ball((x, y, -0.95), 0.62, gum, n=8, scale=(1, 0.8, 0.8))
    for s in (-1, 1):
        for i in range(4):
            a = s * (47 + 15 * i)
            x, y = horseshoe(a, 1.02)
            buck(v, T((x, y, 0)) @ R(radians(a), 4, "Z"), -0.8, -1.95, 1.0, tooth if i != 2 else tooth_old)
        for r, w, mat in ((1.25, 0.3, gold), (0.7, 0.5, steel)):
            v.lathe([(r, -w), (r, w)], mat, n=14, matrix=T((s * 4.75, 0, 0)) @ R(radians(90), 4, "Y"))
        at = T((s * 1.75, -3.4, 1.75))  # eyes on top, they look at each other
        v.ball((0, 0, 0), 1.25, cream, n=14, matrix=at)
        v.ball((-0.25 * s, -1.13, 0.1), 0.5, black, n=10, scale=(1, 0.5, 1), matrix=at)
        v.tube([(-1.1 * s, -0.7, 0.75), (0, -0.8, 1.2), (1.1 * s, -0.4, 1.45)], [0.14, 0.22, 0.08], black, n=6, matrix=at)
    c.loft([[(*horseshoe(a, f), z) for f, z in ((0.94, low), (1.1, low), (1.1, 0.1), (0.94, 0.1))] for a, low in ((-90, -1.9), (-64, -1.9), (-42, -1.9), (-34, -TEETH_Z + GAP), (-17, -TEETH_Z + GAP), (0, -TEETH_Z + GAP), (17, -TEETH_Z + GAP), (34, -TEETH_Z + GAP), (42, -1.9), (64, -1.9), (90, -1.9))], tooth)
    c.lathe([(4.5, -0.4), (4.3, 0.4), (2.2, 1.4)], gum, n=12, matrix=T((0, -2.9, 0)))
    c.loft([[(x, y, z) for y, z in ((-2.6, -0.4), (0.0, -0.35), (0.0, 0.35), (-2.6, 0.4))] for x in (-4.8, -2.4, 0, 2.4, 4.8)], gum)
    prop("sumo_clown_teeth", "Wind-up teeth", v, c, ground="rubber", friction=0.6, reach=13)

    # what they stand on: the lower jaw beside the lane, with feet. The origin is on the floor below the hinge
    v, c = Mesh(), Mesh()
    y0, y1 = -8.9, 1.9
    L.plate(v, [(-LANE_T - 0.05, y0), (LANE_T + 0.05, y0), (LANE_T + 0.05, y1), (-LANE_T - 0.05, y1)], 0.04, 0.8, tongue_m, wood_dark, trim=trim, width=0.25, uv=3)
    c.box((0, (y0 + y1) / 2, -0.49), (2 * LANE_T, y1 - y0, 1.0), wood)
    for i in range(6):  # the lower front teeth lie flat in the floor
        a = (i - 2.5) * 13.5
        x, y = horseshoe(a, 1.02)
        L.plate(v, L.rounded((1.0, 1.5), 0.35, n=2), 0.05, 0.1, tooth, matrix=T((x * 0.98, y, 0.02)) @ R(radians(a), 4, "Z"))
    for s in (-1, 1):
        line = [(s * 4.05, 1.4, 0.4), (s * 4.1, 0, 0.55), (s * 4.25, -2.4, 0.55), (s * 4.2, -4.0, 0.55), (s * 4.05, -5.0, 0.45)]
        v.tube(line, [0.8, 1.0, 1.0, 1.0, 0.75], gum, n=10)
        v.tube([(x * 1.02, y, -0.5) for x, y, z in line], [0.7, 0.95, 0.95, 0.95, 0.7], red, n=8)
        for i in range(4):
            y = -4.9 + 1.25 * i
            buck(v, T((s * (4.35 + 0.1 * (i in (1, 2))), y, 0)) @ R(radians(90), 4, "Z"), 0.95, 1.62, 1.05, tooth if i != 1 else tooth_old)
        rbox(v, (s * 4.6, 0.95, 2.2), (0.35, 1.0, 3.6), steel, r=0.1)
        for y in (-5.0, 0.4):  # big shoes
            v.ball((s * 5.6, y, -1.35), 1.0, red if y < 0 else teal, n=12, scale=(1.75, 0.95, 0.75))
            v.ball((s * 4.4, y, -0.95), 0.8, red if y < 0 else teal, n=10, scale=(1, 0.95, 1.1))
            rbox(v, (s * 5.4, y, -2.05), (3.6, 1.8, 0.3), black, r=0.1)
        c.loft([[(s * LANE_T, y, z0), (s * 5.1, y, z0), (s * 5.1, y, z1), (s * LANE_T, y, z1)] for y, z0, z1 in ((-5.5, -1, 1.35), (-1.9, -1, 1.35), (1.7, -1, 1.35))], gum)
        c.box((s * 4.6, 1.15, 1.6), (0.7, 0.9, 3.4), steel)
    # its key
    v.lathe([(0.3, 0), (0.3, 2.4)], gold, n=8, matrix=T((-4.9, -2.4, 0.5)) @ R(radians(-90), 4, "Y"))
    for s in (-1, 1):
        L.revolve(v, [(0.6, -0.18), (1.15, -0.18), (1.15, 0.18), (0.6, 0.18)], gold, n=14, matrix=T((-7.6, -2.4 + 1.1 * s, 0.7)) @ R(radians(90), 4, "Y"))
    static("Chatter", v, c)


# ---------------------------------------------------------------- glove, drum, mirror floor

GLOVE_Z, GLOVE_TRAVEL = 2.05, 9.0


def glove():
    """+x is its front"""
    v, c = Mesh(), Mesh()
    L.cushion(v, (0.25, 0, 0.1), (3.3, 3.1, 3.2), red, round_=2.8, n=24, rings=12)
    v.ball((0.9, 0, 0.45), 1.35, red, n=18, scale=(0.95, 1.12, 0.95))
    v.tube([(-1.2, 1.25, 0.2), (-0.3, 1.85, 0.35), (0.7, 1.8, 0.4), (1.3, 1.3, 0.35)], [0.55, 0.72, 0.7, 0.5], red, n=12)  # thumb
    lie = R(radians(90), 4, "Y")
    v.lathe([(1.15, -2.7), (1.35, -2.5), (1.3, -1.6), (1.15, -1.1)], cream, n=20, matrix=lie)
    for h in (-2.62, -2.1):
        L.revolve(v, [(1.2, h - 0.1), (1.42, h - 0.1), (1.42, h + 0.1), (1.2, h + 0.1)], orange, n=20, matrix=lie)
    for i in range(4):  # laces
        for s in (-1, 1):
            v.tube([(-1.9 + 0.5 * i, -0.35 * s, 1.36 + 0.08 * i), (-1.5 + 0.5 * i, 0.35 * s, 1.42 + 0.08 * i)], 0.06, cream, n=4)
    # a face on the front, so it looks at you
    for s in (-1, 1):
        v.ball((1.75, 0.6 * s, 0.75), 0.36, cream, n=10, scale=(0.5, 1, 1.1))
        v.ball((1.93, 0.55 * s, 0.7), 0.17, black, n=8, scale=(0.5, 1, 1))
        v.tube([(1.85, 0.2 * s, 1.0), (1.7, 0.95 * s, 1.4)], [0.12, 0.05], black, n=5)
    v.tube([(1.7, -0.85, -0.05), (1.88, -0.4, -0.35), (1.92, 0, -0.42), (1.88, 0.4, -0.35), (1.7, 0.85, -0.05)], [0.05, 0.11, 0.13, 0.11, 0.05], black, n=6)
    # the spring
    turns, count = 9, 9 * 9
    long = GLOVE_TRAVEL + 1.2
    v.tube([(-2.6 - long * i / count, 0.85 * cos(2 * pi * i * turns / count), 0.85 * sin(2 * pi * i * turns / count)) for i in range(count + 1)], 0.17, steel, n=5)
    v.tube([(-2.6 - long, 0, 0), (-2.4, 0, 0)], 0.35, wood_dark, n=8)
    c.loft([[(x, y * w, 0.05 + z * w) for y, z in ((-0.8, -1.55), (0.8, -1.55), (1.6, -0.8), (1.6, 0.8), (0.8, 1.55), (-0.8, 1.55), (-1.6, 0.8), (-1.6, -0.8))] for x, w in ((-1.3, 0.8), (0.2, 1.0), (1.3, 0.92), (1.95, 0.55))], red)
    c.loft([[(x, y, z) for y, z in ((-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.85, 0.85))] for x in (-2.6 - long, -9.4, -7, -4.6, -1.6)], steel)
    prop("sumo_clown_glove", "Glove from the box", v, c, ground="rubber", friction=0.5, reach=18)


BOX = 9.4  # m, how long the box of the glove is


def jack_box():
    """Its front with the hole is at x = 0 and looks to +x, z = 0 is the floor"""
    v, c = Mesh(), Mesh()
    w, h, hole = 6.2, 5.4, 2.05
    mid = GLOVE_Z
    # front with a round hole, in wedges like a target
    n = 24
    for i in range(n):
        q0, q1 = 2 * pi * i / n, 2 * pi * (i + 1) / n

        def edge(q):
            d = max(abs(cos(q)) / (w / 2), abs(sin(q)) / (3.35 if sin(q) > 0 else 2.75))
            return cos(q) / d, mid + sin(q) / d
        a, b, p, q_ = (hole * cos(q0), mid + hole * sin(q0)), (hole * cos(q1), mid + hole * sin(q1)), edge(q1), edge(q0)
        v.loft([[(x, *a), (x, *b), (x, *p), (x, *q_)] for x in (-0.3, 0.0)], violet if i % 2 else cream)
    L.revolve(v, [(hole - 0.12, -0.2), (hole + 0.35, -0.2), (hole + 0.35, 0.18), (hole - 0.12, 0.18)], trim, n=28, matrix=T((0, 0, mid)) @ R(radians(90), 4, "Y"))
    bulbs(v, [(0.12, (hole + 0.72) * cos(q), mid + (hole + 0.72) * sin(q)) for q in (2 * pi * (i + 0.5) / 14 for i in range(14))], 0.19, (bulb, bulb_green))
    v.lathe([(hole + 0.05, -0.27), (hole + 0.05, -0.2)], black, n=24, matrix=T((0, 0, mid)) @ R(radians(90), 4, "Y"))
    top, low = mid + 3.35, mid - 2.75
    v.box((-BOX / 2, 0, mid + 0.1), (BOX - 0.6, w - 0.5, 5.9), harlequin, uv=5)
    for x in (-0.15, -BOX / 2, -BOX + 0.15):
        for y in (-w / 2, w / 2):
            rbox(v, (x, y, (top + low) / 2), (0.55, 0.45, top - low + 0.3), gold, r=0.08)
    for y in (-w / 2, w / 2):
        for z in (low, top):
            rbox(v, (-BOX / 2, y, z), (BOX, 0.4, 0.4), gold, r=0.08)
    for z in (low, top):
        rbox(v, (-0.1, 0, z), (0.4, w, 0.4), gold, r=0.08)
    v.box((-BOX / 2, 0, top - 0.05), (BOX - 0.2, w - 0.2, 0.2), violet)
    # crank
    v.tube([(-5.8, -w / 2, mid), (-5.8, -w / 2 - 1.0, mid), (-5.8, -w / 2 - 1.05, mid + 1.7), (-5.8, -w / 2 - 2.0, mid + 1.75)], 0.17, steel, n=7)
    v.ball((-5.8, -w / 2 - 2.0, mid + 1.75), 0.42, red, n=10)
    # Jack himself has come out of the top, on a spring
    lean = lambda t: (-4.0 + 0.9 * sin(2.2 * t), 0.5 * sin(3 * t), top + 3.6 * t)  # noqa: E731
    v.tube([Vector(lean(i / 50)) + Vector((1.0 * cos(i * 0.75), 1.0 * sin(i * 0.75), 0)) for i in range(51)], 0.16, steel, n=4)
    j = T(Vector(lean(1.0)) + Vector((0, 0, 1.6)))
    for i in range(10):
        a = 2 * pi * i / 10
        v.ball((1.35 * cos(a), 1.35 * sin(a), -1.55), 0.62, orange if i % 2 else teal, n=8, scale=(1, 1, 0.6), matrix=j)
    v.ball((0, 0, 0), 1.6, white, n=18, matrix=j)
    v.ball((1.6, 0, -0.05), 0.46, nose, n=12, matrix=j)
    for s in (-1, 1):
        v.ball((1.32, 0.58 * s, 0.45), 0.42, eyeball, n=10, matrix=j, scale=(0.6, 1, 1.15))
        v.ball((1.56, 0.56 * s, 0.42), 0.16, black, n=8, matrix=j)
        v.tube([(1.45, 0.2 * s, 0.85), (1.2, 0.95 * s, 1.15)], [0.14, 0.05], black, n=5, matrix=j)
        for q in range(4):
            v.ball((-0.2 - 0.3 * q, 1.5 * s, 0.6 - 0.35 * (q % 2)), 0.62, orange, n=8, matrix=j)
    v.tube([(0.95, -1.05, -0.35), (1.4, -0.6, -0.72), (1.5, 0, -0.85), (1.4, 0.6, -0.72), (0.95, 1.05, -0.35)], [0.06, 0.16, 0.2, 0.16, 0.06], lip, n=6, matrix=j)
    v.lathe([(1.15, 1.1), (0.75, 2.2), (0.35, 3.3), (0.05, 4.2)], [violet, orange, violet, violet, violet], n=14, matrix=j @ R(radians(-12), 4, "Y"))
    v.ball((-0.88, 0, 4.15), 0.4, cream, n=8, matrix=j)
    at = T((-BOX + 0.4, 0, top)) @ R(radians(-22), 4, "Y")  # the lid
    rbox(v, (0, 0, 2.8), (0.35, w, 5.6), violet, matrix=at, r=0.1)
    L.plate(v, L.star(2.1, 0.9), 0.03, 0.06, orange, matrix=at @ T((0.2, 0, 2.8)) @ R(radians(90), 4, "Z") @ R(radians(90), 4, "X"))
    # solid: around the hole and behind
    c.box((-0.4, 0, top - 0.4), (0.8, w, 0.9), violet)
    for s in (-1, 1):
        c.box((-BOX / 2, s * (w / 2 - 0.2), mid + 0.1), (BOX, 0.5, 6.1), violet)
    c.box((-BOX / 2, 0, top), (BOX, w, 0.3), violet)
    c.box((-BOX / 2, 0, low - 0.25), (BOX, w, 0.3), violet)
    static("JackBox", v, c)


DRUM = 2.75


def drum():
    v, c = Mesh(), Mesh()
    long, lie = DOCK_OUT - DOCK_IN - 2 * GAP, R(radians(90), 4, "Y")
    n, count = 32, 24
    rings = [[(DRUM * cos(q), DRUM * sin(q), -long / 2 + long * i / count) for q in (2 * pi * (j / n + 0.75 * i / count) for j in range(n))] for i in range(count + 1)]
    v.loft(rings, [(red, red, cream, cream, cream, teal, cream, cream)[j % 8] for j in range(n)], matrix=lie)
    for x in (-long / 2 + 0.2, long / 2 - 0.2):
        L.revolve(v, [(DRUM - 0.2, x - 0.18), (DRUM + 0.03, x - 0.18), (DRUM + 0.03, x + 0.18), (DRUM - 0.2, x + 0.18)], trim, n=32, matrix=lie)
    for s in (-1, 1):  # a face on its ends
        at = T((s * long / 2, 0, 0)) @ R(radians(90 * s), 4, "Z")
        v.lathe([(DRUM - 0.35, 0), (DRUM - 0.4, 0.05)], violet, n=24, matrix=at @ R(radians(90), 4, "X"))
        L.plate(v, L.star(2.0, 0.85), 0.09, 0.09, orange, matrix=at @ R(radians(90), 4, "X"))
    for i in range(3):  # rubber knobs, so one sees it turn
        for j in range(6):
            q = 2 * pi * (j + 0.5 * (i % 2)) / 6
            v.lathe([(0.24, -0.1), (0.2, 0.035)], gold, n=6, matrix=lie @ T((DRUM * cos(q), DRUM * sin(q), (i - 1) * long / 3.4)) @ R(q, 4, "Z") @ R(radians(90), 4, "Y"))
    kit.drum(c, DRUM, -long / 2, long / 2, red, n=32, rings=4)
    prop("sumo_clown_drum", "Rolling candy drum", v, c, ground="asphalt_wet", friction=0.6, reach=11, rolls=True)


TILT_Y = 9.0  # m wide


def mirror_floor():
    v, c = Mesh(), Mesh()
    long, wide = DOCK_OUT - DOCK_IN - 2 * 0.055, TILT_Y
    nx, ny = 6, 6
    for i in range(nx):
        for j in range(ny):
            rbox(v, (-long / 2 + (i + 0.5) * long / nx, -wide / 2 + 0.25 + (j + 0.5) * (wide - 0.5) / ny, -0.12), (long / nx - 0.05, (wide - 0.5) / ny - 0.05, 0.24), mirror if (i + j) % 2 else mirror_violet, r=0.05)
    rbox(v, (0, 0, -0.45), (long - 0.3, wide - 0.3, 0.5), black, r=0.05)
    for s in (-1, 1):
        rbox(v, (0, s * (wide / 2 - 0.13), -0.25), (long, 0.3, 0.56), trim, r=0.06)
        bulbs(v, [(x, s * (wide / 2 + 0.05), -0.5) for x in np.linspace(-long / 2 + 0.6, long / 2 - 0.6, 9)], 0.17, (bulb, bulb_green))
    # a drum below it, it rocks on that
    v.loft([[(x, y, z) for y, z in ((-3.6, -0.6), (3.6, -0.6), (2.6, -1.7), (1.0, -2.3), (-1.0, -2.3), (-2.6, -1.7))] for x in (-long / 2 + 0.7, long / 2 - 0.7)], harlequin, uv=5)
    kit.floor_cells(c, (long, wide), 0.5, mirror, cell=2.4)
    c.loft([[(x, y, z) for y, z in ((-3.6, -0.4), (3.6, -0.4), (1.6, -2.2), (-1.6, -2.2))] for x in (-long / 2 + 0.8, 0, long / 2 - 0.8)], mirror)
    prop("sumo_clown_mirror", "Tilting mirror floor", v, c, ground="asphalt", friction=0.9, reach=11)


# ---------------------------------------------------------------- floors

def spiral_plaza():
    v, c = Mesh(), Mesh()
    w, h = PLAZA
    outline = L.rounded(PLAZA, 8, n=7)
    L.plate(v, outline, 0, 0.7, spiral, violet, trim=trim, width=0.35, band=0.3, uvs=lambda x, y: (x / (w - 0.7) + 0.5, y / (w - 0.7) + 0.5))
    # a podium below it: a bass drum
    for f, z0, z1, mat in ((0.955, -3.6, -0.6, harlequin), (0.99, -4.1, -3.5, gold), (0.9, -9.0, -4.0, harlequin_dark), (0.94, -9.6, -8.9, gold), (0.8, -20, -9.5, harlequin_dark)):
        v.loft([[(x * f, y * f, z) for x, y in outline] for z in (z0, z1)], mat, uv=6)
    ring = [Vector(p) for p in L.inset(outline, -0.05)]
    pts, left, step = [], 0.0, sum((q - p).length for p, q in zip(ring, ring[1:] + ring[:1])) / 60
    for p, q in zip(ring, ring[1:] + ring[:1]):
        long = (q - p).length
        while left < long:
            pts.append(p.lerp(q, left / long))
            left += step
        left -= long
    bulbs(v, [(p.x, p.y, -0.95) for p in pts], 0.24, (bulb, bulb_red))
    L.plate(c, outline, 0, 4.0, spiral)
    static("Plaza", v, c)


def arch():
    """The sign, over the south edge of the plaza. The origin is in its middle on the floor"""
    v, c = Mesh(), Mesh()
    for s in (-1, 1):
        L.barber(v, (s * 12.2, 0, -0.3), (s * 12.2, 0, 7.6), 0.62, (red, cream), turns=2.5, n=12, step=0.55)
        for z, r_ in ((0.2, 1.0), (7.6, 0.95)):
            v.lathe([(r_, z - 0.35), (r_ * 0.95, z + 0.2), (0.6, z + 0.35)], gold, n=14, matrix=T((s * 12.2, 0, 0)))
        v.ball((s * 12.2, 0, 8.9), 1.1, (iris, bulb_red)[s > 0], n=14)
        c.box((s * 12.2, 0, 3.8), (1.5, 1.5, 8), red)
    n = 24
    top = lambda t: 9.6 + 2.6 * (1 - t * t)  # noqa: E731
    low = lambda t: 6.1 + 2.0 * (1 - t * t)  # noqa: E731
    ts = [-1 + 2 * i / n for i in range(n + 1)]
    v.loft([[(11.8 * t, y, z) for y, z in ((-0.3, low(t)), (0.3, low(t)), (0.3, top(t)), (-0.3, top(t)))] for t in ts], felt)
    for edge in (top, low):
        v.tube([(11.8 * t, 0, edge(t)) for t in ts], 0.36, gold, n=8)
    for s in (-1, 1):
        bulbs(v, [(11.6 * t, 0.42 * s, edge(t)) for edge in (top, low) for t in (-1 + 2 * i / 16 for i in range(17))], 0.2, (bulb, bulb_red))
        for i, ch in enumerate("CLOWNBITE"):
            t = (i - 4) / 4.65
            slope = atan2(-2 * 2.3 * t, 11.0)
            at = T((11.0 * t * s, -0.34 * s, (top(t) + low(t)) / 2)) @ R(0 if s > 0 else pi, 4, "Z") @ R(-slope, 4, "Y")
            L.letters(v, ch, 1.85 + 0.25 * (i % 2), 0.22, bulb if i < 5 else bulb_red, matrix=at)
    static("Arch", v, c)


def tray(name, side):
    """The hand of the clown with a floor on it. side: 1 is east"""
    v, c = Mesh(), Mesh()
    n = 48
    outline = L.circle(TRAY, n)
    L.plate(v, outline, 0, 0.6, tiles if side > 0 else spiral, gold, trim=trim, width=0.35, band=0.3, uv=6.5, uvs=None if side > 0 else (lambda x, y: (x / TRAY / 2 + 0.5, y / TRAY / 2 + 0.5)))
    v.lathe([(TRAY - 2.2, -1.7), (TRAY - 0.4, -1.1), (TRAY + 0.1, -0.5)], [violet, gold, violet, violet], n=48)
    L.plate(c, L.circle(TRAY, 24), 0, 1.2, tiles)
    turn = M() if side > 0 else M.Diagonal((-1, 1, 1, 1))
    L.cushion(v, (0.5, 0, -3.4), (15, 14, 4.2), glove_white, matrix=turn, round_=3, n=24, rings=8)

    def finger(a, far, high, r):
        d = Vector((cos(radians(a)), sin(radians(a)), 0))
        up = Vector((0, 0, 1))
        line = [d * 5 - up * 3.6, d * (far - 2.6) - up * 3.3, d * (far - 0.3) - up * 2.2, d * (far + 0.55) + up * 0.2, d * (far + 0.3) + up * (high - 1.2), d * (far - 0.35) + up * (high - 0.3), d * (far - 0.9) + up * (high + 0.1)]
        v.tube(spline(line, 12), [r * (1.1 - 0.1 * i / 8) for i in range(9)] + [r * 0.92, r * 0.72, r * 0.25], glove_white, n=12, matrix=turn)
        p = turn @ (d * (far + 0.35))
        c.lathe([(r * 0.95, -2), (r * 0.95, high - 0.6), (r * 0.5, high)], glove_white, n=8, matrix=T((p.x, p.y, 0)))
    for a, high, r in ((-46, 2.4, 1.2), (-17, 3.3, 1.32), (13, 3.6, 1.32), (43, 3.0, 1.28)):
        finger(a, TRAY + 1.05, high, r)
    finger(-146, TRAY + 1.0, 1.9, 1.4)
    # cuff and sleeve, down to the shoulder
    arm = [Vector(p) for p in ((-3, 0.6, -5.4), (-8, 1.6, -9.5), (-15, 3.0, -13), (-23, 4.5, -15.0), (-31, 6.0, -15.0))]
    v.tube(arm, [3.2, 4.0, 4.9, 5.8, 6.4], [(ruff_b, orange)[j // 2 % 2] for j in range(16)], n=16, matrix=turn)
    d = (arm[1] - arm[0]).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    for r_, z, mat in ((5.0, 0.3, ruff_a), (5.6, 1.4, ruff_c)):
        v.lathe([(3.2, z - 0.5), (r_, z), (r_ * 1.02, z + 0.3), (3.4, z + 1.0)], mat, n=40, matrix=turn @ T(arm[0]) @ d, wave=lambda b, q, r, h: (r, h + (0.5 * cos(10 * q) if b in (1, 2) else 0)))
    static(name, v, c)


def landing(name, radius, floor, ball, lane=None):
    """A round platform on a juggling ball. lane: degrees, where a glove strikes across it"""
    v, c = Mesh(), Mesh()
    if lane:
        m = R(radians(lane), 4, "Z")
        for i in range(10):
            for s in (-1, 1):
                v.box((-radius + 1.0 + (i + 0.5) * 1.25, 1.85 * s, 0.0), (1.22, 0.4, 0.05), cream if i % 2 else red, matrix=m)
        for i in range(4):
            x = -4.6 + 2.6 * i
            L.plate(v, [(x - 0.8, -1.1), (x + 0.1, -1.1), (x + 1.1, 0), (x + 0.1, 1.1), (x - 0.8, 1.1), (x + 0.2, 0)], 0.025, 0.05, red if i % 2 else cream, matrix=m)
    L.plate(v, L.circle(radius, 36), 0, 0.6, floor, violet, trim=trim, width=0.32, band=0.3, uv=6.5, uvs=(lambda x, y: (x / radius / 2 + 0.5, y / radius / 2 + 0.5)) if floor == spiral else None)
    L.plate(c, L.circle(radius, 18), 0, 1.2, tiles)
    v.lathe([(radius * 0.62, -2.3), (radius * 0.75, -1.2), (radius - 0.25, -0.5)], [gold, violet, violet, violet], n=28)
    r = radius * 0.95
    n = 24
    v.loft([[(max(0.05, r * sin(q)) * cos(2 * pi * j / n), max(0.05, r * sin(q)) * sin(2 * pi * j / n), -2.0 - r - r * cos(q)) for j in range(n)] for q in (pi * i / 10 for i in range(9))], [ball[j // 4 % len(ball)] for j in range(n)])
    v.ball((0, 0, -2.0 - 2 * r), r * 0.22, gold, n=10)
    bulbs(v, [(p[0], p[1], -0.85) for _, _, p in around(18, radius - 0.1)], 0.2, (bulb, bulb_green))
    static(name, v, c)


def backstage():
    v, c = Mesh(), Mesh()
    outline = L.rounded(STAGE, 4, n=5)
    L.plate(v, outline, 0, 0.7, tiles, violet, trim=trim, width=0.35, band=0.3, uv=6.5)
    L.plate(c, outline, 0, 3.0, tiles)
    for f, z0, z1, mat in ((0.95, -3.4, -0.6, harlequin), (0.98, -3.9, -3.3, gold), (0.85, -9, -3.8, harlequin_dark), (0.6, -18, -8.8, harlequin_dark)):
        v.loft([[(x * f, y * f, z) for x, y in outline] for z in (z0, z1)], mat, uv=6)
    bulbs(v, [(x, -STAGE[1] / 2 - 0.02, -0.95) for x in np.linspace(-11, 11, 12)], 0.22, (bulb, bulb_red))
    static("Backstage", v, c)


def bridge(name, long, wide, mats):
    """Along x, the middle is the origin"""
    v, c = Mesh(), Mesh()
    n = max(4, round(long / 0.95))
    dice = random.Random(len(name))
    for i in range(n):
        x = -long / 2 + (i + 0.5) * long / n
        if mats == "piano":
            v.box((x, 0, SEEN - 0.11), (long / n - 0.05, wide - 0.5, 0.22), cream)
            if i % 7 not in (2, 6) and i < n - 1:
                v.box((x + long / n / 2, wide * 0.2, SEEN + 0.01), (long / n * 0.55, wide * 0.5, 0.06), black)
        else:
            v.box((x, 0, SEEN - 0.11), (long / n - 0.05, wide - 0.5 + dice.uniform(-0.05, 0.05), 0.22), mats[i % len(mats)], uv=3)
    v.box((0, 0, SEEN - 0.069), (long, wide - 0.6, 0.1), wood_dark)  # what one sees between the planks
    for s in (-1, 1):
        rbox(v, (0, s * (wide / 2 - 0.13), -0.11), (long, 0.3, 0.36), trim, r=0.07)
        v.box((0, s * (wide / 2 - 0.9), -0.5), (long - 0.6, 0.35, 0.6), wood_dark, uv=3)
    for s in (-1, 1):  # a bow below it
        arc = [(-long / 2 + long * i / 10, s * (wide / 2 - 0.9), -0.7 - 0.13 * long * (i / 10) * (1 - i / 10) * 1.6) for i in range(11)]
        v.tube(arc, 0.2, gold, n=6)
        for p in arc[2:9:2]:
            v.tube([p, (p[0], p[1], -0.6)], 0.12, violet, n=5)
    for i in range(2, 9, 2):
        x, _, z = arc[i]
        v.tube([(x, -wide / 2 + 0.9, z), (x, wide / 2 - 0.9, z)], 0.12, violet, n=5)
    m = max(1, round(long / 6))
    for i in range(m):
        c.box((-long / 2 + (i + 0.5) * long / m, 0, -0.35), (long / m, wide, 0.7), wood)
    static(name, v, c)


def chewing_gum(name, wide):
    """What sticks the end of a bridge or dock to a platform: a chewed piece over the whole joint, that swallows the ends of the rails,
    with threads below it. The end of the bridge is at x = 0 and the platform goes on to +x. Only its looks: 4 cm above the platform"""
    v, dice = Mesh(), random.Random(len(name))
    half, n = wide / 2 + 0.4, 26
    rings = []
    for i in range(n + 1):
        y = -half + 2 * half * i / n
        side = abs(y) / half
        end = max(0.12, (1 - max(0.0, (side - 0.8) / 0.2) ** 2.2)) ** 0.5  # round at both ends
        far = (0.62 + 0.13 * sin(2.1 * y + wide) + 0.07 * sin(5.3 * y)) * end
        near = -(0.85 + 0.12 * sin(1.7 * y + 2) + 0.08 * sin(4.4 * y + 1)) * end
        rail = 0.075 * np.exp(-((abs(y) - (wide / 2 - 0.13)) / 0.24) ** 2)
        high = 0.042 + rail
        rings.append([(near, y, SEEN - 0.03), (near + 0.03, y, SEEN + 0.008), (near + 0.2, y, high - 0.004), (0, y, high), (far - 0.2, y, high - 0.008), (far - 0.05, y, 0.016), (far, y, -0.03), (0, y, -0.1)])
    v.loft(rings, chewed, uv=1.6)
    for s in (-1, 1):
        y = s * (wide / 2 + 0.12)
        v.ball((-0.12, y, -0.12), 0.42, chewed, n=12, scale=(1.5, 0.75, 0.55))  # squeezed out beside the rail
        v.ball((-0.75, y - 0.05 * s, -0.2), 0.27, chewed, n=10, scale=(1.4, 0.7, 0.8))
        for x0, x1, sag in ((-1.5, -0.2, 0.5), (-2.3, -0.1, 1.0)):  # threads from the bridge to the platform
            a, b = Vector((x0, y - 0.1 * s, -0.22)), Vector((x1, y, -0.3))
            line = [a.lerp(b, i / 8) - Vector((0, 0, sag * 4 * i / 8 * (1 - i / 8))) for i in range(9)]
            v.ball(tuple(a), 0.24, chewed, n=8, scale=(1.3, 0.7, 0.8))
            v.tube(line, [0.17, 0.1, 0.07, 0.055, 0.05, 0.055, 0.07, 0.1, 0.17], chewed, n=6)
    for i in range(5):  # drops below the joint
        y, long = (i - 2) * wide / 5.5 + dice.uniform(-0.3, 0.3), dice.uniform(0.5, 1.3)
        v.tube([(-0.95, y, -0.25), (-0.95, y, -0.45 - long * 0.5), (-0.95, y, -0.4 - long), (-0.95, y, -0.6 - long)], [0.16, 0.05, 0.1, 0.03], chewed, n=6)
    static(name, v)


def docks():
    """Where the drum and the mirror floor begin: x = 0 is the edge, the floor goes to -x"""
    v, c = Mesh(), Mesh()
    long, wide = 4.6, 9.4
    L.plate(v, [(-long, -wide / 2), (0, -wide / 2), (0, wide / 2), (-long, wide / 2)], SEEN, 0.7, wood_violet, violet, trim=trim, width=0.3, band=0.3, uv=3)
    for i in range(8):
        v.box((0.01, -wide / 2 + (i + 0.5) * wide / 8, -0.5), (0.1, wide / 8 - 0.05, 0.36), red if i % 2 else cream)
    for y in (-3.2, 3.2):
        v.tube([(-1.9, y, -4.5), (-0.4, y, -0.7)], 0.3, gold, n=6)
    c.box((-long / 2, 0, -0.45), (long, wide, 0.9), wood)
    static("Dock", v, c)
    static("Cradle", *kit.cradle(DRUM, GAP, wood_violet, trim, length=4.2, up=0.006, seen=0.045))


# ---------------------------------------------------------------- dressing

def dressing():
    v, c = Mesh(), Mesh()  # lamp: a striped pole with a crooked top
    v.lathe([(0.19 - 0.01 * i, -0.3 + 0.55 * i) for i in range(8)], [(violet, cream)[i % 2] for i in range(7)] + [violet, violet], n=8)
    v.lathe([(0.5, -0.1), (0.42, 0.25), (0.2, 0.4)], gold, n=8)
    v.tube([(0, 0, 3.5), (0.1, 0, 4.3), (0.6, 0, 4.75), (1.15, 0, 4.6), (1.25, 0, 4.2)], [0.16, 0.14, 0.12, 0.1, 0.08], gold, n=6)
    v.ball((1.25, 0, 3.6), 0.55, bulb, n=12)
    v.lathe([(0.62, 3.95), (0.35, 4.2), (0.1, 4.3)], violet, n=10, matrix=T((1.25, 0, 0)))
    c.lathe([(0.3, -0.3), (0.2, 4)], violet, n=6)
    static("Lamp", v, c)

    v, c = Mesh(), Mesh()  # balloons, some with a face
    dice = random.Random(4)
    for i in range(7):
        a, r = 2 * pi * i / 6, (0 if i == 6 else 1.15)
        x, y, z = r * cos(a), r * sin(a), 4.6 + 0.6 * (i % 3) + (1.2 if i == 6 else 0)
        mat = (red, iris, orange, teal, violet, red, eyeball)[i]
        v.lathe([(0.06, -1.12), (0.22, -0.95), (0.62, -0.5), (0.82, 0.05), (0.72, 0.52), (0.4, 0.82), (0.04, 0.92)], mat, n=10, matrix=T((x, y, z)))
        v.tube([(x, y, z - 1.1), (x * 0.4, y * 0.4, 2.2), (0, 0, 0.7)], 0.025, cream, n=3)
        if i == 6:
            for s in (-1, 1):
                v.ball((x + 0.3 * s, y - 0.72, z + 0.25), 0.16, black, n=6)
            v.tube([(x - 0.45, y - 0.65, z - 0.1), (x, y - 0.8, z - 0.32), (x + 0.45, y - 0.65, z - 0.1)], [0.03, 0.08, 0.03], black, n=5)
    v.lathe([(0.55, 0), (0.6, 0.7), (0.3, 0.95)], gold, n=10)
    c.lathe([(0.6, -0.2), (0.5, 1.0)], gold, n=6)
    static("Balloons", v, c)

    v, c = Mesh(), Mesh()  # a mirror that bends you
    n = 12
    wave = lambda t: 1.35 + 0.3 * sin(2 * pi * t * 1.0 + 0.6)  # noqa: E731
    rows = [i / n for i in range(n + 1)]
    bend = lambda t: 0.22 * sin(2 * pi * t)  # noqa: E731
    v.loft([[(-w - 0.22, bend(t) - 0.14, z), (w + 0.22, bend(t) - 0.14, z), (w + 0.22, bend(t) + 0.14, z), (-w - 0.22, bend(t) + 0.14, z)] for t, w, z in ((t, wave(t), 0.3 + 4.6 * t) for t in rows)], gold)
    for s in (-1, 1):
        shell(v, [[(-w, bend(t) + 0.16 * s - 0.02, z), (w, bend(t) + 0.16 * s - 0.02, z), (w, bend(t) + 0.16 * s + 0.02, z), (-w, bend(t) + 0.16 * s + 0.02, z)] for t, w, z in ((t, wave(t), 0.5 + 4.2 * t) for t in rows)], [ghost] * n,
              uvs={ghost: lambda p, s=s: (0.5 - s * p.x / 3.3, (p.z - 0.5) / 4.2)})
        bulbs(v, [(s * (wave(t) + 0.24), bend(t), 0.3 + 4.6 * t) for t in rows[1::2]], 0.16, (bulb, bulb_green))
    rbox(v, (0, 0, 0.12), (3.8, 1.1, 0.42), violet, r=0.08)
    L.plate(v, L.star(0.7, 0.3), 0.1, 0.2, orange, matrix=T((0, 0, 5.3)) @ R(radians(90), 4, "X"))
    c.box((0, 0, 2.4), (3.3, 0.7, 5.0), gold)
    static("Mirror", v, c)

    v, c = Mesh(), Mesh()  # ticket booth: you come in through a mouth
    rbox(v, (0, 0, 1.7), (3.6, 2.8, 3.6), harlequin, r=0.1, uv=4)
    for x in (-1.75, 1.75):
        for y in (-1.35, 1.35):
            v.lathe([(0.2, -0.1 + 0.54 * i) for i in range(8)], [(red, cream)[i % 2] for i in range(7)] + [red, red], n=8, matrix=T((x, y, 0)))
    rbox(v, (0, -1.4, 2.25), (2.2, 0.2, 1.5), black, r=0.05)
    rbox(v, (0, -1.45, 1.4), (2.7, 0.6, 0.18), gold, r=0.04)
    for s in (-1, 1):  # somebody is in there
        v.ball((0.36 * s, -1.52, 2.45), 0.2, iris, n=8, scale=(1, 0.4, 0.6))
    for i in range(7):
        v.ball((-0.48 + 0.16 * i, -1.52, 1.95 + 0.012 * (i - 3) ** 2), 0.085, tooth, n=6)
    n = 16
    rings = [[(r * 2.5 * cos(2 * pi * i / n), r * 2.1 * sin(2 * pi * i / n), z) for i in range(n)] for r, z in ((1.0, 3.5), (0.98, 3.8), (0.6, 4.7), (0.12, 6.0))]
    v.loft(rings, [(red, cream)[i % 2] for i in range(n)])
    v.ball((0, 0, 6.2), 0.4, bulb, n=10)
    L.letters(v, "TICKETS", 0.62, 0.12, bulb, matrix=T((0, -2.15, 3.95)) @ R(radians(-20), 4, "X"))
    c.box((0, 0, 1.8), (3.9, 3.0, 4.0), violet)
    c.lathe([(2.2, 3.5), (0.3, 6)], red, n=8)
    static("Booth", v, c)

    v, c = Mesh(), Mesh()  # lollipop
    v.lathe([(0.17, -0.3 + 0.55 * i) for i in range(7)], [(cream, orange)[i % 2] for i in range(6)] + [cream, cream], n=8)
    n = 20
    v.lathe([(1.5, -0.3), (1.72, 0), (1.5, 0.3)], ruff_b, n=n, matrix=T((0, 0, 4.4)) @ R(radians(90), 4, "X"))
    for s in (-1, 1):
        line = [((0.12 + 1.14 * t) * cos(2.4 * 2 * pi * t), 0.31 * s, 4.4 + (0.12 + 1.14 * t) * sin(2.4 * 2 * pi * t)) for t in (i / 34 for i in range(35))]
        v.tube(line, 0.13, iris, n=4)
    c.box((0, 0, 1.5), (0.4, 0.4, 3.6), cream)
    static("Lolly", v, c)

    v, c = Mesh(), Mesh()  # popcorn
    outline = lambda r: [(r * sx, r * sy) for sx, sy in ((-1, -1), (-0.33, -1), (0.33, -1), (1, -1), (1, -0.33), (1, 0.33), (1, 1), (0.33, 1), (-0.33, 1), (-1, 1), (-1, 0.33), (-1, -0.33))]  # noqa: E731
    v.loft([[(*p, z) for p in outline(r)] for r, z in ((0.8, 0), (1.25, 2.4))], [(red, cream)[i % 2] for i in range(12)])
    dice = random.Random(2)
    for i in range(34):
        x, y = dice.uniform(-1.05, 1.05), dice.uniform(-1.05, 1.05)
        z = 2.45 + 0.75 * (1 - max(abs(x), abs(y)) / 1.15)
        if i > 27:
            a = dice.uniform(0, 6.28)
            x, y, z = 1.7 * cos(a) * dice.uniform(0.8, 1.2), 1.7 * sin(a), 0.12
        v.ball((x, y, z), dice.uniform(0.24, 0.36), cream if i % 3 else trim, n=6)
    c.loft([[(*p, z) for p in ((-r, -r), (r, -r), (r, r), (-r, r))] for r, z in ((0.85, -0.2), (1.25, 2.8))], red)
    static("Popcorn", v, c)


# ---------------------------------------------------------------- the arena

def ruff_at(a, r=19.5):
    """a degrees, counterclockwise from +x"""
    return r * cos(radians(a)), MID + r * sin(radians(a))


def layout():
    arena = k.arena(deep=7.5)

    def put(name, *args, **kw):
        arena.put("ClownBite_" + name, *args, **kw)
    lengths = {}

    def link(name, a, b, wide, mats, z=LIP):
        """A bridge between two places on the edges"""
        long = hypot(b[0] - a[0], b[1] - a[1])
        if name not in lengths:
            bridge(name, long, wide, mats)
            lengths[name] = long
        assert abs(lengths[name] - long) < 0.05, name
        put(name, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z, turn=degrees(atan2(b[1] - a[1], b[0] - a[0])))
        for p, q in ((a, b), (b, a)):
            stick("Gum" if wide == 6.0 else "GumWide", p[0], p[1], degrees(atan2(p[1] - q[1], p[0] - q[0])), z=0.015 if "Short" in name else 0.0)

    def stick(name, x, y, turn, z=0.0):
        put(name, x, y, z, turn=turn, solid=False)

    def toward(a, b, far):
        d = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        return a[0] + d.x * far, a[1] + d.y * far
    put("Jaw", 0, 0)
    put("Tongue", 0, 0)
    put("Plaza", 0, PLAZA_AT)
    put("Backstage", 0, STAGE_AT)
    for s in (-1, 1):
        hand, south, north = (s * HAND[0], HAND[1]), (s * SOUTH[0], SOUTH[1]), (s * NORTH[0], NORTH[1])
        put("TrayEast" if s > 0 else "TrayWest", *hand)
        put("LandingGlove" if s > 0 else "LandingSouth", *south)
        put("LandingNorth", *north)
        gate = (s * 17.6, -39.0)
        link("PianoBridge", gate, toward(south, gate, SOUTH_R - 0.7), 6.0, "piano")
        link("HandBridge", toward(south, hand, SOUTH_R - 0.7), toward(hand, south, TRAY - 0.7), 6.0, (wood_violet, wood_violet, wood_green))
        gate = (s * 13.6, 47.8)
        link("LongBridge", gate, toward(north, gate, NORTH_R - 0.7), 6.0, (wood_green, wood_green, wood_violet))
        x = s * NORTH[0]
        if s > 0:
            link("NorthBridge", (x, NORTH[1] - NORTH_R + 0.7), (x, HAND[1] + TRAY - 0.7), 6.0, (wood_violet, wood_violet, wood_green))
        else:
            link("ShortBridge", (x, NORTH[1] - NORTH_R + 0.7), (x, TEETH_AT[1] + 1.75), 6.0, (wood_violet, wood_violet, wood_green))
            link("ShortBridgeB", (x, TEETH_AT[1] - 8.75), (x, HAND[1] + TRAY - 0.7), 6.0, (wood_violet, wood_violet, wood_green))
        put("Dock", s * DOCK_IN, HAND[1], LIP, turn=0 if s > 0 else 180)
        put("Dock", s * DOCK_OUT, HAND[1], LIP, turn=180 if s > 0 else 0)
        for x, turn in ((DOCK_IN - 4.6, 180 if s > 0 else 0), (DOCK_OUT + 4.6, 0 if s > 0 else 180)):  # the cradle of the drum lies higher
            stick("GumDock", s * x, HAND[1], turn, z=0.0 if s > 0 else 0.035)
    put("Cradle", -DOCK_IN, HAND[1], LIP)
    put("Cradle", -DOCK_OUT, HAND[1], LIP, turn=180)
    link("NeckBridge", (0, MID + RING - 0.7), (0, STAGE_AT - STAGE[1] / 2 + 0.7), 7.0, (cream, wood_violet))
    put("Chatter", *TEETH_AT)
    q = radians(-45)
    put("JackBox", SOUTH[0] + (SOUTH_R + 0.5) * cos(q), SOUTH[1] + (SOUTH_R + 0.5) * sin(q), turn=135)
    put("Arch", 0, PLAZA_AT - 12.2)
    for y, t in ((-1.9, 65), (9.9, 115)):
        put("Mirror", 38.9, y, turn=t)
    for x, y, t in ((-17.0, -33.0, 40), (17.0, -33.0, 140), (-16.6, -50.6, -40), (16.6, -50.6, 220), (13.4, 54.6, 225), (-13.4, 54.6, -45), (50.0, 40.6, 210), (-50.0, 40.6, -30), (-40.6, -34.8, 40), (51.5, 11.6, 230), (-51.5, 11.6, -50), (-37.2, -4.2, 0)):
        put("Lamp", x, y, turn=t)
    put("Booth", -8.2, 54.0)
    for x, y, t in ((-41.0, -28.0, 0), (47.6, 43.0, 0), (12.6, -53.0, 30)):
        put("Balloons", x, y, turn=t)
    for x, y, t in ((8.6, 55.0, 0), (-47.7, 40.8, 20)):
        put("Popcorn", x, y, turn=t)
    for x, y, t in ((41.6, 43.0, 10), (4.6, 55.2, 0), (-32.5, -36.6, 30), (-41.2, 42.8, -10), (-12.6, -53.0, 0)):
        put("Lolly", x, y, turn=t)

    for x, y, z in ((0, 11, ROAD), (0, 30.5, 0), (*ruff_at(8), 0), (*ruff_at(172), 0), (-9.5, -44.5, 0), (9.5, -44.5, 0), (HAND[0] + 1, HAND[1], 0), (-HAND[0] - 1, HAND[1], 0),
                    (0, 49.2, 0), (-SOUTH[0], SOUTH[1], 0), (NORTH[0], NORTH[1], 0), (-NORTH[0], NORTH[1], 0)):
        arena.goal(x, y, z)
    for x, y, t in ((-6, -50, 90), (6, -50, 90), (-13.5, -44, 60), (13.5, -44, 120), (-11, -36, 60), (11, -36, 120), (HAND[0] + 3.5, HAND[1] - 5, 150), (HAND[0] + 3.5, HAND[1] + 5, 210), (-HAND[0] - 3.5, HAND[1] - 5, 30), (-HAND[0] - 3.5, HAND[1] + 5, -30),
                    (-5.5, 47.5, -60), (5.5, 47.5, 240), (*ruff_at(50), 140), (*ruff_at(130), 40), (NORTH[0] - 1, NORTH[1] + 1.5, 200), (-SOUTH[0], SOUTH[1] - 2.5, 60)):
        arena.spawn(x, y, t)

    warm, green, purple, fire = (1.0, 0.72, 0.42), (0.45, 1.0, 0.4), (0.72, 0.4, 1.0), (1.0, 0.42, 0.18)
    for x, y, z, color, bright, radius in (
            (0, -44, 13, warm, 11, 40), (-24, -30, 11, warm, 9, 36), (24, -30, 11, warm, 9, 36), (0, -24, 15, warm, 12, 42), (-12, -16, 5, fire, 9, 34), (12, -16, 5, fire, 9, 34),
            (-HAND[0], 2, 12, warm, 10, 38), (HAND[0], 2, 12, purple, 11, 38), (-26, 14, 10, warm, 9, 34), (26, 14, 10, warm, 9, 34), (-45, 32, 11, warm, 10, 36), (45, 32, 11, warm, 10, 36),
            (0, 44, 11, warm, 10, 38), (0, 12, 3.6, fire, 8, 18), (-22, -22, 30, purple, 9, 50), (22, -22, 30, green, 9, 50), (0, -10, -12, green, 9, 45), (38, -33, 10, fire, 9, 32)):
        arena.light(x, y, z, color, bright, radius)

    parts = [
        dict(type="snap", model="sumo_clown_head", position=kit.world(*HINGE), heading=0, **{"from": -OPEN, "to": 0}, windup=4.5, phase=0, wait=3.6, warn=1.6, out=0.9, hold=1.1, back=1.8, reach=26, warnSound="laugh", hitSound="bite",
             crush={"from": kit.world(-LANE, -6.4, -0.5), "to": kit.world(LANE, 1.0, 4.0), "row": [kit.world(*around_head(a, 0.915))[:2] for a in range(-24, 25, 8)]}),
        dict(type="snap", model="sumo_clown_teeth", position=kit.world(*TEETH_AT, TEETH_Z), heading=0, **{"from": -30, "to": 0}, windup=5, phase=0.5, wait=1.6, warn=1.0, out=0.5, hold=0.3, back=0.8, reach=8, warnSound="creak", hitSound="bite",
             crush={"from": kit.world(TEETH_AT[0] - LANE_T, TEETH_AT[1] - 10.0, -0.5), "to": kit.world(TEETH_AT[0] + LANE_T, TEETH_AT[1] - 3.9, 2.6),
                    "row": [kit.world(TEETH_AT[0] + horseshoe(a, 1.02)[0], TEETH_AT[1] + horseshoe(a, 1.02)[1])[:2] for a in (-34, -17, 0, 17, 34)]}),
        dict(type="punch", model="sumo_clown_glove", position=kit.world(SOUTH[0] + (SOUTH_R - 0.6) * cos(q), SOUTH[1] + (SOUTH_R - 0.6) * sin(q), GLOVE_Z), heading=135, travel=GLOVE_TRAVEL, windup=0.6, wait=2.2, warn=1.2, out=1.4, hold=0.4, back=2.4, phase=1.5,
             reach=4, warnSound="laugh", hitSound="boing"),
        dict(type="roll", model="sumo_clown_drum", position=kit.world(-(DOCK_IN + DOCK_OUT) / 2, HAND[1], LIP + kit.drum_rise(DRUM) - DRUM), heading=0, startAngle=0, speedStart=0.25, speedEnd=0.4, speedUpTime=120, reach=7),
        dict(type="swing", model="sumo_clown_mirror", position=kit.world((DOCK_IN + DOCK_OUT) / 2, HAND[1], LIP), heading=0, angle=13, period=6.5, phase=0, reach=7),
    ]
    k.save(arena, parts, safezone=40, environment={"theme": "spooky"})


def main():
    head()
    jaw()
    tongue()
    chatter()
    glove()
    jack_box()
    drum()
    mirror_floor()
    spiral_plaza()
    arch()
    tray("TrayEast", 1)
    tray("TrayWest", -1)
    landing("LandingSouth", SOUTH_R, tiles, (teal, cream, orange))
    landing("LandingGlove", SOUTH_R, tiles, (red, cream, violet), lane=135)
    landing("LandingNorth", NORTH_R, spiral, (orange, violet, cream))
    backstage()
    docks()
    for name, wide in (("Gum", 6.0), ("GumWide", 7.0), ("GumDock", 9.4)):
        chewing_gum(name, wide)
    dressing()
    layout()


main()
