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
    the two gate leaves (slides): part into the posts and close again, 14 m open, 5 m left between their padded edges when closed,
        so nobody is ever squeezed. A siren warns before they close
    the tyrant (snap): rears up and roars, then bites down over the fence onto a painted target on the plaza, whoever is under it is out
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
LEAF_IN, LEAF_W, LEAF_T, LEAF_UP, LEAF_H = 2.5, 7.0, 1.2, 0.4, 8.3  # m: a closed leaf's inner edge, its width, thickness, height above the floor
LEAF_TRAVEL = GATE - LEAF_IN  # open, its edge is level with the post
SLOT_Y, SLOT_TOP, SLOT_BACK = 0.9, 9.2, 14.6  # the slot in a post the leaf slides into
POST_TOP = 22.0
BEAM_Z = (17.0, 19.6)  # the crossbeam with the sign
BRIDGE_X = (-34.0, -26.0)
ROAD_X, ROAD_UP = (40.0, 48.0), 3.0  # the maintenance road, and how high it crosses the moat
LOOK_UP = 7.0  # the treetop lookout
LOOK = (-52.0, -38.0, 48.0, 58.0)
RAMP_W = (-52.0, -44.0)  # the ramp up to the lookout, from y 12 to 48
LIFT_X, LIFT_Y, LIFT_HALF = PAD_X0 + kit.SEAM + 4.0, PAD_Y1 + kit.SEAM + 4.0, 4.0  # the middle of the platform, 8 x 8 m
LIFT_DEEP = 8.0
NECK = (-30.0, 59.8)  # the long-neck's neck rises here
WALL_Y, WALL_TOP, FENCE_TOP = 0.75, 4.5, 11.0
WALLS = ((-20.0, -POST_X1), (POST_X1, 34.0))
HINGE = (22.0, 1.5, 8.5)  # the tyrant's neck turns here
TARGET = (22.0, -10.0)  # where its jaws come down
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
    grit = noise(256) * 0.55 + noise(128) * 0.45
    patch = cloud(3)
    crack = np.clip(cells(5) * 260, 0, 1)
    value = (0.42 + 0.2 * grit + 0.16 * patch) * (0.82 + 0.18 * crack)
    rgb = tint(value, (1.0, 0.98, 0.95))
    rgb = looks.mix(rgb, (0.75, 0.73, 0.68), (noise(256) > 0.78) * 0.35)
    return flat(rgb, 40), grit * 0.6 + crack * 0.3


def mud():
    """Mud with tufts of grass and wet ruts"""
    rgb, h = looks.ground((0.42, 0.31, 0.2), (0.24, 0.36, 0.1), 0.42)
    wet = np.clip((cloud(4) - 0.62) * 6, 0, 1)
    return flat(looks.mix(rgb, (0.16, 0.12, 0.08), wet * 0.7), 40), h * (1 - 0.6 * wet)


def skin():
    """Pebbly scales with darker bands across them, for both dinosaurs, tinted by the material"""
    c = cells(380)
    bump = np.clip(c * 38, 0, 1) ** 0.6
    bands = np.clip(np.sin(2 * pi * (X * 2 + 0.6 * cloud(3))) * 1.4 - 0.5, 0, 1)
    value = (0.45 + 0.4 * bump + 0.12 * noise(24)) * (1 - 0.2 * bands) * (0.85 + 0.25 * cloud(4))
    return flat(tint(value, (1.0, 0.95, 0.86)), 40)


rgb, height = tarmac()
TARMAC, TARMAC_NM = k.texture("tarmac", rgb), k.normal("tarmac", flat(height, 40), 3.0)
rgb, height = mud()
MUD, MUD_NM = k.texture("mud", rgb), k.normal("mud", flat(height, 40), 3.5)
rgb, height = looks.planks((0.55, 0.37, 0.21), count=6, worn=0.3)
PLANKS, PLANKS_NM = k.texture("planks", flat(rgb, 40)), k.normal("planks", flat(height, 40), 3.0)
SKIN = k.texture("skin", skin())

tarmac_ = k.material("tarmac", (0.62, 0.62, 0.64), texture=TARMAC, normal=TARMAC_NM, rough=0.85)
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
rex = k.material("rex", (0.62, 0.5, 0.36), texture=SKIN, normal=MUD_NM, rough=0.7)
rexdark = k.material("rexdark", (0.34, 0.27, 0.19), texture=SKIN, normal=MUD_NM, rough=0.7)
belly = k.material("belly", (0.82, 0.74, 0.6), texture=SKIN, normal=MUD_NM, rough=0.7)
neckskin = k.material("neckskin", (0.62, 0.58, 0.48), texture=SKIN, normal=MUD_NM, rough=0.7)
teeth = k.material("teeth", (0.93, 0.89, 0.76), rough=0.3)
mouth = k.material("mouth", (0.35, 0.05, 0.05), rough=0.4)
eye = k.material("eye", (1.0, 0.7, 0.1), rough=0.2, glow=(1.0, 0.62, 0.06))
calm = k.material("calm", (0.05, 0.04, 0.03), rough=0.1, metal=0.3)
leaf = k.material("leaf", (0.16, 0.4, 0.1), texture=MUD, rough=0.75)
leaflight = k.material("leaflight", (0.36, 0.6, 0.14), texture=MUD, rough=0.75)
jungle = k.material("jungle", (0.07, 0.2, 0.07), texture=MUD, normal=MUD_NM, rough=0.95)
rock = k.material("rock", (0.5, 0.5, 0.52), texture=MUD, normal=TARMAC_NM, rough=0.95)
water = k.material("water", (0.1, 0.24, 0.26), normal=MUD_NM, rough=0.05, metal=0.4, glow=(0.0, 0.04, 0.05), scroll=(0.6, 0.3, 0.03))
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
ptero = k.material("ptero", (0.3, 0.22, 0.2), texture=SKIN, rough=0.8)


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
    paint(v)
    k.static(A + "Floors", v, c)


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
        line = [(-30 + 3 * i, 20 + 6 * sin(i * 0.35) + s * 0.9) for i in range(20)]
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            nx, ny = -(y1 - y0), x1 - x0
            ln = hypot(nx, ny)
            nx, ny = nx / ln * 0.22, ny / ln * 0.22
            decal(v, [(x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)], earth, z=0.007)
    decal(v, ellipse(-10.0, 33.5, 5.0, 3.2, 24, 0.3), puddle)
    decal(v, rect(ROAD_X[0] + 3.85, ROAD_X[0] + 4.15, -33.0, -27.0), white)
    decal(v, rect(ROAD_X[0] + 3.85, ROAD_X[0] + 4.15, 27.0, 33.0), white)


