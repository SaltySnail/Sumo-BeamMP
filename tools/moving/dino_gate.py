"""Makes the arena DinoGate: the great gates of a dinosaur park at night, with a tyrannosaur leaning over the electric fence.

Run from the repo root: blender -b --factory-startup --python tools/moving/dino_gate.py

                 lookout (z 7)  L L L # #    #  the long-neck's harness platform, a lift from the paddock up to the lookout
                                R     P P P P P P P P P P P P        P  paddock, mud, z 0, x -38..34, y 6..46
                                R  W  P P P P P P P P P P P P   N N  N  the maintenance road comes down into the paddock
                                R     P P P P P P P P P P P P   r    r  road on a slope, up to z 3 over the moat
                                R W W P P P P P P P   (T-rex) .   r  W  connectors, z 0
               jeep swings here     B          G                  r  B  planked bridge over the moat, a tour jeep swings across it
                ~~~~~~~ wall ~~~~ B ~~~~ [post]gate[post] ~~ fence ~~  r  G  the gate: two leaves part sideways into the posts
                                  B   S S S S S S S S S S S    S S   S  plaza, tarmac, z 0, x -34..34, y -44..-6
                                      S S S S S S S S S S S S S
Five parts that cars touch:
    the two gate leaves (slides): part into the posts and close again, 13 m high, 14 m open, 5 m left between their padded edges when closed,
        so nobody is ever squeezed. A siren warns before they close
    the tyrant (snap): 18 m high, rears up and roars, then her open jaws come down over the fence onto a painted target on the plaza, whoever is under it is out
    the long-neck's harness platform (lift): from the paddock up to the treetop lookout and down again
    a tour jeep hanging from a cable in a giant tree (swing): sweeps across the planked bridge
The short way between plaza and paddock is the gate, the others are the bridge under the jeep and the maintenance road, which is safe.
"""
import sys
from math import atan2, cos, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bmesh  # noqa: E402
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, cloud, noise, rbox, tint  # noqa: E402

A = "DinoGate_"
k = kit.Kit("DinoGate")
rng = np.random.default_rng(1993)

PLAZA_X, PLAZA_Y0, PLAZA_Y1 = 34.0, -44.0, -6.0  # m, the plaza: x -34..34
PAD_X0, PAD_X1, PAD_Y0, PAD_Y1 = -38.0, 34.0, 6.0, 46.0  # the paddock
NOTCH_X, NOTCH_Y = 12.0, 14.0  # east of NOTCH_X the paddock begins at NOTCH_Y: room for the tyrant's legs
GATE = 7.0  # m, half the width of the passage, and where the posts begin
POST_X1, POST_Y = 16.0, 2.5  # the posts reach to x 16, and y -2.5..2.5
LEAF_IN, LEAF_W, LEAF_T, LEAF_UP, LEAF_H = 3.25, 7.0, 1.2, 0.08, 13.4  # m: a closed leaf's inner edge, its width, thickness, height above the floor
LEAF_TRAVEL = GATE - LEAF_IN  # open, its edge is level with the post
SLOT_Y, SLOT_TOP, SLOT_BACK = 0.9, 14.5, 14.6  # the slot in a post the leaf slides into
POST_TOP = 22.0
BEAM_Z = (17.4, 21.6)  # the crossbeam with the sign
BRIDGE_X = (-34.0, -26.0)
ROAD_X, ROAD_UP = (40.0, 48.0), 3.0  # the maintenance road, and how high it crosses the moat
LOOK_UP = 7.0  # the treetop lookout
LOOK = (-52.0, -38.0, 48.0, 58.0)
RAMP_W = (-52.0, -44.0)  # the ramp up to the lookout, from y 12 to 48
LIFT_X, LIFT_Y, LIFT_HALF = PAD_X0 + kit.SEAM + 4.0, PAD_Y1 + kit.SEAM + 4.0, 4.0  # the middle of the platform, 8 x 8 m
LIFT_DEEP = 8.0
NECK = (-30.0, 59.8)  # the long-neck's neck rises here
NECK_TOP = (10.2, 29.4)  # m its top is in front of that, and how high
FALLS = (3.0, 98.0, 31.0)  # the waterfall, seen through the gate, and its height
WALL_Y, WALL_TOP, FENCE_TOP = 0.75, 4.5, 11.0
WALLS = ((-20.0, -POST_X1), (POST_X1, 34.0))
HINGE = (22.0, -1.0, 12.5)  # the tyrant's neck turns here
TARGET = (22.0, -10.6)  # where its jaws come down
JEEP_PIVOT = (-30.0, 0.0, 14.0)
JEEP_LOW = 13.55  # m from the pivot down to the jeep's nose
DEEP = 3.0  # m, how thick the fixed floors are as collision


def d(v):
    return radians(v)


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# ---------------------------------------------------------------- textures and materials: 7 pictures

def flat(v, steps=28):
    return np.round(np.clip(v, 0, 1) * steps) / steps


def cells(count):
    """Seamless cells: the distance to the edge between the two closest of count points, 0 on the cracks"""
    first, second = np.full((512, 512), 9.0), np.full((512, 512), 9.0)
    wx, wy = X + 0.02 * (cloud(6) - 0.5), Y + 0.02 * (cloud(6) - 0.5)
    for px, py in rng.random((count, 2)):
        q = np.hypot((wx - px + 0.5) % 1 - 0.5, (wy - py + 0.5) % 1 - 0.5)
        second = np.where(q < first, first, np.minimum(second, q))
        first = np.minimum(first, q)
    return second - first


def tarmac():
    """Asphalt with light grit, patches and a few cracks"""
    grit = noise(256) * 0.3 + noise(128) * 0.7
    patch = cloud(3)
    crack = np.clip(cells(5) * 260, 0, 1)
    value = (0.42 + 0.2 * grit + 0.16 * patch) * (0.82 + 0.18 * crack)
    rgb = tint(value, (1.0, 0.98, 0.95))
    rgb = looks.mix(rgb, (0.75, 0.73, 0.68), (noise(128) > 0.8) * 0.3)
    return flat(rgb, 20), noise(64) * 0.35 + noise(128) * 0.25 + crack * 0.3


def mud():
    """Mud with tufts of grass and wet ruts"""
    rgb, h = looks.ground((0.42, 0.31, 0.2), (0.24, 0.36, 0.1), 0.42)
    wet = np.clip((cloud(4) - 0.62) * 6, 0, 1)
    return flat(looks.mix(rgb, (0.16, 0.12, 0.08), wet * 0.7), 40), h * (1 - 0.6 * wet)


