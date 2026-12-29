"""Makes PistonAlley: tiny cars on a gigantic opened-up V8. See README.md.

blender -b --factory-startup --python tools/moving/piston_alley.py

     north                     battery (+ -)
        distributor              |chain  /spanner ramp, up to the head
  +-------(valve)==== north head, z 5 ===+--+        valve: lift from the west deck to the head
  | west   |  lane   v  v  v  v          |  |  __
b |  deck  |------.spanner.---.camshaft.-|  | /  \\    pistons shoot out of both banks over the lanes, towards the pit
  | (ring) |      :  the pit  :          |  || fan |  radiator
  |        |------'-------'---'--------'-|  | \\__/
  |        |  lane   ^  ^  ^  ^          |  |
  +--------+==== south bank, cover on ===+--+
     | ratchet                                        x to the right, y up, the alley floor is z = 0
   air filter
"""
import re
import sys
from math import cos, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import Mesh, R, T, Vector, at  # noqa: E402
from looks import X, Y, annulus, circle, cloud, letters, mix, noise, plate, rbox, revolve, tint  # noqa: E402

A = "PistonAlley_"
k = kit.Kit("PistonAlley")
BORES = (-21, -7, 7, 21)
END, PIT, WALL, OUT, HEAD = 28, 6, 16, 25, 5.0  # the lanes: |x| < 28, |y| from 6 to 16; the banks: |y| from 16 to 25, 5 m high
BORE, AXIS, LONG, TRAVEL = 1.95, 2.0, 6.9, 6.0  # radius and height of a cylinder, how long a piston with its rod is, how far it comes out
VALVE, SEAT = (-32.0, 20.5), 3.58  # the lift, and the radius of the hole it is in
CAM_X, CAM_R, LOBE, CAM_L = 14, 5.0, 0.5, 11.2
CAM_Z = kit.drum_rise(CAM_R) - CAM_R  # m, the height of its axle
FAN = (46, 0)
FILTER, BATTERY = (-40, -44), (33, 49)
RAMP_X = 23.5


def d(v):
    return radians(v)


# ---------------------------------------------------------------- textures and materials

def flat(v, steps=40):  # fewer colors: a much smaller file
    return np.round(np.clip(v, 0, 1) * steps) / steps


def cast():
    """Engine paint over cast iron: panels, chips down to the metal, oil in the corners"""
    dirt, fine = cloud(4), noise(128)
    seam = looks.groove(X, 2, 0.012) * looks.groove(Y, 2, 0.012)
    rgb = tint((0.86 + 0.22 * dirt) * (0.45 + 0.55 * seam), (0.93, 0.27, 0.07))
    oil = np.clip(cloud(2) * 3 - 1.9, 0, 1) * 0.45
    rgb = mix(rgb, (0.2, 0.06, 0.03), oil)
    chip = np.clip((cloud(7) - 0.735) * 40, 0, 1)
    rgb = mix(rgb, (0.62, 0.58, 0.54), chip)
    height = 0.6 * seam + 0.12 * fine + 0.25 * (1 - chip)
    for x in (0.03, 0.47, 0.53, 0.97):  # screws in the corners of the panels
        for y in (0.03, 0.47, 0.53, 0.97):
            r = np.hypot(X - x, Y - y) * 512
            height = height + 0.8 * np.clip(6 - r, 0, 1)
            rgb = mix(rgb, (0.75, 0.7, 0.62), np.clip(6 - r, 0, 1))
    return flat(rgb), height


def perlage(count=8):
    """Engine turning: rows of overlapping polished spots"""
    shade, height = np.zeros((512, 512)), np.zeros((512, 512))
    streak = looks.rng.random((64, 24))
    for j in range(-1, count + 1):
        for i in range(-1, count + 1):
            dx, dy = X * count - i - 0.5, Y * count - j - 0.5
            r = np.hypot(dx, dy)
            a = np.arctan2(dy, dx)
            inside = r < 0.74
            ring = streak[(j % count) * 7 % 64, np.minimum(23, (r * 31).astype(int))]
            v = 0.63 + 0.17 * np.cos(2 * a - 0.8) + 0.14 * ring - 0.32 * np.clip((r - 0.66) / 0.08, 0, 1)
            shade[inside], height[inside] = v[inside], (0.5 + 0.35 * ring - 0.5 * (r / 0.74) ** 6)[inside]
    return flat(np.repeat(shade[..., None], 3, 2) * (1.0, 0.99, 0.96), 64), height


rgb, bump = cast()
CAST, CAST_NM = k.texture("cast", rgb), k.normal("cast", flat(bump, 60), 2.0)
rgb, bump = perlage()
PERL, PERL_NM = k.texture("perlage", rgb), k.normal("perlage", bump, 0.3)
line = noise(3, 256) * 0.6 + noise(7, 128) * 0.4
BRUSH = k.texture("brushed", flat(tint(0.72 + 0.28 * line, (1, 1, 1)), 32))
HAZARD = k.texture("hazard", flat(looks.stripes(((0.98, 0.76, 0.05), (0.07, 0.07, 0.08)), count=8, slant=8, worn=0.5)[0]))
diamond = np.maximum(np.abs(np.sin(pi * (X + Y) * 8)), np.abs(np.sin(pi * (X - Y) * 8)))
RUBBER_NM = k.normal("tread", np.clip((diamond - 0.8) * 6, 0, 1), 2.0)
tube = np.abs((X * 16) % 1 - 0.5) * 2
fin = np.abs(((Y * 64 + 1.5 * np.abs((X * 16) % 1 - 0.5) * 2) % 1) - 0.5) * 2
FINS = k.texture("fins", flat(mix(tint(0.12 + 0.35 * fin, (1, 0.9, 0.75)), (0.62, 0.6, 0.55), (tube > 0.72) * 1.0), 24))

orange = k.material("orange", texture=CAST, normal=CAST_NM, rough=0.42, metal=0.1)
ruby = k.material("ruby", (0.5, 0.3, 0.3), texture=CAST, normal=CAST_NM, rough=0.4, metal=0.1)  # the darker side of the block
crackle = k.material("crackle", (0.035, 0.035, 0.04), normal=CAST_NM, rough=0.55, metal=0.2)
perl = k.material("perl", (0.95, 0.9, 0.82), texture=PERL, normal=PERL_NM, rough=0.3, metal=0.45)
lane = k.material("lane", (0.5, 0.66, 0.88), texture=PERL, normal=PERL_NM, rough=0.32, metal=0.45)
gold = k.material("gold", (1, 0.62, 0.22), texture=PERL, normal=PERL_NM, rough=0.3, metal=0.45)
alu = k.material("alu", (0.72, 0.74, 0.78), texture=BRUSH, rough=0.35, metal=0.5)
chrome = k.material("chrome", (0.86, 0.9, 0.96), rough=0.1, metal=0.75)
tool = k.material("tool", (0.8, 0.86, 0.98), texture=BRUSH, rough=0.2, metal=0.55)
steel = k.material("steel", (0.2, 0.22, 0.27), texture=BRUSH, rough=0.38, metal=0.6)
blued = k.material("blued", (0.16, 0.17, 0.42), texture=BRUSH, rough=0.3, metal=0.6)
brass = k.material("brass", (0.95, 0.55, 0.12), texture=BRUSH, rough=0.28, metal=0.6)
copper = k.material("copper", (0.95, 0.33, 0.14), texture=BRUSH, rough=0.35, metal=0.5)
rubber = k.material("rubber", (0.02, 0.02, 0.024), normal=RUBBER_NM, rough=0.8, ground="ASPHALT")
plastic = k.material("plastic", (0.03, 0.035, 0.05), normal=CAST_NM, rough=0.45)
red = k.material("red", (0.75, 0.012, 0.01), rough=0.22)
yellow = k.material("yellow", (1.0, 0.55, 0.02), rough=0.35)
blue = k.material("blue", (0.02, 0.13, 0.75), rough=0.3)
cream = k.material("cream", (0.95, 0.88, 0.7), rough=0.4, glow=(0.16, 0.14, 0.1))  # the edges of all floors
white = k.material("white", (0.92, 0.92, 0.9), rough=0.2)
hazard = k.material("hazard", texture=HAZARD, rough=0.5)
fins = k.material("fins", texture=FINS, rough=0.5, metal=0.3)
hot = k.material("hot", (1, 0.4, 0.1), glow=(1.0, 0.33, 0.04))
warm = k.material("warm", (0.45, 0.1, 0.04), texture=BRUSH, rough=0.5, metal=0.3, glow=(0.42, 0.05, 0.01))
lamp = k.material("lamp", (1, 0.12, 0.05), glow=(1, 0.08, 0.02))
pan = k.material("pan", (0.75, 0.5, 0.2), texture=BRUSH, rough=0.3, metal=0.5)
oil = k.material("oil", (0.03, 0.014, 0.004), rough=0.05, metal=0.2)
sump = k.material("sump", (0.05, 0.02, 0.005), rough=0.06, metal=0.2, glow=(0.1, 0.03, 0.004))


# ---------------------------------------------------------------- shapes

UP_X = R(d(90), 4, "Y")  # turns something made along z to +x


def bolt(m, p, r=0.45, mat=chrome, matrix=None, washer=steel):
    """A hexagon head with its washer, standing on p"""
    turn = (matrix or T((0, 0, 0))) @ T(p)
    m.lathe([(r * 1.5, -0.05), (r * 1.35, r * 0.18)], washer, n=10, matrix=turn)
    m.lathe([(r, 0), (r, r * 0.75), (r * 0.8, r * 0.92)], mat, n=6, matrix=turn)


