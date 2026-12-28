"""Builds the Easter pack models and exports them as .dae for BeamNG.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/easterPack/build_models.py [-- <model or arena name> ...]
Without names it builds everything. Names are the keys of BUILDS and GROUPS at the bottom, the groups can run at the same time.

Everything you drive on has its origin on the driving surface (z = 0), props stand on z = 0 and look along +x.
Collision meshes keep their materials: those decide the grip.
"""
import random
import sys
from math import atan2, cos, degrees, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import easter_shapes as S  # noqa: E402
import meshes  # noqa: E402
from build_models import add, both, carved, fuse, revolve, strand, wobble  # noqa: E402  of the Halloween pack
from meshes import R, T, Mesh, around, export  # noqa: E402

meshes.OUT = Path(__file__).resolve().parents[2] / "Client/art/EasterPackAssets"
meshes.OUT.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- shared props

def egg_outline(height, n):
    """(radius, z) from the bottom up, the thick end is below"""
    points = []
    for i in range(n + 1):
        t = pi * (0.02 + 0.96 * i / n)
        points.append((0.37 * height * sin(t) * (1 + 0.18 * cos(t)), height / 2 * (1 - cos(t))))
    return points


def egg(name, mat):
    """A painted egg of 8 m, its lowest part is below the ground"""
    m, c = Mesh(), Mesh()
    outline, n = egg_outline(8, 24), 40
    rings = [[(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z - 0.9) for i in range(n)] for r, z in outline]
    faces, uvs, last = [], [], len(rings) - 1
    for k in range(last):
        for i in range(n):
            faces.append((k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i))
            uvs.append([(i / n, k / last), ((i + 1) / n, k / last), ((i + 1) / n, (k + 1) / last), (i / n, (k + 1) / last)])
    faces += [tuple(range(n))[::-1], tuple(range(last * n, (last + 1) * n))]
    uvs += [[(0.5, 0.01)] * n, [(0.5, 0.99)] * n]
    m.add([p for ring in rings for p in ring], faces, mat, uvs=uvs)
    c.lathe([(r, z - 0.9) for r, z in egg_outline(8, 10)], mat, n=20)
    export(name, m, c)


def chick_parts(m, at=Matrix()):
    """About 2.6 m tall"""
    m.ball((0, 0, 1.0), 1.0, "ea_fluff", n=24, scale=(1.1, 1, 0.95), matrix=at)
    m.ball((0.35, 0, 2.05), 0.68, "ea_fluff", n=22, matrix=at)
    m.lathe([(0.2, 0), (0.02, 0.42)], "ea_orange", n=10, matrix=at @ T((0.96, 0, 2.0)) @ R(pi / 2, 4, "Y"))
    m.tube([(-0.8, 0, 1.2), (-1.35, 0, 1.65)], [0.4, 0.08], "ea_fluff", matrix=at)
    for i in (-1, 0, 1):
        m.tube([(0.3, 0, 2.6), (0.2 + 0.1 * i, 0.16 * i, 2.95)], [0.08, 0.02], "ea_fluff", n=5, matrix=at)
    for s in (-1, 1):
        m.ball((0.86, s * 0.3, 2.2), 0.11, "ea_black", n=10, matrix=at)
        m.ball((-0.1, s * 0.95, 1.1), 0.55, "ea_yellow", n=14, scale=(1.1, 0.35, 0.7), matrix=at)
        m.tube([(0.1, s * 0.4, 0.3), (0.15, s * 0.42, -0.05)], 0.07, "ea_orange", n=6, matrix=at)
        for a in (-0.5, 0, 0.5):
            m.tube([(0.15, s * 0.42, 0.0), (0.15 + 0.4 * cos(a), s * 0.42 + 0.4 * sin(a), 0.0)], 0.06, "ea_orange", n=5, matrix=at)


def chick():
    m = Mesh()
    chick_parts(m)
    export("eaChick", m)