def normal(name, height, strength):
    """Like k.normal, in few steps: a third of the file"""
    dx, dy = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength, (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    return k.texture(name + "_nm", flat(n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5, 15))


def skin():
    """The hide of both dinosaurs, tinted by the material: once around the body from left to right with the belly at both sides and the back
    in the middle, pebbly scales, a pale belly and dark stripes that run down from the back. Seamless along the body"""
    c = cells(520)
    bump = np.clip(c * 42, 0, 1) ** 0.6
    back = 1 - np.abs(X - 0.5) * 2 + 0.12 * (cloud(5) - 0.5)
    rgb = looks.mix(tint(1.0, (0.97, 0.88, 0.68)), (0.8, 0.52, 0.27), np.clip((back - 0.22) * 6, 0, 1))
    rgb = looks.mix(rgb, (0.55, 0.32, 0.15), np.clip((back - 0.62) * 3, 0, 1))
    wave = np.sin(2 * pi * (Y * 6 + 0.5 * (cloud(3) - 0.5) + 0.35 * np.sin(2 * pi * X)))
    rgb = looks.mix(rgb, (0.17, 0.09, 0.05), np.clip((wave + (back - 0.95) * 1.5) * 4, 0, 1) * 0.92)
    return flat(rgb * ((0.62 + 0.38 * bump) * (0.88 + 0.24 * cloud(4)))[..., None], 18)


rgb, height = tarmac()
TARMAC, TARMAC_NM = k.texture("tarmac", rgb), normal("tarmac", height, 2.4)
rgb, height = mud()
MUD, MUD_NM = k.texture("mud", rgb), normal("mud", height, 3.0)
rgb, height = looks.planks((0.68, 0.48, 0.29), count=6, worn=0.3)
PLANKS, PLANKS_NM = k.texture("planks", flat(rgb, 40)), normal("planks", height, 3.0)
SKIN = k.texture("skin", skin())

tarmac_ = k.material("tarmac", (0.8, 0.8, 0.84), texture=TARMAC, normal=TARMAC_NM, rough=0.85)
concrete = k.material("concrete", (0.95, 0.92, 0.86), texture=TARMAC, normal=TARMAC_NM, rough=0.8)
grey = k.material("grey", (0.5, 0.49, 0.47), texture=TARMAC, normal=TARMAC_NM, rough=0.85)
mud_ = k.material("mud", (0.95, 0.9, 0.85), texture=MUD, normal=MUD_NM, rough=0.95)
earth = k.material("earth", (0.42, 0.33, 0.25), texture=MUD, normal=MUD_NM, rough=0.95)
wood = k.material("wood", (0.95, 0.9, 0.85), texture=PLANKS, normal=PLANKS_NM, rough=0.8)
darkwood = k.material("darkwood", (0.45, 0.36, 0.28), texture=PLANKS, normal=PLANKS_NM, rough=0.85)
bark = k.material("bark", (0.36, 0.26, 0.18), texture=MUD, normal=MUD_NM, rough=0.95)
trim = k.material("trim", (0.95, 0.68, 0.05), rough=0.4, glow=(0.22, 0.14, 0.0))
black = k.material("black", (0.03, 0.03, 0.03), rough=0.5)
steel = k.material("steel", (0.24, 0.25, 0.27), rough=0.4, metal=0.7)
chrome = k.material("chrome", (0.85, 0.86, 0.88), rough=0.15, metal=0.9)
rex = k.material("rex", (0.9, 0.88, 0.8), texture=SKIN, normal=MUD_NM, rough=0.55)
rexjaw = k.material("rexjaw", (0.95, 0.8, 0.66), texture=SKIN, normal=MUD_NM, rough=0.55)
hide = k.material("hide", (0.42, 0.22, 0.09), normal=MUD_NM, rough=0.6)
rexdark = k.material("rexdark", (0.1, 0.05, 0.025), normal=MUD_NM, rough=0.6)
neckskin = k.material("neckskin", (0.62, 0.95, 0.88), texture=SKIN, normal=MUD_NM, rough=0.65)
hidegreen = k.material("hidegreen", (0.24, 0.3, 0.2), normal=MUD_NM, rough=0.65)
teeth = k.material("teeth", (0.93, 0.89, 0.76), rough=0.3)
mouth = k.material("mouth", (0.42, 0.04, 0.04), rough=0.35, glow=(0.08, 0.0, 0.0))
tongue = k.material("tongue", (0.75, 0.2, 0.2), rough=0.3, glow=(0.07, 0.01, 0.01))
cheek = k.material("cheek", (0.45, 0.1, 0.07), rough=0.5)
bone = k.material("bone", (0.85, 0.78, 0.6), normal=MUD_NM, rough=0.6, glow=(0.05, 0.04, 0.02))
stone_ = k.material("stone", (0.82, 0.76, 0.66), texture=TARMAC, normal=TARMAC_NM, rough=0.9)
stonelight = k.material("stonelight", (1.0, 0.95, 0.84), texture=TARMAC, normal=TARMAC_NM, rough=0.9)
planklight = k.material("planklight", (1.0, 0.95, 0.88), texture=PLANKS, normal=PLANKS_NM, rough=0.8)
banner = k.material("banner", (0.55, 0.035, 0.025), rough=0.8, glow=(0.06, 0.003, 0.002))
flood = k.material("flood", (1.0, 0.97, 0.88), rough=0.3, glow=(1.0, 0.95, 0.85))
grass = k.material("grass", (0.55, 1.0, 0.38), texture=MUD, normal=MUD_NM, rough=0.95, glow=(0.012, 0.022, 0.006))
earthgrass = k.material("earthgrass", (0.9, 1.0, 0.65), texture=MUD, normal=MUD_NM, rough=0.95)
falls = k.material("falls", (0.5, 0.75, 0.85), normal=MUD_NM, rough=0.15, glow=(0.12, 0.2, 0.24), scroll=(0.0, 1.0, 0.45))
foam = k.material("foam", (0.9, 0.96, 1.0), rough=0.8, glow=(0.3, 0.36, 0.4))
eye = k.material("eye", (1.0, 0.7, 0.1), rough=0.2, glow=(1.0, 0.62, 0.06))
calm = k.material("calm", (0.05, 0.04, 0.03), rough=0.1, metal=0.3)
leaf = k.material("leaf", (0.13, 0.38, 0.08), rough=0.7, glow=(0.008, 0.026, 0.004))
leaflight = k.material("leaflight", (0.36, 0.66, 0.13), rough=0.65, glow=(0.012, 0.025, 0.003))
jungle = k.material("jungle", (0.05, 0.17, 0.045), normal=MUD_NM, rough=0.95)
rock = k.material("rock", (0.95, 0.9, 0.84), texture=TARMAC, normal=MUD_NM, rough=0.95, glow=(0.012, 0.012, 0.014))
water = k.material("water", (0.06, 0.24, 0.26), normal=MUD_NM, rough=0.05, metal=0.4, glow=(0.0, 0.04, 0.05), scroll=(0.6, 0.3, 0.03))
puddle = k.material("puddle", (0.12, 0.13, 0.12), normal=MUD_NM, rough=0.05, metal=0.5, scroll=(0.3, 0.6, 0.02))
flame = k.material("flame", (1.0, 0.45, 0.08), rough=1.0, glow=(1.0, 0.42, 0.05))
core = k.material("core", (1.0, 0.85, 0.45), rough=1.0, glow=(1.0, 0.8, 0.35))
lamp = k.material("lamp", (1.0, 0.82, 0.2), rough=0.3, glow=(1.0, 0.75, 0.12))
redlamp = k.material("redlamp", (1.0, 0.1, 0.05), rough=0.3, glow=(1.0, 0.08, 0.03))
window = k.material("window", (1.0, 0.75, 0.42), rough=0.3, glow=(0.85, 0.55, 0.25))
beam = k.material("beam", (0.9, 0.95, 1.0), rough=1.0, glow=(0.35, 0.38, 0.42), opacity=0.09)
letter = k.material("letter", (1.0, 0.88, 0.6), rough=0.4, glow=(0.95, 0.7, 0.35))
cream = k.material("cream", (0.86, 0.8, 0.64), rough=0.45)
stripe = k.material("stripe", (0.78, 0.07, 0.04), rough=0.4)
orange = k.material("orange", (0.95, 0.42, 0.04), rough=0.4)
glass = k.material("glass", (0.05, 0.07, 0.08), rough=0.05, metal=0.5)
white = k.material("white", (0.88, 0.88, 0.84), rough=0.5)
red = k.material("red", (0.75, 0.07, 0.04), rough=0.5)
rope = k.material("rope", (0.6, 0.5, 0.32), rough=0.9)
leather = k.material("leather", (0.32, 0.18, 0.09), rough=0.7)
olive = k.material("olive", (0.17, 0.24, 0.14), rough=0.45, metal=0.3)
blur = k.material("blur", (0.3, 0.32, 0.3), rough=1.0, opacity=0.25)
goatfur = k.material("goatfur", (0.85, 0.82, 0.74), texture=MUD, rough=0.95)
brass = k.material("brass", (0.85, 0.62, 0.22), rough=0.3, metal=0.9)
ptero = k.material("ptero", (0.7, 0.5, 0.42), texture=SKIN, rough=0.8)


# ---------------------------------------------------------------- helpers

def corners(outline, ds):
    """Per corner i of an outline (counterclockwise): where edge i starts and edge i-1 ends once every edge moved ds[i] inwards"""
    n = len(outline)
    starts, ends = [None] * n, [None] * n
    for i in range(n):
        a, b, c = (Vector(outline[j % n]) for j in (i - 1, i, i + 1))
        u, w = (b - a).normalized(), (c - b).normalized()
        nu, nw = Vector((-u.y, u.x)), Vector((-w.y, w.x))
        p1, p2 = b + nu * ds[i - 1], b + nw * ds[i]
        cross = u.x * w.y - u.y * w.x
        if abs(cross) < 1e-6:
            ends[i - 1], starts[i] = p1, p2
        else:
            q = p2 - p1
            ends[i - 1] = starts[i] = p1 + u * ((q.x * w.y - q.y * w.x) / cross)
    return starts, ends


def deck(v, outline, trims, top, floor, side, edge=trim, deep=2.6, taper=1.8, band=0.28, width=0.4, uv=6.0):
    """A floor of any outline (counterclockwise) with a trim along the edges one can fall off (trims: per edge), none where it joins
    another floor, and an underside that narrows. Only for the looks: the collision is prism()"""
    n = len(outline)
    starts, ends = corners(outline, [width if t else 0.0 for t in trims])
    inner = []
    for i in range(n):
        for p in (starts[i], ends[i]):
            if not inner or (p - inner[-1]).length > 1e-4:
                inner.append(p)
    if (inner[0] - inner[-1]).length < 1e-4:
        inner.pop()
    verts = []

    def add(p, z):
        verts.append((p[0], p[1], z))
        return len(verts) - 1

    def find(p):
        return min(range(len(inner)), key=lambda i: (inner[i] - p).length) + first
    tops = [add(p, top) for p in outline]
    bands = [add(p, top - band) for p in outline]
    low, _ = corners(outline, [taper] * n)
    bottom = [add(p, top - deep) for p in low]
    first = len(verts)
    for p in inner:
        add(p, top)
    faces, mats = [tuple(range(first, first + len(inner)))], [floor]
    for i in range(n):
        j = (i + 1) % n
        if trims[i]:
            faces.append((tops[i], tops[j], find(ends[i]), find(starts[i])))
            mats.append(edge)
        faces.append((tops[i], bands[i], bands[j], tops[j]))
        mats.append(edge if trims[i] else side)
        faces.append((bands[i], bottom[i], bottom[j], bands[j]))
        mats.append(side)
    faces.append(tuple(reversed(bottom)))
    mats.append(side)
    v.add(verts, faces, mats, uv=uv)


def prism(c, outline, top, mat, deep=DEEP):
    looks.plate(c, outline, top, deep, mat)


def profile(length, rise, ease):
    """(m along, height) of a slope that starts and ends level, with its steepest part in the middle"""
    s = rise / (length - ease)
    out = []
    count = int(length / 0.75) + 1
    for i in range(count + 1):
        u = length * i / count
        if u < ease:
            z = s * u * u / (2 * ease)
        elif u > length - ease:
            z = rise - s * (length - u) ** 2 / (2 * ease)
        else:
            z = s * ease / 2 + s * (u - ease)
        out.append((u, z))
    return out, s


def strip(m, cols, rows, mats, side, deep, taper=0.0):
    """A slope along y between the floors at its ends: cols are the x of its lines along, mats the material between two of them,
    rows (y, z) from south to north. Its ends are open to the floors it joins"""
    w = len(cols)
    per = w + 2
    verts = []
    for y, z in rows:
        verts += [(x, y, z) for x in cols] + [(cols[0] + taper, y, z - deep), (cols[-1] - taper, y, z - deep)]
    faces, names = [], []
    for r in range(len(rows) - 1):
        a, b = per * r, per * (r + 1)
        for c in range(w - 1):
            faces.append((a + c, a + c + 1, b + c + 1, b + c))
            names.append(mats[c])
        faces += [(a + w - 1, a + w + 1, b + w + 1, b + w - 1), (a, b, b + w, a + w), (a + w, b + w, b + w + 1, a + w + 1)]
        names += [side, side, side]
    a, b = 0, per * (len(rows) - 1)
    faces.append((a, a + w, a + w + 1, *range(a + w - 1, a, -1)))
    faces.append((*range(b, b + w), b + w + 1, b + w))
    names += [side, side]
    m.add(verts, faces, names, uv=6.0)


def decal(m, outline, mat, z=0.009, uv=4.0):
    """Paint on a floor at z 0, 9 mm above it: no wheel feels it and it doesn't flicker"""
    looks.plate(m, outline, z, 0.06, mat, uv=uv)


def ellipse(cx, cy, rx, ry, n=16, turn=0.0):
    c, s = cos(turn), sin(turn)
    return [(cx + rx * cos(2 * pi * i / n) * c - ry * sin(2 * pi * i / n) * s, cy + rx * cos(2 * pi * i / n) * s + ry * sin(2 * pi * i / n) * c) for i in range(n)]


def footprint(m, x, y, turn, size, mat, z=0.009):
    """A three-toed print: heel and toes, pointing to turn (radians)"""
    def p(u, w):
        return (x + u * cos(turn) - w * sin(turn), y + u * sin(turn) + w * cos(turn))
    decal(m, ellipse(*p(0, 0), size * 0.55, size * 0.45, 12, turn), mat, z)
    for a in (-0.55, 0.0, 0.55):
        tip = (size * 1.55 * cos(a), size * 1.55 * sin(a))
        base_l, base_r = (size * 0.3 * cos(a + 0.9), size * 0.3 * sin(a + 0.9)), (size * 0.3 * cos(a - 0.9), size * 0.3 * sin(a - 0.9))
        decal(m, [p(*base_r), p(*tip), p(*base_l)], mat, z)


def column(m, x0, x1, y0, y1, z0, z1, mat, cell=2.4):
    """A box for the collision of a prop, its sides cut so no edge is longer than cell"""
    nx, ny, nz = (max(1, int((b - a) / cell + 0.999)) for a, b in ((x0, x1), (y0, y1), (z0, z1)))
    ring = [(x0 + (x1 - x0) * i / nx, y0) for i in range(nx)] + [(x1, y0 + (y1 - y0) * j / ny) for j in range(ny)]
    ring += [(x1 - (x1 - x0) * i / nx, y1) for i in range(nx)] + [(x0, y1 - (y1 - y0) * j / ny) for j in range(ny)]
    m.loft([[(x, y, z0 + (z1 - z0) * h / nz) for x, y in ring] for h in range(nz + 1)], mat)


def bump(count, size):
    """A smooth random function of a place, about -1..1"""
    ways, shifts = rng.normal(size=(count, 3)) / size, rng.random(count) * 2 * pi
    return lambda p: float(np.sin(ways @ np.array(tuple(p)) + shifts).sum()) / sqrt(count) * 0.8


def lump(m, center, size, mat, detail=2, rough=0.15, matrix=None):
    """A rock, a bush or a crown of leaves: a ball with bumps"""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    f, g = bump(6, 0.8), bump(6, 0.3)
    verts = [v.co * (1 + rough * f(v.co) + rough * 0.4 * g(v.co)) for v in bm.verts]
    faces = [tuple(v.index for v in q.verts) for q in bm.faces]
    bm.free()
    m.add(verts, faces, mat, uv=4.0, matrix=(matrix or M()) @ T(center) @ M.Diagonal((*size, 1)))


def leaf_shape(m, foot, a, long, wide, up, mat, fold=0.2, parts=2, matrix=None):
    """One leaf: a thin, pointed, closed shape that bends down. up: degrees it starts upwards"""
    q = (matrix or M()) @ T(foot) @ R(a, 4, "Z")
    rings, x, z, tilt = [], 0.0, 0.0, up
    for i in range(parts + 2):
        t = i / (parts + 1)
        w = max(0.02, wide / 2 * sin(pi * min(1, 0.12 + 0.88 * t)))
        rings.append([(x, -w, z - fold * w), (x, 0, z - 0.03), (x, w, z - fold * w), (x, 0, z + 0.03)])
        x, z = x + long / (parts + 1) * cos(d(tilt)), z + long / (parts + 1) * sin(d(tilt))
        tilt -= 80 / (parts + 1)
    m.loft(rings, mat, matrix=q)


def body(m, rings, mat, matrix=None, n=12):
    """A body lofted through cross sections (x, y, z of the middle, half width, half height) along whatever way they go"""
    out = []
    for x, y, z, w, h in rings:
        out.append([(x + w * cos(2 * pi * i / n), y, z + h * sin(2 * pi * i / n)) for i in range(n)])
    m.loft(out, mat, matrix=matrix)


def smooth(points, step):
    """More points on a curve through points (tuples of any length), about step m apart, measured in their first two numbers"""
    pts = [np.array(p, float) for p in points]
    out = []
    for i in range(len(pts) - 1):
        a, b, c, e = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        count = max(1, round(float(np.hypot(*(c - b)[:2])) / step))
        for q in range(count):
            t = q / count
            p = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3)
            p[2:] = np.maximum(p[2:], 0.02)
            out.append(p)
    return out + [pts[-1]]


def flesh(m, spine, mat, up=1, n=22, step=0.9, power=1.0, matrix=None, long=9.0, v0=0.0, pale=()):
    """A body, neck, tail, leg or skull: rings along a spine of (y, z, half width, height above it, depth below it), dressed in the skin
    once around with its seam along the belly. up: 1 where the back is up when the spine runs to +y, -1 when it runs to -y.
    pale: (y from, y to), between these the pale belly narrows from all round to what the skin has"""
    pts = smooth(spine, step)
    verts, faces, uvs, along = [], [], [], v0
    vs = []
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        ty, tz = b[0] - a[0], b[1] - a[1]
        ln = hypot(ty, tz)
        ny, nz = -tz / ln * up, ty / ln * up
        if i:
            along += hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) / long
        vs.append(along)
        for k in range(n):
            t = 2 * pi * k / n
            s, c = sin(t), -cos(t)
            s, c = abs(s) ** power * (1 if s >= 0 else -1), abs(c) ** power * (1 if c >= 0 else -1)
            h = c * (p[3] if c > 0 else p[4])
            verts.append((p[2] * s, p[0] + ny * h, p[1] + nz * h))
    def u(r, k):
        f = 0.2 + 0.8 * min(1, max(0, (pts[r][0] - pale[0]) / (pale[1] - pale[0]))) if pale else 1
        return k / n * f
    for r in range(len(pts) - 1):
        for k in range(n):
            j = (k + 1) % n
            faces.append((r * n + k, r * n + j, (r + 1) * n + j, (r + 1) * n + k))
            if pale and k >= n // 2:  # the other side, mirrored, so no picture is squeezed into the seam
                uvs.append([(u(q, n - i), vs[q]) for q, i in ((r, k), (r, k + 1), (r + 1, k + 1), (r + 1, k))])
            else:
                uvs.append([(u(q, i), vs[q]) for q, i in ((r, k), (r, k + 1), (r + 1, k + 1), (r + 1, k))])
    faces += [tuple(range(n))[::-1], tuple(range((len(pts) - 1) * n, len(pts) * n))]
    uvs += [[(0.03, vs[0])] * n, [(0.03, vs[-1])] * n]
    m.add(verts, faces, mat, uvs=uvs, matrix=matrix)
    return pts


def blade(m, foot, way, long, wide, mat, droop=0.25):
    """The cheapest leaf: a pointed diamond of 8 triangles that bends down at its tip"""
    f, w = Vector(foot), Vector(way).normalized()
    side = w.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 0.05 else Vector((1, 0, 0))
    n = side.cross(w).normalized()
    if n.z < 0:
        n = -n
    mid = f + w * long * 0.45
    tip = f + w * long * 0.95 - Vector((0, 0, droop * long))
    drop = n * wide * 0.16
    pts = [f, mid + side * wide / 2 - drop, tip, mid - side * wide / 2 - drop, mid + n * 0.05, mid - n * 0.05]
    m.add(pts, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)], mat, uv=4.0)


def crown(m, center, size, count, long, far=None):
    """A cloud of leaves: a dark core and big leaves all over it that hang down at its rim, light ones on top"""
    c = Vector(center)
    lump(m, center, tuple(0.8 * s for s in size), jungle, detail=1, rough=0.25)
    for i in range(count):
        z = 1 - 1.55 * (i + 0.5) / count
        a = i * 2.39996 + rng.random() * 0.5
        r = sqrt(max(0, 1 - z * z))
        o = Vector((r * cos(a), r * sin(a), z))
        p = c + Vector((o.x * size[0], o.y * size[1], o.z * size[2])) * (0.72 + 0.16 * rng.random())
        way = Vector((o.x, o.y, 0.5 * z + 0.12))
        if way.length < 0.35:
            way = Vector((cos(a), sin(a), 0.4))
        blade(m, p, way, long * (0.8 + 0.5 * rng.random()), long * 0.42, leaflight if z > 0.35 and i % 3 else leaf if z > -0.2 else jungle)
    if far:
        far.ball(center, 1.0, leaf, n=6, scale=size)


# ---------------------------------------------------------------- the floors: collision of all of them in one model, and what one sees

PLAZA = [(-PLAZA_X, PLAZA_Y0), (PLAZA_X, PLAZA_Y0), (PLAZA_X, -34.0), (PLAZA_X, -26.0), (PLAZA_X, PLAZA_Y1), (GATE, PLAZA_Y1), (-GATE, PLAZA_Y1),
         (BRIDGE_X[1], PLAZA_Y1), (BRIDGE_X[0], PLAZA_Y1)]
PLAZA_TRIM = [True, True, False, True, True, False, True, False, True]
PADDOCK = [(PAD_X0, PAD_Y0), (BRIDGE_X[0], PAD_Y0), (BRIDGE_X[1], PAD_Y0), (-GATE, PAD_Y0), (GATE, PAD_Y0), (NOTCH_X, PAD_Y0), (NOTCH_X, NOTCH_Y),
           (PAD_X1, NOTCH_Y), (PAD_X1, 26.0), (PAD_X1, 34.0), (PAD_X1, PAD_Y1), (PAD_X0, PAD_Y1), (PAD_X0, 12.0)]
PADDOCK_TRIM = [True, False, True, False, True, True, True, True, False, True, True, True, False]
PASSAGE = rect(-GATE, GATE, PLAZA_Y1, PAD_Y0)
PASSAGE_TRIM = [False, True, False, True]
BRIDGE = rect(*BRIDGE_X, PLAZA_Y1, PAD_Y0)
BRIDGE_TRIM = [False, True, False, True]
CONN_S = [(PLAZA_X, -34.0), (ROAD_X[0], -34.0), (ROAD_X[1], -34.0), (ROAD_X[1], -26.0), (ROAD_X[0], -26.0), (PLAZA_X, -26.0)]
CONN_S_TRIM = [True, True, True, False, True, False]
CONN_N = [(PAD_X1, 26.0), (ROAD_X[0], 26.0), (ROAD_X[1], 26.0), (ROAD_X[1], 34.0), (PAD_X1, 34.0)]
CONN_N_TRIM = [True, False, True, True, False]
CONN_W = [(RAMP_W[0], PAD_Y0), (PAD_X0, PAD_Y0), (PAD_X0, 12.0), (RAMP_W[1], 12.0), (RAMP_W[0], 12.0)]
CONN_W_TRIM = [True, False, True, False, True]
LOOKOUT = [(LOOK[0], LOOK[2]), (RAMP_W[1], LOOK[2]), (LOOK[1], LOOK[2]), (LOOK[1], LOOK[3]), (LOOK[0], LOOK[3])]
LOOKOUT_TRIM = [False, True, True, True, True]
ROAD_RAMP = 18.0  # m long, each of the two slopes of the road
LOOK_RAMP = (12.0, LOOK[2])


