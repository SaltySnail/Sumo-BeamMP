"""Makes the arena FerryCrossing: a pirate cove at sunset, with a kraken in the middle.

Run from the repo root: blender -b --factory-startup --python tools/moving/ferry_crossing.py
Seen from above, +y is up. All floors are at 0, only the terrace is 2 m up:

     lookout ====== TERRACE ====== lookout        Terrace  in front of the skull rock, a ramp down to the beach
        ||     .     beach    .      ||           ====     bridges with a rail on the outside: the long, safe way round
        ||    A    (tentacle)   F    ||           A        bridge below the anchor of the harbour crane
      TAVERN                     FORT             F        ferry
      isle (tentacle) KRAKEN     isle             L        rolling row of rum barrels
        ||    F                 L    ||           The tentacles slam down on the inner half of the beach and the tavern isle,
        ||     .               .     ||           the battering ram of the pirate ship strikes over the middle of the quay.
     lookout ===== Q U A Y ======= lookout
                 PIRATE SHIP
"""
import random
import re
import sys
from math import atan2, cos, degrees, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks as L  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402

k = kit.Kit("FerryCrossing")
SEA = -8.5  # m, the water. A car is out at -DEEP
DEEP = 7.0
DECK = 0.008  # m, piers and bridges lie this much higher than the islands and the quay
AXIS, END = 26.0, 11.75  # the short ways run between two piers: their middle is at +-AXIS, +-AXIS, a pier ends END m from there
FERRY, GAP, SHUT = (9.0, 7.0), 0.35, 0.03  # SHUT: m between a ferry and its pier
HINGE, REST = 19.0, 1.5  # m from the middle, m high: where a tentacle bends
TERRACE = 2.0
SHIP = (0, -57)

# ---------------------------------------------------------------- materials


def small(picture):  # half the size
    return picture.reshape(256, 2, 256, 2, *picture.shape[2:]).mean((1, 3))


rgb, height = L.planks((0.62, 0.41, 0.24), count=6, worn=0.45)
PLANK, PLANK_NM = k.texture("plank", rgb), k.normal("plank", small(height), 2.5)
rgb, height = L.ground((0.86, 0.68, 0.42), (0.74, 0.54, 0.32), 0.45)
ripple = 0.5 + 0.5 * np.sin(2 * pi * (L.Y * 14 + 0.9 * L.noise(4) + 0.25 * L.noise(9)))
SAND, SAND_NM = k.texture("sand", rgb * (0.86 + 0.14 * ripple)[..., None]), k.normal("sand", small(ripple * 0.55 + height * 0.25), 2.5)
crag = np.abs(L.noise(5, 9) - 0.5) * 1.1 + np.abs(L.noise(11, 17) - 0.5) * 0.7 + L.cloud(4) * 0.5
stone = L.tint(0.35 + 0.95 * crag, (0.62, 0.5, 0.42))
stone = L.mix(stone, L.tint(0.5 + 0.6 * L.noise(90), (0.34, 0.46, 0.13)), np.clip(L.cloud(3) * 4.5 - 2.1, 0, 1))
ROCK, ROCK_NM = k.texture("rock", stone), k.normal("rock", small(crag), 5)
skin = L.tint(0.6 + 0.5 * L.cloud(5), (0.62, 0.13, 0.36))
for cells, low in ((13, 0.66), (23, 0.72)):
    skin = L.mix(skin, (0.95, 0.45, 0.42), np.clip((L.noise(cells) - low) * 9, 0, 1))
skin = L.mix(skin, (0.24, 0.05, 0.25), np.clip((L.noise(8) - 0.62) * 6, 0, 1) * 0.8)
SKIN = k.texture("skin", small(skin))
web = np.minimum(np.abs(L.noise(7) - 0.5), np.abs(L.noise(12) - 0.5) + 0.02)
wave = L.tint(0.75 + 0.5 * L.cloud(4), (0.02, 0.34, 0.42))
WATER = k.texture("water", small(L.mix(wave, (0.62, 1.0, 0.93), np.clip(1 - web * 9, 0, 1) ** 2 * 0.5)))

plank = k.material("plank", texture=PLANK, normal=PLANK_NM, rough=0.75)
plank_grey = k.material("plank_grey", (0.62, 0.66, 0.7), texture=PLANK, normal=PLANK_NM, rough=0.85)
plank_dark = k.material("plank_dark", (0.48, 0.34, 0.26), texture=PLANK, normal=PLANK_NM, rough=0.8)
stained = k.material("stained", (0.42, 0.09, 0.12), texture=PLANK, normal=PLANK_NM, rough=0.5)
hull = k.material("hull", (0.8, 0.46, 0.3), texture=PLANK, normal=PLANK_NM, rough=0.6)
hull_low = k.material("hull_low", (0.26, 0.2, 0.2), texture=PLANK, normal=PLANK_NM, rough=0.7)
hull_red = k.material("hull_red", (0.75, 0.1, 0.06), texture=PLANK, normal=PLANK_NM, rough=0.5)
teal = k.material("teal", (0.03, 0.4, 0.38), normal=PLANK_NM, rough=0.6)
trim = k.material("trim", (1.0, 0.46, 0.05), rough=0.5, glow=(0.16, 0.06, 0.0))
sand = k.material("sand", texture=SAND, normal=SAND_NM, rough=0.95)
rock = k.material("rock", texture=ROCK, normal=ROCK_NM, rough=0.95)
wet = k.material("wet", (0.45, 0.5, 0.5), texture=ROCK, normal=ROCK_NM, rough=0.4)
bone_rock = k.material("bone_rock", (0.8, 0.66, 0.47), normal=ROCK_NM, rough=0.9)
grass = k.material("grass", (0.75, 1.0, 0.45), texture="hw_grass_b.png", normal="hw_grass_nm.png", rough=0.95)
cobble = k.material("cobble", (1.0, 0.86, 0.72), texture="lny_stone_b.png", normal="lny_stone_nm.png", rough=0.85)
skin = k.material("skin", texture=SKIN, rough=0.38)
belly = k.material("belly", (1.0, 0.62, 0.55), rough=0.4)
sucker = k.material("sucker", (1.0, 0.8, 0.68), rough=0.35, glow=(0.1, 0.04, 0.03))
spot = k.material("spot", (0.1, 0.9, 0.8), rough=0.3, glow=(0.05, 0.85, 0.75))
eye = k.material("eye", (1.0, 0.72, 0.05), rough=0.15, glow=(1.0, 0.55, 0.02))
dark = k.material("dark", (0.012, 0.01, 0.014), rough=0.9)
bone = k.material("bone", (0.95, 0.86, 0.68), texture="hw_bone_b.png", normal="hw_bone_nm.png", rough=0.5)
gold = k.material("gold", (1.0, 0.6, 0.08), rough=0.25, metal=0.8, glow=(0.12, 0.06, 0.0))
treasure = k.material("treasure", (1.0, 0.66, 0.1), rough=0.3, metal=0.5, glow=(0.75, 0.38, 0.03))
iron = k.material("iron", (0.75, 0.78, 0.85), texture="hw_iron_b.png", normal="hw_iron_nm.png", rough=0.45, metal=0.4)
bronze = k.material("bronze", (0.62, 0.33, 0.1), rough=0.35, metal=0.8)
rope = k.material("rope", (0.78, 0.58, 0.32), rough=0.95)
net = k.material("net", (0.25, 0.42, 0.36), rough=0.95)
sail = k.material("sail", (0.92, 0.8, 0.62), normal=SAND_NM, rough=0.95)
black = k.material("black", (0.03, 0.03, 0.04), rough=0.9)
red = k.material("red", (0.85, 0.05, 0.03), rough=0.5, glow=(0.14, 0.0, 0.0))
white = k.material("white", (0.95, 0.9, 0.8), rough=0.6, glow=(0.05, 0.05, 0.04))
lamp = k.material("lamp", (1.0, 0.62, 0.2), glow=(1.0, 0.5, 0.12))
flame = k.material("flame", (1.0, 0.35, 0.05), glow=(1.0, 0.28, 0.02))
window = k.material("window", (1, 0.8, 0.5), glow=(0.9, 0.5, 0.16))
bark = k.material("bark", (1.0, 0.86, 0.7), texture="xp_bark_b.png", normal="xp_bark_nm.png", rough=0.9)
leaf = k.material("leaf", (0.16, 0.42, 0.06), rough=0.55)
leaf_light = k.material("leaf_light", (0.38, 0.6, 0.08), rough=0.55)
thatch = k.material("thatch", (0.85, 0.6, 0.28), texture=PLANK, normal=PLANK_NM, rough=1.0)
coral = k.material("coral", (1.0, 0.25, 0.3), rough=0.6, glow=(0.2, 0.02, 0.04))
fin = k.material("fin", (0.12, 0.16, 0.2), rough=0.3)
foam = k.material("foam", (0.85, 1.0, 0.97), rough=0.8, glow=(0.12, 0.25, 0.25))
seabed = k.material("seabed", (0.5, 1, 1), texture=WATER, rough=0.6, glow=(0.1, 0.55, 0.6), glowmap=WATER)
water = k.material("water", texture=WATER, rough=0.1, glow=(0.02, 0.2, 0.22), opacity=0.72)

# ---------------------------------------------------------------- files


def static(name, v, c=None):
    k.static("FerryCrossing_" + name, v, c, sink=-0.014 if "Bridge" in name or "Pier" in name else 0.0)  # these lie on the islands


def prop(model, *args, **kw):
    k.prop(model, *args, **kw)


# ---------------------------------------------------------------- shapes


def bit(m, center, size, mat, matrix=None, r=0, **kw):
    """Like L.rbox, for what is small or far away"""
    m.box(center, size, mat, matrix=matrix, **kw)


def shore(outline):
    """Cuts a square harbour out of an island where a pier begins"""
    out = []
    for x, y in outline:
        for cx, cy in ((AXIS, AXIS), (-AXIS, AXIS), (-AXIS, -AXIS), (AXIS, -AXIS)):
            t = radians(135 if cx * cy > 0 else 45)
            along, across = (x - cx) * cos(t) + (y - cy) * sin(t), (y - cy) * cos(t) - (x - cx) * sin(t)
            if abs(across) < 5.3 and abs(along) < END + 0.6:
                along = (END + 0.6) * (1 if along > 0 else -1)
                x, y = cx + along * cos(t) - across * sin(t), cy + along * sin(t) + across * cos(t)
        out.append((x, y))
    return out


def spline(points, count):
    """count points on a smooth line through these"""
    p = [Vector(q) for q in points]
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out = []
    for i in range(count):
        s = i / (count - 1) * (len(p) - 3)
        a = min(int(s), len(p) - 4)
        t = s - a
        q = p[a:a + 4]
        out.append(0.5 * (2 * q[1] + (q[2] - q[0]) * t + (2 * q[0] - 5 * q[1] + 4 * q[2] - q[3]) * t * t + (3 * q[1] - q[0] - 3 * q[2] + q[3]) * t ** 3))
    return out


def tentacle(m, points, radii, down, n=14, every=1.0, solid=False):
    """points: a smooth line, radii: at its begin and end. down: the side of its suckers at the begin"""
    count, side = len(points), None
    rings, frames, along = [], [], [0.0]
    for i, p in enumerate(points):
        d = (points[min(i + 1, count - 1)] - points[max(i - 1, 0)]).normalized()
        low = Vector(down) if side is None else d.cross(side)
        low = (low - d * low.dot(d)).normalized()
        side = low.cross(d)
        t = i / (count - 1)
        r = radii[0] + (radii[1] - radii[0]) * t ** 0.8
        if i in (0, count - 1):
            r *= 0.6
        rings.append([p + (low * cos(2 * pi * (j + 0.5) / n) + side * sin(2 * pi * (j + 0.5) / n) * 1.08) * r for j in range(n)])
        frames.append((p, low, side, d, r))
        if i:
            along.append(along[-1] + (p - points[i - 1]).length)
    if solid:
        m.loft(rings, belly)
        return
    m.loft(rings, [belly if min(j, n - 1 - j) < n * 0.17 else skin for j in range(n)], around=5, repeat=2)
    at, left = every, True
    while at < along[-1] - 0.3:
        i = next(i for i, a in enumerate(along) if a >= at)
        f = (at - along[i - 1]) / (along[i] - along[i - 1])
        p, low, side, d, r = [a * (1 - f) + b * f for a, b in zip(frames[i - 1], frames[i])]
        for s in (-1, 1):
            out = (low * cos(0.52) + side * s * sin(0.52)).normalized()
            turn = out.to_track_quat("Z", "Y").to_matrix().to_4x4()
            m.lathe([(r * 0.36, -0.1 * r), (r * 0.34, 0.12 * r), (r * 0.14, 0.03 * r)], sucker, n=7, matrix=T(p + out * r * 0.97) @ turn)
        at += every * max(0.45, r / radii[0])


def skull(m, matrix, bones, holes=dark, eyes=None, n=20, tooth=None):
    """About 2 wide and from -1.4 to 1.2 high, looks along +x"""
    def ball(c, r, mat, scale=(1, 1, 1), n=n):
        m.ball(c, r, mat, n=n, scale=scale, matrix=matrix)
    ball((-0.12, 0, 0.25), 1.0, bones, (1.06, 0.93, 0.95))
    L.cushion(m, (0.33, 0, -0.52), (1.12, 1.2, 0.8), bones, matrix=matrix, round_=4, n=n, rings=6)
    for s in (-1, 1):
        ball((0.5, 0.6 * s, -0.16), 0.36, bones, (1, 0.8, 0.75), 12)
        ball((0.72, 0.38 * s, 0.13), 0.31, holes, (0.75, 1.0, 0.92), 12)
        m.tube(spline([(0.55, 0.8 * s, 0.25), (0.8, 0.58 * s, 0.5), (0.92, 0.3 * s, 0.46), (0.95, 0.08 * s, 0.26)], 6), [0.1, 0.15, 0.17, 0.16, 0.13, 0.08], bones, n=8, matrix=matrix)
        if eyes:
            ball((0.92, 0.37 * s, 0.12), 0.13, eyes, n=10)
        m.loft([[(0.8, 0.02 * s, -0.05), (0.8, 0.02 * s, -0.36), (0.8, 0.17 * s, -0.36)], [(0.945, 0.03 * s, -0.12), (0.93, 0.03 * s, -0.34), (0.93, 0.14 * s, -0.34)]], holes, matrix=matrix)
    L.rbox(m, (0.3, 0, -1.0), (0.98, 1.0, 0.3), holes, matrix=matrix, r=0.1)
    L.cushion(m, (0.34, 0, -1.22), (1.12, 1.12, 0.36), bones, matrix=matrix, round_=5, n=n, rings=4)
    for i in range(6):
        y = -0.4 + 0.16 * i
        for z in (-0.92, -1.07):
            (L.rbox if n > 18 else bit)(m, (0.86 - 0.35 * y * y, y, z), (0.13, 0.135, 0.17), tooth or bones, matrix=matrix, r=0.03)


def blob(cx, cy, ax, ay, seed, n=28, power=4.0, rough=0.02):
    """Outline of an island: a rectangle with very round corners and a shaky line"""
    dice = random.Random(seed)
    out = []
    for i in range(n):
        a = 2 * pi * i / n
        r = (abs(cos(a) / ax) ** power + abs(sin(a) / ay) ** power) ** (-1 / power) * (1 + dice.uniform(-rough, rough * 0.4))
        out.append((cx + r * cos(a), cy + r * sin(a)))
    return out


