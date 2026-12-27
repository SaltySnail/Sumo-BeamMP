"""Makes the arena Clockwork: tiny cars on a gigantic open pocket watch, a skeleton movement ticking under its enamel dial.

Run from the repo root: blender -b --factory-startup --python tools/moving/clockwork.py

Seen from above, distances from the middle in m, all floor at the same height (12 o'clock is north, +y):
     0 ..  2    the arbor, 2.8 m high, with a ruby on top
     2 .. 15    the guilloche centre, swept by the hour hand (to 16)
    15 .. 21    the skeleton: open down to the gears, six bridges at 0, 60, .. 300 degrees
    21 .. 33    the enamel chapter ring with the numerals, swept by the minute hand (to 32.5); six windows to fall through
    33 .. 45.5  eight brass pads in pairs, each pair joined by an alley behind them
    33 .. 52    four islands over a short bridge: 12 the crown and bow, 3 the chronograph pusher, 6 the loupe, 9 the repeater hammer
Both hands turn clockwise. The minute hand rides over the hour hand and dips down behind its tip.
Four moving parts: hour hand, minute hand, pusher (punch) and hammer (snap).
"""
import sys
from math import atan2, cos, degrees, hypot, log, pi, radians, sin, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import Mesh, R, T, Vector, at  # noqa: E402
from looks import X, Y, annulus, cloud, mix, noise, rbox, revolve, tint  # noqa: E402

A = "Clockwork_"
k = kit.Kit("Clockwork")
SWEEP = radians(30)  # how far the front faces of the hands point outwards
SHORT_TIP, LONG_TIP = 16.0, 32.5
DEEP = 1.2  # m, thickness of the floor
AXLE, AXLE_UP = 2.0, 2.8
RADII = (2, 9, 14, 15, 21, 24.5, 29.5, 31, 33, 38, 41, 45.5, 52)
PUSHER = (46.0, 6.5, 1.45)  # where the button's face is, pushing south across the 3 o'clock island
HINGE, HAMMER = 3.2, 7.0  # height of the hammer's hinge on the 9 o'clock island, and the length of its arm
HINGE_X = -51.0
WHITE, WARM, AMBER, RUBY = (0.95, 0.96, 1.0), (1.0, 0.84, 0.62), (1.0, 0.55, 0.2), (1.0, 0.25, 0.3)
M_STRETCH = kit.M.Diagonal((1.6, 1.0, 1.0, 1.0))  # an oval chain link
UP_X = R(radians(90), 4, "Y")  # turns what is made along z to +x
FLAT = R(radians(-90), 4, "X")  # with letters(): text lying on the floor, its top to +y


def d(v):
    return radians(v)


# ---------------------------------------------------------------- textures and materials: 7 pictures

def flat(v, steps=48):  # fewer colors: a smaller file
    return np.round(np.clip(v, 0, 1) * steps) / steps


def enamel():
    """Fired white enamel: a warm glaze with the faintest crazing"""
    crack = np.clip(1 - np.abs(noise(9) - 0.5) * 90, 0, 1) * 0.5 + np.clip(1 - np.abs(noise(23) - 0.5) * 120, 0, 1) * 0.3
    return flat(tint(0.92 + 0.06 * cloud(3) - 0.12 * crack, (1.0, 0.97, 0.9)), 64)


def guilloche():
    """Engine-turned silver, made for one picture over the whole centre: a sunburst crossed by fine rings"""
    x, y = X * 2 - 1, Y * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    rays = 0.5 + 0.5 * np.cos(a * 144)
    rings = 0.5 + 0.5 * np.cos(r * 2 * pi * 30)
    wave = 0.5 + 0.5 * np.cos(a * 144 + np.sin(r * 2 * pi * 6) * 3)
    height = np.where(r < 0.5, wave * 0.7 + rings * 0.3, rays * 0.6 + rings * 0.4)
    return flat(tint(0.62 + 0.38 * height, (1, 1, 1)), 40), height


def cotes():
    """Geneva stripes: broad bands polished in arcs, like on the bridges of a fine movement"""
    v = (Y * 6 + 0.12 * np.cos((X - 0.5) * 2 * pi)) % 1
    shade = 0.55 + 0.45 * np.sin(pi * v) ** 0.6 + 0.08 * noise(64, 8)
    return flat(tint(shade, (1, 1, 1)), 48), np.sin(pi * v)


def knurl():
    """Diamond knurling, for the crown and the coin edge of the case"""
    return np.clip(1.6 - 2.2 * np.maximum(np.abs((X + Y) * 16 % 1 - 0.5), np.abs((X - Y) * 16 % 1 - 0.5)), 0, 1)


ENAMEL = k.texture("enamel", enamel())
rgb, bump = guilloche()
GUILLOCHE, GUILLOCHE_NM = k.texture("guilloche", rgb), k.normal("guilloche", bump, 1.5)
rgb, bump = cotes()
COTES, COTES_NM = k.texture("cotes", rgb), k.normal("cotes", bump, 1.2)
KNURL_NM = k.normal("knurl", knurl(), 3.0)
line = noise(3, 256) * 0.6 + noise(7, 128) * 0.4
BRUSH = k.texture("brushed", flat(tint(0.75 + 0.25 * line, (1, 1, 1)), 32))

