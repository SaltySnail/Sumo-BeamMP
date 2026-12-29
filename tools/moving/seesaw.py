"""Makes the arena Seesaw: a giant child's playroom, the cars are as small as toys.

Run from the repo root: blender -b --factory-startup --python tools/moving/seesaw.py
Seen from above, +y is up. The north side is 2 m higher, everything else is at 0, the rug lies at RUG:

               (teddy bear)
      BLOCKS === xylophone === BRICKS       BLOCKS   nine alphabet blocks       BRICKS  castle of building bricks
        |ramp                    |ramp      DRUM     toy drum                   SORTER  box with holes for shapes
      DRUM ====== RULER ====== SORTER       PUZZLE   foam puzzle on books       GAME    board game on cotton reels
        |bellows                 |glove     The xylophone tilts to its open sides, the ruler is the seesaw: its ends go up and
      PUZZLE ==== crayon ===== GAME         down. The crayon rolls. The bellows spring open and throw cars off to the west,
                                            the glove of the jack-in-the-box strikes across its bridge to the open middle.
"""
import random
import sys
from math import asin, atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
import looks as L  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402

k = kit.Kit("Seesaw")
RUG, DEEP = -14.0, 8.0  # m, the rug, and how deep a car is out
NORTH = 2.0  # m, how much higher the north side is
IN, OUT, LOW, HIGH = 11.4, 37.8, 20.0, 46.4  # the four islands: from IN to OUT in x, from LOW to HIGH in y
SIZE, MID, ROW = OUT - IN, (IN + OUT) / 2, (LOW + HIGH) / 2
GAP = 0.35  # m between a part and the floor
RULER, SKIRT, EDGE = (18.0, 5.0), 2.2, 18.055  # half its length and width, how deep its ends are, where its landings begin
DRUM, SORTER = (-27.8, 10.4), (18.055, 37.35, 9.5)  # x and radius; x from, x to, half its width
CRAYON = 2.7  # m, radius
BELLOWS, WIDE = (-36.7, -14.2, 7.5), 3.7  # hinge x, y and how far they reach; half their width
GLOVE = (34.9, -14.6, 2.55)  # its front at rest

# ---------------------------------------------------------------- materials


def small(picture):  # half the size
    h = picture.shape[0] // 2
    return picture.reshape(h, 2, h, 2, *picture.shape[2:]).mean((1, 3))


warp = L.noise(3, 5) * 0.035
rows = ((L.Y + warp) * L.S).astype(int) % L.S
fine = np.take_along_axis(L.noise(4, 120) * 0.5 + L.noise(6, 230) * 0.5, rows, 0)
rings_ = 0.5 + 0.5 * np.sin(2 * pi * ((L.Y + warp) * 7 + 0.5 * L.noise(2, 6)))
grain = 0.6 * fine + 0.4 * rings_
WOOD = k.texture("wood", L.mix(L.tint(np.ones_like(grain), (0.98, 0.93, 0.84)), (0.70, 0.56, 0.42), np.clip(grain * 0.95 - 0.12, 0, 1)))
WOOD_NM = k.normal("wood", small(fine * 0.6 + rings_ * 0.1), 1.6)
u, v_ = L.X * 32, L.Y * 32
over = (np.floor(u) + np.floor(v_)) % 2
weave = np.where(over > 0, np.sin(pi * (u % 1)) ** 0.5, np.sin(pi * (v_ % 1)) ** 0.5)
CLOTH = k.texture("cloth", small(L.tint((0.62 + 0.38 * weave) * (0.86 + 0.2 * L.cloud(4)), (1, 1, 1))))
CLOTH_NM = k.normal("cloth", small(weave), 1.6)
hair = L.noise(70, 34) * 0.45 + L.noise(120, 60) * 0.35 + L.cloud(6) * 0.4
FUR, FUR_NM = k.texture("fur", small(L.tint(0.45 + 0.6 * hair, (1, 1, 1)))), k.normal("fur", small(hair), 3.5)
hx, hy = L.X * 4 % 1 - 0.5, L.Y * 4 % 1 - 0.5
hexagon = np.maximum(np.abs(hx) * 0.866 + np.abs(hy) * 0.5, np.abs(hy))
stud = np.clip((0.33 - hexagon) / 0.035, 0, 1) - 0.55 * np.clip((0.17 - hexagon) / 0.035, 0, 1)
shade = np.clip((hexagon - 0.30) / 0.04, 0, 1) * np.clip((0.42 - hexagon) / 0.09, 0, 1)
STUDS = k.texture("studs", small(L.tint(0.86 + 0.14 * stud - 0.42 * shade, (1, 1, 1))))
STUDS_NM = k.normal("studs", small(stud), 2.5)
PAGES = k.texture("pages", (L.tint(0.72 + 0.28 * L.noise(2, 150), (1.0, 0.95, 0.82)))[::4, ::4])

RED, ORANGE, YELLOW, GREEN = (0.72, 0.045, 0.03), (0.95, 0.24, 0.02), (0.96, 0.56, 0.03), (0.10, 0.42, 0.07)
TEAL, BLUE, PURPLE, CREAM = (0.02, 0.42, 0.42), (0.025, 0.17, 0.62), (0.30, 0.07, 0.45), (0.93, 0.80, 0.58)


def wooden(name, color, rough=0.5):
    return k.material(name, color, texture=WOOD, normal=WOOD_NM, rough=rough)


def cloth(name, color):
    return k.material(name, color, texture=CLOTH, normal=CLOTH_NM, rough=0.95)


wood = wooden("wood", (0.92, 0.66, 0.38))
pale = wooden("pale", (1.0, 0.86, 0.62))
brown = wooden("brown", (0.36, 0.17, 0.07))
w_red, w_orange, w_yellow, w_green = wooden("w_red", RED), wooden("w_orange", ORANGE), wooden("w_yellow", YELLOW), wooden("w_green", GREEN)
w_teal, w_blue, w_purple = wooden("w_teal", TEAL), wooden("w_blue", BLUE), wooden("w_purple", PURPLE)
WOODS = (w_red, w_blue, w_yellow, w_green, w_orange, w_teal, w_purple)
red, yellow, green, blue = (k.material(n, c, rough=0.22) for n, c in (("red", RED), ("yellow", YELLOW), ("green", GREEN), ("blue", BLUE)))
white, black = k.material("white", (0.95, 0.90, 0.80), rough=0.3), k.material("black", (0.015, 0.013, 0.018), rough=0.25)
stud_green = k.material("stud_green", (0.12, 0.52, 0.09), texture=STUDS, normal=STUDS_NM, rough=0.3)
stud_grey = k.material("stud_sand", (0.95, 0.72, 0.36), texture=STUDS, normal=STUDS_NM, rough=0.3)
c_red, c_cream, c_blue, c_teal = cloth("c_red", (0.78, 0.08, 0.06)), cloth("c_cream", (0.95, 0.80, 0.58)), cloth("c_blue", (0.07, 0.20, 0.55)), cloth("c_teal", (0.05, 0.50, 0.50))
c_gold = cloth("c_gold", (0.92, 0.48, 0.06))
foam = [k.material(n, c, normal=CLOTH_NM, rough=0.9) for n, c in (("foam_coral", (0.90, 0.20, 0.14)), ("foam_sky", (0.12, 0.45, 0.80)), ("foam_lemon", (0.95, 0.66, 0.10)), ("foam_mint", (0.13, 0.60, 0.36)))]
fur, fur_light = k.material("fur", (0.62, 0.30, 0.10), texture=FUR, normal=FUR_NM, rough=1), k.material("fur_light", (1.0, 0.72, 0.42), texture=FUR, normal=FUR_NM, rough=1)
pages = k.material("pages", texture=PAGES, rough=0.9)
steel, gold = k.material("steel", (0.75, 0.76, 0.8), rough=0.25, metal=0.9), k.material("gold", (0.95, 0.62, 0.15), rough=0.28, metal=0.7)
glow = k.material("glow", (1, 0.82, 0.45), rough=0.4, glow=(1.0, 0.66, 0.26))
shade_ = k.material("shade", (1.0, 0.62, 0.30), texture=CLOTH, normal=CLOTH_NM, rough=0.95, glow=(0.62, 0.27, 0.07))
floor = k.material("floor", (0.95, 0.66, 0.44), texture="xp_planks_b.png", normal="xp_planks_nm.png", rough=0.6)

LIE = R(radians(90), 4, "Y")  # a lathe along x


# ---------------------------------------------------------------- shapes

COARSE = {"Teddy", "RingTower", "Lamp", "PencilCup", "ToyBox", "Room", "Cradles", "Track", "Engine", "Wagon", "Tree", "Marble", "Bunting", "WaxCrayon", "JackBox",
          "Castle", "Drum", "Sorter", "GloveBridge"}


def lighter(m, digits):
    """Smaller files: no places in a picture where the material has none, and whole centimetres for what nobody gets close to"""
    layer = m.bm.loops.layers.uv.active
    plain = [not any(key.endswith("Map") for key in k.materials[name]["Stages"][0]) for name in m.materials]
    for face in m.bm.faces:
        for loop in face.loops:
            q = loop[layer].uv
            loop[layer].uv = (0, 0) if plain[face.material_index] else (round(q.x, digits), round(q.y, digits))
    if digits < 3:
        for vert in m.bm.verts:
            vert.co = [round(q, digits) for q in vert.co]
    make = m.to_object

    def clean(*args):  # an edge without a face would end up in the file as a line, kit.slim can't read those
        obj = make(*args)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[q for q in bm.verts if not q.link_faces], context="VERTS")
        bm.to_mesh(obj.data)
        bm.free()
        return obj
    m.to_object = clean


def static(name, visual, collision=None, **kw):
    lighter(visual, 2 if name in COARSE else 3)
    k.static("Seesaw_" + name, visual, collision, **kw)


def side(x, y, z, angle):
    """The matrix of a picture that stands upright at x, y, z and looks to angle (degrees): its x to the right, y up, z out"""
    return T((x, y, z)) @ R(radians(angle + 90), 4, "Z") @ R(radians(90), 4, "X")


def flat(x, y, z, turn=0.0):
    return T((x, y, z)) @ R(radians(turn), 4, "Z")


def text(m, words, size, deep, mat, matrix):
    """In the plane of side() and flat(). Like looks.letters, with fewer corners and without the back"""
    curve = bpy.data.curves.new("text", "FONT")
    curve.body, curve.size, curve.extrude, curve.resolution_u, curve.align_x, curve.align_y = words, size * 1.4, deep / 2, 2, "CENTER", "CENTER"
    obj = bpy.data.objects.new("text", curve)
    bpy.context.scene.collection.objects.link(obj)
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    before = set(m.bm.faces)
    m.add([q.co.copy() for q in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons], mat, matrix=matrix)
    no_back(m, before, matrix)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)
    bpy.data.meshes.remove(mesh)


def no_back(m, before, matrix):
    """Removes what nobody sees from the new faces: those that look into the floor or wall. The order of the faces of a bmesh is no help, it reuses places"""
    out = (matrix.to_3x3() @ Vector((0, 0, 1))).normalized()
    bmesh.ops.delete(m.bm, geom=[f for f in m.bm.faces if f not in before and f.normal.dot(out) < -0.9], context="FACES")