def edge(m, points, z=0.0, closed=False, mat=cream, width=0.5, band=0.45, gaps=()):
    """The bright strip along the open edge of a floor. points counterclockwise around the floor.
    gaps: boxes (x0, x1, y0, y1) without it, where something that one drives on crosses the edge"""
    points = [Vector((*p[:2], 0)) for p in points] + ([Vector((*points[0][:2], 0))] if closed else [])
    for a, b in zip(points, points[1:]):
        way = b - a
        if way.length < 0.01:
            continue
        count = max(1, round(way.length / 0.05)) if gaps else 1
        out = [any(x0 < p.x < x1 and y0 < p.y < y1 for x0, x1, y0, y1 in gaps) for p in (a.lerp(b, (i + 0.5) / count) for i in range(count))]
        if any(out):  # only the parts between the gaps
            start = None
            for i in range(count + 1):
                if i < count and not out[i]:
                    start = i if start is None else start
                elif start is not None:
                    edge(m, [a.lerp(b, start / count), a.lerp(b, i / count)], z, mat=mat, width=width, band=band)
                    start = None
            continue
        turn = T((a + b) / 2) @ R(way.to_2d().angle_signed(Vector((1, 0))), 4, "Z")
        rbox(m, (0, width / 2 - 0.07, z + 0.05 - band / 2), (way.length + 0.1, width, band), mat, r=0.05, matrix=turn)


def decal(m, outline, mat, z=0.0, up=0.025, uv=2.0):
    plate(m, outline, z + up, 0.12, mat, uv=uv)


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def block(m, x0, x1, y0, y1, z0, z1, mat, **kw):
    m.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), mat, **kw)


def bored(m, x0, x1, z0, z1, y0, y1, x, z, r, mat, bore, n=40):
    """A block with a round hole along y"""
    outer = []
    for i in range(n):
        c, s = cos(2 * pi * i / n), sin(2 * pi * i / n)
        t = min((x1 - x if c > 0 else x - x0) / max(1e-6, abs(c)), (z1 - z if s > 0 else z - z0) / max(1e-6, abs(s)))
        outer.append([x + c * t, z + s * t])
    for cx in (x0, x1):  # the nearest point becomes the corner
        for cz in (z0, z1):
            i = min(range(n), key=lambda i: (outer[i][0] - cx) ** 2 + (outer[i][1] - cz) ** 2)
            outer[i] = [cx, cz]
    inner = [(x + r * cos(2 * pi * i / n), z + r * sin(2 * pi * i / n)) for i in range(n)]
    verts = [(p[0], y, p[1]) for ring, y in ((inner, y0), (outer, y0), (outer, y1), (inner, y1)) for p in ring]
    faces, mats = [], []
    for a in range(4):
        b = (a + 1) % 4
        for i in range(n):
            j = (i + 1) % n
            faces.append((a * n + i, a * n + j, b * n + j, b * n + i))
            mats.append(bore if a == 3 else mat)
    m.add(verts, faces, mats, uv=8)


def bend(points, steps=4):
    """A smooth line through points"""
    p = [Vector(v) for v in points]
    p = [p[0] * 2 - p[1], *p, p[-1] * 2 - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, e = p[i - 1:i + 3]
        for s in range(steps):
            t = s / steps
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3))
    return [*out, p[-2]]


def rounded_ring(w, h, r, x, z, n=4, y=0.0):
    """Outline of a round rectangle across x, for lofts along x"""
    return [(x, y + a, z + b) for a, b in looks.rounded((w, h), r, n)]


# ---------------------------------------------------------------- the block: decks, lanes, fan platform

def around_valve(a):
    return VALVE[0] + SEAT * cos(d(a)), VALVE[1] + SEAT * sin(d(a))


def west_outline():
    x, y = VALVE
    notch = [(x + SEAT * cos(d(a)), y + SEAT * sin(d(a))) for a in range(0, -271, -9)]
    return [(-50, -OUT), (-END, -OUT), (-END, y), *notch, (x, OUT), (-50, OUT)]


def fan_outline(n=30):
    a0 = 135.1
    return [(FAN[0] + 12 * cos(d(-a0 + 2 * a0 * i / n)), 12 * sin(d(-a0 + 2 * a0 * i / n))) for i in range(n + 1)]


def floors():
    v, c = Mesh(), Mesh()
    west, fan = west_outline(), fan_outline()
    east = rect(END, 37.5, -OUT, OUT)
    for m in (v, c):
        plate(m, west, 0, 3, orange, ruby, uv=8)
        plate(m, east, 0, 3, orange, ruby, uv=8)
        plate(m, [(-END, VALVE[1]), (-END, OUT), (VALVE[0], OUT)] + [around_valve(a) for a in range(90, -1, -9)], 0, 3, orange, ruby, uv=8)
        plate(m, fan, 0, 1.6, rubber, crackle, uv=4)
        for s in (-1, 1):  # the lanes go on below the banks and get narrower down to the oil pan
            top = -0.03 if m is v else 0
            m.loft([[(x, s * y, z) for y, z in ((PIT, top), (PIT, -15), (15.5, -15), (20.5, -11.5), (OUT, -6), (OUT, top))] for x in (-END, END)], orange, uv=8)
            if m is v:
                plate(v, rect(-END, END, *sorted((s * PIT, s * (WALL + 0.5)))), 0, 0.25, lane, orange, uv=5)
    for s in (-1, 1):
        block(v, s * 29.2 - 1.2, s * 29.2 + 1.2, -15.4, 15.4, -15, -2.9, ruby, uv=8)  # the ends of the pit

    # edges
    edge(v, [west[-1], (-50, 7.8)])
    edge(v, [(-50, -7.8), west[0], west[1]], gaps=[(FILTER[0] - 2.75, FILTER[0] + 2.75, -26, -24)])
    edge(v, [(VALVE[0], OUT), (-47.4, OUT)])
    edge(v, west[3:33], 0.012, mat=hazard)
    edge(v, [(37.5, 8.6), (37.5, OUT), (END, OUT)], gaps=[(BATTERY[0] - 2.95, BATTERY[0] + 2.95, 24, 26)])
    edge(v, [(END, -OUT), (37.5, -OUT), (37.5, -8.6)])
    edge(v, fan)
    edge(v, [(END, PIT), (END, -PIT)])
    edge(v, [(-END, -PIT), (-END, PIT)])
    for s in (-1, 1):
        edge(v, [(-s * END, s * PIT), (s * END, s * PIT)] if s > 0 else [(END, -PIT), (-END, -PIT)], gaps=[(-14 - 2.7, -14 + 2.7, -7, 7), (CAM_X - 3.2, CAM_X + 3.2, -7, 7)])

    # where the pistons strike: a striped field, its nose stops at the line, with arrows towards the pit
    for s in (-1, 1):
        for x in BORES:
            decal(v, rect(x - 1.9, x + 1.9, *sorted((s * (WALL - TRAVEL - 0.1), s * (WALL + 0.0)))), hazard, up=0.02, uv=4)
            decal(v, rect(x - 1.35, x + 1.35, *sorted((s * (WALL - TRAVEL + 0.5), s * (WALL + 0.0)))), crackle, up=0.035)
            for y in (14.4, 12.6):
                arrow = [(x - 1, s * y), (x, s * (y - 1.2)), (x + 1, s * y), (x + 1, s * (y - 0.7)), (x, s * (y - 1.9)), (x - 1, s * (y - 0.7))]
                tip = [(x - 1, s * y), (x - 1, s * (y - 0.6)), (x, s * (y - 1.7)), (x + 1, s * (y - 0.6)), (x + 1, s * y), (x, s * (y - 1.1))]
                for half in ([tip[0], tip[1], tip[2], tip[5]], [tip[5], tip[2], tip[3], tip[4]]):
                    decal(v, half if s > 0 else half[::-1], yellow, up=0.05)
        # brushed strips on both sides of the lane, where it is quiet
        for x in (-14, 0, 14):
            decal(v, looks.rounded((8.4, 0.5), 0.2, 2, x, s * 15.2), alu, up=0.02)

    # the starter ring on the west deck, casting numbers, and the hole of the valve
    looks.cog(v, 7.1, 8.3, 8.9, 36, -0.1, 0.035, alu, matrix=T((-39, 0, 0)))
    decal(v, circle(6.6, 48, -39), perl, up=0.03, uv=4)
    decal(v, circle(2.2, 6, -39), orange, up=0.05, uv=8)
    letters(v, "SUMO V8", 3.0, 0.12, cream, matrix=T((-39.3, -16.5, 0.0)) @ R(pi, 4, "Z") @ R(d(-90), 4, "X"))
    letters(v, "5.7 L", 2.0, 0.12, cream, matrix=T((-43, 14, 0.0)) @ R(pi, 4, "Z") @ R(d(-90), 4, "X"))
    letters(v, "350 HP", 2.0, 0.12, cream, matrix=T((32.4, -15, 0.0)) @ R(d(90), 4, "Z") @ R(d(-90), 4, "X"))
    # rings on the fan platform: as far as the blades reach
    annulus(v, 10.3, 10.75, -0.1, 0.03, red, n=60, matrix=T((*FAN, 0)))
    annulus(v, 6.6, 6.9, -0.1, 0.03, yellow, n=48, matrix=T((*FAN, 0)))
    annulus(v, 2.75, 3.3, -0.1, 0.03, hazard, n=32, matrix=T((*FAN, 0)))

    # bolts that hold the decks, big enough to hide behind
    for x, y in ((-47.6, -22.6), (-30.8, -22.6), (-47.6, 9.8), (35.2, 22.6), (35.2, -22.6), (35.2, 11.2), (35.2, -11.2)):
        bolt(v, (x, y, 0), 0.95)
        c.lathe([(1.0, -0.2), (0.95, 0.85)], steel, n=6, matrix=T((x, y, 0)))

    # brackets, the bell housing and the pulley: what one sees from below
    v.loft([[(-39 + a, b, z) for a, b in looks.rounded((w, l), r, 5)] for w, l, r, z in ((20, 30, 3, -2.9), (19, 27, 5, -5), (15, 19, 7, -10), (13, 14, 6, -13), (12, 12, 5.9, -13.6))], orange, uv=8)
    v.lathe([(5.2, -15), (5.6, -14.6), (5.6, -13.5)], alu, n=28, matrix=T((-39, 0, 0)))
    for a in range(0, 360, 30):
        turn = T((-39, 0, 0)) @ R(d(a), 4, "Z")
        v.prism([(6, -13), (9.5, -3.2), (6.5, -3.2), (5, -9)], 0.5, ruby, matrix=turn @ T((0, 0, 0)))
    for x, y in ((-46, -21), (-46, 21), (-33, -21), (33, -20), (33, 20), (33, -11), (33, 11)):
        v.loft([[(x + a * f, y + b * f, z) for a, b in looks.rounded((5, 5), 1, 2)] for f, z in ((1, -2.9), (0.9, -4), (0.4, -6.5), (0.35, -7.4))], ruby, uv=8)
        bolt(v, (0, 0, 0), 0.7, brass, matrix=T((x, y, -7.3)) @ R(pi, 4, "X"))
    v.lathe([(3.4, -8.5), (5.4, -8), (5.4, -7.3), (4.6, -6.9), (5.8, -6.5), (5.8, -5.9), (5, -5.5), (6.4, -5.1), (6.4, -4.5), (5.6, -4.1), (9, -2.6), (10.8, -1.55)],
            [chrome, alu, steel, steel, alu, steel, steel, alu, steel, crackle, crackle, chrome, crackle], n=36, matrix=T((*FAN, 0)))
    for s in (-1, 1):  # they carry the radiator
        v.tube([(37, 7 * s, -2.4), (55, 9 * s, -3.4), (65, 11 * s, -4.5)], 0.55, crackle, n=8)
    k.static(A + "Block", v, c)


