"""Makes WreckingYard: a floating junkyard that eats cars. See README.md.

blender -b --factory-startup --python tools/moving/wrecking_yard.py

   heap  | pier |==bus==|  CRUSHER  |=trailer=| pier |  heap, neon sign
  +------+      +       |__ lane ___|         +      +-------+
  |  dog                                                     |
  |   dirt yard     |===== shredder drum =====|   plate yard |      x to the right, y up, floors at z = 0
  |     (magnet)    |        __/|\\__         |              |
  |    ( crane  )   |=====wreck of a plane====| [dozer] >>>> :  shoves cars over the east edge
  |     (      )    |           V             |              |
  |   portal crane [=======boom over=======]  |  ramp /== containers
  |   on its legs   |==(ball)=bridge=(ball)===|              |
  +-----------------+                         +--------------+
"""
import random
import re
import sys
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, annulus, circle, cloud, inset, mix, noise, revolve, rounded, sector, tint  # noqa: E402

A = "WreckingYard_"
k = kit.Kit("WreckingYard")
random.seed(5)
S = 512
GAP = 12  # the yards begin at |x| = 12
WEST = [(-12, -35), (-12, 29), (-18, 34), (-30, 34), (-30, 53), (-33, 56), (-39, 56), (-42, 53), (-42, 34.5), (-50, 35), (-57, 29), (-57.5, 10), (-55.5, 0),
        (-57, -14), (-56, -30), (-49, -39), (-30, -40), (-16, -39)]
EAST = [(12, -35), (16, -39), (50, -40), (57, -34), (57, -12), (53.5, -9), (53.5, 9), (57, 12), (57, 29), (51, 34.5), (42, 34), (42, 53), (39, 56), (33, 56),
        (30, 53), (30, 34), (18, 34), (12, 29)]
NORTH = [(-16, 41), (-12, 37), (12, 37), (16, 41), (16, 54), (12, 58), (-12, 58), (-16, 54)]
MAGNET, PRESS, DRUM_Y, BRIDGE_Y, ROUTE_Y = (-36, 0), (0, 50), 23, -28, 47
DRUM_R, DRUM_L = 4.6, 23.4
DRUM_Z = kit.drum_rise(DRUM_R) - DRUM_R
PIVOT, ROPE = 18.0, 15.7  # height of the axis of the balls, and how far below it their middle is


def d(v):
    return radians(v)


def compact(m):
    """Moves the pictures of every face a whole number of times back to the start and rounds them, so many corners share their place in
    the picture. Corners go to whole centimeters, but not their height: paint lies millimeters above other paint. For smaller files"""
    for v in m.bm.verts:
        v.co.x, v.co.y = round(v.co.x, 2), round(v.co.y, 2)
    for face in m.bm.faces:
        uv = [loop[m.uv].uv for loop in face.loops]
        low = [np.floor(min(p[i] for p in uv)) for i in (0, 1)]
        for p in uv:
            p.x, p.y = (round((p[i] - low[i]) * 50) / 50 for i in (0, 1))


def tight(file):
    """A model without white space between its tags, and with what its triangles use most first in the lists: those have short numbers"""
    text = re.sub(r">\s+<", "><", file.read_text(encoding="utf-8"))

    def block(found):
        part = found[0]
        rows = [np.array(p.split(), dtype=int).reshape(-1, 3) for p in re.findall(r"<p>([^<]*)</p>", part)]
        for column, (name, wide) in enumerate((("positions", 3), ("normals", 3), ("map-0", 2))):
            array = re.search(r'-' + name + r'-array" count="\d+">([^<]*)<', part)
            values = np.array(array[1].split()).reshape(-1, wide)
            order = np.argsort(-np.bincount(np.concatenate([r[:, column] for r in rows]), minlength=len(values)), kind="stable")
            place = np.argsort(order)
            for r in rows:
                r[:, column] = place[r[:, column]]
            part = part[:array.start(1)] + " ".join(values[order].ravel()) + part[array.end(1):]
        left = iter(rows)
        return re.sub(r"<p>[^<]*</p>", lambda _: "<p>" + " ".join(map(str, next(left).ravel())) + "</p>", part)
    file.write_text(re.sub(r"<geometry .*?</geometry>", block, text, flags=re.S), encoding="utf-8", newline="\n")


def static(name, visual, collision):
    compact(visual)
    k.static(name, visual, collision)
    tight(kit.meshes.OUT / f"{name}.dae")


def prop(name, title, visual, collision, **kw):
    compact(visual)
    k.prop(name, title, visual, collision, **kw)
    tight(kit.VEHICLES / name / f"{name}.dae")


# ---------------------------------------------------------------- textures and materials

def flat(v, steps=40):  # fewer colors: a much smaller file
    return np.round(np.clip(v, 0, 1) * steps) / steps


def dirt():
    rgb, h = looks.ground((0.56, 0.36, 0.2), (0.36, 0.23, 0.14), 0.45)
    pebble = np.clip((noise(80) - 0.8) * 9, 0, 1) * (cloud(4) > 0.45)
    rgb = mix(rgb, (0.62, 0.52, 0.42), pebble)
    rust = np.clip((noise(48) - 0.86) * 12, 0, 1)
    rgb = mix(rgb, (0.75, 0.27, 0.06), rust)
    return flat(rgb, 18), h + 0.5 * pebble + 0.4 * rust


def steel():
    """White: the color of the paint comes from the material. A plate of 4 with rivets, scratches and rust in the seams"""
    rgb, h = looks.painted((0.93, 0.93, 0.93), rust=0.5, panels=2, rivets=7)
    line = np.clip((noise(3, 256) - 0.8) * 5, 0, 1) * (cloud(4) > 0.52)
    rgb = mix(rgb, (0.55, 0.47, 0.42), line * 0.6)
    return flat(rgb), h


def concrete():
    grain = cloud(5)
    rgb = tint(0.72 + 0.3 * grain + 0.1 * noise(200), (0.78, 0.74, 0.68))
    for seed in range(5):  # cracks: where two wobbly fields are equal
        crack = np.abs(noise(5) - noise(4) + 0.12 * (noise(40) - 0.5))
        rgb = mix(rgb, (0.2, 0.16, 0.13), np.clip(1 - crack / 0.012, 0, 1) * (cloud(2) > 0.5) * 0.8)
    rgb = mix(rgb, (0.32, 0.22, 0.15), np.clip(cloud(3) * 3 - 1.8, 0, 1) * 0.45)
    joint = looks.groove(X, 2, 0.01) * looks.groove(Y, 2, 0.01)
    return flat(rgb * (0.45 + 0.55 * joint)[..., None], 18)


def corrugated():
    """Ribs along y (up a wall), white, with rust that runs down"""
    wave = np.clip(np.abs((X * 12) % 1 - 0.5) * 4 - 0.5, 0, 1)
    run = np.clip(noise(40, 3) * 1.6 - 0.95 + 0.5 * (Y - 0.5) + 0.3 * (cloud(4) - 0.5), 0, 1) * np.clip(np.sin(pi * Y) * 3, 0, 1)
    rgb = mix(tint(0.75 + 0.2 * wave + 0.08 * cloud(5), (1, 1, 1)), (0.45, 0.17, 0.06), np.clip(run * 2, 0, 1) * 0.8)
    return flat(rgb, 32), wave


rgb, bump = dirt()
DIRT, DIRT_NM = k.texture("dirt", rgb), k.normal("dirt", flat(bump, 24)[::2, ::2], 1.6)
rgb, bump = steel()
PLATE, PLATE_NM = k.texture("plate", rgb), k.normal("plate", flat(bump, 60), 2.0)
CONC = k.texture("concrete", concrete())
rgb, bump = corrugated()
CORR, CORR_NM = k.texture("corrugated", rgb), k.normal("corrugated", flat(bump, 60), 3.0)
HAZ = k.texture("hazard", flat(looks.stripes(((0.98, 0.74, 0.04), (0.07, 0.07, 0.08)), count=8, slant=8, worn=0.5)[0]))

soil = k.material("soil", (1.0, 0.92, 0.85), texture=DIRT, normal=DIRT_NM, rough=0.9, ground="DIRT")
clay = k.material("clay", (0.9, 0.5, 0.32), texture=DIRT, normal=DIRT_NM, rough=0.95)
deep = k.material("deep", (0.42, 0.33, 0.42), texture=DIRT, normal=DIRT_NM, rough=0.95)
conc = k.material("conc", texture=CONC, normal=DIRT_NM, rough=0.85)


def paint(name, color, rough=0.45, metal=0.15, **kw):
    return k.material(name, color, texture=PLATE, normal=PLATE_NM, rough=rough, metal=metal, **kw)


teal = paint("teal", (0.06, 0.52, 0.5))
teal2 = paint("teal_dark", (0.05, 0.33, 0.38))
yellow = paint("yellow", (1.0, 0.56, 0.02))
red = paint("red", (0.72, 0.05, 0.03))
orange = paint("orange", (0.95, 0.24, 0.02))
cream = paint("cream", (0.85, 0.74, 0.5))
rust = paint("rust", (0.5, 0.2, 0.08), rough=0.8)
iron = paint("iron", (0.1, 0.1, 0.12), rough=0.4, metal=0.5)
blue = paint("blue", (0.07, 0.2, 0.62))
pink = paint("pink", (0.85, 0.2, 0.36))
lime = paint("lime", (0.4, 0.62, 0.05))
corr_teal = k.material("corr_teal", (0.04, 0.5, 0.52), texture=CORR, normal=CORR_NM, rough=0.55)
corr_red = k.material("corr_red", (0.75, 0.1, 0.04), texture=CORR, normal=CORR_NM, rough=0.55)
corr_yellow = k.material("corr_yellow", (0.95, 0.52, 0.04), texture=CORR, normal=CORR_NM, rough=0.55)
corr_tin = k.material("corr_tin", (0.62, 0.66, 0.68), texture=CORR, normal=CORR_NM, rough=0.4, metal=0.4)
hazard = k.material("hazard", texture=HAZ, rough=0.5)
trim = k.material("trim", (1.0, 0.6, 0.03), rough=0.45, glow=(0.22, 0.11, 0.0))  # the edges of all floors
trim_red = k.material("trim_red", (0.9, 0.08, 0.03), rough=0.45, glow=(0.2, 0.012, 0.004))
white = k.material("white", (0.95, 0.93, 0.86), rough=0.4)
black = k.material("black", (0.02, 0.02, 0.024), rough=0.55)
rubber = k.material("rubber", (0.028, 0.028, 0.032), normal=DIRT_NM, rough=0.85)
track = k.material("track", (0.12, 0.07, 0.04), rough=0.95)
puddle = k.material("puddle", (0.035, 0.045, 0.06), rough=0.03, metal=0.3)
slick = k.material("slick", (0.05, 0.02, 0.09), rough=0.06, metal=0.4)
chrome = k.material("chrome", (0.8, 0.84, 0.9), rough=0.13, metal=0.75)
glass = k.material("glass", (0.05, 0.1, 0.13), rough=0.08, metal=0.3)
brown = k.material("brown", (0.36, 0.18, 0.08), rough=0.9)
lamp = k.material("lamp", (1, 0.95, 0.8), glow=(1, 0.9, 0.68))
amber = k.material("amber", (1, 0.5, 0.05), glow=(1, 0.42, 0.02))
neon_red = k.material("neon_red", (1, 0.1, 0.12), glow=(1, 0.06, 0.1))
neon_green = k.material("neon_green", (0.2, 1, 0.3), glow=(0.12, 1, 0.22))
goo = k.material("goo", (0.25, 0.8, 0.05), rough=0.15, glow=(0.12, 0.5, 0.02))

FLOOR = R(d(-90), 4, "X")  # lays letters down
UPX = R(d(90), 4, "Y")  # turns something made along z to +x


# ---------------------------------------------------------------- shapes

def rbox(m, center, size, mat, r=0.08, matrix=None, **kw):
    """The box of looks.py with only its edges at the top and bottom chamfered: 28 triangles instead of 60"""
    x, y, z = (q / 2 for q in size)
    r = min(r, x * 0.9, y * 0.9, z * 0.9)
    ring = lambda a, b, h: [(-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)]  # noqa: E731
    m.loft([ring(x - r, y - r, -z), ring(x, y, -z + r), ring(x, y, z - r), ring(x - r, y - r, z)], mat, matrix=(matrix or M()) @ T(center), **kw)


def paint_on(m, points, faces, mat, uv=4.0):
    """Faces that look up and have no other sides, for what is painted on a floor: a quarter of the triangles of a closed shape"""
    made = [m.bm.verts.new(p) for p in points]
    if mat not in m.materials:
        m.materials.append(mat)
    for f in faces:
        face = m.bm.faces.new([made[i] for i in f])
        face.normal_update()
        if face.normal.z < 0:
            face.normal_flip()
        face.material_index, face.smooth = m.materials.index(mat), True
        for loop in face.loops:
            loop[m.uv].uv = (loop.vert.co.x / uv, loop.vert.co.y / uv)


def plate(m, outline, top, deep, floor, side=None, trim=None, matrix=None, uv=4.0, **kw):
    """The plate of looks.py; one of at most 20 cm is paint on a floor"""
    if deep > 0.2:
        return looks.plate(m, outline, top, deep, floor, side, trim, matrix=matrix, uv=uv, **kw)
    paint_on(m, [(matrix or M()) @ Vector((*p, top)) for p in outline], [range(len(outline))], floor, uv)


def letters(m, text, size, depth, mat, matrix=None, smooth=2):
    """The letters of looks.py with fewer corners. Those that lie on a floor (matrix @ FLOOR) are flat"""
    turn = (matrix or M()) @ R(d(90), 4, "X")
    flat = (turn.to_3x3() @ Vector((0, 0, 1))).z > 0.9
    curve = kit.bpy.data.curves.new("text", "FONT")
    curve.body, curve.size, curve.extrude, curve.resolution_u = text, size * 1.4, 0 if flat else depth / 2, smooth
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    obj = kit.bpy.data.objects.new("text", curve)
    kit.bpy.context.scene.collection.objects.link(obj)
    mesh = kit.bpy.data.meshes.new_from_object(obj.evaluated_get(kit.bpy.context.evaluated_depsgraph_get()))
    faces = [tuple(p.vertices) for p in mesh.polygons]
    if flat:
        paint_on(m, [turn @ (v.co + Vector((0, 0, depth / 2))) for v in mesh.vertices], faces, mat)
    else:
        m.add([v.co.copy() for v in mesh.vertices], faces, mat, matrix=turn)
    kit.bpy.data.objects.remove(obj, do_unlink=True)
    kit.bpy.data.curves.remove(curve)
    kit.bpy.data.meshes.remove(mesh)