def brick(m, center, size, mat, r=0.12, matrix=None, uv=5.0):
    """A box with chamfered edges for few triangles"""
    x, y, z = (s / 2 for s in size)
    r = min(r, x * 0.8, y * 0.8, z * 0.8)
    m.loft([[(a * (x - i), b * (y - i), h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for i, h in ((r, -z), (0, -z + r), (0, z - r), (r, z))], mat,
           matrix=(matrix or M()) @ T(center), uv=uv)


def sheet(m, outline, matrix, high, mat, low=-0.1, uv=4.0):
    """Something flat that lies on a floor or a wall, its surface high m above it"""
    before = set(m.bm.faces)
    m.loft([[(*p, z) for p in outline] for z in (low, high)], mat, matrix=matrix, uv=uv)
    no_back(m, before, matrix)


def label(m, matrix, size, frame, inner, words, ink, high=(0.03, 0.06, 0.09), wide=0.11):
    """The face of an alphabet block: a coloured frame, a square and a letter"""
    sheet(m, L.rounded((size, size), size * 0.05, 2), matrix, high[0], frame, uv=5)
    sheet(m, L.rounded((size * (1 - 2 * wide),) * 2, size * 0.09, 2), matrix, high[1], inner, uv=5)
    if words:
        text(m, words, size * 0.52, high[2] * 2, ink, matrix)


def cube(m, center, size, mats, words="", turn=0.0, top=True, sides=(0, 90, 180, 270), body=None):
    """An alphabet block. mats: colours that take turns, words: a letter for the top and then for each side"""
    brick(m, (0, 0, 0), (size,) * 3, body or wood, r=size * 0.035, matrix=T(center) @ R(radians(turn), 4, "Z"))
    place = T(center) @ R(radians(turn), 4, "Z")
    words = words + " " * 5
    if top:
        label(m, place @ flat(0, 0, size / 2), size * 0.92, mats[0], pale, words[0].strip(), mats[0])
    for i, a in enumerate(sides):
        q = radians(a)
        h = size / 2
        label(m, place @ side(h * cos(q), h * sin(q), 0, a), size * 0.92, mats[(i + 1) % len(mats)], pale, words[i + 1].strip(), mats[(i + 1) % len(mats)],
              high=(0.05, 0.09, 0.17))


def join(m, other, change):
    """Adds another Mesh, change: from a place in it to one in m"""
    layer, source, made = m.bm.loops.layers.uv.active, other.bm.loops.layers.uv.active, {}
    for vert in other.bm.verts:
        made[vert] = m.bm.verts.new(change(vert.co))
    for face in other.bm.faces:
        new = m.bm.faces.new([made[x] for x in face.verts])
        name = other.materials[face.material_index]
        if name not in m.materials:
            m.materials.append(name)
        new.material_index, new.smooth = m.materials.index(name), True
        for a, b in zip(new.loops, face.loops):
            a[layer].uv = b[source].uv


def ring(m, radius, thick, mat, n=24, sides=8, matrix=None, uv=5.0):
    L.revolve(m, [(radius + thick * cos(2 * pi * (i + 0.5) / sides), thick * sin(2 * pi * (i + 0.5) / sides)) for i in range(sides)], mat, n=n, matrix=matrix, uv=uv)


def coil(m, radius, start, end, turns, thick, mat, matrix, n=12, sides=5):
    count = int(turns * n)
    m.tube([(radius * cos(2 * pi * i / n), radius * sin(2 * pi * i / n), start + (end - start) * i / count) for i in range(count + 1)], thick, mat, n=sides, matrix=matrix)


def heart(size, n=8):
    points = []
    for i in range(2 * n):
        a = 2 * pi * i / (2 * n)
        points.append((size * 0.062 * 16 * sin(a) ** 3 / 2, size * 0.062 * (13 * cos(a) - 5 * cos(2 * a) - 2 * cos(3 * a) - cos(4 * a)) / 2 + size * 0.08))
    return points[::-1]


def drum_outline(n=40, radius=DRUM[1]):
    """The drum with a straight edge towards the ruler. x and y in the arena, counterclockwise"""
    half = RULER[1] + 0.2 - (DRUM[1] - radius)
    a = degrees(asin(half / radius))
    circle = [(DRUM[0] + radius * cos(radians(q)), radius * sin(radians(q))) for q in (a + (360 - 2 * a) * i / n for i in range(n + 1))]
    return [(-EDGE, half), *circle, (-EDGE, -half)]


def drum_edge(x):
    return sqrt(max(0, DRUM[1] ** 2 - (x - DRUM[0]) ** 2))


# ---------------------------------------------------------------- the moving parts

def ruler():
    """The seesaw. Drawn along x, turned because the axis of a swing is x"""
    v, c = Mesh(), Mesh()
    turn = R(radians(-90), 4, "Z")
    a, b = RULER
    for s in (-1, 1):
        L.rbox(v, (0, s * (b - 0.35), -0.44), (2 * a - 1.6, 0.7, 0.92), w_red, matrix=turn, r=0.05, uv=6)
        L.rbox(v, (s * (a - 0.42), 0, -0.45), (0.84, 2 * b, 0.9), red, matrix=turn, r=0.06)
        for i in range(5):  # rubber feet that close the gap when the end is up
            L.rbox(v, (s * (a - 0.62), -4 + 2 * i, -1.5), (0.94, 1.86, 1.38), yellow if i % 2 else red, matrix=turn, r=0.1)
        L.rbox(v, (s * (a - 1.45), 0, -1.35), (0.9, 2 * b - 0.6, 1.0), brown, matrix=turn, r=0.06)
    L.rbox(v, (0, 0, -0.46), (2 * a - 1.7, 2 * b - 1.42, 0.92), pale, matrix=turn, r=0.03, uv=7)
    each = (2 * a - 3.6) / 30
    for i in range(301):
        if i % 2 and i % 5:
            continue
        x = -a + 1.8 + each * i / 10
        long, thick = (1.5, 0.13) if i % 10 == 0 else (1.05, 0.09) if i % 5 == 0 else (0.62, 0.06)
        for s in (-1, 1) if i % 5 == 0 else (1,):
            v.loft([[(x + p * thick / 2, s * (b - 0.78) - s * q, z) for p, q in ((-1, 0), (1, 0), (1, long), (-1, long))] for z in (-0.1, 0.025)], black, matrix=turn)
    for i in range(1, 30):
        if i % 5 == 0:
            text(v, str(i), 1.5, 0.05, w_red, turn @ flat(-a + 1.8 + each * i, 1.65, 0))
    text(v, "SEESAW", 1.5, 0.05, w_blue, turn @ flat(-6.2, -1.7, 0))
    text(v, "30 cm", 1.5, 0.05, w_blue, turn @ flat(6.2, -1.7, 0))
    for s in (-1, 1):
        for i in range(3):  # which way to go
            x = s * (a - 3.6 - 1.5 * i)
            v.loft([[(x + s * p, q, z) for p, q in ((-0.9, -1), (-0.35, -1), (0.45, 0), (-0.35, 1), (-0.9, 1), (-0.1, 0))] for z in (-0.1, 0.03)], w_orange, matrix=turn @ T((0, -1.0, 0)))
    for s in (-1, 1):  # the half round middle that lies on the pencil
        L.rbox(v, (0, s * 3.4, -1.1), (4.2, 0.8, 0.7), w_blue, matrix=turn, r=0.1)
    # the pencil, it rolls along a little
    z, r, long = -2.62, 1.6, 8.6
    pencil(v, turn @ T((0, 0, z)) @ R(radians(90), 4, "X") @ T((0, 0, -long)), r, 2 * long - 2.8, 3.6, w_yellow, end=2.0)
    stations = [-a + 2 * a * i / 14 for i in range(15)]
    c.loft([[(x, -b, 0), (x, -b, -0.9), (x, b, -0.9), (x, b, 0), (x, b / 2, 0), (x, 0, 0), (x, -b / 2, 0)] for x in stations], pale, matrix=turn)
    for s in (-1, 1):
        c.loft([[(s * (a - q), y, z) for q, z in ((0.14, -SKIRT), (0.03, -0.3), (1.9, -0.3), (1.9, -1.8))] for y in (-b + 0.1, 0, b - 0.1)], red, matrix=turn)
    lighter(v, 3)
    k.prop("sumo_toy_ruler", "Toy seesaw ruler", v, c, ground="asphalt", friction=0.9, reach=24)


def pencil(m, matrix, r, long, tip, mat, end=1.4, n=6, lead=None):
    """A pencil along z from 0: eraser, ferrule, a six-sided body, its point"""
    lead = lead or black
    m.lathe([(r * 0.8, 0), (r * 0.96, 0.25), (r * 0.96, end * 0.5)], c_red, n=12, matrix=matrix)
    m.lathe([(r * 1.0, end * 0.45), (r * 1.06, end * 0.55), (r * 1.0, end * 0.7), (r * 1.06, end * 0.85), (r * 1.0, end)], gold, n=12, matrix=matrix)
    m.lathe([(r * 1.04, end), (r * 1.04, long)], mat, n=n, matrix=matrix)
    m.lathe([(r * 1.0, long - 0.02), (r * 0.32, long + tip * 0.72)], pale, n=12, matrix=matrix)
    m.lathe([(r * 0.33, long + tip * 0.7), (r * 0.05, long + tip)], lead, n=8, matrix=matrix)


BARS = 10


def half_xylophone(x):
    return 5.5 - 1.3 * (x + 11.05) / 22.1


def xylophone():
    v, c = Mesh(), Mesh()
    long, deep = 2 * IN - 0.11, 1.7
    colors = (w_red, w_orange, w_yellow, w_green, w_teal, w_blue, w_purple)
    each = long / BARS
    for i in range(BARS):
        x0, x1 = -long / 2 + each * i + 0.05, -long / 2 + each * (i + 1) - 0.05
        w0, w1 = half_xylophone(x0), half_xylophone(x1)
        rings = []
        for d, z in ((0.08, -0.42), (0, -0.34), (0, -0.08), (0.08, 0)):
            rings.append([(x0 + d, -w0 + d, z), (x1 - d, -w1 + d, z), (x1 - d, w1 - d, z), (x0 + d, w0 - d, z)])
        v.loft(rings, colors[i % 7], uv=5)
        for s in (-1, 1):
            y = s * (min(w0, w1) - 1.0)
            v.lathe([(0.3, -0.05), (0.3, 0.02), (0.2, 0.035)], white, n=8, matrix=T(((x0 + x1) / 2, y, 0)))
        text(v, "CDEFGABCDE"[i], 1.1, 0.05, white, flat((x0 + x1) / 2, 0, 0))
    for s in (-1, 1):  # the rails below the bars
        v.loft([[(x, s * (half_xylophone(x) - 1.35 + d), z) for d, z in ((-0.45, -1.2), (0.45, -1.2), (0.45, -0.4), (-0.45, -0.4))] for x in (-long / 2 + 0.04, long / 2 - 0.04)], brown)
        L.rbox(v, (s * (long / 2 - 0.5), 0, -1.05), (0.72, 2 * half_xylophone(s * long / 2) - 1.0, 1.25), pale, r=0.1)
        for y in (-1, 1):
            sheet(v, L.star(0.75, 0.33), side(s * (long / 2 - 0.05), y * 2, -1.0, 0 if s > 0 else 180), 0.02, red)
    # the half round block it rolls on
    v.prism([(3.0 * cos(radians(q)), 0.1 + 3.0 * sin(radians(q))) for q in range(180, 361, 15)][::-1], 7.0, w_red, matrix=R(radians(90), 4, "Z") @ T((0, 0, -0.5)))
    for x in (-3.52, 3.52):
        v.lathe([(1.2, -0.08), (1.2, 0.08)], gold, n=16, matrix=T((x, 0, -1.75)) @ LIE)
    stations = [-long / 2 + long * i / 9 for i in range(10)]
    c.loft([[(x, y * half_xylophone(x), 0) for y in (1, 0.5, 0, -0.5, -1)] + [(x, -half_xylophone(x) + 0.75, -z), (x, half_xylophone(x) - 0.75, -z)] for x, z in
            zip(stations, [0.75] + [deep] * 8 + [0.75])], w_red)  # thin at its ends, those swing out
    lighter(v, 3)
    k.prop("sumo_toy_xylophone", "Toy xylophone", v, c, ground="snow_packed", friction=0.9, reach=17)


def crayon():
    """Rolls around x, its tip goes below the board game"""
    v, c = Mesh(), Mesh()
    r, long = CRAYON, 2 * IN - 2 * GAP
    h = long / 2
    n = 36
    v.lathe([(r - 0.16, -h), (r, -h + 0.16), (r, -h + 2.3)], w_orange, n=n, matrix=LIE, uv=5)
    v.lathe([(r, h - 2.3), (r, h - 0.16), (r - 0.2, h)], w_orange, n=n, matrix=LIE, uv=5)
    v.lathe([(1.45, h - 0.1), (1.4, h + 0.15), (0.6, h + 0.25), (0.5, h + 2.6), (0.25, h + 2.8)], w_orange, n=20, matrix=LIE, uv=5)
    # the paper around it: dark ends with a wave, and the middle with a name
    v.lathe([(r + 0.0, -h + 2.2), (r + 0.045, -h + 2.25), (r + 0.045, h - 2.25), (r, h - 2.2)], c_gold, n=n, matrix=LIE, uv=4)
    for s in (-1, 1):
        for q in range(12):  # a zigzag of cloth-like paper
            a0, a1 = 2 * pi * q / 12, 2 * pi * (q + 1) / 12
            am, rr = (a0 + a1) / 2, r + 0.045
            points = []
            for t, x in ((0, 0), (0.25, 0), (0.5, 0), (0.75, 0), (1, 0), (0.75, 1.0), (0.5, 2.0), (0.25, 1.0)):
                points.append((a0 + (a1 - a0) * t, s * (h - 2.3 - x)))
            v.loft([[(x, q2 * cos(a), q2 * sin(a)) for a, x in points] for q2 in (rr - 0.12, rr + 0.02)], black)
        ring(v, r + 0.03, 0.06, black, n=n, sides=4, matrix=T((s * (h - 2.25), 0, 0)) @ LIE)
    for start in (0, 180):
        words = Mesh()
        text(words, "ORANGE", 2.0, 0.05, black, M())
        for y in (-0.6, 0, 0.6):  # so that they can bend
            bmesh.ops.bisect_plane(words.bm, geom=[*words.bm.verts, *words.bm.edges, *words.bm.faces], plane_co=(0, y, 0), plane_no=(0, 1, 0))

        def bend(p, start=start):
            a, rr = radians(start + 90) - p.y / r, r + 0.075 + p.z
            return Vector((p.x, rr * cos(a), rr * sin(a)))
        join(v, words, bend)
        words.bm.free()
        stars = Mesh()
        for x in (-6.2, 6.2):
            sheet(stars, L.star(0.9, 0.4), T((x, 0, 0)), 0.025, red, low=-0.04)
        join(v, stars, bend)
        stars.bm.free()
    kit.drum(c, r + 0.02, -h, h, w_orange, n=30, rings=6)
    c.lathe([(0.6, h - 0.1), (0.5, h + 2.7)], w_orange, n=6, matrix=LIE)  # its tip
    lighter(v, 3)
    k.prop("sumo_toy_crayon", "Toy crayon", v, c, ground="asphalt_wet", friction=0.6, reach=19, rolls=True)
    static("Cradle", *kit.cradle(r + 0.02, GAP, w_blue, c_gold, length=4.6))


def bellows():
    """A piece of a cylinder around the hinge (x): whatever it does, its round end stays as close to the floor"""
    v, c = Mesh(), Mesh()
    r, w, low = BELLOWS[2], WIDE, 37
    folds = 8
    for i in range(folds):  # the folds
        a0, a1 = radians(-1.6 - (low - 1.6) * i / folds), radians(-1.6 - (low - 1.6) * (i + 1) / folds)
        am = (a0 + a1) / 2
        for s, half in enumerate((a0, a1)):  # every fold comes out in its middle
            for q in (0,):
                rings = []
                for ww, rr, a in ((w - 0.32, r - 0.4, half), (w - 0.04, r - 0.06, am)):
                    rings.append((ww, rr, a))
                (w0, r0, b0), (w1, r1, b1) = rings
                verts = [(-w0, 0.5, 0), (w0, 0.5, 0), (-w0, r0 * cos(b0), r0 * sin(b0)), (w0, r0 * cos(b0), r0 * sin(b0)),
                         (-w1, 0.5, -0.02), (w1, 0.5, -0.02), (-w1, r1 * cos(b1), r1 * sin(b1)), (w1, r1 * cos(b1), r1 * sin(b1))]
                v.add(verts, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (2, 3, 7, 6), (0, 4, 5, 1)], c_red if (i + s) % 2 else c_gold, uv=2.5)
    # its lid
    L.rbox(v, (0, r / 2 + 0.05, -0.12), (2 * w, r - 0.16, 0.24), w_yellow, r=0.05, uv=5)
    sheet(v, L.rounded((2 * w - 0.9, r - 1.2), 0.6, 3), T((0, r / 2 + 0.05, 0)), 0.02, w_red)
    sheet(v, L.star(2.4, 1.15), T((0, r / 2 - 0.1, 0)), 0.045, w_yellow)
    sheet(v, L.star(1.5, 0.7), T((0, r / 2 - 0.1, 0)), 0.065, white)
    for s in (-1, 1):
        for q in (0.8, r - 0.75):
            v.ball((s * (w - 0.24), q, 0), 0.16, gold, n=6, scale=(1, 1, 0.35))
        v.tube([(s * w * 0.55, 0.25, -0.2), (s * w * 0.98, 0.25, -0.2)], 0.22, gold, n=8)
    end = [(r * cos(radians(a)), r * sin(radians(a))) for a in (0, -12.3, -24.6, -low)]
    c.loft([[(x, y, z) for y, z in [(0.25, 0), (0.25, -0.2)] + end[::-1] + [(5.05, 0), (2.65, 0)]] for x in (-w, -w / 3, w / 3, w)], w_red)
    lighter(v, 3)
    k.prop("sumo_toy_bellows", "Toy bellows", v, c, ground="asphalt", friction=0.9, reach=13)


def glove():
    """The boxing glove of the jack-in-the-box. The origin is its front, it looks to +x"""
    v, c = Mesh(), Mesh()
    r = 2.2
    v.lathe([(0.7, -4.3), (1.5, -4.0), (2.0, -3.1), (2.2, -2.1), (2.05, -1.1), (1.5, -0.35), (0.7, -0.04)], red, n=20, matrix=LIE)
    v.tube([(-3.1, 1.3, 0.9), (-2.3, 1.9, 1.35), (-1.3, 1.75, 1.45), (-0.75, 1.2, 1.35)], [0.65, 0.85, 0.8, 0.5], red, n=10)  # the thumb
    shape = [(-0.04, 0.0), (-0.04, 0.7), (-0.35, 1.5), (-1.1, 2.05), (-2.1, 2.2)]
    for z in (-0.95, 0.0, 0.95):  # seams of the fingers, along its surface
        line = []
        for i in range(-6, 7):
            y = i * 0.32
            far = hypot(y, z)
            x = next(a[0] + (b[0] - a[0]) * (far - a[1]) / (b[1] - a[1]) for a, b in zip(shape, shape[1:]) if far <= b[1])
            line.append((x, y, z))
        v.tube(line, 0.09, black, n=6)
    v.lathe([(1.3, -5.5), (1.72, -5.35), (1.72, -4.25), (1.4, -3.95)], white, n=20, matrix=LIE)
    v.lathe([(1.78, -5.0), (1.78, -4.65)], blue, n=20, matrix=LIE)
    coil(v, 1.15, -11.8, -5.4, 7, 0.16, steel, LIE)
    v.tube([(-11.8, 0, 0), (-5.4, 0, 0)], 0.42, w_blue, n=8)
    sheet(v, L.star(0.85, 0.38), T((-2.2, 0, 2.12)), 0.1, white, low=-0.3)
    c.lathe([(1.7, -5.4), (r, -3.3), (r, -1.4), (0.9, -0.02)], red, n=10, matrix=LIE)
    c.lathe([(1.2, -11.8), (1.2, -10), (1.2, -7.6), (1.2, -5.3)], steel, n=6, matrix=LIE)
    lighter(v, 3)
    k.prop("sumo_toy_glove", "Toy boxing glove", v, c, ground="rubber", reach=17)


# ---------------------------------------------------------------- the islands

def blocks():
    """North west: nine alphabet blocks. Top at NORTH"""
    v, c = Mesh(), Mesh()
    s = SIZE / 3
    letters = ("XYZ", "123", "ABC")
    colors = ((w_red, w_yellow, w_blue), (w_green, w_orange, w_purple), (w_blue, w_teal, w_red))
    outer = iter("SUMOTOYSPLAYFUN&")
    for j in range(3):
        for i in range(3):
            x, y = -OUT + s * (i + 0.5), LOW + s * (j + 0.5)
            sides = [a for a, on in ((0, i == 2), (90, j == 2), (180, i == 0), (270, j == 0)) if on]
            own = colors[j][i]
            cube(v, (x, y, NORTH - s / 2), s - 0.06, (own, WOODS[(2 * i + 3 * j + 1) % 7], WOODS[(i + 4 * j + 3) % 7]), letters[j][i] + "".join(next(outer) for _ in sides), sides=sides)
    low, dice = NORTH - s - RUG, random.Random(3)
    for i, (x, y) in enumerate(((-OUT + 4.4, LOW + 4.4), (-IN - 4.4, LOW + 4.4), (-OUT + 4.4, HIGH - 4.4), (-IN - 4.4, HIGH - 4.4), (-MID, LOW + 4.0))):
        cube(v, (x, y, RUG + low / 2 - 0.02), low, (WOODS[(i + 2) % 7], WOODS[(i + 5) % 7]), "", turn=dice.uniform(-9, 9), top=False, sides=((180, 270), (0, 270), (90, 180), (0, 90), (270,))[i], body=pale)
    # on top, in the corner: a smaller block, a roof and an arch
    x, y = -OUT + 3.2, HIGH - 3.2
    cube(v, (x, y, NORTH + 2.1), 4.2, (w_yellow, w_red, w_green), "?S?SU", turn=14)
    v.prism([(-2.3, 0), (2.3, 0), (0, 2.3)], 3.6, w_red, matrix=T((x, y, NORTH + 4.25)) @ R(radians(14), 4, "Z"))
    for q in (-1, 1):
        brick(v, (-IN - 5.6 + q * 2.6, HIGH - 1.3, NORTH + 1.6), (1.6, 1.8, 3.2), w_blue if q < 0 else w_green)
    arch = [(4.0, 0), (4.0, 2.4), (-4.0, 2.4), (-4.0, 0)] + [(2.0 * cos(radians(q)), 1.5 * sin(radians(q))) for q in range(180, -1, -30)]
    v.prism(arch, 1.8, w_yellow, matrix=T((-IN - 5.6, HIGH - 1.3, NORTH + 3.2)))
    v.ball((-IN - 5.6, HIGH - 1.3, NORTH + 6.6), 1.05, w_red, n=14)
    c.box((-MID, ROW, NORTH - s / 2), (SIZE, SIZE, s), wood)
    c.box((0, 0, 2.1), (4.2, 4.2, 4.2), wood, matrix=T((x, y, NORTH)) @ R(radians(14), 4, "Z"))
    for q in (-1, 1):
        c.box((-IN - 5.6 + q * 2.9, HIGH - 1.3, NORTH + 1.6), (2.2, 1.8, 3.4), wood)
    c.box((-IN - 5.6, HIGH - 1.3, NORTH + 4.5), (8, 1.8, 2.4), wood)
    static("Blocks", v, c)


def stud_top(m, x, y, z, mat, r=0.62, high=0.42):
    m.lathe([(r, -0.1), (r, high - 0.08), (r - 0.09, high)], mat, n=6, matrix=T((x, y, z)))


def wall(m, a, b, z, courses, each, high, thick, mats, seed, studs=False):
    """Bricks from a to b (x, y along one axis), every other row shifted by half a brick"""
    dice = random.Random(seed)
    a, b = Vector((*a, 0)), Vector((*b, 0))
    long, way = (b - a).length, (b - a).normalized()
    turn = R(atan2(way.y, way.x), 4, "Z")
    for row in range(courses):
        cuts = [0.0]
        first = each if row % 2 == 0 else each / 2
        while cuts[-1] < long - 0.01:
            step = first if len(cuts) == 1 else each
            cuts.append(min(long, cuts[-1] + step) if long - cuts[-1] - step > each * 0.3 else long)
        for p, q in zip(cuts, cuts[1:]):
            brick(m, ((p + q) / 2, 0, z + high * (row + 0.5)), (q - p - 0.06, thick, high - 0.05), dice.choice(mats), r=0.1, matrix=T(a) @ turn)
    if studs:
        for i in range(int(long / 2.2)):
            p = a + way * (1.1 + 2.2 * i)
            stud_top(m, p.x, p.y, z + courses * high, mats[0])


def castle():
    """North east: a castle of building bricks"""
    v, c = Mesh(), Mesh()
    brick(v, (MID, ROW, NORTH - 0.6), (SIZE, SIZE, 1.2), stud_green, r=0.08, uv=8.8)
    for s in (-1, 1):  # a border of smooth plates
        brick(v, (MID, ROW + s * (SIZE / 2 - 0.45), NORTH - 0.35), (SIZE + 0.04, 0.94, 0.76), yellow, r=0.06)
        brick(v, (MID + s * (SIZE / 2 - 0.45), ROW, NORTH - 0.35), (0.92, SIZE - 1.86, 0.76), yellow, r=0.06)
    for i in range(6):  # smooth tiles: a chequered way in, and a crest
        for j in range(2):
            brick(v, (RAMP_X[1][0] + 1.3 + 2.2 * j + 1.5, LOW + 2.2 + 2.2 * i, NORTH - 0.06), (2.16, 2.16, 0.16), white if (i + j) % 2 else red, r=0.03)
    sheet(v, L.circle(4.6, 8, start=pi / 8), T((IN + 7.4, ROW + 2.2, NORTH)), 0.03, yellow)
    sheet(v, L.circle(4.1, 8, start=pi / 8), T((IN + 7.4, ROW + 2.2, NORTH)), 0.05, blue)
    crown = [(-2.5, -1.8), (2.5, -1.8), (2.9, 1.6), (1.4, 0.2), (0, 2.4), (-1.4, 0.2), (-2.9, 1.6)]
    sheet(v, crown, T((IN + 7.4, ROW + 2.2, NORTH)), 0.075, yellow)
    colors = [red, red, blue, yellow, white]
    e = 1.3
    for i, (a, b) in enumerate((((IN + 0.2, LOW + e), (OUT - 0.2, LOW + e)), ((IN + 0.2, HIGH - e), (OUT - 0.2, HIGH - e)), ((IN + e, LOW + 2.4), (IN + e, HIGH - 2.4)), ((OUT - e, LOW + 2.4), (OUT - e, HIGH - 2.4)))):
        wall(v, a, b, NORTH - 1.2 - 7.5, 3, 5.2, 2.5, 2.2, colors, i)
    for i, (x, y) in enumerate(((IN + 4.2, LOW + 4.2), (OUT - 4.2, LOW + 4.2), (IN + 4.2, HIGH - 4.2), (OUT - 4.2, HIGH - 4.2))):  # its feet
        for row in range(3):
            for s in (-1, 1):
                p = (x + s * 1.95, y) if row % 2 else (x, y + s * 1.95)
                size = (3.84, 7.8, 2.4) if row % 2 else (7.8, 3.84, 2.4)
                brick(v, (*p, RUG + 1.2 + 2.43 * row), size, (blue, yellow, green, red)[(i + row + (s > 0)) % 4], r=0.1)
    # walls with battlements along the outer sides, a tower in the corner
    z = NORTH
    wall(v, (IN + 6.0, HIGH - 0.95), (OUT - 7, HIGH - 0.95), z, 2, 3.6, 1.7, 1.7, [red, red, blue], 7)
    wall(v, (OUT - 0.95, LOW + 8.0), (OUT - 0.95, HIGH - 7), z, 2, 3.6, 1.7, 1.7, [red, yellow, red], 8)
    for i in range(4):
        brick(v, (IN + 7.0 + 3.8 * i, HIGH - 0.95, z + 4.15), (1.9, 1.7, 1.5), yellow, r=0.1)
        stud_top(v, IN + 7.0 + 3.8 * i, HIGH - 0.95, z + 4.9, yellow)
    for i in range(3):
        brick(v, (OUT - 0.95, LOW + 9.0 + 4.2 * i, z + 4.15), (1.7, 1.9, 1.5), blue, r=0.1)
        stud_top(v, OUT - 0.95, LOW + 9.0 + 4.2 * i, z + 4.9, blue)
    x, y, r = OUT - 3.9, HIGH - 3.9, 3.7
    at = T((x, y, z)) @ R(radians(22.5), 4, "Z")
    for i in range(5):
        v.lathe([(r - 0.1, 0), (r, 0.1), (r, 2.0), (r - 0.1, 2.1)], (white, blue)[i % 2], n=8, matrix=at @ T((0, 0, 2.12 * i)))
    top = 2.12 * 5
    v.lathe([(r + 0.5, 0), (r + 0.6, 0.12), (r + 0.6, 0.75), (r + 0.5, 0.85)], yellow, n=8, matrix=at @ T((0, 0, top)))
    v.lathe([(r + 0.35, 0.8), (0.5, 6.6)], red, n=8, matrix=at @ T((0, 0, top)))
    v.lathe([(0.55, 6.5), (0.55, 7.0)], yellow, n=6, matrix=at @ T((0, 0, top)))
    v.tube([(x, y, z + top + 6.8), (x, y, z + top + 11)], 0.14, white, n=6)
    v.prism([(0.1, 10.9), (4.4, 9.9), (0.1, 8.9)], 0.16, yellow, matrix=T((x, y, z + top)))
    for a in (180, 225, 270):  # windows and a door
        q = radians(a)
        for h, size in ((3.2, 1.5), (7.4, 1.5)) if a != 225 else ((1.35, 2.3), (7.4, 1.5)):
            place = side(x + (r * 0.924) * cos(q), y + (r * 0.924) * sin(q), z + h, a)
            sheet(v, L.rounded((size + 0.45, size * 1.3 + 0.45), size * 0.5, 3), place, 0.1, yellow)
            sheet(v, L.rounded((size, size * 1.3), size * 0.45, 3), place, 0.14, black if a == 225 and h < 2 else glow)
    c.box((MID, ROW, NORTH - 4.3), (SIZE, SIZE, 8.6), green)
    c.box((IN + 6 + (SIZE - 13) / 2, HIGH - 0.95, z + 2.4), (SIZE - 13, 1.7, 4.9), red)
    c.box((OUT - 0.95, LOW + 8 + (SIZE - 15) / 2, z + 2.4), (1.7, SIZE - 15, 4.9), red)
    c.lathe([(r, -0.2), (r, top), (0.5, top + 6)], red, n=8, matrix=at)
    static("Castle", v, c)


def book(m, x, y, z, size, high, turn, cover, title, ink, spine=270):
    """A picture book that lies on its back, its spine looks to spine"""
    place = T((x, y, z)) @ R(radians(turn + spine - 270), 4, "Z")
    a, b = size
    for h in (0.3, high - 0.3):
        brick(m, (0, 0, h), (a, b, 0.6), cover, r=0.08, matrix=place)
    brick(m, (0, 0.35, high / 2), (a - 1.0, b - 1.5, high - 1.1), pages, r=0.05, matrix=place, uv=6)
    m.loft([[(q, -b / 2 + 0.9 - 1.15 * sin(radians(t)), high / 2 - (high / 2 - 0.02) * cos(radians(t))) for t in range(0, 181, 30)] for q in (-a / 2, a / 2)], cover, matrix=place, uv=5)
    for s in (-1, 1):
        brick(m, (s * (a / 2 - 2.0), -b / 2 - 0.1, high / 2), (0.5, 0.5, high * 0.8), gold, r=0.1, matrix=place)
    text(m, title, min(high * 0.42, (a - 7.5) / len(title) / 0.76), 0.3, ink, place @ side(0, -b / 2 - 0.25, high / 2, 270))


def puzzle():
    """South west: a foam puzzle on three books"""
    v, c = Mesh(), Mesh()
    n, s = 4, SIZE / 4
    x0, y0 = -OUT, -HIGH
    pick = lambda i, j: foam[(i + 2 * j) % 4]  # noqa: E731
    for i in range(n):
        for j in range(n):
            brick(v, (x0 + s * (i + 0.5), y0 + s * (j + 0.5), -0.5), (s - 0.05, s - 0.05, 1.0), pick(i, j), r=0.07)
            for dx, dy in ((1, 0), (0, 1)):
                if i + dx >= n or j + dy >= n:
                    continue
                way = 1 if (i + j) % 2 else -1  # which of the two has the tab
                own = pick(i, j) if way > 0 else pick(i + dx, j + dy)
                x, y = x0 + s * (i + 0.5 + dx / 2), y0 + s * (j + 0.5 + dy / 2)
                sheet(v, L.circle(0.98, 12), T((x + dx * 0.92 * way, y + dy * 0.92 * way, 0)), 0.02, own)
                sheet(v, [(-0.55, -0.55), (0.55, -0.55), (0.55, 0.55), (-0.55, 0.55)], T((x + dx * 0.05 * way, y + dy * 0.05 * way, 0)), 0.012, own)
    for a, x, y in (("star", 1, 2), ("moon", 2, 0), ("heart", 0, 1), ("flower", 3, 2)):  # pictures in some of the tiles
        at = T((x0 + s * (x + 0.5), y0 + s * (y + 0.5), 0))
        own = white
        if a == "star":
            sheet(v, L.star(1.9, 0.85), at, 0.03, own)
        elif a == "heart":
            sheet(v, heart(3.6), at, 0.03, own)
        elif a == "moon":
            sheet(v, [(1.8 * cos(radians(q)), 1.8 * sin(radians(q))) for q in range(50, 311, 20)] + [(0.75 + 1.35 * cos(radians(q)), 1.35 * sin(radians(q))) for q in range(275, 84, -20)], at, 0.03, own)
        else:
            for q in range(5):
                p = (1.15 * cos(2 * pi * q / 5), 1.15 * sin(2 * pi * q / 5))
                sheet(v, L.circle(0.72, 10, *p), at, 0.03, own)
            sheet(v, L.circle(0.66, 10), at, 0.045, foam[2] if pick(x, y) != foam[2] else foam[0])
    m = (-MID, -ROW)
    book(v, *m, -5.0, (25.6, 25.6), 4.0, 1.5, w_blue, "GOOD NIGHT, LITTLE CAR", w_yellow)
    book(v, m[0] + 0.3, m[1] - 0.2, -9.6, (27.0, 26.0), 4.6, -4, w_red, "THE BIG BOOK OF PUSHING", white)
    book(v, m[0] - 0.5, m[1] + 0.2, RUG, (28.6, 27.0), 4.4, 3, w_green, "ONCE UPON A SEESAW", w_yellow)
    # a spinning top and a marble in the corner
    x, y = -OUT + 3.6, -HIGH + 3.6
    at = T((x, y, 0.0)) @ R(radians(9), 4, "X")
    v.lathe([(0.12, 0), (0.35, 0.5), (0.9, 0.9), (2.5, 2.3)], w_yellow, n=20, matrix=at)
    v.lathe([(2.45, 2.25), (2.65, 2.45), (2.65, 2.95), (2.45, 3.15)], w_red, n=20, matrix=at)
    v.lathe([(2.5, 3.1), (1.2, 3.9), (0.5, 4.2)], w_blue, n=20, matrix=at)
    v.lathe([(0.3, 4.1), (0.22, 5.4), (0.45, 5.6), (0.45, 6.0), (0.2, 6.2)], wood, n=10, matrix=at)
    c.box((-MID, -ROW, -4.5), (SIZE, SIZE, 9), foam[0])
    c.lathe([(0.3, -0.1), (2.6, 2.3), (2.6, 3.1), (0.4, 4.2), (0.4, 6)], w_red, n=10, matrix=at)
    static("Puzzle", v, c)


def reel(m, x, y, z0, z1, r, mat, matrix=None):
    h = z1 - z0
    m.lathe([(r - 0.12, 0), (r, 0.12), (r, 1.0), (r * 0.72, 1.5)], pale, n=18, matrix=T((x, y, z0)))
    m.lathe([(r * 0.72, h - 1.5), (r, h - 1.0), (r, h - 0.12), (r - 0.12, h)], pale, n=18, matrix=T((x, y, z0)))
    count = 6
    profile = []
    for i in range(count):
        q = 1.3 + (h - 2.6) * i / count
        profile += [(r * 0.84, q), (r * 0.9, q + (h - 2.6) / count / 2)]
    m.lathe(profile + [(r * 0.84, h - 1.3)], mat, n=18, matrix=T((x, y, z0)), uv=1.6)


def die(m, x, y, size, turn, mat, dots, z=0.0):
    place = T((x, y, z + size / 2)) @ R(radians(turn), 4, "Z")
    brick(m, (0, 0, 0), (size,) * 3, mat, r=size * 0.1, matrix=place)
    spots = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, 1), (-1, 1), (1, -1)], 5: [(-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)],
             6: [(-1, -1), (1, 1), (-1, 1), (1, -1), (-1, 0), (1, 0)]}
    h = size / 2
    for number, at in ((5, flat(0, 0, h)), (3, side(h, 0, 0, 0)), (6, side(0, -h, 0, 270)), (4, side(-h, 0, 0, 180)), (1, side(0, h, 0, 90))):
        for a, b in spots[number]:
            sheet(m, L.circle(size * 0.09, 8, a * size * 0.26, b * size * 0.26), place @ at, 0.03, dots)


