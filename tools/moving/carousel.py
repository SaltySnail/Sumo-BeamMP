"""Makes the arena Carousel: a fairground at night around a merry-go-round that one can drive on.

Run from the repo root: blender -b --factory-startup --python tools/moving/carousel.py

Seen from above, distances from the middle in m (east is +x):
    0 ..  7.2   fixed column with mirrors and an organ, on a plinth
  7.5 .. 18.5   the turning floor. Red wedges (to 14.6) are swept by the beam with the horses, blue ones are not
   19 .. 28     a level bridge east and west with a pirate boat swinging across, a ramp north and south, open in between
   28 .. 43     four boardwalks: east and west at 0, north (the mallet) and south (the jack-in-the-box) at UP
   30 .. 44     four saucers between them at 0. Bridges and ramps join it all to one long way round
Above it a canopy with horses turns along with the floor. Stalls stand on brackets outside the edges.
"""
import re
import sys
import time
from math import asin, atan2, cos, degrees, hypot, log, pi, radians, sin, sqrt, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector, at, around  # noqa: E402
from looks import X, Y, rbox  # noqa: E402

UP = 1.3  # height of the north and south boardwalk
LIP = 0.008  # m, one floor lies this much below another where they overlap: no wheel feels it and it does not flicker
RING_IN, RING, GAP = 7.18, 18.8, 0.06  # the solid rim of the floor goes on under what is around it, see ring_floor
IN, OUT, SAUCER_AT, SAUCER = 28.0, 43.0, 37.0, 7.0
HALF_EW, HALF_NS = 24.0, 22.0  # degrees to each side
k = kit.Kit("Carousel")


# ---------------------------------------------------------------- materials: 8 pictures

def ornament():
    """A painted fairground panel: gold frame, sunburst and a rosette"""
    x, y = X * 2 - 1, Y * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    edge = np.maximum(np.abs(x), np.abs(y))
    rgb = looks.tint(0.9 + 0.12 * looks.noise(6), (0.05, 0.32, 0.36))
    rgb = looks.mix(rgb, (0.93, 0.84, 0.62), ((np.sin(a * 16) > 0) & (r < 0.72)) * 0.95)
    for px, py in ((1, 1), (1, -1), (-1, 1), (-1, -1)):  # a fan in every corner
        q, b = np.hypot(x - px * 0.88, y - py * 0.88), np.arctan2(y - py * 0.88, x - px * 0.88)
        rgb = looks.mix(rgb, (0.86, 0.58, 0.16), (q < 0.36) * 1.0)
        rgb = looks.mix(rgb, (0.62, 0.05, 0.07), ((q < 0.33) & (np.sin(b * 24) > -0.2)) * 1.0)
    rgb = looks.mix(rgb, (0.86, 0.58, 0.16), ((r > 0.66) & (r < 0.74)) * 1.0)
    petal = 0.36 + 0.14 * np.abs(np.cos(a * 4))
    rgb = looks.mix(rgb, (0.86, 0.58, 0.16), (r < petal + 0.04) * 1.0)
    rgb = looks.mix(rgb, looks.tint(0.75 + 0.5 * r, (0.72, 0.06, 0.09)), (r < petal) * 1.0)
    rgb = looks.mix(rgb, (0.96, 0.9, 0.74), (r < 0.2 + 0.05 * np.cos(a * 8)) * 1.0)
    rgb = looks.mix(rgb, (0.86, 0.58, 0.16), (r < 0.1) * 1.0)
    rgb = looks.mix(rgb, looks.tint(0.8 + 0.3 * looks.noise(4), (0.88, 0.6, 0.18)), (edge > 0.9) * 1.0)
    return looks.mix(rgb, (0.35, 0.18, 0.04), ((edge > 0.885) & (edge < 0.9)) * 1.0)


rgb, height = looks.planks((0.8, 0.54, 0.31), count=8, worn=0.2)
BOARDS = dict(texture=k.texture("boards", rgb), normal=k.normal("boards", height, 3))
rgb, height = looks.planks((1.15, 1.12, 1.06), count=6, worn=0.0)
PAINT = dict(texture=k.texture("paint", rgb), normal=k.normal("paint", height, 3))
rgb, height = looks.quilt((0.95, 0.95, 0.95), count=3)
QUILT = dict(texture=k.texture("quilt", rgb), normal=k.normal("quilt", height, 5))
rgb, _ = looks.tiles(((0.93, 0.86, 0.68), (0.55, 0.07, 0.09)), count=4)
TILES = dict(texture=k.texture("tiles", rgb))
PANEL = dict(texture=k.texture("panel", ornament()))

RED, CREAM, BLUE, GOLD_ = (0.62, 0.02, 0.03), (0.9, 0.78, 0.55), (0.02, 0.16, 0.34), (0.95, 0.56, 0.12)
boards = k.material("boards", **BOARDS, rough=0.75)
beam = k.material("beam", (0.5, 0.36, 0.3), **BOARDS, rough=0.8)
red_wood, cream_wood = k.material("redwood", RED, **PAINT, rough=0.5), k.material("creamwood", CREAM, **PAINT, rough=0.55)
blue_wood, gold_wood = k.material("bluewood", BLUE, **PAINT, rough=0.5), k.material("goldwood", GOLD_, **PAINT, rough=0.45)
pink_wood = k.material("pinkwood", (0.85, 0.16, 0.36), **PAINT, rough=0.5)
tiles = k.material("tiles", **TILES, rough=0.45)
panel = k.material("panel", **PANEL, rough=0.4)
padding, white_padding = k.material("padding", (0.85, 0.03, 0.04), **QUILT, rough=0.45), k.material("whitepadding", (0.95, 0.86, 0.68), **QUILT, rough=0.45)
gold = k.material("gold", (0.9, 0.5, 0.1), rough=0.28, metal=0.7)
trim = k.material("trim", (1.0, 0.62, 0.08), rough=0.4, glow=(0.22, 0.11, 0.01))
red, cream = k.material("red", (0.66, 0.02, 0.03), rough=0.42), k.material("cream", (0.92, 0.82, 0.6), rough=0.5)
blue, teal = k.material("blue", (0.02, 0.1, 0.36), rough=0.4), k.material("teal", (0.02, 0.4, 0.42), rough=0.4)
pink, purple = k.material("pink", (0.95, 0.2, 0.45), rough=0.45), k.material("purple", (0.25, 0.04, 0.42), rough=0.4)
green, yellow = k.material("green", (0.05, 0.42, 0.12), rough=0.4), k.material("yellow", (0.98, 0.66, 0.05), rough=0.4)
white, black = k.material("white", (0.92, 0.9, 0.86), rough=0.35), k.material("black", (0.025, 0.02, 0.03), rough=0.4)
grey, brown = k.material("grey", (0.36, 0.4, 0.5), rough=0.4), k.material("brown", (0.26, 0.09, 0.03), rough=0.45)
dark = k.material("dark", (0.05, 0.025, 0.05), rough=0.8)
skin = k.material("skin", (0.95, 0.62, 0.48), rough=0.5)
floss = k.material("floss", (1.0, 0.36, 0.62), rough=0.95, glow=(0.2, 0.03, 0.09))
mirror = k.material("mirror", (0.75, 0.86, 0.95), rough=0.06, metal=1.0, glow=(0.05, 0.07, 0.09))
bulb = k.material("bulb", (1, 0.85, 0.5), glow=(1, 0.7, 0.28))
bulb_pink, bulb_blue = k.material("bulbpink", (1, 0.3, 0.6), glow=(1, 0.16, 0.42)), k.material("bulbblue", (0.3, 0.8, 1), glow=(0.12, 0.6, 1))
bulb_red = k.material("bulbred", (1, 0.15, 0.1), glow=(1, 0.08, 0.04))
window = k.material("window", (0.9, 0.45, 0.12), glow=(0.5, 0.2, 0.04))
STRIPES = (red, cream)
PARTY = (red, yellow, teal, pink, blue, green)


# ---------------------------------------------------------------- shapes

GR = (1 + 5 ** .5) / 2
ICO = [Vector(p).normalized() for p in ((-1, GR, 0), (1, GR, 0), (-1, -GR, 0), (1, -GR, 0), (0, -1, GR), (0, 1, GR), (0, -1, -GR), (0, 1, -GR), (GR, 0, -1), (GR, 0, 1), (-GR, 0, -1), (-GR, 0, 1))]
ICO_FACES = ((0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
             (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1))


def dots(m, points, radius, mat, far=False):
    """Small lamps: there are hundreds, so 20 triangles each, and 8 for those that nobody sees from close by. mat: one name, or some that take turns"""
    verts, faces = [p * radius for p in ICO], ICO_FACES
    if far:
        verts = [(radius, 0, 0), (0, radius, 0), (-radius, 0, 0), (0, -radius, 0), (0, 0, radius), (0, 0, -radius)]
        faces = [f for j in range(4) for f in ((j, (j + 1) % 4, 4), ((j + 1) % 4, j, 5))]
    for i, p in enumerate(points):
        m.add(verts, faces, mat if isinstance(mat, str) else mat[i % len(mat)], matrix=T(p))


def turned(m, profile, mats, n, matrix=None):
    """Like looks.revolve, but mats(side, segment) picks the material. The boards of flat faces run outwards, straight in every wedge"""
    count = len(profile)
    verts = [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for i in range(n) for r, z in profile]
    faces, names, uvs, wedge = [], [], [], {}
    for a in range(count):  # the segments next to each other with the same material are a wedge, wedge[a, i] is where its middle is
        first = next((i for i in range(n) if mats(a, i) != mats(a, i - 1)), None)
        i = 0
        while first is not None and i < n:
            long = next((q for q in range(1, n - i) if mats(a, (first + i + q) % n) != mats(a, (first + i) % n)), n - i)
            for q in range(long):
                wedge[a, (first + i + q) % n] = first + i + long / 2
            i += long
    for i in range(n):
        j = (i + 1) % n
        for a in range(count):
            b = (a + 1) % count
            (r0, z0), (r1, z1) = profile[a], profile[b]
            faces.append((i * count + a, j * count + a, j * count + b, i * count + b))
            names.append(mats(a, i))
            wide = 2 * pi * max(r0, r1) / n / 4
            if (a, i) in wedge:
                corners = [(r, 2 * pi * (q - wedge[a, i]) / n) for r, q in ((r0, i), (r0, i + 1), (r1, i + 1), (r1, i))]
                uvs.append([(r * cos(q) / 4, r * sin(q) / 4 + .5 + .625 * wedge[a, i]) for r, q in corners])
            elif abs(z1 - z0) < abs(r1 - r0):
                uvs.append([(r0 / 4, i * wide), (r0 / 4, (i + 1) * wide), (r1 / 4, (i + 1) * wide), (r1 / 4, i * wide)])
            else:
                uvs.append([(i * wide, z0 / 4), ((i + 1) * wide, z0 / 4), ((i + 1) * wide, z1 / 4), (i * wide, z1 / 4)])
    m.add(verts, faces, names, uvs=uvs, matrix=matrix)


def body(m, points, mat, n=8, matrix=None):
    """A soft shape along points (x, z, half its width along y, half its height)"""
    rings = []
    for i, (x, z, w, h) in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        d = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        rings.append([(x - d.y * h * sin(2 * pi * q / n), w * cos(2 * pi * q / n), z + d.x * h * sin(2 * pi * q / n)) for q in range(n)])
    m.loft(rings, mat, matrix=matrix)


def horse(m, matrix, coat, mane, saddle, blanket, detail=True):
    """A carved horse in a gallop, 3.9 m long, it looks at +x. Origin: the middle of its body, its lowest hoof is at -1.25"""
    go = lambda points, mat, n=8, y=0.0: body(m, points, mat, n, matrix @ T((0, y, 0)))
    spine = [(-1.14, .12, .1, .12), (-1.02, .1, .32, .36), (-.72, .08, .42, .46), (-.3, .01, .39, .41), (.1, 0, .38, .41), (.5, .05, .42, .47), (.86, .12, .33, .38), (1.02, .16, .12, .16)]
    go(spine, coat, 10)
    go([(.52, .12, .25, .42), (.88, .56, .2, .32), (1.08, .92, .16, .25), (1.18, 1.2, .14, .2), (1.2, 1.4, .08, .1)], coat)
    go([(1.0, 1.32, .1, .14), (1.2, 1.25, .17, .23), (1.46, 1.08, .13, .17), (1.7, .9, .1, .12), (1.84, .8, .1, .11), (1.92, .74, .05, .06)], coat)
    for s in (-1, 1):
        m.lathe([(.075, 0), (.06, .14), (.01, .3)], coat, n=5, matrix=matrix @ T((1.1, s * .1, 1.42)) @ R(radians(-12), 4, "Y"))
        m.ball((1.33, s * .135, 1.24), .045, black, n=6, matrix=matrix)
        m.ball((1.86, s * .07, .82), .025, black, n=4, matrix=matrix)
    # front legs, then hind legs: one of each reaches forward
    for y, leg in ((.22, [(.72, -.05, .17, .22), (1.05, -.3, .12, .14), (1.36, -.38, .09, .09), (1.32, -.68, .06, .065), (1.26, -.92, .06, .06)]),
                   (-.22, [(.7, -.05, .17, .22), (.86, -.42, .12, .14), (1.0, -.68, .09, .09), (.82, -.98, .06, .065), (.66, -1.1, .06, .06)]),
                   (.22, [(-.8, .0, .2, .3), (-.92, -.42, .14, .17), (-1.12, -.66, .09, .1), (-1.42, -.86, .06, .07), (-1.6, -1.02, .06, .06)]),
                   (-.22, [(-.78, .0, .2, .3), (-.62, -.42, .14, .17), (-.6, -.7, .09, .1), (-.86, -.96, .06, .07), (-.88, -1.12, .06, .06)])):
        go(leg, coat, 6, y)
        (x0, z0, _, _), (x1, z1, _, _) = leg[-2:]
        d = Vector((x1 - x0, z1 - z0)).normalized()
        go([(x1 - d.x * .02, z1 - d.y * .02, .07, .07), (x1 + d.x * .15, z1 + d.y * .15, .1, .11)], gold, 6, y)
    for i, (x, z, a) in enumerate(((1.12, 1.52, 150), (1.0, 1.36, 165), (.9, 1.14, 175), (.79, .93, 180), (.67, .74, 185), (.54, .58, 190))):
        c, s = cos(radians(a)), sin(radians(a))
        go([(x + .1, z - .08, .07, .13), (x + c * .2, z + s * .2, .075, .13), (x + c * .42, z + s * .42 - .06, .05, .08), (x + c * .58, z + s * .58 - .02, .01, .02)], mane, 6)
    go([(1.02, 1.5, .06, .06), (1.24, 1.5, .07, .07), (1.4, 1.32, .02, .02)], mane, 6)  # forelock
    go([(-1.06, .22, .06, .06), (-1.3, .42, .1, .12), (-1.62, .32, .13, .17), (-1.84, -.02, .13, .16), (-1.98, -.4, .08, .1), (-2.16, -.62, .01, .02)], mane)
    go([(x, z, w * 1.07 + .015, h * 1.07 + .015) for x, z, w, h in ((-.42, .03, .4, .425), (-.3, .01, .39, .41), (.1, 0, .38, .41), (.24, .015, .39, .425))], blanket, 10)
    go([(-.5, .56, .22, .08), (-.36, .5, .27, .1), (0, .43, .24, .09), (.2, .5, .2, .1), (.3, .6, .08, .05)], saddle)
    if detail:
        for p in (-.44, .26):  # golden borders of the blanket
            z = .03 if p < 0 else .017
            go([(p - .03, z, .445, .47), (p + .03, z, .445, .47)], gold, 10)
        go([(.98, .73, .195, .29), (1.03, .82, .19, .285)], blanket)  # collar
        go([(1.5, 1.045, .14, .18), (1.55, 1.01, .135, .17)], gold)  # bridle
        go([(1.2, 1.25, .18, .24), (1.245, 1.225, .18, .24)], gold)


COATS = ((white, yellow, red, blue), (black, cream, teal, red), (cream, brown, blue, pink), (brown, black, red, teal), (grey, white, purple, yellow), (white, pink, blue, purple))


def plaque(m, wide, high, matrix, mat=panel, frame=gold, deep=0.12, edge=0.12):
    """An upright picture in a frame around the origin, that faces -y"""
    x, z, d = wide / 2, high / 2, deep / 2
    verts = [(sx * x, y, sz * z) for y in (-d, d) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    m.add(verts, faces, mat, uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]] * 6, matrix=matrix)
    if frame:
        for s in (-1, 1):
            m.box((s * x, 0, 0), (edge, deep * 2, high + edge), frame, matrix=matrix)
            m.box((0, 0, s * z), (wide - edge * .9, deep * 1.7, edge), frame, matrix=matrix)