def light(m, p, r, mat, matrix=None):
    """A small lamp that sticks out along z of the matrix"""
    m.lathe([(r, -0.05), (r * 0.8, r * 0.6), (r * 0.3, r)], mat, n=6, matrix=T(p) @ (matrix or M()))


def oct_(a, b, r):
    return [(-a + r, -b), (a - r, -b), (a, -b + r), (a, b - r), (a - r, b), (-a + r, b), (-a, b - r), (-a, -b + r)]


def warp(m, first, move):
    """Moves every corner made since there were `first` of them"""
    for i, v in enumerate(m.bm.verts):
        if i >= first:
            v.co = move(v.co)


def bar(m, a, b, r, mat, n=4):
    m.tube([a, b], r, mat, n=n)


def lattice(m, a, b, w, h, count, r, mat, up=(0, 0, 1), brace=None):
    """A lattice girder from a to b, w wide and h high"""
    a, b, up = Vector(a), Vector(b), Vector(up)
    along = (b - a).normalized()
    side = along.cross(up).normalized()
    up = side.cross(along)
    corner = [side * (sx * w / 2) + up * (sz * h / 2) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for c in corner:
        m.tube([a + c, b + c], r, mat, n=4)
    for i in range(count + 1):
        p, q = a.lerp(b, i / count), a.lerp(b, min(1, (i + 1) / count))
        for j in range(4):
            bar(m, p + corner[j], p + corner[(j + 1) % 4], r * 0.65, brace or mat, 3)
            if i < count:
                s, t = (corner[j], corner[(j + 1) % 4]) if i % 2 else (corner[(j + 1) % 4], corner[j])
                bar(m, p + s, q + t, r * 0.65, brace or mat, 3)


def tyre(m, at_, r=0.75, w=0.5, matrix=None, rim=None, n=10):
    """Lies flat at at_"""
    turn = T(at_) @ (matrix or M())
    s = w / 2
    revolve(m, [(r * 0.55, -s * 0.7), (r * 0.84, -s), (r, -s * 0.5), (r, s * 0.5), (r * 0.84, s), (r * 0.55, s * 0.7)], rubber, n=n, matrix=turn)
    if rim:
        m.lathe([(r * 0.56, -s * 0.5), (r * 0.56, s * 0.5), (r * 0.2, s * 0.62)], rim, n=8, matrix=turn)


def bolt(m, p, r, mat=chrome, matrix=None):
    m.lathe([(r, -0.03), (r * 0.7, r * 0.6)], mat, n=5, matrix=(matrix or M()) @ T(p))


def strip(m, path, width, mat, z=0.02):
    """Something flat along a path over the floor"""
    p = [Vector((*q, 0)) for q in path]
    left, right = [], []
    for i, q in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(0, i - 1)]).normalized()
        n = Vector((-t.y, t.x, 0)) * width / 2
        left.append(tuple((q + n)[:2]))
        right.append(tuple((q - n)[:2]))
    plate(m, right + left[::-1], z, 0.06, mat)


def tracks(m, path, z=0.02, gauge=1.0):
    """Two dark ruts"""
    p = [Vector((*q, 0)) for q in path]
    for s in (-1, 1):
        out = []
        for i, q in enumerate(p):
            t = (p[min(i + 1, len(p) - 1)] - p[max(0, i - 1)]).normalized()
            out.append(tuple((q + Vector((-t.y, t.x, 0)) * s * gauge)[:2]))
        strip(m, out, 0.55, track, z)


def blob(x, y, a, b, seed=0, n=22):
    rnd = random.Random(seed)
    p1, p2 = rnd.random() * 6, rnd.random() * 6
    return [(x + a * cos(t) * (1 + 0.2 * sin(2 * t + p1) + 0.1 * sin(5 * t + p2)), y + b * sin(t) * (1 + 0.2 * sin(3 * t + p1) + 0.08 * sin(4 * t))) for t in (2 * pi * i / n for i in range(n))]


def chevrons(m, x, y, turn, count, mat, z=0.055, size=1.6, step=2.4):
    """Arrows on the floor that point to `turn` degrees"""
    for i in range(count):
        q = i * step
        plate(m, [(q, -size), (q + 0.7, -size), (q + size + 0.7, 0), (q + 0.7, size), (q, size), (q + size, 0)], z, 0.08, mat, matrix=T((x, y, 0)) @ R(d(turn), 4, "Z"))


def car(m, color, matrix=None, squash=1.0, seed=0, wheels=True, roof=None, low=False):
    """A small sedan along x, 4.6 m, that stands on z = 0. squash: how high it still is. low: without the small things"""
    first = len(m.bm.verts)

    def hull(rows, mat):  # x, half as wide, low, high
        m.loft([[(x, y, (lo + hi) / 2 + z) for y, z in oct_(w, (hi - lo) / 2, min(0.14, (hi - lo) * 0.3))] for x, w, lo, hi in rows], mat)
    hull([(-2.25, 0.82, 0.42, 0.88), (-2.1, 0.92, 0.32, 0.98), (-1.35, 0.95, 0.26, 1.0), (1.0, 0.95, 0.26, 0.96), (1.95, 0.9, 0.3, 0.84), (2.2, 0.8, 0.4, 0.72)][1 if low else 0:], color)
    # the cabin: glass with painted posts and a painted roof
    lower, upper = [(-1.55, 0.8), (0.95, 0.8)], [(-0.95, 0.66), (0.25, 0.66)]
    ring = lambda e, z: [(e[0][0], -e[0][1], z), (e[1][0], -e[1][1], z), (e[1][0], e[1][1], z), (e[0][0], e[0][1], z)]  # noqa: E731
    m.loft([ring(lower, 0.95), ring(upper, 1.4)], glass)
    rbox(m, (-0.35, 0, 1.43), (1.35, 1.42, 0.09), roof or color, r=0.04)
    for s in (-1, 1):
        for a, b in ((-1.55, -0.95), (0.95, 0.25), (-0.3, -0.35))[2 if low else 0:]:
            bar(m, (a, s * 0.81, 0.95), (b, s * 0.67, 1.42), 0.055 + 0.03 * low, color, 3)
        for x in (-1.4, 1.4):
            turn = T((x, s * 0.72, 0.36)) @ R(d(-90 * s), 4, "X")
            m.lathe([(0.45, 0.1), (0.45, 0.245)], black, n=6 if low else 9, matrix=turn)
            if wheels:
                m.lathe([(0.36, 0.1), (0.36, 0.27), (0.22, 0.3)], [rubber, rubber, rubber, chrome], n=7 if low else 10, matrix=turn)
        if not low:
            m.box((2.19, s * 0.55, 0.6), (0.12, 0.3, 0.2), lamp if squash == 1 and s > 0 else white)
            m.box((-2.24, s * 0.6, 0.74), (0.08, 0.32, 0.16), neon_red if squash == 1 else trim_red)
    for x in (-2.28, 2.24):
        m.box((x, 0, 0.42), (0.16, 1.8, 0.2), chrome)

    def crush(p):
        q = Vector(p)
        if squash < 1:
            a, b = seed * 1.7, seed * 2.9
            q.z = p.z * squash * (1 - 0.3 * (p.z > 0.93)) + 0.07 * sin(p.x * 2.6 + a) * cos(p.y * 2 + b) + 0.06
            q.x += 0.12 * sin(p.y * 4 + a) + 0.05 * sin(p.z * 9)
            q.y = p.y * 1.1 + 0.09 * sin(p.x * 3.3 + b)
        else:
            dent = 0.12 * sin(p.x * 1.9 + seed) * sin(p.y * 1.7 + seed * 2)
            q.z += dent * (p.z > 0.6)
        return (matrix or M()) @ q
    warp(m, first, crush)


def bale(m, at_, size, colors, seed, turn=0):
    """A car after the crusher: a cube of crumpled layers"""
    first, rnd = len(m.bm.verts), random.Random(seed)
    n, z = 4, 0
    for i in range(n):
        h = size / n * rnd.uniform(0.85, 1.15)
        w = size * rnd.uniform(0.93, 1.05)
        rbox(m, (rnd.uniform(-.04, .04), rnd.uniform(-.04, .04), z + h / 2), (w, size * rnd.uniform(0.93, 1.05), h * 1.06), colors[(i + seed) % len(colors)], r=0.12)
        z += h
    for s in (-0.45, 0.45):
        for a, b in ((size * 1.06, 0.14), (0.14, size * 1.06)):
            rbox(m, (s * size * 0.6 if b > a else 0, s * size * 0.6 if a > b else 0, z / 2), (a, b, z * 1.02), black, r=0.02)
    warp(m, first, lambda p: T(at_) @ R(d(turn), 4, "Z") @ (p + Vector((0.07 * sin(p.z * 7 + seed) + 0.04 * sin(p.y * 9), 0.07 * sin(p.x * 6 + p.z * 5 + seed), 0))))


def drum_barrel(m, p, mat, ring=black, matrix=None, r=0.42, h=1.25):
    m.lathe([(r, 0), (r, h * 0.32), (r * 1.05, h * 0.34), (r, h * 0.37), (r, h * 0.64), (r * 1.05, h * 0.66), (r, h * 0.69), (r, h)],
            [mat, ring, ring, cream, ring, ring, mat, mat, iron], n=10, matrix=T(p) @ (matrix or M()))


def eye(m, matrix, r, look=(0, 0), angry=1):
    """A painted eye that looks to +y of the matrix, x to the right, z up. angry: 1 or -1, the side the brow falls to"""
    m.lathe([(r, -0.1), (r, 0.06), (r * 0.85, 0.12)], white, n=16, matrix=matrix @ R(d(-90), 4, "X"))
    m.lathe([(r * 0.42, 0.0), (r * 0.42, 0.17)], black, n=12, matrix=matrix @ T((look[0] * r, 0, look[1] * r)) @ R(d(-90), 4, "X"))
    rbox(m, (0, 0.12, r * 0.72), (r * 2.5, 0.3, r * 0.5), black, r=0.05, matrix=matrix @ R(d(24 * angry), 4, "Y"))


def teeth(m, matrix, wide, high, count):
    """A grin to +y: a black mouth with a row of pointed teeth from above and below"""
    rbox(m, (0, 0, 0), (wide, 0.16, high), black, r=0.05, matrix=matrix)
    w = wide * 0.94 / count
    for i in range(count):
        x = -wide * 0.47 + w * (i + 0.5)
        for s in (-1, 1):
            m.prism([(x - w * 0.46, s * high * 0.47), (x + w * 0.46, s * high * 0.47), (x, s * high * 0.02)], 0.26, white, matrix=matrix)


# ---------------------------------------------------------------- the yards

def earth(m, outline, bottom, seed, center=None, mats=None):
    """The lump of ground a yard stands on"""
    rnd = random.Random(seed)
    pts = []
    for a, b in zip(outline, outline[1:] + outline[:1]):
        a, b = Vector(a), Vector(b)
        c = max(1, round((b - a).length / 6.5))
        pts += [a.lerp(b, i / c) for i in range(c)]
    mid = Vector(center or (sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts)))
    rows = ((0.03, 0.985), (0.12, 0.975), (0.24, 0.9), (0.38, 0.85), (0.55, 0.64), (0.75, 0.42), (0.92, 0.18), (1, 0.05))
    bump = [[rnd.uniform(0, 1) for _ in pts] for _ in rows]
    rings = []
    for r, (depth, wide) in enumerate(rows):
        ring = []
        for i, p in enumerate(pts):
            b = bump[r][i]
            q = mid + (p - mid) * (wide * (1 - (0.02 if r < 2 else 0.13) * b))
            ring.append((q.x, q.y, -0.8 - (bottom - 0.8) * depth - (0 if r == 0 else (b - 0.5) * bottom * 0.06)))
        rings.append(ring)
    mats = mats or [clay, soil, clay, clay, deep, deep, deep]
    for (a, b), mat in zip(zip(rings, rings[1:]), mats):
        n = len(pts)
        m.add(b + a, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))], mat, uv=6)
    return mid


def ground_collision(c, outline, bottom, mid, top=0.0):
    plate(c, outline, top, 1.0, soil)
    mid = Vector(mid)
    pts = [Vector(p) for p in outline]
    rings = [[(*(mid + (p - mid) * w), z) for p in pts] for z, w in ((-bottom * 0.55, 0.55), (-bottom * 0.36, 0.78), (-0.9, 0.96))]
    c.loft(rings, soil)


def pipe_out(m, p, turn, r, length, mat, flow=True):
    """A pipe out of the earth that drips something green"""
    mat4 = T(p) @ R(d(turn), 4, "Z") @ UPX
    revolve(m, [(r * 0.8, 0), (r, 0), (r, length), (r * 1.18, length), (r * 1.18, length + 0.35), (r * 0.8, length + 0.35)], mat, n=12, matrix=mat4)
    if flow:
        q = R(d(turn), 4, "Z") @ Vector((1, 0, 0))
        s = Vector(p) + q * (length - 0.6)
        m.tube([s - Vector((0, 0, r * 0.35)), s + q * 1.2 - Vector((0, 0, r * 0.4)), s + q * 1.8 - Vector((0, 0, r + 0.8)), s + q * 2 - Vector((0, 0, r + 4)), s + q * 2 - Vector((0, 0, r + 6.5))],
               [r * 0.55, r * 0.55, r * 0.4, r * r * 0.28, 0.05], goo, n=6)


def root(m, p, turn, length, seed):
    rnd = random.Random(seed)
    q = R(d(turn), 4, "Z") @ Vector((1, 0, 0))
    pts, at_ = [], Vector(p)
    for i in range(6):
        pts.append(tuple(at_))
        at_ = at_ + q * length / 6 * (1 - i * 0.17) + Vector((rnd.uniform(-.4, .4), rnd.uniform(-.4, .4), -length / 6 * (0.2 + i * 0.25)))
    m.tube(pts[::2] + pts[-1:], [0.28, 0.2, 0.1, 0.03], brown, n=4)


def socket(m, c, side):
    """Where the shredder drum hangs in the wall of a yard: side -1 is the west one"""
    x = side * (GAP + 0.15)
    box = (side * (GAP + 3.4), DRUM_Y, DRUM_Z - 0.2), (6.4, 6.4, 6.8)
    rbox(m, *box, iron, r=0.3)
    rbox(m, (side * (GAP + 0.75), DRUM_Y, -0.55), (1.0, 10.6, 1.0), hazard, r=0.1, uv=2)
    m.lathe([(2.2, -0.1), (2.2, 0.08)], yellow, n=24, matrix=T((x, DRUM_Y, DRUM_Z)) @ R(d(-90 * side), 4, "Y"))
    c.box((side * (GAP + 3.45), DRUM_Y, DRUM_Z - 0.2), (6.3, 6.4, 6.8), iron)