def road_rows():
    rows, slope = profile(ROAD_RAMP, ROAD_UP, 3.0)
    up = [(-26.0 + u, z) for u, z in rows]
    return up + [(-y, z) for y, z in reversed(up)], slope


def look_rows():
    rows, slope = profile(LOOK_RAMP[1] - LOOK_RAMP[0], LOOK_UP, 2.5)
    return [(LOOK_RAMP[0] + u, z) for u, z in rows], slope


def floors():
    v, c = Mesh(), Mesh()
    deck(v, PLAZA, PLAZA_TRIM, 0.0, tarmac_, grey, uv=6.0)
    deck(v, PADDOCK, PADDOCK_TRIM, 0.0, mud_, earth, uv=7.0)
    deck(v, PASSAGE, PASSAGE_TRIM, 0.0, concrete, grey, uv=5.0)
    deck(v, BRIDGE, BRIDGE_TRIM, 0.0, wood, darkwood, deep=1.2, taper=0.6, uv=4.0)
    for outline, trims in ((CONN_S, CONN_S_TRIM), (CONN_N, CONN_N_TRIM), (CONN_W, CONN_W_TRIM)):
        deck(v, outline, trims, 0.0, concrete, grey, uv=5.0)
    deck(v, LOOKOUT, LOOKOUT_TRIM, LOOK_UP, wood, darkwood, deep=1.6, taper=0.8, uv=4.0)
    rows, slope = road_rows()
    print(f"road: steepest {atan2(slope, 1) * 180 / pi:.1f} degrees")
    strip(v, [ROAD_X[0], ROAD_X[0] + 0.4, ROAD_X[1] - 0.4, ROAD_X[1]], rows, [trim, concrete, trim], grey, 2.0, 0.8)
    rows_l, slope = look_rows()
    print(f"lookout ramp: steepest {atan2(slope, 1) * 180 / pi:.1f} degrees")
    strip(v, [RAMP_W[0], RAMP_W[0] + 0.4, RAMP_W[1] - 0.4, RAMP_W[1]], rows_l, [trim, wood, trim], darkwood, 1.4, 0.6)
    for outline in (PLAZA, PADDOCK, PASSAGE, BRIDGE, CONN_S, CONN_N, CONN_W):
        prism(c, outline, 0.0, tarmac_)
    prism(c, LOOKOUT, LOOK_UP, wood)
    strip(c, list(ROAD_X), rows, [concrete], concrete, DEEP)
    strip(c, list(RAMP_W), rows_l, [wood], wood, DEEP)
    for outline, trims in ((PLAZA, PLAZA_TRIM), (PADDOCK, PADDOCK_TRIM), (PASSAGE, PASSAGE_TRIM), (BRIDGE, BRIDGE_TRIM), (CONN_S, CONN_S_TRIM), (CONN_N, CONN_N_TRIM), (CONN_W, CONN_W_TRIM)):
        rimlamps(v, outline, trims, 0.0)
    rimlamps(v, LOOKOUT, LOOKOUT_TRIM, LOOK_UP)
    paint(v)
    k.static(A + "Floors", v, c)


def rimlamps(v, outline, trims, top):
    """Yellow lamps in brackets below the trim of the open edges, out of the way of a car that slides over it"""
    n = len(outline)
    for i in range(n):
        a, b = Vector(outline[i]), Vector(outline[(i + 1) % n])
        if not trims[i] or (b - a).length < 3:
            continue
        way = (b - a).normalized()
        out = Vector((way.y, -way.x))
        count = round((b - a).length / 4.0)
        for q in range(count):
            p = a.lerp(b, (q + 0.5) / count) + out * 0.06
            v.box((p.x, p.y, top - 0.55), (0.16 + 0.36 * abs(way.x), 0.16 + 0.36 * abs(way.y), 0.2), lamp)


def paint(v):
    """Flush on the floors: road markings, the rail of the tour, the tyrant's target, stripes where the gate closes, footprints, ruts"""
    for x in range(-28, 29, 8):  # the plaza: a dashed line along the middle and parking bays at the south
        decal(v, rect(x - 2, x + 2, -25.15, -24.85), white)
    for x in (-30, -22, -14, 14, 22, 30):
        decal(v, rect(x - 0.12, x + 0.12, -43.5, -37.5), white)
    decal(v, rect(-31.0, 31.0, -36.1, -35.9), white)
    for s in (-1, 1):  # the rail of the tour, two steel lines, and the sleepers between them
        decal(v, rect(-32.0, 32.0, -20.0 + s * 0.75 - 0.06, -20.0 + s * 0.75 + 0.06), chrome)
    for x in range(-31, 32, 2):
        decal(v, rect(x - 0.15, x + 0.15, -21.05, -18.95), darkwood, z=0.006)
    for i, r in enumerate((4.0, 3.2, 2.4, 1.6, 0.8)):  # the target of the bite
        looks.annulus(v, max(0.05, r - 0.8), r, -0.05, 0.007 + 0.002 * (i % 2), red if i % 2 == 0 else white, n=40, matrix=T((*TARGET, 0)))
    for i in range(10):  # hazard stripes across the passage where the leaves close, slanted
        x = -6.6 + 1.32 * i
        decal(v, [(x, -1.0), (x + 0.66, -1.0), (x + 1.06, 1.0), (x + 0.4, 1.0)], trim if i % 2 == 0 else black)
    for i in range(7):  # the tyrant's prints, from the fence across the paddock
        footprint(v, 21.0 + (1.6 if i % 2 else -1.6), 16.5 + 4.6 * i, d(90 + (8 if i % 2 else -8)), 0.9, earth)
    for i in range(5):
        footprint(v, -4.0 + 4.2 * i, -30.0 + (1.4 if i % 2 else -1.4), d(8), 0.75, grey)
    for s in (-1, 1):  # ruts of the jeeps through the mud
        line = [(-30 + 3 * i, 20 + 6 * sin(i * 0.35) + s * 0.9) for i in range(14)]
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            nx, ny = -(y1 - y0), x1 - x0
            ln = hypot(nx, ny)
            nx, ny = nx / ln * 0.22, ny / ln * 0.22
            decal(v, [(x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)], earth, z=0.007)
    decal(v, ellipse(-10.0, 33.5, 5.0, 3.2, 24, 0.3), puddle)
    decal(v, rect(ROAD_X[0] + 3.85, ROAD_X[0] + 4.15, -33.0, -27.0), white)
    decal(v, rect(ROAD_X[0] + 3.85, ROAD_X[0] + 4.15, 27.0, 33.0), white)


# ---------------------------------------------------------------- the gate

def logs(v, x0, x1, y, z0, z1, r, mat, axis="x"):
    """Upright logs side by side along a line, from x0 to x1 at y (axis y: along y at x = y)"""
    count = max(1, round((x1 - x0) / (2 * r)))
    for i in range(count):
        a = x0 + (x1 - x0) * (i + 0.5) / count
        p = (a, y) if axis == "x" else (y, a)
        v.lathe([(r * (0.95 + 0.05 * (i % 2)), z0), (r * (1 - 0.05 * (i % 2)), z1)], mat, n=8, matrix=T((*p, 0)), uv=2.0)


def stones(v, x0, x1, y, z0, z1, thick, face, rows, columns):
    """Rough blocks in courses that show their front along x (face "y") or along y (face "x", then x0, x1 are y's and y the x)"""
    high = (z1 - z0) / rows
    for r in range(rows):
        cuts = [x0] + [x0 + (x1 - x0) * (i + (0.5 if r % 2 else 0)) / columns + 0.12 * (rng.random() - 0.5) for i in range(0 if r % 2 else 1, columns)] + [x1]
        for a, b in zip(cuts, cuts[1:]):
            deep = thick + 0.1 * rng.random()
            w, h, out = (b - a - 0.04) / 2, (high - 0.04) / 2, 1 if y > 0 else -1
            rings = [[(-w + e, t, -h + e), (w - e, t, -h + e), (w - e, t, h - e), (-w + e, t, h - e)] for e, t in ((0, -out * thick / 2), (0, out * (deep - thick / 2 - 0.13)), (0.13, out * (deep - thick / 2)))]
            mid = ((a + b) / 2, z0 + high * (r + 0.5))
            v.loft([[(mid[0] + p[0], y + p[1], mid[1] + p[2]) if face == "y" else (y + p[1], mid[0] + p[0], mid[1] + p[2]) for p in ring] for ring in rings], (stone_, grey, stonelight)[int(rng.random() * 3)])


def torch(v, p, way):
    """A torch in an iron bracket on a wall, way: which way along y it sticks out"""
    x, y, z = p
    v.tube([(x, y, z - 0.9), (x, y + way * 0.55, z - 0.5), (x, y + way * 0.6, z)], 0.07, steel, n=5)
    v.lathe([(0.12, -0.6), (0.2, 0.2), (0.32, 0.3), (0.32, 0.5)], darkwood, n=8, matrix=T((x, y + way * 0.6, z)))
    for i in range(4):
        a = i * pi / 2 + 0.4
        v.lathe([(0.2, 0.45), (0.17, 0.8), (0.0, 1.35 + 0.25 * (i % 2))], flame, n=6, matrix=T((x + 0.13 * cos(a), y + way * 0.6 + 0.13 * sin(a), z)))
    v.lathe([(0.2, 0.5), (0.14, 0.9), (0.0, 1.45)], core, n=6, matrix=T((x, y + way * 0.6, z)))


def emblem(v, turn, size, mat, thick=0.05):
    """The sign of the park: a three-toed print, in the x-y plane of turn, its toes to +y"""
    v.lathe([(size * 0.5, 0), (size * 0.5, thick)], mat, n=14, matrix=turn @ T((0, -size * 0.35, 0)) @ M.Diagonal((1.0, 0.85, 1, 1)))
    for a in (-0.6, 0.0, 0.6):
        u, w = Vector((sin(a), cos(a), 0)), Vector((cos(a), -sin(a), 0))
        f = Vector((0, -size * 0.2, 0))
        long = size * (1.35 if a == 0 else 1.15)
        pts = [f + w * size * 0.13, f + u * long * 0.65 + w * size * 0.22, f + u * long, f + u * long * 0.65 - w * size * 0.22, f - w * size * 0.13]
        v.loft([[(*(p.xy), z) for p in reversed(pts)] for z in (0.004, thick * 0.9)], mat, matrix=turn)