# ---------------------------------------------------------------- the banks

def bank(side):
    """side 1: the north one, open so one can drive on its head. -1: the south one with the cover on"""
    v, c = Mesh(), Mesh()
    s = side

    def b(x0, x1, y0, y1, z0, z1, mat, m=v, **kw):
        block(m, x0, x1, *sorted((s * y0, s * y1)), z0, z1, mat, **kw)
    for i, x in enumerate(BORES):
        bored(v, x - 7, x + 7, -0.05, 4.4, *sorted((s * WALL, s * 24.2)), x, AXIS, BORE, orange, warm)
        turn = T((x, s * WALL, AXIS)) @ R(d(90 * s), 4, "X")
        revolve(v, [(1.96, -0.1), (2.55, -0.1), (2.55, 0.1), (2.45, 0.17), (2.05, 0.17), (1.96, 0.1)], alu, n=36, matrix=turn)
        v.lathe([(1.9, -8.15), (1.9, -7.95)], hot, n=24, matrix=turn)
        for a in range(4):  # nuts around the bore
            p = (3.0 * cos(d(45 + 90 * a)), 3.0 * sin(d(45 + 90 * a)) + 0.0)
            if AXIS + p[1] < 4:
                bolt(v, (p[0], p[1], 0), 0.24, brass, matrix=turn)
        for a in (-1, 1):
            q = (x + a * 2.7, s * (WALL - 0.12), 3.7)
            v.ball(q, 0.28, lamp, n=8)
        number = "1357"[i] if s > 0 else "2468"[i]
        letters(v, number, 2.0, 0.24, cream, matrix=T((x + 4.6, s * WALL, 2.2)) @ (R(pi, 4, "Z") if s < 0 else T((0, 0, 0))))
        if i < 3:  # a rib of the casting between two cylinders
            for q in (x + 6.3, x + 7.7):
                rbox(v, (q, s * 15.98, 2.1), (0.5, 0.5, 4.4), orange, r=0.15)
    b(-END, END, 24.2, OUT, -0.05, 4.4, orange, uv=8)
    b(-END - 0.0, END + 0.0, WALL, OUT, 4.4, 4.4 + 0.01, copper)
    # the copper gasket, and the head
    rbox(v, (0, s * 20.5, 4.5), (2 * END + 0.3, 9.3, 0.22), copper, r=0.08)
    plate(v, rect(-END, END, *sorted((s * WALL, s * OUT))), HEAD, 0.45, perl, alu, uv=4)
    for x in (-24.5, -14, 0, 14, 24.5) if s > 0 else (-24.5, -14, 0, 14):  # freeze plugs on the outside
        turn = T((x, s * OUT, -2.6)) @ R(d(-90 * s), 4, "X")
        v.lathe([(1.5, -0.1), (1.5, 0.15), (1.2, 0.15), (1.1, 0.05)], brass, n=20, matrix=turn)
    for x in range(-26, 27, 4):
        bolt(v, (x, 0, 0), 0.3, chrome, matrix=T((0, s * OUT, 3.4)) @ R(d(-90 * s), 4, "X"))

    # collision: a square hole around every round one
    for z0, z1 in ((4, HEAD),):
        b(-END, END, WALL, OUT, z0, z1, orange, c)
    b(-END, END, 24.2, OUT, -0.2, 4, orange, c)
    walls = [-END, *(q for x in BORES for q in (x - 2, x + 2)), END]
    for x0, x1 in zip(walls[::2], walls[1::2]):
        b(x0, x1, WALL, 24.2, -0.2, 4, orange, c)

    if s > 0:
        for m in (v, c):  # a lip that follows the round valve, so there is no gap beside its middle
            plate(m, [around_valve(-54), (-END, around_valve(-54)[1]), (-END, around_valve(54)[1])] + [around_valve(a) for a in range(54, -54, -9)], HEAD, 0.45, perl, alu, uv=4)
        edge(v, [(-END, WALL), (END, WALL)], HEAD)
        edge(v, [(END, WALL), (END, OUT)], HEAD)
        edge(v, [(END, OUT), (RAMP_X + 2.8, OUT)], HEAD)
        edge(v, [(RAMP_X - 2.8, OUT), (-END, OUT)], HEAD)
        edge(v, [(-END, OUT - 0.15), (-END, WALL + 0.15)], HEAD + 0.012, mat=hazard)
        for x in BORES[:3]:  # the combustion chambers, with two valves each. The head of the spanner lies on the last one
            decal(v, looks.rounded((7.4, 4.6), 2.1, 5, x, 20.3), copper, HEAD, 0.02)
            decal(v, looks.rounded((6.8, 4.0), 1.9, 5, x, 20.3), crackle, HEAD, 0.035)
            for q, r, mat in ((-1.7, 1.55, gold), (1.75, 1.3, perl)):
                decal(v, circle(r, 24, x + q, 20.3), mat, HEAD, 0.05, uv=4)
                decal(v, circle(0.35, 12, x + q, 20.3), steel, HEAD, 0.065)
        for i in range(12):  # valve springs along the outer edge
            x = -24.5 + 3.5 * i
            if i % 4 == 3:
                continue
            spring(v, (x, 24.1, HEAD), 0.55, 1.5, 4, n=4, steps=8)
            v.lathe([(0.28, 0), (0.28, 1.5), (0.7, 1.52), (0.7, 1.72), (0.4, 1.95)], chrome, n=12, matrix=T((x, 24.1, HEAD)))
            c.lathe([(0.65, -0.1), (0.65, 1.75)], steel, n=6, matrix=T((x, 24.1, HEAD)))
    else:
        cover(v, c)
    k.static(A + ("BankNorth" if s > 0 else "BankSouth"), v, c)


def spring(m, foot, radius, height, turns, mat=red, wire=None, n=6, steps=10):
    count = int(turns * steps)
    m.tube([(foot[0] + radius * cos(2 * pi * i / steps), foot[1] + radius * sin(2 * pi * i / steps), foot[2] + height * i / count) for i in range(count + 1)], wire or radius * 0.2, mat, n=n)


def cover(v, c):
    """The chrome valve cover, with the name of the engine to both sides"""
    x0, x1, y = -26.5, 19.5, -20.5
    cx, w = (x0 + x1) / 2, x1 - x0
    rbox(v, (cx, y, 5.15), (w + 0.8, 8.8, 0.36), crackle, r=0.1)
    rings = [[(cx + a, y + b, z) for a, b in looks.rounded((w - 2 * i, 8.2 - 2 * i), r, 5)] for i, r, z in ((0, 1.2, 5.2), (0, 1.2, 6.0), (0.25, 1.2, 6.2), (2.0, 1.0, 9.0), (2.4, 0.9, 9.25))]
    v.loft(rings, chrome)
    c.loft([[(cx + a, y + b, z) for a, b in rect(-w / 2 + i, w / 2 - i, -4.1 + i, 4.1 - i)] for i, z in ((0, 4.9), (0, 6), (2.2, 9.2))], chrome)
    for i in range(9):  # fins on the top
        rbox(v, (cx, y - 1.4 + 0.35 * i, 9.4), (w - 6, 0.12, 0.5), alu, r=0.03)
    tilt = 31.5
    for s in (-1, 1):
        turn = T((cx, y + s * 2.98, 7.62)) @ (R(pi, 4, "Z") if s > 0 else T((0, 0, 0))) @ R(d(-tilt), 4, "X")
        rbox(v, (0, 0.04, 0), (27.5, 0.2, 2.9), red, r=0.06, matrix=turn)
        letters(v, "SUMO  V8", 2.5, 0.5, cream, matrix=turn)
        for q in (-17.5, 17.5):
            letters(v, "350", 1.5, 0.3, red, matrix=turn @ T((q, 0, 0)))
        for q in range(-20, 21, 8):
            bolt(v, (cx + q, y + s * 4.15, 5.3), 0.26, brass)
    # oil cap and breather
    v.lathe([(1.7, 9.2), (1.7, 9.9), (2.1, 10), (2.1, 10.9), (1.8, 11.1)], yellow, n=20, matrix=T((-19, y, 0)))
    v.box((-19, y, 11.35), (3.2, 0.5, 0.7), yellow)
    letters(v, "OIL", 0.9, 0.12, crackle, matrix=T((-19, y + 1.0, 11.1)) @ R(pi, 4, "Z") @ R(d(-90), 4, "X"))
    v.lathe([(0.9, 9.2), (0.9, 10.2), (1.7, 10.4), (1.7, 11.6), (1.4, 11.9)], [chrome, chrome, copper, chrome, chrome, chrome], n=20, matrix=T((12, y, 0)))
    # thermostat housing, the top hose starts here
    v.lathe([(2.4, 4.9), (2.4, 5.5), (1.7, 5.9), (1.5, 8.2)], alu, n=20, matrix=T((24, y, 0)))
    c.lathe([(2.4, 4.9), (1.6, 8)], alu, n=8, matrix=T((24, y, 0)))
    for a in (45, 135, 225, 315):
        bolt(v, (24 + 2.5 * cos(d(a)), y + 2.5 * sin(d(a)), 5), 0.35, brass)