def west():
    v, c = Mesh(), Mesh()
    plate(v, WEST, 0, 1.0, soil, clay, trim=trim, width=0.5, band=0.45, uv=8)
    mid = earth(v, WEST, 21, 3, (-35, -2))
    ground_collision(c, WEST, 21, mid)
    socket(v, c, -1)
    x, y = MAGNET
    # around the magnet crane: concrete, and rings that show where its loads come
    plate(v, [(x + 7.4 * cos(a) * (1 + .06 * sin(5 * a)), y + 7.4 * sin(a) * (1 + .05 * cos(7 * a))) for a in (2 * pi * i / 28 for i in range(28))], 0.03, 0.2, conc, uv=6)
    for i in range(24):
        for r0, r1 in ((8.9, 9.4), (14.8, 15.3)):
            plate(v, sector(r0, r1, i * 15, i * 15 + 9, 9), 0.055, 0.1, (yellow, red)[r0 > 10], matrix=T((x, y, 0)))
    for i in range(4):  # they go counterclockwise
        a = 45 + 90 * i
        chevrons(v, x + 12.1 * cos(d(a)), y + 12.1 * sin(d(a)), a + 90, 2, yellow, size=1.3, step=1.9)
    # concrete at the landings and slabs elsewhere
    for j, outline in enumerate(([(-24.5, 17.5), (-19, 18.6), (-12.6, 18), (-12.6, 28.2), (-18, 32), (-23, 28.5)], [(-20.5, -5.5), (-12.6, -5.6), (-12.6, 5.6), (-19.5, 5.2)],
                                 [(-41.4, 36), (-30.6, 35.4), (-30.6, 52.8), (-33.2, 55.3), (-38.8, 55.3), (-41.4, 52.8)],
                                 [(-55, -22), (-42, -20), (-41, -27), (-44, -37.5), (-49, -37.8), (-55, -30)])):
        plate(v, outline, 0.03 + 0.002 * j, 0.2, conc, uv=6)
    # riveted plates as patches in the mud
    for (px, py, w, h, t), mat in zip(((-28.5, -28, 7, 6.6, 0), (-15.6, -28, 6, 7, 0), (-50.5, 18, 5, 4, 12), (-29, 24, 5.4, 4.4, -8), (-22, 8, 4, 5, 6), (-52, -9, 4, 6, -5), (-37, 25.5, 5, 5, 3)), (teal, teal, rust, orange, rust, teal2, teal2)):
        turn = T((px, py, 0.02)) @ R(d(t), 4, "Z")
        rbox(v, (0, 0, 0), (w, h, 0.07), mat, r=0.03, matrix=turn, uv=4)
        for sx in (-1, 1):
            for sy in (-1, 1):
                bolt(v, (sx * (w / 2 - .4), sy * (h / 2 - .4), 0.035), 0.14, matrix=turn)
    for j in range(3):  # in front of the ball bridge and the bus
        plate(v, [(-14.6 - j * 1.4, -31.2), (-13.9 - j * 1.4, -31.2), (-13.9 - j * 1.4, -24.8), (-14.6 - j * 1.4, -24.8)], 0.075, 0.1, (red, white, red)[j])
    chevrons(v, -35, 42, 90, 1, yellow, 0.055)
    chevrons(v, -34.5, 47, 0, 2, yellow, 0.055, size=1.4, step=1.8)
    chevrons(v, -21, 23, 0, 3, yellow, 0.055)
    chevrons(v, -18.5, 0, 0, 2, yellow, 0.055)
    letters(v, "PARTS", 2.6, 0.06, white, matrix=T((-48.5, -29, 0.05)) @ R(d(60), 4, "Z") @ FLOOR)
    # ruts, puddles and oil
    tracks(v, [(-50 + 6 * sin(t * 0.55) + t * 0.2, 30 - 4.2 * t) for t in range(16)], 0.02)
    tracks(v, [(-17 - 4 * sin(t * 0.5), -20 + 3.4 * t) for t in range(11)], 0.024)
    tracks(v, [(-46 + 3 * t, -34 + 5 * sin(t * 0.42)) for t in range(8)], 0.022)
    tracks(v, [(-36 + 1.2 * sin(t), 18 + 2.8 * t) for t in range(6)], 0.026)
    for i, (px, py, a, b) in enumerate(((-47, 27, 2.6, 1.7), (-24, -14.5, 2.5, 1.6), (-53, 4, 1.6, 3), (-39, -31, 2.4, 1.5), (-20.5, 14, 2, 1.2), (-27, 30, 1.7, 1.2))):
        plate(v, blob(px, py, a * 1.16, b * 1.2, i), 0.034, 0.1, track)
        plate(v, blob(px, py, a, b, i), 0.042, 0.1, puddle)
    for i, (px, py, a) in enumerate(((-34, -20, 1.5), (-46, 21, 1.2), (-25, 18, 1.1), (-44, -17.5, 1.4))):
        plate(v, blob(px, py, a, a * 0.8, i + 20), 0.04, 0.1, slick)
    # what sticks out below
    for p, turn, r, ln in (((-54, -20, -4), 190, 1.1, 3), ((-47, 32, -5), 120, 0.9, 3.4), ((-15, -14, -5), 0, 0.9, 2.2), ((-36, -35, -5), 265, 1.2, 3), ((-50, 8, -9), 175, 0.7, 5)):
        pipe_out(v, p, turn, r, ln, (rust, teal2, orange, teal, rust)[int(ln) % 5])
    for i in range(16):
        a = 360 / 16 * i + 9
        e = R(d(a), 4, "Z") @ Vector((1, 0, 0))
        q = Vector((-35, -2, 0)) + Vector((e.x * 12, e.y * 19, -7 - (i % 4) * 1.6))
        root(v, q, a, 6 + i % 3 * 1.6, i)
        if i % 2:
            tyre(v, (*(Vector((-35 + e.x * 18.8, -2 + e.y * 31, 0)))[:2], -2.6 - i % 3), 0.95, 0.6, R(d(a), 4, "Z") @ UPX @ R(d(30), 4, "X"), rim=chrome)
    static(A + "West", v, c)


def east():
    v, c = Mesh(), Mesh()
    plate(v, EAST, 0, 1.0, conc, conc, trim=trim, width=0.5, band=0.45, uv=6)
    mid = earth(v, EAST, 19, 8, (35, -2))
    ground_collision(c, EAST, 19, mid, top=0.02)
    socket(v, c, 1)
    # big riveted plates, here and there one is gone
    inner = inset(EAST, 0.75)

    def inside(px, py):
        hit = False
        for (ax, ay), (bx, by) in zip(inner, inner[1:] + inner[:1]):
            if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
                hit = not hit
        return hit
    rnd = random.Random(4)
    for i in range(8):
        for j in range(17):
            px, py = 15.8 + 6 * i, -36.5 + 6 * j
            if abs(py) < 7 and px > 22 or not all(inside(px + sx * 2.95, py + sy * 2.95) for sx in (-1, 1) for sy in (-1, 1)):
                continue
            pick = rnd.random()
            if pick < 0.12:
                continue
            mat = teal if pick < 0.5 else teal2 if pick < 0.8 else rust if pick < 0.88 else orange if pick < 0.94 else cream
            rbox(v, (px, py, 0.0), (5.9, 5.9, 0.07 + 0.004 * (i % 2)), mat, r=0.03, uv=4)
    # the lane of the bulldozer: gravel between stripes, with arrows to the edge it shoves to
    plate(v, [(23, -5), (52.9, -5), (52.9, 5), (23, 5)], 0.03, 0.2, soil, uv=8)
    for s in (-1, 1):
        plate(v, [(23, s * 5.45 - .45), (52.9, s * 5.45 - .45), (52.9, s * 5.45 + .45), (23, s * 5.45 + .45)], 0.05, 0.2, hazard, uv=2)
        plate(v, [(24, s * 3 - .7), (46, s * 3 - .7), (46, s * 3 + .7), (24, s * 3 + .7)], 0.04, 0.2, track)
    chevrons(v, 35.5, 0, 0, 5, red, 0.06, size=1.7, step=3.1)
    for s in (-1, 1):
        letters(v, "KEEP OUT", 1.5, 0.06, white, matrix=T((38, s * 7.1, 0.05)) @ R(d(0 if s < 0 else 180), 4, "Z") @ FLOOR)
    for j in range(3):
        plate(v, [(13.9 + j * 1.4, -31.2), (14.6 + j * 1.4, -31.2), (14.6 + j * 1.4, -24.8), (13.9 + j * 1.4, -24.8)], 0.065, 0.1, (red, white, red)[j])
    chevrons(v, 21, 23, 180, 3, yellow, 0.065)
    chevrons(v, 18.5, 0, 180, 2, yellow, 0.065)
    chevrons(v, 35, 41, 90, 1, yellow, 0.065)
    chevrons(v, 35.5, 47, 180, 2, yellow, 0.065, size=1.4, step=1.8)
    for a in range(0, 360, 20):  # a dohyo with its two lines, where the wrestlers start
        plate(v, sector(6.2, 7.0, a, a + 17, 9), 0.062, 0.1, cream, matrix=T((31, -22, 0)))
    for s in (-1, 1):
        plate(v, [(31 + s * 1.3 - .25, -23.7), (31 + s * 1.3 + .25, -23.7), (31 + s * 1.3 + .25, -20.3), (31 + s * 1.3 - .25, -20.3)], 0.062, 0.1, white)
    annulus(v, 3.3, 3.8, -0.1, 0.06, yellow, n=30, matrix=T((48.5, 25, 0)))
    letters(v, "P", 3.2, 0.06, white, matrix=T((48.5, 25, 0.05)) @ FLOOR)
    tracks(v, [(18 + 3 * sin(t * 0.6), -22 + 3.6 * t) for t in range(14)], 0.045)
    tracks(v, [(24 + 3.2 * t, 15 + 3 * sin(t * 0.7)) for t in range(9)], 0.048)
    for i, (px, py, a, b) in enumerate(((27, 27, 2.3, 1.5), (20, -11, 1.4, 2.1), (47, 16, 2.1, 1.2), (31, -18, 2.2, 1.4))):
        plate(v, blob(px, py, a, b, i + 40), 0.056, 0.1, (puddle, slick)[i % 2])
    for p, turn, r, ln in (((54, -22, -4), 0, 1.1, 2.5), ((50, 28, -5), 60, 0.9, 3), ((16, 8, -5.5), 180, 0.9, 1.5), ((30, -36, -5), 270, 1.2, 3)):
        pipe_out(v, p, turn, r, ln, (teal, orange, rust)[int(ln) % 3])
    for i in range(16):
        a = 360 / 16 * i + 4
        e = R(d(a), 4, "Z") @ Vector((1, 0, 0))
        root(v, (35 + e.x * 12, -2 + e.y * 19, -6.6 - (i % 4) * 1.5), a, 6 + i % 3 * 1.5, i + 30)
        if i % 2 == 0:
            tyre(v, (35 + e.x * 18.6, -2 + e.y * 31, -2.6 - i % 3), 0.95, 0.6, R(d(a), 4, "Z") @ UPX @ R(d(-25), 4, "X"), rim=chrome)
    static(A + "East", v, c)


def north():
    v, c = Mesh(), Mesh()
    plate(v, NORTH, 0, 1.0, conc, conc, trim=trim_red, width=0.5, band=0.45, uv=6)
    mid = earth(v, NORTH, 15, 12, (0, 47.5))
    ground_collision(c, NORTH, 15, mid)
    x, y = PRESS
    # the bed of the press: a red plate, hatched, in a frame of stripes
    rbox(v, (x, y, 0), (9.6, 8.6, 0.09), red, r=0.03, uv=4)
    for s in (-1, 1):
        plate(v, [(x - 5.2, y + s * 4.75 - .42), (x + 5.2, y + s * 4.75 - .42), (x + 5.2, y + s * 4.75 + .42), (x - 5.2, y + s * 4.75 + .42)], 0.05, 0.2, hazard, uv=2)
        plate(v, [(x + s * 5.65 - .42, y - 4.3), (x + s * 5.65 + .42, y - 4.3), (x + s * 5.65 + .42, y + 4.3), (x + s * 5.65 - .42, y + 4.3)], 0.054, 0.2, hazard, uv=2)
        for q in (-1, 1):  # a cross
            strip(v, [(x + s * 0.5, y + q * 0.5), (x + s * 3.9, y + q * 3.6)], 0.8, white, 0.07)
    plate(v, circle(1.2, 24, x, y), 0.075, 0.1, white)
    letters(v, "FREE PARKING", 1.35, 0.06, white, matrix=T((x, 41.6, 0.04)) @ FLOOR)
    for s in (-1, 1):
        chevrons(v, s * 10.8, 40.2, 0, 1, yellow, 0.055, size=1.1)
    plate(v, blob(-9, 53.5, 1.6, 1.1, 3), 0.04, 0.1, slick)
    plate(v, blob(9.5, 44, 1.7, 1.0, 5), 0.04, 0.1, puddle)
    tracks(v, [(-15 + 3 * t, 40 + 1.2 * cos(t * 0.63)) for t in range(11)], 0.022)
    for p, turn, r, ln in (((-13, 44, -4), 200, 0.8, 2.4), ((9, 55, -5), 70, 1.0, 2.5), ((0, 40, -4.5), 270, 1.2, 2.4)):
        pipe_out(v, p, turn, r, ln, (teal, orange, rust)[int(ln * 10) % 3])
    for i in range(10):
        a = 36 * i
        root(v, (8 * cos(d(a)), 47.5 + 6 * sin(d(a)), -5 - i % 3), a, 5 + i % 3, i + 60)
    static(A + "North", v, c)


# ---------------------------------------------------------------- the crossings