def posts():
    """Both gate posts: courses of rough stone, above them trunks between iron bands, with the slot the leaf slides into, banners, torches,
    tusks round a brazier on top, and between them the lintel with the sign and the skull of a horned dinosaur"""
    v, c, far = Mesh(), Mesh(), Mesh()
    stone_top = 6.6
    for s in (1,):  # the east one, the other is the same turned round
        def X_(x):
            return s * x
        x0, x1 = sorted((X_(GATE), X_(POST_X1)))
        xs0, xs1 = sorted((X_(GATE), X_(SLOT_BACK)))
        cx = (x0 + x1) / 2
        wide = POST_X1 - GATE
        blocks = [((cx, 0, -7.0), (wide, 2 * POST_Y, 14.0)),  # below the slot, its top is the slot's floor
                  ((cx, 0, (SLOT_TOP + POST_TOP) / 2), (wide, 2 * POST_Y, POST_TOP - SLOT_TOP)),
                  (((X_(SLOT_BACK) + X_(POST_X1)) / 2, 0, SLOT_TOP / 2), (POST_X1 - SLOT_BACK, 2 * SLOT_Y, SLOT_TOP))]
        blocks += [((cx, q * (POST_Y + SLOT_Y) / 2, SLOT_TOP / 2), (wide, POST_Y - SLOT_Y, SLOT_TOP)) for q in (-1, 1)]
        for center, size in blocks:
            c.box(center, size, concrete)
        rbox(v, (cx, 0, -7.6), (wide - 0.5, 2 * POST_Y - 0.5, 14.0), grey, r=0.2)
        v.box(((xs0 + xs1) / 2, 0, -0.1), (SLOT_BACK - GATE - 0.04, 2 * SLOT_Y + 0.02, 0.16), grey)  # the slot's floor
        for q in (-1, 1):
            rbox(v, (cx, q * (POST_Y + SLOT_Y) / 2, SLOT_TOP / 2 - 0.4), (wide - 0.7, POST_Y - SLOT_Y - 0.5, SLOT_TOP), darkwood, r=0.12)
            v.box(((xs0 + xs1) / 2, q * (SLOT_Y + 0.08), SLOT_TOP / 2), (SLOT_BACK - GATE - 0.3, 0.1, SLOT_TOP), black)  # the slot's dark walls
        v.box(((X_(SLOT_BACK) + X_(POST_X1)) / 2, 0, SLOT_TOP / 2 - 0.4), (POST_X1 - SLOT_BACK - 0.4, 2 * SLOT_Y + 0.4, SLOT_TOP), black)
        rbox(v, (cx, 0, (SLOT_TOP + POST_TOP) / 2 - 0.2), (wide - 0.8, 2 * POST_Y - 0.8, POST_TOP - SLOT_TOP), darkwood, r=0.2)
        for q in (-1, 1):  # stone below, trunks above
            stones(v, x0, x1, q * (POST_Y - 0.35), -1.8, stone_top, 0.66, "y", 6, 5)
            logs(v, x0 + 0.02, x1 - 0.02, q * (POST_Y - 0.44), stone_top, POST_TOP, 0.45, wood)
        stones(v, -POST_Y + 0.72, POST_Y - 0.72, X_(POST_X1 - 0.35), -1.8, stone_top, 0.66, "x", 6, 2)
        logs(v, -POST_Y + 0.8, POST_Y - 0.8, X_(POST_X1 - 0.44), stone_top, POST_TOP, 0.43, wood, axis="y")
        for q in (-1, 1):
            stones(v, *sorted((q * (SLOT_Y + 0.02), q * (POST_Y - 0.72))), X_(GATE + 0.35), -1.8, stone_top, 0.66, "x", 6, 1)
            logs(v, *sorted((q * (SLOT_Y + 0.02), q * (POST_Y - 0.8))), X_(GATE + 0.44), stone_top, POST_TOP, 0.4, wood, axis="y")
        logs(v, -SLOT_Y, SLOT_Y, X_(GATE + 0.44), SLOT_TOP + 0.1, POST_TOP, 0.44, wood, axis="y")
        rbox(v, (X_(GATE + 0.3), 0, SLOT_TOP + 0.3), (0.64, 2 * SLOT_Y + 0.5, 0.6), steel, r=0.06)
        for z in (stone_top + 0.1, 11.4, 16.6):  # iron bands around it with bolts, open where the slot is
            for q in (-1, 1):
                rbox(v, (cx, q * (POST_Y - 0.02), z), (wide + 0.12, 0.2, 0.7), steel, r=0.05)
                for i in range(6):
                    v.ball((x0 + 0.7 + 1.52 * i, q * (POST_Y + 0.08), z), 0.14, chrome, n=6, scale=(1, 0.6, 1))
            rbox(v, (X_(POST_X1 - 0.02), 0, z), (0.2, 2 * POST_Y - 0.3, 0.7), steel, r=0.05)
            if z > SLOT_TOP:
                rbox(v, (X_(GATE + 0.02), 0, z), (0.2, 2 * POST_Y - 0.3, 0.7), steel, r=0.05)
        for q in (-1, 1):  # a banner with the park's print, front and back, and torches beside it
            y = q * (POST_Y + 0.17)
            v.loft([[(cx + e * w, y + q * t, z) for e, t in ((-1, 0), (1, 0), (1, 0.05), (-1, 0.05))] for w, z in ((0.05, 8.6), (1.75, 10.0), (1.75, 15.9))], banner)
            for e in (-1, 1):
                v.box((cx + e * 1.55, y + q * 0.055, 13.0), (0.12, 0.05, 5.8), trim)
            v.tube([(cx - 2.1, y + q * 0.05, 15.95), (cx + 2.1, y + q * 0.05, 15.95)], 0.13, darkwood, n=6)
            emblem(v, T((cx, y + q * 0.045, 12.6)) @ R(d(90 if q < 0 else -90), 4, "X") @ (M() if q < 0 else R(pi, 4, "Z")), 1.25, letter)
            for e in (-1, 1):
                torch(v, (cx + e * 3.3, y, 9.0), q)
        # the cap in two steps, tusks at its corners round the brazier
        rbox(v, (cx, 0, POST_TOP + 0.35), (wide + 0.7, 2 * POST_Y + 0.7, 0.8), stonelight, r=0.15)
        rbox(v, (cx, 0, POST_TOP + 1.05), (wide - 0.4, 2 * POST_Y - 0.4, 0.7), stone_, r=0.15)
        v.lathe([(0.9, POST_TOP + 1.3), (1.2, POST_TOP + 1.5), (2.2, POST_TOP + 2.4), (2.45, POST_TOP + 2.8), (2.0, POST_TOP + 2.8)], steel, n=16, matrix=T((cx, 0, 0)))
        lump(v, (cx, 0, POST_TOP + 2.7), (1.9, 1.9, 0.35), core, detail=1)
        for e in (-1, 1):
            for q in (-1, 1):
                p = Vector((cx + e * 3.9, q * 1.7, POST_TOP + 1.2))
                v.tube([p, p + Vector((e * 0.75, q * 0.3, 1.3)), p + Vector((e * 0.7, q * 0.2, 2.6)), p + Vector((-e * 0.1, -q * 0.1, 3.9))], [0.42, 0.36, 0.22, 0.03], teeth, n=8)
        c.box((cx, 0, POST_TOP + 0.7), (wide - 0.4, 2 * POST_Y - 0.4, 1.4), steel)
        for q in (-1, 1):  # warning lamps beside the slot
            v.ball((X_(GATE - 0.12), q * (SLOT_Y + 0.75), 5.9), 0.3, lamp, n=10)
        far.box((cx, 0, (POST_TOP + 1.5 - 14) / 2), (wide - 0.1, 2 * POST_Y - 0.1, POST_TOP + 1.5 + 14), wood)
        far.lathe([(1.2, POST_TOP + 1.4), (2.3, POST_TOP + 2.6), (0.0, POST_TOP + 2.8)], core, n=6, matrix=T((cx, 0, 0)))
    k.static(A + "Post", v, c, far=far)
    v, far = Mesh(), Mesh()
    for i in range(3):  # the tyrant has sharpened her claws on the east post
        x = 12.6 + 0.85 * i
        v.loft([[(x + e, -POST_Y - 0.1 - t, z) for e, t in ((0, 0), (w, 0), (w / 2, 0.03))] for e, w, z in ((0.0, 0.03, 1.9), (0.3, 0.3, 3.4), (0.75, 0.26, 4.8), (1.1, 0.03, 5.9))], black)
    # the lintel: two trunks with the sign board between them
    z0, z1 = BEAM_Z
    zc = (z0 + z1) / 2
    for z, r in ((z0 + 0.5, 0.75), (z1 - 0.4, 0.8)):
        v.tube([(-9.4, 0, z), (0, 0, z + 0.12), (9.4, 0, z)], r, wood, n=12)
        for x in (-6.7, 6.7):
            v.tube([(x - 0.35, 0, z), (x + 0.35, 0, z)], r + 0.1, rope, n=12)
    rbox(v, (0, 0, zc), (13.0, 1.15, z1 - z0 - 0.5), darkwood, r=0.1)
    for q in (-1, 1):
        for z in (z0 + 1.15, z1 - 1.1):
            v.box((0, q * 0.6, z), (12.4, 0.1, 0.14), trim)
        looks.letters(v, "DINO DRIVE", 1.55, 0.16, letter, T((0, q * 0.68, zc)) @ (M() if q < 0 else R(pi, 4, "Z")))
    skull(v, T((0, -0.4, z1 + 0.9)))
    far.box((0, 0, zc), (18.0, 1.6, z1 - z0), darkwood)
    k.static(A + "Lintel", v, far=far)


def skull(v, q):
    """The bones of a horned dinosaur on the lintel, looking to -y: a frill, brow horns, a nose horn, dark eye sockets with a glow"""
    pts = []
    for i in range(17):
        a = d(-20 + 220 * i / 16)
        r = 2.3 * (1.08 if i % 2 else 0.97)
        pts.append((r * 1.15 * cos(a), r * sin(a)))
    v.loft([[(x * w, 0.5 + y, 0.5 + z * w) for x, z in pts] for w, y in ((0.75, -0.3), (1.0, 0.1), (0.96, 0.35))], bone, matrix=q)
    flesh(v, [(-0.0, 0.5, 1.15, 1.1, 0.9), (-1.2, 0.35, 1.0, 1.0, 0.8), (-2.2, -0.1, 0.62, 0.75, 0.6), (-3.1, -0.6, 0.35, 0.45, 0.4), (-3.4, -0.85, 0.12, 0.2, 0.2)], bone, up=-1, n=14, matrix=q)
    for s in (-1, 1):
        v.tube([(s * 0.7, -0.9, 1.2), (s * 1.0, -1.9, 1.9), (s * 1.15, -3.0, 2.2), (s * 1.1, -4.0, 2.9)], [0.36, 0.3, 0.2, 0.03], teeth, n=8, matrix=q)
        v.ball((s * 0.86, -1.25, 0.55), 0.36, black, n=8, matrix=q)
        v.ball((s * 1.0, -1.42, 0.55), 0.16, redlamp, n=6, matrix=q)
    v.tube([(0, -2.5, 0.5), (0, -2.95, 1.0), (0, -3.1, 1.7)], [0.26, 0.18, 0.03], teeth, n=8, matrix=q)


def leaf_model():
    """A gate leaf: tall heavy planks with iron bands and a crossed brace, the park's print, and a padded edge towards the middle. Its origin
    is the bottom of that edge, the leaf reaches to +x"""
    v, c = Mesh(), Mesh()
    t = LEAF_T / 2
    for i in range(6):
        w = (LEAF_W - 0.6) / 6
        rbox(v, (0.57 + w * (i + 0.5), 0, (LEAF_H - 0.2) / 2 + 0.01), (w - 0.05, 2 * t - 0.06 * (i % 2) - 0.02, LEAF_H - 0.22), (wood, planklight, wood)[i % 3], r=0.09)
    for s in (-1, 1):
        for z in (0.8, 4.6, 8.4, 12.2):
            rbox(v, (LEAF_W / 2 + 0.25, s * (t + 0.03), z), (LEAF_W - 0.5, 0.12, 0.55), steel, r=0.03)
            for i in range(6):
                v.box((1.1 + 1.08 * i, s * (t + 0.11), z), (0.18, 0.08, 0.18), chrome)
        for za, zb in ((1.1, 4.3), (8.7, 11.9)):
            for a, b in (((0.8, za), (LEAF_W - 0.3, zb)), ((0.8, zb), (LEAF_W - 0.3, za))):
                turn = atan2(b[1] - a[1], b[0] - a[0])
                rbox(v, (0, 0, 0), (hypot(b[0] - a[0], b[1] - a[1]), 0.1 if a[1] < b[1] else 0.07, 0.42), darkwood, r=0.03,
                     matrix=T(((a[0] + b[0]) / 2, s * (t + 0.02), (a[1] + b[1]) / 2)) @ R(-turn, 4, "Y"))
        emblem(v, T((LEAF_W / 2 + 0.2, s * (t - 0.02), 6.4)) @ R(d(90 if s < 0 else -90), 4, "X") @ (M() if s < 0 else R(pi, 4, "Z")), 1.15, letter, thick=0.07)
    for i in range(int(LEAF_H / 0.85)):  # the padded edge, yellow and black
        looks.cushion(v, (0.28, 0, 0.45 + 0.85 * i), (0.54, LEAF_T * 0.98, 0.8), trim if i % 2 == 0 else black, round_=4, n=8, rings=4)
    rbox(v, (LEAF_W / 2, 0, LEAF_H - 0.15), (LEAF_W, LEAF_T + 0.04, 0.3), steel, r=0.06)
    for i in range(7):  # spikes along the top
        v.lathe([(0.14, LEAF_H), (0.02, LEAF_H + 0.35)], steel, n=6, matrix=T((0.8 + 0.95 * i, 0, 0)))
    # collision: the leaf ends below in a keel, steeper than 45 degrees on both sides, its ridge just above the floor, so a low nose
    # finds no gap to poke into and nothing under the leaf counts as a floor
    keel, nz = 0.7, 6
    ring = [(-t, LEAF_H - (LEAF_H - keel) * h / nz) for h in range(nz + 1)] + [(0.0, 0.0)] + [(t, keel + (LEAF_H - keel) * h / nz) for h in range(nz + 1)]
    c.loft([[(LEAF_W * i / 3, y, z) for y, z in ring] for i in range(4)], wood)
    k.prop("sumo_film_dino_leaf", "Dino gate leaf", v, c, ground="metal", friction=0.5, reach=LEAF_W + 2)


def wall():
    """The concrete wall along the moat, with the electric fence on top: the tyrant has torn it open where it leans over"""
    v, c, far = Mesh(), Mesh(), Mesh()
    for x0, x1 in WALLS:
        c.box(((x0 + x1) / 2, 0, (WALL_TOP - 16) / 2), (x1 - x0, 2 * WALL_Y, WALL_TOP + 16), concrete)
        rbox(v, ((x0 + x1) / 2, 0, (WALL_TOP - 16) / 2), (x1 - x0, 2 * WALL_Y, WALL_TOP + 16), concrete, r=0.15)
        far.box(((x0 + x1) / 2, 0, (WALL_TOP - 16) / 2), (x1 - x0, 2 * WALL_Y, WALL_TOP + 16), concrete)
        for s in (-1, 1):  # yellow and black stripes along its top
            for i in range(int((x1 - x0 - 0.2) / 1.2)):
                v.box((x0 + 0.7 + 1.2 * i, s * (WALL_Y + 0.01), WALL_TOP - 0.35), (1.2, 0.03, 0.5), trim if i % 2 else black)
        torn = (HINGE[0] - 4.5, HINGE[0] + 4.5)
        posts_at = [x for x in np.arange(x0 + 0.6, x1 - 0.3, 4.0)]
        for x in posts_at:
            broken = torn[0] < x < torn[1]
            top = FENCE_TOP if not broken else WALL_TOP + 2.5
            lean = 0.0 if not broken else (1.6 if x > HINGE[0] else -1.6)
            v.tube([(x, 0, WALL_TOP - 0.1), (x + lean, 0.4 if broken else 0, top)], 0.14, steel, n=6)
            if not broken:
                v.tube([(x, 0, top), (x, -0.9, top + 0.6)], 0.09, steel, n=5)
                v.ball((x, -0.9, top + 0.7), 0.22, lamp, n=8)
        for h in np.linspace(WALL_TOP + 0.9, FENCE_TOP - 0.4, 6):  # the wires, snapped where it broke through
            for a, b in ((x0 + 0.6, torn[0] if x1 > torn[0] and x0 < torn[1] else x1 - 0.6), (torn[1], x1 - 0.6)):
                if b - a < 1:
                    continue
                v.tube([(a, 0, h), (b, 0, h)], 0.03, chrome, n=4)
            if x1 > torn[0] and x0 < torn[1]:
                for x, s in ((torn[0], 1), (torn[1], -1)):
                    v.tube([(x, 0, h), (x + s * 1.2, -0.6, h - 1.5), (x + s * 1.5, -1.0, h - 3.0)], 0.03, chrome, n=4)
        for x in np.arange(x0 + 2.6, x1 - 1.5, 8.0):  # warning signs: a yellow diamond with a bolt
            if torn[0] - 1 < x < torn[1] + 1:
                continue
            turn = T((x, -WALL_Y - 0.03, WALL_TOP - 1.6)) @ R(d(90), 4, "X") @ R(d(45), 4, "Z")
            v.box((0, 0, 0), (1.0, 1.0, 0.04), trim, matrix=turn)
            v.loft([[(-0.15, 0.4, 0.03), (0.08, 0.05, 0.03), (-0.05, 0.05, 0.03)], [(-0.15, 0.4, 0.05), (0.08, 0.05, 0.05), (-0.05, 0.05, 0.05)]], black, matrix=turn @ R(d(-45), 4, "Z"))
            v.loft([[(0.15, -0.4, 0.03), (-0.08, -0.05, 0.03), (0.05, -0.05, 0.03)], [(0.15, -0.4, 0.05), (-0.08, -0.05, 0.05), (0.05, -0.05, 0.05)]], black, matrix=turn @ R(d(-45), 4, "Z"))
    # a fallen fence post down in the moat by the bridge, and wires that hang
    v.tube([(-19.0, -1.6, -5.0), (-17.2, -0.95, 2.0)], 0.14, steel, n=6)
    k.static(A + "Wall", v, c, far=far)


def siren():
    """A siren on the east post that swings its striped flap down while it wails, before the leaves close"""
    v = Mesh()
    v.lathe([(0.25, 0.0), (0.45, 0.2), (0.9, 1.1), (0.95, 1.2)], [steel, steel, redlamp, steel, redlamp], n=12, matrix=R(d(-90), 4, "Y"))
    for i in range(5):
        v.box((-0.6, -0.5 - 0.6 * i, 0), (0.15, 0.6, 0.5), trim if i % 2 == 0 else black)
    k.decor(A + "Siren", v)


# ---------------------------------------------------------------- the tyrant

JAW = (0.0, -7.0, -5.7)  # the tyrant's jaw joint as it bites, from the hinge of its neck
PITCH, OPEN = 54.0, 35.0  # degrees her nose points down as she bites, and how far her mouth is open
UPPER = [(1.6, 0.4, 1.5, 1.5, 1.4), (-0.2, 0.5, 1.85, 1.95, 0.6), (-1.5, 0.5, 1.98, 2.1, 0.45), (-2.4, 0.5, 1.66, 1.75, 0.45), (-3.3, 0.5, 1.34, 1.35, 0.45),
         (-4.6, 0.5, 1.24, 1.25, 0.5), (-5.8, 0.5, 1.08, 1.15, 0.55), (-6.6, 0.45, 0.74, 0.8, 0.45), (-6.95, 0.4, 0.3, 0.35, 0.25)]