def pawn(m, x, y, mat, z=0.0, s=1.0):
    m.lathe([(1.35, 0), (1.45, 0.2), (1.4, 0.6), (0.95, 1.0), (0.6, 2.2), (0.5, 3.1), (0.85, 3.3), (0.85, 3.5), (0.45, 3.65)], mat, n=16, matrix=T((x, y, z)) @ M.Diagonal((s, s, s, 1)))
    m.ball((x, y, z + 4.35 * s), 0.95 * s, mat, n=14)


def board():
    """South east: a board game on cotton reels. Thin, the tip of the crayon goes below it"""
    v, c = Mesh(), Mesh()
    x, y = MID, -ROW
    brick(v, (x, y, -0.5), (SIZE - 0.04, SIZE - 0.04, 0.86), w_teal, r=0.06)
    for s in (-1, 1):  # frame
        brick(v, (x, y + s * (SIZE / 2 - 0.4), -0.44), (SIZE, 0.8, 0.9), brown, r=0.08)
        brick(v, (x + s * (SIZE / 2 - 0.4), y, -0.44), (0.8, SIZE - 1.6, 0.9), brown, r=0.08)
    # a path that goes round and then to the middle
    n, s = 7, (SIZE - 3.0) / 7
    path = [(i, 0) for i in range(7)] + [(6, j) for j in range(1, 7)] + [(i, 6) for i in range(5, -1, -1)] + [(0, j) for j in range(5, 1, -1)] + [(1, 2), (2, 2)]
    colors = (w_red, w_yellow, w_blue, w_orange, w_green, pale)
    for q, (i, j) in enumerate(path):
        px, py = x + (i - 3) * s, y + (j - 3) * s
        sheet(v, L.rounded((s - 0.3, s - 0.3), 0.3, 1), T((px, py, -0.07)), 0.09, colors[q % 6])
        if q % 5 == 3:
            sheet(v, L.star(0.95, 0.42), T((px, py, 0)), 0.045, white)
        elif q and q % 5 == 1:
            text(v, str(q), 1.1, 0.09, white, flat(px, py, 0))
    text(v, "GO!", 1.15, 0.1, white, flat(x - 3 * s, y - 3 * s, 0))
    sheet(v, L.circle(4.0, 28, x + 0.9 * s, y), T((0, 0, -0.07)), 0.09, w_yellow)
    sheet(v, L.star(3.6, 1.7), T((x + 0.9 * s, y, 0)), 0.045, w_red)
    sheet(v, L.star(2.1, 1.0), T((x + 0.9 * s, y, 0)), 0.07, white)
    for i, (px, py) in enumerate(((IN + 5.4, -HIGH + 4.6), (OUT - 4.6, -HIGH + 4.6), (IN + 7.0, -LOW - 4.4), (OUT - 4.6, -LOW - 4.6))):
        reel(v, px, py, RUG, -0.9, 4.3, (c_red, c_gold, c_teal, c_blue)[i])
    die(v, OUT - 2.9, -HIGH + 6.2, 3.4, 20, w_red, white)
    die(v, OUT - 6.6, -HIGH + 2.7, 3.0, -12, white, black)
    pawn(v, OUT - 1.9, -LOW - 10.5, w_blue)
    pawn(v, OUT - 1.9, -LOW - 7.0, w_green)
    pawn(v, OUT - 1.9, -LOW - 3.5, w_yellow)
    c.box((x, y, -0.45), (SIZE, SIZE, 0.9), w_teal)
    for px, py in ((IN + 5.4, -HIGH + 4.6), (OUT - 4.6, -HIGH + 4.6), (OUT - 4.6, -LOW - 4.6)):
        c.box((px, py, -5), (6, 6, 8.3), wood)
    for px, py, size, turn in ((OUT - 2.9, -HIGH + 6.2, 3.4, 20), (OUT - 6.6, -HIGH + 2.7, 3.0, -12)):
        c.box((0, 0, size / 2), (size,) * 3, white, matrix=T((px, py, 0)) @ R(radians(turn), 4, "Z"))
    for px, py in ((OUT - 1.9, -LOW - 10.5), (OUT - 1.9, -LOW - 7.0), (OUT - 1.9, -LOW - 3.5)):
        c.lathe([(1.4, -0.1), (0.8, 5.2)], white, n=8, matrix=T((px, py, 0)))
    static("Game", v, c)