def bridge():
    """Along x, 24 m, under the wrecking balls"""
    v, c = Mesh(), Mesh()
    L, W = 23.96, 7.0
    c.box((0, 0, -0.55), (L, W, 1.1), iron)
    rbox(v, (0, 0, -0.45), (L, W - 0.5, 0.86), iron, r=0.05)
    for i in range(8):
        x = -10.5 + 3 * i
        mat = hazard if i in (1, 2, 5, 6) else teal
        rbox(v, (x, 0, -0.02), (2.92, W - 1.0, 0.09 + 0.004 * (i % 2)), mat, r=0.03, uv=2 if mat == hazard else 4)
        for y in (-2.7, 2.7):
            for q in (-1.1, 1.1):
                bolt(v, (x + q, y, 0.025), 0.13)
    annulus(v, 1.5, 2.0, -0.1, 0.05, white, n=30)
    for s in (-1, 1):  # low girders as a kerb that is no rail
        rbox(v, (0, s * (W / 2 - 0.24), -0.42), (L, 0.5, 0.95), trim_red, r=0.06)
        for i in range(16):
            bolt(v, (-11.2 + 1.5 * i, 0, 0), 0.12, chrome, matrix=T((0, s * W / 2, -0.4)) @ R(d(-90 * s), 4, "X"))
    # a truss below
    for s in (-1, 1):
        pts = [(-11.6, -0.9), (-8, -3.6), (8, -3.6), (11.6, -0.9)]
        for a, b in zip(pts, pts[1:]):
            m_ = 0.22
            v.tube([(a[0], s * 2.6, a[1]), (b[0], s * 2.6, b[1])], m_, rust, n=6)
        for i in range(5):
            x = -8 + 4 * i
            bar(v, (x, s * 2.6, -3.6), (x, s * 2.6, -0.8), 0.14, rust)
            if i < 4:
                bar(v, (x, s * 2.6, -3.6 if i % 2 else -0.9), (x + 4, s * 2.6, -0.9 if i % 2 else -3.6), 0.14, rust)
    for i in range(5):
        bar(v, (-8 + 4 * i, -2.6, -3.6), (-8 + 4 * i, 2.6, -3.6), 0.14, rust)
    for i in range(4):
        looks.rope(v, (-6 + 4 * i, -2.6, -3.6), (-4 + 4 * i, 2.6, -3.6), 1.6, 0.06, black)
    static(A + "Bridge", v, c)


def bus():
    """A school bus without its ends, 14 m along x, as a tunnel. The front is +x"""
    v, c = Mesh(), Mesh()
    L, W, H = 13.96, 6.4, 4.5
    school = yellow
    c.box((0, 0, -0.5), (L, W, 1.0), iron)
    rbox(v, (0, 0, -0.48), (L, W - 0.1, 0.92), iron, r=0.05)
    for i in range(7):
        rbox(v, (-6 + 2 * i, 0, -0.02), (1.94, W - 1.0, 0.1 + 0.004 * (i % 2)), cream if i % 2 else teal2, r=0.03, uv=4)
    for s in (-1, 1):
        y = s * (W / 2 - 0.12)
        c.box((0, s * (W / 2 - 0.15), H / 2 - 0.1), (L, 0.3, H - 0.2), iron)
        rbox(v, (0, y, 0.6), (L, 0.26, 1.9), school, r=0.06, uv=5)
        rbox(v, (0, y, 3.75), (L, 0.26, 0.62), school, r=0.06, uv=5)
        for z in (0.45, 1.0, 3.4):
            rbox(v, (0, s * (W / 2 + 0.01), z), (L - 0.1, 0.12, 0.13), black, r=0.03)
        for i in range(8):
            rbox(v, (-6.75 + 1.93 * i, y, 2.5), (0.3, 0.25, 2.1), school, r=0.04)
            if i < 7 and i != (2 if s > 0 else 4):
                rbox(v, (-5.8 + 1.93 * i, y, 2.5), (1.64, 0.08, 1.96), glass, r=0.02)
        letters(v, "SUMO SCHOOL", 0.62, 0.16, black, matrix=T((0, s * (W / 2 + 0.08), 3.85)) @ R(d(0 if s < 0 else 180), 4, "Z"))
        for x in (-4.4, 4.2):  # flat tyres
            v.lathe([(1.25, 0.1), (1.25, 0.5)], black, n=18, matrix=T((x, s * (W / 2 - 0.32), -0.55)) @ R(d(-90 * s), 4, "X"))
            tyre(v, (x, s * (W / 2 + 0.05), -0.6), 1.05, 0.6, R(d(90), 4, "X"), rim=chrome, n=12)
        # headlights and fenders beside the open front, tail lights at the back
        rbox(v, (L / 2 + 0.35, s * 3.0, 0.5), (0.9, 0.9, 1.3), school, r=0.2)
        v.lathe([(0.32, 0), (0.32, 0.12), (0.2, 0.2)], lamp, n=14, matrix=T((L / 2 + 0.78, s * 3.0, 0.62)) @ UPX)
        c.box((L / 2 + 0.4, s * 3.05, 0.5), (0.8, 0.75, 1.3), iron)
        for z, mat in ((3.75, neon_red), (3.1, amber)):
            v.lathe([(0.2, 0), (0.2, 0.1), (0.1, 0.15)], mat, n=12, matrix=T((-L / 2 - 0.01, s * 2.95, z)) @ R(d(-90), 4, "Y"))
            v.lathe([(0.2, 0), (0.2, 0.1), (0.1, 0.15)], mat, n=12, matrix=T((L / 2 + 0.01, s * 2.95, z)) @ UPX)
    # the roof, round, with a dent
    first = len(v.bm.verts)
    n = 12
    arc = [(W / 2 * cos(pi * i / n) * 1.02, 4.0 + 0.95 * sin(pi * i / n)) for i in range(n + 1)]
    under = [(y * 0.93, z - 0.2) for y, z in reversed(arc)]
    v.loft([[(x, y, z) for y, z in arc + under] for x in (-L / 2, -4, -2, 0, 2, 4, L / 2)], school, uv=5)
    warp(v, first, lambda p: p - Vector((0, 0, 0.3 * max(0, cos((p.x - 1) * 0.6)) * max(0, cos(p.y * 0.5 - 0.5)) if abs(p.x - 1) < 2.6 else 0)))
    c.box((0, 0, 4.45), (L, W, 0.6), iron)
    for x in (-5, 0, 5):
        rbox(v, (x, 0, 4.68), (0.5, 1.6, 0.12), lamp, r=0.03)
    for i, x in enumerate((-6, -2.5, 3.2)):  # what lies on it
        tyre(v, (x, -1 + i, 5.05), 0.7, 0.4)
    rbox(v, (5.4, 0, 5.05), (0.7, 1.9, 0.45), orange, r=0.08)
    static(A + "Bus", v, c)


def trailer():
    """A flatbed along x, 14 m, open on both sides"""
    v, c = Mesh(), Mesh()
    L, W = 13.96, 6.6
    c.box((0, 0, -0.45), (L, W, 0.9), iron)
    rbox(v, (0, 0, -0.48), (L, W - 0.6, 0.86), iron, r=0.05)
    for i in range(14):
        rbox(v, (-6.5 + i, 0, -0.03), (0.95, W - 0.9, 0.1 + 0.004 * (i % 3)), (orange, cream, rust)[i % 3], r=0.03, uv=4)
    for s in (-1, 1):
        rbox(v, (0, s * (W / 2 - 0.22), -0.36), (L, 0.46, 0.82), trim, r=0.06)
        for i in range(7):
            v.ball((-6 + 2 * i, s * (W / 2 + 0.02), -0.4), 0.13, (amber, neon_red)[i % 2], n=8)
        for x in (-2.6, 0, 2.6):
            tyre(v, (x, s * 2.3, -2.1), 1.2, 0.9, R(d(90), 4, "X"), rim=chrome, n=12)
        bar(v, (-6.4, s * 2, -0.8), (5.8, s * 2, -1.5), 0.3, rust)
        looks.rope(v, (4, s * 2.4, -0.9), (6.4, s * 2.2, -0.9), 2.2, 0.07, chrome)
    for x in (-2.6, 0, 2.6):
        bar(v, (x, -2.4, -2.1), (x, 2.4, -2.1), 0.2, iron)
    static(A + "Trailer", v, c)


def plane():
    """A cargo plane that came down between the yards, its nose to -y: its wings are the way across, along x at z = 0"""
    v, c = Mesh(), Mesh()
    rows = [(-19.2, 0.25, -3.3), (-18.7, 1.05, -3.2), (-17.4, 1.85, -3.05), (-15.2, 2.45, -2.9), (-12.5, 2.7, -2.9), (5, 2.7, -2.9), (10, 2.2, -2.45), (14, 1.45, -1.8), (17.2, 0.6, -1.2)]
    n = 16
    skin = [cream, cream, cream, cream, trim_red, cream, cream, cream]  # from the top down one side: a red line below the windows
    side = [skin[min(i, n - 1 - i)] for i in range(n)]
    ring = lambda y, r, z, m: [(r * sin(2 * pi * i / m), y, z + r * cos(2 * pi * i / m)) for i in range(m)]  # noqa: E731
    v.loft([ring(*q, n) for q in rows], side, uv=4)
    c.loft([ring(*q, 12) for q in rows[1:]], iron)
    for s in (-1, 1):
        for i in range(9):  # round windows
            y = -11.5 + 1.75 * i
            if not -4 < y < 4:
                v.lathe([(0.36, 0), (0.36, 0.07), (0.24, 0.1)], [chrome, chrome, chrome, lamp if i % 4 == 1 else glass], n=10, matrix=T((s * 2.62, y, -2.35)) @ R(d(78 * s), 4, "Y"))
        letters(v, "SUMO AIR", 1.5, 0.1, trim_red, matrix=T((s * 2.62, 0.4, -3.5)) @ R(d(90 * s), 4, "Z"))
        # the windshield, and a painted shark's mouth
        for a, w in ((14, 0.62), (44, 0.5)):
            rbox(v, (0, 0, 0), (w * 1.7, 1.25, 0.12), glass, r=0.03, matrix=T((s * 2.27 * sin(d(a)), -15.95, -2.93 + 2.25 * cos(d(a)))) @ R(d(a * s), 4, "Y") @ R(d(15), 4, "X"))
        for i in range(6):
            y = -17.6 + 0.85 * i
            r = float(np.interp(y, [q[0] for q in rows], [q[1] for q in rows]))
            z = float(np.interp(y, [q[0] for q in rows], [q[2] for q in rows]))
            out = lambda a, e=0.05: (s * (r + e) * sin(d(a)), y, z + (r + e) * cos(d(a)))  # noqa: E731
            v.tube([out(103), out(118, 0.12)], [0.36, 0.02], white, n=4)
            v.tube([out(137), out(122, 0.12)], [0.36, 0.02], white, n=4)
        eye(v, T((s * 1.8, -16.6, -2.3)) @ R(d(-68 * s), 4, "Z") @ R(d(25), 4, "X"), 0.42, (0.2 * s, -0.1), s)
        # an engine with a bent propeller
        hub = T((s * 6.6, -6.3, -1.25)) @ R(d(90), 4, "X")  # its z to the front
        v.lathe([(0.75, -3.4), (1.02, -1.6), (1.02, -0.3), (0.72, 0), (0.45, 0.02), (0.3, 0.5), (0.08, 0.75)], [cream, trim_red, trim_red, black, chrome, chrome, black, chrome], n=16, matrix=hub)
        for i in range(3):
            a = R(d(30 + 120 * i), 4, "Z")  # none straight up
            v.loft([[hub @ a @ Vector((x, w, 0.25 - bend + t)) for w, t in ((-u, -.05), (u, -.05), (u, .05), (-u, .05))] for x, u, bend in ((0.25, 0.12, 0), (1.0, 0.22, 0.05), (1.6, 0.17, 0.35 * (i == 1)))], black)
        c.box((s * 6.6, -4.6, -1.3), (1.8, 3.4, 1.7), iron)
        # a chain from the nose and one from the tail keep it there
        for y, z, q in ((-13.5, -2.4, -17.5), (9.5, -2.4, 14.5)):
            looks.rope(v, (s * 2.3, y, z), (s * 12.3, q, -1.6), 0.9, 0.11, rust, parts=6, n=4)
    # the wing: a thick board with a round front and a thin back
    half = lambda x: 3.9 - 0.7 * abs(x) / 12  # noqa: E731
    spot = lambda x, y, z: (x, y * half(x), z)  # noqa: E731
    xs = (-11.96, -8, -4, 0, 4, 8, 11.96)
    v.loft([[spot(x, y, z) for y, z in ((-1, -0.45), (-0.97, -0.08), (-0.92, 0), (0.92, 0), (1, -0.12), (1, -0.22), (0, -0.95), (-0.9, -0.85))] for x in xs], [yellow, yellow, cream, yellow, yellow, iron, iron, iron], uv=4)
    c.loft([[spot(x, y, z) for y, z in ((-0.98, -0.2), (-0.94, 0), (0.95, 0), (1, -0.2), (0, -0.95), (-0.9, -0.85))] for x in xs], iron)
    for s in (-1, 1):
        for x in (3.4, 5.4, 9.6):  # flaps, rust and missing skin
            rbox(v, (s * x, 2.35, -0.01), (1.8, 1.5, 0.07), (rust, teal, iron)[int(x) % 3], r=0.02)
        for x in (10.6, 11.5):
            v.box((s * x, 0, -0.03), (0.45, 6.0, 0.1), trim_red)
        chevrons(v, s * 8.2 - 0.8, 0, 90 - 90 * s, 1, trim_red, 0.05, size=1.2)
        annulus(v, 0.95, 1.3, -0.1, 0.05, blue, n=24, matrix=T((s * 5, -1.4, 0)))
        plate(v, looks.star(0.85, 0.36), 0.05, 0.12, trim_red, matrix=T((s * 5, -1.4, 0)))
        v.ball((s * 11.6, -3.3, -0.35), 0.2, (neon_green if s > 0 else neon_red), n=8)
    letters(v, "NO STEP", 0.75, 0.06, black, matrix=T((0, 2.5, 0.02)) @ FLOOR)
    # the tail, with a T on top
    tilt = [(9.6, -0.9), (16.9, -0.9), (17.6, 6.6), (14.6, 6.6)]
    fin = lambda y, z, x: (x, y, z)  # noqa: E731
    for w, mat, pts in ((0.42, teal, tilt), (0.5, trim_red, [(11.62, 2.1), (17.2, 2.1), (17.36, 3.7), (12.68, 3.7)])):
        v.loft([[fin(y, z, x) for y, z in pts] for x in (-w / 2, w / 2)], mat, uv=4)
    c.loft([[fin(y, z, x) for y, z in tilt] for x in (-0.24, 0.24)], iron)
    for q in (-1, 1):
        letters(v, "S", 1.3, 0.1, white, matrix=T((q * 0.26, 14.9, 2.9)) @ R(d(90 * q), 4, "Z"))
    v.loft([[(x, y, z) for y, z in ((14.3 + 0.12 * abs(x), 6.5), (14.3 + 0.12 * abs(x), 6.72), (17.7, 6.68), (17.7, 6.56))] for x in (-5, -2.5, 0, 2.5, 5)], cream, uv=4)
    for s in (-1, 1):
        rbox(v, (s * 4.6, 16.3, 6.63), (0.9, 2.95, 0.26), trim_red, r=0.05)
    v.ball((0, 17.3, 6.95), 0.26, neon_red, n=8)
    c.box((0, 16, 6.6), (10, 3.2, 0.3), iron)
    static(A + "Plane", v, c)