LOWER = [(0.7, -0.55, 1.45, 0.6, 0.9), (-1.5, -0.5, 1.5, 0.45, 0.85), (-3.5, -0.45, 1.16, 0.4, 0.65), (-5.2, -0.4, 0.95, 0.4, 0.6), (-6.1, -0.35, 0.62, 0.35, 0.45),
         (-6.45, -0.35, 0.25, 0.2, 0.2)]


def tooth(v, x, y, z, long, wide, mat, down=True, lean=0.0):
    """A bent tooth"""
    s = -1 if down else 1
    v.loft([[(x + r * cos(2 * pi * i / 6), y + dy + r * sin(2 * pi * i / 6), z + s * h * long) for i in range(6)]
            for r, dy, h in ((wide, 0, -0.15), (wide * 0.85, lean * 0.3, 0.4), (0.015, lean + 0.12 * long, 1.0))], teeth, matrix=mat)


def rex_model():
    """Head and neck: the neck turns at the origin, inside the body's shoulders, and reaches to -y. This is the moment she bites: her nose
    down, the open jaws on both sides of whatever is on the target, their tips 0.45 m above the plaza"""
    v, c = Mesh(), Mesh()
    flesh(v, [(3.0, -0.3, 0.3, 0.3, 0.3), (2.2, -0.3, 1.9, 1.8, 1.9), (0.2, -0.3, 2.8, 2.7, 2.8), (-1.9, -0.3, 1.9, 1.8, 1.9), (-2.6, -0.3, 0.3, 0.3, 0.3)], rex, up=-1, n=18, step=0.8, v0=0.1, pale=(8.0, 9.0))
    neck = [(1.6, 0.0, 2.4, 2.3, 2.5), (-1.0, 0.3, 2.5, 2.35, 2.6), (-3.6, -0.5, 2.15, 2.0, 2.3), (-5.8, -2.4, 1.85, 1.75, 2.0), (-7.0, -4.7, 1.7, 1.65, 1.75)]
    pts = flesh(v, neck, rex, up=-1, n=22, step=1.0)
    for p, b in list(zip(pts, pts[1:]))[2:]:  # scutes along the back of the neck
        ty, tz = b[0] - p[0], b[1] - p[1]
        ln = hypot(ty, tz)
        v.ball((0, p[0] + tz / ln * p[3], p[1] - ty / ln * p[3]), 0.36, rexdark, n=6, scale=(0.6, 1.2, 1.0))
    head = T(JAW) @ R(d(PITCH), 4, "X")
    low = head @ R(d(OPEN), 4, "X")
    flesh(v, UPPER, rex, up=-1, n=20, step=0.6, power=0.8, matrix=head, long=14.0, v0=0.05)
    flesh(v, LOWER, rexjaw, up=-1, n=16, step=0.8, power=0.8, matrix=low, long=14.0)
    for q, z, spine in ((head, -0.02, UPPER), (low, -0.02, LOWER)):  # palate and gums
        flesh(v, [(y, z, w * 0.86, 0.12, 0.12) for y, _, w, _, _ in spine[1:-1]], mouth, up=-1, n=10, power=0.6, matrix=q)
    v.tube([(0, -0.6, 0.1), (0, -2.4, 0.42), (0, -4.0, 0.3), (0, -5.0, 0.62), (0, -5.5, 0.9)], [0.7, 0.72, 0.6, 0.42, 0.12], tongue, n=8, matrix=low)
    v.ball((0, -0.5, -0.3), 1.3, mouth, n=10, scale=(1.05, 0.9, 0.9), matrix=head)
    for s in (-1, 1):  # the skin stretched between the jaws at the corners of the mouth
        a, b = head @ Vector((s * 1.6, -2.0, 0.15)), low @ Vector((s * 1.35, -2.0, -0.15))
        e, f = head @ Vector((s * 1.7, 0.2, 0.3)), head @ Vector((s * 1.45, -1.05, -0.55))
        o = Vector((s * -0.12, 0, 0))
        v.loft([[p + q for p in (a, f, b, e)] for q in (Vector(), o)], cheek)

    def half(spine, y):
        return float(np.interp(-y, [-p[0] for p in spine], [p[2] for p in spine]))
    for s in (-1, 1):
        for i in range(12):
            y = -1.75 - 0.42 * i
            tooth(v, s * (half(UPPER, y) - 0.16), y, 0.02, (0.55, 0.85, 1.05, 0.8, 1.0, 0.65, 0.85, 1.0, 0.75, 0.9, 0.65, 0.5)[i], 0.17, head, True)
            if i < 10:
                tooth(v, s * (half(LOWER, y) - 0.17), y - 0.1, -0.02, (0.4, 0.6, 0.7, 0.55, 0.65, 0.5, 0.7, 0.8, 0.6, 0.45)[i], 0.14, low, False)
        for x in (0.2, 0.55):
            tooth(v, s * x, -6.62, 0.05, 0.5, 0.13, head, True)
            tooth(v, s * x * 0.9, -6.0, -0.05, 0.42, 0.11, low, False)
        v.ball((s * 1.72, -1.95, 1.85), 0.46, eye, n=12, matrix=head)
        v.ball((s * 2.0, -2.08, 1.86), 0.3, black, n=8, scale=(0.6, 0.3, 1.0), matrix=head)
        flesh(v, [(-0.6, 2.3, 0.3, 0.3, 0.25), (-1.6, 2.5, 0.42, 0.45, 0.25), (-2.5, 2.25, 0.36, 0.3, 0.2), (-3.0, 1.95, 0.15, 0.1, 0.1)], rexdark, up=-1, n=8, matrix=head @ T((s * 1.55, 0, 0)))  # brow
        v.lathe([(0.32, 0), (0.2, 0.4), (0.0, 0.85)], rexdark, n=7, matrix=head @ T((s * 1.5, -1.1, 2.55)) @ R(d(-25), 4, "X"))
        v.ball((s * 0.55, -6.45, 1.0), 0.2, black, n=8, matrix=head)
        for i in range(5):  # bumps along the snout
            v.ball((s * 0.5, -3.1 - 0.62 * i, 1.86 - 0.06 * i), 0.24, rexdark, n=6, scale=(0.9, 1.3, 0.7), matrix=head)
    # collision: the neck as rings of 8, both jaws as rings of 8
    line = [(0.6, 0.2, 2.2), (-1.8, 0.2, 2.2), (-3.8, -0.7, 2.0), (-5.8, -2.4, 1.75), (-7.0, -4.7, 1.6)]
    c.tube([(0, y, z) for y, z, _ in line], [r for _, _, r in line], rex, n=8)
    ring = ((-1, 0.35), (-0.6, 0), (0.6, 0), (1, 0.35), (1, 0.7), (0.5, 1), (-0.5, 1), (-1, 0.7))
    for q, spine in ((head, UPPER[1:8]), (low, LOWER[:5])):
        c.loft([[(x * w * 0.98, y, z - dn + (u + dn) * h) for x, h in ring] for y, z, w, u, dn in spine], rex, matrix=q)
    k.prop("sumo_film_dino_rex", "Dino gate tyrant", v, c, ground="rubber", friction=0.5, reach=17)


def rex_body():
    """The body, fixed, standing on a mound in the moat behind the torn fence: chest round the shoulder ball, little arms, heavy legs"""
    v, far = Mesh(), Mesh()
    x, y, z = HINGE
    spine = [(y - 3.3, z - 1.9, 0.3, 0.3, 0.3), (y - 2.7, z - 1.6, 1.7, 1.0, 1.5), (y - 1.1, z - 0.5, 2.7, 2.6, 3.2), (y + 1.4, z - 0.9, 3.2, 3.2, 4.2), (y + 4.4, z - 1.4, 3.5, 3.4, 4.3), (y + 7.4, z - 1.5, 3.2, 3.2, 3.5),
             (y + 9.8, z - 1.4, 2.7, 2.8, 2.9), (y + 12.0, z - 1.4, 2.2, 2.3, 2.4), (y + 13.4, z - 1.4, 2.0, 2.0, 2.1)]
    pts = flesh(v, spine, rex, n=24, step=1.2, matrix=T((x, 0, 0)), pale=(y - 2.4, y + 1.6))
    for p in pts[2:]:  # scutes along the back
        v.ball((x, p[0], p[1] + p[3]), 0.45, rexdark, n=6, scale=(0.6, 1.2, 1.1))
    flesh(far, spine[::2], rex, n=8, step=9, matrix=T((x, 0, 0)))
    for s in (-1, 1):
        # little arms with two claws, reaching over the wall
        v.tube([(x + s * 2.3, y - 0.2, z - 3.0), (x + s * 3.0, y - 0.4, z - 4.3), (x + s * 2.7, y - 2.2, z - 4.5), (x + s * 2.5, y - 2.8, z - 4.9)], [0.62, 0.48, 0.34, 0.24], hide, n=9)
        for q in (-1, 1):
            v.tube([(x + s * 2.5 + q * 0.16, y - 2.7, z - 4.9), (x + s * 2.5 + q * 0.2, y - 3.2, z - 5.1), (x + s * 2.5 + q * 0.2, y - 3.3, z - 5.6)], [0.13, 0.12, 0.01], teeth, n=6)
        leg = [(y + 8.4, z + 0.3, 0.15, 0.3, 0.3), (y + 8.2, z - 0.6, 1.0, 1.6, 1.6), (y + 7.0, z - 3.4, 1.7, 2.3, 2.4), (y + 5.6, z - 6.4, 1.35, 1.5, 1.7), (y + 7.4, z - 9.0, 0.85, 0.95, 0.95), (y + 9.0, z - 11.2, 0.62, 0.62, 0.7),
               (y + 8.2, z - 13.0, 0.6, 0.6, 0.65), (y + 7.4, z - 14.4, 0.75, 0.7, 0.6)]
        flesh(v, leg, rex, n=14, step=1.1, matrix=T((x + s * 3.0, 0, 0)), long=6.0)
        flesh(far, leg[::2], rex, n=6, step=9, matrix=T((x + s * 3.0, 0, 0)))
        for q in (-1, 0, 1):
            f = Vector((x + s * 3.0 + q * 0.4, y + 7.2, z - 14.2))
            v.tube([f, f + Vector((q * 0.55, -1.2, 0.05)), f + Vector((q * 0.9, -2.3, -0.2))], [0.55, 0.42, 0.3], hide, n=8)
            v.tube([f + Vector((q * 0.9, -2.2, -0.1)), f + Vector((q * 1.0, -2.9, -0.15)), f + Vector((q * 1.05, -3.3, -0.5))], [0.24, 0.17, 0.02], teeth, n=6)
    for center, size in (((x, 7.6, -7.4), (9.3, 5.6, 5.3)), ((x - 5.5, 6.0, -8.0), (4.0, 4.0, 4.6))):
        lump(v, center, size, earthgrass, detail=3, rough=0.08)
    for i in range(16):  # tufts on the mound
        a = i * 2.4
        tuft(v, (x + 7.6 * cos(a), 7.6 + 4.2 * sin(a), -4.2), 6, 1.7)
    # floodlights on a mast in the moat, turned up at her
    for mx, my in ((31.0, -3.4), (17.8, -3.4)):
        v.tube([(mx, my, -12), (mx, my, 2.6)], 0.16, steel, n=6)
        turn = T((mx, my, 2.9)) @ R(atan2(x - mx, 0.5) * -0.75, 4, "Z") @ R(d(50), 4, "X")
        for e in (-0.55, 0.55):
            rbox(v, (e, 0, 0), (0.95, 0.5, 0.8), steel, r=0.06, matrix=turn)
            v.box((e, 0.26, 0), (0.8, 0.06, 0.66), flood, matrix=turn)
    k.static(A + "Rex", v, far=far)


def tuft(v, foot, count, long):
    for i in range(count):
        a = 2 * pi * i / count + foot[0]
        blade(v, foot, (cos(a), sin(a), 0.9 + 0.5 * (i % 2)), long * (0.8 + 0.2 * (i % 3)), long * 0.3, leaflight if i % 3 else leaf, droop=0.35)


def rex_tail():
    """The tail from the hips, out over the paddock high above the cars: a decor part that sways"""
    v = Mesh()
    pts = flesh(v, [(-0.8, 0, 2.0, 2.0, 2.1), (2.5, -0.2, 1.6, 1.65, 1.75), (6.5, -0.9, 1.05, 1.1, 1.2), (10.5, -1.1, 0.62, 0.65, 0.7), (14.0, -0.6, 0.28, 0.3, 0.3), (16.0, 0.0, 0.05, 0.05, 0.05)], rex, n=14, step=1.2)
    for p in pts[1:-3]:
        v.ball((0, p[0], p[1] + p[3]), 0.12 + 0.15 * p[3], rexdark, n=6, scale=(0.6, 1.3, 1.1))
    k.decor(A + "RexTail", v)


def looks_pow(v, e=0.7):
    return abs(v) ** e * (1 if v >= 0 else -1)


def goat():
    """A goat with a bell, on a little platform on a pole that sinks into the moat and rises again"""
    v = Mesh()
    v.lathe([(0.25, -14.0), (0.25, -0.3)], steel, n=8)
    rbox(v, (0, 0, -0.15), (2.0, 2.0, 0.3), darkwood, r=0.05)
    v.ball((0, 0, 0.95), 0.5, goatfur, n=10, scale=(1.4, 0.75, 0.75))
    for x in (-0.5, 0.5):
        for y in (-0.22, 0.22):
            v.tube([(x, y, 0.75), (x, y, 0.0)], 0.07, goatfur, n=5)
    v.ball((0.85, 0, 1.35), 0.24, goatfur, n=8, scale=(1.3, 0.8, 0.9))
    for y in (-0.12, 0.12):
        v.tube([(0.75, y, 1.55), (0.6, y * 1.6, 1.85), (0.45, y * 1.8, 1.8)], 0.04, teeth, n=4)
    v.lathe([(0.0, 0.0), (0.12, 0.02), (0.1, 0.2), (0.0, 0.22)], brass, n=8, matrix=T((0.8, 0, 1.0)))
    v.lathe([(0.12, 0), (0.12, 0.05)], leather, n=8, matrix=T((0.75, 0, 1.18)))
    k.decor(A + "Goat", v)


# ---------------------------------------------------------------- the long-neck and its harness platform