def drum():
    v, c = Mesh(), Mesh()
    outline = drum_outline()
    grow = lambda d: [(p[0], p[1]) for p in L.inset(outline, -d)]  # noqa: E731
    v.loft([[(*p, z) for p in outline] for z in (RUG, -0.5)], w_red, uv=5)
    for z0, z1 in ((RUG, RUG + 1.6), (-1.75, -0.12)):
        d = 0.0 if z1 > -5 else 0.35
        v.loft([[(*p, z) for p in q] for q, z in ((L.inset(outline, 0.12 - d), z0), (grow(d), z0 + 0.15), (grow(d), z1 - 0.15), (L.inset(outline, 0.12 - d), z1))], w_yellow, uv=5)
    v.loft([[(*p, z) for p in L.inset(outline, 0.02)] for z in (-0.3, -0.03)], gold)
    v.loft([[(*p, z) for p in L.inset(outline, 0.45)] for z in (-0.3, 0.0)], c_cream, uv=4)
    x = DRUM[0]
    L.annulus(v, 6.9, 7.5, -0.1, 0.02, c_blue, n=40, matrix=T((x, 0, 0)))
    for i, a, p in kit.around(12, 8.6, pi / 12):
        if x + p[0] < -EDGE - 1.2:
            sheet(v, L.star(0.7, 0.3, start=degrees(a)), T((x + p[0], p[1], 0)), 0.02, c_red)
    sheet(v, L.star(5.4, 2.5), T((x, 0, 0)), 0.02, c_red)
    sheet(v, L.star(4.0, 1.85), T((x, 0, 0)), 0.035, c_gold)
    n = 20
    for i in range(n):  # cords
        a0, a1 = radians(360 * i / n + 9), radians(360 * (i + 0.5) / n + 9)
        a2 = radians(360 * (i + 1) / n + 9)
        r = DRUM[1] + 0.12
        for a, b, p, q in ((a0, a1, -1.6, RUG + 1.4), (a1, a2, RUG + 1.4, -1.6)):
            if min(cos(a), cos(b)) * r + x > -EDGE - 0.3 or max(cos(a), cos(b)) * r + x > -EDGE - 0.2:
                continue
            v.tube([(x + r * cos(a), r * sin(a), p), (x + r * cos(b), r * sin(b), q)], 0.16, white, n=4)
    c.loft([[(*p, z) for p in drum_outline(20)] for z in (RUG, 0)], w_red)
    static("Drum", v, c)