def containers():
    """Two containers side by side with a ramp up to them along x: the deck from 0 to 12, the ramp from -13 to 0"""
    v, c = Mesh(), Mesh()
    H = 2.9
    c.box((6, 0, H / 2 - 0.05), (12, 6.4, H + 0.1), iron)
    c.prism([(-13, -0.3), (0.05, -0.3), (0.05, H), (-13, 0.0)], 6.0, iron)
    for s, mat in ((-1, corr_red), (1, corr_yellow)):
        y = s * 1.6
        rbox(v, (6, y, H / 2), (11.8, 3.06, H - 0.12), mat, r=0.02, uv=3)
        for x in (0.1, 11.9):
            for q in (-1.5, 1.5):
                rbox(v, (x, y + q, H / 2), (0.24, 0.24, H), iron, r=0.03)
        for z in (0.12, H - 0.08):
            rbox(v, (6, y + s * 1.5, z), (12, 0.2, 0.22), mat, r=0.03)
            rbox(v, (12, y, z), (0.2, 3.1, 0.22), mat, r=0.03)
        for q in (-0.6, -0.2, 0.2, 0.6):  # locking bars of the doors
            bar(v, (12.06, y + q * 1.7, 0.2), (12.06, y + q * 1.7, H - 0.2), 0.05, chrome)
        letters(v, "SUMO LINE" if s < 0 else "BONK CO", 1.2, 0.06, white, matrix=T((6, s * 3.14, H / 2)) @ R(d(0 if s < 0 else 180), 4, "Z"))
    for i in range(4):
        rbox(v, (1.55 + 3 * i, 0, H + 0.0), (2.92, 5.7, 0.1 + 0.004 * (i % 2)), (teal, cream)[i % 2], r=0.03, uv=4)
    for s in (-1, 1):
        rbox(v, (6, s * 3.05, H + 0.0), (12.02, 0.36, 0.14), trim, r=0.03)
    rbox(v, (11.9, 0, H + 0.0), (0.36, 6.1, 0.146), trim, r=0.03)
    slope = atan2(H, 13)
    turn = T((-6.5, 0, H / 2)) @ R(-slope, 4, "Y")
    rbox(v, (0, 0, -0.13), (13.3, 5.3, 0.22), rust, r=0.03, matrix=turn, uv=4)
    for i in range(12):
        rbox(v, (-6 + 1.09 * i, 0, -0.01), (0.3, 5.2, 0.05), (cream, orange)[i % 2], r=0.02, matrix=turn)
    for s in (-1, 1):
        rbox(v, (0, s * 2.85, -0.12), (13.3, 0.36, 0.3), trim, r=0.04, matrix=turn)
        for x in (-8.5, -6, -3.5, -1):
            h = (x + 13) / 13 * H - 0.3
            bar(v, (x, s * 2.7, 0), (x, s * 2.7, h), 0.14, iron)
            bar(v, (x, s * 2.7, 0), (x + 2.3, s * 2.7, h + 0.4), 0.1, iron)
    static(A + "Containers", v, c)


# ---------------------------------------------------------------- the landmarks

def portal_crane():
    """The crane with the wrecking balls: x and z of the arena, y from the middle of the bridge"""
    v, c = Mesh(), Mesh()
    for x in (-23.5, -17.5):
        for s in (-1, 1):
            foot, head = (x, s * 5.7, 0), (x + (1.3 if x < -20 else -1.3), s * 2.6, 16.2)
            lattice(v, foot, head, 1.0, 1.0, 7, 0.13, orange, up=(1, 0, 0), brace=rust)
            rbox(v, (x, s * 5.7, 0.35), (1.7, 1.7, 0.9), hazard, r=0.1, uv=2)
            rbox(v, (x, s * 5.7, 0.85), (1.3, 1.3, 0.2), iron, r=0.05)
            c.loft([[(foot[0] + (head[0] - foot[0]) * t + a, foot[1] + (head[1] - foot[1]) * t + b, z) for a, b in ((-w, -w), (w, -w), (w, w), (-w, w))] for z, t, w in ((-0.2, 0, 0.85), (0.8, 0, 0.85), (3, .18, .6), (16, 1, .55))], iron)
    for s in (-1, 1):
        for z, t in ((5.5, 0.34), (11, 0.68)):
            y = s * (5.7 - 3.1 * t)
            bar(v, (-23.5 + 1.3 * t, y, z), (-17.5 - 1.3 * t, y, z), 0.2, orange)
        bar(v, (-23.1, s * 4.65, 5.5), (-18.4, s * 3.6, 11), 0.14, rust)
        bar(v, (-17.9, s * 4.65, 5.5), (-22.6, s * 3.6, 11), 0.14, rust)
    # slewing ring, machine house, cab
    v.lathe([(3.2, 16.0), (3.4, 16.2), (3.4, 16.7), (2.8, 16.8), (2.8, 17.4)], [iron, yellow, iron, chrome, iron, iron], n=28, matrix=T((-20.5, 0, 0)))
    rbox(v, (-23.5, 0, 19.3), (9.5, 5.2, 3.6), corr_yellow, r=0.15, uv=4)
    rbox(v, (-23.5, 0, 21.2), (9.9, 5.6, 0.3), iron, r=0.1)
    for s in (-1, 1):
        letters(v, "WRECK-O-MATIC", 0.85, 0.1, black, matrix=T((-23.5, s * 2.62, 19.6)) @ R(d(0 if s < 0 else 180), 4, "Z"))
        rbox(v, (-23.5, s * 2.6, 18.1), (9.3, 0.1, 0.5), hazard, r=0.03, uv=2)
    rbox(v, (-16.4, -3.9, 18.2), (3.4, 2.6, 2.9), red, r=0.2, uv=4)
    rbox(v, (-15.6, -3.9, 18.6), (2.1, 2.7, 1.5), glass, r=0.1)
    rbox(v, (-16.4, -3.9, 19.75), (3.7, 2.9, 0.2), iron, r=0.06)
    v.lathe([(0.3, 0), (0.3, 0.4), (0.15, 0.55)], amber, n=12, matrix=T((-16.4, -3.9, 19.84)))
    # counterweight
    lattice(v, (-28, 0, 19), (-39, 0, 19), 2.6, 1.8, 5, 0.16, orange, brace=rust)
    for i in range(3):
        rbox(v, (-34.6 - 1.75 * i, 0, 18.4), (1.6, 3.8, 3.6), (conc, hazard, conc)[i], r=0.15, uv=3)
    # the boom over the bridge, a mast and its cables
    lattice(v, (-19, 0, 19.8), (13.5, 0, 19.8), 2.0, 2.2, 12, 0.17, orange, brace=yellow)
    rbox(v, (13.8, 0, 19.8), (0.9, 2.6, 2.8), hazard, r=0.1, uv=2)
    v.ball((14, 0, 21.6), 0.4, neon_red, n=10)
    for s in (-1, 1):
        bar(v, (-21, s * 1.8, 21), (-20, 0, 30), 0.26, orange)
        bar(v, (-26, s * 1.8, 21), (-20.2, 0, 30), 0.2, orange)
        for x, z in ((12, 21), (-3, 21)):
            bar(v, (-20, s * 0.2, 29.8), (x, s * 0.9, z), 0.07, black)
        bar(v, (-20, s * 0.2, 29.8), (-38, s * 1.2, 20), 0.07, black)
    v.lathe([(0.9, -0.35), (0.9, 0.35)], red, n=18, matrix=T((-20, 0, 30)) @ R(d(90), 4, "X"))
    v.ball((-20, 0, 31.2), 0.45, neon_red, n=10)
    # where the balls hang
    for x in BALLS:
        rbox(v, (x, 0, 18.75), (1.3, 1.6, 0.5), red, r=0.1)
        for q in (-0.55, 0.55):
            v.prism([(-0.35, -0.45), (0.35, -0.45), (0.5, 0.6), (-0.5, 0.6)], 0.16, red, matrix=T((x + q, 0, PIVOT)) @ R(d(90), 4, "Z"))
        for y in (-0.7, 0.7):
            v.ball((x, y * 1.6, 18.6), 0.22, amber, n=8)
    static(A + "PortalCrane", v, c)


def magnet_tower():
    v, c = Mesh(), Mesh()
    plate(v, circle(3.4, 8, start=pi / 8), 0.5, 0.8, conc, conc, trim=hazard, width=0.4, uv=2)
    lattice(v, (0, 0, 0.5), (0, 0, 9.0), 3.2, 3.2, 5, 0.2, teal, up=(1, 0, 0), brace=cream)
    v.lathe([(0.8, 0.4), (0.8, 9.2)], iron, n=16)
    v.lathe([(2.6, 8.9), (2.9, 9.1), (2.9, 9.6), (2.4, 9.7)], [iron, yellow, yellow, iron, iron], n=28)
    for i in range(8):
        a = d(45 * i + 22.5)
        tyre(v, (3.15 * cos(a), 3.15 * sin(a), 0.95), 0.8, 0.5, R(a, 4, "Z") @ UPX, rim=(red, yellow)[i % 2])
        v.ball((2.95 * cos(a), 2.95 * sin(a), 9.35), 0.16, amber, n=8)
    rbox(v, (0, -1.75, 5), (2.6, 0.15, 1.9), yellow, r=0.03)
    letters(v, "MAGNET", 0.55, 0.06, black, matrix=T((0, -1.84, 5.35)))
    letters(v, "DANGER", 0.55, 0.06, trim_red, matrix=T((0, -1.84, 4.6)))
    c.lathe([(3.7, -0.3), (3.7, 1.7), (2.3, 3.0), (2.3, 9.6)], teal, n=10)
    static(A + "MagnetTower", v, c)


def crusher():
    """The frame of the press, its bed is around the origin"""
    v, c = Mesh(), Mesh()
    X_, Y_ = 6.4, 5.4
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * X_, sy * Y_
            rbox(v, (x, y, 5.2), (1.3, 1.3, 10.4), hazard, r=0.12, uv=3)
            rbox(v, (x, y, 0.5), (1.8, 1.8, 1.1), iron, r=0.12)
            c.box((x, y, 5), (1.45, 1.45, 11), iron)
            v.lathe([(0.42, 0), (0.42, 0.2), (0.34, 0.75), (0.1, 0.9)], neon_red, n=14, matrix=T((x + sx * 0.68, y, 3.2)) @ R(d(90 * sx), 4, "Y"))
            rbox(v, (x + sx * .66, y, 3.2), (0.12, 1.1, 1.1), black, r=0.03)
            bar(v, (x - sx * 0.5, y, 8.0), (x - sx * 2.4, y, 9.6), 0.3, red)
    rbox(v, (0, 0, 11.0), (14.4, 12.2, 2.6), red, r=0.25, uv=5)
    c.box((0, 0, 11.0), (14.2, 12.0, 2.5), red)
    for z in (9.95, 12.05):
        rbox(v, (0, 0, z), (14.7, 12.5, 0.3), iron, r=0.08)
    for s in (-1, 1):
        y = s * 6.13
        m_ = T((0, y, 11.0)) @ R(d(0 if s > 0 else 180), 4, "Z")
        eye(v, m_ @ T((-5.1, 0, 0.1)), 0.95, (0.15, -0.2), 1)
        eye(v, m_ @ T((5.1, 0, 0.1)), 0.95, (-0.15, -0.2), -1)
        letters(v, "CRUSHY", 1.3, 0.16, white, matrix=T((0, s * 6.14, 11.05)) @ R(d(0 if s < 0 else 180), 4, "Z"))
        for i in range(8):
            v.lathe([(0.2, 0), (0.2, 0.1), (0.1, 0.18)], (amber, lamp)[i % 2], n=10, matrix=T((s * 7.2, -4.9 + 1.4 * i, 11)) @ R(d(90 * s), 4, "Y"))
    # the cylinders the rods go into
    for x in (-2.6, 2.6):
        v.lathe([(1.35, 12.1), (1.35, 12.5), (1.1, 12.6), (1.1, 15.8), (1.3, 15.9), (1.3, 16.4), (0.8, 16.7)], [iron, iron, teal, teal, yellow, yellow, iron, iron], n=22, matrix=T((x, 0, 0)))
        for a in range(8):
            bolt(v, (x + 1.2 * cos(pi * a / 4), 1.2 * sin(pi * a / 4), 12.5), 0.12)
        v.tube([(x, 1.0, 15.2), (x, 2.4, 15.0), (x * 0.6, 3.4, 13.8), (0.4 * x, 3.6, 12.6)], 0.2, black, n=8)
        v.lathe([(1.0, 9.55), (1.0, 9.85)], yellow, n=20, matrix=T((x, 0, 0)))
    rbox(v, (0, 3.6, 13.2), (3.4, 2.2, 2.0), corr_teal, r=0.1, uv=3)
    v.lathe([(0.3, 13.9), (0.3, 16.4), (0.42, 16.5), (0.42, 16.8)], rust, n=12, matrix=T((0.9, 3.8, 0)))
    v.lathe([(0.5, 0), (0.5, 0.3), (0.38, 1.0), (0.1, 1.2)], neon_red, n=16, matrix=T((0, -3.5, 12.15)))
    static(A + "Crusher", v, c)