enamel_ = k.material("enamel", texture=ENAMEL, rough=0.18)
ink = k.material("ink", (0.015, 0.015, 0.03), rough=0.2)
red_ink = k.material("redink", (0.55, 0.01, 0.02), rough=0.25)
silver = k.material("silver", (0.86, 0.88, 0.93), texture=GUILLOCHE, normal=GUILLOCHE_NM, rough=0.28, metal=0.7)
bridge = k.material("bridge", (1.0, 0.78, 0.46), texture=COTES, normal=COTES_NM, rough=0.3, metal=0.6)
plate_ = k.material("plate", (0.7, 0.72, 0.76), texture=COTES, normal=COTES_NM, rough=0.32, metal=0.6)  # rhodium, under the dial
gold = k.material("gold", (1.0, 0.66, 0.26), rough=0.2, metal=0.85)
knurled = k.material("knurled", (1.0, 0.64, 0.24), normal=KNURL_NM, rough=0.25, metal=0.85)
trim = k.material("trim", (1.0, 0.72, 0.3), rough=0.3, metal=0.5, glow=(0.3, 0.17, 0.04))  # the edges of all floors
blued = k.material("blued", (0.05, 0.1, 0.5), texture=BRUSH, rough=0.22, metal=0.75, glow=(0.0, 0.01, 0.05))
steel = k.material("steel", (0.62, 0.64, 0.7), texture=BRUSH, rough=0.25, metal=0.8)
dark = k.material("dark", (0.12, 0.12, 0.14), texture=BRUSH, rough=0.35, metal=0.7)
ruby = k.material("ruby", (0.75, 0.02, 0.06), rough=0.05, glow=(0.42, 0.0, 0.03))
black = k.material("black", (0.02, 0.02, 0.025), rough=0.35)
lens = k.material("lens", (0.55, 0.75, 1.0), rough=0.03, metal=0.3, glow=(0.18, 0.3, 0.42))
lamp = k.material("lamp", (1.0, 0.85, 0.55), glow=(1.0, 0.72, 0.36))
hazard = k.material("hazard", (0.9, 0.55, 0.05), rough=0.4, glow=(0.25, 0.12, 0.0))


# ---------------------------------------------------------------- helpers

def faces_to(m, faces, uv=None):
    """faces: (material, corners counterclockwise seen from outside). Unlike Mesh.add this keeps them as they come, for floors that
    are not closed on their own. uv(point, normal) places the picture"""
    made = {}
    for mat, corners in faces:
        verts = []
        for p in corners:
            key = tuple(round(c, 4) for c in p)
            if key not in made:
                made[key] = m.bm.verts.new(key)
            verts.append(made[key])
        if len(set(verts)) < 3:
            continue
        try:
            face = m.bm.faces.new(verts)
        except ValueError:  # already there
            continue
        if mat not in m.materials:
            m.materials.append(mat)
        face.material_index, face.smooth = m.materials.index(mat), True
        face.normal_update()
        for loop in face.loops:
            p = loop.vert.co
            n = face.normal
            if uv:
                loop[m.uv].uv = uv(p, n)
            elif abs(n.z) > 0.7:
                loop[m.uv].uv = (p.x / 3, p.y / 3)
            else:
                loop[m.uv].uv = ((p.x + p.y) / 3, p.z / 3)


def off(angle, first, every):
    """degrees to the nearest of first, first + every, .."""
    return abs((angle - first + every / 2) % every - every / 2)


def floor(r, t):
    """Whether there is floor at this distance and angle (degrees)"""
    pad, island = min(off(t, 30, 90), off(t, 60, 90)), off(t, 0, 90)
    return (AXLE < r < 15 or r < 21 and off(t, 0, 60) < 12 or 21 < r < 33 and not (24.5 < r < 29.5 and off(t, 30, 60) < 8)
            or 33 < r < 41 and pad < 6 or 41 < r < 45.5 and off(t, 45, 90) < 21 or 33 < r < 38 and island < 4 or 38 < r < 52 and island < 8)


def paint(r, t):
    if r < 14:
        return silver
    if r < 15:
        return gold
    if r < 21:
        return bridge
    return enamel_ if r < 33 else bridge


def polar(step, edges=None):
    """The floor as closed cells between RADII, every step degrees. edges: a list that gets the strips of trim along every open edge"""
    faces, n = [], 360 // step

    def p(r, j, z):
        a = d(j % n * step)
        return (r * cos(a), r * sin(a), z)
    rings = list(zip(RADII, RADII[1:]))
    full = [[floor((r + s) / 2, (j + 0.5) * step) for j in range(n)] for r, s in rings]
    for i, (r, s) in enumerate(rings):
        for j in range(n):
            if not full[i][j]:
                continue
            middle = Vector(p((r + s) / 2, j + 0.5, 0))
            faces.append((paint((r + s) / 2, (j + 0.5) * step), [p(r, j, 0), p(s, j, 0), p(s, j + 1, 0), p(r, j + 1, 0)]))
            faces.append((trim, [p(r, j + 1, -DEEP), p(s, j + 1, -DEEP), p(s, j, -DEEP), p(r, j, -DEEP)]))
            for open_, a, b in ((i + 1 == len(rings) or not full[i + 1][j], (s, j), (s, j + 1)), (i == 0 or not full[i - 1][j], (r, j + 1), (r, j)),
                                (not full[i][(j + 1) % n], (s, j + 1), (r, j + 1)), (not full[i][j - 1], (r, j), (s, j))):
                if not open_:
                    continue
                side = knurled if i + 1 == len(rings) or RADII[i + 1] == 33 else gold
                faces.append((side, [p(*a, -DEEP), p(*b, -DEEP), p(*b, 0), p(*a, 0)]))
                if edges is not None and r > AXLE:
                    pa, pb = Vector(p(*a, 0.012)), Vector(p(*b, 0.012))
                    inward = Vector((-(pb - pa).y, (pb - pa).x, 0)).normalized()
                    if inward.dot(middle - pa) < 0:
                        inward = -inward
                    width = min(0.3, (middle - (pa + pb) / 2).length * 0.9)
                    edges.append((trim, [pa, pb, pb + inward * width, pa + inward * width]))
    return faces