# ---------------------------------------------------------------- below: crankshaft and oil pan

def underside():
    v = Mesh()
    v.loft([[(a, b, z) for a, b in looks.rounded((w, l), 3, 4)] for w, l, z in ((60, 33, -15), (60, 33, -16))], [crackle] * 20 + [sump])
    v.loft([[(x + a, b, z) for a, b in looks.rounded((w, l), r, 4)] for x, w, l, r, z in ((0, 57, 28, 3, -15.9), (0, 55, 26, 4, -20), (-13, 27, 22, 4, -22.5), (-14, 23, 19, 4, -28.5), (-14, 21, 17, 4, -29.2))], pan, uv=6)
    decal(v, looks.rounded((56, 12.4), 1, 2), sump, -15, 0.03)
    for x in range(-28, 29, 7):
        for s in (-1, 1):
            bolt(v, (0, 0, 0), 0.4, brass, matrix=T((x, s * 15.4, -15.95)) @ R(pi, 4, "X"))
    bolt(v, (0, 0, 0), 1.3, brass, matrix=T((-14, 0, -29.1)) @ R(pi, 4, "X"))
    for x, y, z, l in ((-14, 0.4, -30.2, 3.6), (-24, -6, -28.8, 2.4), (6, 8, -20.5, 4.5), (19, -9, -20.2, 3), (27, 12, -16, 5), (-28, -13, -16, 4)):  # drips
        v.lathe([(0.03, z - l), (0.3, z - l + 0.35), (0.36, z - l + 0.7), (0.16, z - l + 1.4), (0.07, z - l * 0.45), (0.12, z - 0.5), (0.5, z + 0.1)], oil, n=8, matrix=T((x, y, 0)))
    # the crankshaft
    z = -12.4
    v.tube([(-27.9, 0, z), (27.9, 0, z)], 1.15, alu, n=16)
    for i, x in enumerate(BORES):
        a = (0, 90, 270, 180)[i]
        turn = T((x, 0, z)) @ R(d(a), 4, "X")
        for q in (-1.7, 1.7):
            v.prism([(1.1, 2.9), (-1.1, 2.9), (-1.6, 0), (-3.0, -1.2), (-2.5, -2.4), (0, -3.1), (2.5, -2.4), (3.0, -1.2), (1.6, 0)], 0.8, steel, matrix=turn @ T((q, 0, 0)) @ R(d(90), 4, "Z"))
        v.tube([(-1.8, 0, 1.9), (1.8, 0, 1.9)], 0.8, chrome, n=14, matrix=turn)
        for s in (-1, 1):  # rods up to the cylinders
            low = turn @ Vector((s * 0.6, 0, 1.9))
            v.tube([low, (x + s * 0.6, s * 6.4, -4.2)], [0.55, 0.42], alu, n=10)
    for x in (-14, 0, 14):
        rbox(v, (x, 0, z), (1.6, 12.2, 2.0), orange, r=0.3)
        revolve(v, [(1.2, -0.95), (2.0, -0.95), (2.0, 0.95), (1.2, 0.95)], brass, n=20, matrix=T((x, 0, z)) @ UP_X)
    k.static(A + "Underside", v)


# ---------------------------------------------------------------- dressing

def headers():
    """One exhaust pipe, outwards is +x, glowing where it leaves the engine. And the big pipe that collects them"""
    v = Mesh()
    rbox(v, (0.2, 0, 0), (0.4, 4.4, 3.6), steel, r=0.12)
    for y in (-1.75, 1.75):
        bolt(v, (0, 0, 0), 0.36, brass, matrix=T((0.4, y, 0)) @ UP_X)
    path = bend([(0.3, 0, 0), (2.6, 0, 0.1), (4.9, 0, -1.4), (6.2, 0, -4.4), (6.5, 0, -8), (6.5, 0, -13)], 3)
    for (a, b), mat in zip(((0, 5), (5, 9), (9, 15)), (hot, warm, blued)):
        v.tube(path[a:b + 1], 1.2, mat, n=14)
    for i in (5, 9):
        way = (path[i + 1] - path[i - 1]).to_track_quat("Z", "Y").to_matrix().to_4x4()
        v.lathe([(1.32, -0.14), (1.38, 0), (1.32, 0.14)], brass, n=14, matrix=T(path[i]) @ way)
    k.static(A + "Header", v)
    v = Mesh()  # along x, open to +x
    v.lathe([(0.8, -26), (1.9, -24.5), (2.1, -23), (2.1, 25), (2.9, 28), (2.9, 40), (2.3, 41.5), (2.3, 44), (2.05, 44)], [blued] * 4 + [chrome] * 4 + [blued, hot], n=20, matrix=UP_X)
    for x in (24.5, 29, 39.4):
        v.lathe([(3.05 if x > 28 else 2.3, x), (3.05 if x > 28 else 2.3, x + 0.5)], brass, n=20, matrix=UP_X)
    k.static(A + "SidePipe", v)


def plug():
    """A spark plug that sticks out along +x, with its cap"""
    v = Mesh()
    v.lathe([(0.75, -0.3), (0.75, 0.3), (1.0, 0.35), (1.0, 0.95), (0.7, 1.0)], brass, n=6, matrix=UP_X)
    v.lathe([(0.55, 0.9), (0.55, 1.4), (0.66, 1.5), (0.55, 1.6), (0.66, 1.75), (0.55, 1.9), (0.5, 2.4)], white, n=12, matrix=UP_X)
    v.lathe([(0.62, 2.2), (0.7, 2.4), (0.62, 3.9), (0.42, 4.3)], red, n=12, matrix=UP_X)
    k.static(A + "Plug", v)


PLUG_X, PLUG_TILT = [x - 3.6 for x in BORES], 38
DIST = (-42, 30.9)


def ignition():
    """The distributor with a lead to every plug"""
    v, c = Mesh(), Mesh()
    here = T((*DIST, 0))
    v.lathe([(2.2, -11), (2.6, -10.5), (2.6, -6), (4.4, -4), (4.6, -0.5), (5.4, -0.2), (5.4, 0.7), (5.0, 1.0)], [brass, alu, alu, alu, alu, alu, chrome, brass, chrome], n=28, matrix=here)
    v.lathe([(5.1, 0.9), (5.1, 2.6), (4.7, 3.0), (4.5, 4.6), (3.6, 5.6), (1.6, 6.0)], red, n=28, matrix=here)
    c.lathe([(5.4, -3), (5.4, 1), (4.5, 5), (1.5, 6)], red, n=12, matrix=here)
    rbox(v, (DIST[0], 25.4, -1.9), (7, 3, 1.4), alu)
    for s in (-1, 1):  # clips
        rbox(v, (DIST[0] + s * 5.2, DIST[1], 1.6), (0.5, 1.2, 2.6), chrome)
    towers = [(3.4 * cos(d(22.5 + 45 * i)), 3.4 * sin(d(22.5 + 45 * i))) for i in range(8)]
    for x, y in [*towers, (0, 0)]:
        v.lathe([(0.95, 4), (0.8, 6.6), (0.8, 6.8)], red, n=12, matrix=here @ T((x, y, 0)))
        v.lathe([(0.62, 6.7), (0.7, 7.0), (0.55, 8.3)], crackle, n=10, matrix=here @ T((x, y, 0)))
    order = sorted(range(8), key=lambda i: towers[i][1])  # the southern ones go to the south
    plugs = [(x, s) for s in (-1, 1) for x in PLUG_X]
    for n, (i, (x, s)) in enumerate(zip(order, plugs)):
        start = Vector((DIST[0] + towers[i][0], DIST[1] + towers[i][1], 8.0))
        end = Vector((x, s * (OUT + 4.2 * cos(d(PLUG_TILT))), 1.2 + 4.2 * sin(d(PLUG_TILT))))
        spread = n % 4
        if s > 0:
            line = [start, start + Vector((0.6, 0.4, 2.2 + spread * 0.5)), (-32 + spread * 2, 30.8 + spread * 0.9, 9.4 + spread * 0.5), end + Vector((-5, 1.0 + spread * 0.4, 3.0)), end + Vector((0, 0.9, 0.9)), end]
        else:
            line = [start, start + Vector((-0.4, -0.6, 2.6 + spread * 0.5)), (-46.8 + spread * 1.1, 14, 15.5), (-46.8 + spread * 1.1, -12, 15.5), (-41 + spread * 1.5, -26, 11.5), (-29 + spread, -29.5 - spread * 0.7, 8.4), end + Vector((-4, -1.2, 2.6)), end + Vector((0, -0.9, 0.9)), end]
        v.tube(bend(line, 4), 0.27, yellow, n=6)
    k.static(A + "Ignition", v, c)


PULLEYS = (("Top", 5.0, 2.7), ("Bottom", -6.2, 3.2))  # name, height on the blower, radius