def hole(m, place, outline, rim, deep=black):
    sheet(m, [(p[0] * 1.16, p[1] * 1.16) for p in outline], place, 0.14, rim)
    sheet(m, outline, place, 0.18, deep)


def sorter():
    """East: the box with holes for shapes"""
    v, c = Mesh(), Mesh()
    x0, x1, w = SORTER
    x, long = (x0 + x1) / 2, x1 - x0
    brick(v, (x, 0, (RUG - 1.2) / 2), (long - 0.5, 2 * w - 0.5, -RUG - 1.2), w_blue, r=0.3)
    brick(v, (x, 0, RUG + 0.6), (long, 2 * w, 1.2), w_yellow, r=0.2)
    brick(v, (x, 0, -0.6), (long, 2 * w, 1.2), w_yellow, r=0.05)
    brick(v, (x, 0, -0.3), (long - 1.4, 2 * w - 1.4, 0.62), pale, r=0.02, uv=6)
    shapes = {"star": L.star(2.7, 1.25), "round": L.circle(2.2, 20), "square": L.rounded((3.9, 3.9), 0.4, 2), "three": [(2.6 * cos(radians(q)), 2.6 * sin(radians(q))) for q in (-30, 90, 210)], "heart": heart(4.9)}
    for name, px, py, mat in (("star", 0, 0, w_red), ("round", -5.4, 5.2, w_green), ("square", 5.4, 5.2, w_orange), ("three", 5.4, -5.4, w_purple), ("heart", -5.4, -5.2, w_teal)):
        big = [(p[0] * 1.14, p[1] * 1.14) for p in shapes[name]]
        sheet(v, big, T((x + px, py, 0)), 0.03, brown)
        sheet(v, shapes[name], T((x + px, py, 0)), 0.05, mat)
    zc = RUG / 2 - 0.1
    for angle, names in ((270, ("heart", "round")), (0, ("three", "star")), (90, ("square", "heart")), (180, ("star", "round"))):
        for s, name in zip((-1, 1), names):
            q = radians(angle)
            half = (long if angle in (0, 180) else 2 * w) / 2 - 0.25
            px, py = half * cos(q) - s * 4.5 * sin(q), half * sin(q) + s * 4.5 * cos(q)
            hole(v, side(x + px, py, zc, angle), [(p[0] * 1.15, p[1] * 1.15) for p in shapes[name]], w_yellow)
    c.box((x, 0, RUG / 2), (long, 2 * w, -RUG), w_blue)
    static("Sorter", v, c)


# ---------------------------------------------------------------- the ways between them

def stick_outline(long, wide, n=4):
    r = wide / 2
    return [(long / 2 - r + r * cos(radians(-90 + 180 * i / n)), r * sin(radians(-90 + 180 * i / n))) for i in range(n + 1)] + [(-long / 2 + r + r * cos(radians(90 + 180 * i / n)), r * sin(radians(90 + 180 * i / n))) for i in range(n + 1)]


RAMP = (9.3, LOW + 0.04)  # y from and to
RAMP_X = {-1: (-33.2, -23.0), 1: (22.4, 32.6)}


def ramps():
    y0, y1 = RAMP
    long = hypot(y1 - y0, NORTH + 0.04)
    tilt = atan2(NORTH + 0.04, y1 - y0)
    for name, s in (("RampSticks", -1), ("RampBricks", 1)):
        v, c = Mesh(), Mesh()
        a, b = RAMP_X[s]
        x, wide = (a + b) / 2, b - a
        place = T((x, (y0 + y1) / 2, (NORTH - 0.04) / 2)) @ R(tilt, 4, "X")
        if s < 0:  # ice lolly sticks
            each = wide / 4
            for i, mat in enumerate((w_red, w_yellow, w_blue, w_green)):
                at = place @ T((-wide / 2 + each * (i + 0.5), 0.15 * (i % 2), 0)) @ R(radians(90), 4, "Z")
                o = stick_outline(long + 0.5, each - 0.08, 6)
                v.loft([[(*p, z) for p in q] for q, z in ((L.inset(o, 0.07), -0.5), (o, -0.43), (o, -0.07), (L.inset(o, 0.07), 0))], mat, matrix=at, uv=6)
                for q in (-2.6, 0, 2.6):
                    sheet(v, [(0.55, 0), (-0.15, 0.75), (-0.6, 0.75), (0.1, 0), (-0.6, -0.75), (-0.15, -0.75)], at @ T((q, 0, 0)), 0.02, white)
            for q in (-3.0, 3.0):
                o = stick_outline(wide + 1.2, 1.7, 6)
                v.loft([[(*p, z) for p in o] for z in (-0.95, -0.48)], pale, matrix=place @ T((0, q, 0)), uv=6)
            for i, (h, turn) in enumerate(((5.2, 8), (5.0, -14), (3.0, 21))):  # what it stands on
                z = RUG + (0, 5.2, 10.2)[i]
                cube(v, (x, 14.6, z + h / 2), h, (WOODS[i + 2], WOODS[i], WOODS[i + 4]), " " + ("CAR", "BIG", "TOP")[i], turn=turn, top=False, sides=(0, 180, 270))
        else:
            brick(v, (0, 0, -0.6), (wide - 1.2, long, 1.2), stud_grey, r=0.05, matrix=place, uv=8.8)
            for q in (-1, 1):
                for i in range(4):
                    brick(v, (q * (wide / 2 - 0.35), -long / 2 + long * (i + 0.5) / 4, -0.5), (0.7, long / 4 - 0.05, 1.04), red if i % 2 else white, r=0.05, matrix=place)
                wall(v, (x + q * 3.2, 11.2), (x + q * 3.2, 18.4), RUG, 5, 3.6, 2.45, 1.8, [red, blue, yellow, green], 20 + q)
        ends = ((y0, -0.03), (y1, NORTH + 0.005))
        c.loft([[(q, y, z + d) for q, d in ((a, -1.0), (b, -1.0), (b, 0), (a, 0))] for y, z in ends], wood)
        static(name, v, c)


def bellows_bridge():
    """From the drum to the puzzle, with a hole for the bellows: next to them is only a narrow way"""
    v, c = Mesh(), Mesh()
    x0, x1 = -37.6, -24.6
    hole_x, y0, y1 = BELLOWS[0] + BELLOWS[2] + GAP, BELLOWS[1] - WIDE - 0.3, BELLOWS[1] + WIDE + 0.3
    top = 0.006

    def arc(a, b, n=6):  # the edge of the drum
        return [(a + (b - a) * i / n, -drum_edge(a + (b - a) * i / n) + 0.02) for i in range(n + 1)]

    def piece(outline, mat, high=top, deep=1.1):
        inner = L.inset(outline, 0.08)
        v.loft([[(*p, z) for p in outline] for z in (-deep, high - 0.08)], mat, uv=5)
        v.loft([[(*p, z) for p in q] for q, z in ((outline, high - 0.09), (inner, high))], mat, uv=5)
    lane = [(hole_x + 1.0, -LOW - 0.02), (x1 - 0.7, -LOW - 0.02)] + arc(x1 - 0.7, hole_x + 1.0)
    piece(lane, wood)
    piece([(x1 - 0.68, -LOW - 0.02), (x1, -LOW - 0.02), (x1, -drum_edge(x1)), (x1 - 0.68, -drum_edge(x1 - 0.68))], w_yellow)
    stripes = 9
    for i in range(stripes):  # the edge along the bellows
        a, b = y0 + (y1 - y0) * i / stripes, y0 + (y1 - y0) * (i + 1) / stripes
        brick(v, (hole_x + 0.5, (a + b) / 2, -0.5 + top / 2), (0.98, b - a - 0.02, 1.0 + top), w_red if i % 2 else white, r=0.05)
    piece([(x0, y1 + 0.02), (hole_x + 0.98, y1 + 0.02)] + arc(hole_x + 0.98, x0), w_green)
    piece([(x0, -LOW - 0.02), (hole_x + 0.98, -LOW - 0.02), (hole_x + 0.98, y0 - 0.02), (x0, y0 - 0.02)], w_blue)
    for i in range(3):  # arrows along the narrow way
        y = -11.5 - 2.6 * i
        sheet(v, [(0.9, 0), (0, 0.95), (-0.55, 0.95), (0.3, 0), (-0.55, -0.95), (0, -0.95)], flat((hole_x + x1 + 0.3) / 2, y, top, 90), 0.025, w_red)
    v.tube([(BELLOWS[0], y0 - 0.5, -0.25), (BELLOWS[0], y1 + 0.5, -0.25)], 0.2, gold, n=8)
    # a tower of cotton reels carries it
    reel(v, -31.0, (y0 - LOW) / 2 + 0.2, RUG + 0.0, -1.05, 1.5, c_teal)
    for x in (x1 - 2.2,):
        cube(v, (x, -14.6, RUG + 3.0), 6.0, (w_red, w_teal, w_orange), " 8", turn=11, top=False, sides=(0, 270, 90), body=pale)
        cube(v, (x + 0.2, -14.4, RUG + 6.0 + 2.2), 4.4, (w_green, w_blue, w_yellow), " 42", turn=-16, top=False, sides=(0, 270, 90), body=pale)
        cube(v, (x, -14.6, RUG + 10.4 + 1.25), 2.5, (w_blue, w_purple, w_red), " 7", turn=9, top=False, sides=(0, 270, 90), body=pale)
    c.box(((hole_x + x1) / 2, -LOW / 2 - 4, top - 0.53), (x1 - hole_x, LOW - 8 + 0.0, 1.06), wood)
    c.box(((x0 + hole_x) / 2, (y1 - 5) / 2, top - 0.53), (hole_x - x0, -5 - y1, 1.06), wood)
    c.box(((x0 + hole_x) / 2, (y0 - LOW) / 2, top - 0.53), (hole_x - x0, y0 + LOW, 1.06), wood)
    static("BellowsBridge", v, c)


GLOVE_X = (22.4, 34.5)


def glove_bridge():
    """Two dominoes from the shape box to the board game"""
    v, c = Mesh(), Mesh()
    a, b = GLOVE_X
    y0, y1 = -LOW, -SORTER[2]
    half = (b - a) / 2
    dots = {2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, 1), (-1, 1), (1, -1)], 5: [(-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)], 6: [(-1, -1), (1, 1), (-1, 1), (1, -1), (-1, 0), (1, 0)]}
    for i, (low, high) in enumerate(((5, 2), (3, 6))):
        x, wide = a + half * (i + 0.5), half - 0.1
        L.rbox(v, (x, (y0 + y1) / 2, -0.6), (wide, y1 - y0 - 0.04, 1.2), black, r=0.12)
        brick(v, (x, (y0 + y1) / 2, 0), (wide - 0.8, 0.16, 0.06), white, r=0.01)
        for s, number in ((-1, low), (1, high)):
            for p, q in dots[number]:
                sheet(v, L.circle(0.46, 12, x + p * 1.55, (y0 + y1) / 2 + s * 2.62 + q * 1.45), M(), 0.025, white)
    for i in range(7):  # where the glove throws cars off
        brick(v, (a - 0.12, y0 + (y1 - y0) * (i + 0.5) / 7, -0.5), (0.5, (y1 - y0) / 7 - 0.03, 1.08), w_red if i % 2 else white, r=0.06)
    for i, z in enumerate((RUG, RUG + 4.3, RUG + 8.6)):  # dominoes on their side below them
        L.rbox(v, (a + half, -14.75, z + 2.1), (9.0 - 1.2 * i, 2.2 + 0.2 * i, 4.15), (white, black, white)[i], r=0.15, matrix=M())
        for s in (-1, 1):
            for p, q in dots[(4, 5, 3)[i]]:
                sheet(v, L.circle(0.4, 10, s * (2.1 - 0.3 * i) + p * 1.0, q * 1.1), side(a + half, -14.75 - 1.1 - 0.1 * i, z + 2.1, 270), 0.03, (black, white, black)[i])
    c.box(((a + b) / 2 - 0.18, (y0 + y1) / 2, -0.6), (b - a + 0.36, y1 - y0, 1.2), black)
    static("GloveBridge", v, c)