def upward(faces):
    """Flat faces turned so they face up"""
    out = []
    for mat, corners in faces:
        a, b, c = (Vector(q) for q in corners[:3])
        out.append((mat, corners if (b - a).cross(c - a).z > 0 else corners[::-1]))
    return out


def decal(m, outline, mat, z=0.0, thick=0.03):
    looks.plate(m, outline, z + thick, thick, mat)


def screw(m, p, r=0.32, mat=blued, z=0.0, turn=0.0):
    """A blued screw head with its slot, sunk nearly flush"""
    m.lathe([(r, z), (r, z + 0.04), (r * 0.8, z + 0.07)], mat, n=10, matrix=T((p[0], p[1], 0)))
    m.box((0, 0, z + 0.075), (r * 1.7, r * 0.22, 0.02), black, matrix=T((p[0], p[1], 0)) @ R(turn, 4, "Z"))


def jewel(m, p, r=0.55, z=0.0):
    """A ruby in a gold chaton, flush with the floor"""
    m.lathe([(r * 1.5, z), (r * 1.5, z + 0.03), (r * 1.3, z + 0.05)], gold, n=14, matrix=T((p[0], p[1], 0)))
    m.lathe([(r, z + 0.03), (r, z + 0.06), (r * 0.5, z + 0.1)], ruby, n=12, matrix=T((p[0], p[1], 0)))


def numeral(m, text, t, r, size, mat=ink):
    """Roman numeral lying on the dial, read from the middle"""
    x, y = r * cos(d(t)), r * sin(d(t))
    looks.letters(m, text, size, 0.03, mat, T((x, y, 0.015)) @ R(d(t - 90), 4, "Z") @ FLAT)


def bent(radius, tip):
    """Angle and front direction of a hand that turns clockwise and throws cars outwards"""
    a = -tan(SWEEP) * log(tip / radius)
    return a, a - pi / 2 + SWEEP


def section(half, low, high, chamfer=0.14):
    c = min(chamfer, half * 0.45, (high - low) * 0.3)
    return [(-half, low), (half, low), (half, high - c), (half - c, high), (-half + c, high), (-half, high - c)]


def blade(m, stations, mats=None, box=False):
    """A hand along stations (x, y, front direction, half its thickness, low, high). box: plain boxes, for the collision"""
    rings = []
    for x, y, front, half, low, high in stations:
        fx, fy = cos(front), sin(front)
        shape = [(-half, low), (half, low), (half, high), (-half, high)] if box else section(half, low, high)
        rings.append([(x + fx * u, y + fy * u, z) for u, z in shape])
    m.loft(rings, mats or (blued if box else [blued, blued, gold, blued, gold, blued]))


def spiral(radii, tip, low=0.3, high=1.3):
    """Stations of the bent part of a hand: (radius, half thickness)"""
    out = []
    for r, half in radii:
        a, front = bent(r, tip)
        out.append((r * cos(a), r * sin(a), front, half, low, high))
    return out


# ---------------------------------------------------------------- the dial, the case and the movement under it

def dial():
    v, c, edges = Mesh(), Mesh(), []
    centre = lambda p, n: (p.x / 28 + 0.5, p.y / 28 + 0.5) if abs(n.z) > 0.7 and hypot(p.x, p.y) < 14.01 else (
        (p.x / 3, p.y / 3) if abs(n.z) > 0.7 else ((p.x + p.y) / 3, p.z / 3))
    faces_to(v, polar(1, edges), centre)
    faces_to(v, upward(edges))
    faces_to(c, polar(2))
    # the chapter ring: numerals, a railway minute track and a red twelve
    for h, text in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        t = 90 - 30 * h
        if off(t, 30, 60) < 9:  # over a window: the numeral sits outside it
            numeral(v, text, t, 31.2 - 0.35, 1.25, red_ink if h == 0 else ink)
        else:
            numeral(v, text, t, 27.0, 2.6, red_ink if h == 0 else ink)
    for r in (31.75, 32.75):
        looks.annulus(v, r - 0.06, r + 0.06, 0, 0.03, ink, n=180)
    for i in range(60):
        t = 90 - 6 * i
        long = i % 5 == 0
        v.box((0, 0, 0.015), (0.9 if long else 0.75, 0.22 if long else 0.1, 0.03), ink, matrix=R(d(t), 4, "Z") @ T((32.25, 0, 0)))
    for t in range(30, 360, 60):  # gold frames around the windows are the trims; on their outside a blued screw each side
        for s in (-1, 1):
            screw(v, at(t + s * 9.5, 27.0), 0.3)
    # the centre: a polished ring and the hour track
    for i in range(12):
        v.ball((*at(90 - 30 * i, 13.2), 0.0), 0.28, gold, n=8, scale=(1, 1, 0.25))
    # the bridges across the skeleton: screws and jewels
    for t in range(0, 360, 60):
        jewel(v, at(t, 18), 0.6)
        for s in (-1, 1):
            screw(v, at(t + s * 7.5, 16.0), 0.3, turn=d(t + 30))
            screw(v, at(t + s * 6.0, 20.0), 0.3, turn=d(t - 20))
    # the brass pads and islands: jewels and screws, the hours engraved on the islands
    for t in (30, 60, 120, 150, 210, 240, 300, 330):
        jewel(v, at(t, 39.5), 0.5)
        for s in (-1, 1):
            screw(v, at(t + s * 4.2, 35.0), 0.26)
    for t in (45, 135, 225, 315):
        jewel(v, at(t, 43.3), 0.45)
    for t, text in ((0, "III"), (90, "XII"), (180, "IX"), (270, "VI")):
        numeral(v, text, t, 41.2, 1.6, ink)
        for s in (-1, 1):
            screw(v, at(t + s * 2.6, 35.5), 0.26)
    k.static(A + "Dial", v, c)