# ---------------------------------------------------------------- the gate

def logs(v, x0, x1, y, z0, z1, r, mat, axis="x", tip=0.0):
    """Upright logs side by side along a line, from x0 to x1 at y (axis y: along y at x = y)"""
    count = max(1, round((x1 - x0) / (2 * r)))
    for i in range(count):
        a = x0 + (x1 - x0) * (i + 0.5) / count
        p = (a, y) if axis == "x" else (y, a)
        prof = [(r * 0.96, z0), (r, z0 + 0.3), (r * (0.97 + 0.05 * (i % 2)), (z0 + z1) / 2), (r, z1 - 0.1), (r * 0.8, z1)]
        if tip:
            prof += [(0.08, z1 + tip)]
        v.lathe(prof, mat, n=9, matrix=T((*p, 0)), uv=2.0)


def posts():
    """Both gate posts: concrete cores dressed in logs, with the slot the leaf slides into, a brazier on top and the beam with the sign"""
    v, c, far = Mesh(), Mesh(), Mesh()
    for s in (-1, 1):
        def X_(x):
            return s * x
        x0, x1 = sorted((X_(GATE), X_(POST_X1)))
        xs0, xs1 = sorted((X_(GATE), X_(SLOT_BACK)))
        cx = (x0 + x1) / 2
        blocks = [((cx, 0, -7.0), (POST_X1 - GATE, 2 * POST_Y, 14.0)),  # below the slot, its top is the slot's floor
                  ((cx, 0, (SLOT_TOP + POST_TOP) / 2), (POST_X1 - GATE, 2 * POST_Y, POST_TOP - SLOT_TOP)),
                  (((X_(SLOT_BACK) + X_(POST_X1)) / 2, 0, SLOT_TOP / 2), (POST_X1 - SLOT_BACK, 2 * SLOT_Y, SLOT_TOP))]
        blocks += [((cx, q * (POST_Y + SLOT_Y) / 2, SLOT_TOP / 2), (POST_X1 - GATE, POST_Y - SLOT_Y, SLOT_TOP)) for q in (-1, 1)]
        for center, size in blocks:
            c.box(center, size, concrete)
        # the concrete core, a little inside, so the logs around it end where the collision does
        rbox(v, (cx, 0, -7.0 - 0.01), (POST_X1 - GATE - 0.6, 2 * POST_Y - 0.6, 14.0), concrete, r=0.2)
        v.box(((xs0 + xs1) / 2, 0, -0.1), (SLOT_BACK - GATE, 2 * SLOT_Y + 0.02, 0.2), grey)  # the slot's floor
        for q in (-1, 1):
            rbox(v, (cx, q * (POST_Y + SLOT_Y) / 2, SLOT_TOP / 2), (POST_X1 - GATE - 0.6, POST_Y - SLOT_Y - 0.3, SLOT_TOP + 0.02), concrete, r=0.12)
        rbox(v, (cx, 0, (SLOT_TOP + POST_TOP) / 2), (POST_X1 - GATE - 0.6, 2 * POST_Y - 0.6, POST_TOP - SLOT_TOP), concrete, r=0.2)
        v.box(((X_(SLOT_BACK) + X_(POST_X1)) / 2, 0, SLOT_TOP / 2), (POST_X1 - SLOT_BACK - 0.3, 2 * SLOT_Y + 0.04, SLOT_TOP), black)
        for q in (-1, 1):  # the slot's dark inner walls
            v.box(((xs0 + xs1) / 2, q * (SLOT_Y + 0.05), SLOT_TOP / 2), (SLOT_BACK - GATE, 0.1, SLOT_TOP), black)
        # logs on the long sides, the outer side and the side towards the passage above and beside the slot
        for q in (-1, 1):
            logs(v, x0 + 0.3, x1 - 0.3, q * (POST_Y - 0.3), -1.2, POST_TOP - 1.6, 0.3, wood)
        logs(v, -POST_Y + 0.3, POST_Y - 0.3, X_(POST_X1 - 0.3), -1.2, POST_TOP - 1.6, 0.3, wood, axis="y")
        for lo, hi in ((SLOT_Y + 0.45, POST_Y - 0.45), (-POST_Y + 0.45, -SLOT_Y - 0.45)):
            logs(v, lo, hi, X_(GATE + 0.3), -1.2, POST_TOP - 1.6, 0.3, wood, axis="y")
        logs(v, -SLOT_Y - 0.15, SLOT_Y + 0.15, X_(GATE + 0.3), SLOT_TOP + 0.15, POST_TOP - 1.6, 0.3, wood, axis="y")
        for z in (9.6, 15.5):  # iron bands around it, and lower down where the slot is only on three sides
            rbox(v, (cx, 0, z), (POST_X1 - GATE + 0.06, 2 * POST_Y + 0.06, 0.45), steel, r=0.05)
        for q in (-1, 1):
            rbox(v, (cx, q * (POST_Y - 0.02), 2.0), (POST_X1 - GATE + 0.06, 0.1, 0.45), steel, r=0.03)
        rbox(v, (X_(POST_X1 - 0.02), 0, 2.0), (0.1, 2 * POST_Y + 0.06, 0.45), steel, r=0.03)
        # the cap and the brazier
        rbox(v, (cx, 0, POST_TOP - 0.8), (POST_X1 - GATE + 0.8, 2 * POST_Y + 0.8, 1.6), concrete, r=0.25)
        v.lathe([(0.6, POST_TOP), (1.2, POST_TOP + 0.3), (2.1, POST_TOP + 1.2), (2.3, POST_TOP + 1.5), (1.9, POST_TOP + 1.5)], steel, n=16, matrix=T((cx, 0, 0)))
        lump(v, (cx, 0, POST_TOP + 1.4), (1.8, 1.8, 0.35), core, detail=1)
        c.box((cx, 0, POST_TOP + 0.7), (3.4, 3.4, 1.4), steel)
        # warning lamps beside the slot, and a sign with a bolt
        for q in (-1, 1):
            v.ball((X_(GATE - 0.12), q * (SLOT_Y + 0.6), SLOT_TOP + 0.6), 0.28, lamp, n=10)
        far.box((cx, 0, (POST_TOP + 1.5 - 14) / 2), (POST_X1 - GATE - 0.1, 2 * POST_Y - 0.1, POST_TOP + 1.5 + 14), wood)
    # the crossbeam with the sign, high above the passage
    z0, z1 = BEAM_Z
    rbox(v, (0, 0, (z0 + z1) / 2), (2 * POST_X1 - 3.0, 2.2, z1 - z0), darkwood, r=0.25)
    for x in (-13.0, -6.5, 0.0, 6.5, 13.0):
        rbox(v, (x, 0, (z0 + z1) / 2), (0.5, 2.3, z1 - z0 + 0.06), steel, r=0.04)
    for s in (-1, 1):
        v.tube([(s * 9.0, 0, z0), (s * 10.5, 0, 12.5), (s * 11.0, 0, 11.0)], 0.2, steel, n=6)  # braces into the posts
    looks.letters(v, "DINO DRIVE", 1.25, 0.12, letter, T((0, -1.15, (z0 + z1) / 2)))
    looks.letters(v, "DINO DRIVE", 1.25, 0.12, letter, T((0, 1.15, (z0 + z1) / 2)) @ R(pi, 4, "Z"))
    for s in (-1, 1):  # a footprint in a ring on both ends of the beam, both sides
        for q in (-1, 1):
            turn = T((s * 12.0, q * 1.13, (z0 + z1) / 2)) @ R(d(90 * q), 4, "X")
            looks.annulus(v, 0.9, 1.15, 0, 0.08, letter, n=24, matrix=turn)
            for a in (-0.5, 0.0, 0.5):
                v.box((0.45 * sin(a), 0.45 * cos(a) - 0.05, 0.04), (0.18, 0.5, 0.06), letter, matrix=turn @ R(-a, 4, "Z"))
            v.ball((0, -0.3, 0.02), 0.22, letter, n=8, scale=(1, 0.8, 0.25), matrix=turn)
    far.box((0, 0, (z0 + z1) / 2), (2 * POST_X1 - 2.0, 2.2, z1 - z0), darkwood)
    k.static(A + "Posts", v, c, far=far)