def hatchling():
    """A chick in the lower half of its egg"""
    m = Mesh()
    n, teeth = 72, 9
    shell = [(0.2, -1.5), (1.0, -1.3), (1.55, -0.6), (1.7, 0.3), (1.6, 1.0), (1.5, 0.95), (1.58, 0.3), (1.4, -0.5), (0.9, -1.1), (0.2, -1.3)]
    zigzag = lambda k, a, r, z: (r, z + (0.5 * abs((a / (2 * pi) * teeth) % 1 - 0.5) if k in (4, 5) else 0))
    m.lathe(shell, ["ea_lilac", "ea_shell", "ea_lilac", "ea_shell"] + ["ea_shell"] * 5 + ["ea_lilac", "ea_shell"], n=n, wave=zigzag)
    chick_parts(m, T((0, 0, -0.35)))
    export("eaHatchling", m)


def bunny(name, body, belly, inner, nose, bow):
    """Sits up, 13 m tall with its ears"""
    m, c = Mesh(), Mesh()

    def shape(q):
        q.ball((-0.2, 0, 2.9), 2.9, "x", n=28, scale=(1.05, 0.95, 1.1))
        q.ball((0.7, 0, 5.2), 1.8, "x", n=20)
        q.ball((1.0, 0, 7.4), 1.85, "x", n=24, scale=(1.08, 1, 0.95))
        q.ball((-3.1, 0, 1.4), 1.0, "x", n=16)
        for s in (-1, 1):
            q.ball((2.3, s * 0.55, 6.95), 0.72, "x", n=16)
            q.tube([(0.5, s * 0.7, 8.6), (0.2, s * 1.0, 10.3), (0.0, s * 1.35, 12.0), (0.0, s * 1.5, 12.9)], [0.5, 0.78, 0.68, 0.2], "x", n=14)
            q.ball((0.6, s * 2.1, 1.5), 1.6, "x", n=18, scale=(1.2, 0.75, 1))
            q.ball((2.3, s * 1.7, 0.45), 0.7, "x", n=16, scale=(2, 0.95, 0.8))
            q.tube([(1.2, s * 1.4, 5.0), (2.5, s * 1.1, 4.0), (2.9, s * 0.7, 3.9)], [0.7, 0.55, 0.5], "x", n=12)
    add(m, fuse(shape, 0.14, 9000), body, uv=2.5)
    m.ball((1.35, 0, 2.9), 1.75, belly, n=22, scale=(0.95, 0.9, 1.2))
    m.ball((3.0, 0, 7.35), 0.28, nose, n=12, scale=(0.8, 1.2, 0.8))
    m.box((2.88, 0, 6.35), (0.16, 0.5, 0.6), "ea_white")
    for s in (-1, 1):
        m.ball((2.55, s * 0.85, 8.0), 0.3, "ea_black", n=14, scale=(0.8, 1, 1.25))
        m.ball((2.78, s * 0.8, 8.15), 0.09, "ea_white", n=8)
        m.tube([(0.98, s * 0.85, 9.3), (0.82, s * 1.03, 10.4), (0.58, s * 1.33, 11.8)], [0.14, 0.3, 0.12], inner, n=10)
        m.ball((3.35, s * 0.62, 5.72), 0.62, bow, n=14, scale=(0.5, 1.25, 0.8))
    m.ball((3.45, 0, 5.72), 0.3, bow, n=12)
    c.lathe([(3.1, -0.5), (3.2, 2.5), (2.6, 5), (2.2, 8.8), (1.0, 11)], body, n=16)
    c.box((2.3, 0, 0.5), (2.6, 4.6, 1.2), body)
    export(name, m, c)


# ---------------------------------------------------------------- EggBasket