def case():
    """The gold case below the dial: its coin edge, the band and the inner rim. Cars never get here"""
    v = Mesh()
    revolve(v, [(31.7, -DEEP - 0.02), (32.98, -DEEP - 0.02), (32.98, -2.6), (32.3, -3.8), (31.2, -4.5), (30.8, -4.1), (31.6, -3.4), (31.7, -2.6)],
            [gold, knurled, gold, gold, gold, gold, gold, gold], n=120, polar=(60, 1.0))
    revolve(v, [(14.6, -DEEP - 0.02), (15.4, -DEEP - 0.02), (15.4, -2.2), (14.6, -2.2)], gold, n=72)  # the rim inside the skeleton
    revolve(v, [(20.6, -DEEP - 0.02), (21.4, -DEEP - 0.02), (21.4, -2.2), (20.6, -2.2)], gold, n=84)
    far = Mesh()
    revolve(far, [(31.7, -DEEP - 0.02), (32.98, -DEEP - 0.02), (32.98, -2.6), (31.2, -4.5)], gold, n=36)
    k.static(A + "Case", v, far=far)


def movement():
    """The gear train seen through the skeleton and the windows: the great wheel, six small wheels, the balance with its spring"""
    v, far = Mesh(), Mesh()
    z = -3.0
    looks.cog(v, 9.0, 19.6, 20.6, 120, z - 0.3, z, gold, side=gold)
    looks.annulus(far, 9.0, 20.6, z - 0.3, z, gold, n=48)
    for i in range(6):  # the spokes of the great wheel, curved like on old movements
        a = d(30 + 60 * i)
        pts = [(cos(a + 0.25 * sin(pi * t)) * (9.2 + 10.2 * t), sin(a + 0.25 * sin(pi * t)) * (9.2 + 10.2 * t), z - 0.15) for t in (0, 0.25, 0.5, 0.75, 1)]
        v.tube(pts, 0.45, gold, n=6)
    looks.annulus(v, 3.0, 9.4, z - 0.6, z - 0.3, plate_, n=48)  # the barrel under the centre
    looks.cog(v, 4.0, 8.6, 9.2, 60, z - 1.6, z - 0.6, steel, side=dark)
    for i, t in enumerate(range(30, 360, 60)):  # a wheel under every window, the balance under the one at 2 o'clock
        x, y = at(t, 27.0)
        low = z - 0.2
        if t == 30:
            looks.annulus(v, 3.1, 3.5, low - 0.25, low, gold, n=32, matrix=T((x, y, 0)))
            for q in range(4):
                v.box((0, 0, low - 0.12), (6.4, 0.25, 0.18), gold, matrix=T((x, y, 0)) @ R(d(45 * q), 4, "Z"))
            pts = [(x + (0.4 + 0.19 * s) * cos(s * 1.3), y + (0.4 + 0.19 * s) * sin(s * 1.3), low + 0.05) for s in range(0, 14)]
            v.tube(pts, 0.04, blued, n=4)
            for q in range(4):  # the timing screws on the rim
                v.ball((x + 3.55 * cos(d(22.5 + 90 * q)), y + 3.55 * sin(d(22.5 + 90 * q)), low - 0.12), 0.16, gold, n=6)
        else:
            looks.cog(v, 0.7, 2.8 - 0.25 * (i % 2), 3.1 - 0.25 * (i % 2), 24, low - 0.3, low, gold if i % 2 else steel, side=dark, matrix=T((x, y, 0)))
        jewel(v, (x, y), 0.45, low)
        looks.annulus(far, 0.7, 3.1, low - 0.3, low, gold, n=12, matrix=T((x, y, 0)))
        # the bridge plate that holds it, deeper down, across the window
        outline = [(p[0] * cos(d(t)) - p[1] * sin(d(t)), p[0] * sin(d(t)) + p[1] * cos(d(t))) for p in looks.rounded((3.4, 9.0), 1.0, x=27.0)]
        looks.plate(v, outline, low - 1.0, 0.4, plate_, gold, trim=gold, width=0.2, band=0.15)
    k.static(A + "Movement", v, far=far)