def leaf_model():
    """A gate leaf: upright logs with iron bands, a padded edge towards the middle. Its origin is the bottom of that edge, the leaf reaches to +x"""
    v, c = Mesh(), Mesh()
    t = LEAF_T / 2
    logs(v, 0.55, LEAF_W - 0.05, 0.0, 0.0, LEAF_H - 0.25, t * 0.98, wood, tip=0.0)
    for z in (1.0, 4.2, 7.4):
        for s in (-1, 1):
            rbox(v, (LEAF_W / 2 + 0.25, s * (t + 0.02), z), (LEAF_W - 0.5, 0.1, 0.4), steel, r=0.03)
            for i in range(6):
                v.lathe([(0.09, 0), (0.07, 0.05)], chrome, n=6, matrix=T((0.9 + 1.15 * i, s * (t + 0.07), z)) @ R(d(-90 * s), 4, "X"))
    for s in (-1, 1):  # a diagonal brace, Z shaped
        v.tube([(0.9, s * (t + 0.05), 1.2), (LEAF_W - 0.6, s * (t + 0.05), 7.2)], 0.14, steel, n=6)
    for i in range(int(LEAF_H / 0.85)):  # the padded edge, yellow and black
        looks.cushion(v, (0.28, 0, 0.45 + 0.85 * i), (0.54, LEAF_T * 0.98, 0.8), trim if i % 2 == 0 else black, round_=4, n=12, rings=5)
    rbox(v, (LEAF_W / 2, 0, LEAF_H - 0.15), (LEAF_W, LEAF_T, 0.3), steel, r=0.06)
    for i in range(7):  # spikes along the top
        v.lathe([(0.12, LEAF_H), (0.02, LEAF_H + 0.3)], steel, n=6, matrix=T((0.8 + 0.95 * i, 0, 0)))
    column(c, 0.0, LEAF_W, -t, t, 0.0, LEAF_H, wood)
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