def basket():
    m, c = Mesh(), Mesh()
    b, up = S.BASKET, S.RIM_UP
    both(m, c, "lathe", [(24, -15), (34, -14.4), (37.5, -8), (b, -1), (b, 0)], "ea_wicker", n=96, uv=9)
    for z, r in ((-4.5, 39.3), (-11, 36.1)):
        m.tube([(r * cos(a), r * sin(a), z) for a in (2 * pi * i / 96 for i in range(97))], 0.7, "ea_pink", n=8)
    revolve(m, [(b - 0.8, -0.5), (b + 0.1, -0.5), (b + 0.1, 0.02), (b - 0.8, 0.02)], "ea_yellow", n=96)  # shows where it ends
    for k in range(6):
        low, high, rows, n = 60 * k + S.GAP, 60 * (k + 1) - S.GAP, [], 30
        for i in range(n + 1):
            d = low + (high - low) * i / n
            h = up * (0.35 + 0.65 * S.ease(min(d - low, high - d) / 7))
            t, lean = radians(d), 3.4 * h / up
            rows.append([(r * cos(t), r * sin(t), z) for r, z in ((b - 1.3, -0.6), (b + 0.4, -0.6), (b + 0.4 + lean, h), (b - 1.3 + lean, h))])
        both(m, c, "loft", rows, "ea_wicker", uv=6)
        for turn in (0, pi):  # braided edge
            path = []
            for i in range(121):
                d = low + (high - low) * i / 120
                h = up * (0.35 + 0.65 * S.ease(min(d - low, high - d) / 7))
                a, t = i * 0.42 + turn, radians(d)
                r = b - 0.45 + 3.4 * h / up + 0.55 * cos(a)
                path.append((r * cos(t), r * sin(t), h + 0.35 + 0.55 * sin(a)))
            m.tube(path, 0.6, "ea_wicker", n=7)
    export("eaBasket", m, c)


def handle():
    """An arch over the basket along y, with a ribbon and a bow"""
    m = Mesh()
    arch = lambda t: Vector((0, 45.5 * cos(t), 5 + 41 * sin(t)))
    m.tube([arch(pi * i / 60) for i in range(61)], 1.5, "ea_wicker", n=12)
    ribbon = []
    for i in range(481):
        t = pi * i / 480
        out = Vector((0, cos(t), sin(t)))
        ribbon.append(arch(t) + (out * cos(i * 0.3) + Vector((1, 0, 0)) * sin(i * 0.3)) * 1.45)
    m.tube(ribbon, 0.45, "ea_pink", n=6)
    for s in (-1, 1):
        m.tube([(1.9, 0, 46.5), (2.2, s * 4, 49.5), (2.2, s * 7.5, 48.5), (2.2, s * 6.5, 45), (1.9, 0, 46.2)], [0.7, 1.1, 1.2, 1.1, 0.7], "ea_pink", n=12)
        m.tube([(1.9, 0, 46), (2.3, s * 2.2, 42), (2.1, s * 3.6, 37)], [0.6, 0.9, 0.7], "ea_pink", n=10)
    m.ball((2.0, 0, 46.3), 1.7, "ea_pink", n=18)
    export("eaHandle", m)


# ---------------------------------------------------------------- CrackedEgg

def shell_top(r, a):
    """Height of the inside of a shell half. It is open towards the yolk, at 180 degrees"""
    away = abs((degrees(a) - 180 + 180) % 360 - 180)
    wall = S.ease((away - 45) / 32)
    return S.SHELL_UP * wall * max(0, (r - S.SHELL_FLAT) / (S.SHELL - S.SHELL_FLAT)) ** 2, wall