def arbor():
    """The fixed axle in the middle, with the cannon pinion and a ruby on top"""
    v, c = Mesh(), Mesh()
    v.lathe([(2.0, 0.0), (2.0, 0.35), (1.75, 0.5), (1.45, 0.55)], [gold, gold, gold, gold, gold], n=48)
    v.lathe([(1.35, 0.5), (1.35, 2.2), (1.1, 2.35)], [blued, blued, blued, blued], n=40)
    looks.cog(v, 0.4, 1.55, 1.85, 16, 2.2, 2.55, steel, side=dark)
    v.lathe([(0.9, 2.5), (0.9, 2.65), (0.75, 2.75)], [gold, gold, gold, gold], n=24)
    v.ball((0, 0, 2.78), 0.55, ruby, n=14, scale=(1, 1, 0.55))
    c.lathe([(2.0, 0.0), (2.0, 0.5), (1.35, 0.55), (1.35, 2.8)], gold, n=16)
    k.static(A + "Arbor", v, c)


# ---------------------------------------------------------------- the islands

def crown():
    """At 12 o'clock behind the island: the winding crown on its stem, and the bow arching over the island"""
    v, c, far = Mesh(), Mesh(), Mesh()
    turn = T((0, 55.0, 0.6)) @ R(d(-90), 4, "X")  # its axis along +y
    wave = lambda i, a, r, z: (r + (0.18 * (0.5 + 0.5 * cos(a * 24)) if 0 < i < 4 else 0), z)
    v.lathe([(3.0, -2.6), (3.4, -2.3), (3.4, 2.3), (3.0, 2.6), (2.4, 2.8)], [knurled] * 4 + [gold, gold], n=96, wave=wave, matrix=turn)
    v.lathe([(2.0, 2.75), (1.2, 3.2), (0.4, 3.3)], [gold, gold, gold, gold], n=32, matrix=turn)
    v.ball((0, 58.4, 0.6), 0.6, ruby, n=12, scale=(1, 0.5, 1))
    v.lathe([(1.2, -9.0), (1.2, -2.6)], gold, n=24, matrix=turn)  # the stem, into the case
    c.lathe([(3.4, -2.6), (3.4, 2.6), (2.0, 3.1)], gold, n=12, matrix=turn)
    far.lathe([(3.4, -2.6), (3.4, 2.6), (2.0, 3.1)], gold, n=16, matrix=turn)
    # the bow: a ring standing across the island, its lower half under the floor
    ring = [(7.2 * cos(d(a)), 44.0, 7.2 * sin(d(a))) for a in range(0, 360, 10)]
    v.loft([[(x + 0.55 * cos(d(b)) * cos(d(a)), y + 0.55 * sin(d(b)), z + 0.55 * cos(d(b)) * sin(d(a))) for b in range(0, 360, 30)]
            for (x, y, z), a in zip(ring + ring[:1], list(range(0, 360, 10)) + [360])], gold)
    for s in (-1, 1):
        v.ball((s * 7.2, 44.0, 0), 0.9, knurled, n=12)
        c.box((s * 7.2, 44.0, 0.2), (1.6, 1.6, 2.4), gold)
    far.loft([[(x + 0.55 * cos(d(b)) * cos(d(a)), y + 0.55 * sin(d(b)), z + 0.55 * cos(d(b)) * sin(d(a))) for b in range(0, 360, 90)]
              for (x, y, z), a in zip(ring[::3] + ring[:1], list(range(0, 360, 30)) + [360])], gold)
    # the chain hangs from the bow's foot down into the dark
    for s in (-1, 1):
        x, y, z = s * 7.2, 44.0, -7.2
        for i in range(16):
            sag = i * 1.25
            p = (x + s * 0.6 * sag, y + 0.9 * sag, z - sag * 1.1 + 0.035 * sag * sag)
            spin = d(90 * (i % 2))
            looks.revolve(v, [(0.55, -0.12), (0.75, -0.12), (0.75, 0.12), (0.55, 0.12)], gold, n=12,
                          matrix=T(p) @ R(atan2(0.9, s * 0.6), 4, "Z") @ R(spin, 4, "X") @ M_STRETCH)
    k.static(A + "Crown", v, c, far=far)


def pusher_tube():
    """At 3 o'clock: the tube of the chronograph pusher. Local +x is where it pushes, its mouth at x = 0, made along -x"""
    v, c = Mesh(), Mesh()
    revolve(v, [(1.45, -14.0), (1.62, -14.0), (1.62, -0.6), (1.85, -0.5), (1.85, -0.1), (1.45, -0.05)], [gold, gold, knurled, gold, gold, gold],
            n=40, matrix=UP_X)
    for x in (-3.5, -7.0, -10.5):
        looks.annulus(v, 1.6, 1.78, x - 0.25, x + 0.25, knurled, n=40, matrix=UP_X)
    v.lathe([(1.62, -14.5), (1.62, -14.0), (1.2, -13.95)], gold, n=40, matrix=UP_X)
    # a bracket down to the case, and a lamp that warns
    v.tube([(-6.0, 0, -1.4), (-6.0, 0, -7.0), (-14.0, 0, -12.0)], 0.5, gold, n=8)
    v.ball((-1.2, 0, 2.05), 0.32, lamp, n=10)
    revolve(c, [(1.5, -14.5), (1.85, -14.5), (1.85, -0.15), (1.5, -0.15)], gold, n=12, matrix=UP_X)  # hollow: the button slides inside
    c.lathe([(1.5, -14.5), (1.5, -14.2)], gold, n=12, matrix=UP_X)
    k.static(A + "PusherTube", v, c)