def sign():
    """The scrap king: a sumo wrestler welded from wrecks that holds up a neon sign. Looks to -y, the sign reads from both sides. Its feet
    are at z = 3.6, on a heap"""
    v, c = Mesh(), Mesh()
    z0 = 21.0  # middle of the sign
    rbox(v, (0, 0, z0), (17, 0.9, 8.6), black, r=0.2)
    c.box((0, 0, z0), (17, 0.9, 8.6), black)
    for z in (-4.4, 4.4):
        rbox(v, (0, 0, z0 + z), (17.6, 1.3, 0.4), red, r=0.1)
    for s in (-1, 1):
        rbox(v, (s * 8.65, 0, z0), (0.4, 1.3, 9.0), red, r=0.1)
        face = R(d(0 if s < 0 else 180), 4, "Z")
        letters(v, "SUMO", 3.6, 0.3, neon_red, matrix=T((0, s * 0.55, z0 + 2.1)) @ face, smooth=3)
        letters(v, "SCRAP", 3.1, 0.3, neon_green, matrix=T((0, s * 0.55, z0 - 1.8)) @ face, smooth=3)
        out = R(d(-90 * s), 4, "X")
        for i, (q, z) in enumerate([(q, z) for z in (-4.4, 4.4) for q in np.linspace(-8.2, 8.2, 13)] + [(q, z) for q in (-8.65, 8.65) for z in np.linspace(-3.2, 3.2, 5)]):
            light(v, (q, s * 0.65, z0 + z), 0.24, (amber, lamp)[i % 2], out)
    # legs, squatting
    for s in (-1, 1):
        rbox(v, (s * 3.5, -0.9, 4.0), (2.3, 3.6, 1.3), iron, r=0.2, uv=3)
        rbox(v, (s * 3.5, -2.8, 3.85), (2.4, 0.5, 0.9), hazard, r=0.1, uv=2)
        v.tube([(s * 3.5, -0.3, 4.4), (s * 3.9, -1.3, 7.0)], [0.95, 0.75], orange, n=10)
        v.tube([(s * 3.9, -1.3, 7.1), (s * 1.5, 0.3, 8.0)], [1.0, 1.35], teal, n=10)
        tyre(v, (s * 4.0, -1.35, 7.1), 1.15, 0.9, R(d(90 * s), 4, "Y"), rim=yellow)
        # arms up to the sign, hands around its edge
        tyre(v, (s * 3.0, 0, 12.2), 1.45, 1.2, R(d(90 * s), 4, "Y"), rim=chrome, n=12)
        v.tube([(s * 3.2, 0, 12.2), (s * 5.9, -0.5, 13.2)], [0.85, 0.7], yellow, n=10)
        v.ball((s * 6.0, -0.5, 13.3), 0.95, iron, n=10)
        v.tube([(s * 6.0, -0.5, 13.3), (s * 6.3, 0, 16.0)], [0.75, 0.6], orange, n=10)
        v.tube([(s * 4.3, 0.75, 12.4), (s * 6.1, 0.55, 14.9)], 0.16, chrome, n=6)
        rbox(v, (s * 6.3, 0, 16.1), (2.0, 2.0, 0.6), iron, r=0.12)
        for i in range(3):
            for q in (-1, 1):
                rbox(v, (s * 6.3 - 0.7 + 0.7 * i, q * 0.88, 16.7), (0.42, 0.3, 1.5), (yellow, red)[i % 2], r=0.08)
        c.box((s * 5.6, -0.2, 13.5), (1.6, 1.6, 5.6), iron)
        c.box((s * 3.4, -0.8, 5.4), (2.4, 3.4, 5.0), iron)
    # belly, belt and a grille with headlights for a chest
    body = T((0, 0.2, 0)) @ M.Diagonal((1, 0.86, 1, 1))
    v.lathe([(1.5, 6.9), (2.9, 7.6), (3.45, 9.0), (3.3, 10.4), (2.7, 12.0), (1.6, 13.0)], [rust, teal, teal, teal, rust, rust, rust], n=18, uv=4, matrix=body)
    revolve(v, [(2.7, 7.35), (3.35, 7.45), (3.55, 8.3), (3.2, 8.5)], white, n=18, matrix=body)
    rbox(v, (0, -2.95, 7.1), (1.7, 0.3, 2.6), trim_red, r=0.08)
    for i in range(5):
        bar(v, (-2.6 + 1.3 * i if i != 2 else 0.95, -2.75, 7.6), (-2.6 + 1.3 * i if i != 2 else 0.95, -2.9, 6.1), 0.1, yellow)
    letters(v, "S", 1.1, 0.1, white, matrix=T((0, -3.12, 7.1)))
    rbox(v, (0, -2.45, 11.2), (2.0, 0.6, 1.0), black, r=0.1)
    for i in range(6):
        v.box((-0.8 + 0.32 * i, -2.78, 11.2), (0.1, 0.08, 0.9), chrome)
    for s in (-1, 1):
        v.lathe([(0.55, 0), (0.55, 0.45), (0.42, 0.55)], [chrome, chrome, chrome, lamp], n=12, matrix=T((s * 1.6, -2.3, 11.2)) @ R(d(90), 4, "X"))
        rbox(v, (0, -2.85 - 0.05 * s, 9.6 + s * 0.45), (2.4, 0.3, 0.12), black, r=0.03)
    c.lathe([(2.6, 6.9), (3.4, 9), (2.8, 12), (1.2, 15)], iron, n=10)
    # the head: an oven with a grim face and a topknot
    rbox(v, (0, -0.4, 14.2), (3.0, 2.7, 2.4), yellow, r=0.35, uv=4)
    face = T((0, -1.76, 14.2)) @ R(d(180), 4, "Z")
    for q in (-1, 1):
        eye(v, face @ T((q * 0.72, 0, 0.35)), 0.46, (0.12 * -q, -0.1), -q)
        v.lathe([(0.45, 0), (0.45, 0.3), (0.2, 0.4)], chrome, n=8, matrix=T((q * 1.5, -0.3, 14.2)) @ R(d(90 * q), 4, "Y"))
    teeth(v, face @ T((0, 0.02, -0.68)), 1.9, 0.62, 6)
    v.lathe([(1.5, 0), (1.35, 0.35), (0.7, 0.55), (0.5, 0.7)], iron, n=12, matrix=T((0, -0.2, 15.38)) @ M.Scale(0.9, 4))
    static(A + "Sign", v, c)


def flood():
    """A floodlight tower that shines to +x"""
    v, c = Mesh(), Mesh()
    rbox(v, (0, 0, 0.3), (2, 2, 0.8), hazard, r=0.1, uv=2)
    lattice(v, (0, 0, 0.6), (0, 0, 12.4), 0.9, 0.9, 8, 0.09, yellow, up=(1, 0, 0), brace=rust)
    rbox(v, (0.1, 0, 12.9), (0.5, 4.6, 2.5), iron, r=0.08)
    for y in (-1.5, 0, 1.5):
        for z in (12.3, 13.5):
            v.lathe([(0.3, 0), (0.55, 0.35), (0.55, 0.45), (0.46, 0.47)], [iron, iron, chrome, chrome, lamp], n=8, matrix=T((0.3, y, z)) @ R(d(18), 4, "Y") @ UPX)
    c.box((0, 0, 0.3), (2, 2, 0.8), iron)
    c.box((0, 0, 7), (1.1, 1.1, 14), iron)
    static(A + "Flood", v, c)


# ---------------------------------------------------------------- scrap

def stacks():
    PAINTS = (teal, red, yellow, blue, cream, pink, orange, lime)
    for name, order, seed in (("StackTall", (1, 0, 2, 5, 3, 6), 2), ("StackLow", (4, 6, 0), 9)):
        v, c = Mesh(), Mesh()
        z, rnd = 0.0, random.Random(seed)
        for i, q in enumerate(order):
            car(v, PAINTS[q], T((rnd.uniform(-.25, .25), rnd.uniform(-.15, .15), z)) @ R(d(rnd.uniform(-7, 7) + 180 * (i % 2)), 4, "Z"), squash=0.55, seed=seed + i, wheels=False, low=True)
            z += 0.61
        c.box((0, 0, z / 2), (4.7, 2.2, z), iron)
        static(A + name, v, c)
    for name, color, seed in (("CarTeal", teal, 4), ("CarRed", red, 7), ("CarBlue", blue, 11)):
        v, c = Mesh(), Mesh()
        car(v, color, seed=seed, roof=(cream if color == teal else None))
        c.box((0, 0, 0.55), (4.6, 1.9, 1.0), iron)
        c.loft([[(-1.5, -.8, 1), (.9, -.8, 1), (.9, .8, 1), (-1.5, .8, 1)], [(-.9, -.65, 1.45), (.25, -.65, 1.45), (.25, .65, 1.45), (-.9, .65, 1.45)]], iron)
        static(A + name, v, c)
    v, c = Mesh(), Mesh()  # what comes out of the crusher
    for i, (x, y, z) in enumerate(((-1.05, 0, 0), (1.05, 0.1, 0), (0.05, 0, 1.95))):
        bale(v, (x, y, z), 1.95, ((teal, red, cream, blue), (yellow, orange, pink, rust), (lime, teal, blue, cream))[i], i + 1, (4, -7, 14)[i])
    c.box((0, 0, 0.98), (4.2, 2.1, 1.96), iron)
    c.box((0, 0, 2.9), (2.1, 2.1, 2.0), iron)
    static(A + "Bales", v, c)
    v, c = Mesh(), Mesh()
    for x, y, count in ((0, 0, 4), (1.6, 0.2, 3), (0.75, 1.45, 5)):
        for i in range(count):
            p = (x + 0.06 * sin(i * 3), y + 0.05 * cos(i * 5), 0.25 + 0.5 * i)
            if i == count - 1:
                tyre(v, p, 0.78, 0.5)
            else:
                v.lathe([(0.65, -0.25), (0.78, -0.12), (0.78, 0.12), (0.65, 0.25)], rubber, n=10, matrix=T(p))
        c.lathe([(0.78, -0.1), (0.78, count * 0.5)], rubber, n=7, matrix=T((x, y, 0)))
    revolve(v, [(0.79, 2.02), (0.83, 2.02), (0.83, 2.24), (0.79, 2.24)], yellow, n=12, matrix=T((0.75, 1.45, 0)))
    static(A + "Tyres", v, c)
    v, c = Mesh(), Mesh()
    for x, y, mat in ((0, 0, teal), (0.95, 0.1, red), (0.45, 0.85, yellow)):
        drum_barrel(v, (x, y, 0), mat)
    drum_barrel(v, (2.0, 0.9, 0.42), lime, matrix=R(d(35), 4, "Z") @ UPX)
    plate(v, blob(3.6, 1.5, 0.9, 0.6, 4), 0.05, 0.1, goo)
    c.box((0.47, 0.4, 0.62), (1.7, 1.5, 1.25), iron)
    c.box((2.55, 1.25, 0.42), (1.2, 1.0, 0.8), iron)
    static(A + "Barrels", v, c)


def gate():
    """The tyre of a monster truck, half in the ground, to drive through along y. 11 m wide, the hole is 5.9 m"""
    v, c = Mesh(), Mesh()
    z0, n = 1.2, 16
    at_ = lambda r, y, a: (r * cos(d(a)), y, z0 + r * sin(d(a)))  # noqa: E731
    profile = [(3.2, -1.0), (3.5, -1.15), (4.6, -1.6), (5.25, -1.45), (5.45, -0.7), (5.45, 0.7), (5.25, 1.45), (4.6, 1.6), (3.5, 1.15), (3.2, 1.0)]
    v.loft([[at_(r, y, -40 + 260 * i / n) for r, y in profile] for i in range(n + 1)], [yellow, rubber, rubber, rubber, rubber, rubber, rubber, rubber, yellow, yellow], uv=3)
    for i in range(20):  # its tread
        a = -34 + 248 * i / 19
        for q in (-1, 1):
            m_ = T((0, 0, z0)) @ R(-d(a + q * 3), 4, "Y") @ T((5.5, q * 0.75, 0)) @ R(d(q * 24), 4, "X")
            v.box((0, 0, 0), (0.36, 1.5, 0.62), rubber, matrix=m_)
    for q in (-1, 1):
        for i in range(9):  # bolts of the rim that was, and a white name
            light(v, at_(3.34, q * 1.07, 0 + 22.5 * i), 0.15, amber, R(d(-90 * q), 4, "X"))
        for i, ch in enumerate("BIGFOOT"):
            a = 138 - 16 * i if q < 0 else 42 + 16 * i
            letters(v, ch, 0.75, 0.12, white, matrix=T(at_(4.1, q * 1.42, a)) @ R(d(90 - a), 4, "Y") @ R(d(0 if q < 0 else 180), 4, "Z") @ R(d(22), 4, "X"))
    for i in range(8):
        a, b = -40 + 32.5 * i, -40 + 32.5 * (i + 1)
        c.loft([[at_(r, y, a), at_(r2, y, a), at_(r2, y, b), at_(r, y, b)] for r, r2, y in ((3.25, 5.2, -1.5), (3.2, 5.6, 0), (3.25, 5.2, 1.5))], rubber)
    static(A + "Gate", v, c)


def heap():
    """A lump of ground beside a yard with a hill of junk on it, 8 m around"""
    v, c = Mesh(), Mesh()
    outline = [(8 * cos(a) * (1 + 0.07 * sin(3 * a)), 8 * sin(a) * (1 + 0.06 * cos(5 * a))) for a in (2 * pi * i / 16 for i in range(16))]
    plate(v, outline, -0.4, 0.8, soil, clay, uv=6)
    earth(v, [(x * 0.98, y * 0.98) for x, y in outline], 12, 21)
    v.lathe([(7.4, -0.6), (6.6, 0.6), (4.6, 2.2), (2.6, 4.0), (0.8, 4.8)], [clay, rust, clay, rust, clay, clay], n=14, uv=5, wave=lambda q, a, r, z: (r * (1 + 0.1 * sin(3 * a + q)), z + 0.3 * sin(4 * a + q * 2)))
    c.lathe([(5.0, -5), (7.9, -1), (7.7, -0.2), (6.4, 1.6), (3.4, 4.4), (1.2, 6)], soil, n=12)
    rnd, colors = random.Random(8), (red, teal, yellow, blue, pink, cream, orange, lime)
    for i in range(8):
        a, r = 2 * pi * i / 8 * 2.6 + 0.4, 5.7 - 0.55 * i
        z = 0.7 + (6.0 - r) * 0.85
        car(v, colors[i % 8], T((r * cos(a), r * sin(a), z)) @ R(a + rnd.uniform(-.5, 1.2), 4, "Z") @ R(d(rnd.uniform(18, 42)), 4, "Y") @ R(d(rnd.uniform(-25, 25)), 4, "X"), squash=(1, 0.7, 0.5)[i % 3], seed=i, wheels=i % 3 == 0, low=True)
    for i in range(8):
        a = 2 * pi * i / 8 + 0.2
        tyre(v, (6.9 * cos(a), 6.9 * sin(a), 0.1 + 0.5 * (i % 2)), 0.85, 0.5, R(rnd.uniform(0, 6), 4, "Z") @ R(rnd.uniform(-.5, .5), 4, "X"), n=8)
    for i in range(5):
        a = 1.25 * i + 0.5
        revolve(v, [(0.4, 0), (0.55, 0), (0.55, 3.6), (0.4, 3.6)], (teal, rust, orange)[i % 3], n=8, matrix=T((4 * cos(a), 4 * sin(a), 2)) @ R(a, 4, "Z") @ R(d(50), 4, "Y"))
    static(A + "Heap", v, c)