def rex_model():
    """Head and neck: the neck turns at the origin, inside the body's shoulders, and reaches to -y. This is the moment it bites:
    the jaws are shut, their lowest point 0.45 m above the plaza"""
    v, c = Mesh(), Mesh()
    hz = 0.45 - HINGE[2]  # the bottom of the jaw: 0.45 m above the floor
    v.ball((0, 0, 0), 2.45, rex, n=16)
    line = [(0, 0, 0), (0, -2.8, -0.9), (0, -5.4, -2.5), (0, -7.2, -4.2), (0, -8.3, hz + 2.6)]
    v.tube(line, [2.3, 2.1, 1.9, 1.75, 1.65], rex, n=14)
    v.tube([(0, -0.4, -1.2), (0, -3.2, -2.3), (0, -6.0, -3.9), (0, -7.9, hz + 1.2)], [1.6, 1.5, 1.3, 1.0], belly, n=10)  # the throat
    for i in range(6):  # ridges along the back of the neck
        p = Vector(line[0]).lerp(Vector(line[-1]), (i + 0.5) / 6)
        v.ball((p.x, p.y, p.z + [2.2, 2.0, 1.85, 1.7, 1.55, 1.45][i]), 0.35, rexdark, n=8, scale=(0.7, 1.4, 0.6))
    # the skull, from the back to the snout: (y, half width, bottom, top)
    upper = [(-7.9, 1.6, hz + 1.1, hz + 3.5), (-9.2, 1.75, hz + 0.95, hz + 3.45), (-10.6, 1.45, hz + 0.9, hz + 2.95), (-12.0, 1.15, hz + 0.85, hz + 2.5),
             (-13.2, 0.95, hz + 0.85, hz + 2.15), (-13.9, 0.55, hz + 0.95, hz + 1.8)]
    lower = [(-7.9, 1.5, hz + 0.1, hz + 1.15), (-9.6, 1.42, hz + 0.0, hz + 0.95), (-11.6, 1.08, hz + 0.0, hz + 0.84), (-13.4, 0.68, hz + 0.1, hz + 0.8)]
    for rings, mat in ((upper, rex), (lower, rexdark)):
        out = []
        for y, w, z0, z1 in rings:
            zc, zh = (z0 + z1) / 2, (z1 - z0) / 2
            out.append([(w * looks_pow(cos(2 * pi * i / 14)), y, zc + zh * looks_pow(sin(2 * pi * i / 14))) for i in range(14)])
        v.loft(out, mat)
    v.box((0, -10.6, hz + 0.9), (2.3, 5.4, 0.3), mouth)  # inside the mouth, where the jaws part a little
    for side in (-1, 1):
        for i in range(9):  # teeth down from the upper jaw and up from the lower
            y = -8.6 - 0.6 * i
            w = 1.62 - 0.1 * i
            v.lathe([(0.15, 0.0), (0.0, -0.62 + 0.03 * i)], teeth, n=6, matrix=T((side * w, y, hz + 1.02)))
            if i < 8:
                v.lathe([(0.12, 0.0), (0.0, 0.42)], teeth, n=6, matrix=T((side * (w - 0.16), y - 0.3, hz + 0.8)))
        v.ball((side * 1.52, -9.35, hz + 2.8), 0.32, eye, n=10)  # eyes that shine
        v.ball((side * 1.4, -9.25, hz + 3.25), 0.5, rexdark, n=8, scale=(0.8, 1.6, 0.45))  # brows
        v.ball((side * 1.25, -8.3, hz + 3.45), 0.35, rexdark, n=8, scale=(0.8, 1.0, 0.8))  # horns behind the eyes
        v.ball((side * 0.5, -13.6, hz + 1.95), 0.15, black, n=6)  # nostrils
        v.ball((side * 1.2, -11.2, hz + 1.8), 0.6, rexdark, n=8, scale=(0.4, 2.4, 0.7))  # the bumpy cheeks
    # collision: the neck as rings of 8, the head as a block with rounded sides
    for a, b, r in ((Vector(line[i]), Vector(line[i + 1]), (2.0, 1.9, 1.7, 1.55)[i]) for i in range(4)):
        c.tube([a.lerp(b, 0.0), a.lerp(b, 0.5), a.lerp(b, 1.0)], r, rex, n=8)
    out = []
    for y, w, z0, z1 in [(-7.9, 1.65, hz, hz + 3.5), (-9.9, 1.65, hz, hz + 3.2), (-11.9, 1.2, hz, hz + 2.5), (-13.9, 0.7, hz + 0.1, hz + 1.8)]:
        out.append([(w * sx, y, z) for sx, z in ((-1, z0 + 0.2), (-0.6, z0), (0.6, z0), (1, z0 + 0.2), (1, z1 - 0.3), (0.5, z1), (-0.5, z1), (-1, z1 - 0.3))])
    c.loft(out, rex)
    k.prop("sumo_film_dino_rex", "Dino gate tyrant", v, c, ground="rubber", friction=0.5, reach=16)


def looks_pow(v, e=0.7):
    return abs(v) ** e * (1 if v >= 0 else -1)


