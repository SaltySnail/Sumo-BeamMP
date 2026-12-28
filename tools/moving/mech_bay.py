"""Makes the arena MechBay: a giant robot lies on its back in a repair gantry, half awake, and the cars fight on it.

Run from the repo root: blender -b --factory-startup --python tools/moving/mech_bay.py

    G = = = = H = = = = G      H  head with the visor          G  gantry walkways, 8 m wide, with bridges to the head, both thumbs and
    G         |         G      C  chest, O the reactor            both feet: the long way around, without any moving part
    G  P = C C C C = P  G      P  shoulders                    Everything is at 0, only the foot and shin of the right leg are at 2
    G  |   C O O C   s  G      s  left arm, slides sideways
    G  |   C C C C   s  G      r  the waist, the ram crosses it
    G= f      r<<<   F =G      f  right hand, closes     F  left hand, only blinks
    G      V V V V V    G      V  pelvis
    G      k       |    G      k  right knee, a lift between thigh and shin
    G      |       |    G      the left leg is always whole
    G = = T T = = T T = G      T  feet
(It lies on its back: its right side is on the left.) Five moving parts:
    reactor  (turntable) in the chest, carries cars around
    hand     (snap) the fingers wind up, then close over the palm: whoever is under them is out. The goal lies right beside their reach
    arm      (slide) out of its joint, shifts sideways on two rails: the short way from the left shoulder to the left hand. Both ends stay
             at the floors all the time, only the open sides come and go
    knee     (lift) from the thigh up to the shin, and back
    ram      (punch) a repair arm with a plasma torch strikes across the waist, off its open side
Decor: a ring of light that scans the head, welding arms, a crane, drones, beacons, pistons in the joints, blinking fingertips, traffic.
"""
import sys
from math import atan2, ceil, cos, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import neon  # noqa: E402
from kit import Mesh, R, T, Vector  # noqa: E402
from looks import rbox  # noqa: E402
from neon import COLORS, DOCK, LAP, danger, deck, rect, road  # noqa: E402

c = neon.City("MechBay")
A = "MechBay_"
m = c.m
m["visor"] = c.material("visor", (0.02, 0.4, 0.55), rough=0.2, glow=(0.01, 0.42, 0.6))
m["shell"] = c.material("shell", (0.62, 0.65, 0.7), "mv_neon_panel.png", "mv_neon_panel_nm.png", rough=0.45, metal=0.1)  # the armour one drives on

CORE, CORE_R, GAP = (0.0, 15.0), 8.0, 0.06  # the reactor, m one sees between it and the chest
ARM = 31.0  # x of the shoulders, arms and hands
LEG = 13.0  # x of the legs
RAISED = 2.0  # the right shin and foot
KNEE = (-38.0, -29.0)  # y between which the lift goes
ELBOW = (-6.0, 14.5)  # y between which the left arm slides
FOREARM, SHIFT = 8.0, 5.0  # m, its width and how far it goes: together the width of the shoulder and the palm, so its ends never leave them
PALM_END = -22.1  # y of the palms, their floor goes on under the knuckles
KNUCKLES = -20.25  # y where those begin
WALK = (43.0, 51.0)  # x of the walkways
WAIST = (-8.0, 0.0)  # y of the open waist
HINGE = (-21.0, 0.9)  # y, z of the knuckles
FINGER = 8.7  # m, its reach from there
RAM = 6.2  # x of the front of the ram at rest
STROKE = 11.7


def mirror(outline):
    return [(-x, y) for x, y in reversed(outline)]


def chamfer(x0, x1, y0, y1, r):
    return [(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r), (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)]


def scaled(outline, f):
    x, y = (sum(p[i] for p in outline) / len(outline) for i in (0, 1))
    return [(x + (p[0] - x) * f, y + (p[1] - y) * f) for p in outline]


CHEST = [(-12, 0), (12, 0), (13.5, 8), (17, 15), (17, 27), (12, 30), (-12, 30), (-17, 27), (-17, 15), (-13.5, 8)]
HEAD = [(-6, 35), (6, 35), (9, 40), (9, 51), (6, 55.5), (-6, 55.5), (-9, 51), (-9, 40)]
PELVIS = [(-17, -21), (17, -21), (19.5, -18), (19.5, -11), (16, -8), (-16, -8), (-19.5, -11), (-19.5, -18)]
WALKWAY = [(43, -56), (51, -56), (51, -42), (55.5, -38), (55.5, -28), (51, -24), (51, 12), (56, 16), (56, 30), (51, 34), (51, 49.5), (43, 49.5)]


# ---------------------------------------------------------------- shapes

def paint(v, outline, mat, z=0.0, up=0.012, uv=4.0):
    looks.plate(v, outline, z + up, 0.05, m[mat], uv=uv)


def write_flat(v, text, x, y, size, mat, z=0.0, turn=0.0):
    looks.letters(v, text, size, 0.05, m[mat], T((x, y, z - 0.013)) @ R(radians(turn), 4, "Z") @ R(radians(-90), 4, "X"))


def hull(v, outline, top, low, belly="shell"):
    """What hangs under a piece of armour: a dark seam with a line of light, a belly, a frame"""
    looks.plate(v, scaled(outline, 0.95), top + 0.05, 0.5, m["dark"])
    looks.plate(v, scaled(outline, 0.965), top - 0.12, 0.14, m["cyan"])
    bottom = [scaled(outline, f) for f in (1.0, 0.97, 0.74, 0.62)]
    z = [top - 0.42, top - 0.42 - (top - low) * 0.35, low + 0.5, low]
    v.loft([[(*p, h) for p in ring] for ring, h in list(zip(bottom, z))[::-1]], m[belly], uv=4.0)
    looks.plate(v, scaled(outline, 0.45), low + 0.05, 0.9, m["dark"])


def body(v, s, outline, top=0.0, low=-5.0, belly="shell", deep=1.7):
    """A piece of the robot: armour to drive on with a shining edge. deep: of its solid side, below the top"""
    deck(c, v, s, outline, top, deep, "shell", side="shell", ribs=False)
    hull(v, outline, top - 1.7, top + low, belly)


def holed(v, outline, x, y, r, top, deep, mats, width=0.35, band=0.3):
    """A floor with a round hole. mats: floor, side, trim or None (then it is collision)"""
    angles = {round(2 * pi * i / 72, 5) for i in range(72)} | {round(atan2(q - y, p - x) % (2 * pi), 5) for p, q in outline}
    angles = sorted(angles)
    angles = [a for i, a in enumerate(angles) if i == 0 or a - angles[i - 1] > 0.004]
    edge = []
    for a in angles:
        dx, dy = cos(a), sin(a)
        for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
            ex, ey = bx - ax, by - ay
            det = dx * -ey + dy * ex
            if abs(det) < 1e-9:
                continue
            t, u = ((ax - x) * -ey + (ay - y) * ex) / det, (dx * (ay - y) - dy * (ax - x)) / det
            if t > 0 and -1e-4 <= u <= 1 + 1e-4:
                edge.append((x + dx * t, y + dy * t))
                break
    assert len(edge) == len(angles)
    inner = lambda q: [(x + q * cos(a), y + q * sin(a)) for a in angles]  # noqa: E731
    floor, side, trim = mats
    if trim:
        rings = [(inner(r), top - deep), (edge, top - deep), (edge, top - band), (edge, top), (looks.inset(edge, width), top), (inner(r + width), top), (inner(r), top)]
        names = [side, side, trim, trim, floor, trim, side]
    else:
        rings, names = [(inner(r), top - deep), (edge, top - deep), (edge, top), (inner(r), top)], [floor] * 4
    n = len(angles)
    verts = [(*p, z) for ring, z in rings for p in ring]
    faces, used = [], []
    for k in range(len(rings)):
        j = (k + 1) % len(rings)
        for i in range(n):
            q = (i + 1) % n
            faces.append((k * n + i, k * n + q, j * n + q, j * n + i))
            used.append(names[k])
    v.add(verts, faces, used, uv=6.0)