def shell_half():
    m, c = Mesh(), Mesh()
    outside = lambda r: 1.0 + 6 * (1 - (r / S.SHELL) ** 2)
    radii = [2, 9, 15, 18, 20, 22, 24, 25.5, S.SHELL]
    profile = [(r, -1) for r in radii] + [(r - (0.8 if r == S.SHELL else 0), 1) for r in radii[::-1]]  # z: outside or inside

    def wave(k, a, r, z):
        top, wall = shell_top(r, a)
        if k in (len(radii) - 1, len(radii)):  # the jagged edge
            top += wall * 2.6 * (abs((a / (2 * pi) * 17) % 1 - 0.5) * 2 - 0.4)
        return r, top - (outside(r) if z < 0 else 0)

    def cracks(q):
        for s in (-1, 1):
            zig = [(1.0 if i % 2 else -1.0) * min(1, w) for i, (_, w) in enumerate(S.CRACK)]
            outline = [(z + w, s * d) for z, (d, w) in zip(zig, S.CRACK)] + [(z - w, s * d) for z, (d, w) in list(zip(zig, S.CRACK))[::-1]]
            q.loft([[(x, y, z) for x, y in outline] for z in (-20, 25)], "x")

    def paint(p, n):
        r = hypot(p.x, p.y)
        depth = shell_top(r, atan2(p.y, p.x))[0] - p.z
        if depth < 0.5 or r > S.SHELL - 0.9 and depth < 1 and n.z > 0.3:
            return "ea_shell"
        if abs(n.z) < 0.02 and r < 25:
            return "ea_yolk"  # so the cracks stand out
        return ("ea_blue", "ea_yellow", "ea_pink")[int(r / 5) % 3]
    add(m, carved(lambda q: q.lathe(profile, "x", n=136, wave=wave), cracks), paint, uv=7)
    add(c, carved(lambda q: q.lathe(profile, "x", n=68, wave=wave), cracks), "ea_shell", uv=7)
    export("eaShellHalf", m, c)


def egg_white():
    m, c = Mesh(), Mesh()
    rough = wobble(8)
    wave = lambda k, a, r, z: (r * (1 + (0.03 if k > 2 else 0.12) * rough(a, 0)), z)
    both(m, c, "lathe", [(3, -9), (10, -5), (S.WHITE - 2.5, -2.4), (S.WHITE + 0.2, -1.1), (S.WHITE, 0)], "ea_eggwhite", n=80, wave=wave)
    dome = [(S.YOLK * (1 - i / 14), S.yolk(S.YOLK * (1 - i / 14), 0)) for i in range(14)]
    both(m, c, "lathe", [(S.YOLK, -0.4)] + dome, "ea_yolk", n=64)
    pick = random.Random(5)
    for i, a, (x, y) in around(15, S.WHITE - 1.2):  # drips
        low = -3 - 7 * pick.random()
        m.tube([(x, y, -1.2), (x, y, (low - 1) / 2), (x, y, low)], [1.1, 0.5, 0.75], "ea_eggwhite", n=10)
        m.ball((x, y, low), 0.8, "ea_eggwhite", n=12)
    export("eaEggWhite", m, c)


# ---------------------------------------------------------------- BunnyBurrow

def burrow():
    m, c = Mesh(), Mesh()
    rough = wobble(4)
    rings = [(0.06, -19), (0.3, -15), (0.6, -10), (0.86, -5), (0.98, -1.6), (1.0, -0.5), (1.0, 0), (0.84, 0), (0.68, 0)]

    def body(n):
        def draw(mesh):
            rows, angles = [], [2 * pi * i / n for i in range(n)]
            for k, z in rings:
                q = 0.09 if z < -1 else 0
                rows.append([(S.HILL * k * (1 + q * rough(a, z)) * cos(a), S.HILL * k * (1 + q * rough(a, z)) * sin(a), z + (1.2 * rough(a + 1, z) if q else 0)) for a in angles])
            for r in (28, 26, 24, 22, 20, 18, 16, 14, 12, 0.05):
                rows.append([(r * cos(a), r * sin(a), S.hill(r, 0)) for a in angles])
            mesh.loft(rows, "x")
        return draw

    def holes(mesh):
        for angle, r in S.HOLES:
            mesh.lathe([(S.BURROW, -34), (S.BURROW, 6)], "x", n=24, matrix=T((*S.at(angle, r), 0)))
    paint = lambda p, n: "ea_dirt" if n.z < 0.5 or p.z < -0.3 else "ea_grass"
    add(m, carved(body(128), holes), paint, uv=9)
    add(c, carved(body(64), holes), "ea_grass", uv=9)
    for angle, r in S.HOLES:  # loose dirt around them
        middle = T((*S.at(angle, r), 0))
        q, w, n = S.BURROW, wobble(int(angle * 10)), 40
        rows = []
        for i in range(n):
            a = 2 * pi * i / n
            far = q + 1.3 + 0.5 * w(a)
            rows.append([(d * cos(a), d * sin(a), z) for d, z in ((q - 0.04, -1.2), (q - 0.04, 0.05), (q + 0.7, 0.09), (far, -0.05), (far, -0.4))])
        faces = [(i * 5 + j, (i + 1) % n * 5 + j, (i + 1) % n * 5 + (j + 1) % 5, i * 5 + (j + 1) % 5) for i in range(n) for j in range(5)]
        m.add([p for row in rows for p in row], faces, "ea_dirt", uv=4, matrix=middle)
    pick = random.Random(7)
    for _ in range(26):  # roots
        a = pick.random() * 6.3
        r = S.HILL * 0.93
        m.tube([(r * cos(a), r * sin(a), -2.5), (r * 1.06 * cos(a), r * 1.06 * sin(a), -5), (r * 1.02 * cos(a + 0.03), r * 1.02 * sin(a + 0.03), -8 - 4 * pick.random())], [0.3, 0.2, 0.05], "ea_dirt", n=6)
    export("eaBurrow", m, c)