def rex_body():
    """The body, fixed in the moat behind the fence: chest round the neck's shoulder ball, little arms, the legs go down to a rock ledge"""
    v, far = Mesh(), Mesh()
    x, y, z = HINGE
    rings = [(x, y - 1.7, z + 0.1, 2.0, 2.1), (x, y - 0.4, z, 2.65, 2.9), (x, y + 1.6, z - 0.6, 3.25, 3.6), (x, y + 4.2, z - 0.9, 3.5, 3.9),
             (x, y + 6.8, z - 0.5, 3.3, 3.5), (x, y + 8.8, z + 0.1, 2.9, 3.0), (x, y + 10.2, z + 0.3, 2.4, 2.5)]
    body(v, rings, rex, n=16)
    body(far, rings[::2], rex, n=8)
    body(v, [(x, y + 0.6, z - 2.0, 2.2, 2.0), (x, y + 3.6, z - 2.6, 2.6, 2.3), (x, y + 6.6, z - 2.0, 2.2, 1.9)], belly, n=12)
    for i in range(7):  # ridge of scutes along the back
        yy = y - 0.4 + 1.6 * i
        v.ball((x, yy, z + [2.9, 3.4, 3.7, 3.8, 3.5, 3.0, 2.5][i]), 0.45, rexdark, n=8, scale=(0.6, 1.4, 0.7))
    for s in (-1, 1):
        # little arms with two claws
        v.tube([(x + s * 2.4, y + 0.6, z - 2.2), (x + s * 2.8, y - 0.6, z - 3.4), (x + s * 2.6, y - 1.6, z - 3.1)], [0.42, 0.32, 0.25], rex, n=8)
        for q in (-1, 1):
            v.lathe([(0.1, 0), (0.0, 0.45)], teeth, n=5, matrix=T((x + s * 2.6 + q * 0.12, y - 1.75, z - 3.1)) @ R(d(-110), 4, "X"))
        # thighs, shins and feet with claws, down to the ledge at z -7
        v.ball((x + s * 3.0, y + 6.8, z - 3.4), 1.0, rex, n=14, scale=(1.5, 2.6, 3.0))
        v.tube([(x + s * 3.2, y + 7.4, z - 5.6), (x + s * 3.3, y + 9.4, z - 9.0), (x + s * 3.2, y + 6.8, z - 13.6), (x + s * 3.2, y + 6.0, z - 15.0)],
               [1.25, 0.95, 0.75, 0.65], rex, n=10)
        for q in (-1, 0, 1):
            v.tube([(x + s * 3.2, y + 6.0, z - 15.2), (x + s * 3.2 + q * 0.9, y + 4.6, z - 15.4)], [0.38, 0.2], rex, n=6)
            v.lathe([(0.18, 0), (0.0, 0.6)], teeth, n=5, matrix=T((x + s * 3.2 + q * 0.95, y + 4.5, z - 15.4)) @ R(d(-95), 4, "X"))
        far.tube([(x + s * 3.0, y + 6.8, z - 2.0), (x + s * 3.2, y + 6.0, z - 15.0)], 1.0, rex, n=5)
    lump(v, (x, y + 5.5, z - 16.6), (6.0, 4.0, 1.4), rock, detail=2, rough=0.2)
    k.static(A + "Rex", v, far=far)


def rex_tail():
    """The tail from the hips, out over the paddock high above the cars: a decor part that sways"""
    v = Mesh()
    pts = [(0, 0, 0), (0, 3.5, -0.3), (0, 7.0, -0.9), (0, 10.5, -1.2), (0, 14.0, -1.0)]
    v.tube(pts, [2.3, 1.8, 1.25, 0.7, 0.15], rex, n=12)
    for i in range(6):
        p = Vector(pts[0]).lerp(Vector(pts[-1]), (i + 0.5) / 6.5)
        v.ball((p.x, p.y, p.z + 2.0 - 0.3 * i), 0.36 - 0.04 * i, rexdark, n=6, scale=(0.6, 1.4, 0.7))
    k.decor(A + "RexTail", v)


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
    rails = [((0, h - 0.3, 0.45), (2 * h, 0.6, 0.9)), ((h - 0.3, -0.3, 0.45), (0.6, 2 * h - 0.6, 0.9))]
    for center, size in rails:
        rbox(v, center, size, darkwood, r=0.08)
        v.box((center[0], center[1], 0.93), (size[0] + 0.04, size[1] + 0.04, 0.08), trim)
        column(c, center[0] - size[0] / 2, center[0] + size[0] / 2, center[1] - size[1] / 2, center[1] + size[1] / 2, 0.0, 0.9, darkwood)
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
    rings = [(x, y + 1.5, -1.5, 3.6, 3.4), (x, y + 4.5, 0.2, 6.6, 5.6), (x, y + 9.5, 1.2, 7.8, 6.6), (x, y + 14.5, 0.6, 7.0, 5.8), (x, y + 18.5, -0.8, 4.2, 3.6),
             (x, y + 20.5, -1.6, 2.6, 2.4)]
    body(v, rings, neckskin, n=18)
    body(far, rings[::2] + [rings[-1]], neckskin, n=8)
    for sx in (-1, 1):
        for yy in (y + 5.0, y + 14.0):
            v.tube([(x + sx * 4.8, yy, -0.5), (x + sx * 5.2, yy - 0.5, -5.5), (x + sx * 5.0, yy, -11.0)], [2.6, 2.2, 2.0], neckskin, n=10)
    line = [(x, y, -4.0), (x, y, 3.0), (x, y, 9.5), (x, y - 0.9, 15.0), (x, y - 2.9, 20.5), (x, y - 5.6, 24.5), (x, y - 8.2, 26.6)]
    v.tube(line, [2.9, 2.75, 2.6, 2.35, 2.1, 1.85, 1.6], neckskin, n=16)
    far.tube(line[::2] + [line[-1]], [2.9, 2.6, 2.1, 1.6], neckskin, n=6)
    for i in range(1, 6):  # the paler throat, on the side towards the platform
        a, b = Vector(line[i]), Vector(line[i + 1])
        way = (b - a).normalized()
        front = Vector((0, -way.z, way.y)) if way.y < 0 else Vector((0, -1, 0))
        q = a.lerp(b, 0.5) + front * 1.5
        v.ball(tuple(q), 1.0, belly, n=8, scale=(1.4, 0.6, 2.2))
    k.static(A + "Longneck", v, far=far)