def scallops(m, points, drop, mats, z=0.0, thick=0.06, tips=None):
    """A fringe of round flaps along points (x, y): one between every two"""
    for i, (a, b) in enumerate(zip(points, points[1:])):
        a, b = Vector((*a, z)), Vector((*b, z))
        long, turn = (b - a).length, atan2(b.y - a.y, b.x - a.x)
        w = long / 2
        outline = [(-w, 0), (-w, -drop * .5), (-w * .62, -drop * .88), (0, -drop), (w * .62, -drop * .88), (w, -drop * .5), (w, 0)]
        m.prism(outline, thick, mats[i % len(mats)], matrix=T((a + b) / 2) @ R(turn, 4, "Z"))
        if tips:
            dots(m, [(a + b) / 2 - Vector((0, 0, drop + .06))], .12, tips)


def along(outline, step, out=0.0, close=True):
    """Points about step m apart along an outline, moved out m outwards"""
    outline = looks.inset(outline, -out) if out else outline
    pts, result = [Vector(p) for p in outline], []
    for a, b in zip(pts, pts[1:] + pts[:1] if close else pts[1:]):
        n = max(1, round((b - a).length / step))
        result += [tuple(a.lerp(b, i / n)) for i in range(n)]
    return result + [result[0] if close else tuple(pts[-1])]


def flag(m, top, mat, high=2.2, long=1.9):
    x, y, z = top
    m.tube([(x, y, z), (x, y, z + high)], .07, gold, n=6)
    m.ball((x, y, z + high + .1), .16, gold, n=8)
    m.loft([[(x + long * t, y + .22 * sin(t * 5) + s * .025, z + high - .1 - drop * (1 - t * .75) * .5 - t * .3) for s, drop in ((-1, 0), (1, 0), (1, 2), (-1, 2))] for t in (0.02, .25, .5, .75, 1)], mat)


PAINT = .008  # m that painted marks lie above the floor: flat, but high enough not to flicker


def decal(m, outline, mat, z=0.0, matrix=None):
    looks.plate(m, outline, z + PAINT, .05, mat, matrix=matrix)