def truss(v, a, b, wide, mat, r=0.16, step=None):
    """A lattice girder between two points"""
    a, b = Vector(a), Vector(b)
    turn = T(a) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    long, w = (b - a).length, wide / 2
    count = max(1, round(long / (step or wide * 1.2)))
    corners = [(-w, -w), (w, -w), (w, w), (-w, w)]
    for x, y in corners:
        v.box((x, y, long / 2), (r * 2, r * 2, long), m[mat], matrix=turn)
    for i in range(count):
        z0, z1 = long * i / count, long * (i + 1) / count
        for k in range(4):
            p, q = corners[k], corners[(k + 1) % 4]
            v.tube([(*(p if i % 2 else q), z0), (*(q if i % 2 else p), z1)], r * 0.7, m[mat], n=4, matrix=turn)


def cables(v, a, b, count, sag, spread, r=0.13, seed=0):
    """A bundle of loose cables from a to b, spread m apart sideways"""
    a, b = Vector(a), Vector(b)
    side = Vector((-(b - a).y, (b - a).x, 0)).normalized()
    for i in range(count):
        k = i - (count - 1) / 2
        looks.rope(v, a + side * k * spread + Vector((0, 0, -0.15 * ((i + seed) % 3))), b + side * k * spread * 0.8, sag * (0.7 + 0.25 * ((i * 2 + seed) % 4)), r * (1 + 0.5 * ((i + seed) % 2)),
                   m[("rubber", "orange", "rubber", "teal")[(i + seed) % 4]], parts=7)


def joint(v, p, axis, long, r):
    """A dark round joint with rings of light, around p"""
    at = T(p) @ (R(pi / 2, 4, "Y") if axis == "x" else R(pi / 2, 4, "X"))
    h = long / 2
    v.lathe([(r * 0.8, -h), (r, -h + 0.2), (r, h - 0.2), (r * 0.8, h)], m["dark"], n=24, matrix=at)
    for s in (-1, 1):
        v.lathe([(r * 0.55, s * h - 0.06), (r * 0.55, s * h + 0.06)], m["cyan"], n=20, matrix=at)
        v.lathe([(r * 0.4, s * h - 0.12), (r * 0.4, s * h + 0.12)], m["steel"], n=20, matrix=at)
        v.lathe([(r + 0.05, s * h * 0.6 - 0.1), (r + 0.05, s * h * 0.6 + 0.1)], m["orange"], n=24, matrix=at)


def bolts(v, points, z=0.0):
    for x, y in points:
        v.lathe([(0.16, z - 0.03), (0.16, z + 0.006), (0.12, z + 0.011)], m["steel"], n=6, matrix=T((x, y, 0)))


# ---------------------------------------------------------------- the robot, what stands still

def head():
    v, s = Mesh(), Mesh()
    body(v, s, HEAD, low=-7.5)
    # the face: helmet lines, the visor, a grille for a mouth
    paint(v, [(-8.1, 42.4), (-6.6, 41.3), (-1.5, 41.3), (0, 42.2), (1.5, 41.3), (6.6, 41.3), (8.1, 42.4), (8.1, 46.6), (6.9, 47.6), (-6.9, 47.6), (-8.1, 46.6)], "black")
    paint(v, [(-7.8, 42.6), (-6.4, 41.7), (-1.6, 41.7), (0, 42.6), (1.6, 41.7), (6.4, 41.7), (7.8, 42.6), (7.8, 46.4), (6.7, 47.3), (-6.7, 47.3), (-7.8, 46.4)], "visor", up=0.0175)
    for q in (-1, 1):  # its eyes, awake
        paint(v, [(q * 4.2 + x, 44.4 + y) for x, y in ((-2.2, -0.45), (2.2, -0.45), (2.2 if q < 0 else 1.6, 0.45), (-1.6 if q < 0 else -2.2, 0.45))], "white", up=0.023)
        paint(v, [(q * 3.0 - 0.9, 48.6), (q * 3.0 + 0.9, 48.6), (q * 2.6 + 0.8, 54.9), (q * 2.6 - 0.8, 54.9)], "orange")
        paint(v, [(p[0], p[1]) for p in ([(-7.9, 40.3), (-5.4, 36.0), (-3.6, 36.0), (-5.6, 40.3)] if q < 0 else [(5.6, 40.3), (3.6, 36.0), (5.4, 36.0), (7.9, 40.3)])], "orange")
        # an aerial beside the crown, on an arm from below: 4 m from the head and from the bridge
        at = T((q * 13.4, 55.0, -2.4)) @ R(radians(q * 24), 4, "Y")
        for mesh, name in ((v, "shell"), (s, "shell")):
            mesh.loft([[(x, y, z) for x, y in ((-w, -l), (w, -l), (w, l), (-w, l))] for w, l, z in ((0.45, 1.7, 0), (0.4, 1.5, 4.0), (0.15, 0.5, 10.0))], m[name], matrix=at)
        v.box((q * 0.46, 0, 3), (0.1, 0.35, 5.5), m["orange"], matrix=at)
        v.ball((0, 0, 10.1), 0.3, m["red"], n=8, matrix=at)
        rbox(v, (q * 13.4, 55.0, -2.9), (2.2, 4.0, 1.2), m["dark"], r=0.2)
        truss(v, (q * 5.5, 50.5, -3.6), (q * 13.2, 54.9, -3.1), 0.9, "steel", 0.1)
        v.lathe([(2.6, 8.7), (2.6, 9.9), (2.0, 10.5)], [m["dark"], m["orange"], m["orange"], m["steel"]], n=20, matrix=T((0, 45, -3.6)) @ R(pi / 2 * q, 4, "Y"))  # ears, under the bridges
    for i in range(5):
        paint(v, rect(-2.2 + 0.24 * abs(i - 2), 2.2 - 0.24 * abs(i - 2), 38.0 + 0.55 * i, 38.25 + 0.55 * i), "dark")
    bolts(v, [(q * x, y) for q in (-1, 1) for x, y in ((8.1, 49.6), (8.1, 40.6), (5.4, 54.4), (6.5, 38.0))])
    c.static(A + "Head", v, s)


def chest():
    v, s = Mesh(), Mesh()
    holed(v, CHEST, *CORE, CORE_R + GAP, 0, 1.75, (m["shell"], m["shell"], m["cyan"]))
    holed(s, CHEST, *CORE, CORE_R + GAP, 0, 1.75, (m["shell"], None, None))
    hull(v, CHEST, -1.7, -8.0)
    v.lathe([(7.0, -1.68), (6.8, -1.55)], m["violet"], n=40, matrix=T((*CORE, 0)))  # the glow under the reactor
    for q in (-1, 1):
        flip = (lambda o: o) if q > 0 else mirror
        paint(v, flip([(9.6, 21.2), (15.6, 16.2), (16.2, 26.4), (11.6, 29.2), (4.6, 29.2), (4.6, 25.4)]), "orange")  # breast plates
        paint(v, flip([(10.7, 1.0), (11.2, 1.0), (12.6, 8.0), (11.9, 8.0)]), "orange")
        for i in range(3):  # its ribs
            paint(v, flip([(6.2 + 1.3 * i, 1.4 + 1.5 * i), (9.9 + 0.3 * i, 1.4 + 1.5 * i), (10.1 + 0.3 * i, 2.1 + 1.5 * i), (6.9 + 1.3 * i, 2.1 + 1.5 * i)]), "dark")
        paint(v, flip([(12.2, 12.2), (14.6, 13.2), (14.8, 14.4), (12.4, 13.8)]), "cyan")
        bolts(v, [(q * x, y) for x, y in ((3.6, 28.6), (12.8, 9.8), (11, 0.9), (16.2, 15.4), (3.6, 25.8), (8.8, 21.4))])
        v.tube([(q * 15.5, 28.6, -2.8), (q * 19.5, 30.5, -3.0), (q * 20.5, 28.5, -5.0), (q * 15, 24, -6.0)], 0.4, m["rubber"], n=8)
        for i in range(3):  # vents in its side
            v.box((q * (15.1 + 0.55 * i), 10.2 + 1.6 * i, -1.0), (0.9, 1.0, 0.5), m["dark"], matrix=T((0, 0, -0.1)))
    write_flat(v, "07", -11.3, 25.0, 1.9, "black", 0.012)
    c.static(A + "Chest", v, s)