def fence():
    """Corrugated sheets with barbed wire, 12 m along x"""
    v, c = Mesh(), Mesh()
    rnd = random.Random(3)
    c.box((0, 0, 1.6), (12, 0.35, 3.4), iron)
    for i in range(6):
        mat = (corr_tin, corr_teal, corr_tin, corr_red, corr_tin, corr_yellow)[i]
        rbox(v, (-5 + 2 * i, 0.05 * (-1) ** i, 1.55), (2.06, 0.09, 2.9 + rnd.uniform(0, 0.45)), mat, r=0.02, uv=3, matrix=R(d(rnd.uniform(-1.6, 1.6)), 4, "Y"))
    for i in range(5):
        x = -6 + 3 * i
        rbox(v, (x, 0.17, 1.75), (0.2, 0.2, 3.7), rust, r=0.04)
        bar(v, (x, 0.17, 3.5), (x, -0.4, 4.1), 0.06, rust)
    for q, (y, z) in enumerate(((0.0, 3.68), (-0.2, 3.88), (-0.38, 4.08))):
        coil = [(-6 + 0.25 * i, y + 0.09 * cos(i * 1.7 + q), z + 0.09 * sin(i * 1.7 + q)) for i in range(0, 49, 2)]
        v.tube(coil, 0.03, chrome, n=3)
    static(A + "Fence", v, c)


def kennel():
    """The dog house of the one who guards the place"""
    v, c = Mesh(), Mesh()
    rbox(v, (0, 0, 0.9), (2.4, 2.6, 1.8), corr_red, r=0.05, uv=2)
    for s in (-1, 1):
        rbox(v, (0, s * 0.8, 2.3), (2.9, 2.1, 0.14), corr_tin, r=0.03, matrix=T((0, 0, 0)) @ T((0, s * 0.8, 2.3)) @ R(d(-38 * s), 4, "X") @ T((0, -s * 0.8, -2.3)), uv=2)
    v.prism([(-1.3, 1.75), (1.3, 1.75), (0, 2.75)], 2.38, corr_red, matrix=R(d(90), 4, "Z"))
    v.prism([(-0.65, 0), (0.65, 0), (0.65, 0.9), (0.4, 1.35), (0, 1.5), (-0.4, 1.35), (-0.65, 0.9)], 0.1, black, matrix=T((1.2, 0, 0.05)) @ R(d(90), 4, "Z"))
    letters(v, "TYSON", 0.36, 0.08, white, matrix=T((1.25, 0, 1.95)) @ R(d(90), 4, "Z"))
    # a bulldog, sitting
    dog = T((2.7, 0.5, 0)) @ R(d(-12), 4, "Z")
    v.ball((0, 0, 0.62), 0.55, cream, n=14, scale=(0.95, 0.9, 1.1), matrix=dog)
    v.ball((0.25, 0, 1.32), 0.42, cream, n=14, scale=(1, 1.15, 0.92), matrix=dog)
    v.ball((0.58, 0, 1.18), 0.25, white, n=10, scale=(0.8, 1.5, 0.8), matrix=dog)
    v.ball((0.8, 0, 1.3), 0.09, black, n=8, matrix=dog)
    revolve(v, [(0.38, -0.08), (0.47, -0.08), (0.47, 0.08), (0.38, 0.08)], red, n=16, matrix=dog @ T((0.12, 0, 1.0)) @ R(d(14), 4, "Y"))
    for i in range(8):
        v.lathe([(0.05, 0.44), (0.01, 0.62)], chrome, n=5, matrix=dog @ T((0.12, 0, 1.0)) @ R(d(45 * i), 4, "Z") @ UPX)
    for s in (-1, 1):
        v.ball((0.6, s * 0.17, 1.47), 0.07, black, n=8, matrix=dog)
        v.ball((0.1, s * 0.4, 1.62), 0.16, brown, n=8, scale=(0.7, 0.7, 1.2), matrix=dog)
        v.ball((0.45, s * 0.3, 0.2), 0.2, cream, n=8, scale=(1.4, 0.8, 1), matrix=dog)
        v.ball((0.7, s * 0.14, 1.0), 0.06, white, n=6, scale=(0.7, 0.7, 1.8), matrix=dog)
    v.lathe([(0.4, 0), (0.34, 0.25), (0.28, 0.12)], blue, n=14, matrix=T((2.6, -0.9, 0)))
    looks.rope(v, (1.3, 0.9, 0.5), (2.3, 0.6, 0.8), 0.35, 0.04, chrome)
    c.box((0, 0, 1.2), (2.5, 2.6, 2.6), iron)
    c.box((2.8, 0.45, 0.8), (1.1, 1.1, 1.6), iron)
    static(A + "Kennel", v, c)


# ---------------------------------------------------------------- the moving parts

BALLS = (-6, 6)


def balls():
    """Two balls on one shaft along x. They hang from the origin and swing along y, with a face on both sides"""
    v, c = Mesh(), Mesh()
    z0 = -ROPE
    prof = [(0.5, -1.95), (1.2, -1.75), (1.85, -1.05), (2.05, -0.2), (1.9, 0.7), (1.4, 1.5), (0.85, 2.1), (0.7, 2.6)]
    for x, skin, ring in ((BALLS[0], iron, yellow), (BALLS[1], yellow, trim_red)):
        here = T((x, 0, 0))
        v.lathe([(r, z0 + z) for r, z in prof], [skin, skin, skin, skin, skin, red, red, chrome, chrome], n=22, uv=3, matrix=here)
        revolve(v, [(1.98, -0.12), (2.13, -0.1), (2.13, 0.1), (1.98, 0.12)], ring, n=22, matrix=here @ T((0, 0, z0 - 1.02)) @ M.Scale(0.9, 4))
        for s in (-1, 1):
            face = here @ T((0, 0, z0)) @ R(d(0 if s > 0 else 180), 4, "Z")
            for q in (-1, 1):
                lean = face @ R(d(-24 * q), 4, "Z") @ T((0, 1.93, 0.45)) @ R(d(12), 4, "X")
                eye(v, lean, 0.52, (0.12 * -q, -0.12), -q)
            teeth(v, face @ T((0, 1.86, -0.72)) @ R(d(-16), 4, "X"), 1.9, 0.62, 6)
        v.lathe([(0.45, z0 + 2.5), (0.45, z0 + 3.0), (0.3, z0 + 3.2)], chrome, n=10, matrix=here)
        n = 15
        for i in range(n + 1):  # a real chain
            link = [(0.26 * cos(a), 0, 0.5 * sin(a)) for a in (2 * pi * j / 6 for j in range(6))]
            v.tube(link + link[:2], 0.1, chrome if i % 2 else rust, n=3, matrix=here @ T((0, 0, z0 + 3.45 + i * (ROPE - 3.6) / n)) @ R(d(90 * (i % 2)), 4, "Z"))
        v.lathe([(0.42, -0.4), (0.42, 0.4)], red, n=12, matrix=here @ UPX)
        c.lathe([(0.9, z0 - 1.9), (1.8, z0 - 1.1), (2.05, z0), (1.6, z0 + 1.2), (0.8, z0 + 2.2), (0.4, z0 + 3.2)], iron, n=10, matrix=here)
    v.lathe([(0.18, -7.2), (0.18, 7.2)], chrome, n=10, matrix=UPX)
    prop("sumo_scrap_ball", "Scrapyard wrecking balls", v, c, reach=22)


def jaw():
    """The plate of the crusher, its underside is at z = 0. The rods go up into the frame"""
    v, c = Mesh(), Mesh()
    rbox(v, (0, 0, 0.85), (9.6, 8.4, 1.0), yellow, r=0.12, uv=4)
    for s in (-1, 1):
        rbox(v, (0, s * 4.22, 0.85), (9.7, 0.12, 0.7), hazard, r=0.03, uv=2)
        rbox(v, (s * 4.82, 0, 0.85), (0.12, 8.5, 0.7), hazard, r=0.03, uv=2)
        for i in range(9):  # teeth all round
            v.prism([(-0.42, 0.5), (0.42, 0.5), (0.14, 0.0), (-0.14, 0.0)], 0.4, chrome, matrix=T((-4 + i, s * 3.95, 0)))
        for i in range(7):
            v.prism([(-0.42, 0.5), (0.42, 0.5), (0.14, 0.0), (-0.14, 0.0)], 0.4, chrome, matrix=T((s * 4.55, -3 + i, 0)) @ R(d(90), 4, "Z"))
    for i in range(6):
        rbox(v, (0, -2.75 + 1.1 * i, 0.3), (8.2, 0.5, 0.42), iron, r=0.1)
    for y in (-3, 3):
        rbox(v, (0, y, 1.6), (9.2, 0.5, 0.7), red, r=0.08)
    for x in (-2.6, 2.6):
        v.lathe([(1.5, 1.3), (1.4, 1.7), (0.95, 1.9), (0.72, 1.95), (0.72, 9.0)], [iron, iron, yellow, iron, chrome, chrome], n=22, matrix=T((x, 0, 0)))
        for a in range(6):
            bolt(v, (x + 1.15 * cos(pi * a / 3), 1.15 * sin(pi * a / 3), 1.75), 0.14)
    kit.floor_cells(c, (9.6, 8.4), 1.35, iron, cell=2.5, top=1.35)
    prop("sumo_scrap_jaw", "Scrapyard car crusher", v, c)


def dozer():
    """Drives to +x, its blade is at x = 0"""
    v, c = Mesh(), Mesh()
    n = 10
    # the blade: a curved shield
    front = [(0.45 - 1.0 * sin(pi * i / n) * 0.55, 0.12 + 2.75 * i / n) for i in range(n + 1)]
    v.prism(front + [(x - 0.32, z) for x, z in reversed(front)], 9.2, red, uv=4)
    for s in (-1, 1):
        rbox(v, (0.02, s * 4.65, 1.5), (0.95, 0.16, 2.9), hazard, r=0.05, uv=2)
    rbox(v, (0.44, 0, 0.2), (0.22, 9.3, 0.36), chrome, r=0.05)
    rbox(v, (0.42, 0, 2.95), (0.36, 9.3, 0.26), rubber, r=0.1)
    face = R(d(-90), 4, "Z")
    for q in (-1, 1):
        eye(v, T((0.02, -q * 1.9, 2.05)) @ face, 0.62, (-q * 0.15, -0.1), -q)
    teeth(v, T((0.08, 0, 1.0)) @ face, 6.4, 0.85, 10)
    # arms, tracks, body, cab
    for s in (-1, 1):
        rbox(v, (-2.6, s * 3.45, 0.95), (4.6, 0.36, 0.5), orange, r=0.08)
        y = s * 2.5
        loop = []
        for i in range(9):
            loop.append((-1.9 + 0.85 * sin(pi * i / 8), 0.9 - 0.85 * cos(pi * i / 8)))
        for i in range(9):
            loop.append((-7.4 - 0.85 * sin(pi * i / 8), 0.9 + 0.85 * cos(pi * i / 8)))
        v.prism(loop, 1.3, black, matrix=T((0, y, 0)))
        for i in range(8):
            for z in (0.08, 1.74):
                rbox(v, (-2.0 - 0.76 * i, y, z), (0.36, 1.44, 0.14), chrome, r=0.03)
        for x, r in ((-1.9, 0.6), (-7.4, 0.6), (-3.2, 0.42), (-4.65, 0.42), (-6.1, 0.42)):
            v.lathe([(r, 0.6), (r, 0.72), (r * 0.4, 0.8)], [yellow, yellow, yellow, red], n=16, matrix=T((x, y, 0.9 if r > 0.5 else 0.7)) @ R(d(-90 * s), 4, "X"))
        rbox(v, (-4.6, y, 2.0), (6.2, 1.5, 0.16), yellow, r=0.05)
        v.tube([(-3.2, s * 1.0, 2.4), (-0.5, s * 1.3, 1.3)], 0.17, chrome, n=8)
        rbox(v, (-1.2, s * 0.95, 3.15), (0.25, 0.6, 0.45), black, r=0.05)
        v.lathe([(0.24, 0), (0.24, 0.1), (0.14, 0.16)], lamp, n=12, matrix=T((-1.08, s * 0.95, 3.15)) @ UPX)
        v.lathe([(0.17, 3.1), (0.17, 4.7), (0.24, 4.75), (0.24, 5.0)], chrome, n=10, matrix=T((-2.2, s * 0.6, 0)))
    rbox(v, (-2.9, 0, 2.05), (3.5, 2.9, 2.0), yellow, r=0.2, uv=4)
    for i in range(5):
        rbox(v, (-1.14, 0, 1.45 + 0.3 * i), (0.1, 2.0, 0.14), black, r=0.02)
    rbox(v, (-6.3, 0, 2.0), (3.4, 3.2, 1.8), yellow, r=0.15, uv=4)
    rbox(v, (-5.9, 0, 3.9), (2.5, 2.9, 2.0), glass, r=0.08)
    for x in (-7.1, -4.7):
        for s in (-1, 1):
            rbox(v, (x, s * 1.42, 3.9), (0.2, 0.2, 2.1), yellow, r=0.04)
    rbox(v, (-5.9, 0, 5.0), (3.1, 3.4, 0.24), orange, r=0.08)
    v.lathe([(0.28, 5.1), (0.28, 5.45), (0.14, 5.6)], amber, n=12, matrix=T((-5.9, 0, 0)))
    rbox(v, (-8.0, 0, 1.9), (0.3, 3.0, 1.2), hazard, r=0.05, uv=2)
    for s in (-1, 1):
        letters(v, "BIG BERTHA", 0.55, 0.06, black, matrix=T((-6.3, s * 1.62, 2.55)) @ R(d(0 if s < 0 else 180), 4, "Z") @ M.Scale(0.55, 4))
    # collision
    c.loft([[(x, -4.6 + 2.3 * i, z) for x, z in ((-0.6, 0.36), (0.5, 0.36), (0.5, 1.7), (0.5, 3.0), (-0.6, 3.0), (-0.6, 1.7))] for i in range(5)], iron)  # one piece: no faces inside
    c.loft([[(x, y, z) for y, z in ((-3.2, 0.36), (3.2, 0.36), (3.2, 2.0), (-3.2, 2.0))] for x in (-8.1, -5.8, -3.5, -1.2)], iron)
    c.box((-4.7, 0, 3.1), (6.6, 2.9, 1.9), iron)
    prop("sumo_scrap_dozer", "Scrapyard bulldozer", v, c, ground="rubber", reach=16)