def pulley(name, r):
    """A pulley of the blower, turning around x. Spokes and bolts, so one sees it turn"""
    v = Mesh()
    v.lathe([(r + 0.35, -0.7), (r + 0.35, -0.45), (r, -0.4), (r, 1.5), (r + 0.35, 1.55), (r + 0.35, 1.8), (r * 0.6, 1.8), (r * 0.55, 1.4), (0.7, 1.4), (0.6, 2.1)], [chrome, chrome, chrome, chrome, chrome, chrome, red, red, chrome, chrome, chrome], n=28, matrix=UP_X)
    for i in range(5):
        a = 2 * pi * i / 5
        v.box((1.55, 0, r * 0.32), (0.25, 0.5, r * 0.5), chrome, matrix=R(a, 4, "X"))
        bolt(v, (0, 0, 0), 0.22, brass, matrix=T((1.82, r * 0.75 * cos(a + pi / 5), r * 0.75 * sin(a + pi / 5))) @ UP_X)
    k.decor(A + "Pulley" + name, v)


def blower():
    """The supercharger with its scoop, looks to +x. Its front is at x = 0, 0 is the height of the deck"""
    v, c = Mesh(), Mesh()
    v.loft([[(x, a, z) for x, a in rect(-20, 1.5, -h, h)] for h, z in ((5, -9), (7.6, -5.5), (8, -1.4))], crackle)
    v.loft([[(x, a * f, z) for x, a in rect(-18, -1.2, -7, 7)] for f, z in ((1, -1.5), (0.8, 0.8), (0.8, 1.6))], alu, uv=6)

    def case(w, h, x):
        return rounded_ring(w, h, min(w, h) * 0.42, x, 5.2, 5)
    v.loft([case(12.4, 7.2, -17.5), case(12.4, 7.2, -1.5)], alu, uv=6)
    for i in range(11):
        x = -16.8 + 1.45 * i
        v.loft([case(13, 7.8, x), case(13.3, 8.1, x + 0.1), case(13.3, 8.1, x + 0.4), case(13, 7.8, x + 0.5)], chrome)
    for x in (-18.2, -1.6):
        v.loft([case(13.9, 8.7, x), case(14.2, 9, x + 0.15), case(14.2, 9, x + 0.75), case(13.9, 8.7, x + 0.9)], red if x > -2 else chrome)
    for i in range(12):
        a = 2 * pi * i / 12
        bolt(v, (0, 0, 0), 0.3, brass, matrix=T((-0.72, 6.3 * cos(a), 5.2 + 3.8 * sin(a))) @ UP_X)
    # the toothed belt, its pulleys turn: decor parts, see pulley()
    loop = [(2.75 * cos(d(a)), 5.0 + 2.75 * sin(d(a))) for a in range(0, 181, 15)] + [(3.25 * cos(d(a)), -6.2 + 3.25 * sin(d(a))) for a in range(180, 361, 15)]
    outer, n = looks.inset(loop, -0.3), len(loop)
    verts = [(x, *p) for ring, x in ((loop, -0.3), (outer, -0.3), (outer, 1.4), (loop, 1.4)) for p in ring]
    v.add(verts, [(a * n + i, a * n + (i + 1) % n, (a + 1) % 4 * n + (i + 1) % n, (a + 1) % 4 * n + i) for a in range(4) for i in range(n)], rubber)
    # the bumper in front of the belt
    for z in (0.55, 1.55):
        rbox(v, (3.6, 0, z), (0.8, 15.4, 0.7), hazard, r=0.2)
    for y in (-7.2, -3.6, 0, 3.6, 7.2):
        rbox(v, (2.9, y, -0.2), (0.7, 0.7, 4.2), crackle, r=0.1)
    # carburettors and the scoop with its butterflies
    v.loft([[(x, a, z) for x, a in looks.rounded((w, l), 1, 3, -9)] for w, l, z in ((13, 10, 9.0), (13, 10, 9.7), (11, 9, 9.9), (11, 9, 11.2))], crackle)
    for y in (-3, 0, 3):
        for x in (-12, -6):
            v.lathe([(1.1, 9.6), (1.1, 11.4)], brass, n=14, matrix=T((x, y, 0)))

    def mouth(w, h, x, z):
        return rounded_ring(w, h, min(w, h) * 0.35, x, z, 5)
    v.loft([mouth(8, 1.2, -18, 12), mouth(10.5, 3.4, -15.5, 12.8), mouth(13, 5.2, -11, 13.7), mouth(14.4, 5.8, -4, 14.2), mouth(15, 6, -1.8, 14.4)], chrome)
    v.loft([mouth(14, 5.0, -2, 14.4), mouth(14, 5.0, -1.75, 14.4)], crackle)
    lip = mouth(14.5, 5.5, -1.7, 14.4)
    v.tube([*lip, lip[0], lip[1]], 0.32, chrome, n=8)
    v.tube([(-1.35, -7.2, 14.4), (-1.35, 7.2, 14.4)], 0.2, chrome, n=8)
    for y in (-4.65, 0, 4.65):
        turn = T((-1.35, y, 14.4)) @ R(d(72), 4, "Y")
        v.lathe([(2.05, -0.12), (2.15, 0), (2.05, 0.12)], red, n=28, matrix=turn)
        for q in (-0.9, 0.9):
            bolt(v, (0, q, 0.12), 0.18, chrome, matrix=turn)
        revolve(v, [(2.2, -0.2), (2.36, -0.2), (2.36, 0.2), (2.2, 0.2)], brass, n=28, matrix=T((-1.7, y, 14.4)) @ UP_X)
    c.box((-7.5, 0, 0), (23, 15.8, 4), crackle)
    c.box((-9.5, 0, 6), (18, 14, 9), alu)
    c.loft([[(x, a, z) for x, a in rect(*q)] for q, z in (((-17, -2, -6, 6), 10), ((-16, -1.7, -7.3, 7.3), 14), ((-11, -1.7, -6.6, 6.6), 17.2))], chrome)
    k.static(A + "Blower", v, c)