def joints():
    """Neck, waist, shoulders and hips: dark joints with light, cables, and the roads over them"""
    v, s = Mesh(), Mesh()
    road(c, v, s, (0, 30, 0), (0, 35, 0), 8)
    road(c, v, s, (0, WAIST[0], 0), (0, WAIST[1], 0), 10)
    for i in range(4):  # vertebrae under the waist
        joint(v, (0, WAIST[0] + 1 + 2 * i, -2.4), "x", 7.0, 0.85)
    for i in range(2):
        joint(v, (0, 31.6 + 1.9 * i, -2.4), "x", 5.6, 0.9)
    for q in (-1, 1):
        road(c, v, s, (q * 17, 21, 0), (q * (ARM - 6.5), 21, 0), 8)
        joint(v, (q * 20.8, 21, -2.7), "x", 6.4, 1.7)
        cables(v, (q * 16, 26, -1.3), (q * 25.5, 26, -1.3), 3, 1.6, 0.45, seed=q + 1)
        cables(v, (q * 16, 15.8, -1.5), (q * 25.5, 15.8, -1.5), 3, 1.9, 0.45, seed=q + 2)
        cables(v, (q * 5.2, 29.2, -1.2), (q * 4.8, 36, -1.2), 3, 0.8, 0.4, seed=1)
        road(c, v, s, (q * LEG, -21, 0), (q * LEG, -24, 0), 7.5)
        joint(v, (q * LEG, -22.5, -2.2), "x", 8.5, 1.3)
        cables(v, (q * 8, -20.2, -1.2), (q * 8, -25, -1.2), 3, 0.7, 0.35, seed=2)
    cables(v, (-7.2, 0.8, -1.2), (-7.2, -9, -1.2), 4, 1.5, 0.4)
    cables(v, (7.2, 0.8, -3.4), (7.2, -9, -3.4), 3, 1.0, 0.4, seed=1)
    danger(c, v, -4.95, 4.95, -6.5, -1.5, LAP)
    for y in (-7.3, -0.7):
        neon.arrow(c, v, 0, y, LAP, 90 if y > -4 else -90, 0.9)
    c.static(A + "Joints", v, s)


def lower():
    """Pelvis, legs and feet"""
    v, s = Mesh(), Mesh()
    body(v, s, PELVIS, low=-6.0)
    paint(v, [(-4.5, -20.3), (4.5, -20.3), (7.5, -9.0), (-7.5, -9.0)], "orange")
    paint(v, [(-1.4, -19.3), (1.4, -19.3), (2.6, -14.5), (0, -12.6), (-2.6, -14.5)], "dark", up=0.0175)
    paint(v, [(-0.9, -18.8), (0.9, -18.8), (1.9, -14.8), (0, -13.4), (-1.9, -14.8)], "circuit_cyan", up=0.023)
    for q in (-1, 1):
        paint(v, (lambda o: o if q > 0 else mirror(o))([(9.6, -9.0), (15.6, -9.0), (18.6, -11.6), (18.6, -13.0), (10.2, -13.0)]), "dark")
        bolts(v, [(q * 17.6, -18.6), (q * 8.4, -20.0), (q * 8.4, -9.2)])
        # thigh
        end = KNEE[1] if q < 0 else -33
        body(v, s, chamfer(q * LEG - 5.5, q * LEG + 5.5, end, -24, 0.7), low=-5)
        for k in (-1, 1):
            paint(v, rect(q * LEG + k * 4.2 - 0.45, q * LEG + k * 4.2 + 0.45, end + 0.9, -25), "orange")
        # shin and foot
        top = RAISED if q < 0 else 0
        start = KNEE[0] if q < 0 else -36
        body(v, s, chamfer(q * LEG - 5.5, q * LEG + 5.5, -44, start, 0.7), top, low=-5, deep=1.7 + top * 0.75)  # its wall reaches well below the knee that rests: no slot under it
        paint(v, [(q * LEG - 1.6, -43.2), (q * LEG + 1.6, -43.2), (q * LEG + 2.6, start - 0.9), (q * LEG - 2.6, start - 0.9)], "orange", top)
        road(c, v, s, (q * LEG, -44, top), (q * LEG, -47, top), 8)
        joint(v, (q * LEG, -45.5, top - 2.3), "x", 9.0, 1.3)
        foot = [(q * LEG + x, y) for x, y in ((-7, -56), (7, -56), (7, -47), (-7, -47))]
        body(v, s, foot, top, low=-7, belly="orange")
        for k in (-1, 1):  # toes, and a plate on each side
            paint(v, rect(q * LEG + k * 4.6 - 1.7, q * LEG + k * 4.6 + 1.7, -55.4, -54.0), "orange", top)
            paint(v, rect(q * LEG + k * 5.6 - 0.2, q * LEG + k * 5.6 + 0.2, -53.4, -47.8), "dark", top)
        paint(v, rect(q * LEG - 1.9, q * LEG + 1.9, -55.4, -54.0), "orange", top)
        for x in (-7.05, 7.05):  # soles
            v.box((q * LEG + x, -51.5, top - 4.2), (0.5, 7.0, 1.6), m["dark"])
        write_flat(v, "R" if q < 0 else "L", q * LEG, -48.6, 1.3, "dark", top)
    road(c, v, s, (LEG, -33, 0), (LEG, -36, 0), 8)  # the knee that rests
    joint(v, (LEG, -34.5, -2.2), "x", 10.4, 1.4)
    road(c, v, s, (LEG - 7, -51.5, 0), (-LEG + 7, -51.5, RAISED), 7.5)
    # the shaft of the knee that moves
    x, y = -LEG, sum(KNEE) / 2
    for sx in (-1, 1):
        v.box((x + sx * 5.05, y, -5.6), (0.5, 7.4, 1.0), m["steel"])
        v.box((x + sx * 5.05, y, -5.0), (0.3, 7.0, 0.2), m["amber"])
        v.tube([(x + sx * 3.2, KNEE[1] + 1, -4.6), (x + sx * 3.2, y, -7.6), (x + sx * 3.2, KNEE[0] - 1, -3.6)], 0.5, m["steel"], n=8)
    v.lathe([(1.7, -9.5), (1.7, -4.4), (1.4, -4.1)], m["dark"], n=20, matrix=T((x, y, 0)))
    for z in (-8.5, -7, -5.5):
        looks.annulus(v, 1.65, 1.8, z, z + 0.2, m["amber"], n=20, matrix=T((x, y, 0)))
    for sy, h in ((KNEE[1] + 1.5, 0), (KNEE[0] - 1.5, RAISED)):
        for i in (-1, 1):
            neon.arrow(c, v, x + 2.4 * i, sy, h + 0.0055, -90 if h == 0 else 90, 1.3)  # over the orange
    c.static(A + "Lower", v, s)