def lift_model():
    """The harness platform: a deck of planks on a deep timber cage, so nobody gets under it, rails on the sides towards the lake and
    the neck, and the straps that hold it to the neck. Its origin is the middle of the deck"""
    v, c = Mesh(), Mesh()
    h = LIFT_HALF
    looks.plate(v, rect(-h, h, -h, h), 0.0, 0.5, wood, darkwood, trim=trim, width=0.35, band=0.2, uv=4.0)
    rbox(v, (0, 0, -0.5 - (LIFT_DEEP - 0.5) / 2), (2 * h - 0.3, 2 * h - 0.3, LIFT_DEEP - 0.5), darkwood, r=0.1)
    for sx in (-1, 1):  # the cage's corner posts and cross braces
        for sy in (-1, 1):
            rbox(v, (sx * (h - 0.25), sy * (h - 0.25), -LIFT_DEEP / 2 - 0.25), (0.5, 0.5, LIFT_DEEP - 0.5), wood, r=0.06)
    for z in (-2.8, -5.6):
        for sx in (-1, 1):
            v.box((sx * (h - 0.12), 0, z), (0.3, 2 * h, 0.35), wood)
            v.box((0, sx * (h - 0.12), z), (2 * h, 0.3, 0.35), wood)
    for sy, sx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        for q in (-1, 1):
            a = (sx * (h - 0.1) if sx else q * (h - 0.4), sy * (h - 0.1) if sy else q * (h - 0.4), -0.7)
            b = (sx * (h - 0.1) if sx else -q * (h - 0.4), sy * (h - 0.1) if sy else -q * (h - 0.4), -LIFT_DEEP + 0.4)
            v.tube([a, b], 0.1, steel, n=5)
    # rails along the north and east
    rails = [((0.5, h - 0.3, 0.45), (2 * h - 1.0, 0.6, 0.9)), ((h - 0.3, -0.3, 0.45), (0.6, 2 * h - 0.6, 0.9))]
    for center, size in rails:
        rbox(v, center, size, darkwood, r=0.08)
        v.box((center[0], center[1], 0.93), (size[0] + 0.04, size[1] + 0.04, 0.08), trim)
    # both rails as one solid, 2 cm inside of the deck's edge and sunk into it, so it shares no corner or face with the deck
    o, i = h - 0.02, h - 0.6
    steps = [q * o for q in (-1, -0.5, 0, 0.5)]
    ell = [(o, -o), *[(o, q) for q in steps[1:]], (o, o), *[(-q, o) for q in steps[1:]], (1.0 - o, o), (1.0 - o, i), *[(q, i) for q in steps[1:]], (i, i), *[(i, -q) for q in steps[1:]], (i, -o)]
    c.loft([[(x, y, z) for x, y in ell] for z in (-0.3, 0.9)], darkwood)
    # straps round the neck: rings behind the north rail
    ny = NECK[1] - LIFT_Y
    nx = NECK[0] - LIFT_X
    for z in (0.4, -2.6):
        looks.annulus(v, 3.1, 3.35, z - 0.25, z + 0.25, leather, n=28, matrix=T((nx, ny, 0)))
        for sx in (-1.6, 1.6):
            v.tube([(sx + nx * 0.2, h, z), (nx + sx * 0.9, ny - 3.2, z)], 0.12, leather, n=5)
    v.lathe([(0.3, 0.0), (0.3, 0.6)], brass, n=10, matrix=T((nx, ny - 3.4, 0.1)) @ R(d(90), 4, "X"))
    # collision: the deck and cage as one block with a grid on top, sides cut every 2 m
    block(c, 2 * h, 2 * h, LIFT_DEEP, wood, 2.0)
    k.prop("sumo_film_dino_lift", "Dino gate harness platform", v, c, ground="asphalt", friction=0.9, reach=8)


def block(m, sx, sy, deep, mat, cell):
    """A block that cars drive on, its top at z 0: a grid on top and its sides cut so that no edge is longer than cell"""
    nx, ny, nz = max(1, round(sx / cell)), max(1, round(sy / cell)), max(1, round(deep / cell))
    xs, ys = [-sx / 2 + sx * i / nx for i in range(nx + 1)], [-sy / 2 + sy * j / ny for j in range(ny + 1)]
    verts, ids = [], {}

    def v(key, p):
        if key not in ids:
            ids[key] = len(verts)
            verts.append(p)
        return ids[key]
    faces = [(v(("t", i, j), (xs[i], ys[j], 0)), v(("t", i + 1, j), (xs[i + 1], ys[j], 0)), v(("t", i + 1, j + 1), (xs[i + 1], ys[j + 1], 0)),
              v(("t", i, j + 1), (xs[i], ys[j + 1], 0))) for i in range(nx) for j in range(ny)]
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]

    def at(key, h):
        i, j = key
        return v(("t", i, j), (xs[i], ys[j], 0)) if h == 0 else v(("s", i, j, h), (xs[i], ys[j], -deep * h / nz))
    for h in range(nz):
        for a, b in zip(rim, rim[1:] + rim[:1]):
            faces.append((at(a, h + 1), at(b, h + 1), at(b, h), at(a, h)))

    def under(i, j):  # the bottom: a grid too, its rim is the lowest ring of the sides
        return at((i, j), nz) if i in (0, nx) or j in (0, ny) else v(("b", i, j), (xs[i], ys[j], -deep))
    faces += [(under(i, j + 1), under(i + 1, j + 1), under(i + 1, j), under(i, j)) for i in range(nx) for j in range(ny)]
    m.add(verts, faces, mat)


def longneck():
    """The long-neck, fixed, standing in the lake: body, legs, and the neck that rises behind the platform up to where its head nods"""
    v, far = Mesh(), Mesh()
    x, y = NECK
    trunk = [(y + 0.6, -2.6, 2.4, 2.4, 2.4), (y + 2.6, -1.4, 4.6, 4.2, 4.0), (y + 6.5, 1.4, 7.4, 6.6, 6.0), (y + 11.5, 2.8, 8.4, 7.8, 6.8), (y + 16.5, 2.4, 7.6, 7.0, 6.0), (y + 20.5, 0.8, 5.0, 4.8, 4.4),
             (y + 23.5, -0.6, 3.0, 3.0, 3.0), (y + 24.6, -1.0, 2.4, 2.4, 2.4)]
    flesh(v, trunk, neckskin, n=20, step=1.8, matrix=T((x, 0, 0)), long=16.0)
    flesh(far, trunk[::2] + [trunk[-1]], neckskin, n=8, step=20, matrix=T((x, 0, 0)))
    for sx in (-1, 1):
        for yy in (y + 6.0, y + 16.5):
            flesh(v, [(yy, 1.0, 2.0, 2.6, 2.6), (yy + 0.3, -3.5, 2.3, 2.3, 2.3), (yy, -8.0, 1.8, 1.8, 1.8), (yy, -12.5, 2.0, 2.0, 2.0)], neckskin, n=12, step=2.4, matrix=T((x + sx * 5.2, 0, 0)))
    line = [(y, -5.0, 2.95, 2.95, 2.95), (y, 3.0, 2.85, 2.85, 2.85), (y - 0.1, 9.5, 2.7, 2.7, 2.7), (y - 1.2, 16.0, 2.3, 2.35, 2.35), (y - 3.4, 22.0, 2.0, 2.05, 2.05), (y - 6.6, 26.6, 1.8, 1.85, 1.9), (y - NECK_TOP[0], NECK_TOP[1], 1.75, 1.75, 1.8)]
    for m, lod in ((v, False), (far, True)):
        m.bm.verts.ensure_lookup_table()
        first = len(m.bm.verts)
        flesh(m, line[::2] if lod else line, neckskin, up=-1, n=7 if lod else 16, step=20 if lod else 1.8, matrix=T((x, 0, 0)), long=16.0)
        m.bm.verts.ensure_lookup_table()
        for q in m.bm.verts[first:]:  # above the straps the neck bends out sideways and back, so from the front it is no pole
            q.co.x += 2.6 * sin(pi * min(1.0, max(0.0, (q.co.z - 10.0) / (NECK_TOP[1] - 10.0)))) ** 1.3
    k.static(A + "Longneck", v, far=far)


def neck_head():
    """The long-neck's head on the top of its neck, nodding: a decor part. The neck's top is the origin, the head looks to -y"""
    v = Mesh()
    flesh(v, [(1.4, -0.7, 1.75, 1.8, 1.85), (-0.4, 0.1, 1.7, 1.75, 1.8), (-1.8, 0.3, 1.65, 1.8, 1.7), (-3.2, 0.2, 1.85, 1.95, 1.6), (-4.8, -0.2, 1.55, 1.45, 1.1), (-6.3, -0.5, 1.4, 1.0, 0.75), (-7.3, -0.6, 1.0, 0.7, 0.5),
              (-7.6, -0.6, 0.5, 0.35, 0.3)], neckskin, up=-1, n=16, step=0.8, long=16.0, v0=0.3)
    flesh(v, [(-1.9, -1.45, 1.2, 0.5, 0.5), (-4.2, -1.9, 1.15, 0.4, 0.55), (-6.0, -2.15, 1.05, 0.3, 0.45), (-6.8, -2.15, 0.5, 0.2, 0.25)], hidegreen, up=-1, n=14)  # the lower jaw, chewing
    flesh(v, [(-3.0, -1.35, 1.0, 0.35, 0.4), (-6.4, -1.55, 0.85, 0.3, 0.3)], mouth, up=-1, n=6)
    v.ball((0, -3.9, 1.35), 0.95, hidegreen, n=12, scale=(0.75, 1.3, 1.0))  # the crest with the nostrils
    for s in (-1, 1):
        v.ball((s * 1.62, -3.5, 0.75), 0.42, eye, n=10)
        v.ball((s * 1.86, -3.62, 0.76), 0.26, black, n=8)
        v.ball((s * 1.5, -3.4, 1.18), 0.5, hidegreen, n=8, scale=(0.7, 1.4, 0.4))
        v.ball((s * 0.42, -4.85, 1.45), 0.16, black, n=6)
    for i in range(12):  # a bunch of leaves in its mouth
        a = d(-90 + 14 * (i - 5.5))
        blade(v, (0.16 * (i - 5.5), -6.6, -1.35), (cos(a), sin(a), 0.1), 2.0 + 0.4 * (i % 3), 0.7, leaflight if i % 2 else leaf, droop=0.5)
    k.decor(A + "NeckHead", v)


def neck_tail():
    v = Mesh()
    v.tube([(0, -0.6, 0), (1.0, 2.5, -0.4), (4.0, 6.5, -1.6), (8.5, 9.5, -2.4), (13.0, 11.0, -2.8), (17.0, 11.5, -2.6)], [2.4, 2.1, 1.5, 0.9, 0.45, 0.08], hidegreen, n=12)
    k.decor(A + "NeckTail", v)


# ---------------------------------------------------------------- the jeeps

def jeep(v, matrix, swing=False):
    """A striped tour jeep, its front to +x, its wheels on z 0, 4.4 m long and 2 m wide"""
    q = matrix
    rbox(v, (0.1, 0, 0.82), (4.3, 1.96, 0.78), cream, r=0.12, matrix=q)
    rbox(v, (1.45, 0, 1.2), (1.4, 1.9, 0.2), cream, r=0.08, matrix=q)
    rbox(v, (-0.5, 0, 1.92), (2.4, 1.94, 0.12), cream, r=0.05, matrix=q)
    for s in (-1, 1):
        v.box((0.05, s * 0.99, 0.95), (4.22, 0.03, 0.22), stripe, matrix=q)
        v.box((0.05, s * 0.99, 0.72), (4.22, 0.03, 0.12), orange, matrix=q)
        for x in (0.65, -1.7):
            v.tube([(x, s * 0.9, 1.2), (x + (0.15 if x > 0 else 0), s * 0.9, 1.88)], 0.05, cream, n=5, matrix=q)
        for x in (1.42, -1.42):  # wheels
            looks.revolve(v, [(0.2, -0.15), (0.42, -0.15), (0.42, 0.15), (0.2, 0.15)], black, n=14, matrix=q @ T((x, s * 0.9, 0.42)) @ R(d(90), 4, "X"))
            looks.revolve(v, [(0.05, -0.16), (0.22, -0.16), (0.22, 0.16), (0.05, 0.16)], chrome, n=8, matrix=q @ T((x, s * 0.9, 0.42)) @ R(d(90), 4, "X"))
            v.box((x, s * 0.92, 0.88), (1.1, 0.24, 0.12), cream, matrix=q)
        v.ball((2.26, s * 0.62, 0.95), 0.13, lamp, n=8, matrix=q)
        v.ball((-2.14, s * 0.7, 0.95), 0.1, redlamp, n=6, matrix=q)
    v.box((0.66, 0, 1.55), (0.06, 1.8, 0.6), glass, matrix=q @ T((0.66, 0, 1.55)) @ R(d(-20), 4, "Y") @ T((-0.66, 0, -1.55)))
    v.tube([(2.32, -0.85, 0.55), (2.45, -0.85, 0.75), (2.45, 0.85, 0.75), (2.32, 0.85, 0.55)], 0.05, chrome, n=5, matrix=q)
    looks.revolve(v, [(0.15, -0.12), (0.38, -0.12), (0.38, 0.12), (0.15, 0.12)], black, n=12, matrix=q @ T((-2.32, 0, 1.0)) @ R(d(90), 4, "Y"))
    v.box((-0.5, 0, 2.02), (0.3, 1.6, 0.1), steel, matrix=q)
    for y in (-0.5, 0, 0.5):
        v.ball((-0.5, y, 2.08), 0.08, lamp, n=6, matrix=q)
    if swing:  # broken glass and a bent bumper: it has fallen into the tree
        v.tube([(2.3, -0.9, 0.5), (2.6, 0.0, 0.3), (2.3, 0.9, 0.5)], 0.06, chrome, n=5, matrix=q)


def tour_jeep():
    v, c = Mesh(), Mesh()
    jeep(v, M())
    for s in (-1, 1):  # the guide wheels under it, on the rail
        v.box((0, s * 0.75, 0.15), (3.2, 0.12, 0.3), steel)
    c.box((0.1, 0, 1.05), (4.4, 2.0, 2.1), cream)
    k.static(A + "TourJeep", v, c)


def jeep_model():
    """The jeep hanging nose down from its cable, which is tied to a branch at the origin; it swings along y"""
    v, c = Mesh(), Mesh()
    hang = T((0, -0.97, -JEEP_LOW + 2.45)) @ R(d(90), 4, "Z") @ R(d(90), 4, "Y")
    jeep(v, hang, swing=True)
    top = -JEEP_LOW + 4.9
    v.tube([(0, 0, 0.3), (0, 0, top - 0.1)], 0.06, steel, n=5)
    for q in (-0.7, 0.7):
        v.tube([(0, 0, top + 0.6), (q, -0.3, top - 0.05)], 0.04, steel, n=4)
    v.lathe([(0.25, -0.2), (0.25, 0.3)], steel, n=8, matrix=T((0, 0, 0)) @ R(d(90), 4, "X"))
    column(c, -1.05, 1.05, -0.97, 1.13, -JEEP_LOW, top, cream, cell=1.5)
    k.prop("sumo_film_dino_jeep", "Dino gate jeep in a tree", v, c, ground="metal", friction=0.5, reach=16)


# ---------------------------------------------------------------- around: trees, the lookout, the hut, crates, the lake, jungle, mountains

def tree(v, foot, high, crown_, mat_bark=None, far=None, branches=6):
    """A jungle giant: a trunk with buttress roots and clouds of leaves in layers around its top"""
    fx, fy, fz = foot
    v.lathe([(crown_ * 0.36, fz - 4), (crown_ * 0.22, fz + 2), (crown_ * 0.13, fz + high * 0.4), (crown_ * 0.1, fz + high * 0.8), (crown_ * 0.07, fz + high)], mat_bark or bark, n=10,
            wave=lambda i, a, r, z: (r * (1 + (0.45 if i < 2 else 0.1) * cos(5 * a)), z), matrix=T((fx, fy, 0)), uv=3.0)
    for i in range(branches):
        a = 2 * pi * i / branches + 0.4
        r = crown_ * (0.72 + 0.2 * (i % 2))
        p = (fx + r * cos(a), fy + r * sin(a), fz + high * (0.76 + 0.09 * (i % 3)))
        v.tube([(fx, fy, fz + high * 0.6), (fx + r * 0.5 * cos(a), fy + r * 0.5 * sin(a), fz + high * 0.72), p], [crown_ * 0.06, crown_ * 0.04, crown_ * 0.02], mat_bark or bark, n=5)
        crown(v, p, (crown_ * 0.46, crown_ * 0.46, crown_ * 0.24), 19, crown_ * 0.34, far)
    crown(v, (fx, fy, fz + high + crown_ * 0.12), (crown_ * 0.62, crown_ * 0.62, crown_ * 0.32), 30, crown_ * 0.36, far)
    if far:
        far.tube([(fx, fy, fz - 4), (fx, fy, fz + high)], crown_ * 0.13, mat_bark or bark, n=5)