def striker():
    """At 9 o'clock: the stand of the repeater hammer and its gong, hanging under the island's edge. Local -y is where it strikes"""
    v, c = Mesh(), Mesh()
    looks.plate(v, looks.rounded((3.6, 3.4), 0.6, y=0.6), 0.08, 0.08, plate_, gold, trim=gold, width=0.15, band=0.05)
    for s in (-1, 1):
        v.prism([(-0.9, 0), (0.9, 0), (0.42, HINGE + 0.6), (-0.42, HINGE + 0.6)], 0.45, plate_, matrix=T((s * 1.45, 0.6, 0)) @ R(d(90), 4, "Z"))
        v.lathe([(0.62, -0.28), (0.62, 0.28)], gold, n=20, matrix=T((s * 1.45, 0, HINGE)) @ R(d(90), 4, "Y"))
        v.ball((s * 1.8, 0, HINGE), 0.32, ruby, n=10)
        c.prism([(-0.9, 0), (0.9, 0), (0.42, HINGE + 0.6), (-0.42, HINGE + 0.6)], 0.5, gold, matrix=T((s * 1.45, 0.6, 0)) @ R(d(90), 4, "Z"))
    for s in (-1, 1):  # warning lamps
        v.ball((s * 1.45, 1.4, HINGE + 0.8), 0.3, lamp, n=10)
    # the gong: a steel wire coiled under the edge of the island
    pts = [(3.2 * cos(d(a)), 4.6 + 3.2 * sin(d(a)), -1.9 - 0.0012 * a) for a in range(-60, 560, 12)]
    v.tube(pts, 0.12, steel, n=6)
    v.lathe([(0.7, -2.6), (0.7, -1.4)], gold, n=16, matrix=T((0, 4.6 - 3.2, 0)))
    k.static(A + "Striker", v, c)


def loupe():
    """At 6 o'clock behind the island: a jeweller's loupe lying on its side, its lens towards the middle"""
    v, c, far = Mesh(), Mesh(), Mesh()
    turn = T((0, -55.5, 1.2)) @ R(d(90), 4, "X")  # its axis along -y... made along z, the lens at +z looks north
    v.lathe([(4.2, -2.0), (4.5, -1.6), (4.5, 1.2), (3.6, 2.4), (3.4, 2.6)], [black, black, black, black, gold, black], n=64, matrix=turn)
    looks.annulus(v, 3.2, 3.8, 2.4, 2.75, gold, n=64, matrix=turn)
    v.lathe([(3.25, 2.5), (2.2, 2.85), (0.3, 3.0)], [lens, lens, lens, lens], n=48, matrix=turn)
    for z in (-1.0, 0.0):
        looks.annulus(v, 4.45, 4.62, z - 0.12, z + 0.12, gold, n=64, matrix=turn)
    c.lathe([(4.5, -2.0), (4.5, 1.2), (3.6, 2.6)], black, n=12, matrix=turn)
    far.lathe([(4.5, -2.0), (4.5, 1.2), (3.6, 2.6)], black, n=16, matrix=turn)
    # a spare screw and a jewel cup beside it, out of reach
    for x in (-8.5, 8.5):
        v.lathe([(1.6, -1.2), (1.6, 0.3), (1.2, 0.5)], [gold, gold, gold, gold], n=24, matrix=T((x, -55.0, 0)))
        v.ball((x, -55.0, 0.55), 0.7, ruby, n=12, scale=(1, 1, 0.5))
        c.lathe([(1.6, -1.2), (1.6, 0.5)], gold, n=10, matrix=T((x, -55.0, 0)))
    k.static(A + "Loupe", v, c, far=far)


SPARE = ((112, 66, 14, -4, 0.22), (205, 70, 18, -10, -0.16), (338, 64, 11, -2, 0.3), (25, 72, 16, -12, -0.19))  # where, size, height, rad/s


def spare_wheel(i, size, mat):
    """A big wheel standing upright around the watch, far out of reach, so it does not float in an empty hall. It turns: a decor
    part, around its axle along x"""
    v, far = Mesh(), Mesh()
    stand = R(d(90), 4, "Y")
    looks.cog(v, size * 0.18, size * 0.88, size, 48, -0.6, 0.6, mat, matrix=stand)
    looks.annulus(v, size * 0.18, size * 0.32, -0.9, 0.9, plate_, n=24, matrix=stand)
    for q in range(5):
        v.box((size * 0.55, 0, 0), (size * 0.6, size * 0.12, 0.5), mat, matrix=stand @ R(d(72 * q), 4, "Z"))
    for side in (0.9, -0.9):
        v.ball((0, 0, 0), size * 0.16, ruby, n=12, scale=(1, 1, 0.5), matrix=stand @ T((0, 0, side)))
    looks.annulus(far, size * 0.18, size, -0.6, 0.6, mat, n=24, matrix=stand)
    k.decor(A + "Spare" + "ABCD"[i], v, far=far)


def spare_wheels():
    for i, (t, r, size, z, speed) in enumerate(SPARE):
        spare_wheel(i, size, gold if t % 2 else steel)