def neck_head():
    """The long-neck's head on the top of its neck, nodding: a decor part. The neck's top is the origin, the head looks to -y"""
    v = Mesh()
    v.tube([(0, 0.3, -0.6), (0, -0.8, 0.3), (0, -2.0, 0.6)], [1.5, 1.3, 1.1], neckskin, n=12)
    v.ball((0, -3.2, 0.5), 1.0, neckskin, n=14, scale=(1.05, 1.9, 0.95))
    v.ball((0, -4.6, 0.25), 0.7, neckskin, n=10, scale=(1.0, 1.2, 0.8))
    for s in (-1, 1):
        v.ball((s * 0.88, -3.3, 0.85), 0.22, calm, n=8)
        v.ball((s * 0.3, -5.25, 0.55), 0.09, black, n=6)
    v.box((0, -4.9, -0.05), (1.0, 0.8, 0.06), mouth)
    for i in range(5):  # a bunch of leaves in its mouth
        leaf_shape(v, (0.3 * (i - 2), -5.2, -0.05), d(-90 + 20 * (i - 2)), 1.6, 0.6, -30, leaf if i % 2 else leaflight, parts=2)
    k.decor(A + "NeckHead", v)


def neck_tail():
    v = Mesh()
    v.tube([(0, 0, 0), (2.5, 4.0, -1.0), (6.0, 7.5, -2.0), (10.0, 10.0, -2.8), (14.0, 11.0, -3.2)], [2.4, 1.8, 1.2, 0.6, 0.15], neckskin, n=12)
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

def tree(v, foot, high, crown, mat_bark=None, far=None, branches=6):
    """A jungle giant: a trunk with buttress roots and crowns of leaves around its top"""
    fx, fy, fz = foot
    v.lathe([(crown * 0.38, fz - 4), (crown * 0.24, fz + 2), (crown * 0.15, fz + high * 0.4), (crown * 0.12, fz + high * 0.8), (crown * 0.08, fz + high)], mat_bark or bark, n=12,
            wave=lambda i, a, r, z: (r * (1 + (0.45 if i < 2 else 0.1) * cos(5 * a)), z), matrix=T((fx, fy, 0)), uv=3.0)
    for i in range(branches):
        a = 2 * pi * i / branches + 0.4
        r = crown * (0.75 + 0.2 * (i % 2))
        p = (fx + r * cos(a), fy + r * sin(a), fz + high * (0.82 + 0.05 * (i % 3)))
        v.tube([(fx, fy, fz + high * 0.7), (fx + r * 0.5 * cos(a), fy + r * 0.5 * sin(a), fz + high * 0.8), p], [crown * 0.06, crown * 0.04, crown * 0.02], mat_bark or bark, n=5)
        lump(v, p, (crown * 0.5, crown * 0.5, crown * 0.28), leaflight if i % 3 == 0 else leaf, detail=1, rough=0.25)
        if far:
            far.ball(p, 1.0, leaf, n=6, scale=(crown * 0.5, crown * 0.5, crown * 0.28))
    lump(v, (fx, fy, fz + high + crown * 0.15), (crown * 0.7, crown * 0.7, crown * 0.35), leaf, detail=2, rough=0.2)
    if far:
        far.tube([(fx, fy, fz - 4), (fx, fy, fz + high)], crown * 0.15, mat_bark or bark, n=5)
        far.ball((fx, fy, fz + high + crown * 0.15), 1.0, leaf, n=6, scale=(crown * 0.7, crown * 0.7, crown * 0.35))


def jeep_tree():
    """The giant tree west of the bridge, its branch reaching over the bridge to where the jeep hangs"""
    v, far = Mesh(), Mesh()
    fx, fy = -47.0, -6.0
    tree(v, (fx, fy, -14.0), 30.0, 10.0, far=far)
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
    tree(v, (x0 - 8.0, y1 + 6.0, -12.0), 38.0, 16.0, far=far)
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


def fern():
    v = Mesh()
    for i in range(10):
        leaf_shape(v, (0, 0, 0), i * 2.4 + 0.2, 2.6 + (i % 3) * 0.8, 1.1, 55 - 3 * i, leaflight if i % 4 == 0 else leaf, fold=0.3, parts=3)
    k.static(A + "Fern", v)


def palm():
    v, far = Mesh(), Mesh()
    line = [(0, 0, -6), (0.2, 0, 1), (0.9, 0, 6.5), (2.0, 0, 11)]
    v.tube(line, [0.6, 0.45, 0.36, 0.3], bark, n=8)
    far.tube(line, 0.4, bark, n=4)
    for i in range(11):
        leaf_shape(v, (2.0, 0, 11), 2 * pi * i / 11 + 0.1, 5.5, 1.6, 40 if i % 2 else 18, leaflight if i % 3 == 0 else leaf, fold=0.35, parts=4)
        leaf_shape(far, (2.0, 0, 11), 2 * pi * i / 11 + 0.1, 5.0, 1.6, 5, leaf, fold=0.3, parts=1)
    k.static(A + "Palm", v, far=far)


def lake():
    v = Mesh()
    looks.plate(v, rect(-60.0, -14.0, 40.0, 84.0), -4.0, 0.2, water, uv=8.0)
    for p, size in (((-45.0, 45.0, -4.4), (3.0, 2.0, 1.2)), ((-19.0, 62.0, -4.4), (4.0, 3.0, 1.5)), ((-52.0, 70.0, -4.2), (5.0, 4.0, 2.0))):
        lump(v, p, size, rock, detail=2)
    k.static(A + "Lake", v)