def jack_box():
    """Its front is at x = 36, the glove comes out of the hole"""
    v, c = Mesh(), Mesh()
    x0, x1, y, w = 36.0, 48.0, GLOVE[1], 5.8
    z0, z1, r = -2.0, 9.6, 2.75
    x, deep = (x0 + x1) / 2, x1 - x0
    cube(v, (x + 0.2, y, (RUG + z0) / 2), z0 - RUG, (w_green, w_purple, w_orange), " JOB", turn=0, top=False, sides=(0, 270, 90, 180))
    # the front with a round hole: four pieces around a ring
    outline = [(-w, z0), (w, z0), (w, z1), (-w, z1)]
    n = 24
    hole_ = [(r * cos(2 * pi * i / n), GLOVE[2] + r * sin(2 * pi * i / n)) for i in range(n)]
    square = []
    for i in range(n):
        q = 2 * pi * i / n
        cx, cz = cos(q), sin(q)
        f = w / abs(cx) if abs(cx) > 1e-6 else 1e9
        g = ((z1 - GLOVE[2]) if cz > 0 else (GLOVE[2] - z0)) / abs(cz) if abs(cz) > 1e-6 else 1e9
        d = min(f, g)
        square.append((cx * d, GLOVE[2] + cz * d))
    for corner in outline:  # the points next to the corners go into them
        i = min(range(n), key=lambda j: hypot(square[j][0] - corner[0], square[j][1] - corner[1]))
        square[i] = corner
    verts = [(xx, y + p[0], p[1]) for xx in (x0, x0 + 0.7) for ring_ in (hole_, square) for p in ring_]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, n + i, n + j, j), (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i), (i, j, 2 * n + j, 2 * n + i), (n + i, 3 * n + i, 3 * n + j, n + j)]
    v.add(verts, faces, w_blue, uv=5)
    ring(v, r + 0.1, 0.3, gold, n=24, sides=6, matrix=T((x0 - 0.02, y, GLOVE[2])) @ LIE)
    brick(v, ((x0 + 0.65 + x1) / 2, y - w + 0.35, (z0 + z1) / 2), (deep - 0.7, 0.7, z1 - z0), w_red, r=0.05)
    brick(v, ((x0 + 0.65 + x1) / 2, y + w - 0.35, (z0 + z1) / 2), (deep - 0.7, 0.7, z1 - z0), w_red, r=0.05)
    brick(v, (x1 - 0.35, y, (z0 + z1) / 2), (0.7, 2 * w - 1.4, z1 - z0), w_blue, r=0.05)
    brick(v, (x, y, z1 - 0.3), (deep - 0.4, 2 * w - 0.4, 0.6), black, r=0.05)
    brick(v, (x, y, z0 + 0.3), (deep - 0.4, 2 * w - 0.4, 0.6), black, r=0.05)
    for a in (-1, 1):  # golden edges
        for q in (x0, x1):
            brick(v, (q, y + a * w, (z0 + z1) / 2), (0.7, 0.7, z1 - z0 + 0.3), w_yellow, r=0.12)
        for q in (z0, z1):
            brick(v, (x, y + a * w, q), (deep, 0.7, 0.7), w_yellow, r=0.12)
            brick(v, (x0 if a < 0 else x1, y, q), (0.7, 2 * w, 0.7), w_yellow, r=0.12)
    for a, mats in ((270, w_yellow), (90, w_yellow)):
        q = -1 if a == 270 else 1
        sheet(v, L.star(3.6, 1.7), side(x, y + q * w, (z0 + z1) / 2, a), 0.12, mats)
        sheet(v, L.star(2.2, 1.05), side(x, y + q * w, (z0 + z1) / 2, a), 0.2, white)
    for i in (-1, 1):
        for h in (-0.6, z1 - 1.7):
            sheet(v, L.star(0.9, 0.42), side(x0, y + i * 4.2, h + 0.3, 180), 0.1, w_yellow)
    v.tube([(x1 - 5, y - w, 2.0), (x1 - 5, y - w - 1.1, 2.0), (x1 - 5, y - w - 1.1, 4.4), (x1 - 5, y - w - 2.2, 4.4)], 0.24, gold, n=6)  # crank
    v.ball((x1 - 5, y - w - 2.6, 4.4), 0.62, w_red, n=10)
    sheet(v, L.star(3.6, 1.7), side(x1, y, (z0 + z1) / 2, 0), 0.12, w_yellow)
    # the open lid, and Jack on his spring
    lid = T((x1 + 0.1, y, z1 + 0.35)) @ R(radians(-24), 4, "Y")
    brick(v, (0, 0, 5.4), (0.7, 2 * w, 10.8), w_red, r=0.12, matrix=lid)
    sheet(v, L.star(3.4, 1.6), lid @ side(-0.35, 0, 5.4, 180), 0.1, w_yellow)
    cx, cz = x - 0.6, z1
    coil(v, 1.9, cz - 0.2, cz + 4.6, 4, 0.22, steel, T((cx, y, 0)), n=14)
    v.lathe([(2.0, 4.2), (2.7, 4.8), (2.5, 6.4), (1.3, 8.1)], w_green, n=18, matrix=T((cx, y, cz)))
    for i in range(10):  # collar
        a = 2 * pi * i / 10
        v.lathe([(0.62, 0), (0.05, 2.1)], (w_yellow, w_red)[i % 2], n=6, matrix=T((cx + 1.0 * cos(a), y + 1.0 * sin(a), cz + 7.9)) @ R(a, 4, "Z") @ R(radians(112), 4, "Y") @ M.Diagonal((0.5, 1, 1, 1)))
    head = T((cx, y, cz + 10.3))
    v.ball((0, 0, 0), 2.5, c_cream, n=20, matrix=head)
    v.ball((-2.55, 0, -0.15), 0.62, red, n=12, matrix=head)
    for s in (-1, 1):
        v.ball((-2.12, s * 0.95, 0.75), 0.46, white, n=10, scale=(0.5, 0.8, 1.2), matrix=head)
        v.ball((-2.34, s * 0.92, 0.72), 0.24, black, n=8, scale=(0.5, 1, 1.2), matrix=head)
        v.ball((-1.95, s * 1.5, -0.55), 0.48, c_red, n=8, scale=(0.4, 1, 0.9), matrix=head)
        v.tube([(cx + 0.2, y + s * 2.0, cz + 6.6), (cx - 0.6, y + s * 3.8, cz + 6.2), (cx - 1.4, y + s * 4.9, cz + 7.8)], [0.75, 0.62, 0.5], (w_red, w_yellow)[s > 0], n=8)
        v.ball((cx - 1.6, y + s * 5.2, cz + 8.5), 0.85, white, n=10)
        # the two horns of his cap
        horn = [(0, s * 0.9, 1.6), (0.1, s * 2.2, 3.1), (0.1, s * 3.7, 3.0), (0, s * 4.5, 1.7)]
        v.tube(horn, [1.75, 1.35, 0.75, 0.3], w_red if s < 0 else w_blue, n=12, matrix=head)
        v.ball(horn[-1], 0.55, gold, n=10, matrix=head)
    v.tube([(-2.3, -1.1, -0.7), (-2.32, -0.5, -1.15), (-2.35, 0, -1.28), (-2.32, 0.5, -1.15), (-2.3, 1.1, -0.7)], 0.14, red, n=6, matrix=head)
    v.lathe([(2.55, 0.95), (2.62, 1.2), (2.4, 1.75)], w_yellow, n=20, matrix=head)
    c.box((x, y, (RUG + z0) / 2), (10, 10, z0 - RUG), wood)
    for py, pz, sy, sz in ((0, (GLOVE[2] + r + z1) / 2, 2 * w, z1 - GLOVE[2] - r), (0, (z0 + GLOVE[2] - r) / 2, 2 * w, GLOVE[2] - r - z0), (-(r + w) / 2, GLOVE[2], w - r, 2 * r), ((r + w) / 2, GLOVE[2], w - r, 2 * r)):
        c.box((x0 + 0.35, y + py, pz), (0.7, sy, sz), w_blue)
    for s in (-1, 1):
        c.box((x, y + s * (w - 0.35), (z0 + z1) / 2), (deep, 0.7, z1 - z0), w_red)
    c.box((x1 - 0.2, y, (z0 + z1) / 2), (0.4, 2 * w, z1 - z0), w_red)
    c.box((x, y, z1 - 0.2), (deep, 2 * w, 0.4), w_red)
    c.lathe([(2.2, z1), (2.7, z1 + 5), (2.6, z1 + 12.5), (0.8, z1 + 14)], w_green, n=8, matrix=T((cx, y, 0)))
    static("JackBox", v, c)


def cradles():
    """What the ruler and the xylophone balance on. Not solid: a car that gets down there is out"""
    v = Mesh()
    for s in (-1, 1):
        y = s * 7.5
        brick(v, (0, y, -4.72), (6.2, 2.4, 0.9), w_teal)
        for q in (-1, 1):  # two wedges keep the pencil from rolling away
            v.prism([(q * 3.1, -4.3), (q * 1.7, -4.3), (q * 2.35, -2.9), (q * 3.1, -2.5)][::q], 2.4, w_red, matrix=T((0, y, 0)))
        for i, (w, h) in enumerate(((5.4, 4.6), (4.6, 4.2))):
            z = RUG + (0, 4.6)[i]
            cube(v, (0, y, z + h / 2), h, (WOODS[i * 2 + (s > 0)], WOODS[i + 3], WOODS[i + 5]), " UPS" if s < 0 else " DOW", turn=(7, -10)[i] * s, top=False, sides=(0, 180, 270 if s < 0 else 90))
    # xylophone: a block with a round hollow
    zc = NORTH - 0.4
    hollow = [(3.15 * cos(radians(q)), zc + 3.15 * sin(radians(q))) for q in range(200, 341, 20)]
    v.prism([(-4.4, -4.5), (4.4, -4.5), (4.4, zc - 1.2)] + hollow[::-1] + [(-4.4, zc - 1.2)], 5.4, w_yellow, matrix=T((0, ROW, 0)) @ R(radians(90), 4, "Z"), uv=5)
    cube(v, (0, ROW, RUG + 4.74), 9.5, (w_blue, w_green, w_orange, w_red), " DORE", turn=5, top=False)
    static("Cradles", v)


# ---------------------------------------------------------------- around them

def room():
    """The floor boards and the round rug everything stands on"""
    v = Mesh()
    v.lathe([(60, RUG - 9), (88, RUG - 3.2), (89, RUG - 2.6), (89, RUG - 0.6), (88.6, RUG - 0.4)], [brown, brown, w_yellow, w_yellow, brown, floor], n=72, uv=9)
    bands = [(74.0, c_red), (71.0, c_cream), (69.5, c_blue), (60.0, c_gold), (58.8, c_teal), (47.0, c_cream), (45.8, c_red), (32.0, c_gold), (30.6, c_blue), (14.0, c_cream), (12.8, c_red)]
    profile = [(0.05, RUG - 0.5), (74.3, RUG - 0.5)] + [(r, RUG) for r, _ in bands] + [(0.05, RUG)]
    L.revolve(v, profile, [c_red, c_red] + [m for _, m in bands] + [c_red], n=72, uv=5)
    for i, a, p in kit.around(18, 64.7, 0.1):
        sheet(v, L.star(3.0, 1.35, start=degrees(a)), T((p[0], p[1], RUG)), 0.06, c_cream)
    for i, a, p in kit.around(16, 52.8, 0.0):
        sheet(v, L.circle(2.0, 12), T((p[0], p[1], RUG)), 0.06, c_gold)
        sheet(v, L.circle(1.1, 10), T((p[0], p[1], RUG)), 0.1, c_red)
    for i, a, p in kit.around(80, 75.4):  # fringe
        v.box((0, 0, 0), (2.6, 1.0, 0.24), c_cream, matrix=T((p[0], p[1], RUG - 0.26)) @ R(a, 4, "Z"))
    static("Room", v)