def carrot():
    """Planted, with its shoulders above the ground"""
    m, c = Mesh(), Mesh()
    m.lathe([(1.0, -0.6), (1.25, 0.1), (1.2, 0.7), (0.85, 1.15), (0.3, 1.25)], "ea_orange", n=24, wave=lambda k, a, r, z: (r * (1 + 0.03 * cos(7 * a)), z))
    m.lathe([(2.3, -0.2), (1.9, 0.18), (1.1, 0.35)], "ea_dirt", n=20)
    for i, a, (x, y) in around(8, 1.0):
        far = 1.5 + 0.5 * (i % 2)
        m.tube([(0.2 * x, 0.2 * y, 1.1), (0.45 * x, 0.45 * y, 2.6), (far * x, far * y, 4.1 - 0.7 * (i % 2))], [0.12, 0.34, 0.06], "ea_leaf", n=6)
    c.lathe([(1.2, -0.4), (1.2, 0.8), (0.6, 2.6)], "ea_orange", n=10)
    export("eaCarrot", m, c)


def tulips():
    m = Mesh()
    pick = random.Random(12)
    for i in range(9):
        a, r, h = 2.4 * i, 0.35 * i ** 0.5 * 1.3, pick.uniform(0.8, 1.3)
        x, y = r * cos(a), r * sin(a)
        m.tube([(x, y, -0.1), (x * 1.08, y * 1.08, h)], 0.045, "ea_leaf", n=5)
        m.lathe([(0.05, 0), (0.2, 0.1), (0.22, 0.28), (0.15, 0.45)], ("ea_pink", "ea_yellow", "ea_lilac")[i % 3], n=10, matrix=T((x * 1.08, y * 1.08, h)))
        for s in (-1, 1):
            m.tube([(x, y, 0), (x + 0.16 * s, y + 0.1, 0.4), (x + 0.34 * s, y + 0.18, 0.62)], [0.05, 0.09, 0.01], "ea_leaf", n=5)
    export("eaTulips", m)


# ---------------------------------------------------------------- ChocolateFactory