def scenery():
    """A sea of treetops around the floating park, all below the floors, and mountains behind it to the north"""
    v, far = Mesh(), Mesh()
    for ring, (r, count) in enumerate(((66.0, 30), (84.0, 36))):
        for i in range(count):
            a = 2 * pi * (i + 0.5 * ring) / count + rng.random() * 0.08
            rr = r + rng.random() * 9
            x, y = rr * cos(a), rr * sin(a) + 6
            size = 8 + 5 * rng.random()
            z = -5.0 - size * 0.55 * 1.35 - 3 * rng.random() - 3 * ring
            lump(v, (x, y, z), (size, size, size * 0.55), jungle if rng.random() < 0.7 else leaf, detail=2, rough=0.3)
            far.ball((x, y, z), 1.0, jungle, n=5, scale=(size, size, size * 0.55))
    k.static(A + "Jungle", v, far=far)
    v, far = Mesh(), Mesh()
    for a, r, high, wide in ((60, 108, 46, 30), (78, 100, 50, 32), (96, 104, 44, 30), (114, 98, 48, 28), (132, 108, 42, 30), (40, 112, 40, 28), (150, 112, 38, 26)):
        x, y = r * cos(d(a)), r * sin(d(a)) + 6
        x, y = max(-139.0 + 1.25 * wide, min(136.0 - 1.25 * wide, x)), max(-152.0 + 1.25 * wide, min(169.0 - 1.25 * wide, y))
        wobble = lambda i, t, rr, zz, s=a: (rr * (1 + 0.15 * sin(3 * t + s) + 0.07 * sin(7 * t + 2 * s)) if 0 < i < 5 else rr, zz)
        profile_ = [(wide, -34.0), (wide * 0.8, -34.0 + high * 0.3), (wide * 0.52, -34.0 + high * 0.6), (wide * 0.28, -34.0 + high * 0.82), (wide * 0.1, -34.0 + high * 0.96),
                    (0.5, -34.0 + high)]
        v.lathe(profile_, [rock] * 7, n=22, wave=wobble, matrix=T((x, y, 0)), uv=10.0)
        v.lathe([(wide * 1.03, -33.6), (wide * 0.85, -34.0 + high * 0.28), (wide * 0.62, -34.0 + high * 0.48), (wide * 0.25, -34.0 + high * 0.55)], jungle, n=22, wave=wobble,
                matrix=T((x, y, 0)), uv=10.0)
        far.lathe(profile_[::2] + [profile_[-1]], rock, n=8, matrix=T((x, y, 0)))
    k.static(A + "Mountains", v, far=far)


# ---------------------------------------------------------------- decor that moves

def flames():
    v = Mesh()
    for i in range(7):
        a = 2 * pi * i / 7
        r = 0.9 if i else 0.0
        v.lathe([(0.55, 0.0), (0.45, 1.2), (0.0, 2.6 + 0.6 * (i % 3))], flame, n=7, matrix=T((r * cos(a), r * sin(a), 0)))
    v.lathe([(0.9, 0.0), (0.6, 1.3), (0.0, 3.6)], core, n=8)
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
    v.lathe([(0.55, 0.5), (3.0, 30.0), (0.02, 30.1)], beam, n=14)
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
    for name in ("Floors", "Posts", "Wall", "Hut"):
        a.put(A + name, 0, 0)
    a.put(A + "TourJeep", -12.0, -20.0)
    for name in ("Rex", "Longneck", "JeepTree", "Lookout", "Lake", "Jungle", "Mountains"):
        a.put(A + name, 0, 0, solid=False)
    for x, y, turn, stack in ((-28.5, -40.0, 10, 2), (-24.0, -42.0, 35, 1), (29.0, -16.0, 20, 2), (-10.0, 42.5, 15, 1), (30.5, 42.5, 30, 2)):
        for q in range(stack):  # a stack has the same outline, so nothing sticks out where a wheel could catch
            a.put(A + "Crate", x, y, 1.6 * q, turn=turn)
    a.put(A + "Log", 14.0, 24.0, turn=12)
    a.put(A + "Log", -27.0, 22.0, turn=-70)
    for x, y, turn in ((-38.4, -30.0, 0), (-38.4, -16.0, 40), (38.4, -42.0, 180), (-20.0, -48.4, 90), (20.0, -48.4, 70), (38.4, 20.0, 180), (-42.4, 30.0, 0),
                       (10.0, 50.4, 270), (-6.0, 50.4, 250), (24.0, 50.4, 280), (-56.4, 30.0, 0), (-56.4, 18.0, 20), (52.4, 0.0, 180), (52.4, -18.0, 160)):
        a.put(A + "Fern", x, y, -1.0, turn=turn, solid=False)
    for x, y, turn in ((-40.0, -46.0, 45), (42.0, -48.0, 120), (40.0, 46.0, 210), (54.0, -14.0, 160), (-58.0, 0.0, 0)):
        a.put(A + "Palm", x, y, -2.0, turn=turn, solid=False)
    sky, warm, fire, green, red_, sodium = (0.6, 0.75, 1.0), (1.0, 0.82, 0.55), (1.0, 0.5, 0.15), (0.55, 1.0, 0.45), (1.0, 0.35, 0.2), (1.0, 0.72, 0.3)
    for x, y, z, color, bright, radius in ((-20, -25, 11, sky, 10, 42), (20, -27, 11, sky, 10, 42), (0, -38, 10, warm, 9, 36), (22, -11, 12, red_, 10, 38),
                                           (0, 0, 12, fire, 11, 40), (-30, 0, 11, sky, 9, 38), (44, 0, 13, sodium, 10, 40), (44, -30, 11, sodium, 9, 36),
                                           (-20, 26, 11, green, 10, 42), (14, 30, 11, green, 10, 42), (26, 18, 12, red_, 9, 36), (-30, 40, 11, warm, 9, 38),
                                           (-45, 53, 18, warm, 10, 40), (-48, 28, 12, sky, 9, 38), (-26, 56, 10, (0.4, 0.7, 1.0), 9, 40)):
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
fern()
palm()
lake()
scenery()
flames()
beacon()
pterosaur()
searchlight()
helicopter()