def teddy():
    """Sits behind the xylophone and plays it. The middle of its seat is the origin, it looks to -y"""
    v, c = Mesh(), Mesh()

    def soft(center, size, mat, n=20, matrix=None):
        v.ball(center, 1, mat, n=n, scale=size, matrix=matrix)
    soft((0, 0, 11.5), (11.2, 9.6, 12.2), fur, 22)
    soft((0, -3.4, 10.6), (8.2, 7.6, 9.4), fur_light, 24)
    soft((0, -1.0, 28.6), (9.6, 8.6, 8.6), fur, 24)
    soft((0, -7.8, 26.2), (4.6, 3.9, 3.6), fur_light, 16)
    soft((0, -11.3, 27.5), (1.5, 1.1, 1.05), black, 12)
    v.tube([(0, -11.5, 26.7), (0, -11.75, 25.4)], 0.16, black, n=5)
    for s in (-1, 1):
        v.tube([(0, -11.75, 25.45), (s * 0.6, -11.6, 24.7), (s * 1.5, -11.35, 24.55), (s * 2.5, -10.8, 25.4)], 0.16, black, n=5)
        soft((s * 3.7, -8.35, 30.4), (1.05, 0.8, 1.15), black, 12)
        soft((s * 3.45, -9.05, 30.85), (0.3, 0.2, 0.3), white, 6)
        v.tube([(s * 2.6, -8.3, 33.4), (s * 3.7, -8.05, 33.7), (s * 4.9, -7.75, 32.7)], 0.25, brown, n=5)
        soft((s * 7.6, 0.3, 35.6), (3.6, 1.9, 3.6), fur, 16)  # ears
        soft((s * 7.5, -1.0, 35.5), (2.3, 1.2, 2.3), fur_light, 12)
        # legs forwards, with the soles of the feet
        v.tube([(s * 5.5, 0.5, 4.8), (s * 7.2, -8, 4.5), (s * 8.0, -15.5, 4.3)], [4.9, 4.5, 4.0], fur, n=14)
        foot = T((s * 8.2, -17.2, 5.1)) @ R(radians(-8 * s), 4, "Z")
        soft((0, 0, 0), (4.5, 2.6, 5.2), fur, 14, foot)
        soft((0, -1.75, -0.6), (3.0, 1.2, 3.3), c_cream, 12, foot)
        for q in (-1, 0, 1):
            soft((q * 1.9, -1.95, 3.0 - abs(q) * 0.7), (0.8, 0.6, 0.8), c_cream, 8, foot)
        # arms and the sticks
        hand = Vector((s * 7.6, -15.5, 21.5))
        v.tube([(s * 9.2, -0.5, 19.0), (s * 13.0, -6.0, 18.2), (s * 10.5, -12.5, 20.6), hand], [3.6, 3.3, 3.0, 2.6], fur, n=14)
        soft(hand + Vector((0, -0.6, 0)), (3.0, 3.0, 3.0), fur, 14)
        tip = Vector((s * 5.4, -32.0, 25.0 + (0 if s < 0 else 3.4)))
        v.tube([hand + (hand - tip) * 0.16, tip], 0.42, pale, n=8)
        v.ball(tip, 1.7, w_red if s < 0 else w_blue, n=14)
        v.lathe([(1.74, -0.3), (1.8, 0), (1.74, 0.3)], white, n=14, matrix=T(tip) @ (hand - tip).to_track_quat("Z", "Y").to_matrix().to_4x4())
    # bow, stitches, a patch
    for s in (-1, 1):
        v.loft([[(s * q, -8.3 - 0.3 * q * 0.5 + d, 20.6 + h * e) for d, h in ((-0.5, -1), (0.6, -1), (0.6, 1), (-0.5, 1))] for q, e in ((0.6, 0.7), (2.6, 1.9), (5.0, 2.6))], c_red, uv=3)
    soft((0, -9.0, 20.6), (1.25, 0.9, 1.3), c_gold, 10)
    for i in range(7):
        z = 5.5 + 1.7 * i
        y = -3.2 - 7.6 * sqrt(max(0, 1 - ((z - 10.6) / 9.4) ** 2)) - 0.25
        v.tube([(-0.55, y, z + 0.2), (0.55, y, z - 0.2)], 0.14, brown, n=4)
    c.lathe([(10, 0), (11, 8), (8, 20), (9, 26), (8, 35), (3, 38)], fur, n=10)
    for s in (-1, 1):
        c.loft([[(s * 8.0 + a * 3.9, y, z) for a, z in ((-1, 0), (1, 0), (1, 9.5), (-1, 9.5))] for y in (-19.5, -4)], fur)
    static("Teddy", v, c, sharp=60)


def ring_tower():
    v, c = Mesh(), Mesh()
    v.lathe([(10.6, 0), (11, 0.4), (11, 2.2), (10.2, 3.0)], w_blue, n=28)
    v.lathe([(2.2, 2.9), (1.8, 32)], pale, n=12)
    z = 3.0
    for i, mat in enumerate((w_red, w_orange, w_yellow, w_green, w_teal, w_purple)):
        thick, r = 2.5 - 0.14 * i, 8.4 - 0.95 * i
        lean = R(radians((0, 1.5, -2, 2.5, -2, 5)[i]), 4, "X")
        ring(v, r - thick * 0.4, thick, mat, n=24, sides=8, matrix=T((0.15 * (i % 2), 0, z + thick * 0.95)) @ lean)
        z += thick * 1.9
    v.ball((0, 0, z + 2.0), 2.9, w_red, n=18)
    v.lathe([(0.9, z + 4.6), (0.5, z + 5.4)], w_yellow, n=10)
    c.lathe([(11, 0), (11, 3), (9.6, 8), (5.8, z), (2.4, z + 5)], w_red, n=12)
    static("RingTower", v, c)


def lamp():
    """The bedside lamp, where the evening light comes from"""
    v, c = Mesh(), Mesh()
    v.lathe([(9, 0), (9.6, 0.5), (9.6, 1.6), (8, 2.6), (3, 3.6), (1.6, 5.2)], w_teal, n=28)
    for i, (r, mat) in enumerate(((4.2, w_yellow), (3.6, w_red), (3.0, w_blue), (2.4, w_yellow))):
        v.ball((0, 0, 8.2 + sum((4.2, 3.6, 3.0, 2.4)[q] * 1.75 for q in range(i)) + 0), r, mat, n=18)
    v.tube([(0, 0, 26), (0, 0, 34)], 0.7, gold, n=8)
    v.lathe([(13.5, 27.4), (13.7, 27.2), (8.6, 42.0), (8.3, 42.0)], [shade_, shade_, glow, glow, glow], n=32, uv=5)
    for z, r in ((27.3, 13.75), (42.0, 8.6)):
        ring(v, r, 0.38, c_red, n=32, sides=6, matrix=T((0, 0, z)))
    for i, a, p in kit.around(8, 1.0):  # stars cut out of the shade
        r = 11.35
        sheet(v, L.star(2.0, 0.9), T((r * cos(a), r * sin(a), 34.5)) @ R(a + pi / 2, 4, "Z") @ R(radians(90 - 19), 4, "X"), 0.12, glow, low=-0.4)
    for i, a, p in kit.around(24, 13.7):  # tassels
        v.lathe([(0.22, -1.7), (0.34, -1.4), (0.12, 0)], c_gold, n=5, matrix=T((p[0], p[1], 27.1)))
    c.lathe([(9.6, 0), (9.6, 2), (4.2, 6), (3, 26), (13.6, 27.2), (8.5, 42)], w_teal, n=10)
    static("Lamp", v, c)


def pencil_cup():
    v, c = Mesh(), Mesh()
    v.lathe([(7.6, 0), (8, 0.4), (8, 3.0)], w_yellow, n=28, uv=5)
    v.lathe([(7.9, 2.9), (7.9, 14.2)], w_teal, n=28, uv=5)
    v.lathe([(8, 14.1), (8, 17.4), (8.3, 17.7), (8.2, 18.1), (7.3, 18.1), (7.3, 16.5)], [w_yellow, w_yellow, w_yellow, w_yellow, w_yellow, black, black], n=28, uv=5)
    for i, a, p in kit.around(7, 7.85, 0.3):
        sheet(v, L.star(2.2, 1.0) if i % 2 else heart(4.0), side(p[0], p[1], 8.6, degrees(a)), 0.16, w_yellow if i % 2 else w_red, low=-0.8)
    for i, (x, y, lean, turn, mat, long) in enumerate(((-3.2, 2.4, 12, 200, w_red, 32), (2.8, 3.0, 9, 60, w_green, 36), (3.6, -2.6, 14, -50, w_yellow, 29), (-2.4, -3.4, 13, 235, w_blue, 33), (0, 0.2, 4, 100, w_purple, 38))):
        place = T((x, y, 1)) @ R(radians(turn), 4, "Z") @ R(radians(lean), 4, "Y")
        pencil(v, place, 1.7, long, 5.0, mat, lead=mat)
    for i, (x, y, lean, turn, mat) in enumerate(((5.0, 0.6, 16, 10, w_orange), (-5.0, -0.4, 16, 185, w_teal))):
        place = T((x, y, 1)) @ R(radians(turn), 4, "Z") @ R(radians(lean), 4, "Y")
        v.lathe([(1.7, 0), (1.7, 24), (1.2, 24.4), (0.5, 27.4)], mat, n=14, matrix=place, uv=5)
        v.lathe([(1.76, 4), (1.76, 21)], c_cream, n=14, matrix=place, uv=5)
        for z in (19.4, 20.2):
            v.lathe([(1.82, z), (1.82, z + 0.4)], black, n=14, matrix=place)
    c.lathe([(8.2, 0), (8.2, 18), (9, 36)], w_teal, n=10)
    static("PencilCup", v, c)


def toy_box():
    """Open, with toys that look over its edge. Its long side looks to -x"""
    v, c = Mesh(), Mesh()
    a, b, h = 8.0, 13.0, 13.0
    for s in (-1, 1):
        for i in range(3):  # planks
            z = 1.0 + h / 3 * (i + 0.5)
            brick(v, (s * a, 0, z), (1.1, 2 * b, h / 3 - 0.12), pale, r=0.15, uv=6)
            brick(v, (0, s * b, z), (2 * a - 1.0, 1.1, h / 3 - 0.12), pale, r=0.15, uv=6)
        for q in (-1, 1):
            brick(v, (s * a, q * b, h / 2 + 0.4), (2.0, 2.0, h + 1.4), w_red, r=0.2, uv=6)
            v.ball((s * a, q * b, h + 1.6), 1.0, w_yellow, n=10)
    brick(v, (0, 0, h - 3.2), (2 * a - 1, 2 * b - 1, 0.6), brown, r=0.1)
    text(v, "TOYS", 6.2, 0.5, w_blue, side(-a - 0.5, 0, h / 2 + 1.0, 180))
    for i, (y, mat) in enumerate(((-10.2, w_yellow), (10.2, w_red))):
        sheet(v, L.star(2.0, 0.9), side(-a - 0.55, y, h / 2 + 1, 180), 0.12, mat)
    sheet(v, L.star(4.2, 1.9), side(0, -b - 0.55, h / 2 + 1, 270), 0.12, w_orange)
    lid = T((a + 0.6, 0, h + 0.8)) @ R(radians(20), 4, "Y")
    brick(v, (0, 0, 7.6), (0.9, 2 * b + 1, 15), w_teal, r=0.2, matrix=lid, uv=6)
    sheet(v, L.circle(4.8, 24), lid @ side(-0.45, 0, 7.6, 180), 0.12, w_yellow)
    sheet(v, L.star(4.2, 1.9), lid @ side(-0.45, 0, 7.6, 180), 0.2, w_red)
    sheet(v, L.star(5.2, 2.4), lid @ side(0.45, 0, 7.6, 0), 0.12, w_yellow)
    # a beach ball
    n, q = 24, Vector((-1.6, -6.6, h + 1.4))
    r = 4.6
    for i in range(6):
        verts, faces = [(0, 0, -r)], []
        rows = 8
        arcs = [2 * pi * (i + j / 3) / 6 for j in range(4)]
        for m_ in range(1, rows):
            t = -pi / 2 + pi * m_ / rows
            verts += [(r * cos(t) * cos(p), r * cos(t) * sin(p), r * sin(t)) for p in arcs]
        verts += [(0, 0, r), (0, 0, 0)]
        end, mid = len(verts) - 2, len(verts) - 1
        faces += [(0, 1 + j + 1, 1 + j) for j in range(3)]
        for m_ in range(rows - 2):
            faces += [(1 + 4 * m_ + j, 1 + 4 * m_ + j + 1, 5 + 4 * m_ + j + 1, 5 + 4 * m_ + j) for j in range(3)]
        faces += [(end - 4 + j, end - 3 + j, end) for j in range(3)]
        for j in (0, 3):
            line = [0] + [1 + 4 * m_ + j for m_ in range(rows - 1)] + [end]
            faces += [((p, o, mid) if j == 0 else (o, p, mid)) for p, o in zip(line, line[1:])]
        v.add(verts, faces, (red, white, blue, white, yellow, white)[i], matrix=T(q) @ R(0.6, 4, "X") @ R(0.4, 4, "Y"))
    # a rocket
    rocket = T((0.8, 6.2, h - 3)) @ R(radians(-13), 4, "X") @ R(radians(-8), 4, "Y")
    v.lathe([(1.8, 0), (3.3, 3), (3.7, 8), (3.3, 13), (2.6, 15.5)], white, n=20, matrix=rocket)
    v.lathe([(2.65, 15.4), (1.6, 18.4), (0.2, 21)], red, n=20, matrix=rocket)
    v.lathe([(3.74, 6.4), (3.78, 7.2), (3.72, 8)], w_blue, n=20, matrix=rocket)
    for ang in (180, 270):
        ring(v, 1.35, 0.35, gold, n=14, sides=6, matrix=rocket @ side(3.5 * cos(radians(ang)), 3.5 * sin(radians(ang)), 11, ang))
        sheet(v, L.circle(1.3, 12), rocket @ side(3.4 * cos(radians(ang)), 3.4 * sin(radians(ang)), 11, ang), 0.2, glow)
    for i in range(3):
        v.prism([(2.9, 1.0), (6.4, -1.5), (6.2, 3.4), (3.3, 7)], 0.6, red, matrix=rocket @ R(radians(120 * i + 45), 4, "Z"))
    cube(v, (-4.6, 0.6, h + 0.2), 4.6, (w_green, w_red, w_blue), "RSUMO", turn=24)
    c.box((0, 0, h / 2 + 0.4), (2 * a + 1, 2 * b + 1, h + 0.8), wood)
    static("ToyBox", v, c)


TRACK = 65.5


def track():
    v = Mesh()
    a0, a1 = 206, 326
    for r0, r1, z, mat in ((-3.2, 3.2, 0.7, pale), (-2.15, -1.55, 0.74, brown), (1.55, 2.15, 0.74, brown)):
        o = L.sector(TRACK + r0, TRACK + r1, a0, a1, 4)
        v.loft([[(*p, z_) for p in o] for z_ in (RUG - 0.1, RUG + z)], mat, uv=6)
    for i in range(1, 9):  # where the pieces meet
        a = radians(a0 + (a1 - a0) * i / 9)
        brick(v, (TRACK * cos(a), TRACK * sin(a), RUG + 0.38), (0.16, 0.16, 0.74), brown, r=0.02)
        sheet(v, [(-3.17, -0.07), (3.17, -0.07), (3.17, 0.07), (-3.17, 0.07)], flat(TRACK * cos(a), TRACK * sin(a), RUG + 0.7, degrees(a)), 0.05, brown)
    static("Track", v)