def hazard(m, x0, x1, y0, y1, z=0.0, step=1.0, mats=(red_wood, cream_wood), matrix=None):
    """Slanted stripes in a frame: something strikes here"""
    if x1 - x0 > y1 - y0:  # across the long side. The matrix mirrors, both give closed shapes the right way out
        return hazard(m, y0, y1, x0, x1, z, step, mats, (matrix or M()) @ M(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
    lean, count = (x1 - x0) * .5, max(2, round((y1 - y0) / step))
    ys = [y0 + (y1 - y0 + lean) * i / count - lean for i in range(count + 1)]
    for i, (a, b) in enumerate(zip(ys, ys[1:])):
        shape, cut = [(x0, a), (x1, a + lean), (x1, b + lean), (x0, b)], []
        for low, sign in ((y0, 1), (y1, -1)):  # what sticks out of the frame is cut off
            cut = []
            for p, q in zip(shape, shape[1:] + shape[:1]):
                inside = [(v[1] - low) * sign >= -1e-9 for v in (p, q)]
                if inside[0]:
                    cut.append(p)
                if inside[0] != inside[1]:
                    t = (low - p[1]) / (q[1] - p[1])
                    cut.append((p[0] + (q[0] - p[0]) * t, low))
            shape = [p for j, p in enumerate(cut) if hypot(p[0] - cut[j - 1][0], p[1] - cut[j - 1][1]) > .01]
        if len(shape) > 2:
            area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(shape, shape[1:] + shape[:1]))
            if area > .02:
                decal(m, shape, mats[i % len(mats)], z, matrix)


def arrow(m, x, y, turn, mat, z=0.0, size=1.0):
    outline = [(size * a, size * b) for a, b in ((-.7, -1), (.1, -1), (.9, 0), (.1, 1), (-.7, 1), (.1, 0))]
    decal(m, outline, mat, z, T((x, y, 0)) @ R(radians(turn), 4, "Z"))


def words(m, text, size, mat, matrix, depth=.16):
    """Text that is read from -x"""
    looks.letters(m, text, size, depth, mat, matrix @ R(radians(-90), 4, "Z"))


OUTWARD = R(radians(-90), 4, "Z")  # what faces -y then faces -x, towards the middle of the arena


# ---------------------------------------------------------------- the merry-go-round

def ring_floor():
    v, c = Mesh(), Mesh()
    top = [(RING_IN, -.9), (17.2, -.9), (RING - .06, -.55), (RING, -.3), (RING, 0), (18.2, 0), (14.9, 0), (14.45, 0), (7.63, 0), (RING_IN, 0)]
    side = {0: dark, 1: gold, 2: red, 3: trim, 4: trim, 6: trim, 8: trim, 9: gold}

    def pick(a, i):
        if a == 7:
            return (red_wood, cream_wood)[i // 3 % 2] if i % 3 else gold_wood
        if a == 5:
            return (blue_wood, cream_wood)[i // 3 % 2]
        return side[a]
    turned(v, top, pick, 96)
    edge = [(cos(a) * (RING + .02), sin(a) * (RING + .02)) for a in (2 * pi * i / 48 for i in range(49))]
    scallops(v, edge, .75, (gold, red), z=-.3, thick=.05)
    dots(v, [(p[0] * 1.004, p[1] * 1.004, -.16) for p in edge[:-1]], .1, bulb)
    for i, a, p in around(12, 16.4):  # which way it turns
        arrow(v, *p, degrees(a) + 90, gold_wood, size=.75)
    # radius, height and corners. Moving parts don't collide with fixed things, so both rims go on under the ramps and the middle: no gap
    # for a wheel. They come up 1.5 cm where those end, so there is no lip either way
    out, into = RING + GAP, RING_IN - GAP
    rings = [(into - .02, .015, 16), (11.0, 0, 18), (14.9, 0, 26), (out + .07, .015, 36), (out + .16, -.05, 36), (17.4, -.9, 12), (8.2, -.9, 8), (into - .17, -.05, 16)]
    rows = [[(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for i in range(n)] for r, z, n in rings]
    verts, start, faces = [p for r in rows for p in r], [], []
    for r in rows:
        start.append((start[-1] + before) if start else 0)
        before = len(r)
    for a in range(len(rows)):
        b = (a + 1) % len(rows)
        na, nb, i, j = len(rows[a]), len(rows[b]), 0, 0
        while i < na or j < nb:  # sew two circles with different numbers of corners together
            if j == nb or i < na and (i + 1) / na <= (j + 1) / nb:
                faces.append((start[a] + i % na, start[b] + j % nb, start[a] + (i + 1) % na))
                i += 1
            else:
                faces.append((start[a] + i % na, start[b] + j % nb, start[b] + (j + 1) % nb))
                j += 1
    c.add(verts, faces, red)
    k.prop("sumo_fair_floor", "Merry-go-round floor", v, c, ground="asphalt_wet", friction=0.6)  # with more grip it snags tyres


CANOPY = 9.0


def canopy():
    """The roof with the horses, turns along with the floor. Origin on the floor. Decor: it is too high up to be hit"""
    v, n = Mesh(), 28
    a0 = [2 * pi * i / n for i in range(n)]
    rings = [[(r * cos(a), r * sin(a), z) for a in a0] for r, z in ((15.9, 10.0), (11.6, 11.5), (7.6, 13.4), (4.2, 15.5), (1.7, 17.4), (1.0, 18.4))]
    v.loft(rings, [STRIPES[i % 2] for i in range(n)])
    v.lathe([(16.0, CANOPY), (16.0, 10.05), (15.6, 10.1)], [red, gold, blue, gold], n=56)
    looks.annulus(v, 15.6, 16.35, CANOPY - .12, CANOPY + .16, gold, n=56)
    looks.annulus(v, 15.6, 16.3, 9.96, 10.2, gold, n=56)
    edge = [(16.2 * cos(a), 16.2 * sin(a)) for a in (2 * pi * i / 42 for i in range(43))]
    scallops(v, edge, 1.0, (red, cream, blue, cream), z=CANOPY - .08, tips=bulb)
    for i, a, p in around(14, 16.12):  # rounding boards with a crest
        turn = T((*p, 9.55)) @ R(a + pi / 2, 4, "Z")
        plaque(v, 2.5, .8, turn, edge=.1)
        v.prism([(-.95, .55), (-.6, 1.2), (0, 1.55), (.6, 1.2), (.95, .55)], .16, gold, matrix=turn)
        v.ball((0, -.1, .95), .3, mirror, n=8, scale=(1, .4, 1), matrix=turn)
    for i in range(0, n, 2):  # bulbs along the seams of the roof
        for r, z in ((13.8, 10.78), (11.6, 11.56), (9.6, 12.5), (7.6, 13.46), (5.9, 14.5)):
            dots(v, [(r * cos(a0[i]), r * sin(a0[i]), z)], .16, bulb, far=True)
    v.lathe([(1.1, 18.3), (1.35, 18.6), (.7, 19.0), (.95, 19.5), (.5, 20.1), (.12, 20.5)], gold, n=14)
    flag(v, (0, 0, 20.3), red, 2.6, 2.6)
    v.lathe([(15.5, CANOPY + .02), (15.5, CANOPY + .1)], blue, n=28)
    for r, count in ((14.2, 28), (7.0, 14)):
        looks.annulus(v, r - .2, r + .2, CANOPY - .1, CANOPY + .05, gold, n=28)
        dots(v, [(*p, CANOPY - .14) for _, _, p in around(count, r)], .13, bulb)
    for i, a, p in around(8, 1):
        r, z = (12.6, 6.0) if i % 2 else (9.2, 6.5)
        place = T((p[0] * r, p[1] * r, z)) @ R(a + pi / 2, 4, "Z") @ M.Scale(1.12, 4)
        horse(v, place, *COATS[i % 6], detail=False)
        x, y = p[0] * r, p[1] * r
        v.tube([(x, y, z - 1.0), (x, y, CANOPY + .05)], .075, gold, n=6)
        v.ball((x, y, z - 1.05), .15, gold, n=6)
    k.decor("Carousel_Canopy", v)


SWEEP = radians(20)


def on_beam(r, side=0.0):
    a = tan(SWEEP) * log(r / 5.0)
    return Vector((r * cos(a), r * sin(a), 0)), a + SWEEP  # place, direction it runs in


def sweeper():
    """Two padded beams with horses galloping over them. Turns clockwise, the tips trail so cars slide out"""
    v, c = Mesh(), Mesh()
    looks.revolve(v, [(4.56, .45), (5.75, .45), (5.75, 1.25), (5.5, 1.45), (4.56, 1.45)], [gold, red, gold, gold, gold], n=40)
    dots(v, [(*p, .85) for _, _, p in around(24, 5.78)], .1, bulb)
    looks.revolve(c, [(4.56, .45), (5.75, .45), (5.75, 1.45), (4.56, 1.45)], red, n=10)
    stations = [5.3, 7.55, 9.8, 12.05, 14.2]
    for half in range(2):
        spin = R(pi * half, 4, "Z")

        def section(r, w, low, high, round_=.2):
            p, d = on_beam(r)
            s = Vector((-sin(d), cos(d), 0))
            shape = [(-w + round_, low), (w - round_, low), (w, low + round_), (w, high - round_), (w - round_, high), (-w + round_, high), (-w, high - round_), (-w, low + round_)]
            return [p + s * a + Vector((0, 0, z)) for a, z in shape]
        for i in range(8):  # stuffed segments with golden straps between them
            r0, r1 = 5.6 + i * 1.08, 5.6 + (i + 1) * 1.08
            v.loft([section(r0 + .05, .44, .5, 1.36), section(r0 + .2, .56, .45, 1.45), section(r1 - .2, .56, .45, 1.45), section(r1 - .05, .44, .5, 1.36)], (padding, white_padding)[i % 2], uv=1.6, matrix=spin)
            v.loft([section(r1 - .07, .52, .47, 1.42), section(r1 + .07, .52, .47, 1.42)], gold, matrix=spin)
        v.loft([section(5.4, .3, .6, 1.3), section(14.3, .3, .6, 1.3)], gold, matrix=spin)
        p, d = on_beam(14.45)
        v.ball((p.x, p.y, .98), .52, red, n=14, matrix=spin)
        v.ball((p.x + .3, p.y + .15, 1.0), .34, bulb_red, n=10, matrix=spin)
        c.loft([[(q.x - sin(d) * w, q.y + cos(d) * w, z) for w, z in ((-.52, .45), (.52, .45), (.52, 1.45), (-.52, 1.45))]
                for q, d in (on_beam(r) for r in stations)], red, matrix=spin)
        for j, (r, scale) in enumerate(((8.2, .8), (12.1, .98))):
            q, d = on_beam(r)
            place = spin @ T((q.x, q.y, 1.62 + 1.25 * scale)) @ R(atan2(q.y, q.x) - pi / 2, 4, "Z") @ R(radians(-6 + 12 * j), 4, "Y") @ M.Scale(scale, 4)
            horse(v, place, *COATS[(2 * half + 3 * j) % 6])
            top = 1.62 + 1.25 * scale + 1.6 * scale
            looks.barber(v, spin @ Vector((q.x, q.y, 1.4)), spin @ Vector((q.x, q.y, top)), .075, (gold, cream), 3, n=6, step=.3)
            v.ball(spin @ Vector((q.x, q.y, top + .1)), .17, gold, n=8)
            c.box((.1, 0, .1), (2.5, .85, 2.1), red, matrix=place)
    k.prop("sumo_fair_sweeper", "Merry-go-round beam with horses", v, c, ground="rubber")


def core():
    v, c = Mesh(), Mesh()
    v.lathe([(6.4, -1.3), (7.12, -.9), (7.12, -.02), (7.05, .01)], [gold, panel, gold, dark, tiles], n=48)
    looks.annulus(v, 6.55, 7.1, -.06, .03, trim, n=48)
    looks.annulus(v, 4.18, 6.45, -.06, .03, tiles, n=48)
    v.lathe([(4.2, .05), (4.2, 1.75)], [blue, blue, blue], n=32)
    c.lathe([(7.12, -1.2), (7.12, 0), (6.7, .03)], red, n=32)
    c.lathe([(4.2, 0), (4.2, 1.72), (5.0, 1.85), (5.0, 7.0), (3.6, 8.0)], red, n=16)
    v.lathe([(4.2, 1.7), (5.0, 1.8), (5.05, 2.1), (4.6, 2.2), (4.6, 6.6), (5.05, 6.8), (5.25, 7.1), (4.9, 7.5), (3.9, 7.8), (3.9, CANOPY - .2)],
            [gold, red, gold, blue_wood, gold, red, gold, blue, cream, gold, gold], n=36)
    dots(v, [(*p, 1.95) for _, _, p in around(28, 5.08)], .1, bulb)
    dots(v, [(*p, 6.96) for _, _, p in around(28, 5.24)], .12, bulb)
    for i, a, p in around(8, 4.68):
        turn = T((*p, 0)) @ R(a + pi / 2, 4, "Z")
        if i % 2 == 0:  # organ: pipes in a wooden front, with a shelf and a crest
            rbox(v, (0, .02, 2.75), (3.0, .3, 1.0), red_wood, r=.05, matrix=turn)
            rbox(v, (0, -.1, 3.3), (3.1, .5, .14), gold, r=.04, matrix=turn)
            for q in range(9):
                high = 5.9 - abs(q - 4) * .3
                x = (q - 4) * .32
                v.lathe([(.05, 3.35), (.13, 3.6), (.13, high), (.16, high + .06)], gold, n=6, matrix=turn @ T((x, -.12, 0)))
                v.box((x, -.25, 3.75), (.12, .06, .14), black, matrix=turn)
            for q in range(12):  # keys
                v.box(((q - 5.5) * .21, -.2, 2.95), (.17, .12, .3), (white, white, black)[q % 3], matrix=turn)
            v.prism([(-1.5, 6.0), (-1.1, 6.45), (0, 6.75), (1.1, 6.45), (1.5, 6.0)], .3, red, matrix=turn)
        else:  # tall mirror between two painted panels
            plaque(v, 1.7, 3.9, turn @ T((0, 0, 4.4)), mat=mirror, edge=.16)
            dots(v, [turn @ Vector((s * .87, -.16, z)) for s in (-1, 1) for z in (2.7, 3.4, 4.1, 4.8, 5.5, 6.2)], .08, bulb)
            v.ball((0, -.12, 6.35), .3, gold, n=10, scale=(1.4, .5, 1), matrix=turn)
    # the machine below, a spinning top that floats
    n, a0 = 32, [2 * pi * i / 32 for i in range(32)]
    v.loft([[(r * cos(a), r * sin(a), z) for a in a0] for r, z in ((.5, -15), (1.6, -13.4), (3.6, -11), (7.5, -8), (11.6, -5.4), (14.6, -3.2), (15.6, -1.9))], [(red, cream)[i // 2 % 2] for i in range(n)])
    v.lathe([(15.7, -2.0), (16.0, -1.8), (16.0, -1.4), (15.6, -1.25)], gold, n=48)
    v.lathe([(1.2, -14.2), (1.7, -14.6), (.9, -15.4), (1.2, -16), (.6, -17), (.08, -18.4)], gold, n=14)
    c.lathe([(.6, -17), (3.6, -11), (11.6, -5.4), (15.8, -1.9), (15.8, -1.3)], red, n=16)
    dots(v, [(*p, -1.6) for _, _, p in around(48, 16.05)], .15, bulb, far=True)
    for r, z in ((11.75, -5.4), (7.65, -8), (3.75, -11)):
        looks.annulus(v, r - .4, r + .08, z - .14, z + .14, gold, n=32)
        dots(v, [(*p, z) for _, _, p in around(round(r * 2), r + .1)], .15, bulb, far=True)
    k.static("Carousel_Core", v, c)


# ---------------------------------------------------------------- floors

def trestle(m, rows, low):
    """Posts below a boardwalk, with cross-bracing to the next post in both directions. rows: rows of points (x, y)"""
    for row in rows:
        for p in row:
            m.box((*p, (low - .7) / 2), (.34, .34, -low - .7), beam)
            m.ball((*p, low), .26, gold, n=6)
    for a, b in [pair for row in (*rows, *zip(*rows)) for pair in zip(row, row[1:])]:
        for z in (-1.6, low + .6):
            m.tube([(*a, z), (*b, z)], .13, beam, n=4)
        m.tube([(*a, -1.4), (*b, low + .7)], .1, beam, n=4)
        m.tube([(*b, -1.4), (*a, low + .7)], .1, beam, n=4)


def boardwalk(name, half, floor, marks):
    v, c = Mesh(), Mesh()
    outline = looks.sector(IN, OUT, -half, half, 4)
    looks.plate(v, outline, 0, .8, floor, red_wood, trim=trim, width=.45, band=.3)
    looks.plate(c, outline, 0, .8, boards)
    edge = along(outline, 1.25, .04)
    scallops(v, edge, .8, (red, cream), z=-.32)
    dots(v, [(*p, -.2) for p in edge[::3]], .1, bulb)
    trestle(v, [[at(a, r) for a in (-half + 3, -half / 3, half / 3, half - 3)] for r in (IN + 1.5, OUT - 1.5)], -5.5)
    marks(v)
    k.static(name, v, c)


def marks_ew(m):  # a target where the boat bridge lands
    place = T((35.5, 0, 0))
    for i in range(24):
        a, long = 15 * i, i % 2 == 0
        decal(m, [at(a + .3, 1.3), at(a + .3, 4.6), at(a + 14.7, 4.6), at(a + 14.7, 1.3)], (blue_wood, cream_wood)[i % 2], matrix=place)
        if i % 3 == 0:
            decal(m, [at(a - 6, 1.9), at(a, 4.5), at(a + 6, 1.9)], red_wood, PAINT, place)
    looks.annulus(m, 4.65, 5.1, -.03, PAINT, gold_wood, n=40, matrix=place)
    looks.annulus(m, .6, 1.25, -.03, 2 * PAINT, gold_wood, n=24, matrix=place)
    looks.annulus(m, .02, .55, -.03, 2 * PAINT, red_wood, n=24, matrix=place)
    for s in (-1, 1):
        for i in range(3):
            arrow(m, *at(s * (14 + i * 2.5), 36), s * (104 + i * 2.5), gold_wood)


def marks_north(m):  # what the mallet hits. x here is y in the arena
    looks.annulus(m, 2.3, 3.01, -.03, 2 * PAINT, gold_wood, n=48, matrix=T((35.3, 0, 0)))
    for i in range(24):
        a = 15 * i
        decal(m, [at(a, 3.0), at(a, 3.8), at(a + 7.5, 3.8), at(a + 15, 3.8), at(a + 15, 3.0), at(a + 7.5, 3.0)], (red_wood, cream_wood)[i % 2], matrix=T((35.3, 0, 0)))
    looks.annulus(m, 3.79, 4.05, -.03, 2 * PAINT, gold_wood, n=48, matrix=T((35.3, 0, 0)))
    for r0, r1, mat in ((1.55, 2.33, red_wood), (.85, 1.55, cream_wood), (.02, .85, red_wood)):
        looks.annulus(m, r0, r1, -.03, PAINT, mat, n=32, matrix=T((35.3, 0, 0)))
    for s in (-1, 1):
        for i in range(2):
            arrow(m, *at(s * (13 + i * 2.6), 36), s * (103 + i * 2.6), gold_wood)


JACK_X = -8.5  # the lane of the jack-in-the-box, x in the arena


def marks_south(m):  # its lane. Here x is -y of the arena and y is x
    hazard(m, 29.4, 39.0, JACK_X - 1.9, JACK_X + 1.9, step=1.2)
    for s in (-1, 1):
        decal(m, [(29.4, JACK_X + s * 2.12 - .14), (39.0, JACK_X + s * 2.12 - .14), (39.0, JACK_X + s * 2.12 + .14), (29.4, JACK_X + s * 2.12 + .14)], gold_wood)
    for i in range(3):
        arrow(m, *at(9 + i * 2.6, 36), 99 + i * 2.6, gold_wood)


def saucer(name, a_wood, a):
    """A round platform like the saucer of a teacup ride, the cup hangs below it"""
    v, c = Mesh(), Mesh()
    profile = [(.3, -.6), (6.6, -.6), (SAUCER, -.3), (SAUCER, 0), (SAUCER - .45, 0), (4.4, 0), (4.0, 0), (1.5, 0), (.3, 0)]

    def pick(s, i):
        if s in (4, 6):
            return (a_wood, cream_wood)[(i + s // 6 * 2) // (4 if s == 4 else 2) % 2]
        return {0: dark, 1: gold, 2: trim, 3: trim, 5: gold_wood, 7: gold_wood, 8: gold}[s]
    turned(v, profile, pick, 48)
    v.lathe([(.2, -.4), (.35, .012), (.3, .02)], gold, n=16)
    v.lathe([(1.4, -4.6), (2.2, -4.3), (3.4, -3.2), (4.1, -1.8), (4.3, -.8), (4.2, -.55)], [gold, a, cream, a, gold, gold, gold], n=32)
    v.lathe([(.4, -5.9), (1.1, -5.4), (.8, -5.0), (1.6, -4.5)], gold, n=16)
    v.tube([(4.2, 0, -1.2), (5.4, 0, -1.3), (5.7, 0, -2.2), (4.9, 0, -3.0), (3.6, 0, -3.2)], .22, gold, n=8)
    dots(v, [(*p, -.45) for _, _, p in around(32, SAUCER - .1)], .12, (bulb, bulb_pink if a is pink else bulb_blue))
    looks.plate(c, looks.circle(SAUCER, 48), 0, .6, boards)  # as round as what one sees: the bridges end at its edge
    c.lathe([(1.4, -4.6), (4.1, -1.8), (4.2, -.61)], red, n=12)
    k.static(name, v, c)


BLEND = .3  # the part of a ramp at both ends in which it bends from level to its slope


def rise(t):
    """How far up a ramp is at t (0..1) of its length: level at both ends and round in between, no edge anywhere"""
    t = min(1.0, max(0.0, t))
    if t > .5:
        return 1 - rise(1 - t)
    return (t * t / (2 * BLEND) if t < BLEND else t - BLEND / 2) / (1 - BLEND)


def edge_at(outline, y, middle, side):
    """x of the edge of a floor on the line at y, the nearest one before (side -1) or after (1) middle"""
    found = []
    for (x0, y0), (x1, y1) in zip(outline, outline[1:] + outline[:1]):
        if min(y0, y1) - 1e-9 <= y <= max(y0, y1) + 1e-9 and abs(y1 - y0) > 1e-9:
            found.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
    return min((x for x in found if (x - middle) * side > 0), key=lambda x: abs(x - middle))


def road(wide, up, start, end, middle, stripes=(), seen_start=None):
    """A bridge or ramp from one floor to another as one piece. start and end: the outlines of these floors, seen from the origin of the
    road, which runs to +x. It ends exactly at their edges, corner on corner and at the same height, so nothing overlaps or sticks out
    and their gold rims are the only line across. up: m the end lies higher. middle: x of a place on the road.
    The solid one goes on under both floors. seen_start: the visible one begins at this outline, for a floor that turns: there the solid
    one begins at start. Returns the visible mesh, the solid one and bend(mesh), which gives level details the shape of the road"""
    w, trim_wide, deep, band = wide / 2, .35, .5, .25

    def build(m, start, solid):
        ends = [lambda y, o=start: edge_at(o, y, middle, -1), lambda y: edge_at(end, y, middle, 1)]
        ys = [w, trim_wide - w, w - trim_wide, -w]
        for outline, x in zip((start, end), ends):
            ys += [py for px, py in outline if abs(py) < w - .02 and abs(x(py) - px) < 1e-6]
        ys += [y for y in np.linspace(-w, w, 9) if min(abs(y - q) for q in ys) > .3]
        ys = sorted(y for i, y in enumerate(ys) if all(abs(y - q) > .005 for q in ys[:i]))
        n = 30 if up else 8
        rows = [[(ends[0](y) + (ends[1](y) - ends[0](y)) * i / n, y, 0.0) for y in ys] for i in range(n + 1)]
        if solid:  # on under the floors
            if not seen_start:
                rows.insert(0, [(x - .25, y, -.01) for x, y, _ in rows[0]])
            rows.append([(x + .25, y, -.01) for x, y, _ in rows[-1]])
        k_, count = len(ys), len(rows)
        verts = [p for row in rows for p in row] + [(x, y, z - deep) for row in rows for x, y, z in row]
        low = k_ * count
        faces, mats = [], []
        for i in range(count - 1):
            a, b = i * k_, (i + 1) * k_
            for j in range(k_ - 1):
                rim = j == 0 or j == k_ - 2 or abs(ys[j]) > w - trim_wide - .001 and abs(ys[j + 1]) > w - trim_wide - .001
                faces += [(a + j, b + j, b + j + 1, a + j + 1), (low + a + j, low + a + j + 1, low + b + j + 1, low + b + j)]
                mats += [trim if rim and not solid else boards, red_wood]
        if solid:
            for i in range(count - 1):
                a, b = i * k_, (i + 1) * k_
                faces += [(low + a, low + b, b, a), (a + k_ - 1, b + k_ - 1, low + b + k_ - 1, low + a + k_ - 1)]
        else:
            belt = len(verts)
            verts += [(row[j][0], row[j][1], -band) for row in rows for j in (0, -1)]
            for i in range(count - 1):
                a, b, c, d = i * k_, (i + 1) * k_, belt + 2 * i, belt + 2 * i + 2
                faces += [(low + a, low + b, d, c), (c, d, b, a), (a + k_ - 1, b + k_ - 1, d + 1, c + 1), (c + 1, d + 1, low + b + k_ - 1, low + a + k_ - 1)]
                mats += [red_wood, trim, trim, red_wood]
        for i, turned_ in ((0, False), (count - 1, True)):
            a = i * k_
            if solid:
                caps = [tuple([a + j for j in range(k_)] + [low + a + j for j in range(k_ - 1, -1, -1)])]
            else:
                caps = [tuple([a + j for j in range(k_)] + [belt + 2 * i + 1] + [low + a + j for j in range(k_ - 1, -1, -1)] + [belt + 2 * i])]
            faces += [f[::-1] if turned_ else f for f in caps]
            mats.append(red_wood)
        m.add(verts, faces, boards if solid else mats, uv=4.0)

    def bend(m):
        for v in m.bm.verts:
            y = min(w, max(-w, v.co.y))
            x0, x1 = edge_at(start, y, middle, -1), edge_at(end, y, middle, 1)
            v.co.z += up * rise((v.co.x - x0) / (x1 - x0))
        m.bm.normal_update()
    v, c = Mesh(), Mesh()
    build(v, seen_start or start, False)
    build(c, start, True)
    first, last = [max(edge_at(start, s * w, middle, -1) for s in (-1, 1)), min(edge_at(end, s * w, middle, 1) for s in (-1, 1))]
    for s in (-1, 1):
        x0, x1 = edge_at(start, s * w, middle, -1) + .3, edge_at(end, s * w, middle, 1) - .3
        side = [(x, s * (w + .04)) for x in np.linspace(x0, x1, max(3, round((x1 - x0) / 1.1) + 1))]
        scallops(v, [(x, s * (w - .015)) for x, _ in side], .6, (red, cream), z=-.24)  # right against the rim
        dots(v, [(x, y + s * .02, -.13) for x, y in side], .09, bulb)
        y = s * (w - .7)
        v.loft([[(x, y - .15, -1.02), (x, y + .15, -1.02), (x, y + .15, -.48), (x, y - .15, -.48)] for x in np.linspace(x0 + .5, x1 - .5, 13 if up else 2)], beam)  # clear of the fringes of the floors
    n = max(2, round((last - first) / 1.8))
    for i in range(n):
        x = first + (last - first) * (i + .5) / n
        rbox(v, (x, 0, -.7), (.26, wide - 1.0, .36), beam, r=.05)
        v.tube([(x - .7, (w - .7) * (-1) ** i, -.88), (x + .7, (w - .7) * (-1) ** (i + 1), -.88)], .07, gold, n=6)
    for x in stripes:  # arrows of small pieces, they bend with the road
        for a, b, c_, d in (((-.7, -1), (.1, -1), (.9, 0), (.1, 0)), ((.1, 0), (.9, 0), (.1, 1), (-.7, 1))):
            a, b, c_, d = Vector(a), Vector(b), Vector(c_), Vector(d)
            grid = [[a.lerp(b, i / 5).lerp(d.lerp(c_, i / 5), j / 5) for i in range(6)] for j in range(6)]
            verts = [(x + p.x, p.y, z) for z in (PAINT, -.05) for row in grid for p in row]
            faces = [(j * 6 + i, j * 6 + i + 1, j * 6 + i + 7, j * 6 + i + 6) for j in range(5) for i in range(5)]
            faces += [tuple(36 + i for i in f[::-1]) for f in faces]
            rim = [i for i in range(5)] + [5 + 6 * i for i in range(5)] + [35 - i for i in range(5)] + [30 - 6 * i for i in range(5)]
            faces += [(q, p, 36 + p, 36 + q) for p, q in zip(rim, rim[1:] + rim[:1])]
            v.add(verts, faces, gold_wood, uv=4.0)
    if up:
        bend(v)
        bend(c)
    return v, c


def seen_from(outline, origin, heading, mirror=1):
    """The outline of a floor as seen from a place on the ground that looks in a direction (degrees). mirror -1: left and right swapped"""
    turn = R(radians(-heading), 2)
    points = [turn @ (Vector(p) - Vector(origin)) for p in outline]
    return [(p.x, p.y * mirror) for p in points]


def walk_outline(half, turn=0.0):
    return [tuple(R(radians(turn), 2) @ Vector(p)) for p in looks.sector(IN, OUT, -half, half, 4)]


def way_out(half, up, stripes=()):
    """From the merry-go-round to a boardwalk. x: from the edge of the hole that the floor turns in"""
    start = RING + GAP
    return road(7.2, up, seen_from(looks.circle(start, 96), (start, 0), 0), seen_from(walk_outline(half), (start, 0), 0), (IN - start) / 2, stripes,
                seen_start=seen_from(looks.circle(RING + .025, 96), (start, 0), 0))


def boat_bridge():
    """Level, with the frame of the pirate boat over it. x: from the middle of the arena"""
    start = RING + GAP
    v, c = way_out(HALF_EW, 0)
    x0, x1 = BOAT_AT - 1.9 - start, BOAT_AT + 1.9 - start
    hazard(v, x0, x1, -3.2, 3.2, step=.92)
    for x in (BOAT_AT - 3.45 - start, BOAT_AT + 3.45 - start):
        for s in (-1, 1):
            foot, top = Vector((x, s * 5.5, -1.1)), Vector((x, 0, BOAT_HIGH + .25))
            looks.barber(v, foot, top, .27, (red, cream, gold, cream), 4, n=8, step=.5)
            v.ball(foot, .46, gold, n=10)
            c.tube([foot, top], .27, red, n=6)
            for q in range(6):
                p = foot.lerp(top, .18 + q * .13)
                dots(v, [(p.x, p.y + s * .27, p.z + .1)], .13, bulb)
        rbox(v, (x, 0, -1.1), (.45, 11.2, .5), beam, r=.08)
        c.box((x, 0, -1.1), (.45, 11.2, .5), red)
        looks.rope(v, (x, -2.4, 5.4), (x, 2.4, 5.4), .5, .05, gold)
        out = -1 if x < 4 else 1
        turn = T((x + out * .3, 0, BOAT_HIGH + .25)) @ R(radians(90), 4, "Z") @ R(radians(90), 4, "X")
        v.lathe([(1.15, -.12), (1.15, .12)], [gold, red, red], n=24, matrix=turn)
        looks.plate(v, looks.star(.95, .42), .2, .36, gold, matrix=turn)
        dots(v, [turn @ Vector((*p, s * .14)) for _, _, p in around(12, 1.02) for s in (-1, 1)], .1, bulb)
    v.tube([(BOAT_AT - 3.7 - start, 0, BOAT_HIGH), (BOAT_AT + 3.7 - start, 0, BOAT_HIGH)], .2, gold, n=12)
    k.static("Carousel_BoatBridge", v, c)


BOAT_AT, BOAT_HIGH, KEEL = 23.7, 10.0, 9.58


def boat():
    """A pirate boat, its keel follows a circle around the axle. Swings along y"""
    v, c = Mesh(), Mesh()

    def section(deg, grow=0.0):
        t = abs(deg) / 21
        a, w = radians(deg), 1.45 * (1 - .82 * t ** 2.6) + grow
        low, high = KEEL - 1.5 * t ** 2.2 + grow, KEEL - 2.2 - 1.5 * t ** 2.2
        spots = [(-.25 * w, low), (.25 * w, low), (.72 * w, low - .4), (.98 * w, low - 1.1), (1.05 * w, high), (.86 * w, high), (.84 * w, high + .55),
                 (-.84 * w, high + .55), (-.86 * w, high), (-1.05 * w, high), (-.98 * w, low - 1.1), (-.72 * w, low - .4)]
        return [(x, r * sin(a), -r * cos(a)) for x, r in spots]
    stations = [-21, -17.5, -13, -8, -3, 3, 8, 13, 17.5, 21]
    v.loft([section(d) for d in stations], [gold, red_wood, boards, boards, gold, gold, dark, gold, gold, boards, boards, red_wood], uv=2.5)
    for part in (range(-13, 14, 2),):  # padding and a golden line along both sides
        for s in (-1, 1):
            pts = []
            for d in part:
                t = abs(d) / 21
                a, w, low = radians(d), 1.45 * (1 - .82 * t ** 2.6), KEEL - 1.5 * t ** 2.2
                pts.append((s * (w + .02), (low - 1.15) * sin(a), -(low - 1.15) * cos(a)))
            v.tube(pts, .13, gold, n=6)
            for q in range(1, len(pts), 2):
                p = pts[q]
                v.lathe([(.26, 0), (.26, .1)], [gold, window, window], n=10, matrix=T((p[0], p[1], p[2] + .55)) @ R(radians(90 * s), 4, "Y"))
    for s in (-1, 1):  # a horse's head would be too sweet: a golden dragon in front, a curl and lantern behind
        a = radians(21)
        y, z = (KEEL - 2.2) * sin(a) * s, -(KEEL - 2.6) * cos(a)
        turn = T((0, y, z)) @ R(radians(90 * s), 4, "Z")
        body(v, [(-.5, -.9, .3, .4), (.1, -.3, .24, .34), (.35, .4, .2, .28), (.2, 1.05, .17, .22), (.4, 1.5, .16, .2)], gold, 8, turn)
        body(v, [(.15, 1.55, .12, .14), (.45, 1.6, .24, .27), (.85, 1.45, .18, .2), (1.2, 1.35, .13, .12), (1.3, 1.33, .05, .05)], gold, 8, turn)
        body(v, [(.4, 1.32, .13, .06), (.8, 1.1, .12, .07), (1.08, 1.02, .05, .04)], red, 6, turn)
        for q in (-1, 1):
            v.ball((.62, q * .19, 1.68), .09, bulb_red, n=6, matrix=turn)
            v.tube([(.35, q * .14, 1.75), (.1, q * .24, 2.05), (-.2, q * .28, 2.1)], [.08, .06, .01], cream, n=6, matrix=turn)
        for q in range(5):
            v.prism([(-.16, 0), (.16, 0), (-.12, .34)], .06, red, matrix=turn @ T((.02 - .12 * abs(q - 2), 0, -.1 + q * .38)))
    for y in (-2.0, 0, 2.0):  # benches with a rail
        z = -(KEEL - 1.75) + .06 * y * y
        rbox(v, (0, y, z + .35), (2.3, .5, .16), red, r=.05)
        v.tube([(-1.1, y + .4, z + .8), (1.1, y + .4, z + .8)], .05, gold, n=6)
    for s in (-1, 1):  # arms to the axle
        for y in (-2.3, 2.3):
            looks.barber(v, (s * 1.28, y, -7.35), (s * 1.75, y * .06, -.2), .13, (red, cream), 3, n=8, step=.3)
        rbox(v, (s * 1.52, 0, -3.7), (.16, 2.3, .16), gold, r=.03)
        looks.revolve(v, [(.24, -.22), (.62, -.22), (.62, .22), (.24, .22)], gold, n=16, matrix=T((s * 1.75, 0, 0)) @ R(radians(90), 4, "Y"))
        c.loft([[(s * x, y + e * w, z) for e, w in ((-1, .2), (1, .2))] + [(s * (x + .25), y + e * w, z) for e, w in ((1, .2), (-1, .2))]
                for x, y, z in ((1.2, 0, -7.4), (1.45, 0, -4), (1.6, 0, -.8))], red)
    v.tube([(0, 0, -8), (0, 0, -2.2)], .1, brown, n=8)  # mast with a striped sail and the black flag
    n = 6
    front = [(-1.12 + 2.24 * i / n, .16 + .28 * sin(pi * i / n)) for i in range(n + 1)]
    v.loft([[(x * w, y * bulge + .1, z) for x, y in front] + [(x * w, y * bulge + .05, z) for x, y in reversed(front)]
            for z, w, bulge in ((-6.4, 1, .6), (-5.6, .98, 1.5), (-4.8, .95, 1.5), (-4.0, .9, .6))], [(red, cream)[i % 2] for i in range(n)] + [cream] + [(red, cream)[i % 2] for i in range(n)][::-1] + [cream])
    for z, w in ((-6.45, 1.2), (-3.95, 1.1)):
        v.tube([(-w, .12, z), (w, .12, z)], .06, brown, n=6)
    dots(v, [(s * 1.52 * (1 - .5 * (d / 14) ** 2), (KEEL - 2.24) * sin(radians(d)), -(KEEL - 2.12 - (d / 21) ** 2) * cos(radians(d))) for s in (-1, 1) for d in range(-13, 14, 3)], .09, bulb)
    rows = []
    for d in (-20.5, -15.5, -9, -3, 3, 9, 15.5, 20.5):
        s = section(d)
        rows.append([s[i] for i in (0, 1, 3, 4, 9, 10)])
    c.loft(rows, red)
    for s in (-1, 1):
        a = radians(21) * s
        c.box((0, (KEEL - 2.0) * sin(a), -(KEEL - 3.3) * cos(a)), (.5, .9, 2.0), red)
    k.prop("sumo_fair_boat", "Pirate swing boat", v, c, ground="rubber")


# ---------------------------------------------------------------- the mallet and the jack-in-the-box

MALLET, HINGE = 8.2, 2.7  # m from the hinge to its head, height of the hinge


def mallet():
    v, c = Mesh(), Mesh()
    looks.barber(v, (0, .5, 0), (0, -MALLET + .2, 0), .3, (red, cream), 4, n=16, step=.35)
    v.lathe([(.95, -.05), (.95, .05)], gold, n=20, matrix=R(radians(90), 4, "Y"))
    looks.revolve(v, [(.3, -.95), (.62, -.95), (.62, .95), (.3, .95)], gold, n=20, matrix=R(radians(90), 4, "Y"))
    v.ball((0, .7, 0), .45, gold, n=12)
    low, high = -HINGE + .38, .95
    head = T((0, -MALLET, 0))
    v.lathe([(1.15, low), (1.45, low + .16), (1.5, low + .45), (1.42, low + .72)], [red, padding, padding, red, padding], n=28, matrix=head, uv=1.5)
    v.lathe([(1.3, low + .6), (1.36, low + 1.0), (1.36, high - .75), (1.3, high - .5)], [red_wood] * 5, n=28, matrix=head)
    v.lathe([(1.42, high - .62), (1.5, high - .4), (1.45, high - .1), (1.2, high)], [white_padding] * 5, n=28, matrix=head, uv=1.5)
    for z in (low + .78, high - .72):
        looks.annulus(v, 1.2, 1.47, z - .08, z + .08, gold, n=28, matrix=head)
        dots(v, [head @ Vector((*p, z)) for _, _, p in around(14, 1.48)], .08, bulb)
    for a in (0, 90, 180, 270):
        turn = head @ R(radians(a), 4, "Z") @ T((0, -1.36, (low + high) / 2)) @ R(radians(90), 4, "X")
        looks.plate(v, looks.star(.42, .18), .08, .16, gold, matrix=turn)
    for z in (-2.5, -4.5, -6.3):
        looks.revolve(v, [(.28, -.1), (.4, -.1), (.4, .1), (.28, .1)], gold, n=16, matrix=T((0, z, 0)) @ R(radians(90), 4, "X"))
    c.lathe([(1.45, low), (1.45, -.5), (1.45, high)], red, n=12, matrix=head)
    c.loft([[(x, y, z) for x, z in ((-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3))] for y in (.3, -2.2, -4.5, -6.8)], red)
    k.prop("sumo_fair_mallet", "Fairground mallet", v, c, ground="rubber")


def striker():
    """The high striker: a tower with a bell, and the stand that the mallet turns in. The mallet strikes at -x, origin: on the floor below the hinge"""
    v, c = Mesh(), Mesh()
    looks.plate(v, looks.rounded((5.4, 6.6), .5, x=2.1), -LIP, .7, boards, red_wood, trim=trim)
    c.box((2.1, 0, -LIP - .35), (5.4, 6.6, .7), red)
    for s in (-1, 1):
        v.prism([(-1.0, 0), (1.3, 0), (.45, HINGE + .7), (-.45, HINGE + .7)], .42, red_wood, matrix=T((0, s * 1.35, -.02)))
        v.lathe([(.75, -.3), (.75, .3)], gold, n=20, matrix=T((0, s * 1.35, HINGE)) @ R(radians(90), 4, "X"))
        v.ball((0, s * 1.68, HINGE), .3, bulb_red, n=10)
        rbox(v, (.15, s * 1.35, .1), (2.6, .7, .25), gold, r=.06)
        c.prism([(-1.0, 0), (1.3, 0), (.45, HINGE + .7), (-.45, HINGE + .7)], .5, red, matrix=T((0, s * 1.35, -.02)))
        rbox(v, (3.2, s * 1.9, 1.0), (1.0, 1.0, 2.0), blue_wood, r=.08)  # speakers at the foot of the tower
        plaque(v, .8, 1.7, T((2.68, s * 1.9, 1.0)) @ OUTWARD, edge=.08)
        v.ball((3.2, s * 1.9, 2.3), .42, bulb, n=12)
    x, high = 3.0, 15.0
    rbox(v, (x, 0, high / 2), (.9, 2.0, high), blue_wood, r=.12)
    c.box((x + .1, 0, high / 2), (1.1, 2.1, high), red)
    for s in (-1, 1):
        rbox(v, (x - .3, s * 1.0, high / 2), (.5, .22, high + .3), gold, r=.06)
        dots(v, [(x - .58, s * 1.0, .9 + i * .8) for i in range(18)], .13, bulb)
    colors = (green, teal, blue, yellow, pink, red)
    for i in range(12):  # the scale
        z = 1.6 + i * .98
        rbox(v, (x - .46, 0, z), (.1, 1.5, .8), colors[i // 2], r=.04)
        looks.letters(v, str(i + 1) + "0", .5, .06, cream, T((x - .53, -.35, z)) @ OUTWARD)
    v.tube([(x - .62, .35, .9), (x - .62, .35, 13.4)], .06, gold, n=6)
    rbox(v, (x - .66, .35, 9.6), (.3, .6, .5), bulb_red, r=.1)  # the puck on its way up
    v.lathe([(1.0, 0), (.95, .16), (.62, .5), (.48, 1.0), (.2, 1.25)], gold, n=20, matrix=T((x - .75, 0, 13.5)))
    v.ball((x - .75, 0, 13.4), .22, red, n=10)
    v.lathe([(1.7, -.2), (1.7, .2)], [gold, red, red], n=28, matrix=T((x, 0, 16.0)) @ R(radians(90), 4, "Y"))
    looks.plate(v, looks.star(1.35, .6), .3, .6, bulb, matrix=T((x, 0, 16.0)) @ R(radians(90), 4, "Z") @ R(radians(90), 4, "X"))
    dots(v, [(x - .24, p[0], 16 + p[1]) for _, _, p in around(18, 1.55)], .11, bulb)
    for s in (-1, 1):
        rbox(v, (2.6, s * 2.4, -1.3), (4.6, .35, .7), beam, r=.06)
        v.tube([(-1.6, s * 2.4, -4.2), (4.4, s * 2.4, -1.2)], .18, beam, n=8)
    k.static("Carousel_Striker", v, c)


REACH = 9.0  # m the jack jumps


def jack():
    """The clown on its spring, +x is where it jumps. Origin: the middle of its head"""
    v, c = Mesh(), Mesh()
    v.ball((0, 0, 0), 1.2, white, n=24)
    v.ball((1.2, 0, -.05), .42, bulb_red, n=16)
    for s in (-1, 1):
        v.ball((.98, s * .48, .4), .27, white, n=12, scale=(.6, 1, 1.35))
        v.ball((1.13, s * .47, .38), .13, black, n=8, scale=(.6, 1, 1.4))
        v.prism([(-.12, -.3), (.0, .42), (.12, -.3)], .3, teal, matrix=T((1.0, s * .48, .72)) @ R(radians(90), 4, "Z") @ T((0, 0, 0)))
        v.ball((.86, s * .72, -.18), .28, pink, n=10, scale=(.7, 1, 1))
        for x, z, r in ((-.1, .35, .55), (-.3, -.15, .5), (.1, .78, .42), (-.45, .55, .45)):  # curls
            v.ball((x, s * 1.15, z), r, yellow, n=10)
    v.tube([(.88, -.72, -.32), (1.0, -.42, -.62), (1.02, 0, -.74), (1.0, .42, -.62), (.88, .72, -.32)], [.05, .13, .16, .13, .05], red, n=8)  # grin
    v.lathe([(1.0, 0), (.95, .12), (.55, .9), (.12, 1.55)], [gold, red, cream, gold, gold], n=18, matrix=T((-.12, 0, .95)) @ R(radians(-6), 4, "Y"))
    v.ball((-.3, 0, 2.5), .22, bulb, n=10)
    side = R(radians(90), 4, "Y")
    for x, r, mat in ((-.75, 1.3, yellow), (-.95, 1.42, red), (-1.15, 1.3, teal)):  # ruff
        v.lathe([(.7, -.1), (r, -.05), (r, .05), (.7, .1)], mat, n=32, matrix=T((x, 0, 0)) @ side, wave=lambda i, a, rr, z: (rr, z + (.14 * sin(8 * a) if i in (1, 2) else 0)))
    turns, steps = 9, 9 * 12  # the spring
    pts = [(-1.2 - (REACH - .5) * i / steps, .62 * cos(2 * pi * i * turns / steps), .62 * sin(2 * pi * i * turns / steps)) for i in range(steps + 1)]
    v.tube(pts, .13, gold, n=6)
    looks.barber(v, (-1.0, 0, 0), (-.8 - REACH, 0, 0), .26, (red, cream), 5, n=10, step=.4)
    v.lathe([(1.0, -.15), (1.0, .15)], gold, n=20, matrix=T((-.75 - REACH, 0, 0)) @ side)
    c.lathe([(.8, -1.1), (1.25, -.7), (1.25, .2), (1.0, .9), (.5, 1.4)], red, n=10, matrix=side)
    c.loft([[(x, y, z) for y, z in ((-.65, -.65), (.65, -.65), (.65, .65), (-.65, .65))] for x in (-1.0, -3.2, -5.4, -7.6, -.9 - REACH)], red)
    c.box((-.3, 0, 1.6), (.7, .7, 1.4), red)
    k.prop("sumo_fair_jack", "Jack-in-the-box", v, c, ground="rubber")


def jack_box():
    """The box it lives in: x from 0 (the open front, faces -x) to 12, origin on the floor"""
    v, c = Mesh(), Mesh()
    long, w, high = 11.6, 1.75, 4.9
    looks.plate(v, [(-.4, -2.7), (long + .5, -2.7), (long + .5, 2.7), (-.4, 2.7)], .1, .8, gold_wood, red_wood, trim=trim, width=.2)
    c.box((long / 2, 0, -.303), (long + .9, 5.4, .8), red)
    for s in (-1, 1):
        rbox(v, (long / 2, s * (w + .15), high / 2 + .08), (long, .3, high), red_wood, r=.06)
        c.box((long / 2, s * (w + .15), high / 2), (long, .3, high), red)
        for i in range(3):
            plaque(v, 3.1, 3.1, T((2.15 + i * 3.65, s * (w + .36), 2.55)) @ R(pi if s > 0 else 0, 4, "Z"), edge=.16)
        for x in (.12, 3.98, 7.62, long - .1):
            looks.barber(v, (x, s * (w + .42), .1), (x, s * (w + .42), high + .1), .17, (gold, cream), 4, n=10, step=.3)
        scallops(v, [(x, s * (w + .5)) for x in np.linspace(-.3, long + .3, 13)], .7, STRIPES, z=high + .1, tips=bulb)
        rbox(v, (-.02, s * (w + .15), high / 2 + .1), (.4, .5, high), gold, r=.08)
        dots(v, [(-.24, s * (w + .15), .6 + i * .62) for i in range(7)], .12, bulb)
        # doors that swung open
        turn = T((-.1, s * (w + .4), 0)) @ R(radians(-s * 62), 4, "Z")
        v.box((0, s * .75, 1.3), (.12, 1.5, 2.2), teal, matrix=turn)
        rbox(v, (0, s * .75, 1.3), (.2, 1.2, 1.9), yellow, r=.05, matrix=turn)
    rbox(v, (long, 0, high / 2 + .08), (.3, 3.4, high), red_wood, r=.06)
    c.box((long, 0, high / 2), (.3, 3.6, high), red)
    v.prism([(-2.5, high), (2.5, high), (2.0, high + .8), (0, high + 1.5), (-2.0, high + .8)], long + .7, blue_wood, matrix=T((long / 2, 0, .05)) @ R(radians(90), 4, "Z"))
    c.prism([(-2.4, high), (2.4, high), (0, high + 1.5)], long + .6, red, matrix=T((long / 2, 0, .05)) @ R(radians(90), 4, "Z"))
    v.box((long / 2, 0, .12), (long - .4, 3.3, .1), dark)
    v.prism([(-2.7, high - .1), (2.7, high - .1), (2.9, high + 1.4), (1.7, high + 2.3), (0, high + 2.8), (-1.7, high + 2.3), (-2.9, high + 1.4)], .4, red, matrix=T((-.2, 0, .05)) @ R(radians(90), 4, "Z"))
    words(v, "JACK", 1.35, bulb, T((-.45, 0, high + 1.2)), .2)
    dots(v, [(-.44, y, high + z) for y, z in ((-2.65, .1), (-2.75, .7), (-2.7, 1.35), (-2.15, 1.85), (-1.6, 2.2), (-.8, 2.45), (0, 2.65), (.8, 2.45), (1.6, 2.2), (2.15, 1.85), (2.7, 1.35), (2.75, .7), (2.65, .1))], .12, bulb_pink)
    for s in (-1, 1):
        rbox(v, (long / 2 + 1, s * 1.9, -1.1), (long - 1, .4, .9), beam, r=.08)
        v.tube([(2.5, s * 1.9, -5.2), (long - .6, s * 1.9, -1.2)], .2, beam, n=8)
    k.static("Carousel_JackBox", v, c, sink=-0.01)


# ---------------------------------------------------------------- stalls. Origin on the floor's edge, they face -x

def stand(v, c, wide, deep):
    """What a stall stands on, outside the edge of a floor"""
    looks.plate(v, looks.rounded((deep, wide), .4, x=deep / 2 - .9), -LIP, .5, boards, red_wood, trim=trim, width=.25)
    c.box((deep / 2 - .9, 0, -LIP - .25), (deep, wide, .5), red)
    for s in (-1, 1):
        v.tube([(-.7, s * wide * .35, -3.4), (deep - 1.3, s * wide * .35, -.5)], .14, beam, n=6)
        v.ball((-.7, s * wide * .35, -3.4), .22, gold, n=8)


def awning(m, rings, n, mats, center=(0, 0, 0)):
    m.loft([[(r * cos(2 * pi * (i + .5) / n), r * sin(2 * pi * (i + .5) / n), z) for i in range(n)] for r, z in rings], [mats[i % len(mats)] for i in range(n)], matrix=T(center))


def fringe(m, r, n, drop, mats, z, center=(0, 0), tips=bulb):
    scallops(m, [(center[0] + r * cos(2 * pi * i / n), center[1] + r * sin(2 * pi * i / n)) for i in range(n + 1)], drop, mats, z=z, tips=tips)


def floss_stall():
    v, c, x = Mesh(), Mesh(), 1.9
    stand(v, c, 5.2, 5.2)
    v.lathe([(1.75, 0), (1.75, 1.0), (1.95, 1.05), (1.95, 1.2)], [pink_wood, gold, gold, dark, cream], n=16, matrix=T((x, 0, 0)))
    for i, a, p in around(8, 1.72, pi / 8):
        plaque(v, 1.0, .7, T((x + p[0], p[1], .55)) @ R(a + pi / 2, 4, "Z"), edge=.07)
        looks.barber(v, (x + p[0], p[1], 1.1), (x + p[0], p[1], 3.1), .08, (pink, cream), 3, n=8, step=.3)
    awning(v, ((2.7, 3.0), (1.6, 3.7), (.5, 4.5), (.3, 4.6)), 16, (pink, cream), (x, 0, 0))
    fringe(v, 2.68, 16, .5, (pink, cream), 3.05, (x, 0))
    v.lathe([(.12, 4.4), (.62, 6.0)], cream, n=14, matrix=T((x, 0, 0)))  # a huge candy floss on the roof
    for i, (a, r, z, s) in enumerate([(j * 72, .75, 6.5, .85) for j in range(5)] + [(j * 90 + 30, .6, 7.4, .75) for j in range(4)] + [(0, 0, 8.1, .75), (0, 0, 6.9, 1.0)]):
        v.ball((x + r * cos(radians(a)), r * sin(radians(a)), z), s, floss, n=10)
    for i in range(3):  # small ones on the counter
        a = radians(150 + 30 * i)
        q = (x + 1.8 * cos(a), 1.8 * sin(a))
        v.lathe([(.03, 1.2), (.09, 1.65)], cream, n=6, matrix=T((*q, 0)))
        v.ball((*q, 1.85), .28, (floss, bulb_blue, floss)[i], n=8)
    v.lathe([(.7, 1.2), (.8, 1.5), (.75, 1.55)], gold, n=16, matrix=T((x, 0, 0)))
    c.lathe([(1.9, 0), (1.9, 3.0), (2.6, 3.05), (.5, 4.6), (1.3, 6.4), (.7, 8.5)], red, n=10, matrix=T((x, 0, 0)))
    k.static("Carousel_FlossStall", v, c, sink=0.015)


def ticket_booth():
    v, c, x, n = Mesh(), Mesh(), 1.7, 8
    stand(v, c, 4.6, 4.6)
    v.lathe([(1.6, 0), (1.6, .25), (1.45, .3), (1.45, 3.4), (1.7, 3.5), (1.7, 3.75)], [gold, gold, blue_wood, gold, red, dark, gold], n=n, matrix=T((x, 0, 0)) @ R(pi / 8, 4, "Z"))
    for i, a, p in around(8, 1.36):
        turn = T((x + p[0], p[1], 0)) @ R(a + pi / 2, 4, "Z")
        plaque(v, .85, 1.0, turn @ T((0, 0, .95)), edge=.08)
        plaque(v, .85, 1.35, turn @ T((0, 0, 2.4)), mat=window, edge=.08)
        q = T((x, 0, 0)) @ R(a + pi / 8, 4, "Z")
        v.tube([q @ Vector((1.5, 0, .3)), q @ Vector((1.5, 0, 3.4))], .1, gold, n=6)
    awning(v, ((2.2, 3.7), (2.0, 4.1), (1.5, 4.9), (.7, 5.5), (.3, 6.0)), 16, STRIPES, (x, 0, 0))
    fringe(v, 2.15, 16, .4, (gold, red), 3.8, (x, 0))
    v.ball((x, 0, 6.2), .35, gold, n=12)
    flag(v, (x, 0, 6.3), blue, 1.6, 1.3)
    rbox(v, (-.35, 0, 4.35), (.2, 3.7, .95), red, r=.08)
    words(v, "TICKETS", .55, bulb, T((-.5, 0, 4.35)), .1)
    c.lathe([(1.6, 0), (1.6, 3.6), (2.2, 3.7), (1.5, 4.9), (.3, 6.2)], red, n=8, matrix=T((x, 0, 0)))
    c.box((-.35, 0, 4.35), (.2, 3.7, .95), red)
    k.static("Carousel_TicketBooth", v, c, sink=0.015)


def popcorn_cart():
    v, c, x = Mesh(), Mesh(), 1.5
    stand(v, c, 5.0, 4.2)
    rbox(v, (x, 0, 1.2), (1.7, 3.0, .9), red_wood, r=.08)
    plaque(v, 2.6, .7, T((x - .86, 0, 1.2)) @ OUTWARD, edge=.08)
    rbox(v, (x, 0, 1.72), (1.95, 3.25, .14), gold, r=.05)
    rbox(v, (x, 0, 2.6), (1.45, 2.6, 1.6), window, r=.05)
    for sx in (-1, 1):
        for sy in (-1, 1):
            v.tube([(x + sx * .8, sy * 1.4, 1.7), (x + sx * .8, sy * 1.4, 3.5)], .08, gold, n=8)
    spots = np.random.default_rng(3)
    for i in range(32):  # popcorn behind and on top
        y = spots.uniform(-1.2, 1.2)
        dots(v, [(x - .74 + spots.uniform(-.05, .05), y, 1.9 + spots.uniform(0, .75) * (1.1 - abs(y) * .5))], spots.uniform(.13, .2), (white, cream)[i % 2])
    v.loft([[(x + a, b, z) for a, b in ((-h, -w), (h, -w), (h, w), (-h, w))] for h, w, z in ((1.3, 1.95, 3.45), (1.25, 1.9, 3.65), (.5, 1.1, 4.3), (.35, .9, 4.35))], [red, cream, red, cream])
    edge = along([(x - 1.3, -1.95), (x + 1.3, -1.95), (x + 1.3, 1.95), (x - 1.3, 1.95)], .55)
    scallops(v, edge, .35, STRIPES, z=3.5)
    rbox(v, (x - .95, 0, 4.4), (.16, 3.1, .8), blue, r=.06)
    words(v, "POPCORN", .5, bulb, T((x - 1.08, 0, 4.4)), .1)
    v.lathe([(.55, 4.3), (.85, 5.5)], [cream, red, red], n=16, matrix=T((x + .2, 0, 0)))  # a tub on the roof
    for i in range(16):
        dots(v, [(x + .2 + spots.uniform(-.6, .6), spots.uniform(-.6, .6), 5.55 + spots.uniform(0, .35))], .3, (white, cream)[i % 2])
    for s in (-1, 1):  # wheels
        turn = T((x, s * 1.75, .85)) @ R(radians(90), 4, "X")
        looks.revolve(v, [(.7, -.07), (.85, -.07), (.85, .07), (.7, .07)], gold, n=24, matrix=turn)
        for i in range(6):
            v.tube([turn @ Vector((.7 * cos(pi * i / 6), .7 * sin(pi * i / 6), 0)), turn @ Vector((-.7 * cos(pi * i / 6), -.7 * sin(pi * i / 6), 0))], .05, red, n=5)
        v.ball((x, s * 1.75, .85), .17, gold, n=8)
    c.box((x, 0, 1.7), (2.0, 3.6, 3.4), red)
    c.box((x, 0, 4.2), (1.9, 3.2, 1.6), red)
    k.static("Carousel_PopcornCart", v, c, sink=0.015)


def balloon_stall():
    v, c, x = Mesh(), Mesh(), 1.3
    stand(v, c, 3.6, 3.8)
    v.lathe([(1.2, 0), (1.2, .2), (.95, .3), (.95, 1.0), (1.15, 1.1), (1.15, 1.25)], [gold, gold, teal, gold, gold, gold, gold], n=20, matrix=T((x, 0, 0)))
    spots = [(0, 0, 6.6)] + [(1.0 * cos(a), 1.0 * sin(a), 5.7 + .3 * (i % 2)) for i, a, _ in around(6, 1)] + [(1.75 * cos(a + .3), 1.75 * sin(a + .3), 4.6 + .35 * (i % 3)) for i, a, _ in around(7, 1)] + [(.5 * cos(a), .5 * sin(a), 4.7) for i, a, _ in around(3, 1)]
    for i, (a, b, z) in enumerate(spots):
        mat = PARTY[i % 6]
        v.lathe([(.04, -.78), (.09, -.72), (.03, -.66), (.36, -.4), (.58, 0), (.5, .36), (.27, .57), (.03, .64)], mat, n=8, matrix=T((x + a, b, z)))
        v.tube([(x, 0, 1.2), (x + a * .5, b * .5, 2.6), (x + a, b, z - .76)], .02, cream, n=3)
    c.lathe([(1.2, 0), (1.2, 1.3)], red, n=10, matrix=T((x, 0, 0)))
    k.static("Carousel_Balloons", v, c, sink=0.015)


def round_floor(r, n, x, half, start=-1.0):
    """A circle around x, with a straight piece as wide as 2 * half towards the edge it lies against: a circle alone leaves a gap on both sides"""
    a = asin(half / r)
    return [(start, half), (start, -half)] + [(x - r * cos(a + 2 * (pi - a) * i / n), -r * sin(a + 2 * (pi - a) * i / n)) for i in range(n + 1)]


def big_top():
    """Tent, its middle 7 m behind the edge"""
    v, c, x, n = Mesh(), Mesh(), 7.0, 24
    looks.plate(v, round_floor(7.6, 40, x, 5.6), -LIP, .7, boards, red_wood, trim=trim)
    looks.plate(c, round_floor(7.6, 20, x, 5.6), -LIP, .7, red)
    awning(v, ((6.0, -.05), (6.0, 4.2)), n, STRIPES, (x, 0, 0))
    awning(v, ((6.9, 4.1), (5.0, 5.4), (2.8, 7.4), (1.1, 9.9), (.8, 10.0)), n, STRIPES, (x, 0, 0))
    awning(v, ((1.0, 9.8), (1.0, 11.0)), 12, STRIPES, (x, 0, 0))
    awning(v, ((1.6, 10.9), (.7, 12.2), (.15, 13.4)), 12, (blue, gold), (x, 0, 0))
    fringe(v, 6.86, 32, .8, (blue, gold), 4.25, (x, 0))
    fringe(v, 1.58, 12, .35, (gold, red), 11.0, (x, 0), None)
    flag(v, (x, 0, 13.3), red, 2.2, 2.0)
    # the way in: an arch with curtains
    arch = [(-1.9, 0), (1.9, 0), (1.9, 2.3), (1.35, 3.3), (0, 3.8), (-1.35, 3.3), (-1.9, 2.3)]
    v.prism([(a * 1.2, b * 1.12) for a, b in arch], .5, gold, matrix=T((.9, 0, -.1)) @ OUTWARD)
    v.prism(arch, .3, window, matrix=T((.72, 0, -.15)) @ OUTWARD)
    for s in (-1, 1):
        for i in range(4):
            v.tube([(.5, s * (1.8 - i * .1), -.2 - .02 * i), (.5, s * (1.75 - i * .08), 1.5), (.5, s * (1.55 - i * .42), 3.2)], [.22, .13, .2], (purple, red)[i % 2], n=6)
        looks.barber(v, (.3, s * 2.6, 0), (.3, s * 2.6, 4.9), .16, STRIPES, 5, n=10, step=.3)
        v.ball((.3, s * 2.6, 5.1), .32, bulb, n=12)
    dots(v, [(.6, a * 1.12, b * 1.06) for a, b in ((-1.9, .5), (-1.9, 1.2), (-1.9, 1.9), (-1.65, 2.8), (-1.0, 3.45), (0, 3.8), (1.0, 3.45), (1.65, 2.8), (1.9, 1.9), (1.9, 1.2), (1.9, .5))], .13, bulb_pink)
    rbox(v, (.4, 0, 5.1), (.25, 5.0, 1.1), blue, r=.1)
    words(v, "BIG TOP", .75, bulb, T((.22, 0, 5.1)), .14)
    c.lathe([(6.2, -.05), (6.2, 4.2), (5.0, 5.4), (1.1, 9.9)], red, n=16, matrix=T((x, 0, 0)))
    c.box((.6, 0, 2.6), (.9, 5.6, 5.4), red)
    for i, a, p in around(6, 5.5):
        rbox(v, (x + p[0], p[1], -1.8), (.4, .4, 2.6), beam, r=.06)
        v.tube([(x + p[0], p[1], -2.9), (x, 0, -5.6)], .2, beam, n=8)
    v.ball((x, 0, -5.8), .7, gold, n=14)
    k.static("Carousel_BigTop", v, c, sink=0.015)


def helter_skelter():
    """A tower with a slide around it, its middle 5 m behind the edge"""
    v, c, x, n = Mesh(), Mesh(), 5.0, 24
    looks.plate(v, round_floor(5.4, 36, x, 4.2), -LIP, .7, boards, red_wood, trim=trim)
    looks.plate(c, round_floor(5.4, 20, x, 4.2), -LIP, .7, red)
    rows = 11
    profile = [(2.7 - .95 * i / rows, -.05 + 12 * i / rows) for i in range(rows + 1)]
    v.lathe(profile, [(yellow, red)[i % 2] for i in range(rows)] + [gold, gold], n=n, matrix=T((x, 0, 0)))
    turns, steps = 2.6, 64
    slide = []
    for i in range(steps + 1):
        t = i / steps
        a, z = radians(205) + 2 * pi * turns * t, .5 + 9.6 * t
        r = 2.7 - .95 * z / 12
        slide.append([(q * cos(a), q * sin(a), z + h) for q, h in ((r - .1, 0), (r + 1.25, 0), (r + 1.25, .6), (r + 1.12, .6), (r + 1.12, .12), (r - .1, .12))])
    v.loft(slide, [blue, pink, gold, pink, cream, blue], matrix=T((x, 0, 0)))
    dots(v, [Vector(s[2]) + Vector((x, 0, .1)) for s in slide[::2]], .12, bulb)
    v.lathe([(2.5, 11.9), (2.6, 12.2), (2.5, 12.3)], gold, n=n, matrix=T((x, 0, 0)))
    for i, a, p in around(8, 2.1):
        v.tube([(x + p[0], p[1], 12.2), (x + p[0], p[1], 14.2)], .1, gold, n=6)
    v.lathe([(1.4, 12.2), (1.4, 14.2)], window, n=16, matrix=T((x, 0, 0)))
    awning(v, ((2.8, 14.1), (2.5, 14.6), (2.3, 15.4), (1.4, 16.4), (.5, 17.1), (.2, 18.2)), 16, STRIPES, (x, 0, 0))
    fringe(v, 2.75, 16, .5, (blue, gold), 14.2, (x, 0))
    flag(v, (x, 0, 18.0), blue, 2.0, 1.8)
    v.prism([(-.75, 0), (.75, 0), (.75, 1.7), (0, 2.4), (-.75, 1.7)], .5, gold, matrix=T((x - 2.6, 0, -.1)) @ OUTWARD)
    v.prism([(-.55, 0), (.55, 0), (.55, 1.6), (0, 2.1), (-.55, 1.6)], .3, window, matrix=T((x - 2.8, 0, -.15)) @ OUTWARD)
    for y in (-1.5, 1.5):
        looks.cushion(v, (.6, y * 2.1, .18), (1.4, 1.4, .4), padding)
    c.lathe([(3.9, -.05), (3.0, 11.9), (2.7, 14.2), (.3, 18)], red, n=14, matrix=T((x, 0, 0)))
    for i, a, p in around(6, 4.2):
        v.tube([(x + p[0], p[1], -.6), (x + p[0] * .15, p[1] * .15, -4.6)], .2, beam, n=8)
    v.ball((x, 0, -4.9), .6, gold, n=14)
    k.static("Carousel_HelterSkelter", v, c, sink=0.015)


WHEEL_BIG, GONDOLAS = 13.0, 14


def ferris_wheel():
    """Far behind the arena. Origin: its axle, the wheel stands in the plane of y and z. The stand is fixed, the wheel and its
    gondolas are decor parts that turn around the axle"""
    v, w, big, n = Mesh(), Mesh(), WHEEL_BIG, GONDOLAS
    side = R(radians(90), 4, "Y")
    for s in (-1, 1):
        for r, t in ((big, .2), (big - 1.6, .13), (3.0, .14)):
            looks.revolve(w, [(r - t, -t), (r + t, -t), (r + t, t), (r - t, t)], (gold, red)[s > 0] if r > 5 else gold, n=42, matrix=T((s * 1.3, 0, 0)) @ side)
        dots(w, [(s * 1.62, p[0], p[1]) for _, _, p in around(70, big)], .19, (bulb, bulb_pink, bulb, bulb_blue), far=True)
        for i, a, p in around(n, 1.0):
            w.tube([(s * .9, p[0], p[1]), (s * 1.3, p[0] * big, p[1] * big)], .1, (red, cream)[i % 2], n=4)
            b = a + pi / n
            w.tube([(s * 1.3, 3 * p[0], 3 * p[1]), (s * 1.3, cos(b) * (big - 1.6), sin(b) * (big - 1.6))], .06, gold, n=4)
            dots(w, [(s * 1.45, p[0] * r, p[1] * r) for r in (4.5, 6, 7.5, 9, 10.3)], .17, (bulb_pink, bulb)[i % 2], far=True)
        w.lathe([(1.7, -.2), (1.7, .2)], [gold, red, red], n=24, matrix=T((s * 1.5, 0, 0)) @ side)
        looks.plate(w, looks.star(1.35, .6), .32, .6, bulb, matrix=T((s * 1.5, 0, 0)) @ R(radians(90 * s), 4, "Z") @ R(radians(90), 4, "X"))
        for q in (-1, 1):
            looks.barber(v, (s * 2.6, q * 7.5, -16.2), (s * 2.3, 0, 0), .4, (cream, red), 5, n=8, step=.9)
        v.tube([(s * 2.5, -4.2, -9), (s * 2.5, 4.2, -9)], .22, gold, n=8)
    v.tube([(-2.7, 0, 0), (2.7, 0, 0)], .45, gold, n=12)
    for i, a, p in around(n, big):  # where the gondolas hang
        w.tube([(-1.57, p[0], p[1]), (1.57, p[0], p[1])], .09, gold, n=5)
    looks.plate(v, looks.rounded((9, 20), 1.5), -16, 1.2, boards, red_wood, trim=trim)
    scallops(v, along(looks.rounded((9, 20), 1.5), 1.6, .05), 1.2, STRIPES, z=-16.35)
    for i, r in enumerate((3.8, 2.4, 1.0)):
        rbox(v, (0, 0, -18.2 - i * 2.0), (r * 1.9, r * 4.4, 2.2), (beam, red_wood, gold)[i], r=.3)
    k.static("Carousel_FerrisWheel", v)
    k.decor("Carousel_FerrisRotor", w)
    for colour in range(6):  # a gondola in every colour, origin where it hangs
        g, mat = Mesh(), PARTY[colour]
        g.lathe([(.5, -2.55), (.95, -2.2), (1.05, -1.6), (1.12, -1.55), (1.0, -1.5)], [gold, mat, gold, gold, gold, dark], n=10)
        awning(g, ((1.25, -.5), (.7, -.12), (.12, .12)), 8, (mat, cream), Vector((0, 0, 0)))
        for b in (0, 90, 180, 270):
            g.tube([(.92 * cos(radians(b)), .92 * sin(radians(b)), -1.55), (.92 * cos(radians(b)), .92 * sin(radians(b)), -.42)], .05, gold, n=4)
        g.ball((0, 0, -.75), .2, bulb, n=6)
        k.decor(f"Carousel_Gondola{'ABCDEF'[colour]}", g)


def sign():
    """CAROUSEL over two towers behind a saucer, origin on its edge"""
    v, c, x = Mesh(), Mesh(), 1.5
    for s in (-1, 1):
        y = s * 7.6
        rbox(v, (.8, y * .94, -.5), (3.4, 2.4, .7), red_wood, r=.1)
        looks.barber(v, (x, y, -.2), (x, y, 8.6), .5, (red, cream, gold, cream), 4, n=16, step=.4)
        v.ball((x, y, -.2), .8, gold, n=14)
        v.lathe([(.8, 8.5), (.95, 8.7), (.95, 9.1), (.8, 9.2), (.9, 9.9), (.6, 10.6), (.1, 11.3)], [gold, gold, gold, red, red, red, red, gold], n=14, matrix=T((x, y, 0)))
        flag(v, (x, y, 11.2), (red, blue)[s > 0], 1.7, 1.4)
        c.tube([(x, y, -.8), (x, y, 9)], .55, red, n=8)
        v.tube([(x, y, -.6), (x - 1.8, y * .8, -3.0)], .2, beam, n=6)
        v.tube([(x, y * .95, -.6), (-1.5, y * .6, -.6)], .25, beam, n=6)
        c.box((.8, y * .94, -.5), (3.4, 2.4, .7), red)
    top = lambda y: 9.4 + 1.9 * cos(y / 7.6 * pi / 2)
    low = lambda y: 5.6 + .9 * cos(y / 7.6 * pi / 2)
    ys = [-7.6 + 15.2 * i / 16 for i in range(17)]
    v.prism([(y, low(y)) for y in ys] + [(y, top(y)) for y in reversed(ys)], .5, blue_wood, matrix=T((x, 0, 0)) @ OUTWARD)
    v.prism([(y, low(y) - .22) for y in ys] + [(y, low(y) + .1) for y in reversed(ys)], .7, gold, matrix=T((x, 0, 0)) @ OUTWARD)
    v.prism([(y, top(y) - .1) for y in ys] + [(y, top(y) + .22) for y in reversed(ys)], .7, gold, matrix=T((x, 0, 0)) @ OUTWARD)
    for side in (-1, 1):
        for i, letter in enumerate("CAROUSEL"):
            y = (3.5 - i) * 1.62 * (1 if side < 0 else -1)
            place = T((x + side * .34, y, (top(y) + low(y)) / 2)) @ R(radians(y * 1.4), 4, "X")
            looks.letters(v, letter, 2.0, .3, bulb, place @ R(radians(90 * side), 4, "Z"))
        dots(v, [(x + side * .4, y + .4, f(y + .4)) for f in (top, low) for y in ys[:-1]], .16, (bulb_pink, bulb_blue))
    v.prism([(-1.7, 11.4), (1.7, 11.4), (1.3, 12.2), (0, 12.9), (-1.3, 12.2)], .4, red, matrix=T((x, 0, 0)) @ OUTWARD)
    horse(v, T((x, 0, 14.1)) @ OUTWARD, *COATS[0])
    v.tube([(x, 0, 12.6), (x, 0, 16)], .09, gold, n=8)
    k.static("Carousel_Sign", v, c)


def festoon(name, inner):
    """Lamp posts outside the edge around a saucer (its middle at +x) with strings of lights and flags.
    inner: whether there are posts next to the saucer, else the strings go to the sign"""
    v, c = Mesh(), Mesh()
    posts = [Vector((*at(-25.5, OUT + .55), 0)), Vector((*at(-9.5, SAUCER_AT + 7.0), 0)), Vector((*at(9.5, SAUCER_AT + 7.0), 0)), Vector((*at(25.5, OUT + .55), 0))]
    if not inner:
        posts[1:3] = [Vector((SAUCER_AT + SAUCER + 1.0, y, 0)) for y in (-7.6, 7.6)]
    for p in posts if inner else (posts[0], posts[3]):
        d = p.normalized()
        looks.barber(v, p - Vector((0, 0, .9)), p + Vector((0, 0, 7.4)), .13, STRIPES, 5, n=8, step=.4)
        v.ball(p - Vector((0, 0, 1.0)), .3, gold, n=8)
        v.tube([p - Vector((0, 0, .7)), p - d * 2.2 - Vector((0, 0, .7))], .14, beam, n=6)
        v.lathe([(.12, 7.3), (.4, 7.5), (.2, 7.65)], gold, n=10, matrix=T(p))
        v.ball(p + Vector((0, 0, 8.05)), .45, bulb, n=12)
        v.lathe([(.3, 8.4), (.05, 8.8)], gold, n=8, matrix=T(p))
        c.tube([p - Vector((0, 0, 1)), p + Vector((0, 0, 8.4))], .16, red, n=6)
    for a, b in list(zip(posts, posts[1:]))[::1 if inner else 2]:
        a, b = a + Vector((0, 0, 7.3)), b + Vector((0, 0, 7.3))
        looks.rope(v, a, b, 1.3, .035, dark, parts=12, n=4)
        side = R(atan2(b.y - a.y, b.x - a.x), 4, "Z")
        for i in range(1, 24):
            t = i / 24
            p = a.lerp(b, t) - Vector((0, 0, 1.3 * 4 * t * (1 - t)))
            if i % 2:
                dots(v, [p - Vector((0, 0, .16))], .17, (bulb, bulb_pink, bulb, bulb_blue)[i // 2 % 4])
            else:
                v.prism([(-.3, 0), (.3, 0), (0, -.75)], .03, PARTY[i // 2 % 6], matrix=T(p) @ side)
    k.static(name, v, c)


def air_balloon():
    v, n = Mesh(), 24
    a0 = [2 * pi * i / n for i in range(n)]
    profile = [(1.0, 0), (1.9, 1.6), (3.6, 4.2), (4.7, 6.8), (5.0, 8.8), (4.6, 10.8), (3.4, 12.6), (1.7, 13.7), (.3, 14.1)]
    v.loft([[(r * cos(a), r * sin(a), z) for a in a0] for r, z in profile], [(red, red, cream, cream, blue, blue, cream, cream)[i % 8] for i in range(n)])
    looks.annulus(v, 4.8, 5.08, 8.4, 9.2, gold, n=24)
    fringe(v, 5.2, 24, .8, (gold, red), 8.5, tips=None)
    v.lathe([(.7, -.3), (1.0, .05)], [window, window, window], n=12)
    for x, y in ((-.7, -.7), (.7, -.7), (.7, .7), (-.7, .7)):
        v.tube([(x, y, -2.6), (x * 1.2, y * 1.2, .4)], .04, gold, n=4)
    rbox(v, (0, 0, -3.1), (1.6, 1.6, 1.1), boards, r=.15)
    rbox(v, (0, 0, -2.55), (1.75, 1.75, .18), gold, r=.06)
    k.static("Carousel_AirBalloon", v)


# ---------------------------------------------------------------- the arena

ring_floor()
canopy()
sweeper()
boat()
mallet()
jack()
core()
boardwalk("Carousel_WalkLevel", HALF_EW, boards, marks_ew)
boardwalk("Carousel_WalkNorth", HALF_NS, tiles, marks_north)
boardwalk("Carousel_WalkSouth", HALF_NS, tiles, marks_south)
saucer("Carousel_SaucerBlue", blue_wood, teal)
saucer("Carousel_SaucerPink", pink_wood, pink)
boat_bridge()
k.static("Carousel_RampIn", *way_out(HALF_NS, UP, stripes=(3.0, 5.2)))


def link(half):
    """From the edge of a saucer (at the diagonal) to the end of a boardwalk: start, direction in degrees and length, seen from the diagonal"""
    end, middle = Vector(at(-(45 - half), 36.2)), Vector((SAUCER_AT, 0))
    d = (end - middle).normalized()
    return middle + d * SAUCER, degrees(atan2(d.y, d.x)), (end - middle).length - SAUCER


level, ramp = link(HALF_EW), link(HALF_NS)
for name, mirror in (("Left", 1), ("Right", -1)):  # on both sides of a saucer the other way round
    for shape, (spot, heading, long), half, up, stripes in (("Bridge", level, HALF_EW, 0, (level[2] / 2,)), ("Ramp", ramp, HALF_NS, UP, (ramp[2] / 2 - 1, ramp[2] / 2 + 1))):
        floors = looks.circle(SAUCER, 48, x=SAUCER_AT), walk_outline(half, -45)
        k.static(f"Carousel_{shape}{name}", *road(6.4, up, *(seen_from(o, spot, heading, mirror) for o in floors), long / 2, tuple(stripes)), apart=False)  # these are as the user wants them: leave their looks alone
striker()
jack_box()
floss_stall()
ticket_booth()
popcorn_cart()
balloon_stall()
big_top()
helter_skelter()
ferris_wheel()
sign()
festoon("Carousel_Festoon", True)
festoon("Carousel_FestoonSign", False)
air_balloon()

a = k.arena(deep=14)
a.put("Carousel_Core", 0, 0)
for turn in (0, 180):
    a.put("Carousel_WalkLevel", 0, 0, turn=turn)
    a.put("Carousel_BoatBridge", *at(turn, RING + GAP), 0, turn=turn)
a.put("Carousel_WalkNorth", 0, 0, UP, turn=90)
a.put("Carousel_WalkSouth", 0, 0, UP, turn=270)
for turn in (90, 270):
    a.put("Carousel_RampIn", *at(turn, RING + GAP), 0, turn=turn)
for q in range(4):
    turn = 45 + 90 * q
    a.put(("Carousel_SaucerBlue", "Carousel_SaucerPink")[q % 2], *at(turn, SAUCER_AT), turn=turn)
    a.put("Carousel_FestoonSign" if q == 1 else "Carousel_Festoon", 0, 0, turn=turn)
    for side in (-1, 1):  # the east and west boardwalk are on one side of it, the north and south one on the other
        flat = (side < 0) == (q % 2 == 0)
        start, heading, _ = level if flat else ramp
        spot = R(radians(turn), 2) @ Vector((start.x, start.y if side < 0 else -start.y))
        heading = turn + (heading if side < 0 else -heading)
        a.put(f"Carousel_{'Bridge' if flat else 'Ramp'}{'Left' if side < 0 else 'Right'}", *spot, 0, turn=heading)
HINGE_AT = 43.5
a.put("Carousel_Striker", 0, HINGE_AT, UP, turn=90)
a.put("Carousel_JackBox", JACK_X, -39.4, UP - .1 + LIP, turn=270)
a.put("Carousel_BigTop", *at(0, OUT + .3), turn=0)
a.put("Carousel_HelterSkelter", *at(180, OUT + .3), turn=180)
for shape, turn in (("FlossStall", 16.5), ("TicketBooth", -16.5), ("PopcornCart", 163.5), ("FlossStall", 196.5)):
    a.put("Carousel_" + shape, *at(turn, OUT), turn=turn)
for shape, turn in (("Balloons", 72.5), ("TicketBooth", 107), ("TicketBooth", 270), ("Balloons", 287)):
    a.put("Carousel_" + shape, *at(turn, OUT), UP, turn=turn)
for shape, turn in (("Balloons", 45), ("Sign", 135), ("PopcornCart", 225)):
    a.put("Carousel_" + shape, *at(turn, SAUCER_AT + SAUCER - .1), turn=turn)
FERRIS = (*at(68, 74), 15)
a.put("Carousel_FerrisWheel", *FERRIS, turn=68, solid=False)
for x, y, z, turn, scale in ((-48, 66, 17, 20, 1.2), (74, 30, 9, 50, 1.0), (-70, -24, 7, 0, .9), (52, -56, 5, 30, .9), (-24, -74, 14, 70, 1.0)):
    a.put("Carousel_AirBalloon", x, y, z, turn=turn, scale=scale, solid=False)

for q in range(4):
    turn = 45 + 90 * q
    a.goal(*at(turn, SAUCER_AT))
    for s in (-1, 1):
        a.spawn(*at(turn + s * 5.6, SAUCER_AT + 1.0), turn + 180)
    a.light(*at(turn, SAUCER_AT - 1), 11, ((.45, .75, 1.0), (1.0, .45, .7))[q % 2], 10, 38)
    a.light(*at(turn, 12.5), 5.2, (1.0, .76, .42), 9, 32)
for s in (-1, 1):
    a.goal(s * 34.5, 0)
    a.goal(s * 8.5, 36, UP)
    a.light(s * 36, 0, 12, (1.0, .72, .4), 11, 42)
    a.light(0, s * 36, 12.5, (1.0, .8, .55), 11, 42)
    for y in (-9.5, 0, 9.5):
        a.spawn(s * (39 if y == 0 else 36.5), y, 180 if s > 0 else 0)
    a.spawn(s * 10.5, 38, 270, UP)
a.goal(JACK_X, -33.5, UP)
a.goal(9, -36, UP)
a.light(*at(68, 62), 18, (1.0, .6, .7), 14, 45)
a.light(0, 0, 26, (1.0, .66, .4), 12, 45)
a.light(0, 0, -20, (1.0, .5, .3), 12, 45)
a.light(*at(45, 26), -9, (.6, .4, 1.0), 10, 45)
a.light(*at(225, 26), -9, (.6, .4, 1.0), 10, 45)

turning = dict(type="turntable", startAngle=0, speedUpTime=240)
beat = dict(type="swing", model="sumo_fair_boat", angle=60, period=7.0, reach=10)
parts = [
    dict(turning, model="sumo_fair_floor", position=kit.world(0, 0), speedStart=.17, speedEnd=.33, reach=18.5),
    kit.decor("Carousel_Canopy", **turning, position=kit.world(0, 0), speedStart=.17, speedEnd=.33),
    dict(turning, model="sumo_fair_sweeper", position=kit.world(0, 0), speedStart=-.34, speedEnd=-.6, reach=14.6),
    dict(beat, position=kit.world(BOAT_AT, 0, BOAT_HIGH), heading=0, phase=0),
    dict(beat, position=kit.world(-BOAT_AT, 0, BOAT_HIGH), heading=180, phase=1.9),
    dict(type="snap", model="sumo_fair_mallet", position=kit.world(0, HINGE_AT, UP + HINGE), heading=0, **{"from": -60, "to": 0}, windup=6,
         wait=2.6, warn=1.3, out=1.5, hold=.7, back=2.8, phase=0, warnSound="creak", hitSound="bell", reach=10,
         crush={"from": kit.world(-1.4, HINGE_AT - MALLET - 1.4, UP - .5), "to": kit.world(1.4, HINGE_AT - MALLET + 1.4, UP + 2.2)}),
    dict(type="punch", model="sumo_fair_jack", position=kit.world(JACK_X, -39.4 - .9, UP + 1.65), heading=90, travel=REACH, windup=.4,
         wait=2.4, warn=1.2, out=1.25, hold=.6, back=2.6, phase=4.2, warnSound="laugh", hitSound="boing", reach=3),
]
wheel = dict(type="roll", position=kit.world(*FERRIS), heading=68, startAngle=0, speedStart=.12, speedEnd=.12, speedUpTime=60)
parts.append(kit.decor("Carousel_FerrisRotor", **wheel))
for i, a_, p in around(GONDOLAS, WHEEL_BIG):
    parts.append(kit.decor(f"Carousel_Gondola{'ABCDEF'[i % 6]}", **wheel, offset=[0, round(p[0], 3), round(p[1], 3)], upright=True))
k.save(a, parts, safezone=40, environment={"theme": "night"})


def shrink(path):
    """Millimeters are precise enough and make the download smaller. A virus scanner can hold a new file for a moment"""
    text = re.sub(r"-?\d+\.\d{4,}(?:e-?\d+)?|-?\d+(?:\.\d+)?e-\d+", lambda n: f"{float(n[0]):.3f}".rstrip("0").rstrip("."), path.read_text(encoding="utf-8"))
    for _ in range(20):
        try:
            return path.write_text(text, encoding="utf-8", newline="\n")
        except OSError:
            time.sleep(.3)


for path in (*(kit.ROOT / "Client/art/MovingPackAssets").glob("Carousel_*.dae"), *kit.VEHICLES.glob("sumo_fair_*/*.dae")):
    shrink(path)