def bar(name, x, y, mat, uv=6):
    m, c = Mesh(), Mesh()
    rows = []
    for edge, z in ((1.0, -2.4), (0.3, -1.9), (0.0, -0.3), (0.12, 0)):
        rows.append([(a * (x - edge), b * (y - edge), z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    both(m, c, "loft", rows, mat, uv=uv)
    return m, c


def chocolate_bar(name, x, y, mat):
    export(name, *bar(name, x, y, mat))


def tray():
    """A mould with three half eggs still in it, the corner at +x +y is free"""
    m, c = bar("eaTray", S.TRAY, S.TRAY, "ea_pink")
    for x, y in ((-1, -1), (-1, 1), (1, -1)):
        for mesh, n in ((m, 28), (c, 14)):
            mesh.ball((0, 0, 0), 1, "ea_choco", n=n, matrix=T((x * 7.4, y * 7.4, 0)) @ R(atan2(y, x), 4, "Z") @ Matrix.Diagonal((2.5, 1.8, 1.5, 1)))
    export("eaTray", m, c)


def pour():
    """Chocolate that falls out of a pipe, from 36 m up to the river 12 m down"""
    m = Mesh()
    m.lathe([(2.6, -12.2), (1.7, -11.4), (1.35, -9), (1.2, 5), (1.15, 20), (1.5, 33)], "ea_choco", n=24, wave=lambda k, a, r, z: (r * (1 + 0.08 * cos(5 * a + z * 0.2)), z))
    m.lathe([(2.0, 31), (2.1, 31), (1.9, 36)], "ea_steel", n=24)
    m.tube([(0, 0, 35), (0, 0, 39), (1.2, 0, 42), (4, 0, 43.5), (30, 0, 43.5)], 1.9, "ea_steel", n=16)
    for x in (6, 16, 26):
        m.lathe([(2.4, -0.4), (2.4, 0.4)], "ea_pink", n=20, matrix=T((x, 0, 43.5)) @ R(pi / 2, 4, "Y"))
    export("eaPour", m)


def river():
    m = Mesh()
    m.lathe([(82, -0.8), (84, 0)], "ea_river", n=96, uv=26)
    m.lathe([(86, -4), (87, 0.6), (84, 0.9), (83.5, -0.5)], "ea_wafer", n=96, uv=6)
    pick = random.Random(21)
    for i in range(46):  # marshmallows and eggs drift by
        a, r = pick.random() * 6.3, 14 + 66 * pick.random() ** 0.7
        frame = T((r * cos(a), r * sin(a), 0.2)) @ R(pick.random() * 6.3, 4, "Z") @ R(0.4 * pick.random(), 4, "Y")
        if i % 3:
            m.lathe([(1.0, -0.8), (1.2, -0.6), (1.2, 0.6), (1.0, 0.8)], ("ea_white", "ea_pink")[i % 2], n=18, matrix=frame)
        else:
            m.ball((0, 0, 0), 1.3, ("ea_mint", "ea_yellow", "ea_lilac")[i // 3 % 3], n=16, scale=(1.3, 1, 1), matrix=frame)
    export("eaRiver", m)


# ---------------------------------------------------------------- everything

GROUPS = {
    "EggBasket": {
        "eaBasket": basket, "eaHandle": handle, "eaChick": chick,
        **{f"eaEgg{i}": (lambda i=i: egg(f"eaEgg{i}", f"ea_egg{i}")) for i in (1, 2, 3, 4)}},
    "CrackedEgg": {
        "eaShellHalf": shell_half, "eaEggWhite": egg_white, "eaHatchling": hatchling,
        "eaShellBridge": lambda: strand("eaShellBridge", 17, 0, 6.4, "ea_shell", arch=0.35, rail="ea_pink")},
    "BunnyBurrow": {
        "eaBurrow": burrow, "eaCarrot": carrot, "eaTulips": tulips,
        "eaBunny": lambda: bunny("eaBunny", "ea_fur", "ea_white", "ea_pink", "ea_pink", "ea_blue")},
    "ChocolateFactory": {
        "eaHub": lambda: chocolate_bar("eaHub", S.HUB, S.HUB, "ea_dark"), "eaBar": lambda: chocolate_bar("eaBar", *S.BAR, "ea_milk"),
        "eaTray": tray, "eaPour": pour, "eaRiver": river,
        "eaChocoBunny": lambda: bunny("eaChocoBunny", "ea_choco", "ea_choco", "ea_choco", "ea_choco", "ea_yellow"),
        "eaWaferIn": lambda: strand("eaWaferIn", 29, S.BAR_UP, 6.4, "ea_wafer", rail="ea_pink"),
        "eaWaferOut": lambda: strand("eaWaferOut", 24.5, S.TRAY_UP - S.BAR_UP, 6.4, "ea_wafer", rail="ea_pink")},
}
BUILDS = {name: build for group in GROUPS.values() for name, build in group.items()}

if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for name in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(GROUPS):
        for build in GROUPS[name].values() if name in GROUPS else [BUILDS[name]]:
            build()