def jungle_tree():
    v, far = Mesh(), Mesh()
    tree(v, (0, 0, 0), 22.0, 9.0, far=far, branches=5)
    for i in range(5):  # lianas
        a = 1.3 * i
        v.tube([(6.0 * cos(a), 6.0 * sin(a), 17.0), (6.3 * cos(a), 6.2 * sin(a), 9.0 + i)], 0.07, leaf, n=3)
    k.static(A + "Tree", v, far=far)


def bush():
    """Undergrowth for the ground below the park: two heaps of leaves and a big-leaved plant"""
    v, far = Mesh(), Mesh()
    crown(v, (0, 0, 1.6), (3.6, 3.2, 2.4), 34, 2.3, far)
    crown(v, (3.8, 1.6, 0.9), (2.4, 2.2, 1.7), 20, 1.9, far)
    tuft(v, (-2.8, 2.6, 0.0), 9, 4.2)
    k.static(A + "Bush", v, far=far)


def fence():
    """8 m of electric fence for an edge that is closed, solid: a concrete barrier, posts with an outward arm and a yellow lamp, cables"""
    v, c = Mesh(), Mesh()
    v.loft([[(x, y, z) for y, z in ((-0.25, -0.5), (0.25, -0.5), (0.25, 0.25), (0.14, 0.9), (-0.14, 0.9), (-0.25, 0.25))] for x in (-3.98, 3.98)], concrete)
    for i in range(8):
        v.box((-3.5 + i, 0, 0.72), (0.98, 0.42, 0.2), trim if i % 2 else black)
    for x in (-2.0, 2.0):
        rbox(v, (x, 0, 2.0), (0.24, 0.24, 2.6), steel, r=0.04)
        v.tube([(x, 0, 3.2), (x, -0.7, 3.9)], 0.08, steel, n=5)
        v.ball((x, 0, 3.55), 0.26, lamp, n=8)
        for h in (1.2, 1.65, 2.1, 2.55, 3.0):
            v.box((x, 0.17, h), (0.16, 0.12, 0.12), cream)
    for h in (1.2, 1.65, 2.1, 2.55, 3.0):
        v.tube([(-4, 0.24, h), (4, 0.24, h)], 0.035, chrome, n=4)
    turn = T((0, 0.3, 2.1)) @ R(d(-90), 4, "X") @ R(d(45), 4, "Z")
    v.box((0, 0, 0), (1.0, 1.0, 0.05), trim, matrix=turn)
    v.loft([[(0.17, -0.42, z), (-0.16, 0.04, z), (0.02, 0.04, z), (-0.17, 0.42, z), (0.16, -0.04, z), (-0.02, -0.04, z)] for z in (0.03, 0.05)], black, matrix=turn @ R(d(-45), 4, "Z"))
    c.box((0, 0, 1.4), (8.0, 0.5, 3.8), concrete)
    k.static(A + "Fence", v, c)


def jeep_tree():
    """The giant tree west of the bridge, its branch reaching over the bridge to where the jeep hangs"""
    v, far = Mesh(), Mesh()
    fx, fy = -47.0, -6.0
    px, py, pz = JEEP_PIVOT
    branch = [(fx + 1.2, fy + 0.6, 12.0), (fx + 6.0, fy + 2.5, 15.2), (px - 5.0, py - 0.8, 15.6), (px + 0.4, py, pz + 0.9)]
    v.tube(branch, [1.4, 1.0, 0.75, 0.45], bark, n=10)
    far.tube(branch, [1.4, 0.8, 0.5, 0.3], bark, n=5)
    v.tube([(px + 0.4, py, pz + 0.9), (px + 3.5, py + 0.8, pz + 2.6), (px + 6.0, py + 1.5, pz + 3.0)], [0.4, 0.25, 0.1], bark, n=6)
    for p in ((px - 3.0, py - 0.5, pz + 2.5), (px + 4.5, py + 1.2, pz + 3.6), (px - 9.0, py - 1.0, pz + 3.5)):
        lump(v, p, (3.0, 2.4, 1.6), leaf, detail=1, rough=0.25)
    for i in range(6):  # lianas hanging from the branch
        p = Vector(branch[1]).lerp(Vector(branch[2]), i / 5)
        v.tube([p, p + Vector((0.3, 0.2, -4.0 - 1.4 * (i % 3)))], 0.07, leaf, n=4)
    v.lathe([(0.4, -0.4), (0.4, 0.4)], steel, n=10, matrix=T((px, py, pz)) @ R(d(90), 4, "X"))  # the shackle the cable hangs from
    k.static(A + "JeepTree", v, far=far)


def lookout():
    """Under and around the treetop lookout: stilts into the lake, the tree it is built against, a hut roof on poles at the far corner"""
    v, far = Mesh(), Mesh()
    x0, x1, y0, y1 = LOOK
    for x in (x0 + 1.2, (x0 + x1) / 2, x1 - 1.2):
        for y in (y0 + 1.2, y1 - 1.2):
            v.lathe([(0.45, -12.0), (0.42, LOOK_UP - 1.5)], bark, n=8, matrix=T((x, y, 0)))
            far.tube([(x, y, -12), (x, y, LOOK_UP - 1.5)], 0.45, bark, n=4)
    for y in (y0 + 1.2, y1 - 1.2):
        v.tube([(x0 + 1.2, y, -2.0), ((x0 + x1) / 2, y, LOOK_UP - 1.8), (x1 - 1.2, y, -2.0)], 0.2, bark, n=5)
    for i in range(5):  # a rope bridge to the tree, out of reach, and a few lanterns
        v.ball((x0 + 1.0 + 3.0 * i, y1 - 0.5, LOOK_UP + 4.0 + 0.4 * (i % 2)), 0.25, lamp, n=8)
    looks.rope(v, (x0 + 0.5, y1 - 0.5, LOOK_UP + 4.6), (x1 - 0.5, y1 - 0.5, LOOK_UP + 4.6), 0.8, 0.04, rope, parts=10)
    for x in (x0 + 0.5, x1 - 0.5):
        v.tube([(x, y1 - 0.5, LOOK_UP + 6), (x, y1 + 2.0, LOOK_UP + 9)], 0.12, bark, n=5)
    k.static(A + "Lookout", v, far=far)


def hut():
    """The visitors' hut at the south edge of the plaza, with a lit window, a counter and the sign of the tour"""
    v, c = Mesh(), Mesh()
    rbox(v, (0, -41.8, 1.6), (9.0, 4.2, 3.2), wood, r=0.1)
    v.loft([[(-5.2, -44.4, 3.2), (5.2, -44.4, 3.2), (5.2, -39.0, 3.2), (-5.2, -39.0, 3.2)], [(-4.6, -43.0, 4.8), (4.6, -43.0, 4.8), (4.6, -40.6, 4.8), (-4.6, -40.6, 4.8)]], leaf)
    for x in (-3.0, 3.0):
        v.box((x, -39.68, 1.7), (2.2, 0.06, 1.2), window)
        v.box((x, -39.62, 1.06), (2.5, 0.25, 0.12), darkwood)
    v.box((0, -39.68, 1.2), (1.2, 0.06, 2.2), darkwood)
    looks.letters(v, "TOURS", 0.55, 0.06, letter, T((0, -39.1, 3.7)) @ R(pi, 4, "Z"))
    v.box((0, -39.15, 3.7), (3.6, 0.06, 0.8), darkwood)
    for x in (-4.4, 4.4):
        v.ball((x, -39.3, 3.1), 0.18, lamp, n=8)
    c.box((0, -41.8, 1.6), (9.0, 4.2, 3.2), wood)
    k.static(A + "Hut", v, c)


def crate():
    v, c = Mesh(), Mesh()
    rbox(v, (0, 0, 0.8), (1.6, 1.6, 1.6), wood, r=0.06)
    for s in (-1, 1):
        for axis in range(3):
            for q in (-1, 1):
                center = [0, 0, 0.8]
                center[axis] += s * 0.81
                size = [1.64, 1.64, 1.64]
                size[axis] = 0.04
                size[(axis + 1) % 3] = 0.16
                center[(axis + 1) % 3] += q * 0.7
                v.box(tuple(center), tuple(size), darkwood)
    looks.letters(v, "FEED", 0.25, 0.02, black, T((0, -0.83, 1.0)))
    c.box((0, 0, 0.8), (1.6, 1.6, 1.6), wood)
    k.static(A + "Crate", v, c)


def log_():
    v, c = Mesh(), Mesh()
    v.lathe([(0.0, -4.5), (0.75, -4.48), (0.82, -4.3), (0.85, 0.0), (0.8, 4.3), (0.7, 4.5), (0.0, 4.5)], [darkwood, bark, bark, bark, bark, darkwood, darkwood, darkwood], n=14,
            matrix=T((0, 0, 0.8)) @ R(d(90), 4, "Y"))
    v.tube([(1.0, 0.6, 1.2), (1.4, 1.6, 1.9), (1.3, 2.4, 2.1)], [0.25, 0.15, 0.06], bark, n=5)
    lump(v, (1.3, 2.4, 2.2), (0.6, 0.6, 0.35), leaf, detail=1)
    c.box((0, 0, 0.8), (9.0, 1.6, 1.6), bark)
    k.static(A + "Log", v, c)


def palm():
    v, far = Mesh(), Mesh()
    line = [(0, 0, -6), (0.2, 0, 1), (0.9, 0, 6.5), (2.0, 0, 11)]
    v.tube(line, [0.6, 0.45, 0.36, 0.3], bark, n=8)
    far.tube(line, 0.4, bark, n=4)
    for i in range(11):
        leaf_shape(v, (2.0, 0, 11), 2 * pi * i / 11 + 0.1, 5.5, 1.6, 40 if i % 2 else 18, leaflight if i % 3 == 0 else leaf, fold=0.35, parts=4)
        leaf_shape(far, (2.0, 0, 11), 2 * pi * i / 11 + 0.1, 5.0, 1.6, 5, leaf, fold=0.3, parts=1)
    k.static(A + "Palm", v, far=far)


def ground_height(x, y):
    """The jungle floor: a flat valley below the park, hills around it, a ridge behind it, a basin for the lake"""
    out = max(-58 - x, x - 56, -54 - y, 0) if y < 60 else max(-64 - x, x - 60, 0)
    north = max(0.0, y - (88 - 0.12 * abs(x)))
    z = -11.5 + 1.2 * HILLS(Vector((x, y, 0))) + 16 * (1 - cos(min(pi, out / 60 * pi))) / 2 + 44 * (1 - cos(min(pi, north / 58 * pi))) / 2
    z += (out + north) * 0.09 * HILLS(Vector((x, y, 50)) * 1.6)
    if -66 < x < 14 and 36 < y < 92:  # the lake
        z -= 5 * min(1, (x + 66) / 8, (14 - x) / 8, (y - 36) / 6, (92 - y) / 4)
    return max(-30.0, min(z, -5.0))  # below the floors everywhere: the park floats over a sea of treetops, and the vote picture stays close


HILLS = bump(9, 24.0)


def scenery():
    """The jungle floor with hills round the park and a ridge behind it, the lake, and a cliff with a waterfall that the gate frames"""
    v = Mesh()
    nx, ny = 36, 42
    xs, ys = [-137 + 271 * i / nx for i in range(nx + 1)], [-150 + 317 * j / ny for j in range(ny + 1)]
    top = [(x, y, ground_height(x, y)) for y in ys for x in xs]
    faces, mats = [], []
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
            mats.append(grass)
    n = len(top)
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    ids = [j * (nx + 1) + i for i, j in rim]
    verts = top + [(top[q][0], top[q][1], -34.0) for q in ids]
    for q in range(len(ids)):
        r = (q + 1) % len(ids)
        faces.append((n + q, n + r, ids[r], ids[q]))
        mats.append(rock)
    faces.append(tuple(n + q for q in reversed(range(len(ids)))))
    mats.append(rock)
    v.add(verts, faces, mats, uv=11.0)
    looks.plate(v, rect(-70.0, 18.0, 34.0, 92.0), -9.6, 0.2, water, uv=9.0)
    k.static(A + "Ground", v)

    v, far = Mesh(), Mesh()  # the cliff: pillars of rock in steps, with the falls between them
    fx, fy, high = FALLS
    for dx, dy, w, h in ((-18, 4, 9, high - 7), (-11.5, 1.5, 7.5, high + 2), (0, 4.5, 11, high - 0.6), (11.5, 1.5, 7.5, high + 4), (18.5, 4, 9.5, high - 4), (27, 7, 9, high - 13), (-27, 7, 9, high - 15)):
        rings = []
        for i in range(8):
            t = i / 7
            z = -16 + (h + 16) * t
            rings.append([(fx + dx + w * (1.12 - 0.22 * t) * looks_pow(cos(2 * pi * q / 10)) * (1 + 0.22 * (rng.random() - 0.5)), fy + dy + w * 0.75 * (1.12 - 0.22 * t) * looks_pow(sin(2 * pi * q / 10)) * (1 + 0.22 * (rng.random() - 0.5)),
                           z + (0.8 * (rng.random() - 0.5) if i < 7 else 0)) for q in range(10)])
        v.loft(rings, rock, uv=7.0)
        lump(v, (fx + dx, fy + dy, h), (w * 0.95, w * 0.7, 1.3), grass, detail=1, rough=0.2)
        for i in range(5):
            a = -pi * (i + 0.5) / 5
            tuft(v, (fx + dx + w * 0.8 * cos(a), fy + dy + w * 0.6 * sin(a), h + 0.4 - (7 * rng.random() if i % 2 else 0)), 6, 3.0)
    y0 = fy - 5.4
    rows = [(y0 + 6.5, high + 0.5), (y0 + 1.5, high + 0.35), (y0 - 0.6, high - 1.6), (y0 - 1.6, high * 0.6), (y0 - 2.4, high * 0.25), (y0 - 3.0, -9.5)]
    bulge = [(q / 5 - 1, 0.9 * (rng.random() - 0.6)) for q in range(11)]
    v.loft([[(fx + e * (5.2 + 1.2 * i / 5) + 0.5 * (rng.random() - 0.5), y + b, z) for e, b in bulge + [(1, 1.8), (-1, 1.8)]] for i, (y, z) in enumerate(rows)], falls, uv=6.0)
    for i in range(12):  # threads of foam in it and spray at its foot
        x, start = fx + (i - 5.5) * 0.85 + 0.5 * rng.random(), int(rng.random() * 3)
        part = rows[1 + start:]
        v.tube([(x + 0.25 * j * (rng.random() - 0.5), y - 0.45 - 0.25 * (i % 2), z) for j, (y, z) in enumerate(part)], [0.04, *[0.12 + 0.12 * rng.random() for _ in part[1:]]], foam, n=4)
    for i in range(11):
        lump(v, (fx + (i - 5) * 1.15, y0 - 3.6 - 1.3 * rng.random(), -9.3), (1.5, 1.2, 0.9 + 0.8 * rng.random()), foam, detail=1, rough=0.3)
    far.box((fx, fy + 4, high / 2 - 8), (44, 10, high), rock)
    far.box((fx, y0 - 1.6, high / 2 - 4.5), (9, 1, high + 9), falls)
    k.static(A + "Falls", v, far=far)