def magnet():
    """Turns on the tower, z = 0 is the floor. A magnet with a car hangs to +x and a claw full of scrap to -x"""
    v, c = Mesh(), Mesh()
    v.lathe([(2.5, 10.0), (2.7, 10.2), (2.7, 10.6)], [iron, chrome, iron, iron], n=24)
    rbox(v, (0, 0, 11.7), (5.0, 3.4, 2.2), corr_teal, r=0.12, uv=3)
    rbox(v, (0, 0, 12.95), (5.4, 3.8, 0.24), cream, r=0.06)
    for s in (-1, 1):
        rbox(v, (0.2, s * 1.7, 11.9), (2.2, 0.12, 1.0), glass, r=0.03)
        lattice(v, (s * 2.4, 0, 11.4), (s * 12.9, 0, 11.4), 1.3, 1.5, 6, 0.13, yellow, brace=orange)
        bar(v, (s * 0.5, 0, 15.6), (s * 12.4, 0, 12.2), 0.07, black)
        v.ball((s * 13.1, 0, 12.3), 0.3, neon_red, n=8)
        v.lathe([(0.55, -0.25), (0.55, 0.25)], red, n=16, matrix=T((s * 11.9, 0, 10.5)) @ R(d(90), 4, "X"))
        bar(v, (s * 1.2, 0, 13), (0, 0, 15.8), 0.2, yellow)
    v.ball((0, 0, 16), 0.35, amber, n=10)
    # the magnet and its catch
    for q in (-0.12, 0.12):
        v.tube([(11.9, q, 10.4), (11.9, q, 5.0)], 0.06, black, n=6)
    for i in range(3):
        a = 2 * pi * i / 3
        bar(v, (11.9, 0, 5.1), (11.9 + 1.4 * cos(a), 1.4 * sin(a), 3.6), 0.07, chrome)
    v.lathe([(1.9, 2.55), (2.05, 2.65), (2.05, 3.3), (1.5, 3.6), (0.5, 3.75)], [chrome, hazard, red, red, iron, iron], n=30, matrix=T((11.9, 0, 0)))
    for i in range(6):
        a = pi * i / 3
        v.ball((11.9 + 1.98 * cos(a), 1.98 * sin(a), 3.3), 0.14, amber, n=6)
    car(v, blue, T((11.9, 0, 0.75)) @ R(d(4), 4, "Y") @ M.Scale(1.25, 4), seed=5)
    c.loft([[(x, y, z) for y, z in ((-1.25, 0.95), (1.25, 0.95), (1.25, 2.1), (0.9, 2.7), (-0.9, 2.7), (-1.25, 2.1))] for x in (9.0, 10.9, 12.9, 14.75)], iron)
    # it hangs low: rubber strips below it
    for x in (9.5, 14.2):
        rbox(v, (x, 0, 0.75), (0.5, 2.5, 0.5), rubber, r=0.1)
        c.box((x, 0, 0.7), (0.5, 2.5, 0.5), iron)
    # the claw
    v.tube([(-11.9, 0, 10.4), (-11.9, 0, 5.2)], 0.14, chrome, n=8)
    v.lathe([(0.5, 3.9), (0.85, 4.1), (0.85, 4.8), (0.4, 5.3)], [iron, yellow, yellow, iron, iron], n=16, matrix=T((-11.9, 0, 0)))
    for i in range(6):
        turn = T((-11.9, 0, 0)) @ R(pi * i / 3, 4, "Z")
        v.tube([(0.6, 0, 4.4), (1.7, 0, 3.9), (2.25, 0, 2.8), (2.05, 0, 1.6), (1.3, 0, 0.75), (0.5, 0, 0.5)], [0.2, 0.26, 0.3, 0.3, 0.24, 0.12], orange if i % 2 else yellow, n=6, matrix=turn)
        v.tube([(0.5, 0, 5.0), (1.5, 0, 4.15)], 0.1, chrome, n=6, matrix=turn)
    bale(v, (-11.9, 0, 0.85), 2.45, (pink, teal, cream, lime), 3, 20)
    c.lathe([(0.9, 0.45), (2.0, 1.2), (2.4, 2.7), (1.3, 4.3)], iron, n=8, matrix=T((-11.9, 0, 0)))
    prop("sumo_scrap_magnet", "Scrapyard magnet crane", v, c, reach=20)


def shredder():
    """A drum along x with six low ribs, to drive along its top"""
    v, c = Mesh(), Mesh()
    half = DRUM_L / 2
    r_ = lambda a: DRUM_R + 0.025 * cos(6 * a)  # noqa: E731
    ring = lambda x, n, e=0.0: [(x, (r_(2 * pi * i / n) + e) * sin(2 * pi * i / n), (r_(2 * pi * i / n) + e) * cos(2 * pi * i / n)) for i in range(n)]  # noqa: E731
    kit.drum(c, DRUM_R, -half, half, iron, n=32, rings=6)
    n = 48

    def names(i, odd):  # per side of the drum
        q = (i % 8 + 0.5)
        rib = q < 1.6 or q > 6.4
        return (yellow, black)[odd] if rib else red
    bands = 9
    for b in range(bands):
        x0, x1 = -half + DRUM_L * b / bands, -half + DRUM_L * (b + 1) / bands
        v.loft([ring(x0, n), ring(x1, n)], [names(i, b % 2) for i in range(n)], uv=3)
    for b in range(1, 9, 2):  # the cutter discs between
        x = -half + DRUM_L * b / 9
        v.loft([ring(x - 0.16, n, 0.03), ring(x + 0.16, n, 0.03)], chrome)
    for b in range(9):
        for i in range(6):  # blunt studs between the ribs
            a = d(30 + 60 * i)
            x = -half + DRUM_L * (b + 0.5) / 9
            v.lathe([(0.34, r_(a) - 0.1), (0.2, r_(a) + 0.07)], orange, n=6, matrix=T((x, 0, 0)) @ R(-a, 4, "X"))
    for s in (-1, 1):
        turn = R(d(90 * s), 4, "Y")
        v.lathe([(4.1, half - 0.1), (4.1, half + 0.05)], [hazard, hazard, hazard], n=30, matrix=turn, uv=2)
        v.lathe([(2.4, half - 0.1), (2.4, half + 0.1)], iron, n=24, matrix=turn)
        v.lathe([(1.1, half), (1.1, half + 0.45)], chrome, n=18, matrix=turn)
    prop("sumo_scrap_shredder", "Scrapyard shredder drum", v, c, ground="asphalt_wet", friction=0.6, rolls=True)
    static(A + "DrumCradle", *kit.cradle(DRUM_R, GAP - half, teal, hazard))


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=9.5)
    for name in ("West", "East", "North"):
        a.put(A + name, 0, 0)
    for s in (-1, 1):
        a.put(A + "DrumCradle", s * GAP, DRUM_Y, turn=90 - 90 * s)
    a.put(A + "Bridge", 0, BRIDGE_Y)
    a.put(A + "Bus", -23, ROUTE_Y)
    a.put(A + "Trailer", 23, ROUTE_Y)
    a.put(A + "Plane", 0, 0)
    a.put(A + "Containers", 44, -32)
    a.put(A + "PortalCrane", 0, BRIDGE_Y)
    a.put(A + "MagnetTower", *MAGNET)
    a.put(A + "Crusher", *PRESS)
    a.put(A + "Sign", 53, 45.5, -3.0, turn=-28, scale=1.5)
    a.put(A + "Gate", -36, 36.3)
    a.put(A + "Gate", 36, 36.3)
    a.put(A + "Heap", -53, 46, turn=20)
    a.put(A + "Heap", 53, 45.5, turn=130, scale=1.15)
    for x, y, z, turn in ((-57.2, 41.2, -0.2, -40), (55.2, 26.6, 0, 215), (-46.5, -37.2, 0, 60), (49.6, -37.9, 0, 115)):
        a.put(A + "Flood", x, y, z, turn=turn)
    a.put(A + "Fence", -51.8, -34.0, turn=-52, scale=0.9)
    a.put(A + "Fence", -45, 34.0, turn=180 - 3)
    a.put(A + "Fence", 53.6, 31.2, turn=137.5, scale=0.62)
    a.put(A + "Fence", 34, -38.4, turn=0)
    a.put(A + "Kennel", -53.4, 24.5, turn=-25)
    for x, y, turn, name in ((-54.6, 15.5, 85, "StackTall"), (-31.5, -37.8, 3, "StackTall"), (-37.5, -37.9, -4, "StackLow"), (-24.5, 32.3, 2, "StackLow"),
                             (55, -20, 90, "StackTall"), (55, -25.5, 88, "StackLow"), (24, 32.4, 3, "StackTall"), (13.4, -17, 90, "StackLow"), (-13.4, 11.5, 92, "StackLow"),
                             (-13.0, 55, 135, "StackLow")):
        a.put(A + name, x, y, turn=turn)
    a.put(A + "Bales", 8.5, 56.4, turn=-3)
    a.put(A + "Bales", -7, 56.6, turn=4)
    a.put(A + "Bales", 13.6, 35.2 - 3.8 - 18.5, turn=92)
    for x, y, turn in ((-55, 9, 0), (-14.6, -20.5, 40), (39.6, 53.6, 200), (13.6, -9.5, 0)):
        a.put(A + "Tyres", x, y, turn=turn)
    for x, y, turn in ((-55.3, -17, 60), (43.5, 32.4, 10), (22.5, -37.8, 0), (13.4, 40.8, 100)):
        a.put(A + "Barrels", x, y, turn=turn)
    # wrecks that stick out of the ground below
    for x, y, z, turn, tilt, name in ((-56.5, -7, -3.0, 200, -25, "CarRed"), (-24, -36.5, -4.0, 280, 20, "CarTeal"), (54.8, 3, -4.2, 10, -30, "CarBlue"), (42, -36.5, -4, 260, 25, "CarRed"),
                                      (22, 30.5, -4.0, 80, -20, "CarTeal"), (-46, 31, -3.4, 110, 15, "CarBlue"), (-9.5, 40, -3.2, 235, -20, "CarBlue"), (52.5, 20, -5, 15, 15, "CarTeal")):
        a.put(A + name, x, y, z, turn=turn, tilt=tilt)
    a.put(A + "CarTeal", 44.6, 9.8 + 20.6, turn=200)
    a.put(A + "CarRed", -21.8, -36.6, turn=190)

    for x, y, z in ((-36, -11.5, 0), (-49.5, 27, 0), (-47.5, -29, 0), (0, BRIDGE_Y, 0), (PRESS[0], PRESS[1], 0), (-36, 48, 0), (36, 48, 0), (45, 0, 0), (50, -32, 2.95),
                    (48.5, 25, 0), (19, -13, 0), (-18, 23, 0)):
        a.goal(x, y, z)
    for x, y, facing in ((-52, -21, 45), (-44, -23, 60), (-51, -29, 40), (-38, -30, 0), (-31, -22, 0), (-51, 21, -40), (-42, 23, -70), (-35, 28.5, 0), (-28, 19.5, 0),
                         (22, 13, 180), (30, 12.5, 180), (38, 13, 200), (28, 21, 180), (37, 23, 200), (24, -12.5, 180), (32, -13, 180), (41, -13, 180), (24, -22, 180)):
        a.spawn(x, y, facing)

    warm, red_, green_, fire = (1, 0.88, 0.7), (1, 0.16, 0.12), (0.3, 1, 0.4), (1, 0.55, 0.2)
    for x, y, z, color, bright, radius in (
            (-46, 22, 13, warm, 10, 42), (-46, -24, 13, warm, 10, 42), (-24, 14, 12, warm, 10, 38), (-24, -14, 12, fire, 9, 36), (26, 16, 13, warm, 10, 42), (46, 20, 13, warm, 10, 40),
            (28, -20, 13, warm, 10, 42), (48, -24, 13, warm, 10, 40), (40, 0, 11, fire, 9, 36), (0, -28, 11, fire, 10, 38), (0, 42, 7, red_, 9, 30), (0, 53, 6, red_, 8, 26),
            (-34, 48, 11, warm, 9, 34), (36, 47, 12, green_, 9, 34), (0, 12, 10, warm, 9, 36), (-34, 0, -26, green_, 9, 38), (34, 0, -24, red_, 9, 38), (46, 34, 15, warm, 9, 34)):
        a.light(x, y, z, color, bright, radius)
    return a


west()
east()
north()
bridge()
bus()
trailer()
plane()
containers()
portal_crane()
magnet_tower()
crusher()
sign()
flood()
stacks()
gate()
heap()
fence()
kennel()
balls()
jaw()
dozer()
magnet()
shredder()

parts = [
    dict(type="swing", model="sumo_scrap_ball", position=kit.world(0, BRIDGE_Y, PIVOT), heading=0, angle=38, period=7.2, phase=0, reach=22),
    dict(type="punch", model="sumo_scrap_jaw", position=kit.world(*PRESS, 6.2), heading=0, pitch=-90, travel=5.3, windup=0.4, wait=4.5, warn=1.6, out=0.8, hold=0.7, back=2.4, phase=3.5,
         warnSound="alarm", hitSound="bite", reach=8, crush={"from": kit.world(PRESS[0] - 4.8, PRESS[1] - 4.2, -1), "to": kit.world(PRESS[0] + 4.8, PRESS[1] + 4.2, 3)}),
    dict(type="punch", model="sumo_scrap_dozer", position=kit.world(33, 0, 0), heading=0, travel=16.6, windup=0.6, wait=4.5, warn=1.2, out=2.9, hold=0.6, back=4.8, phase=4,
         warnSound="honk", hitSound="rumble", reach=10),
    dict(type="turntable", model="sumo_scrap_magnet", position=kit.world(*MAGNET, 0), startAngle=20, speedStart=0.38, speedEnd=0.72, speedUpTime=150, reach=16),
    dict(type="roll", model="sumo_scrap_shredder", position=kit.world(0, DRUM_Y, DRUM_Z), heading=0, startAngle=0, speedStart=0.2, speedEnd=0.36, speedUpTime=150, reach=13),
]
k.save(arena(), parts, safezone=45, environment={"theme": "night"})
size = [f.stat().st_size for f in kit.meshes.OUT.glob(A + "*.dae")] + [f.stat().st_size for f in kit.VEHICLES.glob("sumo_scrap_*/*.dae")] + [f.stat().st_size for f in kit.TEXTURES.glob("mv_wreckingyard_*")]
print(f"FILES {sum(size) / 1e6:.1f} MB")