GATE_WAIT, GATE_MOVE = 3.0, 4.0
print(f"gate leaves: {LEAF_TRAVEL / 2 * pi / GATE_MOVE:.2f} m/s, lift: {LOOK_UP / 2 * pi / 7.5:.2f} m/s")
gate = dict(type="slide", model="sumo_film_dino_leaf", travel=LEAF_TRAVEL, wait=GATE_WAIT, move=GATE_MOVE, phase=0, reach=LEAF_W + 1)
parts = [
    dict(gate, position=kit.world(LEAF_IN, 0, LEAF_UP), heading=0),
    dict(gate, position=kit.world(-LEAF_IN, 0, LEAF_UP), heading=180),
    dict(type="snap", model="sumo_film_dino_rex", position=kit.world(*HINGE), heading=0, **{"from": -55, "to": 0}, windup=5, wait=3.2, warn=1.6, out=2.2, hold=0.9,
         back=2.4, phase=0, warnSound="roar", hitSound="bite", reach=16,
         crush={"from": kit.world(TARGET[0] - 2.0, TARGET[1] - 2.6, -0.5), "to": kit.world(TARGET[0] + 2.0, TARGET[1] + 3.0, 2.0)}),
    dict(type="lift", model="sumo_film_dino_lift", position=kit.world(LIFT_X, LIFT_Y, 0), travel=LOOK_UP, wait=4.0, move=7.5, phase=0, reach=7, joint=kit.JOINT, deck=True),
    dict(type="swing", model="sumo_film_dino_jeep", position=kit.world(*JEEP_PIVOT), heading=90, angle=36, period=5.6, phase=0, reach=16),
]
cycle = 2 * (GATE_WAIT + GATE_MOVE)  # the siren wails in the 1.6 s before the leaves close, and its flap comes down as they do
wail = dict(wait=cycle / 2 + GATE_WAIT - 1.6, warn=1.6, out=0.6, back=0.6)
wail["hold"] = round(cycle - sum(wail.values()), 3)
parts.append(kit.decor(A + "Siren", type="snap", position=kit.world(GATE + 0.6, -POST_Y - 0.35, SLOT_TOP + 2.4), heading=0, **{"from": 0, "to": 80}, windup=6,
                       phase=0, warnSound="alarm", hitSound="whoosh", **wail))
for s in (-1, 1):
    cx = s * (GATE + POST_X1) / 2
    parts.append(kit.decor(A + "Flames", type="swing", position=kit.world(cx, 0, POST_TOP + 1.3), heading=90 * (1 + s), angle=9, period=round(1.1 + 0.17 * s, 2), phase=0.3 * s + 0.3))
    parts.append(kit.decor(A + "Beacon", type="turntable", position=kit.world(s * (GATE - 0.1), -POST_Y - 0.5 if s > 0 else POST_Y + 0.5, SLOT_TOP + 0.4), startAngle=0,
                           speedStart=1.5 * s, speedEnd=1.5 * s, speedUpTime=10))
    parts.append(kit.decor(A + "Searchlight", type="swing", position=kit.world(s * (POST_X1 - 1.5), s * 1.6, POST_TOP + 0.2), heading=90, angle=34, period=9.0 + s, phase=2.0 * s + 2))
for i, (r, z, speed) in enumerate(((34.0, 27.0, 0.22), (42.0, 32.0, -0.17), (28.0, 35.0, 0.26))):
    parts.append(kit.decor(A + "Ptero", type="turntable", position=kit.world(0, 6, z), startAngle=120 * i, speedStart=speed, speedEnd=speed, speedUpTime=10,
                           offset=[r, 0, 0] if speed > 0 else [-r, 0, 0]))
parts.append(kit.decor(A + "Heli", type="turntable", position=kit.world(0, 6, 34), startAngle=60, speedStart=0.11, speedEnd=0.11, speedUpTime=10, offset=[52, 0, 0]))
parts.append(kit.decor(A + "RexTail", type="swing", position=kit.world(HINGE[0], HINGE[1] + 10.2, HINGE[2] + 0.3), heading=0, angle=7, period=4.6, phase=0))
parts.append(kit.decor(A + "Goat", type="lift", position=kit.world(31.0, 4.0, -3.5), travel=3.0, wait=3.0, move=4.0, phase=1.0))
parts.append(kit.decor(A + "NeckHead", type="swing", position=kit.world(NECK[0], NECK[1] - 8.2, 26.6), heading=0, angle=9, period=6.5, phase=0))
parts.append(kit.decor(A + "NeckTail", type="swing", position=kit.world(NECK[0], NECK[1] + 20.5, -1.6), heading=0, angle=6, period=7.5, phase=1.5))
for x, y, heading, period in ((-44.0, -40.0, 30, 5.2), (46.0, -44.0, 120, 6.1), (44.0, 44.0, 210, 5.7)):
    parts.append(kit.decor(A + "Palm", type="swing", position=kit.world(x, y, -2.0), heading=heading, angle=3, period=period, phase=0))
k.save(arena(), parts, safezone=45, environment={"theme": "night", "fog": 0.006})