def planting(a):
    """The jungle right beside the roads: trees, palms and undergrowth on the ground below, none over the floors, the way through the gate
    to the falls kept open"""
    keep = [(-34, 34, -44, -6), (-38, 34, 6, 46), (34, 48, -34, 34), (-52, -38, 6, 58), (-68, -14, 46, 92), (-13, 17, 46, 100), (-58, -26, -12, 6)]

    def room(x, y):
        return min(hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)) for x0, x1, y0, y1 in keep)
    near = np.random.default_rng(7)
    placed = []
    for kind, count, least, most, apart in (("Tree", 18, 7.0, 12.0, 10.0), ("Palm", 13, 3.6, 10.0, 9.0), ("Bush", 30, 3.0, 14.0, 7.0)):
        done = 0
        for _ in range(9000):
            if done == count:
                break
            x, y = near.random() * 210 - 104, near.random() * 220 - 96
            size = (0.55 + 0.3 * near.random()) if kind == "Tree" else 1.0
            r = room(x, y)
            if not (-64 < x < 54 and -54 < y < 90) or not least * (size if kind == "Tree" else 1) < r < most or any(hypot(x - px, y - py) < (apart if kind == k_ else 4.0) for px, py, k_ in placed):
                continue
            placed.append((x, y, kind))
            z = ground_height(x, y) - 0.4
            if kind == "Palm":
                z = max(z, -9.0) + 3 * near.random()
            a.put(A + kind, round(x, 2), round(y, 2), round(z, 2), turn=round(360 * near.random()), scale=round(size * (1.1 if kind == "Bush" else 1), 2), solid=False)
            done += 1
        print(f"planted {done} {kind}")


# ---------------------------------------------------------------- decor that moves

def flames():
    """A fire of tongues, 5 m high, for the braziers"""
    v = Mesh()
    for i in range(10):
        a = 2.4 * i
        r = 0.35 + 0.13 * i
        h = 5.0 - 0.32 * i
        v.loft([[(r * cos(a) + w * cos(q * pi / 3) + b, r * sin(a) + w * sin(q * pi / 3), z * h) for q in range(6)] for w, z, b in ((0.55, 0.0, 0), (0.62, 0.25, 0.1), (0.36, 0.6, -0.15), (0.02, 1.0, 0.15))], flame if i % 3 else core)
    v.lathe([(1.1, 0.0), (0.9, 1.0), (0.35, 2.4), (0.0, 3.6)], core, n=8)
    k.decor(A + "Flames", v)


def beacon():
    """A rotating warning lamp: a dome lit on two sides, on the posts by the slots"""
    v = Mesh()
    v.lathe([(0.45, -0.3), (0.45, 0.0)], steel, n=12)
    for s in (-1, 1):
        v.ball((s * 0.18, 0, 0.3), 0.32, lamp, n=10, scale=(0.7, 1.0, 1.0))
    v.lathe([(0.4, 0.0), (0.42, 0.35), (0.25, 0.65), (0.0, 0.7)], blur, n=12)
    k.decor(A + "Beacon", v)


def pterosaur():
    """A flying reptile with its wings spread, flying along +y"""
    v = Mesh()
    v.ball((0, 0, 0), 0.5, ptero, n=10, scale=(0.7, 2.2, 0.6))
    v.ball((0, 1.5, 0.25), 0.4, ptero, n=8, scale=(0.6, 1.3, 0.7))
    v.loft([[(0, 2.0, 0.2), (0.12, 2.0, 0.3), (0, 2.0, 0.4)], [(0, 3.4, 0.25), (0.02, 3.4, 0.27), (0, 3.4, 0.29)]], ptero)
    v.loft([[(0, 1.3, 0.5), (0.05, 1.3, 0.55), (0, 1.0, 0.6)], [(0, 0.5, 1.3), (0.02, 0.5, 1.32), (0, 0.4, 1.3)]], ptero)
    for s in (-1, 1):
        v.loft([[(s * 0.3, 0.8, 0.0), (s * 0.3, -0.6, 0.0), (s * 0.3, 0.1, 0.06)],
                [(s * 3.0, 1.1, 0.6), (s * 3.0, -0.2, 0.5), (s * 3.0, 0.5, 0.62)],
                [(s * 5.8, 0.2, 0.2), (s * 5.8, -0.1, 0.2), (s * 5.8, 0.05, 0.24)]], ptero)
    k.decor(A + "Ptero", v)


def searchlight():
    """A searchlight on a post top whose beam sweeps the sky: the beam points up along +z, tilted over +y"""
    v = Mesh()
    v.lathe([(0.6, -0.5), (0.7, 0.3), (0.65, 0.5)], steel, n=12)
    v.lathe([(0.55, 0.49), (0.55, 0.52)], lamp, n=12)
    v.lathe([(0.55, 0.5), (1.9, 14.0), (0.02, 14.1)], beam, n=14)
    k.decor(A + "Searchlight", v)


def helicopter():
    """The park's helicopter on its round over the jungle, flying along +y"""
    v = Mesh()
    v.ball((0, 0, 0), 1.0, olive, n=12, scale=(1.3, 2.2, 1.1))
    v.ball((0, 1.3, 0.1), 0.8, glass, n=10, scale=(1.2, 1.0, 0.9))
    v.tube([(0, -1.6, 0.3), (0, -6.5, 0.9)], [0.45, 0.18], olive, n=8)
    v.box((0.2, -6.4, 1.5), (0.1, 0.8, 1.4), olive)
    v.lathe([(0.0, 0.0), (6.0, 0.0), (6.0, 0.06), (0.0, 0.06)], blur, n=24, matrix=T((0, 0, 1.6)))
    for s in (-1, 1):
        v.tube([(s * 1.1, 1.4, -1.5), (s * 1.1, -1.6, -1.5)], 0.08, steel, n=5)
        v.ball((s * 0.9, 2.3, -0.4), 0.12, lamp, n=6)
    v.ball((0, -6.6, 0.9), 0.15, redlamp, n=6)
    k.decor(A + "Heli", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=6)
    for name in ("Floors", "Post", "Wall", "Hut"):
        a.put(A + name, 0, 0)
    a.put(A + "Post", 0, 0, turn=180)
    for x, y, turn in ((-12.0, -20.0, 0), (18.0, -41.37, 90), (-22.5, 13.0, 28)):  # the tour's jeep on its rail, one parked, one stuck in the mud
        a.put(A + "TourJeep", x, y, turn=turn)
    for x in (-30.0, -22.0, -14.0, 14.0, 22.0, 30.0):  # closed edges: behind the plaza and behind the paddock
        a.put(A + "Fence", x, PLAZA_Y0 + 0.3)
    for x in (30.0, 22.0, 14.0, 6.0, -2.0, -10.0, -18.0):
        a.put(A + "Fence", x, PAD_Y1 - 0.3, turn=180)
    for name in ("Lintel", "Rex", "Longneck", "JeepTree", "Lookout", "Ground", "Falls"):
        a.put(A + name, 0, 0, solid=False)
    for x, y, turn, stack in ((-28.5, -42.67, 0, 2), (-23.0, -42.67, 0, 1), (31.5, -16.0, 20, 2), (-10.0, 44.67, 0, 1), (30.5, 44.67, 0, 2)):
        for q in range(stack):  # a stack has the same outline, so nothing sticks out where a wheel could catch
            a.put(A + "Crate", x, y, 1.6 * q, turn=turn)
    a.put(A + "Log", 14.0, 24.0, turn=12)
    a.put(A + "Log", -27.0, 26.0, turn=-70)
    a.put(A + "Tree", -47.0, -6.0, -13.0, turn=40, scale=1.3, solid=False)  # the jeep hangs from this one
    a.put(A + "Tree", -59.0, 63.0, -12.0, scale=1.25, solid=False)  # and the lookout is built against this one
    planting(a)
    sky, warm, fire, green, red_, sodium = (0.6, 0.75, 1.0), (1.0, 0.82, 0.55), (1.0, 0.5, 0.15), (0.55, 1.0, 0.45), (1.0, 0.35, 0.2), (1.0, 0.72, 0.3)
    white_ = (1.0, 0.94, 0.82)
    for x, y, z, color, bright, radius in ((-22, -26, 12, warm, 11, 44), (6, -28, 12, warm, 11, 44), (28, -30, 12, warm, 10, 42), (21, -19, 11, white_, 13, 42), (30, -8, 15, white_, 11, 38),
                                           (13, 12, 13, white_, 11, 40), (0, -8, 13, fire, 12, 42), (-32, -8, 11, sky, 10, 40), (46, -10, 12, sodium, 10, 42), (46, 24, 12, sodium, 10, 42),
                                           (-16, 22, 13, green, 11, 45), (12, 34, 13, green, 11, 45), (0, 9, 14, fire, 10, 40), (-27, 44, 24, white_, 12, 42), (-46, 40, 15, warm, 11, 44),
                                           (-50, 16, 12, sky, 9, 40), (3, 82, 14, (0.55, 0.85, 1.0), 13, 45), (34, -1, 9, white_, 10, 36)):
        a.light(x, y, z, color, bright, radius)
    for i, x in enumerate((-25.0, -15.0, -5.0, 5.0, 15.0, 25.0)):
        a.spawn(x, -33.0, 90)
    for i, x in enumerate((-24.0, -14.0, -4.0, 6.0, 16.0, 26.0)):
        a.spawn(x, 38.0, -90)
    for x, y, z in ((0.0, 0.0, 0.0), (13.0, -15.0, 0.0), (-20.0, -36.0, 0.0), (25.0, -38.0, 0.0), (-30.0, -11.0, 0.0), (-8.0, 22.0, 0.0), (24.0, 30.0, 0.0),
                    (-28.0, 40.0, 0.0), (-45.0, 53.0, LOOK_UP), (44.0, 0.0, ROAD_UP)):
        a.goal(x, y, z)
    return a


floors()
posts()
leaf_model()
wall()
siren()
rex_model()
rex_body()
rex_tail()
goat()
lift_model()
longneck()
neck_head()
neck_tail()
tour_jeep()
jeep_model()
jeep_tree()
lookout()
hut()
crate()
log_()
palm()
jungle_tree()
bush()
fence()
scenery()
flames()
beacon()
pterosaur()
searchlight()
helicopter()

GATE_WAIT, GATE_MOVE = 3.0, 4.0
print(f"gate leaves: {LEAF_TRAVEL / 2 * pi / GATE_MOVE:.2f} m/s, lift: {LOOK_UP / 2 * pi / 7.5:.2f} m/s")
gate = dict(type="slide", model="sumo_film_dino_leaf", travel=LEAF_TRAVEL, wait=GATE_WAIT, move=GATE_MOVE, phase=0, reach=LEAF_W + 1, joint=kit.JOINT)
parts = [
    dict(gate, position=kit.world(LEAF_IN, 0, LEAF_UP), heading=0),
    dict(gate, position=kit.world(-LEAF_IN, 0, LEAF_UP), heading=180),
    dict(type="snap", model="sumo_film_dino_rex", position=kit.world(*HINGE), heading=0, **{"from": -38, "to": 0}, windup=6, wait=3.2, warn=1.6, out=2.3, hold=0.9,
         back=2.4, phase=0, warnSound="roar", hitSound="bite", reach=17,
         crush={"from": kit.world(TARGET[0] - 2.0, TARGET[1] - 2.6, -0.5), "to": kit.world(TARGET[0] + 2.0, TARGET[1] + 3.0, 2.0)}),
    dict(type="lift", model="sumo_film_dino_lift", position=kit.world(LIFT_X, LIFT_Y, 0), travel=LOOK_UP, wait=4.0, move=7.5, phase=0, reach=7, joint=kit.JOINT, deck=True),
    dict(type="swing", model="sumo_film_dino_jeep", position=kit.world(*JEEP_PIVOT), heading=90, angle=36, period=5.6, phase=0, reach=16),
]
cycle = 2 * (GATE_WAIT + GATE_MOVE)  # the siren wails in the 1.6 s before the leaves close, and its flap comes down as they do
wail = dict(wait=cycle / 2 + GATE_WAIT - 1.6, warn=1.6, out=0.6, back=0.6)
wail["hold"] = round(cycle - sum(wail.values()), 3)
parts.append(kit.decor(A + "Siren", type="snap", position=kit.world(GATE + 0.6, -POST_Y - 0.5, 13.2), heading=0, **{"from": 0, "to": 80}, windup=6,
                       phase=0, warnSound="alarm", hitSound="whoosh", **wail))
for s in (-1, 1):
    cx = s * (GATE + POST_X1) / 2
    parts.append(kit.decor(A + "Flames", type="swing", position=kit.world(cx, 0, POST_TOP + 2.6), heading=90 * (1 + s), angle=7, period=round(2.2 + 0.2 * s, 2), phase=0.3 * s + 0.3))
    parts.append(kit.decor(A + "Beacon", type="turntable", position=kit.world(s * (GATE + 0.6), -POST_Y - 0.55 if s > 0 else POST_Y + 0.55, 7.4), startAngle=0,
                           speedStart=1.5 * s, speedEnd=1.5 * s, speedUpTime=10))
    parts.append(kit.decor(A + "Searchlight", type="swing", position=kit.world(s * (POST_X1 + 0.1), s * 1.2, POST_TOP + 1.6), heading=90, angle=34, period=9.0 + s, phase=2.0 * s + 2))
for i, (r, z, speed) in enumerate(((30.0, 24.0, 0.24), (36.0, 28.0, -0.19), (24.0, 31.0, 0.28))):
    parts.append(kit.decor(A + "Ptero", type="turntable", position=kit.world(0, 6, z), startAngle=120 * i, speedStart=speed, speedEnd=speed, speedUpTime=10,
                           offset=[r, 0, 0] if speed > 0 else [-r, 0, 0]))
parts.append(kit.decor(A + "Heli", type="turntable", position=kit.world(0, 6, 29), startAngle=60, speedStart=0.13, speedEnd=0.13, speedUpTime=10, offset=[40, 0, 0]))
parts.append(kit.decor(A + "RexTail", type="swing", position=kit.world(HINGE[0], HINGE[1] + 13.2, HINGE[2] - 1.4), heading=0, angle=5, period=4.6, phase=0))
parts.append(kit.decor(A + "Goat", type="lift", position=kit.world(32.3, 11.2, -3.2), travel=3.6, wait=3.0, move=4.0, phase=1.0))
parts.append(kit.decor(A + "NeckHead", type="swing", position=kit.world(NECK[0], NECK[1] - NECK_TOP[0], NECK_TOP[1]), heading=0, angle=8, period=6.5, phase=0))
parts.append(kit.decor(A + "NeckTail", type="swing", position=kit.world(NECK[0], NECK[1] + 24.6, -1.0), heading=0, angle=6, period=7.5, phase=1.5))
for x, y, heading, period in ((-41.5, -40.0, 30, 5.2), (44.0, -41.0, 120, 6.1), (40.0, 42.0, 210, 5.7)):
    parts.append(kit.decor(A + "Palm", type="swing", position=kit.world(x, y, -2.0), heading=heading, angle=3, period=period, phase=0))
k.save(arena(), parts, safezone=45, environment={"theme": "night", "fog": 0.006})