# ---------------------------------------------------------------- moving parts

def hands():
    # the hour hand: a Breguet hand with its moon, blued steel with polished edges
    v, c = Mesh(), Mesh()
    blade(v, spiral([(2.6, 0.42), (3.6, 0.45), (5, 0.48), (6.8, 0.5), (8.6, 0.5), (10.55, 0.42)], SHORT_TIP))
    a, _ = bent(11.8, SHORT_TIP)
    moon = T((11.8 * cos(a), 11.8 * sin(a), 0))
    revolve(v, [(0.82, 0.3), (1.32, 0.3), (1.32, 1.16), (1.2, 1.3), (0.94, 1.3), (0.82, 1.16)], [blued, blued, gold, blued, gold, blued], n=32, matrix=moon)
    blade(v, spiral([(13.05, 0.42), (13.6, 0.62), (14.3, 0.78), (15.0, 0.45), (SHORT_TIP, 0.06)], SHORT_TIP))
    looks.annulus(v, 2.15, 2.5, 0.3, 1.3, gold, n=32)  # its pipe around the arbor
    blade(c, spiral([(2.6, 0.5), (3.6, 0.5), (5, 0.5), (6.8, 0.5), (8.6, 0.5), (10.0, 0.5), (10.6, 1.0), (11.8, 1.35), (13.0, 1.0), (13.6, 0.6),
                     (14.3, 0.78), (SHORT_TIP, 0.3)], SHORT_TIP), box=True)
    k.prop("sumo_clock_hour", "Clockwork hour hand", v, c, ground="metal", friction=0.3)

    # the minute hand: over the hour hand from a hub on the arbor, a counterweight behind, down behind its tip, then a moon and a spade
    v, c = Mesh(), Mesh()
    root, _ = bent(21.5, LONG_TIP)
    side = root - pi / 2
    straight = lambda r, half, low=3.2, high=4.0, front=side: (r * cos(root), r * sin(root), front, half, low, high)
    hub = T((0, 0, 0))
    v.lathe([(1.5, 3.2), (1.5, 3.9), (1.3, 4.0), (0.6, 4.1)], [gold, gold, gold, gold, gold], n=40, matrix=hub)
    v.ball((0, 0, 4.12), 0.42, ruby, n=12, scale=(1, 1, 0.5))
    v.lathe([(0.5, 2.85), (0.5, 3.25)], blued, n=16)  # its pipe, down onto the arbor
    tail = T((-4.2 * cos(root), -4.2 * sin(root), 0))
    revolve(v, [(0.45, 3.2), (1.05, 3.2), (1.05, 3.9), (0.95, 4.0), (0.55, 4.0), (0.45, 3.9)], [blued, blued, gold, blued, gold, blued], n=28, matrix=tail)
    blade(v, [straight(-3.2, 0.32), straight(-1.3, 0.38)])
    blade(v, [straight(1.4, 0.55), straight(6, 0.48), straight(13, 0.42), straight(19.5, 0.42), straight(20.6, 0.42, 1.3, 2.9, (side + bent(20.6, LONG_TIP)[1]) / 2)]
          + spiral([(21.5, 0.42), (23.3, 0.44), (25.1, 0.44), (26.45, 0.4)], LONG_TIP))
    a, _ = bent(28.0, LONG_TIP)
    revolve(v, [(0.9, 0.3), (1.48, 0.3), (1.48, 1.16), (1.36, 1.3), (1.02, 1.3), (0.9, 1.16)], [blued, blued, gold, blued, gold, blued], n=36,
            matrix=T((28.0 * cos(a), 28.0 * sin(a), 0)))
    blade(v, spiral([(29.45, 0.4), (30.0, 0.62), (30.8, 0.8), (31.5, 0.42), (LONG_TIP, 0.06)], LONG_TIP))
    stations = [straight(-5, 0.9), straight(-2.5, 0.9), straight(0, 1.4), straight(2.5, 0.8), straight(6, 0.6), straight(8.4, 0.55), straight(10.7, 0.5),
                straight(13, 0.5), straight(15.2, 0.5), straight(17.4, 0.5), straight(19.5, 0.5),
                straight(20.6, 0.5, 1.3, 2.9, (side + bent(20.6, LONG_TIP)[1]) / 2)]
    stations += spiral([(21.5, 0.5), (23.3, 0.5), (25.1, 0.5), (26.4, 0.5), (26.9, 1.1), (28.0, 1.5), (29.1, 1.1), (29.7, 0.6), (30.6, 0.8), (LONG_TIP, 0.3)], LONG_TIP)
    blade(c, stations, box=True)
    k.prop("sumo_clock_minute", "Clockwork minute hand", v, c, ground="metal", friction=0.3)