def radiator():
    """Behind the fan. Its front is x = 0 and looks to -x"""
    v, c = Mesh(), Mesh()
    for y in range(-14, 15, 7):
        rbox(v, (1.3, y, 5), (2.6, 6.9, 19), fins, r=0.05, uv=6)
    for z, h in ((-6, 3.6), (16, 3.6)):
        v.loft([[(1.3 + a, y, z + b) for a, b in looks.rounded((4.2, h), 1.2, 4)] for y in (-18.2, 18.2)], orange, uv=8)
        for y in (-17, -7, 7, 17):
            rbox(v, (1.3, y, z), (4.6, 0.6, h + 0.4), chrome, r=0.1)
    for s in (-1, 1):
        rbox(v, (1.3, s * 18, 5), (3.4, 1.2, 20), alu, r=0.2)
        for z in (-1, 5, 11):
            rbox(v, (1.3, s * 18.2, z), (3.8, 1.4, 0.7), brass, r=0.1)
    v.lathe([(1.4, 17.5), (1.4, 18.4), (2.1, 18.5), (2.1, 19.2), (1.5, 19.7)], chrome, n=20, matrix=T((1.3, 9, 0)))
    v.box((1.3, 9, 19.9), (0.6, 3.4, 0.6), chrome)
    for s in (-1, 1):
        x = 1.3 + s * 2.18
        letters(v, "SUMO RACING", 1.9, 0.4, cream, matrix=T((x, 0, 16)) @ R(d(90 * s), 4, "Z"))
    c.box((1.3, 0, 5), (4, 37, 25), fins)
    k.static(A + "Radiator", v, c)
    v = Mesh()  # the hoses, in arena coordinates
    top = bend([(24, -20.5, 7.6), (24.6, -20.5, 10.4), (29, -20, 13), (42, -17, 15), (56, -13, 15.6), (64.6, -12, 16)], 5)
    low = bend([(65, 13, -6), (60, 13, -8.5), (50, 15, -9), (40, 15, -8), (33, 11, -7.4)], 4)
    for line in (top, low):
        v.tube(line, 1.45, rubber, n=16)
        for i in (1, len(line) - 2, len(line) // 2):
            way = (line[i + 1] - line[i - 1]).to_track_quat("Z", "Y").to_matrix().to_4x4()
            v.lathe([(1.6, -0.35), (1.6, 0.35)], chrome, n=16, matrix=T(line[i]) @ way)
            rbox(v, (0, 1.75, 0), (0.8, 0.5, 0.5), brass, matrix=T(line[i]) @ way)
    # the dipstick next to the south bank
    v.tube(bend([(9.5, -25.6, -5), (9.5, -26.4, 3), (9.5, -26.6, 12)], 3), 0.35, alu, n=8)
    v.tube([(9.5 + 1.9 * cos(d(a)), -26.6, 13.8 + 1.9 * sin(d(a))) for a in range(-90, 271, 20)], 0.32, yellow, n=8)
    v.lathe([(0.75, 11), (0.75, 12), (0.5, 12.2)], yellow, n=12, matrix=T((9.5, -26.6, 0)))
    k.static(A + "Hoses", v)


def battery():
    """Its top is the floor, 28 x 16 m"""
    v, c = Mesh(), Mesh()
    out = looks.rounded((28, 16), 1.0, 3)
    plate(v, out, 0, 1.4, plastic, plastic, uv=6)
    c.box((0, 0, -5), (28, 16, 10), plastic)
    v.loft([[(a * f, b * f, z) for a, b in looks.rounded((27.2, 15.2), 0.8, 2)] for f, z in ((0.97, -10), (1, -9.5), (1, -1.3))], crackle)
    rbox(v, (0, 0, -1.75), (28.5, 16.5, 0.5), red, r=0.1)
    edge(v, out, closed=True, mat=yellow, gaps=[(-2.95, 2.95, -9, -7)])
    for i in range(2, 6):  # caps of the cells
        x = -11 + 4.4 * i
        decal(v, circle(1.5, 24, x, -0.6), red if i % 2 else yellow, up=0.025)
        decal(v, looks.rounded((2.1, 0.4), 0.1, 1, x, -0.6), crackle, up=0.045)
    for i in range(15):
        for s in (-1, 1):
            rbox(v, (-12.6 + 1.8 * i, s * 7.6, -5.6), (0.7, 0.5, 6.6), plastic, r=0.12)
    for s in (-1, 1):
        rbox(v, (0, s * 7.9, -5.4), (17, 0.35, 5), yellow, r=0.1)
        letters(v, "SUMO 12V", 2.3, 0.3, crackle, matrix=T((0, s * 8.08, -5.4)) @ (R(pi, 4, "Z") if s > 0 else T((0, 0, 0))))
        rbox(v, (s * 13.75, 0, -5.4), (0.35, 10, 5), yellow, r=0.1)
        letters(v, "12V", 2.6, 0.3, crackle, matrix=T((s * 13.92, 0, -5.4)) @ R(d(90 * s), 4, "Z"))
    for x, mat, sign in ((11.2, red, "+"), (0.8, blue, "-")):
        here = T((x, 5.6, 0))
        v.lathe([(1.9, -0.1), (1.9, 0.1), (1.5, 0.12)], mat, n=20, matrix=here)
        v.lathe([(1.15, 0), (1.0, 2.0), (0.85, 2.1)], alu, n=16, matrix=here)
        revolve(v, [(1.04, 0.7), (1.6, 0.7), (1.6, 1.6), (1.04, 1.6)], brass, n=16, matrix=here)
        c.lathe([(1.6, -0.2), (1.3, 2.1)], alu, n=8, matrix=here)
        letters(v, sign, 3.2, 0.12, mat, matrix=T((x - (3.6 if x > 5 else 3.4), 4.2, 0)) @ R(pi, 4, "Z") @ R(d(-90), 4, "X"))
        v.tube(bend([(0, 1.3, 1.15), (0, 3.4, 1.0), (0.4, 4.4, -2), (0.4, 3.4, -9), (-4, 0, -13), (-10, -14, -13.5), (-12 + x * 0.2, -30, -9)], 4), 0.42, mat if mat == red else crackle, n=8, matrix=here)
    k.static(A + "Battery", v, c)


def air_filter():
    v, c = Mesh(), Mesh()
    rad = 11
    v.lathe([(rad, -0.82), (rad, -0.25), (rad - 0.2, -0.02)], [chrome, chrome, chrome, gold], n=56, uv=4)
    v.add(*disk(rad - 0.21, 56, 0.0), gold, uv=4)
    v.lathe([(rad * 0.75, -5.2), (rad, -4.9), (rad, -4.3), (rad - 0.2, -4.1)], chrome, n=56)
    looks.cog(v, 5, 9.7, 10.5, 48, -4.3, -0.6, red)
    v.lathe([(3.4, -10.5), (3.8, -10), (3.8, -8), (5.5, -5.1)], alu, n=28)
    for a in range(0, 360, 60):
        v.prism([(3.5, -8.4), (9, -5.1), (4, -5.1)], 0.4, crackle, matrix=R(d(a), 4, "Z"))
    edge(v, circle(rad, 56), closed=True, gaps=[(-3.75, 3.75, 8, 12)])
    annulus(v, 8.6, 9.4, -0.1, 0.03, red, n=56)
    annulus(v, 3.2, 3.5, -0.1, 0.03, crackle, n=36)
    letters(v, "HIGH FLOW", 1.7, 0.12, red, matrix=T((0, -6.0, 0)) @ R(pi, 4, "Z") @ R(d(-90), 4, "X"))
    v.lathe([(1.7, -0.1), (1.7, 0.2), (1.3, 0.3), (1.2, 1.1), (0.7, 1.3), (0.5, 2.2)], chrome, n=20)
    for s in (-1, 1):  # the wing nut
        v.prism([(s * 0.6, 0.45), (s * 1.7, 0.9), (s * 2.3, 1.9), (s * 1.9, 2.3), (s * 0.9, 1.4)], 0.45, brass)
    c.lathe([(rad * 0.7, -5.2), (rad, -4.5), (rad, 0)], chrome, n=28)
    c.lathe([(1.6, -0.2), (1.9, 1), (1.0, 2)], chrome, n=8)
    k.static(A + "AirFilter", v, c)


def slim():
    """A millimeter is precise enough for all numbers in our models, and saves players a part of the download"""
    files = [*kit.meshes.OUT.glob(A + "*.dae"), *(f for name in ("pistons", "cam", "fan", "valve") for f in (kit.VEHICLES / ("sumo_engine_" + name)).glob("*.dae"))]
    for f in files:
        short = lambda m: f"{float(m[0]):.3f}".rstrip("0").rstrip(".")  # noqa: E731
        text = re.sub(r"(<float_array[^>]*>)([^<]*)", lambda m: m[1] + re.sub(r"[^ ]*[.e][^ ]*", short, m[2]), f.read_text(encoding="utf-8"))
        f.write_text(text, encoding="utf-8", newline="\n")
    print(f"MODELS {sum(f.stat().st_size for f in files) / 1e6:.1f} MB")


def disk(r, n, z):
    """verts and faces of a thin plate"""
    ring = circle(r, n)
    verts = [(*p, z - 0.02) for p in ring] + [(*p, z) for p in ring]
    return verts, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]


def beam(m, points, w, thick, mat, chamfer=0.12):
    """A bar along x whose top goes through points (x, z)"""
    h = w / 2
    m.loft([[(x, a, z + b) for a, b in ((-h + chamfer, 0), (-h, -chamfer), (-h, -thick + chamfer), (-h + chamfer, -thick), (h - chamfer, -thick), (h, -thick + chamfer), (h, -chamfer), (h - chamfer, 0))] for x, z in points], mat, uv=4)


LIES = 0.045  # m that a tool looks higher than the floor it lies on: as high as the bright edges, and nothing flickers


def grow(x, at, r, bar, way, p=5):
    """Half the width at x of a tool whose bar runs from a round head at x = at towards way (1 or -1): the neck widens softly"""
    round_ = max(0.0, r * r - (x - at) ** 2) ** 0.5
    return round_ if (x - at) * way < 0 else max(bar, (round_ ** p + bar ** p) ** (1 / p))


def forged(m, line, thick=0.9):
    """One piece of steel along x. line: (x, half its width, z of its top)"""
    m.loft([[(x, y, z + b) for y, b in ((-h + 0.05, 0), (-h, -0.05), (-h, -thick), (h, -thick), (h, -0.05), (h - 0.05, 0))] for x, h, z in line], tool, uv=4)


def sealant(m, line, on):
    """The red sealant that glues a tool to the floor: along the outline, where on(x) says there is a floor"""
    for s in (-1, 1):
        run = []
        for q in [*line, None]:
            if q and on(q[0]):
                run.append((q[0], s * q[1], q[2] - LIES + 0.03))
                continue
            if len(run) > 1:
                m.tube(run, 0.1, red, n=6)
            run = []


def spanner(name, points, jaw, ring, text, on):
    """A combination spanner along x, its bar goes through points (x, z of the top). jaw, ring: (middle, z) of its heads, lying on a floor.
    on(x): is there a floor below it"""
    v, c = Mesh(), Mesh()
    beam(c, points, 5.2, 0.9, tool)
    (x0, z0), (x1, z1) = points[1], points[-2]
    side = 1 if jaw[0] > ring[0] else -1  # the way the jaw looks

    def top(x):
        return LIES + z0 + (z1 - z0) * min(1, max(0, (x - x0) / (x1 - x0)))
    mouth = jaw[0] - 0.7 * side  # from here on it has two prongs
    xs = sorted([ring[0] - 4.0 * side * cos(pi * i / 24) for i in range(1, 25)] + [x0, x1] + [x0 + (x1 - x0) * i / 12 for i in range(1, 12)] + [mouth - side * q for q in (0, 0.5, 1, 1.5, 2, 2.5, 3)])
    xs = [ring[0] - 3.97 * side] + [x for x in (xs if side > 0 else xs[::-1]) if (x - ring[0]) * side > -3.95 and (mouth - x) * side >= -1e-6]
    body = [(x, min(4.0, max(0.3, grow(x, ring[0], 4.0, 2.6, side) if abs(x - ring[0]) < abs(x - jaw[0]) else grow(x, jaw[0], 4.0, 2.6, -side))), top(x)) for i, x in enumerate(xs) if i == 0 or abs(x - xs[i - 1]) > 0.02]
    forged(v, body)
    wide = body[-1][1]
    prong = [(-0.7, 0.6), (0.4, 1.6), (3.8, 1.5), (4.0, 2.2), (2.6, 3.4), (1.2, 3.85), (0.2, 4.0), (-0.7, wide)]
    for s in (-1, 1):
        plate(v, [(jaw[0] + a * side, b * s) for a, b in (prong if s * side > 0 else prong[::-1])], top(jaw[0]), 0.3, tool, tool)
    plate(v, [(ring[0] + (2.35 if i % 2 else 2.05) * cos(2 * pi * i / 24), (2.35 if i % 2 else 2.05) * sin(2 * pi * i / 24)) for i in range(24)], top(ring[0]) + 0.02, 0.1, crackle)
    annulus(v, 2.5, 2.7, top(ring[0]) - 0.1, top(ring[0]) + 0.02, red, n=40, matrix=T((ring[0], 0, 0)))
    slope = R(-np.arctan2(z1 - z0, x1 - x0), 4, "Y")
    middle, long = T(((x0 + x1) / 2, 0, (z0 + z1) / 2 + LIES)) @ slope, ((x1 - x0) ** 2 + (z1 - z0) ** 2) ** 0.5 - 1.0
    for y in (-1.95, 1.95):
        rbox(v, (0, y, 0), (long, 0.5, 0.05), red, r=0.02, matrix=middle)
    letters(v, text, 1.6, 0.05, crackle, matrix=middle @ R(d(-90), 4, "X"))
    prongs = [(jaw[0] + a * side, b, top(jaw[0])) for a, b in prong[::-1][:-3]]
    sealant(v, [(ring[0] - 4.0 * side, 0, top(ring[0]))] + body + prongs[1:], on)
    for x, z in (jaw, ring):
        c.lathe([(4.1, z - 0.3), (3.9, z)], tool, n=16, matrix=T((x, 0, 0)))
    k.static(name, v, c)