def isle(v, c, outline, top, floor, uv, seed=1, foot=1.0, deep=-13.0):
    """An island: floor with a trim, a rock below that gets thin where the sea eats it, foam around it, and its collision"""
    dice = random.Random(seed)
    L.plate(v, outline, top, 0.9, floor, rock, trim=trim, width=0.45, band=0.4, uv=uv)
    cx, cy = sum(p[0] for p in outline) / len(outline), sum(p[1] for p in outline) / len(outline)
    points = outline
    levels = [(top - 0.6, 0.985), (top - 1.5, 0.99), (top - 2.9, 0.93), (-4.6, 0.85), (-6.4, 0.78), (-8.0, 0.76), (-9.4, 0.84), (deep, 0.95)]

    def ring(z, f, jitter):
        out = []
        for x, y in points:
            g = f * foot * (1 + dice.uniform(-jitter, jitter)) if z < top - 1 else f
            out.append((cx + (x - cx) * g, cy + (y - cy) * g, z + (dice.uniform(-0.45, 0.45) if deep < z < top - 1 else 0)))
        return out
    rings = [ring(z, f, 0.045) for z, f in levels]
    v.loft(rings[:6], rock, uv=6)
    v.loft(rings[5:], wet, uv=6)
    for grow, up in ((1.16, 0.05), (1.09, 0.12)):
        edge = [(cx + (x - cx) * 0.79 * foot * (grow + dice.uniform(-0.05, 0.05)), cy + (y - cy) * 0.79 * foot * (grow + dice.uniform(-0.05, 0.05))) for x, y in points]
        L.plate(v, edge, SEA + up, 0.06, foam if up > 0.1 else seabed)
    L.plate(c, outline, top, 1.1, rock)
    low = [Vector(p) for p in outline]
    c.loft([[(cx + (p.x - cx) * f * foot, cy + (p.y - cy) * f * foot, z) for p in low[::3]] for z, f in ((top - 1.0, 0.95), (-6.4, 0.76), (-12, 0.9))], rock)
    for i in range(0, len(points), 5):  # creepers over the edge
        x, y = points[i][0] - cx, points[i][1] - cy
        long = dice.uniform(1.0, 3.8)
        line = [(cx + x * f, cy + y * f, top - z) for f, z in ((0.985, 0.42), (1.012, 0.5), (1.014, 0.45 + long * 0.4), (0.995, 0.45 + long))]
        v.tube(line, [0.1, 0.13, 0.1, 0.02], leaf, n=4)
        for q in range(3):
            f = (q + 0.6) / 3.5
            v.ball(Vector(line[1]).lerp(Vector(line[3]), f) + Vector((0.1 * (-1) ** q, 0.1 * (-1) ** (q // 2), 0)), 0.26 - 0.04 * q, leaf_light if (q + i) % 3 == 0 else leaf, n=5, scale=(1, 1, 0.8))


def pile(m, x, y, top, radius=0.34, low=-12.0, wrap=True):
    m.tube([(x, y, low), (x, y, top)], [radius * 1.12, radius], bark, n=8)
    if wrap:
        m.lathe([(radius * 1.25, -0.25), (radius * 1.4, 0), (radius * 1.25, 0.25)], rope, n=8, matrix=T((x, y, top - 1.3)))
    m.lathe([(radius * 1.9, 0), (radius * 2.4, 0.07)], foam, n=10, matrix=T((x, y, SEA + 0.05)))


def bollard(v, c, x, y, z=0.0):
    v.lathe([(0.3, -0.2), (0.28, 0.75), (0.4, 0.82), (0.4, 1.0), (0.2, 1.08)], [plank_dark, trim, trim, trim, plank_dark, trim], n=10, matrix=T((x, y, z)))
    v.lathe([(0.32, 0.2), (0.42, 0.35), (0.42, 0.5), (0.32, 0.62)], rope, n=10, matrix=T((x, y, z)))
    c.lathe([(0.36, -0.2), (0.36, 1.0)], rope, n=6, matrix=T((x, y, z)))


def lantern(m, x, y, z, size=1.0):
    """Hangs with its ring at x, y, z"""
    s = size
    m.lathe([(0.1 * s, -0.85 * s), (0.26 * s, -0.8 * s), (0.26 * s, -0.72 * s)], iron, n=8, matrix=T((x, y, z)))
    m.lathe([(0.17 * s, -0.74 * s), (0.22 * s, -0.5 * s), (0.17 * s, -0.24 * s)], lamp, n=8, matrix=T((x, y, z)))
    m.lathe([(0.3 * s, -0.27 * s), (0.2 * s, -0.14 * s), (0.04 * s, 0.0)], iron, n=8, matrix=T((x, y, z)))
    for a in range(4):
        q = radians(45 + 90 * a)
        m.tube([(x + 0.24 * s * cos(q), y + 0.24 * s * sin(q), z - 0.76 * s), (x + 0.24 * s * cos(q), y + 0.24 * s * sin(q), z - 0.22 * s)], 0.025 * s, iron, n=4)


def danger(v, dice, x0, x1, y0, y1, z, broken=True):
    """The strip where something strikes along y: stained and splintered planks between red and white edges"""
    count = round((y1 - y0) / 0.62)
    for i in range(count):
        y, wide = y0 + (i + 0.5) * (y1 - y0) / count, x1 - x0
        a, b = x0 + 0.35 + dice.uniform(0, 0.5), x1 - 0.35 - dice.uniform(0, 0.5)
        turn = T((0, y, z + 0.035 + 0.012 * (i % 3))) @ R(radians(dice.uniform(-3, 3)), 4, "Z")
        mat = stained if i % 3 else plank_dark
        if broken and dice.random() < 0.55:
            q = dice.uniform(-0.25, 0.25) * wide
            for s, end in ((-1, a), (1, b)):  # two halves with splinters
                e = q + s * 0.12
                v.loft([[(end, -0.24, h), (e, -0.24, h), (e + s * 0.45, -0.1, h), (e + s * 0.05, 0.03, h), (e + s * 0.5, 0.24, h), (end, 0.24, h)][::s] for h in (-0.05, 0.02)], mat, matrix=turn)
        else:
            bit(v, ((a + b) / 2, 0, -0.015), (b - a, 0.5, 0.07), mat, matrix=turn, r=0.02)
    long = max(2, round((y1 - y0) / 1.1))
    for x in (x0, x1):
        for i in range(long):
            bit(v, (x, y0 + (i + 0.5) * (y1 - y0) / long, z), (0.4, (y1 - y0) / long - 0.02, 0.1), red if i % 2 else white, r=0.03)


def arrow(v, x, y, z, turn, mat=white, size=1.0):
    s = size
    outline = [(-0.9 * s, -1.0 * s), (-0.1 * s, -1.0 * s), (0.9 * s, 0), (-0.1 * s, 1.0 * s), (-0.9 * s, 1.0 * s), (0.1 * s, 0)]
    m = T((x, y, z)) @ R(radians(turn), 4, "Z")
    L.plate(v, outline, 0.03, 0.05, mat, matrix=m)


def barrel(m, x, y, z, r=0.62, long=1.7, matrix=None, mat=plank, n=12):
    at = (matrix or M()) @ T((x, y, z))
    m.lathe([(r * 0.8, 0), (r * 0.96, long * 0.25), (r, long * 0.5), (r * 0.96, long * 0.75), (r * 0.8, long)], mat, n=n, matrix=at, uv=3)
    for h in (0.12, 0.33, 0.67, 0.88):
        q = r * (0.8 + 0.2 * sin(pi * h)) + 0.035
        m.lathe([(q, long * h - 0.05), (q, long * h + 0.05)], iron, n=n, matrix=at)


def crate(m, x, y, z, s, turn=0.0, mat=plank):
    at = T((x, y, z + s / 2)) @ R(radians(turn), 4, "Z")
    m.box((0, 0, 0), (s * 0.94, s * 0.94, s * 0.94), mat, matrix=at, uv=2.5)
    for a in (-1, 1):
        for b in (-1, 1):
            bit(m, (a * s * 0.45, b * s * 0.45, 0), (s * 0.13, s * 0.13, s), plank_dark, matrix=at, r=0.02)
            bit(m, (a * s * 0.45, 0, b * s * 0.44), (s * 0.12, s * 0.8, s * 0.12), plank_dark, matrix=at, r=0.02)
            bit(m, (0, a * s * 0.45, b * s * 0.44), (s * 0.8, s * 0.12, s * 0.12), plank_dark, matrix=at, r=0.02)


def cannon(m, x, y, z, turn, carriage=True, size=1.0):
    at = T((x, y, z)) @ R(radians(turn), 4, "Z") @ M.Diagonal((size, size, size, 1))
    m.lathe([(0.1, -1.6), (0.3, -1.5), (0.42, -1.3), (0.4, -0.2), (0.32, 0.9), (0.3, 1.35), (0.4, 1.45), (0.4, 1.62), (0.24, 1.62)], bronze, n=12, matrix=at @ T((0, 0, 0.95)) @ R(radians(90), 4, "Y"))
    m.lathe([(0.23, 0), (0.23, 0.05)], dark, n=10, matrix=at @ T((1.6, 0, 0.95)) @ R(radians(90), 4, "Y"))
    if carriage:
        for s in (-1, 1):
            m.prism([(-1.5, 0.2), (0.7, 0.2), (0.7, 0.9), (-0.2, 0.9), (-0.8, 0.6), (-1.5, 0.55)], 0.16, hull_red, matrix=at @ T((0, 0.45 * s, 0)))
            for q in (-1.1, 0.35):
                m.lathe([(0.32, -0.08), (0.32, 0.08)], plank_dark, n=10, matrix=at @ T((q, 0.62 * s, 0.32)) @ R(radians(90), 4, "X"))


def sheet(m, f, nu, nv, thick, mat):
    """Cloth: f(u, v) is a point, u and v 0..1"""
    points = [[Vector(f(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    n = (points[0][nu] - points[0][0]).cross(points[nv][0] - points[0][0]).normalized() * thick
    count = (nu + 1) * (nv + 1)
    verts = [p for row in points for p in row] + [p + n for row in points for p in row]

    def at(i, j):
        return j * (nu + 1) + i
    faces = []
    for j in range(nv):
        for i in range(nu):
            q = (at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1))
            faces += [q[::-1], tuple(c + count for c in q)]
    rim = [at(i, 0) for i in range(nu)] + [at(nu, j) for j in range(nv)] + [at(i, nv) for i in range(nu, 0, -1)] + [at(0, j) for j in range(nv, 0, -1)]
    faces += [(a, b, b + count, a + count) for a, b in zip(rim, rim[1:] + rim[:1])]
    m.add(verts, faces, mat, uv=5)


def bent_box(m, points, wide, high, mat):
    """A beam along points, wide along x"""
    points = [Vector(p) for p in points]
    rings = []
    for i, p in enumerate(points):
        d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        up = Vector((1, 0, 0)).cross(d).normalized()
        w, h = Vector((wide / 2, 0, 0)), up * (high[i] if isinstance(high, list) else high) / 2
        rings.append([p - w - h, p + w - h, p + w + h, p - w + h])
    m.loft(rings, mat)


def join(m, other, matrix):
    """Adds another Mesh"""
    layer = m.bm.loops.layers.uv.active
    source = other.bm.loops.layers.uv.active
    made = {}
    for vert in other.bm.verts:
        made[vert] = m.bm.verts.new(matrix @ vert.co)
    for face in other.bm.faces:
        new = m.bm.faces.new([made[x] for x in face.verts])
        name = other.materials[face.material_index]
        if name not in m.materials:
            m.materials.append(name)
        new.material_index, new.smooth = m.materials.index(name), True
        for a, b in zip(new.loops, face.loops):
            a[layer].uv = b[source].uv


# ---------------------------------------------------------------- the moving parts

def ferry():
    v, c = Mesh(), Mesh()
    a, b = FERRY[0] / 2, FERRY[1] / 2
    n = 15
    for i in range(n):  # planks across, two tones
        L.rbox(v, (-a + (i + 0.5) * 2 * a / n, 0, -0.11), (2 * a / n - 0.02, 2 * b - 0.5, 0.22), plank if i % 4 else plank_grey, r=0.025)
    for s in (-1, 1):
        L.rbox(v, (s * (a - 0.16), 0, -0.02), (0.32, 2 * b - 0.6, 0.1), trim, r=0.03)  # where one drives on
        for i in range(5):  # stripes at the edge one drives over
            L.rbox(v, (s * (a - 0.02), -2.6 + 1.3 * i, -0.45), (0.1, 0.62, 0.34), white, r=0.03)
        arrow(v, s * 2.6, 0, 0.0, 0 if s > 0 else 180, white, 0.8)
        L.rbox(v, (0, s * (b - 0.14), 0.02), (2 * a, 0.28, 0.5), teal, r=0.05)
        for i in range(5):  # bulwark
            x = -a + 0.3 + i * (2 * a - 0.6) / 4
            L.rbox(v, (x, s * (b - 0.14), 0.5), (0.22, 0.24, 1.1), plank_dark, r=0.03)
            v.ball((x, s * (b - 0.14), 1.13), 0.17, trim, n=8)
            if i < 4:
                step = (2 * a - 0.6) / 4
                for h in (0.55, 0.95):
                    L.rope(v, (x, s * (b - 0.14), h), (x + step, s * (b - 0.14), h), 0.1, 0.06, rope, parts=5, n=5)
        for x in (-2.7, -0.9, 0.9, 2.7):  # barrels lashed to the hull
            barrel(v, 0, 0, -0.85, 0.62, 1.7, matrix=T((x, s * (b - 0.42), -1.05)) @ R(radians(90), 4, "Y"), mat=hull if abs(x) > 1 else plank)
            for q in (-0.35, 0.35):
                L.revolve(v, [(0.66, -0.05), (0.74, -0.05), (0.74, 0.05), (0.66, 0.05)], rope, n=10, matrix=T((x + q, s * (b - 0.42), -1.05)) @ R(radians(90), 4, "Y"))
    v.loft([[(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)] for x, y, z in ((2.6, 1.7, -3.0), (3.7, 2.6, -2.3), (a - 0.12, b - 0.55, -1.3), (a - 0.05, b - 0.3, -0.2))], hull, uv=3)
    for x in (-2.4, 0, 2.4):
        L.rbox(v, (x, 0, -1.9), (0.25, 5.4, 0.3), plank_dark, r=0.05)
    mast = (-a + 0.5, b - 0.55)
    v.tube([(*mast, -0.1), (*mast, 3.6)], [0.13, 0.08], plank_dark, n=8)
    v.tube([(*mast, 3.3), (mast[0] + 0.8, mast[1] - 0.3, 3.5)], 0.06, plank_dark, n=6)
    lantern(v, mast[0] + 0.75, mast[1] - 0.28, 3.46, 1.25)
    sheet(v, lambda x, y: (mast[0] - 1.3 * x * (1 - 0.0 * y), mast[1] + 0.15 * sin(6 * x), 3.5 - 0.75 * y + (y - 0.5) * 0.7 * -x), 5, 2, 0.04, red)
    kit.floor_cells(c, (2 * a, 2 * b), 1.3, plank, cell=2.4)
    c.loft([[(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)] for x, y, z in ((2.6, 1.7, -3.0), (4.3, 3.2, -1.2))], hull)
    for s in (-1, 1):
        L_ = 2 * a - 0.2
        c.loft([[(-L_ / 2 + L_ * i / 4, s * (b - 0.14) + dy, z) for dy, z in ((-0.12, -0.1), (0.12, -0.1), (0.12, 1.1), (-0.12, 1.1))] for i in range(5)], teal)
    prop("sumo_cove_ferry", "Pirate cove ferry", v, c, ground="asphalt", friction=0.95, reach=11)


def arm_line(count):
    """The tentacle that slams, lying down along +y: its middle line and radius"""
    return spline([(0, -0.7, -0.35), (0, 0.6, 0.0), (0.35, 3.0, -0.12), (0.5, 5.6, -0.3), (-0.35, 8.4, -0.45), (-0.45, 11.0, -0.45), (0.25, 13.0, 0.0), (0.3, 13.7, 0.95), (0.1, 13.0, 1.65), (0.0, 12.3, 1.35)], count)


def slam():
    v, c = Mesh(), Mesh()
    tentacle(v, arm_line(40), (1.32, 0.3), (0, 0, -1), n=16, every=1.0)
    v.ball((0, 0, 0), 1.42, skin, n=16)
    dice = random.Random(3)
    line = arm_line(40)
    for i in range(3, 27, 2):  # warts that glow
        r = 1.32 + (0.3 - 1.32) * (i / 39) ** 0.8
        q = dice.uniform(-0.9, 0.9)
        v.ball(line[i] + Vector((sin(q), 0, cos(q))) * r * 0.97, 0.17 * r + 0.05, spot if i % 4 == 3 else belly, n=8)
    points = [p for p in arm_line(19)[:16]]
    tentacle(c, points, (1.25, 0.45), (0, 0, -1), n=6, solid=True)
    prop("sumo_cove_tentacle", "Kraken tentacle", v, c, ground="rubber", friction=0.6, reach=20)


LOG = (2.75, 2 * END - 2 * 4.4 - 2 * GAP)
LOG_Z = kit.drum_rise(LOG[0] - 0.03) - (LOG[0] - 0.03)  # m from the deck to its axle


def log():
    """Three huge rum barrels on one axle, along x"""
    v, c = Mesh(), Mesh()
    r, long = LOG
    lie = R(radians(90), 4, "Y")
    each = long / 3
    for i, mat in enumerate((plank, hull_red, plank)):
        z = -long / 2 + each * i
        n = 32
        staves = [mat if j % 8 else (white if mat == hull_red else teal) for j in range(n)]
        rings = [[(q * cos(2 * pi * j / n), q * sin(2 * pi * j / n), z + each * h) for j in range(n)] for h, q in ((0.01, r - 0.06), (0.2, r - 0.04), (0.5, r - 0.02), (0.8, r - 0.04), (0.99, r - 0.06))]
        v.loft(rings, staves, matrix=lie, uv=4)
        for h, q in ((0.07, r - 0.05), (0.27, r - 0.04), (0.73, r - 0.04), (0.93, r - 0.05)):
            v.lathe([(q, z + each * h - 0.11), (q + 0.035, z + each * h - 0.08), (q + 0.035, z + each * h + 0.08), (q, z + each * h + 0.11)], iron, n=32, matrix=lie)
            for j in range(8):
                a = 2 * pi * (j + 0.5) / 8
                v.ball(lie @ Vector(((q + 0.04) * cos(a), (q + 0.04) * sin(a), z + each * h)), 0.06, gold, n=6)
    for s in (-1, 1):  # the lids: a skull, and the axle
        v.lathe([(0.4, 0), (0.4, 0.3)], iron, n=12, matrix=T((s * long / 2 - 0.15, 0, 0)) @ lie)
        L.revolve(v, [(r - 0.75, -0.03), (r - 0.45, -0.03), (r - 0.45, 0.03), (r - 0.75, 0.03)], trim, n=32, matrix=T((s * (long / 2 - 0.04), 0, 0)) @ lie)
        for j in range(4):
            L.rbox(v, (s * (long / 2 - 0.05), 0, 0), (0.1, 0.34, 2 * r - 1.6), plank_dark, matrix=R(pi * j / 4, 4, "X"), r=0.03)
    kit.drum(c, r - 0.03, -long / 2, long / 2, plank, n=32, rings=6)
    prop("sumo_cove_barrels", "Rolling rum barrels", v, c, ground="asphalt_wet", friction=0.6, reach=12, rolls=True)


def ram():
    """The battering ram of the ship: a skull as big as a car. +x is its front"""
    v, c = Mesh(), Mesh()
    s = 1.12
    skull(v, M.Diagonal((s, s, s, 1)), bone, dark, flame, n=22, tooth=gold)
    lie = R(radians(90), 4, "Y")
    v.lathe([(0.62, -11.2), (0.62, -0.6)], plank, n=14, matrix=lie, uv=3)
    for i in range(6):
        v.lathe([(0.7, -10.6 + 1.7 * i), (0.7, -10.3 + 1.7 * i)], iron, n=14, matrix=lie)
        L.revolve(v, [(0.6, -0.12), (0.74, -0.12), (0.74, 0.12), (0.6, 0.12)], rope, n=14, matrix=T((-9.7 + 1.7 * i, 0, 0)) @ lie)
    v.lathe([(1.0, -1.25), (1.12, -1.1), (1.12, -0.75), (0.9, -0.6)], iron, n=16, matrix=lie)
    for y in (-1, 1):  # bone ears of the ram
        v.tube(spline([(-0.75, 0.75 * y, 0.75), (-1.1, 1.15 * y, 1.05), (-0.6, 1.45 * y, 1.0), (-0.1, 1.42 * y, 0.45), (-0.45, 1.36 * y, 0.05), (-0.75, 1.36 * y, 0.35)], 13), [0.3 - 0.02 * i for i in range(13)], gold, n=8)
    c.loft([[(x, y * w, z) for y, z in ((-0.6, -1.5), (0.6, -1.5), (1.05, -0.8), (1.05, 0.7), (0.55, 1.25), (-0.55, 1.25), (-1.05, 0.7), (-1.05, -0.8))] for x, w in ((-1.2, 0.8), (-0.3, 1.0), (0.65, 0.95), (1.08, 0.72))], bone)
    c.loft([[(x, 0.6 * y, 0.6 * z) for y, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x in (-11.2, -8.8, -6.4, -4.0, -1.6)], plank)
    prop("sumo_cove_ram", "Battering ram of the pirate ship", v, c, ground="metal", friction=0.4, reach=17)


CHAIN = 13.75  # m from the hook of the crane to the lowest point


def anchor():
    """Hangs down from its origin, swings along y"""
    v, c = Mesh(), Mesh()
    low = -CHAIN
    v.lathe([(0.3, -0.35), (0.3, 0.35)], iron, n=10, matrix=R(radians(90), 4, "Y"))
    links = 13
    for i in range(links):  # chain
        z = -0.55 - i * 0.68
        ring = [(0.2 * cos(a), 0, z + 0.44 * sin(a)) for a in (2 * pi * q / 10 for q in range(10))]
        turn = T((0, 0, z)) @ R(radians(90 * (i % 2)), 4, "Z") @ T((0, 0, -z))
        for a, b in zip(ring, ring[1:] + ring[:1]):
            v.tube([a, b], 0.085, iron, n=5, matrix=turn)
    top = -0.55 - links * 0.68 + 0.1
    L.revolve(v, [(0.32, -0.1), (0.52, -0.1), (0.52, 0.1), (0.32, 0.1)], gold, n=16, matrix=T((0, 0, top)) @ R(radians(90), 4, "Y"))
    v.loft([[(x * w, y * w, z) for x, y in ((-0.26, -0.26), (0.26, -0.26), (0.26, 0.26), (-0.26, 0.26))] for z, w in ((low + 0.5, 1.5), (low + 2, 1.05), (top - 0.35, 0.85))], iron)
    v.tube([(-1.75, 0, top - 0.85), (-0.5, 0, top - 0.85), (0.5, 0, top - 0.85), (1.75, 0, top - 0.85)], [0.17, 0.28, 0.28, 0.17], plank, n=10)
    for x in (-1.8, 1.8, -0.6, 0.6):
        v.lathe([(0.33 if abs(x) < 1 else 0.28, -0.1), (0.33 if abs(x) < 1 else 0.28, 0.1)], trim, n=10, matrix=T((x, 0, top - 0.85)) @ R(radians(90), 4, "Y"))
    curve = spline([(0, -2.45, low + 2.35), (0, -1.95, low + 1.2), (0, -1.0, low + 0.55), (0, 0, low + 0.38), (0, 1.0, low + 0.55), (0, 1.95, low + 1.2), (0, 2.45, low + 2.35)], 17)
    bent_box(v, curve, 0.72, [0.2 + 0.55 * sin(pi * i / 16) for i in range(17)], iron)
    for s in (-1, 1):  # flukes, with red pads where it hits
        v.loft([[(x * w, s * 2.32 + s * t, z) for x, t in ((-0.75, 0.12), (0.75, 0.12), (0.75, -0.14), (-0.75, -0.14))] for z, w in ((low + 1.35, 0.75), (low + 1.9, 1.0), (low + 2.9, 0.1))], red)
        L.cushion(v, (0, s * 1.75, low + 1.15), (1.15, 0.9, 1.0), red, matrix=None, n=14, rings=6)
        v.lathe([(0.5, -0.09), (0.5, 0.09)], white, n=12, matrix=T((0, s * 1.75, low + 1.15)) @ R(radians(90), 4, "X") @ M.Diagonal((1.25, 1.12, 1, 1)))
    line = [(0, -0.3, low + 6), (0, 0.4, low + 4), (0, -0.4, low + 2.4), (0, 0.35, low + 1.2)]
    v.tube(spline(line, 12), 0.09, rope, n=5)
    for s in (-1, 1):  # seaweed
        v.tube(spline([(0.2, s * 1.2, low + 0.75), (0.45, s * 1.3, low + 0.1), (0.35, s * 1.25, low + 0.05)], 4), [0.1, 0.09, 0.07, 0.03], leaf, n=5)
    low += 0.05
    c.loft([[(x, y, z) for x, z in ((-0.6, a), (0.6, a), (0.6, b), (-0.6, b))] for y, a, b in ((-2.55, low + 1.6, low + 2.75), (-1.7, low + 0.5, low + 1.75), (0, low, low + 1.2), (1.7, low + 0.5, low + 1.75), (2.55, low + 1.6, low + 2.75))], iron)
    c.loft([[(x, y, z) for x, y in ((-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3))] for z in (low + 1.25, low + 3.1, low + 4.9)], iron)
    c.loft([[(x, y, z) for y, z in ((-0.25, top - 1.1), (0.25, top - 1.1), (0.25, top - 0.6), (-0.25, top - 0.6))] for x in (-1.9, 0, 1.9)], plank)
    prop("sumo_cove_anchor", "Swinging anchor", v, c, ground="metal", friction=0.4, reach=19)


# ---------------------------------------------------------------- the sea and the kraken

def sea():
    v = Mesh()
    edge = 88
    v.lathe([(edge - 0.5, SEA - 0.06), (edge - 0.5, SEA)], water, n=72, uv=30)
    v.lathe([(18, -29), (45, -27.5), (68, -23.5), (82, -18), (edge - 1.0, -13), (edge - 0.8, -11.4)], [wet, wet, wet, wet, wet, wet, seabed], n=72, uv=34)
    dice = random.Random(8)
    wave = [dice.uniform(-1, 1) for _ in range(72)]
    # the sea runs over the rim
    L.revolve(v, [(edge - 0.6, -11.6), (edge + 0.2, -11.2), (edge + 0.5, SEA - 0.5), (edge, SEA + 0.25), (edge - 1.4, SEA + 0.22), (edge - 2.6, SEA - 0.1)], foam, n=72)
    v.lathe([(edge + 0.1, -20), (edge + 1.1, -15), (edge + 0.9, SEA - 0.6), (edge + 0.2, SEA - 0.1)], [seabed, seabed, foam, seabed, seabed], n=72, uv=24, wave=lambda i, a, r, z: (r, z - (3 + 2.5 * wave[round(a / 2 / pi * 72) % 72]) if i == 0 else z))
    for i in range(60):  # crests
        a, r, long = dice.uniform(0, 2 * pi), dice.uniform(24, 84), dice.uniform(1.5, 4)
        p = [Vector((r * cos(a + q * long / r), r * sin(a + q * long / r) + 0.5 * sin(3 * q), SEA + 0.02)) for q in (-1, -0.4, 0.2, 1)]
        v.tube(p, [0.02, 0.07, 0.08, 0.02], foam, n=4)
    for x, y, turn in ((-9, -20, 20), (12, -21, 200), (62, -52, 130), (-66, -30, 80), (60, 28, 250), (23, 9, 310), (-13, 17, 40)):  # sharks
        at = T((x, y, SEA)) @ R(radians(turn), 4, "Z")
        v.prism([(-1.1, -0.4), (0.9, -0.4), (0.4, 0.5), (-0.5, 1.7), (-0.75, 1.75), (-0.6, 0.7)], 0.22, fin, matrix=at)
        v.prism([(-3.6, -0.4), (-2.9, -0.4), (-3.3, 0.4), (-3.7, 0.85)], 0.14, fin, matrix=at)
        for s in (-1, 1):
            v.tube([(1.0, 0, 0.02), (-0.8, s * 0.5, 0.02), (-3.4, s * 1.3, 0.02)], [0.16, 0.12, 0.03], foam, n=4, matrix=at)
    static("Sea", v)
    v = Mesh()  # a rock in the sea. Its top stays low, so the vote picture is not made for the whole sea
    for cx, cy, r in ((0, 0, 2.3), (2.6, 1.1, 1.6), (-1.7, 1.9, 1.2)):
        v.lathe([(r, SEA - 4), (r * 0.8, SEA), (r * 0.95, SEA + r * 0.7), (r * 0.7, SEA + r * 1.4), (r * 0.25, SEA + r * 1.85)], rock, n=10, matrix=T((cx, cy, 0)), wave=lambda i, a, q, z: (q * (1 + 0.15 * sin(3 * a + i + cx)), z), uv=6)
        v.lathe([(r * 1.1, SEA + 0.02), (r * 1.2, SEA + 0.1)], foam, n=12, matrix=T((cx, cy, 0)))
    static("SeaRock", v)


FACING = -52  # degrees, where the kraken looks


def kraken():
    v, c = Mesh(), Mesh()
    turn = R(radians(FACING), 4, "Z")
    shape = [(-14, 9, 9, 0), (-9.5, 7.6, 7.6, 0.3), (-6, 6.2, 6.4, 0.6), (-2.5, 5.7, 6.0, 0.7), (0.5, 6.2, 6.1, 0.4), (3.5, 6.5, 6.2, 0.0), (6.5, 6.3, 6.2, -0.7), (9.5, 7.0, 6.9, -1.8), (12.5, 7.3, 7.0, -3.2), (15.5, 6.4, 6.0, -4.9), (18, 4.6, 4.0, -6.6), (20, 2.4, 2.0, -8.2), (21, 0.7, 0.6, -9.3)]
    n = 30
    rings = []
    for z, wide, deep, x in shape:
        ring = []
        for j in range(n):
            a = 2 * pi * j / n
            r = 1 + (0.035 * cos(6 * a) if z > 5 else 0.09 * cos(8 * a) if z < -4 else 0)
            ring.append((x + deep * r * cos(a), wide * r * sin(a), z - (0.16 * z * cos(a) if z > 12 else 0)))
        rings.append(ring)
    v.loft(rings, skin, around=9, repeat=4, matrix=turn)
    c.lathe([(8, -12), (6, -5), (6.2, 4), (7, 10), (6.4, 15), (2, 20)], skin, n=12, matrix=turn @ T((-1, 0, 0)))
    for s in (-1, 1):  # eyes that look angry
        e = Vector((4.2, s * 4.05, 3.7))
        look = Vector((0.88, s * 0.47, -0.08)).normalized()
        L.cushion(v, e - look * 0.2, (3.9, 4.2, 3.9), skin, matrix=turn, round_=2.4, n=18)
        v.ball(e + look * 0.62, 1.62, eye, n=22, matrix=turn)
        up = look.to_track_quat("X", "Z").to_matrix().to_4x4()
        v.ball((0, 0, 0), 1.0, dark, n=14, scale=(0.35, 0.34, 1.2), matrix=turn @ T(e + look * 1.98) @ up)
        v.ball((0.28, -0.42, 0.55), 0.17, white, n=8, matrix=turn @ T(e + look * 1.98) @ up)
        lid = spline([e + look * 0.9 + Vector((-0.9, s * 1.8, 0.5)), e + look * 1.5 + Vector((-0.2, s * 1.0, 1.55)), e + look * 1.9 + Vector((0.2, -s * 0.2, 1.35)), e + look * 1.6 + Vector((0.4, -s * 1.5, 0.35))], 9)
        v.tube(lid, [0.35, 0.6, 0.78, 0.86, 0.9, 0.86, 0.74, 0.55, 0.3], skin, n=10, matrix=turn)
        v.tube([p + Vector((0, 0, -0.35)) - look * 0.1 for p in lid], [0.2, 0.4, 0.5, 0.55, 0.55, 0.5, 0.45, 0.35, 0.2], belly, n=8, matrix=turn)
    v.ball((6.1, 0, -1.7), 1.9, skin, n=18, scale=(0.75, 1.25, 0.95), matrix=turn)  # its mouth with a beak
    v.lathe([(1.25, 0), (1.2, 0.35), (0.75, 1.0), (0.12, 1.75)], dark, n=12, matrix=turn @ T((6.7, 0, -1.2)) @ R(radians(118), 4, "Y"))
    v.lathe([(1.0, 0), (0.95, 0.3), (0.5, 0.8), (0.1, 1.2)], dark, n=12, matrix=turn @ T((6.6, 0, -2.3)) @ R(radians(75), 4, "Y"))
    dice = random.Random(12)
    for i in range(70):  # spots that glow, and warts
        q, a = dice.uniform(0.2, 0.96), dice.uniform(0, 2 * pi)
        z = -3 + q * 21
        b = next(i for i in range(len(shape)) if shape[i][0] >= z)
        f = (z - shape[b - 1][0]) / (shape[b][0] - shape[b - 1][0])
        wide, deep, x = (shape[b - 1][o] * (1 - f) + shape[b][o] * f for o in (1, 2, 3))
        if z < 8 and cos(a) > 0.1:
            continue
        r = dice.uniform(0.16, 0.5)
        v.ball((x + deep * 0.99 * cos(a), wide * 0.99 * sin(a), z - (0.16 * z * cos(a) if z > 12 else 0)), r, spot if i % 2 else belly, n=8, matrix=turn)
    # arms: two that slam, the others wind through the water
    for angle in (90, 180):
        out = Vector((cos(radians(angle)), sin(radians(angle)), 0))
        line = spline([out * 4 + Vector((0, 0, -10.5)), out * 9 + Vector((0, 0, -8.6)), out * 14.5 + Vector((0, 0, -8.2)), out * 18.2 + Vector((0, 0, -5.5)), out * (HINGE + 0.1) + Vector((0, 0, -2)), out * HINGE + Vector((0, 0, REST - 0.55))], 20)
        tentacle(v, line, (2.3, 1.7), (0, 0, -1), n=14, every=1.7)
        cross = R(radians(angle), 4, "Z")
        for z, r in ((-1.0, 1.72), (-2.6, 1.95)):  # rusty shackles
            L.revolve(v, [(r - 0.25, -0.28), (r + 0.1, -0.28), (r + 0.1, 0.28), (r - 0.25, 0.28)], iron, n=16, matrix=T(out * (HINGE + 0.05) + Vector((0, 0, z))))
            for i, a, p in kit.around(8, r + 0.1):
                v.ball((out.x * HINGE + p[0], out.y * HINGE + p[1], z), 0.12, gold, n=6)
        v.lathe([(2.6, SEA + 0.02), (2.9, SEA + 0.1)], foam, n=14, matrix=T(out * 17.0) @ cross)
    for i, (angle, far, top, curl) in enumerate(((-90, 14, 5.0, 1), (-52, 15.5, 1.5, -1), (-10, 14.5, 6.5, 1), (35, 14, 3.5, -1), (137, 14.5, 7, 1), (-135, 14.5, 4.0, -1))):
        a = radians(angle)
        out, cross = Vector((cos(a), sin(a), 0)), Vector((-sin(a), cos(a), 0)) * curl
        line = spline([out * 4 + Vector((0, 0, -9)), out * 8 + Vector((0, 0, -7.2)), out * (far - 2) + cross + Vector((0, 0, -8.4)), out * far + cross * 1.5 + Vector((0, 0, -4.5)), out * (far - 0.4) + cross * 1.2 + Vector((0, 0, top - 3)),
                       out * (far + 0.8) + cross * 0.6 + Vector((0, 0, top)), out * (far + 2.6) + cross * 0.4 + Vector((0, 0, top + 0.4)), out * (far + 3.1) + Vector((0, 0, top - 1.0)), out * (far + 2.0) + Vector((0, 0, top - 1.3))], 26)
        tentacle(v, line, (1.9, 0.22), (0, 0, -1), n=12, every=1.5)
        v.lathe([(2.0, SEA + 0.02), (2.3, SEA + 0.1)], foam, n=14, matrix=T(out * far + cross * 1.4))
    static("Kraken", v, c)
    v = Mesh()  # another arm out of the water, for around the arena. It bends to +x. Decor: it sways, far out of reach
    line = spline([(0, 0, -14), (0, 0, -8), (-0.8, 0.3, -2), (-1.2, 0.5, 4), (0, 0.2, 9), (2.6, 0, 12), (5.4, 0, 11.4), (6.0, 0, 9.0), (4.6, 0, 8.0), (3.7, 0, 9.2)], 28)
    tentacle(v, line, (2.0, 0.22), (1, 0, 0), n=12, every=1.5)
    v.lathe([(2.4, SEA + 0.02), (2.8, SEA + 0.1)], foam, n=16)
    k.decor("FerryCrossing_Arm", v)


# ---------------------------------------------------------------- the islands

def tufts(v, dice, places, z=0.0):
    for x, y in places:
        for _ in range(6):
            a, h = dice.uniform(0, 2 * pi), dice.uniform(0.35, 0.8)
            v.tube([(x, y, z - 0.05), (x + 0.12 * cos(a), y + 0.12 * sin(a), z + h * 0.6), (x + 0.4 * cos(a), y + 0.4 * sin(a), z + h)], [0.09, 0.06, 0.01], leaf if dice.random() < 0.5 else leaf_light, n=4)


def beach_things(v, dice, places, z=0.0):
    for i, (x, y) in enumerate(places):
        turn = T((x, y, z)) @ R(dice.uniform(0, 6), 4, "Z")
        if i % 3 == 0:
            L.plate(v, L.star(0.5, 0.2), 0.08, 0.12, coral, matrix=turn)
        elif i % 3 == 1:
            v.lathe([(0.3, -0.05), (0.22, 0.08), (0.05, 0.13)], bone, n=8, matrix=turn)
        else:
            v.ball((0, 0, 0), 0.4, rock, n=8, scale=(1, 0.8, 0.35), matrix=turn)


def stones(v, c, dice, places, z=0.0):
    for x, y, r in places:
        seed = dice.uniform(0, 6)
        v.lathe([(r * 0.9, -0.5), (r, 0.2 * r), (r * 0.8, 0.8 * r), (r * 0.3, 1.15 * r)], rock, n=9, matrix=T((x, y, z)), wave=lambda i, a, q, h: (q * (1 + 0.13 * sin(2 * a + seed) + 0.09 * sin(5 * a + i)), h), uv=4)
        c.lathe([(r, -0.5), (r, 0.2 * r), (r * 0.35, 1.1 * r)], rock, n=7, matrix=T((x, y, z)))


def hut(v, c):
    """The tavern on stilts. Its front looks to +x, its porch ends at x = 0"""
    for x in (-0.6, -4.5, -8.6):
        for y in (-4.6, 4.6):
            pile(v, x, y, 0.4)
    L.plate(v, [(-9.4, -5.4), (0, -5.4), (0, 5.4), (-9.4, 5.4)], 0.5, 0.5, plank_grey, plank_dark, trim=teal, width=0.25, uv=4)
    v.box((-5.4, 0, 2.3), (6.6, 8.4, 3.7), hull, uv=3)
    for y in (-4.2, 4.2):
        for x in (-2.1, -8.7):
            bit(v, (x, y, 2.4), (0.42, 0.42, 4.0), plank_dark, r=0.05)
    bit(v, (-2.05, 0, 1.75), (0.16, 1.9, 2.6), plank_dark, r=0.05)  # door with a warm light in it
    bit(v, (-1.95, 0, 1.7), (0.1, 1.5, 2.2), window, r=0.02)
    for y in (-2.6, 2.6):
        bit(v, (-2.0, y, 2.5), (0.2, 1.5, 1.4), plank_dark, r=0.05)
        bit(v, (-1.88, y, 2.5), (0.08, 1.2, 1.1), window, r=0.02)
        bit(v, (-1.82, y, 2.5), (0.1, 0.08, 1.1), plank_dark, r=0.01)
        bit(v, (-1.82, y, 2.5), (0.1, 1.2, 0.08), plank_dark, r=0.01)
        for s in (-1, 1):
            bit(v, (-1.9, y + 1.05 * s, 2.5), (0.1, 0.55, 1.45), teal, r=0.02)
    for s in (-1, 1):
        for x in (-3.4, -5.4, -7.4):
            bit(v, (x, s * 4.24, 2.5), (1.0, 0.1, 1.0), window, r=0.02)
            bit(v, (x, s * 4.22, 1.85), (1.3, 0.3, 0.14), teal, r=0.02)
    for i, (z, y) in enumerate(((3.7, 5.6), (4.7, 4.5), (5.7, 3.3), (6.7, 2.0), (7.6, 0.7))):  # thatched roof in layers
        v.loft([[(-10.0 + 0.25 * i, -y, z), (0.2 - 0.25 * i, -y, z), (0.2 - 0.25 * i, y, z), (-10.0 + 0.25 * i, y, z)], [(-9.6 + 0.3 * i, -y + 1.5, z + 1.25), (-0.2 - 0.3 * i, -y + 1.5, z + 1.25), (-0.2 - 0.3 * i, y - 1.5, z + 1.25), (-9.6 + 0.3 * i, y - 1.5, z + 1.25)]] if y > 1.6 else
               [[(-9.0, -y, z), (-0.8, -y, z), (-0.8, y, z), (-9.0, y, z)], [(-8.8, -0.2, z + 0.7), (-1, -0.2, z + 0.7), (-1, 0.2, z + 0.7), (-8.8, 0.2, z + 0.7)]], thatch, uv=1.7)
    for y in (-5.0, 5.0):
        L.pole(v, (-0.4, y, 0.4), (-0.4, y, 3.9), 0.16, bark, n=8)
        lantern(v, -0.2, y * 0.93, 3.6, 1.5)
    at = T((0.45, 0, 4.9)) @ R(radians(90), 4, "Z")  # its sign
    bit(v, (0, 0, 0), (6.4, 0.22, 1.5), plank_dark, matrix=at, r=0.06)
    L.letters(v, "KRAKEN INN", 0.72, 0.14, lamp, matrix=at @ T((0, -0.16, 0)))
    skull(v, T((0.5, 0, 6.5)) @ M.Diagonal((0.85, 0.85, 0.85, 1)), bone, dark, flame, n=16)
    barrel(v, -1.1, 3.6, 0.5)
    barrel(v, -1.1, -3.5, 0.5)
    bit(v, (-7, 1.5, 7), (1.4, 1.4, 5), rock, r=0.15)  # chimney
    c.box((-4.7, 0, 0), (9.4, 10.8, 1.0), plank)
    c.box((-5, 0, 2.5), (6.4, 8.4, 5.0), plank)


def west():
    v, c = Mesh(), Mesh()
    dice = random.Random(4)
    isle(v, c, shore(blob(-36, 0, 14.6, 17.7, 5, n=60)), 0, sand, 7, seed=5)
    marks = Mesh()
    danger(marks, dice, -2.05, 2.05, 21.9, 33.2, 0.0)
    join(v, marks, R(radians(90), 4, "Z"))
    hut_v, hut_c = Mesh(), Mesh()
    hut(hut_v, hut_c)
    join(v, hut_v, T((-49.6, 0, 0)))
    join(c, hut_c, T((-49.6, 0, 0)))
    for x, y, t in ((-37.0, 3.4, 0), (-37.0, -3.4, 0)):
        arrow(v, x, y, 0.0, t, red, 1.0)
    # a boardwalk from the inn to the piers
    for i in range(16):
        L.rbox(v, (-45.0, -14.6 + i * 1.95, 0.0), (3.6, 0.8 + 0.5 * (i % 2), 0.12), plank_grey if i % 3 else plank, r=0.03)
    tufts(v, dice, [(-48.6, 8), (-49, 10.6), (-47.5, 13), (-47.8, -12.5), (-23.0, 9), (-23.2, -8), (-29, 16), (-48.9, -8.5), (-31, -16.4)])
    beach_things(v, dice, [(-30, 9), (-39, 12), (-40, -13), (-27, -11), (-33, -8), (-37.5, 8.5), (-25.5, 12.5), (-31, 5.4), (-41, -6)])
    stones(v, c, dice, [(-48.4, 13.6, 1.2), (-49.0, -13.0, 1.4), (-23.0, 12.6, 0.8), (-23.0, -12.8, 0.9)])
    static("InnIsle", v, c)


def north():
    """The beach with the ramp to the terrace, and the skull rock behind it"""
    v, c = Mesh(), Mesh()
    dice = random.Random(6)
    isle(v, c, shore(blob(0, 33, 17.8, 12.0, 9, n=60)), 0, sand, 7, seed=7)
    isle(v, c, blob(0, 51.5, 18.2, 9.6, 11, n=48, power=5), TERRACE, grass, 6, seed=8)
    danger(v, dice, -2.05, 2.05, 21.9, 33.2, 0.0)
    y0, y1 = 33.4, 41.75
    for m, mat in ((v, plank_dark), (c, plank)):
        m.loft([[(x, y0, -0.4), (x, y0, 0.0), (x, y1, TERRACE + 0.008), (x, y1 + 0.8, TERRACE + 0.008), (x, y1 + 0.8, -0.4)] for x in (-4.6, 4.6)], mat)
    lean = atan2(TERRACE, y1 - y0)
    for i in range(16):
        f = (i + 0.5) / 16
        L.rbox(v, (0, 0, 0), (9.5, 0.54, 0.1), plank if i % 3 else plank_grey, matrix=T((0, y0 + (y1 - y0) * f, 0.05 + TERRACE * f)) @ R(lean, 4, "X"), r=0.03)
    for s in (-1, 1):
        v.loft([[(s * 4.6 + a, y, z + b) for a, b in ((-0.22, -0.3), (0.22, -0.3), (0.22, 0.14), (-0.22, 0.14))] for y, z in ((y0, 0.0), (y1, TERRACE + 0.02), (y1 + 0.8, TERRACE + 0.02))], trim)
    big = T((0, 63.5, 10.3)) @ R(radians(-90), 4, "Z") @ M.Diagonal((7.6, 7.6, 7.4, 1))
    skull(v, big, bone_rock, dark, flame, n=26)
    for s in (-1, 1):  # moss and rocks around it
        for x, y, r, h in ((9.5, 61, 4.2, 7), (12.5, 66, 4.8, 10), (6.5, 58.6, 1.8, 2.2), (5, 69, 6, 13)):
            seed = dice.uniform(0, 6)
            v.lathe([(r * 0.9, -13), (r * 0.75, -6), (r, 0), (r * 0.8, h * 0.6), (r * 0.35, h)], rock, n=11, matrix=T((s * x, y, 0)), wave=lambda i, a, q, z: (q * (1 + 0.12 * sin(3 * a + seed + i)), z), uv=6)
        v.lathe([(0.3, 0), (0.34, 1.5), (0.7, 1.7), (0.7, 1.9), (0.5, 1.95)], iron, n=10, matrix=T((s * 7.6, 55.6, TERRACE)))
        for q in range(3):
            v.lathe([(0.45 - 0.1 * q, 0), (0.5 - 0.12 * q, 0.5), (0.05, 1.5)], flame, n=7, matrix=T((s * 7.6 + 0.15 * q * s, 55.6 + 0.1 * q, TERRACE + 1.85 + 0.2 * q)))
        c.lathe([(0.55, -0.2), (0.55, 2.0)], iron, n=6, matrix=T((s * 7.6, 55.6, TERRACE)))
    v.lathe([(9.0, -13), (7.5, -7), (8.5, -1.0), (8.6, 1.6), (6.5, 2.8)], rock, n=18, matrix=T((0, 64, 0)), uv=6, wave=lambda i, a, q, z: (q * (1 + 0.06 * sin(4 * a + i)), z))
    c.lathe([(8.4, -8), (8.6, 1.6), (7.6, 9), (7.4, 14), (3, 19)], rock, n=14, matrix=T((0, 64.2, 0)))
    for x, y, long, turn in ((-3.5, 64, 7, 20), (3.6, 63, 6, -15)):  # creepers on the skull
        v.tube(spline([(x, y - 2.5, 18.4), (x * 1.3, y - 6.0, 16.5), (x * 1.25, y - 7.9, 13), (x * 1.3, y - 8.0, 13 - long * 0.4)], 9), [0.2, 0.3, 0.3, 0.3, 0.28, 0.25, 0.2, 0.14, 0.05], leaf, n=6)
    tufts(v, dice, [(-15, 36), (15.2, 35), (-8, 41.6), (8.5, 41.4), (-13, 24.5), (12.4, 25)])
    tufts(v, dice, [(-15.5, 53), (15.6, 54), (-10, 57.6), (10.4, 57.6), (-15, 57), (-5, 45), (9, 45.2), (15, 57.3)], TERRACE)
    beach_things(v, dice, [(-7, 26), (9, 30), (-11, 32), (6, 23.6), (12, 38), (-9, 38), (4.2, 29), (-5, 30.5)])
    stones(v, c, dice, [(-15.4, 40.4, 1.1), (15.8, 39.8, 0.9)])
    stones(v, c, dice, [(-15.6, 55.8, 1.3), (15.4, 56.3, 1.2)], TERRACE)
    static("SkullBeach", v, c)


def east():
    """The fort with the lighthouse"""
    v, c = Mesh(), Mesh()
    dice = random.Random(9)
    isle(v, c, shore(blob(36, 0, 14.6, 17.7, 21, n=60, power=5)), 0, cobble, 4, seed=11)
    # a compass rose in the floor
    L.plate(v, L.circle(5.6, 40, 35, 0), 0.03, 0.06, teal)
    L.plate(v, L.circle(5.1, 40, 35, 0), 0.05, 0.06, cobble, uv=3)
    for i in range(8):
        a = 45.0 * i
        long = 4.9 if i % 2 == 0 else 3.3
        at = T((35, 0, 0)) @ R(radians(a), 4, "Z")
        for s, mat in ((-1, gold), (1, hull_red)):
            L.plate(v, [(0.3, 0), (0.9, s * 0.62), (long, 0)][::s], 0.075 if i % 2 == 0 else 0.065, 0.06, mat, matrix=at)
    tower = T((52.5, 0, 0))
    v.lathe([(5.4, -13), (4.4, -7), (5.0, -1), (4.9, 0.6)], rock, n=16, matrix=tower, uv=6, wave=lambda i, a, q, z: (q * (1 + (0.07 * sin(5 * a + i) if i < 3 else 0)), z))
    v.lathe([(4.5, 0.5), (4.6, 1.1), (4.2, 1.25)], cobble, n=24, matrix=tower)
    radii = [(3.6 - 0.105 * z, 1.2 + z) for z in (0, 3.2, 6.4, 9.6, 12.8, 16)]
    v.lathe(radii, [white, red, white, red, white, white, white], n=28, matrix=tower)
    for i, (r, z) in enumerate(radii):
        L.revolve(v, [(r - 0.1, z - 0.12), (r + 0.1, z - 0.12), (r + 0.1, z + 0.12), (r - 0.1, z + 0.12)], gold if i else iron, n=28, matrix=tower)
    v.lathe([(1.8, 17.2), (2.9, 18), (2.9, 18.3)], plank_dark, n=24, matrix=tower)
    L.fence(v, [(52.5 + 2.75 * cos(2 * pi * i / 12), 2.75 * sin(2 * pi * i / 12), 18.3) for i in range(13)], 1.0, iron, iron, every=2, radius=0.05)
    v.lathe([(1.35, 18.3), (1.35, 20.9)], lamp, n=16, matrix=tower)
    for i, a, p in kit.around(8, 1.45):
        L.pole(v, (52.5 + p[0], p[1], 18.3), (52.5 + p[0], p[1], 21), 0.09, iron, n=5)
    v.lathe([(2.0, 20.9), (1.75, 21.4), (1.0, 22.2), (0.25, 22.8), (0.25, 23.1)], red, n=20, matrix=tower)
    v.ball((52.5, 0, 23.4), 0.4, gold, n=10)
    for a, z in ((180, 5), (160, 10), (200, 14)):
        at = tower @ R(radians(a), 4, "Z") @ T((3.6 - 0.105 * z, 0, z + 1.2))
        L.rbox(v, (0, 0, 0), (0.4, 0.9, 1.4), plank_dark, matrix=at, r=0.05)
        L.rbox(v, (0.1, 0, 0), (0.3, 0.6, 1.1), window, matrix=at, r=0.03)
    L.rbox(v, (48.95, 0, 1.55), (0.5, 1.7, 2.9), plank_dark, r=0.08)
    L.rbox(v, (48.75, 0, 1.45), (0.3, 1.3, 2.5), teal, r=0.05)
    c.lathe([(4.9, -8), (4.6, 1.1), (3.6, 1.3), (2.0, 17), (2.9, 18.2), (1.0, 22)], cobble, n=12, matrix=tower)
    for s in (-1, 1):  # battlements with cannons
        points = [(49.9, 5.4), (50.0, 9.5), (49.4, 13.2)]
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            long, turn = hypot(x1 - x0, y1 - y0), atan2((y1 - y0) * s, x1 - x0)
            at = T(((x0 + x1) / 2, s * (y0 + y1) / 2, 0)) @ R(turn, 4, "Z")
            v.box((0, 0, 0.35), (long + 0.5, 0.9, 1.1), cobble, matrix=at, uv=3)
            c.box((0, 0, 0.7), (long + 0.5, 0.9, 1.8), cobble, matrix=at)
            for q in (-1, 0, 1):
                L.rbox(v, (q * long / 2.6, 0, 1.25), (0.85, 1.0, 0.75), cobble, matrix=at, r=0.06)
        cannon(v, 47.6, s * 7.6, 0, 0)
        c.box((47.6, s * 7.6, 0.6), (3.2, 1.2, 1.5), iron)
        for q in range(4):  # balls
            v.ball((46.2 + 0.42 * (q % 3), s * 9.6, 0.2 + (0.33 if q == 3 else 0)), 0.22, iron, n=8)
    tufts(v, dice, [(23.0, 10), (23.2, -11), (29, 16.4), (46.5, 15), (46.8, -14.8)])
    stones(v, c, dice, [(23.2, 13, 0.8), (23.4, -13.3, 0.9)])
    static("FortIsle", v, c)


QUAY = [(-18, -49.4), (18, -49.4), (18, -35.4), (12.9, -30.3), (9.6, -30.3), (9.6, -34), (-9.6, -34), (-9.6, -30.3), (-12.9, -30.3), (-18, -35.4)]


def quay():
    v, c = Mesh(), Mesh()
    dice = random.Random(14)
    L.plate(v, QUAY, 0.0, 0.35, plank_grey, plank_dark, trim=trim, width=0.35, band=0.3, uv=4.6)
    L.plate(c, QUAY, 0.0, 0.8, plank)
    for x in (-17, -11.2, -5, 5, 11.2, 17):  # piles, beams and braces
        rows = (-48.4, -41.5, -35) if abs(x) < 10 else (-48.4, -42.5, -37.2) if abs(x) > 12 else (-48.4, -41.5, -36, -31.2)
        for y in rows:
            pile(v, x, y, -0.3)
        L.rbox(v, (x, (rows[0] + rows[-1]) / 2, -0.55), (0.4, rows[-1] - rows[0] + 1.6, 0.45), plank_dark, r=0.05)
        for a, b in zip(rows, rows[1:]):
            v.tube([(x, a, -6.5), (x, b, -1.0)], 0.14, plank_dark, n=6)
            v.tube([(x, a, -1.0), (x, b, -6.5)], 0.14, plank_dark, n=6)
    for y in (-48.4, -41.5, -35):
        L.rbox(v, (0, y, -0.95), (35.4, 0.4, 0.4), plank_dark, r=0.05)
    danger(v, dice, -1.85, 1.85, -49.0, -40.2, 0.0, broken=True)
    for i in range(3):
        arrow(v, 0, -38.9 + 1.7 * i, 0.0, 90, red if i % 2 == 0 else white, 1.1)
    for x, y in ((10.2, -31.0), (-10.2, -31.0), (10.2, -34.6), (-10.2, -34.6), (4.2, -34.6), (-4.2, -34.6)):
        bollard(v, c, x, y, 0.0)
    for s in (-1, 1):
        L.rope(v, (s * 10.2, -34.6, 0.55), (s * 4.2, -34.6, 0.55), 0.2, 0.07, rope)
        # a row of planks in another color along the way
        for i in range(5):
            L.rbox(v, (s * 13.6, -36.6 - 2.5 * i, 0.0), (4.6, 0.75, 0.08), teal, r=0.03)
    # a net that hangs over the inner edge
    for i in range(9):
        x = -9.6 + i * 0.62
        v.tube([(x, -33.95, 0.0), (x + 0.1 * sin(i), -33.8, -1.2), (x, -33.75, -2.9 + 0.35 * sin(2 * i))], 0.04, net, n=4)
    for j in range(5):
        v.tube([(-9.7, -33.82, -0.4 - 0.52 * j), (-7, -33.78, -0.55 - 0.52 * j), (-4.5, -33.82, -0.4 - 0.52 * j)], 0.04, net, n=4)
    for i in range(5):
        v.ball((-9.4 + i * 1.2, -33.75, -2.95), 0.2, trim, n=8)
    static("Quay", v, c)


def rowboat(m, matrix, mat=teal, broken=False):
    n = 9
    rings, inner = [], []
    for i in range(n):
        t = i / (n - 1)
        x = -2.3 + 4.6 * t
        w = 0.95 * (1 - abs(2 * t - 0.85) ** 2.6 * 0.55) if t < 0.93 else 0.12
        h = 0.75 + 0.28 * (2 * t - 0.9) ** 2
        rings.append([(x, -w, h), (x, -w * 0.8, 0.28), (x, -0.12, 0.0), (x, 0.12, 0.0), (x, w * 0.8, 0.28), (x, w, h), (x, w - 0.1, h), (x, w * 0.72, 0.36), (x, 0.0, 0.14), (x, -w * 0.72, 0.36), (x, -w + 0.1, h)])
    if broken:
        rings = rings[2:]
    m.loft(rings, [hull_low, mat, mat, mat, white, white, plank, plank, plank, plank, white][:11], matrix=matrix, uv=3)
    for x in (-0.9, 0.5):
        L.rbox(m, (x, 0, 0.55), (0.35, 1.75, 0.08), plank, matrix=matrix, r=0.02)


def islet():
    """The lookouts in the corners, one model for all four"""
    v, c = Mesh(), Mesh()
    dice = random.Random(31)
    isle(v, c, blob(0, 0, 7.4, 7.4, 13, n=36, power=3.2), 0, sand, 7, seed=17)
    L.plate(v, L.circle(2.9, 30), 0.03, 0.06, trim)
    L.plate(v, L.circle(2.5, 30), 0.05, 0.06, plank, uv=3)
    for q in (45, -45):  # X marks the spot
        L.rbox(v, (0, 0, 0.05), (4.0, 0.62, 0.08 + 0.01 * (q > 0)), red, matrix=R(radians(q), 4, "Z"), r=0.02)
    beach_things(v, dice, [(4.4, 2), (-4.3, -2.6), (3.0, -4.6), (-3.2, 4.4)])
    static("Lookout", v, c)


BRIDGE = (22.0, 6.0)


def bridge(name="Bridge", up=0.0, flat=2.4, longer=0.0):
    """The long way round. Along x, its rail is on the +y side. up: m its -x end is higher, flat: m that both ends stay level, so they lie smoothly on what they meet"""
    v, c = Mesh(), Mesh()
    long, wide = BRIDGE[0] + longer, BRIDGE[1]

    def high(x):
        return up * min(1, max(0, (long / 2 - flat - x) / (long - 2 * flat)))
    n = 27
    dice = random.Random(2)
    for i in range(n):
        bit(v, (-long / 2 + (i + 0.5) * long / n, dice.uniform(-0.06, 0.06), -0.1), (long / n - 0.05, wide - 0.5, 0.2), plank if i % 5 else plank_grey, r=0.025)
        bit(v, (-long / 2 + (i + 0.5) * long / n, 0, -0.119), (long / n, wide - 0.7, 0.2), plank_dark)  # what one sees between the planks
    bit(v, (0, -wide / 2 + 0.13, -0.05), (long, 0.3, 0.24), trim, r=0.04)
    bit(v, (0, wide / 2 - 0.13, -0.05), (long, 0.3, 0.24), trim, r=0.04)
    for y in (-2.1, 2.1):
        bit(v, (0, y, -0.45), (long - 1, 0.35, 0.5), plank_dark, r=0.05)
    for x in (-5.5, 5.5):  # trestles
        for y in (-2.3, 2.3):
            pile(v, x, y, -0.6, 0.3)
        v.tube([(x, -2.3, -6), (x, 2.3, -1.2)], 0.13, plank_dark, n=6)
        v.tube([(x, 2.3, -6), (x, -2.3, -1.2)], 0.13, plank_dark, n=6)
    count = 6
    for i in range(count + 1):
        x = -long / 2 + 1.2 + (long - 2.4) * i / count
        v.tube([(x, wide / 2 - 0.15, -0.3), (x, wide / 2 - 0.15, 1.35)], [0.16, 0.13], bark, n=8)
        v.lathe([(0.2, 1.0), (0.23, 1.1), (0.2, 1.2)], rope, n=8, matrix=T((x, wide / 2 - 0.15, 0)))
        v.ball((x, wide / 2 - 0.15, 1.42), 0.17, trim, n=8)
        if i < count:
            step = (long - 2.4) / count
            for h, sag in ((0.55, 0.12), (1.12, 0.16)):
                L.rope(v, (x, wide / 2 - 0.15, h), (x + step, wide / 2 - 0.15, h), sag, 0.065, rope, parts=6, n=5)
            for q in range(1, 6):
                v.tube([(x + step * q / 6, wide / 2 - 0.15, 0.05), (x + step * q / 6, wide / 2 - 0.15, 1.0)], 0.03, rope, n=3)
    lantern(v, 0, wide / 2 - 0.45, 1.75, 1.0)
    bit(v, (0, wide / 2 - 0.3, 1.78), (0.1, 0.5, 0.1), plank_dark, r=0.02)
    v.tube([(0, wide / 2 - 0.15, 1.2), (0, wide / 2 - 0.15, 1.85)], 0.1, bark, n=6)
    bends = [-long / 2 + flat, long / 2 - flat] if up else []
    for y, w, z0, z1, l in ((0, wide, -0.7, 0, long), (wide / 2 - 0.15, 0.3, -0.1, 1.2, long - 2.2)):
        c.loft([[(x, y - w / 2, high(x) + z0), (x, y + w / 2, high(x) + z0), (x, y + w / 2, high(x) + z1), (x, y - w / 2, high(x) + z1)] for x in (-l / 2, *bends, l / 2)], plank)
    if up:
        for p in v.bm.verts:
            p.co.z += high(p.co.x)
    static(name, v, c)


def pier(name, long, posts):
    """Where a short way begins: ends at x = 0, the way goes on to +x"""
    v, c = Mesh(), Mesh()
    wide = 8.0
    n = round(long / 0.8)
    for i in range(n):
        bit(v, (-long + (i + 0.5) * long / n, 0, -0.1), (long / n - 0.03, wide - 0.1, 0.2), plank if i % 4 else plank_grey, r=0.025)
        bit(v, (-long + (i + 0.5) * long / n, 0, -0.119), (long / n, wide - 0.2, 0.2), plank_dark)
    for i in range(8):  # the edge in red and white
        bit(v, (-0.14, -wide / 2 + (i + 0.5) * wide / 8, -0.13), (0.3, wide / 8 - 0.02, 0.36), trim if i % 2 else white, r=0.03)
    for y in (-3.4, 3.4):
        bit(v, (-long / 2, y, -0.42), (long - 0.5, 0.35, 0.45), plank_dark, r=0.05)
        pile(v, -0.8, y, -0.5)
        pile(v, -long + 1.0, y, -0.5)
        v.tube([(-0.8, y, -5), (-long + 1, y, -1)], 0.13, plank_dark, n=6)
    if name == "Pier":
        arrow(v, -2.6, 0, 0.0, 0, white, 1.1)
        for y in (-3.6, 3.6):
            bollard(v, c, -0.75, y)
    for s in (-1, 1) if posts else ():  # carved posts on both sides of the barrels, with the axle on a beam between them
        x, y = -0.75, s * 3.62
        v.loft([[(x + a * w, y + b * w, z) for a, b in ((-1, -0.6), (-0.6, -1), (0.6, -1), (1, -0.6), (1, 0.6), (0.6, 1), (-0.6, 1), (-1, 0.6))] for z, w in ((-12, 0.55), (0.0, 0.52), (0.3, 0.6), (1.4, 0.62), (1.55, 0.48), (1.75, 0.6), (3.0, 0.64), (3.2, 0.5), (3.3, 0.7), (3.55, 0.72))], bark, uv=3)
        at = T((x, y, 0)) @ R(radians(180), 4, "Z")
        for z, mat in ((0.95, teal), (2.45, red)):  # two faces, towards who comes
            for q in (-1, 1):
                v.ball((0.58, 0.24 * q, z + 0.22), 0.17, eye if z > 2 else white, n=8, matrix=at)
                v.ball((0.72, 0.24 * q, z + 0.22), 0.07, dark, n=6, matrix=at)
                bit(v, (0.6, 0.26 * q, z + 0.45), (0.22, 0.42, 0.13), mat, matrix=at @ R(radians(8 * q), 4, "X"), r=0.03)
            bit(v, (0.66, 0, z + 0.05), (0.25, 0.2, 0.34), mat, matrix=at, r=0.05)
            bit(v, (0.58, 0, z - 0.28), (0.2, 0.8, 0.26), dark, matrix=at, r=0.05)
            for q in range(4):
                bit(v, (0.68, -0.27 + 0.18 * q, z - 0.23), (0.08, 0.13, 0.13), bone, matrix=at, r=0.01)
        v.lathe([(0.35, 3.5), (0.5, 3.75), (0.42, 3.8)], iron, n=8, matrix=T((x, y, 0)))
        v.lathe([(0.34, 3.7), (0.38, 4.05), (0.04, 4.9)], flame, n=7, matrix=T((x, y, 0)))
        c.box((x, y, 1.6), (1.15, 1.15, 3.6), bark)
    if posts:
        bit(v, (-0.75, 0, LOG_Z - 0.12), (0.8, 7.6, 1.0), plank_dark, r=0.1)
        for y in (-1.5, 1.5):
            pile(v, -0.75, y, -2.9, 0.4)
        v.lathe([(0.32, -0.9), (0.32, 0.42)], iron, n=12, matrix=T((0, 0, LOG_Z)) @ R(radians(90), 4, "Y"))
        v.lathe([(0.7, -0.3), (0.7, -0.05)], iron, n=12, matrix=T((-0.05, 0, LOG_Z)) @ R(radians(90), 4, "Y"))
        for i in range(3):
            arrow(v, -long + 0.9 + 1.2 * i, 0, 0.0, 0, red if i % 2 else white, 0.9)
    c.box((-long / 2, 0, -0.35), (long, wide, 0.7), plank)
    static(name, v, c)


def anchor_bridge():
    """Below the anchor, along x. No rails: this is where one is swept off"""
    v, c = Mesh(), Mesh()
    long, wide = 2 * END - 0.04, 6.4
    n = 28
    dice = random.Random(5)
    for i in range(n):
        bit(v, (-long / 2 + (i + 0.5) * long / n, 0, -0.1), (long / n - 0.03, wide - 0.5, 0.2), stained if abs(i - n / 2 + 0.5) < 3 else plank if i % 4 else plank_grey, r=0.025)
    for s in (-1, 1):
        parts = 22
        for i in range(parts):
            x = -long / 2 + (i + 0.5) * long / parts
            near = abs(x) < 4.4
            bit(v, (x, s * (wide / 2 - 0.14), -0.06), (long / parts - 0.02, 0.3, 0.26), (red if i % 2 else white) if near else trim, r=0.03)
        bit(v, (0, s * 2.2, -0.45), (long, 0.4, 0.5), plank_dark, r=0.05)
        for x in (-8.3, 0, 8.3):
            pile(v, x, s * 2.3, -0.6)
    for x in (-8.3, 0, 8.3):
        v.tube([(x, -2.3, -6), (x, 2.3, -1.2)], 0.14, plank_dark, n=6)
        v.tube([(x, 2.3, -6), (x, -2.3, -1.2)], 0.14, plank_dark, n=6)
    for s in (-1, 1):  # where the anchor passes
        for i in range(8):
            bit(v, (s * 2.6, -wide / 2 + 0.55 + (i + 0.5) * (wide - 1.1) / 8, 0.0), (0.35, (wide - 1.1) / 8 - 0.02, 0.08), red if i % 2 else white, r=0.02)
        arrow(v, 0, s * 1.4, 0.0, 90 * s, white, 0.9)
    c.box((0, 0, -0.35), (long, wide, 0.7), plank)
    static("AnchorBridge", v, c)


HOOK = 14.6  # m, where the anchor hangs


def crane(far):
    """A harbour crane with a tread wheel. Its foot is at the origin, the hook far m to +x"""
    v, c = Mesh(), Mesh()
    L.plate(v, L.rounded((5, 5), 0.5, x=0, y=0), DECK + 0.005, 0.4, plank_grey, plank_dark, trim=trim, width=0.25)
    c.box((0, 0, DECK - 0.37), (5, 5, 0.75), plank)
    for x in (-2, 2):
        for y in (-2, 2):
            pile(v, x, y, -0.2)
    for s in (-1, 1):
        bit(v, (0.6, 1.15 * s, 7.4), (0.6, 0.45, 15.0), plank_dark, r=0.08)
        v.tube([(-2.1, 1.15 * s, 0.1), (0.4, 1.15 * s, 11.5)], 0.24, plank_dark, n=8)
        v.tube([(2.2, 1.6 * s, 0.1), (0.7, 1.15 * s, 5)], 0.2, plank_dark, n=8)
        bit(v, (far / 2 - 0.6, 0.62 * s, HOOK + 0.9), (far + 3.2, 0.34, 0.62), plank, r=0.06)
        v.tube([(0.6, 1.0 * s, 7.5), (far * 0.42, 0.62 * s, HOOK + 0.6)], 0.24, plank_dark, n=8)
        L.rope(v, (0.6, 1.0 * s, 18.6), (far - 0.5, 0.62 * s, HOOK + 1.3), 0.25, 0.07, rope)
        L.rope(v, (0.6, 1.0 * s, 18.6), (-2.4, 0.9 * s, HOOK + 1.0), 0.05, 0.07, rope)
        L.revolve(v, [(2.45, -0.14), (2.8, -0.14), (2.8, 0.14), (2.45, 0.14)], hull_red, n=24, matrix=T((-0.9, s * 1.9, 4.0)) @ R(radians(90), 4, "X"))  # the tread wheel
        for i in range(4):
            bit(v, (0, 0, 0), (5.0, 0.16, 0.24), plank_dark, matrix=T((-0.9, s * 1.9, 4.0)) @ R(pi * i / 4, 4, "Y"), r=0.03)
        bit(v, (0.6, 0.85 * s, 17), (0.45, 0.35, 4.2), plank_dark, r=0.06)
    for i in range(16):
        a = 2 * pi * i / 16
        bit(v, (2.6 * cos(a), 0, 2.6 * sin(a)), (0.1, 3.7, 0.55), plank, matrix=T((-0.9, 0, 4.0)) @ T((2.6 * cos(a), 0, 2.6 * sin(a))) @ R(-a, 4, "Y") @ T((-2.6 * cos(a), 0, -2.6 * sin(a))), r=0.02)
    v.tube([(-0.9, -2.5, 4), (-0.9, 2.5, 4)], 0.26, iron, n=10)
    for z in (9.5, 12.5, 18.4):
        bit(v, (0.6, 0, z), (0.5, 2.6 if z < 15 else 2.2, 0.4), plank_dark, r=0.05)
    for x in (2.5, 5.5, 8.5, 11.5, 14.5):
        if x < far - 1:
            bit(v, (x, 0, HOOK + 0.9), (0.3, 1.5, 0.35), plank_dark, r=0.04)
    v.tube([(far - 0.01, -1.0, HOOK + 0.9), (far + 0.01, 1.0, HOOK + 0.9)], 0.2, iron, n=8)  # a big pulley with the hook
    v.lathe([(0.75, -0.2), (0.6, -0.1), (0.6, 0.1), (0.75, 0.2)], trim, n=20, matrix=T((far, 0, HOOK + 0.9)) @ R(radians(90), 4, "X"))
    for y in (-0.3, 0.3):
        bit(v, (far, y, HOOK + 0.35), (0.7, 0.1, 1.5), iron, r=0.03)
    L.rope(v, (far, 0, HOOK + 1.65), (0.6, 0, 17.0), 0.35, 0.08, rope)
    v.tube([(-0.9, 0.3, 4.2), (0.6, 0.1, 17.0)], 0.08, rope, n=5)
    bit(v, (-2.6, 0, HOOK + 0.6), (1.6, 1.9, 1.7), iron, r=0.12)  # counterweight
    lantern(v, far * 0.55, 0, HOOK + 0.75, 1.7)
    lantern(v, far + 1.0, 0, HOOK + 0.75, 1.7)
    sheet(v, lambda a, b: (0.6 - 0.02 * a, 0.2 + 2.6 * a, 21.2 - 1.6 * b + 0.25 * sin(5 * a) + 0.35 * a * (0.5 - b)), 7, 2, 0.05, black)
    v.tube([(0.6, 0, 18.4), (0.6, 0, 21.6)], 0.08, plank_dark, n=6)
    skull(v, T((0.5, 1.5, 20.4)) @ R(radians(180), 4, "Z") @ M.Diagonal((0.12, 0.42, 0.42, 1)), bone, black, None, n=12)
    c.box((0.2, 0, 7), (1.4, 3.0, 15), plank)
    c.box((-0.9, 0, 4.0), (5.0, 4.2, 5.2), plank)
    static("Crane", v, c)


# ---------------------------------------------------------------- the pirate ship

def ship():
    """Along x, its bow at +x, its side that looks at the quay at y = +6.7"""
    v, c = Mesh(), Mesh()
    beam = 6.7
    stations = [(-24, 0.74, 7.4), (-21, 0.88, 6.9), (-16, 0.985, 6.4), (-10, 1, 6.2), (0, 1, 6.1), (9, 1, 6.2), (15, 0.96, 6.6), (19.5, 0.76, 7.2), (23, 0.44, 8.0), (25.6, 0.07, 8.8)]
    side = [(0.06, -12.5), (0.6, -11), (0.93, -6), (1.0, -1.2), (1.0, 3.75), (1.015, 3.8), (1.015, 4.25), (0.99, 4.3), (0.96, None), (0.985, 0.0), (0.985, 0.35), (0.86, 0.35), (0.86, -0.05)]
    rings = []
    for x, w, deck in stations:
        half = []
        for a, z in side:
            z = deck - 0.3 if z is None else deck + z if abs(z) < 0.5 else z
            lean = max(0, x - 15) * 0.05 * (z + 4) * 0.25
            half.append((x + (lean if z > -4 else (z + 4) * max(0, x - 15) * 0.05), w * a * beam, z))
        rings.append([*half, *[(x_, -y, z) for x_, y, z in reversed(half)]])
    mats = [hull_low, hull_low, hull_low, hull, gold, gold, gold, hull_red, gold, gold, gold, plank_dark]
    v.loft(rings, [*mats, plank, *reversed(mats), hull_low], uv=4)
    # decks behind and in front
    for (x0, x1), (z0, z1), w in (((-24.6, -12.5), (6.0, 10.4), 0.8), ((-24.9, -18.5), (10.2, 13.4), 0.7), ((14, 21), (6.5, 9.2), 0.72)):
        y0 = [w * beam * (1.05 if x0 < 0 else 1.15), w * beam * (0.86 if x0 < 0 else 1.0)]
        a, b = (y0[1], y0[0]) if x0 < 0 else (y0[0], y0[1] * 0.75)
        v.loft([[(x0, -a, z0), (x1, -b, z0), (x1, b, z0), (x0, a, z0)], [(x0 - 0.3, -a * 1.02, z1), (x1, -b * 1.0, z1), (x1, b * 1.0, z1), (x0 - 0.3, a * 1.02, z1)]], hull, uv=4)
        for z, mat in ((z1 + 0.1, gold), ((z0 + z1) / 2 + 1.25, gold), (z0 + 0.75, gold)):
            v.loft([[(x0 - 0.45, -a * 1.045, z + h), (x1 + 0.12, -b * 1.03, z + h), (x1 + 0.12, b * 1.03, z + h), (x0 - 0.45, a * 1.045, z + h)] for h in (-0.13, 0.13)], mat)
        v.loft([[(x0 - 0.2, -a, z1 + h), (x1, -b, z1 + h), (x1, b, z1 + h), (x0 - 0.2, a, z1 + h)] for h in (0.1, 0.27)], plank, uv=4)
        L.fence(v, [(x1, b, z1 + 0.2), (x0 - 0.2, a, z1 + 0.2), (x0 - 0.2, -a, z1 + 0.2), (x1, -b, z1 + 0.2), (x1, b, z1 + 0.2)], 1.1, hull_red, gold, every=1.5, radius=0.09, rails=(1.0,))
        count = round((x1 - x0) / 2.4)
        for i in range(count):  # windows with a warm light
            t = (i + 0.5) / count
            x, y = x0 + (x1 - x0) * t, a + (b - a) * t
            for s in (-1, 1):
                at = T((x, s * y * 1.012, (z0 + z1) / 2 + 0.35)) @ R(atan2(s * (b - a), x1 - x0), 4, "Z")
                bit(v, (0, 0, 0), (1.25, 0.24, 1.35), gold, matrix=at, r=0.05)
                bit(v, (0, 0.04 * s, 0), (0.95, 0.24, 1.05), window, matrix=at, r=0.03)
                bit(v, (0, 0.06 * s, 0), (0.09, 0.24, 1.05), gold, matrix=at, r=0.02)
        if x0 < 0:
            for i in range(5):  # the big windows at the back
                y = (i - 2) * a * 0.38
                bit(v, (x0 - 0.2, y, (z0 + z1) / 2 + 0.2), (0.3, a * 0.3, 1.9), gold, r=0.05)
                bit(v, (x0 - 0.3, y, (z0 + z1) / 2 + 0.2), (0.25, a * 0.24, 1.6), window, r=0.03)
    for y in (-3.4, 0, 3.4):
        L.pole(v, (-25, y, 13.2), (-25.8, y, 15.0), 0.1, iron, n=6)
        lantern(v, -25.9, y, 16.1, 1.7)
    # the port of the ram, and those of the cannons above it
    bit(v, (0, beam - 0.02, 1.72), (4.44, 0.34, 3.78), gold, r=0.06)
    bit(v, (0, beam + 0.06, 1.72), (3.6, 0.3, 3.05), dark, r=0.02)
    for i in range(7):  # red and white around it
        for q in (-1, 1):
            bit(v, (q * 2.0, beam + 0.1, 0.17 + 0.5 * i), (0.36, 0.34, 0.48), red if i % 2 else white)
        bit(v, (-1.53 + 0.51 * i, beam + 0.1, 3.42), (0.49, 0.34, 0.3), white if i % 2 else red)
    bit(v, (0, 0, 0), (3.7, 0.22, 1.5), hull_red, matrix=T((0, beam + 0.65, 4.75)) @ R(radians(62), 4, "X"), r=0.05)  # its lid
    for x in (-1.2, 1.2):
        L.rope(v, (x, beam + 1.2, 5.05), (x, beam, 6.0), 0, 0.05, iron, parts=2, n=5)
    for x in (-19, -15.2, -11.4, -7.6, -3.8, 3.8, 7.6, 11.4, 15.2):
        w = next(w0 + (w1 - w0) * (x - x0) / (x1 - x0) for (x0, w0, _), (x1, w1, _) in zip(stations, stations[1:]) if x0 <= x <= x1)
        for s in (-1, 1):
            y = s * w * beam * 0.985
            bit(v, (x, y, 5.15), (1.15, 0.24, 1.05), gold, r=0.04)
            bit(v, (x, y + 0.05 * s, 5.15), (0.9, 0.24, 0.8), dark, r=0.03)
            v.lathe([(0.24, -0.4), (0.2, 0.7), (0.27, 0.8), (0.27, 0.95), (0.15, 0.95)], bronze, n=10, matrix=T((x, y + 0.2 * s, 5.1)) @ R(radians(-90 * s), 4, "X"))
            bit(v, (0, 0, 0), (1.05, 0.12, 0.85), hull_red, matrix=T((x, y + 0.42 * s, 6.0)) @ R(radians(62 * s), 4, "X"), r=0.03)
            if s > 0 and abs(x) > 3:  # round holes lower down
                bit(v, (x + 1.9, w * beam, 1.6), (0.75, 0.16, 0.75), gold, r=0.2) if x + 1.9 < 14 and abs(x + 1.9) > 3 else None
                bit(v, (x + 1.9, w * beam + 0.04, 1.6), (0.5, 0.16, 0.5), window, r=0.14) if x + 1.9 < 14 and abs(x + 1.9) > 3 else None
    # bow
    v.tube([(23, 0, 8.2), (36, 0, 13.6)], [0.42, 0.18], plank_dark, n=10)
    skull(v, T((27.6, 0, 7.4)) @ R(radians(-12), 4, "Y") @ M.Diagonal((1.25, 1.25, 1.25, 1)), gold, dark, flame, n=16)
    v.tube(spline([(23.6, 0, 4.0), (25.8, 0, 5.0), (27, 0, 6.3)], 6), [0.9, 0.8, 0.75, 0.7, 0.65, 0.6], gold, n=10)
    # masts. The sails are turned towards the arena
    turn = 38
    masts = ((-15.5, 10.3, 27.5, (5.6, 4.2)), (-1.5, 6.0, 37, (8.0, 6.6, 4.4)), (11.8, 6.2, 31, (7.0, 5.4)))
    for number, (x, z0, z1, yards) in enumerate(masts):
        v.tube([(x, 0, z0 - 1), (x, 0, (z0 + z1) / 2), (x, 0, z1)], [0.5, 0.4, 0.2], plank_dark, n=10)
        spans = [z0 + (z1 - z0) * f for f in ((0.52, 0.88) if len(yards) == 2 else (0.42, 0.72, 0.94))]
        for i, (half, z) in enumerate(zip(yards, spans)):
            at = T((x, 0, z)) @ R(radians(turn), 4, "Z")  # the yard is along x here, the sail looks to +y
            v.tube([(-half, 0.55, 0), (0, 0.55, 0), (half, 0.55, 0)], [0.12, 0.24, 0.12], plank_dark, n=8, matrix=at)
            for q in (-0.7, 0, 0.7):
                L.revolve(v, [(0.2, -0.1), (0.32, -0.1), (0.32, 0.1), (0.2, 0.1)], rope, n=8, matrix=at @ T((q * half, 0.55, 0)) @ R(radians(90), 4, "Y"))
            below = z - (spans[i - 1] if i else z0 + 4.0)
            if (number, i) in ((0, 1), (2, 0)):  # furled: a roll of cloth with ropes around it
                count = 18
                v.tube([(-half * 0.93 + 2 * half * 0.93 * q / count, 0.85, -0.42 - 0.14 * abs(sin(q * pi / 3))) for q in range(count + 1)], [0.12] + [0.34 + 0.13 * abs(sin(q * pi / 3)) for q in range(1, count)] + [0.12], sail, n=9, matrix=at)
                for q in range(1, 6):
                    qx = -half * 0.93 + 2 * half * 0.93 * q / 6
                    v.lathe([(0.4, -0.06), (0.4, 0.06)], rope, n=9, matrix=at @ T((qx, 0.85, -0.42)) @ R(radians(90), 4, "Y"))
                continue
            drop = below * 0.8
            tear = random.Random(number * 7 + i)
            rag = [tear.uniform(0, 0.24) * (1 + (q % 3 == 0)) for q in range(13)]

            def cloth(a, b, half=half, drop=drop, rag=rag):
                wide = half * (0.9 + 0.08 * b)
                return ((2 * a - 1) * wide, 0.75 + 1.7 * sin(pi * min(1, b * 0.93)) * (1 - 0.55 * (2 * a - 1) ** 2), -0.15 - drop * b * (1 - (rag[round(a * 12)] if b > 0.99 else 0)))
            sheet(v, lambda a, b: at @ Vector(cloth(a, b)), 12, 8, 0.05, sail)
            if (number, i) in ((1, 0), (1, 1)):  # the skull and crossed bones
                size = drop * (0.2 if i == 0 else 0.21)
                middle = cloth(0.5, 0.45)
                for face in (-1, 1):  # on both sides
                    look = at @ T((middle[0], middle[1] + 0.06 * face - 0.02, middle[2] + 0.2)) @ R(radians(90 * face), 4, "Z") @ M.Diagonal((0.16, size, size, 1))
                    skull(v, look, black, sail, None, n=16, tooth=sail)
                    for s in (-1, 1):
                        v.tube([(0.2, -1.9 * s, -1.9), (0.7, 0, -1.6), (0.2, 1.9 * s, -1.1)], 0.17, black, n=8, matrix=look)
            else:  # patches
                for _ in range(2):
                    a, b = tear.uniform(0.25, 0.75), tear.uniform(0.3, 0.6)
                    p = Vector(cloth(a, b))
                    bit(v, p + Vector((0, 0.03, 0)), (1.1, 0.12, 0.9), black if _ else hull_red, matrix=at, r=0.03)
        v.lathe([(0.6, 0), (1.15, 0.9), (1.2, 1.1), (0.9, 1.1)], plank, n=12, matrix=T((x, 0, spans[-1] - 2.0 if number == 1 else spans[0] + 1.0)))
        for s in (-1, 1):  # shrouds
            top = Vector((x, 0, spans[0] + 1.0 if number != 1 else spans[1] - 1.0))
            feet = [Vector((x - 2.2 + 1.5 * q, s * beam * (0.93 if number else 0.78), z0 + 0.4)) for q in range(4)]
            for f in feet:
                v.tube([f, top], 0.05, rope, n=4)
            for h in range(1, 8):
                f = h / 9
                v.tube([feet[0].lerp(top, f), feet[3].lerp(top, f)], 0.035, rope, n=3)
    for a, b in (((36, 0, 13.6), (11.8, 0, 30)), ((36, 0, 13.6), (11.8, 0, 22)), ((11.8, 0, 30), (-1.5, 0, 34)), ((-1.5, 0, 36), (-15.5, 0, 26.5)), ((-15.5, 0, 26.5), (-25, 0, 13.8))):
        v.tube([a, b], 0.05, rope, n=4)
    # the flag
    sheet(v, lambda a, b: (-1.5 - 5.2 * a, 0.5 * sin(5.5 * a) * a ** 0.4, 39.4 - 3.0 * b + 0.25 * sin(4 * a)), 14, 4, 0.05, black)
    v.tube([(-1.5, 0, 36.8), (-1.5, 0, 39.8)], 0.1, plank_dark, n=6)
    for s in (-1, 1):
        look = T((-3.7, 0.41 + 0.09 * s, 38.0)) @ R(radians(90 * s), 4, "Z") @ M.Diagonal((0.1, 0.62, 0.62, 1))
        skull(v, look, bone, black, None, n=14)
        for q in (-1, 1):
            v.tube([(0.1, -1.7 * q, -1.7), (0.5, 0, -1.2), (0.1, 1.7 * q, -0.7)], 0.15, bone, n=6, matrix=look)
    for i in range(12):  # lamps on a rope between the masts
        t = i / 11
        x, z = -15.5 + 27.3 * t, 18.5 - 5 * 4 * t * (1 - t) * 0.6
        v.ball((x, 0.6, z), 0.24, (lamp, spot, lamp)[i % 3], n=8)
    L.rope(v, (-15.5, 0.6, 18.7), (11.8, 0.6, 18.7), 3.0, 0.04, rope, parts=12, n=4)
    # collision: only its side can be reached. The ram comes out of a hole in it
    for x0, x1, y0, y1 in ((-24, -16, 5.0, 6.5), (-16, -2.1, 6.6, 6.7), (2.1, 14, 6.7, 6.6), (14, 20, 6.4, 5.0), (20, 25.5, 5.0, 0.6)):
        c.loft([[(x0, y0 - 1.6, z), (x1, y1 - 1.6, z), (x1, y1, z), (x0, y0, z)] for z in (-9, 9)], hull)
    c.loft([[(-2.4, 5.1, z), (2.4, 5.1, z), (2.4, 6.7, z), (-2.4, 6.7, z)] for z in (3.6, 9)], hull)
    c.loft([[(-2.4, 5.1, z), (2.4, 5.1, z), (2.4, 6.7, z), (-2.4, 6.7, z)] for z in (-9, -0.3)], hull)
    static("Ship", v, c)


# ---------------------------------------------------------------- dressing

def palm(name, height, bend, seed):
    v, c = Mesh(), Mesh()
    dice = random.Random(seed)
    line = spline([(0, 0, -0.6), (bend * 0.12, 0, height * 0.35), (bend * 0.45, 0, height * 0.72), (bend, 0, height)], 13)
    rings = [0.42 - 0.02 * i + (0.05 if i % 2 else 0) for i in range(13)]
    v.tube(line, rings, bark, n=8, around=2)
    v.lathe([(0.75, -0.3), (0.55, 0.15), (0.42, 0.5)], bark, n=8)
    top = line[-1]
    for i in range(11):
        a, long, up = 2 * pi * i / 11 + dice.uniform(-0.15, 0.15), dice.uniform(3.4, 4.5), dice.uniform(0.7, 1.9)
        out, side = Vector((cos(a), sin(a), 0)), Vector((-sin(a), cos(a), 0))
        ringsl = []
        for j in range(15):
            t = j / 14
            p = top + out * long * (t - 0.12 * t * t) + Vector((0, 0, up * 1.7 * t - (up + 2.9) * t * t))
            w = 0.62 * sin(pi * min(1, 0.08 + 0.95 * t)) ** 0.7 * (1.0 if j % 2 else 0.5) + 0.03
            ringsl.append([p - side * w - Vector((0, 0, w * 0.5)), p + Vector((0, 0, -0.03)), p + side * w - Vector((0, 0, w * 0.5)), p + Vector((0, 0, 0.05))])
        v.loft(ringsl, leaf_light if i % 3 == 0 else leaf)
    for i, a, p in kit.around(4, 0.33, 0.4):
        v.ball(top + Vector((p[0], p[1], -0.3)), 0.24, plank_dark, n=8)
    c.lathe([(0.45, -0.5), (0.4, height * 0.45)], bark, n=6)
    static(name, v, c)


def dressing():
    palm("PalmTall", 9.5, 2.6, 1)
    palm("PalmShort", 6.5, -1.7, 2)

    v, c = Mesh(), Mesh()  # lamp post
    v.tube([(0, 0, -0.4), (0.04, 0, 1.6), (0, 0, 3.7)], [0.2, 0.17, 0.14], bark, n=8)
    v.tube([(-0.25, 0, 3.45), (1.05, 0, 3.6)], 0.09, plank_dark, n=6)
    v.tube([(0.05, 0, 2.7), (0.65, 0, 3.5)], 0.07, plank_dark, n=6)
    v.lathe([(0.23, 1.2), (0.25, 1.35), (0.23, 1.5)], rope, n=8)
    lantern(v, 0.9, 0, 3.55, 1.5)
    c.lathe([(0.2, -0.4), (0.18, 3.7)], bark, n=6)
    static("Lamp", v, c)

    v, c = Mesh(), Mesh()  # crates, barrels, a net
    crate(v, 0, 0, 0, 1.3, 8)
    crate(v, 1.45, 0.2, 0, 1.1, -14, teal)
    crate(v, 0.2, 0.05, 1.3, 0.95, 31, hull_red)
    barrel(v, -0.1, 1.35, 0)
    barrel(v, 1.25, 1.45, 0, mat=hull)
    barrel(v, -1.35, 0.4, 0, mat=teal)
    v.lathe([(0.45, 0), (0.62, 0.12), (0.62, 0.3), (0.4, 0.42)], rope, n=12, matrix=T((-1.1, 1.5, 0)))
    sheet(v, lambda a, b: (0.95 + 1.0 * a, -0.55 + 1.3 * b, 1.18 - 0.75 * max(0, abs(a - 0.45) - 0.4) * 5 * 0.4 + 0.05 * sin(9 * a + 5 * b)), 6, 5, 0.05, net)
    c.loft([[(-1.9, -0.7, z), (2.1, -0.7, z), (2.1, 2.0, z), (-1.9, 2.0, z)] for z in (-0.3, 1.6)], plank)
    static("Cargo", v, c)

    v, c = Mesh(), Mesh()  # treasure
    L.rbox(v, (0, 0, 0.45), (2.0, 1.2, 0.9), hull, r=0.05)
    lid = T((0, 0.6, 0.9)) @ R(radians(65), 4, "X")
    v.loft([[(x, -1.2 + q[0], q[1]) for q in ((1.2, 0), (0, 0), (0.05, 0.35), (0.35, 0.58), (0.85, 0.58), (1.15, 0.35))] for x in (-1.0, 1.0)], hull, matrix=lid)
    for x in (-0.85, 0, 0.85):
        L.rbox(v, (x, 0, 0.45), (0.16, 1.28, 0.98), gold, r=0.02)
        v.loft([[(x + s, -1.24 + q[0], q[1]) for q in ((1.26, -0.02), (0, -0.02), (0.0, 0.38), (0.33, 0.64), (0.9, 0.64), (1.24, 0.38))] for s in (-0.09, 0.09)], gold, matrix=lid)
    v.ball((0, 0, 0.75), 0.9, treasure, n=14, scale=(1.05, 0.6, 0.62))
    dice = random.Random(5)
    for _ in range(44):
        a, r = dice.uniform(0, 2 * pi), dice.uniform(0.1, 2.1)
        inside = r < 0.85
        v.lathe([(0.13, 0), (0.13, 0.05)], treasure, n=7, matrix=T((r * cos(a) * (1.1 if inside else 1), r * sin(a) * (0.55 if inside else 1) - (0 if inside else 0.4), 1.33 - 0.55 * r * r if inside else 0.02)) @ R(dice.uniform(-0.5, 0.5) if inside else 0.1, 4, "X"))
    for x, y, mat in ((-0.5, -0.15, coral), (0.45, -0.25, spot), (0.1, 0.2, coral)):
        v.lathe([(0.02, 0), (0.17, 0.17), (0.12, 0.27)], mat, n=6, matrix=T((x, y, 1.18)))
    v.lathe([(0.12, 1.1), (0.05, 1.2), (0.06, 1.35), (0.24, 1.5), (0.26, 1.8), (0.2, 1.8)], gold, n=10, matrix=T((-0.15, -0.35, 0)))
    c.box((0, 0.1, 0.6), (2.1, 1.6, 1.8), hull)
    static("Treasure", v, c)

    v, c = Mesh(), Mesh()  # wrecked rowing boat on the sand
    rowboat(v, R(radians(16), 4, "X") @ M.Diagonal((1.25, 1.25, 1.25, 1)), teal, broken=True)
    for i in range(3):
        L.rbox(v, (-2.4 - 0.45 * i, -0.4 + 0.5 * i, 0.06), (1.5, 0.22, 0.06), teal, matrix=R(radians(14 * i - 10), 4, "Z"), r=0.01)
    v.tube([(-0.6, 1.0, 0.9), (1.6, 1.9, 0.05)], 0.05, plank, n=5)
    L.rbox(v, (1.75, 1.95, 0.08), (0.8, 0.28, 0.06), plank, matrix=M(), r=0.01)
    c.box((0.55, 0, 0.45), (4.4, 2.1, 1.1), teal)
    static("Wreck", v, c)

    v = Mesh()  # moored rowing boat, on the water
    rowboat(v, M.Diagonal((1.35, 1.35, 1.35, 1)), hull_red)
    v.lathe([(0.3, 0), (0.42, 0.05)], foam, n=16, matrix=M.Diagonal((8, 4, 1, 1)))
    v.tube([(-1.6, -1.6, 1.05), (0.9, 1.7, 0.95)], 0.06, plank, n=5)
    lantern(v, 2.9, 0, 2.3, 1.2)
    v.tube([(2.75, 0, 1.0), (2.85, 0, 2.35)], 0.05, plank_dark, n=5)
    static("Rowboat", v)

    v, c = Mesh(), Mesh()  # signpost
    v.tube([(0, 0, -0.4), (0, 0, 3.3)], [0.17, 0.13], bark, n=8)
    for z, turn, mat, text in ((2.85, 15, teal, "TO THE FERRY"), (2.2, 170, hull_red, "SHIP"), (1.6, -35, plank, "KEEP OUT")):
        at = T((0, 0, z)) @ R(radians(turn), 4, "Z")
        long = 2.5 if len(text) > 8 else 1.6
        v.prism([(-0.4, -0.24), (long, -0.24), (long + 0.35, 0), (long, 0.24), (-0.4, 0.24)], 0.1, mat, matrix=at @ T((0, -0.17, 0)))
        L.letters(v, text, 0.27, 0.05, white, matrix=at @ T((long / 2, -0.235, 0)))
        L.letters(v, text, 0.27, 0.05, white, matrix=at @ T((long / 2, -0.105, 0)) @ R(pi, 4, "Z"))
    v.ball((0, 0, 3.4), 0.2, trim, n=8)
    c.lathe([(0.2, -0.4), (0.18, 3.3)], bark, n=6)
    static("Sign", v, c)

    v, c = Mesh(), Mesh()  # camp fire with a kettle
    for i, a, p in kit.around(9, 0.95):
        v.ball((p[0], p[1], 0.05), 0.24, rock, n=7, scale=(1, 1, 0.8))
    for i, a, p in kit.around(5, 0.45):
        v.tube([(p[0] * 1.4, p[1] * 1.4, 0.08), (-p[0] * 0.2, -p[1] * 0.2, 0.55)], 0.1, bark, n=6)
    for i, a, p in kit.around(4, 0.2):
        v.lathe([(0.24, 0.12), (0.3, 0.45), (0.04, 1.2 + 0.2 * (i % 2))], flame, n=6, matrix=T((p[0], p[1], 0)))
    for i, a, p in kit.around(3, 1.1, 0.5):
        v.tube([(p[0], p[1], 0), (0, 0, 2.3)], 0.06, bark, n=5)
    v.tube([(0, 0, 2.3), (0, 0, 1.75)], 0.025, iron, n=4)
    v.lathe([(0.18, 1.2), (0.36, 1.35), (0.36, 1.6), (0.28, 1.72), (0.34, 1.78)], dark, n=10)
    c.lathe([(1.15, -0.2), (1.1, 0.5), (0.3, 2.2)], rock, n=8)
    static("Campfire", v, c)


# ---------------------------------------------------------------- the arena

def rot(x, y, turns):
    for _ in range(turns % 4):
        x, y = -y, x
    return x, y


def layout():
    a = k.arena(deep=DEEP)

    def put(name, *args, **kw):
        a.put("FerryCrossing_" + name, *args, **kw)
    put("Sea", 0, 0, solid=False)
    for name in ("Kraken", "InnIsle", "SkullBeach", "FortIsle", "Quay"):
        put(name, 0, 0)
    put("Ship", *SHIP)
    # short ways. NE and SW: ferries, SE: barrels, NW: the anchor
    corner = {"ne": (AXIS, AXIS, 135), "nw": (-AXIS, AXIS, 45), "sw": (-AXIS, -AXIS, 135), "se": (AXIS, -AXIS, 45)}
    for name, (x, y, t) in corner.items():
        c, s = cos(radians(t)), sin(radians(t))
        for way in (-1, 1):
            put("Pier", x + way * (END + 0.02) * c, y + way * (END + 0.02) * s, DECK, turn=t if way < 0 else t + 180)
            if name == "se":
                e = END - 4.4
                put("BarrelPier", x + way * e * c, y + way * e * s, DECK, turn=t if way < 0 else t + 180)
                put("BarrelCradle", x + way * e * c, y + way * e * s, DECK, turn=t if way > 0 else t + 180)
    put("AnchorBridge", -AXIS, AXIS, DECK, turn=45)
    foot = (-39.6, 38.4)
    put("Crane", *foot, turn=degrees(atan2(AXIS - foot[1], -AXIS - foot[0])))
    # the long way round
    for s in (-1, 1):
        put("Bridge", 43 * s, -27.75, DECK, turn=-90 * s)
        put("LongBridge", 43 * s, 28.4, DECK, turn=-90 * s)
        put("Bridge", 28.0 * s, -45, DECK, turn=180)
        put("SlopeBridge" if s > 0 else "SlopeBridgeWest", 27.6 * s, 47, DECK if s > 0 else DECK + TERRACE)
        put("Lookout", 45 * s, -45, turn=40 + 90 * s)
        put("Lookout", 45 * s, 47, turn=-60 * s)
    for i, (x, y, t) in enumerate(((-47.5, 15.0, 130), (-33.0, -15.6, -60), (-24.2, 10.4, 20), (12.6, 40.6, 60), (-12.8, 41.0, 170), (45.6, 12.8, 40), (24.4, -15.0, -140), (49.8, 49.2, 60), (-50.0, -48.0, 200), (50.0, -47.8, -70))):
        put("Palm" + ("Tall", "Short")[i % 2], x, y, -0.05, turn=t)
    for x, y, t in ((-14.2, 57.0, 110), (13.4, 57.4, 30)):
        put("PalmTall", x, y, TERRACE - 0.05, turn=t)
    lamps = [(-22.6, 6.0, 0, 180), (-22.6, -6.0, 0, 180), (22.4, 6.0, 0, 0), (22.4, -6.0, 0, 0), (5.4, 21.6, 0, 180), (-5.4, 21.6, 0, 0), (-16.4, 44.6, 2, -30), (16.4, 44.6, 2, 210),
             (-17.3, -48.6, 0, 60), (17.3, -48.6, 0, 120), (6.4, -48.7, 0, 90), (-6.4, -48.7, 0, 90)]
    for x, y, z, t in lamps:
        put("Lamp", x, y, z, turn=t)
    for x, y, z, t in ((-47.0, 9.4, 0, 90), (46.4, -12.0, 0, 200), (13.0, -47.6, 0, 0), (-13.6, -47.6, 0, 0), (-49.4, 50.2, 0, 160), (12.6, 45.6, TERRACE, 0)):
        put("Cargo", x, y, z, turn=t)
    for x, y, z, t in ((0, 54.6, TERRACE, 0), (-49.6, -42.6, 0, 70), (47.4, 11.0, 0, -70)):
        put("Treasure", x, y, z, turn=t)
    put("Wreck", 49.6, 43.6, 0, turn=60)
    put("Wreck", -14.2, 28.0, 0, turn=100)
    put("Campfire", -46.6, -49.6, 0)
    put("Campfire", 12.8, 33.0 - 6.4, 0)
    for x, y, t in ((-32.0, -14.6, 200), (39.0, 15.0, -20), (11.7, -31.2, 100)):
        put("Sign", x, y, 0, turn=t)
    for x, y, t in ((66, -20, 0), (-68, 26, 130), (32, 71, 60), (-43, -69, 200), (66, 58, 280), (-63, -56, 90), (14, 11, 20), (-12, -16, 250)):
        put("SeaRock", x, y, turn=t, solid=False)
    put("Rowboat", 5.0, -29.5, SEA - 0.2, turn=15, solid=False)
    put("Rowboat", -24, -17, SEA - 0.2, turn=-40, solid=False)

    for x, y, z in ((-27.5, 6.6, 0), (-41.5, -2.0, 0), (6.8, 27.5, 0), (0, 49.0, TERRACE), (28.0, 0, 0), (42.0, 7.5, 0), (5.2, -42.0, 0), (-13.4, -38.6, 0),
                    (-45, 47, 0.05), (45, 47, 0.05), (45, -45, 0.05), (-45, -45, 0.05)):
        a.goal(x, y, z)
    for x, y, z, t in ((-42.5, 7.5, 0, 0), (-42.5, -8.0, 0, 0), (-37.0, 12.0, 0, -45), (-37.0, -12.5, 0, 45), (-11.0, 48.5, TERRACE, -90), (6.0, 48.5, TERRACE, -90), (-6.0, 48.5, TERRACE, -90), (10.5, 36.6, 0, -120),
                       (41.0, 0, 0, 180), (36.0, 8.5, 0, 180), (36.0, -8.5, 0, 180), (30.0, 12.0, 0, 225), (9.0, -45.0, 0, 90), (-9.0, -45.0, 0, 90), (13.6, -37.6, 0, 90), (-6.0, -38.0, 0, 90)):
        a.spawn(x, y, t, z)

    warm, orange, pink, sea_light = (1.0, 0.74, 0.45), (1.0, 0.5, 0.2), (1.0, 0.42, 0.42), (0.2, 0.95, 0.9)
    for x, y, z, color, bright, radius in (
            (-36, 0, 12, warm, 11, 40), (0, 30, 12, warm, 11, 38), (36, 0, 12, warm, 11, 40), (0, -41, 12, warm, 11, 38),
            (-45, 45, 11, orange, 9, 36), (45, 45, 11, pink, 9, 36), (45, -45, 11, orange, 9, 36), (-45, -45, 11, pink, 9, 36),
            (0, 50, 10, orange, 9, 36), (AXIS, AXIS, 11, warm, 9, 35), (-AXIS, -AXIS, 11, warm, 9, 35), (AXIS, -AXIS, 11, orange, 9, 35), (-AXIS, AXIS, 11, pink, 9, 35),
            (14, -14, 6, sea_light, 10, 40), (-14, 14, 8, pink, 8, 36), (0, -44, 24, orange, 10, 42), (0, 0, -6.5, sea_light, 9, 45)):
        a.light(x, y, z, color, bright, radius)

    slam_beat = dict(wait=3.6, warn=1.4, out=1.5, hold=0.7, back=2.8)
    travel = 2 * END - FERRY[0] - 2 * SHUT
    half = travel / 2 / 2 ** 0.5
    parts = [
        dict(type="slide", model="sumo_cove_ferry", position=kit.world(AXIS + half, AXIS - half, DECK), heading=135, travel=travel, wait=2.6, move=5.6, phase=0, reach=6, deck=True),
        dict(type="slide", model="sumo_cove_ferry", position=kit.world(-AXIS + half, -AXIS - half, DECK), heading=135, travel=travel, wait=2.6, move=5.6, phase=5, reach=6, deck=True),
        dict(type="snap", model="sumo_cove_tentacle", position=kit.world(0, HINGE, REST), heading=0, **{"from": 52, "to": 0}, windup=7, phase=0, warnSound="growl", hitSound="bite", reach=15,
             crush={"from": kit.world(-1.1, 21, -0.5), "to": kit.world(1.1, 32.4, 2.2)}, **slam_beat),
        dict(type="snap", model="sumo_cove_tentacle", position=kit.world(-HINGE, 0, REST), heading=90, **{"from": 52, "to": 0}, windup=7, phase=5, warnSound="growl", hitSound="bite", reach=15,
             crush={"from": kit.world(-32.4, -1.1, -0.5), "to": kit.world(-21, 1.1, 2.2)}, **slam_beat),
        dict(type="roll", model="sumo_cove_barrels", position=kit.world(AXIS, -AXIS, DECK + LOG_Z), heading=45, startAngle=0, speedStart=0.25, speedEnd=0.4, speedUpTime=120, reach=8),
        dict(type="punch", model="sumo_cove_ram", position=kit.world(0, SHIP[1] + 5.95, DECK + 1.85), heading=90, travel=9.6, windup=0.5, wait=2.6, warn=1.2, out=1.45, hold=0.4, back=3.0, phase=2.5,
             warnSound="creak", hitSound="punch", reach=3),
        dict(type="swing", model="sumo_cove_anchor", position=kit.world(-AXIS, AXIS, HOOK), heading=45, angle=48, period=7.2, phase=0, reach=14),
    ]
    for i, (x, y, t) in enumerate(((60, 15, 215), (33, -62, 120), (-60, -26, 30), (-24, 60, -60))):  # more arms around the arena, swaying
        parts.append(kit.decor("FerryCrossing_Arm", type="swing", position=kit.world(x, y, 0), heading=t, angle=7, period=5.5 + i * 0.7, phase=i * 1.3))
    k.save(a, parts, safezone=45, environment={"theme": "sunset"})


def main():
    ferry()
    slam()
    log()
    ram()
    anchor()
    sea()
    kraken()
    west()
    north()
    east()
    quay()
    islet()
    bridge()
    bridge("SlopeBridge", TERRACE)
    bridge("SlopeBridgeWest", -TERRACE)
    bridge("LongBridge", longer=1.8)
    pier("Pier", 6.6, False)
    pier("BarrelPier", 4.38, True)
    static("BarrelCradle", *kit.cradle(LOG[0] - 0.03, GAP, plank, trim))
    anchor_bridge()
    crane(hypot(-AXIS + 39.6, AXIS - 38.4))
    ship()
    dressing()
    layout()


main()