def wheels(m, long, r=1.15):
    for x in long:
        for s in (-1, 1):
            m.lathe([(r - 0.1, -0.3), (r, -0.2), (r, 0.2), (r - 0.1, 0.3)], w_red, n=14, matrix=T((x, s * 1.9, r)) @ R(radians(90), 4, "X"))
            m.lathe([(0.35, -0.42), (0.35, 0.42)], w_yellow, n=8, matrix=T((x, s * 1.95, r)) @ R(radians(90), 4, "X"))


def train():
    v = Mesh()  # drives to +x
    brick(v, (0, 0, 1.75), (9.6, 3.2, 0.9), w_red, r=0.12)
    v.lathe([(1.75, -0.4), (1.85, -0.2), (1.85, 4.4), (1.6, 4.7)], w_green, n=20, matrix=T((0, 0, 3.9)) @ LIE, uv=5)
    for x in (0.4, 2.2, 3.9):
        v.lathe([(1.9, -0.16), (1.94, 0), (1.9, 0.16)], w_yellow, n=20, matrix=T((x, 0, 3.9)) @ LIE)
    v.lathe([(1.1, 0), (1.1, 0.35), (0.6, 0.6)], w_yellow, n=14, matrix=T((4.6, 0, 3.9)) @ LIE)
    v.lathe([(0.65, 5.2), (0.55, 6.6), (1.1, 7.5), (1.1, 7.9), (0.8, 7.9)], w_blue, n=14, matrix=T((3.0, 0, 0)))
    v.ball((1.0, 0, 5.75), 0.75, gold, n=12)
    brick(v, (-2.6, 0, 4.2), (3.9, 3.4, 4.2), w_blue, r=0.15)
    v.loft([[(-5.0, q * cos(radians(t)), 6.2 + 0.9 * sin(radians(t))) for t in range(0, 181, 30)] for q in (2.2,)] + [[(-0.3, q * cos(radians(t)), 6.2 + 0.9 * sin(radians(t))) for t in range(0, 181, 30)] for q in (2.2,)], w_red)
    for s in (-1, 1):
        sheet(v, L.rounded((2.0, 1.8), 0.4, 2), side(-2.6, s * 1.7, 5.0, 90 * s), 0.05, glow)
    wheels(v, (-3.2, 0.4, 3.3))
    brick(v, (-5.4, 0, 1.6), (1.6, 0.5, 0.35), brown, r=0.05)
    static("Engine", v)
    v = Mesh()
    brick(v, (0, 0, 1.75), (8.0, 3.2, 0.9), w_yellow, r=0.12)
    for s in (-1, 1):
        brick(v, (0, s * 1.55, 2.7), (8.0, 0.3, 1.2), w_blue, r=0.06)
        brick(v, (s * 3.85, 0, 2.7), (0.3, 2.8, 1.2), w_blue, r=0.06)
    cube(v, (-2.1, 0, 3.55), 2.6, (w_red, w_green, w_red), "S  A", turn=5, sides=(90, 180, 270))
    cube(v, (1.5, 0.1, 3.4), 2.4, (w_blue, w_orange, w_teal), "U  B", turn=-9, sides=(90, 0, 270))
    wheels(v, (-2.5, 2.5))
    brick(v, (-4.6, 0, 1.6), (1.6, 0.5, 0.35), brown, r=0.05)
    static("Wagon", v)


def bunting():
    """Flags and lamps from the pencils over the bear to the lamp"""
    v = Mesh()
    points = [Vector(p) for p in ((-54, 55, 21.5), (-9, 65.5, 24.0), (9, 65.5, 24.0), (56, 55.5, 22.6))]
    for q, (a, b) in enumerate(zip(points, points[1:])):
        sag, count = (7.0, 13) if q != 1 else (0.6, 4)
        L.rope(v, a, b, sag, 0.12, brown, parts=16 if q != 1 else 4, n=4)
        turn = R(atan2(b.y - a.y, b.x - a.x), 4, "Z")
        for i in range(1, 2 * count if q != 1 else 1):
            t = i / (2 * count)
            p = a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
            if i % 2:
                v.prism([(-1.35, 0), (0, -2.9), (1.35, 0)], 0.12, (red, yellow, blue, white, green)[i // 2 % 5], matrix=T(p) @ turn)
            else:
                v.ball(p - Vector((0, 0, 0.45)), 0.45, glow, n=8)
    static("Bunting", v)


def loose():
    """Small things on the rug"""
    v = Mesh()  # a marble with a coloured twist
    v.ball((0, 0, 1), 1, blue, n=16)
    for i in range(3):
        v.tube([(1.0 * cos(t * 0.5 + 2.1 * i) * cos(t - 0.8), 1.0 * sin(t * 0.5 + 2.1 * i) * cos(t - 0.8), 1 + 1.0 * sin(t - 0.8)) for t in (0, 0.35, 0.7, 1.05, 1.4, 1.7)], [0.02, 0.1, 0.16, 0.16, 0.1, 0.02], (white, yellow, white)[i], n=5)
    static("Marble", v)
    v = Mesh()
    L.rbox(v, (0, 0, 3), (0.9, 3.2, 6), black, r=0.1)
    for s in (-1, 1):
        for p, q in ((-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)):
            sheet(v, L.circle(0.3, 8, p * 0.9, q * 0.85 + 1.5), side(s * 0.45, 0, 3, 0 if s > 0 else 180), 0.03, white)
        for p, q in ((-1, -1), (0, 0), (1, 1)):
            sheet(v, L.circle(0.3, 8, p * 0.9, q * 0.85 - 1.5), side(s * 0.45, 0, 3, 0 if s > 0 else 180), 0.03, white)
        brick(v, (s * 0.45, 0, 3), (0.06, 2.6, 0.1), white, r=0.01)
    static("Domino", v)
    v = Mesh()
    cube(v, (0, 0, 3), 6, (w_red, w_blue, w_yellow, w_green), "KIDSO")
    static("Cube", v)
    v = Mesh()  # a tree of the wooden railway
    v.lathe([(2.3, 0), (2.4, 0.15), (2.2, 0.6), (0.6, 0.8), (0.6, 3.0)], pale, n=14)
    for i in range(3):
        v.lathe([(3.3 - 0.7 * i, 2.6 + 2.7 * i), (3.4 - 0.7 * i, 2.9 + 2.7 * i), (0.5, 6.6 + 2.6 * i)], (w_green, w_teal, w_green)[i], n=14, uv=5)
    v.ball((0, 0, 12.0), 0.7, w_yellow, n=10)
    static("Tree", v)
    v = Mesh()
    v.lathe([(1.2, 0), (1.2, 13), (0.85, 13.2), (0.3, 15.4)], w_purple, n=14, matrix=T((-7, 0, 1.2)) @ LIE, uv=5)
    v.lathe([(1.25, 2), (1.25, 11)], c_cream, n=14, matrix=T((-7, 0, 1.2)) @ LIE, uv=5)
    for x in (2.6, 10.0):
        v.lathe([(1.29, x), (1.29, x + 0.4)], black, n=14, matrix=T((-7, 0, 1.2)) @ LIE)
    static("WaxCrayon", v)


# ---------------------------------------------------------------- the arena

def layout():
    a = k.arena(deep=DEEP)

    def put(name, *args, **kw):
        a.put("Seesaw_" + name, *args, **kw)
    for name in ("Room", "Cradles", "Track", "Bunting"):
        put(name, 0, 0, solid=False)
    for name in ("Blocks", "Castle", "Puzzle", "Game", "Drum", "Sorter", "RampSticks", "RampBricks", "BellowsBridge", "GloveBridge", "JackBox"):
        put(name, 0, 0)
    for s in (-1, 1):
        put("Cradle", s * IN, -ROW, turn=90 - 90 * s)
    put("Teddy", 0, 66, RUG)
    put("RingTower", -61, 2, RUG, turn=20)
    put("Lamp", 60, 54, RUG, scale=0.88)
    put("PencilCup", -56, 56, RUG)
    put("ToyBox", 65, 8, RUG, turn=-6)
    for i, t in enumerate((275, 266.4, 258.6, 250.8)):
        put("Wagon" if i else "Engine", TRACK * cos(radians(t)), TRACK * sin(radians(t)), RUG + 0.45, turn=t + 90, solid=False)
    for x, y, s in ((-9, -23, 2.6), (6, -18, 1.8), (-46, -21, 2.8), (56, -48, 2.4), (45, -56, 1.6), (-8, 14, 2.0), (12, 12, 2.6), (-50, 24, 2.2)):
        put("Marble", x, y, RUG, turn=40 * x, scale=s, solid=False)
    for i in range(9):  # they are falling over
        t = 223.5 + 2.1 * i
        put("Domino", 80 * cos(radians(t)), 80 * sin(radians(t)), RUG - 0.45, turn=t + 90, tilt=max(0, 52 - 11 * i), solid=False)
    for x, y, t, s in ((-8, -56, 20, 1.0), (67, -28, 35, 1.3), (57, -19, -12, 0.9), (-45, 14.5, 50, 0.9), (30, 62, 15, 1.4)):
        put("Cube", x, y, RUG, turn=t, scale=s, solid=False)
    for x, y, s in ((-22, -72, 1.0), (-15, -76.5, 0.75), (14, -73, 1.1), (21, -78, 0.8), (40, -64.5, 1.0), (47, -68, 0.8), (-66, -44, 1.1), (-73, -30, 0.8), (75, -20, 1.0), (28, -80, 1.0), (-35, -73, 1.05)):
        put("Tree", x, y, RUG + (0 if x * x + y * y < 74 ** 2 else -0.45), scale=s, solid=False)
    for x, y, t, s in ((46, 22, 70, 1.3), (-2, -48, 160, 1.2), (-70, -16, 100, 1.2)):
        put("WaxCrayon", x, y, RUG, turn=t, scale=s, solid=False)

    n = NORTH
    for x, y, z in ((-29.5, 29.0, n), (-18.0, 38.5, n), (18.6, 38.0, n), (29.0, 28.5, n), (-18.5, -40.0, 0), (-30.0, -28.0, 0), (18.8, -27.5, 0), (28.0, -37.0, 0), (DRUM[0], 0, 0), (28.0, 0, 0)):
        a.goal(x, y, z)
    for x, y, z, t in ((-35.0, 23.0, n, 0), (-35.0, 33.0, n, 0), (-26.0, 43.5, n, -90), (-23.0, 24.0, n, 0), (24.0, 41.5, n, -90), (33.0, 34.0, n, 180), (18.5, 24.0, n, 180), (35.0, 23.0, n, 180),
                       (-35.0, -35.0, 0, 0), (-27.0, -43.0, 0, 90), (-18.5, -23.5, 0, 0), (-17.5, -33.5, 0, 0), (30.0, -25.5, 0, 180), (22.0, -42.5, 0, 90), (18.0, -34.0, 0, 180), (33.6, -34.4, 0, 180)):
        a.spawn(x, y, t, z)

    warm, orange, pink, cool = (1.0, 0.78, 0.5), (1.0, 0.56, 0.24), (1.0, 0.5, 0.42), (0.55, 0.68, 1.0)
    for x, y, z, color, bright, radius in (
            (-25, 33, 14, warm, 13, 46), (22, 32, 14, warm, 13, 46), (-25, -33, 13, warm, 13, 46), (25, -33, 13, warm, 13, 46),
            (-28, 0, 12, orange, 9, 36), (27, 0, 12, warm, 9, 36), (0, 0, 13, warm, 10, 38), (0, -32, 12, pink, 9, 36), (0, 44, 22, warm, 13, 48),
            (56, 50, 10, orange, 14, 46), (-54, 34, 16, warm, 13, 48), (54, -8, 22, orange, 11, 42), (4, -62, 10, warm, 14, 50), (-54, -20, 14, orange, 13, 50),
            (0, 16, -6, cool, 8, 40), (0, -16, -6, pink, 8, 40)):
        a.light(x, y, z, color, bright, radius)

    parts = [
        dict(type="swing", model="sumo_toy_ruler", position=kit.world(0, 0, 0), heading=90, angle=6, period=10, phase=2.5, reach=19),
        dict(type="swing", model="sumo_toy_xylophone", position=kit.world(0, ROW, NORTH), heading=0, angle=15, period=9, phase=0, reach=13),
        dict(type="roll", model="sumo_toy_crayon", position=kit.world(0, -ROW, kit.drum_rise(CRAYON + 0.02) - CRAYON - 0.02), heading=0, startAngle=0, speedStart=0.25, speedEnd=0.4, speedUpTime=120, reach=12),
        dict(type="snap", model="sumo_toy_bellows", position=kit.world(BELLOWS[0], BELLOWS[1], 0), heading=-90, **{"from": 0, "to": 30}, windup=4, wait=3.2, warn=1.1, out=0.75, hold=0.8, back=2.4, phase=0,
             warnSound="creak", hitSound="boing", reach=9),
        dict(type="punch", model="sumo_toy_glove", position=kit.world(*GLOVE), heading=180, travel=11.2, windup=0.4, wait=2.6, warn=1.1, out=1.8, hold=0.4, back=2.8, phase=3,
             warnSound="laugh", hitSound="punch", reach=4),
    ]
    k.save(a, parts, safezone=35, environment={"theme": "sunset"})


def main():
    for make in (ruler, xylophone, crayon, bellows, glove, blocks, castle, puzzle, board, drum, sorter, ramps, bellows_bridge, glove_bridge, jack_box, cradles,
                 room, teddy, ring_tower, lamp, pencil_cup, toy_box, track, train, bunting, loose, layout):
        make()


main()