def finger(v, s, x, long, glow, matrix):
    """One finger that lies along +y when closed, from the knuckle at the origin; seen (v) and solid (s)"""
    line = [(0, 0.0), (2.1 * long, 0.75), (5.4 * long, 0.75), (8.0 * long, 0.05), (8.7 * long, -0.28)]
    half, thick = 1.18, (0.45, 0.45, 0.45, 0.38, 0.26)
    s.loft([[(x + sx * half, y, z + sz * h) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for (y, z), h in zip(line, thick)], m["dark"], matrix=matrix)
    for i, ((y0, z0), (y1, z1)) in enumerate(zip(line[:3], line[1:4])):
        d, a = hypot(y1 - y0, z1 - z0), atan2(z1 - z0, y1 - y0)
        at = matrix @ T((x, (y0 + y1) / 2, (z0 + z1) / 2)) @ R(a, 4, "X")
        rbox(v, (0, 0, 0), (2.2, d - 0.35, 0.86), m["shell" if i != 1 else "orange"], r=0.16, matrix=at)
        v.box((0, 0, 0.45), (0.3, d - 1.0, 0.06), m[glow], matrix=at)
        v.box((0, 0, -0.44), (1.3, d - 0.9, 0.08), m["rubber"], matrix=at)
        for sx in (-1, 1):
            v.box((sx * 1.12, 0, 0), (0.1, d - 0.8, 0.16), m[glow], matrix=at)
        v.lathe([(0.42, -1.16), (0.5, -1.08), (0.5, 1.08), (0.42, 1.16)], m["dark"], n=14, matrix=matrix @ T((x, y1, z1)) @ R(pi / 2, 4, "Y"))
    y, z = line[4]
    v.loft([[(x + sx * w, a, b + sz * h) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, h, a, b in ((1.1, 0.36, line[3][0] - 0.1, line[3][1]), (1.0, 0.26, y, z))], m[glow], matrix=matrix)


FINGERS = ((-4.8, 0.86), (-1.6, 0.98), (1.6, 1.0), (4.8, 0.92))
RAILS = 6.0  # m from the middle of the left forearm to the rails under it
RELAXED = T((ARM, *HINGE)) @ R(radians(68), 4, "X")


def arms():
    """Shoulders, the right arm, both palms with their thumbs, the resting fingers, the elbow of the left arm"""
    v, s = Mesh(), Mesh()
    for q in (-1, 1):
        x = q * ARM
        pad = chamfer(x - 6.5, x + 6.5, 14.5, 27.5, 2.0)
        palm = [(x - 6.5, PALM_END), (x + 6.5, PALM_END), (x + 6.5, -7.5), (x + 5, -6), (x - 5, -6), (x - 6.5, -7.5)]
        if q > 0:  # straight over the full width where the forearm slides along
            pad = rect(x - 6.5, x + 6.5, 14.5, 25.5)[:3] + pad[4:6] + [(x - 6.5, 25.5)]
            palm = rect(x - 6.5, x + 6.5, PALM_END, ELBOW[0])
        body(v, s, pad, low=-6, belly="orange")
        paint(v, scaled(pad, 0.78), "orange")
        paint(v, scaled(pad, 0.66), "shell", up=0.0175)
        write_flat(v, "07", x, 21, 3.6, "dark", 0.0175)
        bolts(v, [(x + a * 5.6, 21 + b * 3.6) for a in (-1, 1) for b in (-1, 1)] + [(x + a * 3.6, 21 + b * 5.8) for a in (-1, 1) for b in (-1, 1)])
        body(v, s, palm, low=-4.5)
        road(c, v, s, (x + q * 6.5, -11.2, 0), (q * WALK[0], -11.2, 0), 7, floor="tile")  # the thumb
        rbox(v, (x + q * 8.6, -11.2, -1.75), (3.6, 5.6, 1.9), m["orange"], r=0.4)
        joint(v, (x + q * 6.6, -11.2, -1.8), "y", 6.0, 0.9)
        # what the fingers hinge in, on the palm. At the resting hand a wall closes it, at the other one the fingers do that themselves
        for a, wide in ((-6.3, 0.3), (-3.2, 0.42), (0, 0.42), (3.2, 0.42), (6.3, 0.3)):
            rbox(v, (x + a, -21.0, 0.6), (wide, 1.56, 1.6), m["steel"], r=0.06)
            s.box((x + a, -21.0, 0.6), (wide, 1.56, 1.6), m["steel"])
        if q > 0:
            at, size = (x, (KNUCKLES - 21.9) / 2, 0.4), (12.7, 21.9 + KNUCKLES, 1.2)
            rbox(v, at, size, m["orange"], r=0.06)
            s.box(at, size, m["dark"])
            for i in range(4):
                v.box((x - 4.8 + 3.2 * i, KNUCKLES, 0.5), (1.9, 0.03, 0.4), m["cyan"])
    # the right arm, whole
    x = -ARM
    fore = chamfer(x - 5, x + 5, -2.5, 11, 1.0)
    body(v, s, fore, low=-5)
    paint(v, rect(x - 4.3, x - 2.6, -1.2, 9.6), "orange")
    paint(v, rect(x + 2.6, x + 4.3, -1.2, 9.6), "orange")
    for i in range(4):
        paint(v, rect(x - 1.6, x + 1.6, -0.6 + 2.6 * i, 0.2 + 2.6 * i), "dark")
    for y0, y1 in ((14.5, 11), (-2.5, -6)):
        road(c, v, s, (x, y0, 0), (x, y1, 0), 7.5)
        joint(v, (x, (y0 + y1) / 2, -2.2), "x", 9.0, 1.3)
        cables(v, (x + 4.9, y0 + 0.6, -1.0), (x + 4.9, y1 - 0.6, -1.0), 3, 0.7, 0.35)
    danger(c, v, x - 6.0, x + 6.0, KNUCKLES + 0.1, HINGE[0] + FINGER + 0.35, 0.006)  # also over the end of the thumb
    # the left palm: a light in it, and fingers that rest
    x = ARM
    looks.annulus(v, 2.3, 2.7, -0.03, 0.012, m["magenta"], n=40, matrix=T((x, -13, 0)))
    looks.annulus(v, 3.3, 3.5, -0.03, 0.012, m["violet"], n=40, matrix=T((x, -13, 0)))
    for a, long in FINGERS:
        finger(v, s, a, long, "violet", RELAXED)
    # the rails the left arm slides on, and the cylinder that pushes it
    y = sum(ELBOW) / 2
    truss(v, (x, 16, -9.5), (x, -13, -9.5), 2.0, "steel", 0.18)
    for sy in (-1, 1):
        v.box((x, y + sy * RAILS, -2.35), (14.0, 0.7, 0.5), m["steel"])
        for k in (-1, 1):
            v.box((x, y + sy * RAILS + k * 0.37, -2.35), (13.6, 0.05, 0.14), m["amber"])
            v.box((x + k * 7.0, y + sy * RAILS, -2.2), (0.4, 1.2, 1.2), m["hazard"], uv=2.0)
            v.tube([(x + k * 0.8, y + sy * RAILS, -8.6), (x + k * 5.0, y + sy * RAILS, -2.5)], 0.3, m["orange"], n=8)
    v.lathe([(0.45, 4.4), (0.62, 4.6), (0.62, 10.6), (0.4, 11.0)], [m[k] for k in ("dark", "dark", "orange", "dark", "dark")], n=18, matrix=T((x, y, -2.1)) @ R(pi / 2, 4, "Y"))
    v.box((x + 12.4, y, -2.3), (3.4, 1.6, 1.5), m["dark"])
    neon.arrow(c, v, x, ELBOW[1] + 1.4, 0.0115, -90, 1.5)  # over the paint of the shoulder
    neon.arrow(c, v, x, ELBOW[0] - 1.4, 0, 90, 1.5)
    c.static(A + "Arms", v, s)


# ---------------------------------------------------------------- the gantry

def walkways():
    v, s = Mesh(), Mesh()
    for q in (-1, 1):
        o = WALKWAY if q > 0 else mirror(WALKWAY)
        deck(c, v, s, o, 0, 1.4, "asphalt", ribs=False)
        looks.plate(v, rect(*sorted((q * 44.4, q * 49.6)), -54.5, 48), -1.35, 0.9, m["steel"])
        road(c, v, s, (q * 9, 45, 0), (q * WALK[0], 45, 0), 7.5)
        road(c, v, s, (q * (LEG + 7), -51.5, RAISED if q < 0 else 0), (q * WALK[0], -51.5, 0), 7.5)
        for y in range(-50, 48, 14):  # lamps along the outer side, brackets under it
            if not (-46 < y < -20 or 8 < y < 38):
                v.tube([(q * 50.8, y, -0.7), (q * 52.4, y, -0.5), (q * 52.8, y, 1.0)], 0.12, m["steel"], n=6)
                v.ball((q * 52.8, y, 1.2), 0.3, m["white"], n=8)
            v.prism([(q * 44.5, -2.2), (q * 50.0, -2.2), (q * 47.2, -5.0)], 0.5, m["dark"], matrix=T((0, y, 0)))
        looks.rope(v, (q * 45, 46, -2.6), (q * 45, 0, -2.6), 2.2, 0.22, m["rubber"], parts=14)
        looks.rope(v, (q * 45.6, 0, -2.6), (q * 45.6, -52, -2.6), 2.6, 0.22, m["orange"], parts=14)
        for y, ang in ((38, -90), (6, -90), (-20, 90), (-46, 90)):
            neon.arrow(c, v, q * 47, y, 0, ang if y != 38 else 90, 1.4)
        for y0, y1 in ((16.6, 29.4), (-37.4, -28.6)):  # a bay: yellow lines
            for y in (y0, y1):
                paint(v, rect(*sorted((q * 51.4, q * 54.6)), y - 0.12, y + 0.12), "hazard", uv=3.0)
        # workshop on brackets outside the bays: everything stands against the edge
        for y, kind in ((18.3, 0), (28.0, 1), (-36.2, 1), (-29.9, 0)):
            edge = 56.0 if y > 0 else 55.5
            v.box((q * (edge + 1.0), y, -1.65), (3.2, 3.4, 0.5), m["dark"])
            v.box((q * (edge + 1.2), y, -3.0), (0.6, 0.6, 3.0), m["steel"])
            if kind:  # a cabinet with drawers and a screen above it
                x = q * (edge + 1.13)
                rbox(v, (x, y, 0.35), (2.0, 3.4, 3.5), m["orange"], r=0.12)
                s.box((x, y, 0.35), (2.0, 3.4, 3.5), m["dark"])
                for i in range(4):
                    v.box((x - q * 1.02, y, -0.7 + 0.75 * i), (0.08, 2.9, 0.6), m["steel"])
                    v.box((x - q * 1.08, y, -0.5 + 0.75 * i), (0.06, 1.2, 0.08), m["white"])
                v.box((x, y, 3.6), (0.1, 3.4, 2.2), m["holo_cyan"])
                v.box((x, y, 2.3), (0.4, 1.0, 0.4), m["cyan"])
            else:  # a tank with rings, and a pump
                x, side = q * (edge + 1.25), -1.6 if y > 0 else 1.6
                tank = [(0.9, -1.4), (1.15, -1.0), (1.15, 2.4), (0.8, 2.9), (0.25, 3.1)]
                v.lathe(tank, m["teal"], n=20, matrix=T((x, y, 0)))
                s.lathe(tank, m["teal"], n=20, matrix=T((x, y, 0)))
                for z in (-0.4, 0.8, 2.0):
                    looks.annulus(v, 1.1, 1.22, z, z + 0.14, m["magenta"], n=20, matrix=T((x, y, 0)))
                at = (q * (edge + 0.75), y + side, -0.35)
                rbox(v, at, (1.4, 1.0, 2.1), m["steel"], r=0.1)
                s.box(at, (1.4, 1.0, 2.1), m["steel"])
                v.tube([(x, y, 3.0), (x, y, 3.6), (x + q * 1.5, y, 3.8), (x + q * 2.2, y, -4)], 0.16, m["rubber"], n=8)
    c.static(A + "Walkways", v, s)


PORTAL = 62.0  # x of the rails and y of the portal
RAIL = 25.0


def gantry():
    """The portal with its sign, the columns and rails, and the cradle under the robot"""
    v, far = Mesh(), Mesh()
    for q in (-1, 1):
        for y, w in ((PORTAL, 5.0), (16, 3.0), (-33, 3.0)):
            truss(v, (q * PORTAL, y, -32), (q * PORTAL, y, RAIL + (5 if w > 4 else 0)), w, "steel", 0.3 if w > 4 else 0.22)
            far.box((q * PORTAL, y, -3), (w * 0.5, w * 0.5, 56), m["steel"])
            for z in (-1, 12):
                v.box((q * PORTAL, y, z), (w + 0.7, w + 0.7, 1.4), m["hazard"], uv=5.0)
            v.box((q * PORTAL, y, -8), (w + 1.5, w + 1.5, 1.2), m["dark"])
            truss(v, (q * PORTAL, y, -8), (q * 48, y, -4.5), 1.4, "dark", 0.14)
            v.box((q * (PORTAL - w / 2 - 0.4), y, 6), (0.12, 0.5, 9.0), m["cyan"])
        v.box((q * PORTAL, 13, RAIL + 0.6), (1.1, 94, 1.2), m["orange"])
        far.box((q * PORTAL, 13, RAIL + 0.6), (1.1, 94, 1.2), m["orange"])
        v.box((q * (PORTAL - 0.58), 13, RAIL + 0.6), (0.08, 93, 0.2), m["magenta"])
        truss(v, (q * PORTAL, PORTAL, 14), (q * (PORTAL - 16), PORTAL, RAIL + 2), 1.6, "steel", 0.16)
    truss(v, (-PORTAL, PORTAL, 28), (PORTAL, PORTAL, 28), 5.0, "steel", 0.3)
    far.box((0, PORTAL, 28), (124, 3, 4), m["steel"])
    neon.signboard(c, v, T((0, PORTAL - 3.2, 28)), 50, 6.4, "magenta", "MECH BAY 07", 4.4)
    far.box((0, PORTAL - 3.2, 28), (50, 0.5, 6.4), m["magenta"])
    for q in (-1, 1):
        neon.signboard(c, v, T((q * 36, PORTAL - 3.2, 28)), 12, 4.8, "cyan")
        v.box((q * 29, PORTAL - 3, 31.6), (1.2, 1.2, 1.0), m["amber"])
        for x in (12, 45):  # floodlights
            v.box((q * x, PORTAL - 3.4, 23.6), (4, 1.2, 1.0), m["dark"], matrix=None)
            v.box((q * x, PORTAL - 4.05, 23.4), (3.6, 0.2, 0.7), m["white"])
    # the cradle: beams under chest, pelvis, feet and head, on one long spine
    truss(v, (0, 52, -12), (0, -54, -12), 4.0, "steel", 0.26)
    far.box((0, -1, -12), (3, 106, 3), m["steel"])
    for y in (45, 16, -13, -51):
        truss(v, (-47, y, -9.5 if y != 45 else -10), (47, y, -9.5 if y != 45 else -10), 2.2, "steel", 0.2)
        far.box((0, y, -9.7), (94, 1.5, 1.5), m["steel"])
        for q in (-1, 1):
            truss(v, (q * 46, y, -9), (q * 46, y, -2.2), 1.6, "steel", 0.16)
            for x, z in {45: ((5, -7), ), 16: ((9, -7.6), (31, -5.6)), -13: ((10, -5.6), (31, -4.2)), -51: ((13, -6.0 if q > 0 else -4.0), )}[y]:
                v.lathe([(0.9, -9.0), (0.9, z - 0.4), (1.6, z), (1.6, z + 0.5)], m["orange"], n=12, matrix=T((q * x, y, 0)))
            v.lathe([(1.5, -33), (1.5, -13), (2.2, -12)], m["dark"], n=12, matrix=T((q * 22, y, 0)))
            looks.annulus(v, 1.45, 1.65, -20, -19.6, m["magenta"], n=12, matrix=T((q * 22, y, 0)))
    c.static(A + "Gantry", v, far=far)


def ram_stand():
    """The repair arm that carries the ram, beside the waist: an open sleeve on two links that come up from the cradle. Narrow: 3 m to chest and pelvis"""
    v, s = Mesh(), Mesh()
    x0, x1, y = 9.0, 20.5, sum(WAIST) / 2
    for sy in (-1, 1):
        rbox(v, ((x0 + x1) / 2, y + sy * 0.85, 1.25), (x1 - x0, 0.26, 1.7), m["orange"], r=0.1)
        s.box(((x0 + x1) / 2, y + sy * 0.85, 1.25), (x1 - x0, 0.26, 1.7), m["orange"])
        v.box(((x0 + x1) / 2, y + sy * 0.97, 1.6), (x1 - x0 - 0.8, 0.08, 0.25), m["red"])
        v.box(((x0 + x1) / 2, y + sy * 0.97, 0.8), (x1 - x0 - 0.8, 0.06, 0.6), m["hazard"], uv=3.0)
    for x in (x0 + 0.8, 14.5, x1 - 0.8):  # clamps around it
        for z in (-0.05, 2.5):
            v.box((x, y, z), (1.1, 1.98, 0.35), m["dark"])
            s.box((x, y, z), (1.1, 1.98, 0.35), m["dark"])
    v.lathe([(1.5, -0.96), (1.5, 0.96)], m["dark"], n=20, matrix=T((15, y, -1.3)) @ R(pi / 2, 4, "X"))
    v.lathe([(0.9, -1.03), (0.9, 1.03)], m["amber"], n=20, matrix=T((15, y, -1.3)) @ R(pi / 2, 4, "X"))
    for sy in (-1, 1):  # upper and lower link
        v.loft([[(x, y + sy * 1.25 + d, z) for x, z, d in ((a - w, b, -0.25), (a + w, b, -0.25), (a + w, b, 0.25), (a - w, b, 0.25))] for a, b, w in ((21.0, -7.5, 1.3), (15.0, -1.3, 1.0))], m["orange"])
    joint(v, (21.0, y, -7.5), "y", 3.6, 1.5)
    v.loft([[(21 + sx * w, y + sy * w, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, z in ((2.0, -12.0), (1.0, -7.5))], m["steel"])
    truss(v, (21, -13, -11), (21, 16, -11), 2.0, "steel", 0.2)
    looks.rope(v, (20, y + 1, 1.0), (21.5, y + 1, -10), -1.0, 0.2, m["rubber"])
    v.box((14.5, y, 2.95), (0.8, 0.8, 0.6), m["dark"])
    c.static(A + "RamStand", v, s)


POSTS = ((-39.2, -19.0), (-6.4, -38.6), (19.5, 4.25))  # the other warning beacons: hand, knee, arm


def posts():
    v, s = Mesh(), Mesh()
    for (x, y), (bx, by, bz) in zip(POSTS, ((-37.2, -18.2, -1.5), (-8.0, -39.5, -1.0), (12.0, 4.25, -2.6))):
        v.tube([(bx, by, bz), (x, y, bz), (x, y, 3.0)], 0.2, m["steel"], n=8)
        v.lathe([(0.45, 2.7), (0.45, 3.02)], m["dark"], n=12, matrix=T((x, y, 0)))
        v.box((x, y, 1.6), (0.46, 0.46, 1.0), m["hazard"], uv=2.0)
        s.box((x, y, 0.8), (0.46, 0.46, 4.4), m["steel"])
    c.static(A + "Posts", v, s)


def city():
    v, far = Mesh(), Mesh()
    for x, y, w, d, low, high, crown in ((-114, 62, 26, 24, -34, 52, "magenta"), (-112, -34, 22, 28, -34, 30, "cyan"), (114, 74, 24, 24, -34, 40, "violet"), (112, -26, 26, 22, -34, 56, "magenta"),
                                         (-52, 136, 26, 24, -34, 62, "violet"), (44, 138, 30, 22, -34, 46, "cyan"), (-20, -132, 34, 18, -34, 18, "violet")):
        neon.tower(c, v, far, x, y, w, d, low, high, crown)
    neon.signboard(c, v, T((-100.5, 62, 20)) @ R(pi / 2, 4, "Z"), 6, 24, "magenta")
    neon.signboard(c, v, T((98.5, -26, 24)) @ R(-pi / 2, 4, "Z"), 6, 24, "cyan")
    neon.signboard(c, v, T((44, 126.6, 22)), 22, 8, "amber", "BOLTS & OIL", 2.4)
    c.static(A + "City", v, far=far)


# ---------------------------------------------------------------- the parts that move

def web(mesh, rings, mat):
    """Collision of a turning floor (see turntables.py): rings of (radius, z, corners) from the middle of the top outwards and down"""
    verts, faces, starts = [], [], []
    for r, z, n in rings:
        starts.append(len(verts))
        verts += [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for i in range(n)]
    for (_, _, n0), (_, _, n1), s0, s1 in zip(rings, rings[1:], starts, starts[1:]):
        i = j = 0
        while i < n0 or j < n1:
            if j < n1 and (i >= n0 or (j + 0.5) / n1 <= (i + 0.5) / n0):
                faces.append((s0 + i % n0, s1 + j % n1, s1 + (j + 1) % n1))
                j += 1
            else:
                faces.append((s0 + i % n0, s1 + j % n1, s0 + (i + 1) % n0))
                i += 1
    faces.append(tuple(range(rings[0][2])))
    faces.append(tuple(range(starts[-1], starts[-1] + rings[-1][2]))[::-1])
    mesh.add(verts, faces, mat)


def reactor():
    v, s = Mesh(), Mesh()
    r = CORE_R
    v.lathe([(6.4, -1.2), (7.6, -1.1), (r, -0.6), (r, 0.0), (r - 0.45, 0.0)], [m["dark"], m["dark"], m["amber"], m["amber"], m["dark"], m["ride"]], n=72, uv=5.0)
    hexagon = lambda q, turn=0.0: [(q * cos(turn + pi / 3 * i), q * sin(turn + pi / 3 * i)) for i in range(6)]  # noqa: E731
    paint(v, hexagon(3.0), "black")
    paint(v, hexagon(2.7), "violet", up=0.0175)
    paint(v, hexagon(1.9), "white", up=0.023)
    paint(v, hexagon(1.1), "dark", up=0.0285)
    for i in range(3):  # three blades of light, bent, with a dark line in each
        a = 2 * pi * i / 3
        for low, high, wide, mat, up in ((3.3, 7.1, 0.62, "violet", 0.012), (3.9, 6.6, 0.3, "white", 0.0175)):
            q = [low + (high - low) * j / 6 for j in range(7)]
            outline = [(x * cos(a + 0.13 * x + k), x * sin(a + 0.13 * x + k)) for x, k in [(x, -wide * 1.4 / x) for x in q] + [(x, wide * 1.4 / x) for x in reversed(q)]]
            paint(v, outline, mat, up=up)
        b = a + pi / 3
        paint(v, [(x * cos(b + 0.13 * x + k), x * sin(b + 0.13 * x + k)) for x, k in ((4.2, -0.24), (6.9, -0.2), (6.9, 0.2), (4.2, 0.24))], "dark")
        paint(v, [(x * cos(b + 0.13 * x + k), x * sin(b + 0.13 * x + k)) for x, k in ((4.7, -0.12), (6.5, -0.12), (6.5, 0.12), (4.7, 0.12))], "circuit_violet", up=0.0175)
    web(s, [(2.6, 0, 8), (5.2, 0, 14), (r - 0.6, 0, 20), (r + GAP + 0.07, 0.015, 32), (r + GAP + 0.16, -0.05, 32), (6.6, -1.2, 10)], m["ride"])
    c.prop("sumo_mb_reactor", "Mech Bay reactor", v, s, ground="asphalt_wet", friction=0.6)


def hand():
    v, s = Mesh(), Mesh()
    v.lathe([(0.34, -6.2), (0.34, 6.2)], m["chrome"], n=14, matrix=R(pi / 2, 4, "Y"))
    for a, long in FINGERS:
        finger(v, s, a, long, "red", kit.M())
    c.prop("sumo_mb_hand", "Mech Bay hand", v, s, ground="metal", friction=0.4)


def forearm():
    """Slides along x, its top at 0: level and against both floors at any time"""
    v, s = Mesh(), Mesh()
    w, long = FOREARM / 2, ELBOW[1] - ELBOW[0] - 2 * DOCK
    neon.ride(c, v, s, (FOREARM, long), deep=1.3)
    for q in (-1, 1):
        paint(v, [(x * q, y * q) for x, y in ((-2.4, 2.6), (2.4, 2.6), (2.0, 8.6), (-2.0, 8.6))], "shell")
        paint(v, [(x * q, y * q) for x, y in ((-1.5, 3.3), (1.5, 3.3), (1.2, 7.9), (-1.2, 7.9))], "orange", up=0.0175)
        for x in (-3.0, 3.0):
            paint(v, rect(x - 0.12, x + 0.12, *sorted((q * 2.0, q * 9.0))), "dark")
        for sx in (-1, 1):
            v.box((sx * (w + 0.02), q * 5.6, -0.75), (0.1, 7.0, 0.5), m["orange"])
            for sy in (-1, 1):  # shoes that hold on to the rails
                v.box((sx * 2.9, q * RAILS + sy * 0.55, -1.85), (1.3, 0.2, 1.3), m["dark"])
        looks.plate(v, rect(-3.4, 3.4, *sorted((q * 1.0, q * 9.4))), -1.25, 0.45, m["orange"])
    v.lathe([(1.1, -w - 0.1), (1.1, w + 0.1)], m["steel"], n=20, matrix=T((0, 0, -0.95)) @ R(pi / 2, 4, "Y") @ kit.M.Scale(0.6, 4, (1, 0, 0)))
    v.lathe([(0.3, 0.6), (0.3, 7.6)], m["chrome"], n=14, matrix=T((0, 0, -2.1)) @ R(pi / 2, 4, "Y"))  # the rod in the cylinder
    v.box((0.6, 0, -1.8), (1.0, 1.4, 1.4), m["dark"])
    paint(v, rect(-3.3, 3.3, -1.6, 1.6), "dark")  # the elbow, and where it goes
    for q in (-1, 1):
        neon.arrow(c, v, q * 1.7, 0, 0.0055, 0 if q > 0 else 180, 1.8, "amber")
    c.prop("sumo_mb_forearm", "Mech Bay forearm", v, s, ground="asphalt", friction=0.9)


def knee():
    v, s = Mesh(), Mesh()
    size = (9.4, KNEE[1] - KNEE[0] - 2 * DOCK)
    neon.ride(c, v, s, size, deep=2.6, cell=2.4)
    paint(v, [(3.4 * cos(pi / 4 * i + pi / 8), 3.4 * sin(pi / 4 * i + pi / 8)) for i in range(8)], "shell")  # the kneecap
    paint(v, [(2.8 * cos(pi / 4 * i + pi / 8), 2.8 * sin(pi / 4 * i + pi / 8)) for i in range(8)], "orange", up=0.0175)
    paint(v, [(1.1 * cos(pi / 4 * i + pi / 8), 1.1 * sin(pi / 4 * i + pi / 8)) for i in range(8)], "amber", up=0.023)
    for sx in (-1, 1):
        rbox(v, (sx * 4.55, 0, -1.6), (0.5, 7.0, 1.3), m["orange"], r=0.1)
        v.box((sx * 4.82, 0, -1.6), (0.06, 6.0, 0.25), m["amber"])
        for y in (-1, 1):
            v.box((sx * 2.6, y * (size[1] / 2 - 0.02), -1.5), (3.4, 0.08, 0.9), m["hazard"], uv=3.0)
    looks.plate(v, rect(-3.8, 3.8, -3.4, 3.4), -2.55, 0.8, m["steel"])
    v.lathe([(1.2, -6.0), (1.2, -2.7)], m["chrome"], n=20)
    c.prop("sumo_mb_knee", "Mech Bay knee", v, s, ground="asphalt", friction=0.9)


def ram():
    """Its front at x = 0, pointing to +x, the shaft behind it"""
    v, s = Mesh(), Mesh()
    rbox(v, (-0.75, 0, 0), (1.0, 4.0, 1.9), m["orange"], r=0.2)
    v.box((-0.2, 0, 0), (0.3, 3.7, 1.6), m["dark"])
    for z in (-0.72, 0.72):
        v.box((-0.04, 0, z), (0.08, 3.7, 0.16), m["red"])
    for y in (-1.77, 1.77):
        v.box((-0.04, y, 0), (0.08, 0.16, 1.28), m["red"])
        v.box((-0.75, y * 1.135, 0), (0.7, 0.06, 1.1), m["hazard"], uv=2.0)
    for y in (-1.0, 0, 1.0):  # torches
        v.lathe([(0.34, -0.1), (0.34, 0.03), (0.2, 0.06)], m["steel"], n=14, matrix=T((0, y, 0)) @ R(pi / 2, 4, "Y"))
        v.lathe([(0.15, 0.02), (0.13, 0.1)], m["white"], n=10, matrix=T((0, y, 0)) @ R(pi / 2, 4, "Y"))
    v.lathe([(1.0, -1.7), (0.8, -1.2)], m["dark"], n=16, matrix=R(pi / 2, 4, "Y"))
    v.lathe([(0.5, -14.0), (0.5, -1.5)], m["chrome"], n=16, matrix=R(pi / 2, 4, "Y"))
    for i in range(6):
        v.lathe([(0.56, -13.6 + 2.1 * i), (0.56, -13.3 + 2.1 * i)], m["red"], n=16, matrix=R(pi / 2, 4, "Y"))
    kit.floor_cells(s, (1.25, 4.0), 1.9, m["orange"], cell=1.4, x=-0.625, top=0.95)
    s.lathe([(0.55, -14.0 + 12.6 * i / 6) for i in range(7)], m["chrome"], n=8, matrix=R(pi / 2, 4, "Y"))
    c.prop("sumo_mb_ram", "Mech Bay ram", v, s, ground="metal", friction=0.4)


def decor():
    v = Mesh()  # the ring of light over the head
    looks.annulus(v, 11.0, 11.6, -0.25, 0.25, m["dark"], n=48)
    looks.annulus(v, 10.85, 11.0, -0.15, 0.15, m["cyan"], n=48)
    looks.annulus(v, 7.0, 10.8, -0.02, 0.02, m["holo_cyan"], n=48)
    for i in range(4):
        a = pi / 4 + pi / 2 * i
        rbox(v, (11.8 * cos(a), 11.8 * sin(a), 0), (1.4, 1.4, 1.0), m["orange"], matrix=None, r=0.15)
    c.decor(A + "Scanner", v)
    v = Mesh()  # a welding arm, from its hinge at the origin along +y
    v.lathe([(1.1, -1.2), (1.1, 1.2)], m["dark"], n=20, matrix=R(pi / 2, 4, "Y"))
    v.loft([[(sx * w, y, z + sz * h) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, h, y, z in ((0.7, 0.9, 0, 0), (0.5, 0.6, 11, 3.2))], m["orange"])
    v.lathe([(0.8, -0.9), (0.8, 0.9)], m["dark"], n=20, matrix=T((0, 11, 3.2)) @ R(pi / 2, 4, "Y"))
    v.loft([[(sx * w, y, z + sz * h) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, h, y, z in ((0.45, 0.5, 11, 3.2), (0.3, 0.3, 19, 0.6))], m["shell"])
    v.tube([(0, 19, 0.6), (0, 20.2, -0.8), (0, 20.4, -2.2)], [0.3, 0.25, 0.08], m["steel"], n=8)
    v.ball((0, 20.4, -2.3), 0.3, m["white"], n=8)
    v.ball((0, 20.4, -2.3), 0.7, m["holo_cyan"], n=10)
    looks.rope(v, (0.6, 1, 0.9), (0.6, 18, 1.4), -2.2, 0.12, m["rubber"])
    c.decor(A + "Welder", v)
    v = Mesh()  # a drone, +x is its front
    looks.cushion(v, (0, 0, 0), (2.6, 1.5, 0.8), m["shell"], n=16, rings=6)
    v.ball((1.2, 0, -0.05), 0.35, m["red"], n=10)
    for sx in (-1, 1):
        for sy in (-1, 1):
            v.tube([(sx * 0.7, sy * 0.5, 0), (sx * 1.6, sy * 1.5, 0.2)], 0.1, m["dark"], n=6)
            looks.annulus(v, 0.75, 0.9, 0.1, 0.35, m["orange"], n=20, matrix=T((sx * 1.6, sy * 1.5, 0)))
            v.box((sx * 1.6, sy * 1.5, 0.25), (1.4, 0.16, 0.04), m["cyan"], matrix=None)
    v.loft([[(x * w, y * w, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, z in ((0.9, -5.0), (0.1, -0.4))], m["holo_cyan"])
    c.decor(A + "Drone", v)
    v = Mesh()  # a beacon
    v.lathe([(0.4, 0), (0.4, 0.5), (0.25, 0.7)], m["red"], n=14)
    for s in (-1, 1):
        v.loft([[(s * x, y, z) for y, z in ((-w, 0.35 - h), (w, 0.35 - h), (w, 0.35 + h), (-w, 0.35 + h))] for x, w, h in ((0.3, 0.12, 0.1), (3.0, 0.8, 0.45))], m["holo_red"])
    c.decor(A + "Beacon", v)
    v = Mesh()  # a piston along x
    v.lathe([(0.24, -5), (0.24, 5)], m["chrome"], n=12, matrix=R(pi / 2, 4, "Y"))
    for x in (-2.4, 0, 2.4):
        v.lathe([(0.42, x - 0.45), (0.42, x + 0.45)], [m["amber"], m["dark"], m["dark"]], n=14, matrix=R(pi / 2, 4, "Y"))
    c.decor(A + "Piston", v)
    v = Mesh()  # lamps in the resting fingertips, they come out and go in
    for a, long in FINGERS:
        p = R(radians(68), 4, "X") @ Vector((a, 8.55 * long, -0.2))
        v.ball(p, 0.42, m["magenta"], n=10, scale=(1.6, 1, 1))
    c.decor(A + "Tips", v)
    v = Mesh()  # the crane, runs on the rails
    truss(v, (-PORTAL, 0, RAIL + 2.3), (PORTAL, 0, RAIL + 2.3), 1.8, "orange", 0.16, step=3.0)
    for s in (-1, 1):
        rbox(v, (s * PORTAL, 0, RAIL + 1.8), (2.4, 5.0, 1.2), m["dark"], r=0.2)
    rbox(v, (-24, 0, RAIL + 1.0), (3.4, 3.2, 1.6), m["dark"], r=0.2)
    v.box((-24, 1.62, RAIL + 1.0), (2.4, 0.1, 0.4), m["amber"])
    for s in (-0.5, 0.5):
        v.tube([(-24 + s, 0, RAIL + 0.4), (-24 + s, 0, 16.4)], 0.07, m["steel"], n=5)
    rbox(v, (-24, 0, 16.0), (2.0, 1.0, 1.0), m["orange"], r=0.15)
    v.tube([(-24, 0, 15.6), (-24, 0, 14.6), (-23.2, 0, 14.0), (-22.6, 0, 14.7)], 0.2, m["steel"], n=8)
    v.bm.transform(R(-pi / 2, 4, "Z"))  # it runs along its own x
    c.decor(A + "Crane", v)
    for name, color, lamp in (("FlyerA", "rose", "cyan"), ("FlyerB", "teal", "magenta")):
        v = Mesh()
        neon.flyer(c, v, color, lamp)
        c.decor(A + name, v)


# ---------------------------------------------------------------- the arena

def arena():
    a = c.arena(deep=16)
    for name in ("Head", "Chest", "Joints", "Lower", "Arms", "Walkways", "RamStand", "Posts"):
        a.put(A + name, 0, 0)
    for name in ("Gantry", "City"):
        a.put(A + name, 0, 0, solid=False)
    for x, y, z in ((0, 52, 0), (0, 27.4, 0), (-ARM, 21, 0), (ARM, 21, 0), (-ARM, -8.7, 0), (ARM, -13, 0), (0, -17.6, 0), (-LEG, -51.5, RAISED), (LEG, -51.5, 0), (-50.5, 23, 0), (50.5, 23, 0), (50, -33, 0)):
        a.goal(x, y, z)
    for q in (-1, 1):
        turn = 0 if q < 0 else 180  # towards the middle
        a.spawn(q * 5.6, 38.8 if q > 0 else 50.6, -90 if q < 0 else 90 + 90)
        a.spawn(q * 13.6, 25.6, -90)
        a.spawn(q * ARM, 25.0, turn)
        a.spawn(q * 15.4, -15.5, turn)
        a.spawn(q * 47, 34, 90)
        a.spawn(q * 47, 4, -90)
        a.spawn(q * 47, -42, -90)
    glow = lambda name, w=0.6: tuple(w + (1 - w) * k for k in COLORS[name])  # noqa: E731
    white = (1.0, 0.96, 0.9)
    for x, y, z, color, power, reach in (
            (0, 46, 12, glow("cyan"), 10, 36), (0, 20, 14, white, 11, 40), (0, -12, 13, white, 10, 36), (-ARM, 14, 12, glow("violet"), 9, 34), (ARM, 14, 12, glow("violet"), 9, 34),
            (-ARM, -13, 12, glow("red", 0.55), 10, 34), (ARM, -13, 12, glow("magenta"), 9, 34), (-LEG, -34, 13, glow("amber"), 10, 36), (LEG, -36, 12, white, 9, 34), (0, -52, 12, glow("cyan"), 10, 36),
            (-48, 26, 12, white, 9, 38), (48, 26, 12, white, 9, 38), (-48, -34, 12, glow("magenta"), 9, 38), (48, -34, 12, glow("cyan"), 9, 38), (0, 56, 22, glow("magenta", 0.3), 10, 40),
            (24, 0, -6, glow("amber", 0.3), 9, 34), (-24, 0, -6, glow("violet", 0.3), 9, 34)):
        a.light(x, y, z, color, power, reach)
    return a


def moving():
    w = kit.world
    parts = [
        dict(type="turntable", model="sumo_mb_reactor", position=w(*CORE), startAngle=0, speedStart=0.25, speedEnd=0.45, speedUpTime=90, reach=9),
        dict(type="snap", model="sumo_mb_hand", position=w(-ARM, *HINGE), heading=0, **{"from": 128, "to": 0}, windup=9, wait=3.4, warn=1.4, out=2.5, hold=0.7, back=2.6, phase=0,
             warnSound="alarm", hitSound="gong", reach=10, crush={"from": w(-ARM - 6.0, KNUCKLES + 0.1, -0.5), "to": w(-ARM + 6.0, HINGE[0] + FINGER, 2.6)}),
        dict(type="slide", model="sumo_mb_forearm", position=w(ARM - SHIFT / 2, sum(ELBOW) / 2), heading=0, travel=SHIFT, wait=1.5, move=3.6, phase=0, reach=11),
        dict(type="lift", model="sumo_mb_knee", position=w(-LEG, sum(KNEE) / 2), travel=RAISED, wait=2.6, move=3.2, phase=0, reach=8),
        dict(type="punch", model="sumo_mb_ram", position=w(RAM, sum(WAIST) / 2, 1.3), heading=180, travel=STROKE, windup=0.5, wait=1.8, warn=1.2, out=1.75, hold=0.4, back=4.0, phase=1.5,
             warnSound="steam", hitSound="punch", reach=5)]
    d = kit.decor
    parts.append(d(A + "Scanner", type="lift", position=w(0, 45, 5.5), travel=6, wait=0.6, move=4.5, phase=0))
    for i, (x, y) in enumerate(((60, 16), (60, -33), (-60, 16), (-60, -33))):
        parts.append(d(A + "Welder", type="swing", position=w(x, y, 11), heading=90 if x > 0 else -90, angle=9, period=5 + 1.3 * i, phase=i))
    for i, (r, z, speed) in enumerate(((38, 19, 0.2), (27, 21.5, 0.27))):
        parts.append(d(A + "Drone", type="turntable", position=w(0, 0, z), startAngle=120 * i, speedStart=speed, speedEnd=speed, speedUpTime=60, offset=[0, -r, 0]))
    for i, (x, y, z) in enumerate((*((x, y, 3.0) for x, y in POSTS), (14.5, sum(WAIST) / 2, 3.25))):
        parts.append(d(A + "Beacon", type="turntable", position=w(x, y, z), startAngle=90 * i, speedStart=1.5, speedEnd=1.5, speedUpTime=60))
    for i, (x, y) in enumerate(((-6.0, 32.5), (6.0, 32.5), (-9.2, -4), (-10.8, -4), (-18.0, -22.5), (18.0, -22.5))):
        parts.append(d(A + "Piston", type="slide", position=w(x, y - 0.7, -1.2), heading=90, travel=1.4, wait=0.15, move=0.9 + 0.13 * i, phase=0.7 * i))
    parts.append(d(A + "Tips", type="lift", position=w(ARM, *HINGE), travel=0.6, wait=0.3, move=1.0, phase=0))
    parts.append(d(A + "Crane", type="slide", position=w(0, -4, 0), heading=90, travel=58, wait=5, move=22, phase=0))
    for i, (r, z, speed) in enumerate(((88, 38, 0.17), (93, 44, 0.13), (84, 50, 0.2), (92, -17, 0.15))):
        parts.append(d(A + ("FlyerA", "FlyerB")[i % 2], type="turntable", position=w(0, 6, z), startAngle=80 * i, speedStart=speed, speedEnd=speed, speedUpTime=60, offset=[0, -r, 0]))
    return parts


head()
chest()
joints()
lower()
arms()
walkways()
gantry()
ram_stand()
posts()
city()
reactor()
hand()
forearm()
knee()
ram()
decor()
c.save(arena(), moving(), safezone=45, environment={"theme": "night", "time": 0.5, "fog": 0.004, "clouds": 0.4})