def pusher():
    """The chronograph pusher: a knurled button on a long stem. +x is its front, the face at x = 0"""
    v, c = Mesh(), Mesh()
    v.lathe([(1.12, -1.3), (1.25, -1.15), (1.25, -0.2), (1.12, -0.02), (0.6, 0.0)], [gold, knurled, gold, gold, gold, gold], n=48, matrix=UP_X)
    looks.annulus(v, 0.9, 1.0, -0.02, 0.03, ruby, n=32, matrix=UP_X)
    v.lathe([(0.7, -13.2), (0.7, -1.3)], steel, n=20, matrix=UP_X)
    for x in (-2.0, -5.0, -8.0, -11.0):
        looks.annulus(v, 0.68, 0.78, x - 0.1, x + 0.1, gold, n=20, matrix=UP_X)
    c.lathe([(1.25, -1.3), (1.25, 0.0)], gold, n=10, matrix=UP_X)
    c.lathe([(0.7, -13.2 + 2.4 * i) for i in range(5)] + [(0.7, -1.3)], gold, n=8, matrix=UP_X)
    k.prop("sumo_clock_pusher", "Clockwork chronograph pusher", v, c, ground="rubber", friction=0.4)


def hammer():
    """The repeater hammer: its hinge is the x axis, the arm reaches to -y, the head hangs below it when it is down"""
    v, c = Mesh(), Mesh()
    v.lathe([(0.5, -1.05), (0.5, 1.05)], steel, n=16, matrix=R(d(90), 4, "Y"))
    rbox(v, (0, -HAMMER / 2 + 0.3, 0), (0.7, HAMMER - 0.2, 0.6), steel, r=0.12)
    for y in (-2.0, -4.0):
        jewel(v, (0, y), 0.22, 0.3)
    head = T((0, -HAMMER, 0))
    low, high = -HINGE + 0.4, 0.8
    v.lathe([(1.1, low), (1.4, low + 0.2), (1.4, high - 0.3), (1.2, high)], [steel, steel, steel, steel, steel, steel], n=32, matrix=head)
    for z in (low + 0.55, high - 0.6):
        looks.annulus(v, 1.38, 1.5, z - 0.1, z + 0.1, gold, n=32, matrix=head)
    v.ball((0, -HAMMER, high + 0.05), 0.35, ruby, n=10)
    c.lathe([(1.4, low), (1.4, high)], steel, n=10, matrix=head)
    c.loft([[(x, y, z) for x, z in ((-0.35, -0.3), (0.35, -0.3), (0.35, 0.3), (-0.35, 0.3))] for y in (0.4, -3.0, -HAMMER + 1.0)], steel)
    k.prop("sumo_clock_hammer", "Clockwork repeater hammer", v, c, ground="rubber")


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=9)
    a.put(A + "Dial", 0, 0)
    a.put(A + "Arbor", 0, 0)
    a.put(A + "Case", 0, 0, solid=False)
    a.put(A + "Movement", 0, 0, solid=False)
    a.put(A + "Crown", 0, 0)
    a.put(A + "Loupe", 0, 0)
    a.put(A + "PusherTube", PUSHER[0], PUSHER[1], PUSHER[2], turn=-90)
    a.put(A + "Striker", HINGE_X, 0, turn=-90)
    for t in (30, 60, 120, 150, 210, 240, 300, 330):
        a.spawn(*at(t, 38), t + 180)
    for t in (45, 135, 225, 315):
        a.spawn(*at(t, 43.2), t + 90)
        a.light(*at(t, 40), 12, WARM, 10, 40)
        a.goal(*at(t - 45, 44.5))
    for t in (30, 150, 270):
        a.goal(*at(t, 9))
    for t in (60, 180, 300):
        a.goal(*at(t, 27))
    for t in range(0, 360, 60):
        a.light(*at(t, 24), 13, WHITE, 9, 38)
    a.light(0, 0, 16, WARM, 9, 38)
    for t in (0, 120, 240):
        a.light(*at(t, 18), -7, AMBER, 12, 30)  # on the movement
    a.light(0, 56, 7, WARM, 8, 22)
    a.light(0, -50, 6, (0.6, 0.8, 1.0), 8, 22)
    return a


dial()
case()
movement()
arbor()
crown()
pusher_tube()
striker()
loupe()
spare_wheels()
hands()
pusher()
hammer()

beat = dict(wait=3.2, warn=1.2, hold=0.6, back=2.2)
parts = [
    dict(type="turntable", model="sumo_clock_hour", position=kit.world(0, 0), startAngle=90, speedStart=-0.32, speedEnd=-0.6, speedUpTime=240, reach=16),
    dict(type="turntable", model="sumo_clock_minute", position=kit.world(0, 0), startAngle=-30, speedStart=-0.15, speedEnd=-0.3, speedUpTime=240, reach=32.5),
    dict(type="punch", model="sumo_clock_pusher", position=kit.world(*PUSHER), heading=-90, travel=10.0, windup=0.4, out=1.4, phase=0,
         warnSound="creak", hitSound="punch", reach=3, **beat),
    dict(type="snap", model="sumo_clock_hammer", position=kit.world(HINGE_X, 0, HINGE), heading=90, **{"from": -60, "to": 0}, windup=6, out=1.4, phase=3.6,
         warnSound="creak", hitSound="gong", reach=10,
         crush={"from": kit.world(HINGE_X + HAMMER - 1.5, -1.5, -0.5), "to": kit.world(HINGE_X + HAMMER + 1.5, 1.5, 2.4)}, **beat),
]
for i, (t, r, size, z, speed) in enumerate(SPARE):
    parts.append(kit.decor(A + "Spare" + "ABCD"[i], type="roll", position=kit.world(*at(t, r), z), heading=t, startAngle=0, speedStart=speed, speedEnd=speed, speedUpTime=60))
k.save(arena(), parts, safezone=35, environment={"theme": "night"})