def ratchet():
    """A socket wrench along x: from the west deck (x < 0) to the air filter"""
    v, c = Mesh(), Mesh()
    beam(c, [(-4.2, -0.25), (-3.9, 0.008), (8.5, 0.008)], 5.2, 0.85, tool)
    c.lathe([(3.7, -0.3), (3.7, -0.02), (3.5, 0.014)], tool, n=12, matrix=T((10.2, 0, 0)))
    xs = [-4.2 + 1.4 * (1 - cos(pi / 2 * i / 6)) for i in range(7)] + [-2 + i for i in range(8)] + [10.2 - 3.7 * cos(pi * i / 24) for i in range(3, 25)]
    line = [(x, max(0.3, 1.2 + (1.96 - min(1.4, -2.8 - x) ** 2) ** 0.5 if x < -2.8 else grow(x, 10.2, 3.7, 2.6, -1)), LIES) for x in sorted(xs)]
    forged(v, line, 0.85)
    decal(v, circle(2.6, 32, 10.2), red, LIES, 0.02)
    decal(v, circle(1.3, 6, 10.2), tool, LIES, 0.04)
    for i in range(8):
        rbox(v, (-2.4 + 1.1 * i, 0, LIES - 0.03), (0.5, 4.2, 0.1), red if i % 2 else rubber, r=0.03)
    out = 19 - 11  # x of the edge of the air filter on the middle line, it is round: the outline crosses it a little further
    sealant(v, [(-4.2, 0, LIES)] + line + [(13.9, 0, LIES)], lambda x: x < 0 or x > out + 0.5)
    k.static(A + "Ratchet", v, c)


def chain():
    """The timing chain as a bridge along x, 16 m"""
    v, c = Mesh(), Mesh()
    c.box((8, 0, -0.5), (16.0, 5.7, 1), steel)
    for i in range(9):
        v.tube([(2 * i, -2.95, -0.6), (2 * i, 2.95, -0.6)], 0.42, chrome, n=12)
    for i in range(8):
        x = 2 * i + 1
        rbox(v, (x, 0, -0.16), (1.75, 4.6, 0.32), brass if i % 2 else steel, r=0.08)
        rbox(v, (x, 0, -0.02), (1.1, 1.0, 0.08), yellow, r=0.03)
        for s in (-1, 1):
            y = s * (2.72 if i % 2 else 2.44)
            link = [(a, b) for a, b in looks.rounded((3.1, 1.3), 0.64, 4)]
            v.prism(link, 0.24, brass if i % 2 else blued, matrix=T((x, y, -0.55)))
    for x in (0, 16):  # the plates that hold both ends to their floor
        s = 1 if x else -1
        v.loft([[(x + s * a, y, z) for y, z in ((-2.9, h), (2.9, h), (2.9, -0.2), (-2.9, -0.2))] for a, h in ((-0.75, 0.0), (-0.6, 0.045), (0.75, 0.045), (0.95, -0.01))], tool, uv=4)
        for y in (-2.1, -0.7, 0.7, 2.1):
            v.lathe([(0.24, 0.02), (0.24, 0.06), (0.17, 0.07)], brass, n=6, matrix=T((x + s * 0.3, y, 0)))
    k.static(A + "Chain", v, c)


def bearings():
    """What the camshaft turns in, on the walls of the pit"""
    v = Mesh()
    for s in (-1, 1):
        turn = T((CAM_X, s * PIT, CAM_Z)) @ R(d(90 * s), 4, "X")
        v.lathe([(2.6, -0.2), (2.6, 0.13)], brass, n=28, matrix=turn)
        for a in range(0, 360, 45):
            bolt(v, (3.3 * cos(d(a)), 3.3 * sin(d(a)), 0), 0.25, chrome, matrix=turn)
        v.lathe([(1.2, 0.1), (1.2, 0.6)], chrome, n=16, matrix=turn)
        for x in (-6.3, 6.3):  # warning blocks beside the crossing
            decal(v, looks.rounded((1.2, 3.4), 0.3, 2, CAM_X + x * 0.62, s * 7.9), hazard, up=0.03)
        decal(v, looks.rounded((5.6, 1.0), 0.3, 2, CAM_X, s * 7.4), yellow, up=0.03)
    k.static(A + "Bearings", v)
    k.static(A + "CamCradle", *kit.cradle(CAM_R, PIT - CAM_L / 2, alu, hazard, length=3.9))


# ---------------------------------------------------------------- the moving parts

def piston():
    """Two pistons of a bank that fire together, 28 m apart along y, crowns to +x at x = 0"""
    v, c = Mesh(), Mesh()
    for y in (-14, 14):
        turn = T((0, y, 0)) @ UP_X
        r = 1.65
        v.lathe([(1.5, -3.55), (r, -3.5), (r, -1.62), (1.5, -1.6), (1.5, -1.42), (r, -1.4), (r, -1.22), (1.5, -1.2), (1.5, -1.02), (r, -1.0), (r, -0.82), (1.5, -0.8), (1.5, -0.62), (r, -0.6), (r, -0.3), (1.5, -0.06), (1.3, 0)],
                [crackle, alu, crackle, crackle, brass, brass, brass, crackle, brass, brass, brass, crackle, alu, alu, red, red, steel, alu], n=28, matrix=turn)
        # the crown: two pockets for the valves and a dish
        v.lathe([(1.2, -0.1), (1.2, 0.03)], alu, n=24, matrix=turn)
        for q in (-0.5, 0.5):
            v.lathe([(0.46, -0.05), (0.46, 0.05)], crackle, n=16, matrix=T((0, y + q, 0.35)) @ UP_X)
        v.lathe([(0.2, -0.05), (0.2, 0.07)], hot, n=10, matrix=T((0, y, -0.5)) @ UP_X)
        # graphite pads, wrist pin
        for s in (-1, 1):
            v.lathe([(0.62, 1.55), (0.62, 1.72), (0.4, 1.74)], chrome, n=16, matrix=T((-2.55, y, 0)) @ R(d(-90 * s), 4, "X"))
        # the rod: an I-beam
        rbox(v, (-5.1, y, 0), (3.5, 0.7, 2.0), red, r=0.1)
        for s in (-1, 1):
            rbox(v, (-5.1, y, s * 0.93), (3.5, 1.7, 0.42), chrome, r=0.1)
        v.lathe([(1.15, -6.9), (1.2, -6.8), (1.2, -6.3), (1.1, -6.2)], steel, n=16, matrix=turn)
        c.lathe([(1.1, -LONG), (1.1, -4.6), (r, -3.5), (r, -1.9), (r, -0.3), (1.3, 0)], alu, n=10, matrix=turn)
    k.prop("sumo_engine_pistons", "Engine pistons", v, c, friction=0.3)


def camshaft():
    """Along x, with two lobes that are out on opposite sides"""
    stations = [(-CAM_L / 2, 0, 0), (-3.9, 1, 0), (-2.2, 1, 0), (-0.8, 0, 0), (0.8, 0, 180), (2.2, 1, 180), (3.9, 1, 180), (CAM_L / 2, 0, 180)]
    solid = [s for s in stations if s[0] != 0.8]  # the two in the middle are round, one will do

    def ring(x, high, at_, n):
        out = []
        for i in range(n):
            a = 2 * pi * i / n
            off = abs((a - d(at_) + pi) % (2 * pi) - pi)
            r = CAM_R + high * LOBE * (0.5 + 0.5 * cos(min(pi, off / d(100) * pi)))
            out.append((x, r * sin(a), r * cos(a)))
        return out
    v, c = Mesh(), Mesh()
    c.loft([[(p[0], p[1] * 1.0031, p[2] * 1.0031) for p in ring(*s, 28)] for s in solid], steel)
    n = 42
    x = [s[0] for s in stations]
    for i, (a, b) in enumerate(zip(stations, stations[1:])):
        colors = {1: [steel], 5: [steel], 0: [alu, alu, alu, crackle], 6: [alu, alu, alu, crackle], 3: [brass, brass, brass, crackle]}.get(i, [copper])
        names = [colors[q * 8 // n % len(colors)] for q in range(n)]  # stripes along the shaft show how fast it turns
        if i in (1, 5):  # the high side of a lobe
            names = [hazard if abs((q + 0.5) / n * 360 - (360 if i == 1 and q > n / 2 else a[2])) < 48 else steel for q in range(n)]
        v.loft([ring(*a, n), ring(*b, n)], names, uv=2)
        if i:
            inner = [[(p[0], p[1] * 1.004, p[2] * 1.004) for p in ring(a[0] + e, a[1], a[2], n)] for e in (-0.09, 0.09)]
            v.loft(inner, crackle)
    for s in (-1, 1):
        v.lathe([(3.4, CAM_L / 2 - 0.02), (3.4, CAM_L / 2 + 0.05), (2.2, CAM_L / 2 + 0.06)], crackle, n=24, matrix=UP_X if s > 0 else UP_X @ R(pi, 4, "X"))
    k.prop("sumo_engine_cam", "Engine camshaft", v, c, ground="asphalt_wet", friction=0.6, rolls=True)


def fan():
    """Turns counterclockwise. Its blades lag behind towards their tips, so they push outwards"""
    v, c = Mesh(), Mesh()
    v.lathe([(2.5, 0.32), (2.6, 0.5), (2.6, 1.3), (2.2, 1.7), (1.3, 2.0)], [red, chrome, red, chrome, steel, chrome], n=30)
    v.lathe([(1.2, 1.9), (1.2, 2.6), (0.9, 2.9), (0.4, 3.0)], chrome, n=20)
    for i in range(6):
        bolt(v, (1.75 * cos(d(60 * i)), 1.75 * sin(d(60 * i)), 1.8), 0.26, brass)
    c.lathe([(2.6, 0.32), (2.6, 1.6)], steel, n=10)
    LAG = ((2.3, 0.0, 0.55), (4.8, 0.35, 0.95), (7.3, 1.35, 1.1), (9.9, 3.1, 0.95))  # distance, how far behind, half as wide

    def sections(rows, low, high, lean=0.0, grow=0.0):
        out = []
        for x, lag, w in rows:
            slope = 0.12 + 0.07 * (x - 2.3)
            a = Vector((sin(slope), cos(slope), 0))
            p = Vector((x, -lag, 0))
            w = w + grow
            out.append([tuple(p + a * q * w + Vector((0, 0, z))) for q, z in ((-1, low), (-1, high - lean), (-0.55, high), (0.7, high), (1, high - 0.2), (1, low))])
        return out

    def finer(rows, n=4):
        return [tuple(p) for p in bend([Vector(r) for r in rows], n)]
    fine = finer(LAG)
    for i in range(5):
        turn = R(d(72 * i), 4, "Z")
        body = [r for r in fine if r[0] < 8.7]
        v.loft(sections(body, 0.5, 1.25, 0.45), alu, matrix=turn, uv=3)
        tip = [r for r in fine if r[0] > 7.9]
        v.loft(sections(tip, 0.36, 1.42, 0.2, 0.1), hazard, matrix=turn, uv=3)
        for r in (fine[2], fine[5]):  # ribs and rivets
            v.loft(sections([(r[0] - 0.14, r[1], r[2]), (r[0] + 0.14, r[1] + 0.03, r[2])], 0.45, 1.32, 0.45, 0.05), red, matrix=turn)
        front = [Vector((x + sin(0.12 + 0.07 * (x - 2.3)) * w, -lag + cos(0.12 + 0.07 * (x - 2.3)) * w, 0.8)) for x, lag, w in body]
        v.tube(front, 0.2, red, n=6, matrix=turn)  # a rubber lip on the side that hits
        c.loft([[s[0], s[2], s[3], s[5]] for s in sections([(2.3, 0, 0.6), *LAG[1:3], (9.95, 3.1, 1.05)], 0.36, 1.35)], alu, matrix=turn)
    k.prop("sumo_engine_fan", "Engine fan", v, c, ground="rubber", friction=0.4)


def valve():
    """The lift: a valve on its spring. So deep that nothing gets under it"""
    v, c = Mesh(), Mesh()
    v.lathe([(1.2, -1.7), (2.6, -1.2), (3.35, -0.75), (3.55, -0.5), (3.55, -0.12), (3.45, 0)], [steel, steel, brass, copper, chrome, chrome, steel, perl], n=40, uv=4)
    annulus(v, 2.85, 3.25, -0.1, 0.02, yellow, n=40)
    v.lathe([(1.1, -0.05), (1.1, 0.03)], red, n=24)
    for a in (0, 90, 180, 270):
        turn = R(d(a), 4, "Z")
        for q in (1.45, 2.05):
            plate(v, [(q, -0.5), (q + 0.35, -0.5), (q + 0.7, 0), (q + 0.35, 0.5), (q, 0.5), (q + 0.35, 0)], 0.02, 0.1, crackle, matrix=turn)
    v.lathe([(2.9, -5.8), (3.3, -5.6), (3.3, -5.2), (2.6, -5.1), (2.6, -1.1)], [chrome, chrome, crackle, crackle, crackle, crackle], n=28)
    spring(v, (0, 0, -5.0), 2.98, 3.8, 4, mat=red, wire=0.33, n=8, steps=20)
    v.lathe([(0.7, -9.5), (0.7, -5.7)], chrome, n=14)
    c.lathe([(1.4, -5.8), (3.4, -5.8), (3.55, -1.9), (3.55, 0), (1.3, 0)], steel, n=24)
    k.prop("sumo_engine_valve", "Engine valve", v, c, ground="asphalt", friction=0.9)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=9.5)
    for name in ("Block", "BankNorth", "BankSouth"):
        a.put(A + name, 0, 0)
    for name in ("Underside", "Hoses", "Bearings"):
        a.put(A + name, 0, 0, solid=False)
    a.put(A + "Ignition", 0, 0)
    for s in (-1, 1):
        a.put(A + "CamCradle", CAM_X, s * PIT, turn=90 * s)
    a.put(A + "Blower", -54, 0)
    a.put(A + "Radiator", 64, 0)
    a.put(A + "Battery", *BATTERY)
    a.put(A + "AirFilter", *FILTER)
    a.put(A + "Spanner", -14, 0, turn=90)
    a.put(A + "SpannerRamp", RAMP_X, OUT, turn=90)
    a.put(A + "Ratchet", FILTER[0], -OUT, turn=-90)
    a.put(A + "Chain", BATTERY[0], OUT, turn=90)
    for s in (-1, 1):
        for x, p in zip(BORES, PLUG_X):
            a.put(A + "Header", x, s * OUT, 1.0, turn=90 * s, solid=False)
            a.put(A + "Plug", p, s * OUT, 1.2, turn=90 * s, tilt=PLUG_TILT, solid=False)
        a.put(A + "SidePipe", 0 if s < 0 else 8, s * (OUT + 6.5), -13, turn=0 if s < 0 else 180, solid=False)

    for x, y, z in ((-39, 0, 0), (-45, 19, 0), (0, 11, 0), (0, -11, 0), (14, -11.5, 0), (54, -4, 0), (32.5, -18, 0), (32.5, 16, 0), (33, 47, 0), (-44.5, -46, 0), (12, 20.5, HEAD), (-15, 20.5, HEAD)):
        a.goal(x, y, z)
    for x, y, facing in ((-45.5, -20, 0), (-45.5, -13, 0), (-45.5, -5.5, 0), (-45.5, 5.5, 0), (-44, 13, 0), (-34, -20, 90), (-34, -12, 0), (-33, 11, 0),
                         (-46.5, -39, 60), (-33.5, -39, 120), (-34, -49, 100), (45.5, 47.2, 190), (29, 46, 300), (38.5, 43.6, 190), (31.5, 21, 270), (31.5, -13, 90), (31, -21, 90)):
        a.spawn(x, y, facing)

    warm_, white_, fire, blue_ = (1, 0.82, 0.6), (1, 0.95, 0.88), (1, 0.4, 0.1), (0.5, 0.7, 1)
    for x, y, z, color, bright, radius in (
            (-40, -14, 13, warm_, 10, 42), (-40, 14, 13, warm_, 10, 42), (-14, 0, 12, white_, 10, 42), (14, 0, 12, white_, 10, 42), (33, 14, 12, warm_, 10, 40),
            (33, -14, 12, warm_, 10, 40), (50, 0, 11, white_, 9, 36), (33, 50, 12, blue_, 10, 40), (-40, -46, 12, blue_, 10, 40), (0, 24, 14, white_, 9, 38),
            (-46, 0, 20, blue_, 9, 34), (0, -34, 6, fire, 10, 40), (0, 36, 2, fire, 9, 38), (-7, 0, -5, fire, 12, 30), (18, 0, -6, fire, 12, 30),
            (-14, 0, -34, blue_, 10, 40), (30, -32, 16, warm_, 9, 40)):
        a.light(x, y, z, color, bright, radius)
    return a


floors()
bank(1)
bank(-1)
underside()
headers()
plug()
ignition()
blower()
for name, z, r in PULLEYS:
    pulley(name, r)
radiator()
battery()
air_filter()
spanner(A + "Spanner", [(-7.2, -0.2), (-6.9, 0.014), (6.9, 0.014), (7.2, -0.2)], (10.2, 0.008), (-10.2, 0.008), "SUMO TOOLS", lambda x: abs(x) > PIT)
spanner(A + "SpannerRamp", [(-1.6, HEAD + 0.014), (0.0, HEAD + 0.014), (19.0, 0.014), (20.2, -0.3)], (-4.2, HEAD + 0.008), (22.6, 0.008), "HEAVY DUTY", lambda x: x < 0 or x > 18.9)
ratchet()
chain()
bearings()
piston()
camshaft()
fan()
valve()

beat = dict(wait=3.6, warn=1.1, out=0.95, hold=0.5, back=1.85)  # 8 s
parts = []
for n, (s, x) in enumerate(((1, -7), (-1, 7), (1, 7), (-1, -7))):  # every 2 s two of the eight fire, on the other side each time
    parts.append(dict(type="punch", model="sumo_engine_pistons", position=kit.world(x, s * (WALL + 0.15), AXIS), heading=-90 * s, travel=TRAVEL, windup=0.4,
                      phase=(8 - 2 * n) % 8, warnSound="steam", hitSound="punch", reach=17, **beat))
for name, z, r in PULLEYS:  # the belt runs over both, so the smaller one turns faster
    parts.append(kit.decor(A + "Pulley" + name, type="roll", position=kit.world(-54, 0, z), heading=0, startAngle=0, speedStart=1.1 * 3.2 / r, speedEnd=1.1 * 3.2 / r, speedUpTime=60))
parts += [
    dict(type="roll", model="sumo_engine_cam", position=kit.world(CAM_X, 0, CAM_Z), heading=90, startAngle=0, speedStart=0.28, speedEnd=0.42, speedUpTime=120, reach=8),
    dict(type="turntable", model="sumo_engine_fan", position=kit.world(*FAN, 0), startAngle=0, speedStart=0.48, speedEnd=0.85, speedUpTime=120, reach=11),
    dict(type="lift", model="sumo_engine_valve", position=kit.world(*VALVE, 0), travel=HEAD, wait=2.5, move=5.0, phase=0, reach=4),
]
k.save(arena(), parts, safezone=45, environment={"theme": "sunset"})
slim()
