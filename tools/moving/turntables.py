"""Makes the arena Turntables: a dinner table laid for giants, cars the size of a pepper mill.

Run from the repo root: blender -b --factory-startup --python tools/moving/turntables.py
Seen from above, +y is up. All floors are at 0, only the top of the cake is higher. Below is the tablecloth: who lands there is out.

      CAKE ==== PLATTER ===           ====   ramps, bridges
       ||      (the fish)  \\          SUSAN  the lazy Susan turns counterclockwise and touches platter, waffle, marble and board
       ||         |      PIZZA        PIZZA  turns clockwise, the only way along that corner
     WAFFLE --- SUSAN ----  |         PIN    a rolling pin to balance over
       ||         |     MARBLE        C      a cleaver chops across the board, with a crush box below its edge
       ||       BOARD     ||          F      a fork stabs over the bridge, towards the open side
      TOAST PIN  C    == PANCAKES
                          F on the bridge between marble and pancakes
"""
import random
import re
import sys
from math import acos, atan2, cos, degrees, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks as L  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402

k = kit.Kit("Turntables")
CLOTH, DEEP = -9.0, 7.0  # m, the table. A car is out at -DEEP
GAP = 0.06  # m one sees between a turning floor and the platforms around it. There is none to fall into: see flush()
SUSAN = 12.8  # m, radius
PIZZA, PIZZA_R = (32.0, 26.5), 10.28
GRIP = dict(ground="asphalt_wet", friction=0.6)  # of what turns, with more it snags tyres
WAFFLE, WAFFLE_R = (-25.8, 0.0), 14.5
MARBLE, MARBLE_R = (30.0, 0.0), 18.5
PLATTER, PLATTER_AXES = (0.0, 26.0), (23.5, 14.5)
CAKE, CAKE_R, CAKE_TOP = (-41.5, 34.5), 9.0, 2.4
PANCAKE, PANCAKE_R = (40.5, -33.0), 9.5
TOAST = (-42.9, -32.0)
PIN_ENDS = {"CradleBoard": -20.0, "CradleToast": TOAST[0] + 7.6}  # x where the floors begin that the rolling pin lies between
PIN, PIN_R, PIN_LONG = (-27.55, -31.0), 3.2, 14.4
PIN_UP = kit.drum_rise(PIN_R)  # m its top is above the floors
HINGE = (0.0, -41.4, 4.0)  # of the cleaver
CHOP = (3.4, 14.4)  # m from the hinge: where its blade begins and ends
FORK = (44.6, -19.6)  # the points of the fork at rest, they stab towards -x
FORK_OUT = 8.4

# ---------------------------------------------------------------- textures and materials


def small(picture, by=2):
    n = 512 // by
    return picture.reshape(n, by, n, by, *picture.shape[2:]).mean((1, 3))


def grain(count, shades, seed=5):
    """Strips of wood glued together along x: each row a mix of the shades"""
    dice = np.random.default_rng(seed)
    row = np.floor(L.Y * count).astype(int) % count
    shift = dice.random(count)[row]
    piece = (np.floor((L.X + shift) * 2).astype(int) % 2) + row * 2
    fine = L.noise(4, 128) * 0.55 + L.noise(8, 256) * 0.45
    rgb = np.asarray(shades, float)[dice.integers(0, len(shades), count * 2)][piece] * (0.72 + 0.5 * fine)[..., None]
    seam = L.groove(L.Y, count, 0.03) * L.groove(L.X + shift, 2, 0.008)
    return rgb * (0.55 + 0.45 * seam)[..., None], seam * 0.6 + fine * 0.3


rgb, height = grain(8, ((0.80, 0.55, 0.32), (0.66, 0.40, 0.21), (0.87, 0.66, 0.43), (0.50, 0.28, 0.15)))
BLOCK, BLOCK_NM = k.texture("block", rgb), k.normal("block", small(height), 1.5)
rgb, _ = grain(3, ((0.86, 0.80, 0.72), (0.80, 0.73, 0.64), (0.92, 0.87, 0.80)), 9)
WOOD = k.texture("wood", small(rgb))

pore = np.clip(L.noise(40) * 0.5 + L.noise(90) * 0.5, 0, 1)
holes = np.clip((pore - 0.62) * 7, 0, 1)
small_holes = np.clip((pore - 0.55) * 3.5, 0, 1)
crumb = L.tint(0.86 + 0.16 * L.cloud(4) - 0.13 * small_holes, (1.0, 0.95, 0.88))
crumb = L.mix(crumb, (0.86, 0.70, 0.50), np.clip(L.cloud(3) * 3 - 1.4, 0, 1) * 0.6)
CRUMB, CRUMB_NM = k.texture("crumb", small(crumb)), k.normal("crumb", small(1 - holes + 0.4 * L.cloud(8), 4), 0.8)

weave = 0.93 + 0.07 * np.sin(2 * pi * 64 * L.X) * np.sin(2 * pi * 64 * L.Y)
check = (L.X < 0.5) * 0.5 + (L.Y < 0.5) * 0.5
cloth = L.mix(L.tint(weave, (0.96, 0.92, 0.84)), (0.74, 0.07, 0.07), check * 0.94) * weave[..., None]
CLOTH_TEX = k.texture("cloth", small(cloth))

vein = np.full((L.S, L.S), 1.0)
for cells, wide in ((3, 0.045), (5, 0.03), (9, 0.022)):
    bend = L.noise(cells) * 0.6 + L.noise(cells * 3) * 0.28 + L.noise(cells * 8) * 0.12
    vein = np.minimum(vein, np.clip(np.abs(bend - 0.5) / wide, 0, 1) + (1 - np.clip(L.noise(4) * 2.2 - 0.4, 0, 1)) * 0.8)
stone = L.tint(0.6 + 0.75 * L.cloud(3), (0.09, 0.34, 0.27))
MARBLE_TEX = k.texture("marble", small(L.mix(stone, (0.80, 0.88, 0.76), (1 - np.clip(vein, 0, 1)) * 0.85)))

# the ornament along the edges of the porcelain: a wave with leaves and dots between two lines
u, y = L.X, 1 - L.Y
blue = np.zeros_like(u)
blue = np.maximum(blue, (np.abs(y - 0.08) < 0.035) * 1.0)
blue = np.maximum(blue, (np.abs(y - 0.92) < 0.055) * 1.0)
stem = 0.5 + 0.2 * np.sin(2 * pi * u)
blue = np.maximum(blue, (np.abs(y - stem) < 0.022) * 0.9)
for cx, cy, turn in ((0.25, 0.42, 0.9), (0.38, 0.72, -0.5), (0.12, 0.74, 0.5), (0.75, 0.58, -0.9), (0.62, 0.28, 0.5), (0.88, 0.27, -0.5)):
    dx, dy = (u - cx + 0.5) % 1 - 0.5, (y - cy) * 0.8
    a, b = dx * cos(turn) + dy * sin(turn), -dx * sin(turn) + dy * cos(turn)
    blue = np.maximum(blue, ((a / 0.115) ** 2 + (b / 0.045) ** 2 < 1) * (0.75 + 0.25 * (np.abs(b) > 0.012)))
for cx, cy in ((0.0, 0.25), (0.5, 0.75), (0.5, 0.17), (0.0, 0.83)):
    d = np.hypot((u - cx + 0.5) % 1 - 0.5, (y - cy) * 0.8)
    blue = np.maximum(blue, (d < 0.05) * 1.0 - (d < 0.02) * 0.9)
ORNAMENT = k.texture("ornament", small(L.mix(L.tint(0.97 + 0.03 * L.cloud(3), (0.96, 0.96, 0.93)), (0.05, 0.16, 0.55), np.clip(blue, 0, 1))))

# the pizza, seen from above: baked cheese, sauce along the crust, and where it was cut in eight
px, py = L.X * 2 - 1, 1 - L.Y * 2
far, angle = np.hypot(px, py), np.arctan2(py, px)
melt = L.cloud(5) * 0.55 + L.noise(22) * 0.45
pie = L.mix(L.tint(0.88 + 0.2 * L.cloud(6), (0.98, 0.74, 0.27)), (1.0, 0.90, 0.62), np.clip(melt * 5 - 2.6, 0, 1))
pie = L.mix(pie, (0.80, 0.19, 0.05), np.clip((0.43 - melt) * 9, 0, 1) * 0.85)
pie = L.mix(pie, (0.55, 0.25, 0.07), np.clip((L.noise(30) - 0.74) * 8, 0, 1) * 0.75)
pie = L.mix(pie, (0.76, 0.14, 0.03), np.clip((far + 0.05 * L.noise(14) - 0.90) * 22, 0, 1))
cut = np.abs(np.sin(angle * 4)) / 4 * far
pie = L.mix(pie, (0.45, 0.13, 0.03), np.clip(1.4 - cut / 0.007, 0, 1) * 0.85)
PIE = k.texture("pie", pie)

mat = k.material
block = mat("block", texture=BLOCK, normal=BLOCK_NM, rough=0.55)
wood = mat("wood", (0.95, 0.62, 0.34), texture=WOOD, rough=0.5)
wood_light = mat("wood_light", (1.0, 0.70, 0.38), texture=WOOD, rough=0.55)
wood_dark = mat("wood_dark", (0.36, 0.15, 0.07), texture=WOOD, rough=0.45)
wood_red = mat("wood_red", (0.75, 0.08, 0.05), texture=WOOD, rough=0.4)
groove = mat("groove", (0.20, 0.085, 0.035), texture=WOOD, rough=0.7)
cloth = mat("cloth", texture=CLOTH_TEX, rough=0.95)
hem = mat("hem", (0.95, 0.9, 0.8), rough=0.95)
linen = mat("linen", (0.10, 0.22, 0.42), normal=CRUMB_NM, rough=0.95)
marble = mat("marble", texture=MARBLE_TEX, rough=0.18)
brass = mat("brass", (0.95, 0.62, 0.20), rough=0.25, metal=0.75, glow=(0.09, 0.05, 0.01))
copper = mat("copper", (0.90, 0.36, 0.18), rough=0.25, metal=0.7, glow=(0.06, 0.015, 0.0))
silver = mat("silver", (0.80, 0.84, 0.90), rough=0.2, metal=0.6, glow=(0.05, 0.055, 0.065))
shine = mat("shine", (0.96, 0.98, 1.0), rough=0.1, metal=0.4, glow=(0.14, 0.15, 0.17))
china = mat("china", (0.93, 0.92, 0.88), rough=0.12)
ornament = mat("ornament", texture=ORNAMENT, rough=0.12)
blue = mat("blue", (0.02, 0.07, 0.36), rough=0.15)
blue_light = mat("blue_light", (0.16, 0.34, 0.72), rough=0.15)
pie = mat("pie", texture=PIE, normal=CRUMB_NM, rough=0.5)
crust = mat("crust", (0.86, 0.47, 0.16), texture=CRUMB, normal=CRUMB_NM, rough=0.8)
bread = mat("bread", (1.0, 0.76, 0.42), texture=CRUMB, normal=CRUMB_NM, rough=0.95)
batter = mat("batter", (0.98, 0.58, 0.20), texture=CRUMB, normal=CRUMB_NM, rough=0.8)
batter_dark = mat("batter_dark", (0.70, 0.31, 0.08), texture=CRUMB, normal=CRUMB_NM, rough=0.8)
sponge = mat("sponge", (1.0, 0.80, 0.46), texture=CRUMB, normal=CRUMB_NM, rough=0.95)
wafer = mat("wafer", (1.0, 0.66, 0.34), texture=CRUMB, rough=0.8)
icing = mat("icing", (0.98, 0.42, 0.55), rough=0.35)
icing_light = mat("icing_light", (1.0, 0.70, 0.76), rough=0.4)
cream = mat("cream", (1.0, 0.92, 0.78), rough=0.5, glow=(0.05, 0.045, 0.035))
chocolate = mat("chocolate", (0.13, 0.042, 0.018), rough=0.25)
syrup = mat("syrup", (0.40, 0.095, 0.006), rough=0.04, glow=(0.05, 0.01, 0.0))
butter = mat("butter", (1.0, 0.82, 0.26), rough=0.35, glow=(0.05, 0.035, 0.0))
cheese = mat("cheese", (1.0, 0.62, 0.10), rough=0.45, glow=(0.05, 0.025, 0.0))
cheese_dark = mat("cheese_dark", (0.74, 0.34, 0.03), rough=0.5)
rind = mat("rind", (0.95, 0.90, 0.80), normal=CRUMB_NM, rough=0.9)
red = mat("red", (0.78, 0.025, 0.02), rough=0.2, glow=(0.05, 0.0, 0.0))
jam = mat("jam", (0.60, 0.01, 0.035), rough=0.08, glow=(0.07, 0.0, 0.005))
salami = mat("salami", (0.62, 0.07, 0.03), rough=0.4)
orange = mat("orange", (1.0, 0.30, 0.02), rough=0.45, glow=(0.05, 0.01, 0.0))
orange_light = mat("orange_light", (1.0, 0.50, 0.10), rough=0.45)
lemon = mat("lemon", (1.0, 0.80, 0.05), rough=0.4)
green = mat("green", (0.10, 0.36, 0.04), rough=0.45)
green_light = mat("green_light", (0.50, 0.72, 0.22), rough=0.45)
grape = mat("grape", (0.20, 0.03, 0.26), rough=0.15, glow=(0.02, 0.0, 0.03))
black = mat("black", (0.018, 0.016, 0.02), rough=0.3)
white = mat("white", (0.96, 0.94, 0.88), rough=0.45, glow=(0.05, 0.05, 0.045))
eggshell = mat("eggshell", (0.98, 0.72, 0.52), rough=0.6)
wax = mat("wax", (1.0, 0.88, 0.68), rough=0.5, glow=(0.32, 0.17, 0.06))
flame = mat("flame", (1.0, 0.55, 0.10), glow=(1.0, 0.50, 0.08))
flame_core = mat("flame_core", (1.0, 0.9, 0.5), glow=(1.0, 0.88, 0.5))
mint = mat("mint", (0.36, 0.80, 0.62), rough=0.4)
teal = mat("teal", (0.02, 0.30, 0.33), rough=0.2)
glass = mat("glass", (0.75, 0.92, 1.0), rough=0.05, opacity=0.22)
wine = mat("wine", (0.16, 0.0, 0.015), rough=0.05, glow=(0.05, 0.0, 0.004), opacity=0.92)
steam = mat("steam", (1, 1, 1), rough=1.0, glow=(0.45, 0.45, 0.48), opacity=0.16)

# ---------------------------------------------------------------- shapes


def plain(mesh):
    """Makes the file smaller: without a texture nobody needs a place in it"""
    for f in mesh.bm.faces:
        stage = k.materials[mesh.materials[f.material_index]]["Stages"][0]
        if "baseColorMap" not in stage and "normalMap" not in stage:
            for loop in f.loops:
                loop[mesh.uv].uv = (0, 0)
    for p in mesh.bm.verts:  # a centimeter is precise enough
        p.co = [round(q, 2) for q in p.co]


def tight(file):
    """No spaces and line ends between the tags"""
    file.write_text(re.sub(r">\s+<", "><", file.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")


def static(name, v, c=None):
    plain(v)
    k.static("Turntables_" + name, v, c, sharp=47, sink=-0.012 if name.startswith(("Ramp", "Knife")) else 0.0)  # these lie on the dishes
    tight(kit.meshes.OUT / f"Turntables_{name}.dae")


def prop(model, title, v, c, **kw):
    plain(v)
    k.prop(model, title, v, c, sharp=47, **kw)
    tight(kit.VEHICLES / model / (model + ".dae"))


def spot(m, outline, mat, z=0.0, high=0.03, matrix=None, uv=4.0):
    """Something flat that lies on a floor, not in the collision"""
    m.loft([[(*p, z - 0.03) for p in outline], [(*p, z + high * 0.5) for p in outline], [(*p, z + high) for p in L.inset(outline, min(high, 0.04))]], mat, matrix=matrix, uv=uv)


def blob(x, y, a, b, seed, n=26, rough=0.14, turn=0.0):
    """Outline of a spill"""
    dice = random.Random(seed)
    waves = [(dice.uniform(0, 2 * pi), dice.uniform(0.4, 1) * rough) for _ in range(4)]
    out = []
    for i in range(n):
        t = 2 * pi * i / n
        r = 1 + sum(h * sin((j + 2) * t + p) for j, (p, h) in enumerate(waves)) / 1.6
        out.append((x + a * r * cos(t) * cos(turn) - b * r * sin(t) * sin(turn), y + a * r * cos(t) * sin(turn) + b * r * sin(t) * cos(turn)))
    return out


def fillet(corners, radius, step=15.0):
    """A polygon (counterclockwise) with round corners. radius: one, or one per corner"""
    out, n = [], len(corners)
    for i, p in enumerate(corners):
        r = radius if isinstance(radius, (int, float)) else radius[i]
        a, b, c = Vector(corners[i - 1]), Vector(p), Vector(corners[(i + 1) % n])
        u, w = (a - b).normalized(), (c - b).normalized()
        half = acos(max(-1, min(1, u.dot(w)))) / 2
        cut = r / max(0.05, np.tan(half))
        if r <= 0 or half > 1.55:
            out.append(tuple(b))
            continue
        middle = b + (u + w).normalized() * (r / sin(half))
        s, e = b + u * cut - middle, b + w * cut - middle
        a0, sweep = atan2(s.y, s.x), (atan2(e.y, e.x) - atan2(s.y, s.x) + pi) % (2 * pi) - pi
        count = max(1, round(abs(degrees(sweep)) / step))
        out += [(middle.x + r * cos(a0 + sweep * j / count), middle.y + r * sin(a0 + sweep * j / count)) for j in range(count + 1)]
    return out


def bite(outline, x, y, r, step=7.0):
    """The outline (counterclockwise) without what lies in a circle that cuts one piece out of its edge"""
    fine = []
    for p, q in zip(outline, outline[1:] + outline[:1]):
        count = max(1, round(hypot(q[0] - p[0], q[1] - p[1]) / 0.25))
        fine += [(p[0] + (q[0] - p[0]) * i / count, p[1] + (q[1] - p[1]) * i / count, i == 0) for i in range(count)]
    n = len(fine)
    inside = [hypot(p[0] - x, p[1] - y) < r for p in fine]
    first = next(i for i in range(n) if inside[i] and not inside[i - 1])
    last = next(i for i in range(first, first + n) if not inside[(i + 1) % n])

    def crossing(p, q):  # p outside, q inside
        for _ in range(30):
            h = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            p, q = (p, h) if hypot(h[0] - x, h[1] - y) < r else (h, q)
        return p
    a, b = crossing(fine[first - 1], fine[first]), crossing(fine[(last + 1) % n], fine[last % n])
    a0, a1 = atan2(a[1] - y, a[0] - x), atan2(b[1] - y, b[0] - x)
    sweep = (a0 - a1) % (2 * pi)
    count = max(2, round(degrees(sweep) / step))
    arc = [(x + r * cos(a0 - sweep * i / count), y + r * sin(a0 - sweep * i / count)) for i in range(count + 1)]
    rest = [fine[(last + 1 + i) % n] for i in range(n - (last - first + 1))]
    rest = [p[:2] for p in rest if p[2]]  # only the corners there were
    rest = [p for p in rest if hypot(p[0] - a[0], p[1] - a[1]) > 0.3 and hypot(p[0] - b[0], p[1] - b[1]) > 0.3]
    return arc + rest


def inward(outline, d):
    """L.inset that doesn't cross itself where a bite makes a corner: points that get too close to the edge move in between good ones"""
    out, n = [Vector(p) for p in L.inset(outline, d)], len(outline)
    edges = [(Vector(p), Vector(q)) for p, q in zip(outline, outline[1:] + outline[:1])]

    def room(p):
        best = 1e9
        for a, b in edges:
            t = max(0, min(1, (p - a).dot(b - a) / max(1e-9, (b - a).length_squared)))
            best = min(best, (p - a - (b - a) * t).length)
        return best
    good = [room(p) > d * 0.97 for p in out]
    for i in range(n):
        if not good[i] and any(good):
            back = next(j for j in range(1, n) if good[i - j])
            on = next(j for j in range(1, n) if good[(i + j) % n])
            out[i] = out[i - back].lerp(out[(i + on) % n], back / (back + on))
    return [tuple(p) for p in out]


def slab(m, outline, layers, floor, uv=4.0, uvs=None):
    """A platform: rings of the outline moved d m inwards at height z, from the bottom up, and a floor on the last.
    layers: (d, z, material of the band below it, or (material, m per picture) for a picture that runs along the edge)"""
    n = len(outline)
    rings = [[(*p, z) for p in (inward(outline, d) if d > 0.2 else L.inset(outline, d) if d else outline)] for d, z, _ in layers]
    verts = [p for ring in rings for p in ring]
    along = [0.0]
    for p, q in zip(outline, outline[1:] + outline[:1]):
        along.append(along[-1] + hypot(q[0] - p[0], q[1] - p[1]))
    low = layers[1][2]
    low = low[0] if isinstance(low, tuple) else low
    faces, mats, given = [tuple(range(n))[::-1]], [low], [[(p[0] / uv, p[1] / uv) for p in rings[0]][::-1]]
    for r in range(1, len(rings)):
        what = layers[r][2]
        wrap = isinstance(what, tuple)
        scale = max(1, round(along[-1] / what[1])) / along[-1] if wrap else 1 / uv
        high = hypot(layers[r][0] - layers[r - 1][0], layers[r][1] - layers[r - 1][1]) / uv
        for i in range(n):
            j = (i + 1) % n
            faces.append(((r - 1) * n + i, (r - 1) * n + j, r * n + j, r * n + i))
            mats.append(what[0] if wrap else what)
            u0, u1 = along[i] * scale, along[i + 1] * scale
            given.append([(u0, 0), (u1, 0), (u1, 1), (u0, 1)] if wrap else [(u0, 0), (u1, 0), (u1, high), (u0, high)])
    top = tuple(range((len(rings) - 1) * n, len(rings) * n))
    faces.append(top)
    mats.append(floor)
    given.append([uvs(*verts[i][:2]) if uvs else (verts[i][0] / uv, verts[i][1] / uv) for i in top])
    m.add(verts, faces, mats, uvs=given)


def web(m, rings, mat, bottom=True):
    """Collision of a turning floor: rings of (radius, z, number of corners) from the middle of the top outwards and down below"""
    verts, faces, starts = [], [], []
    for r, z, n in rings:
        starts.append(len(verts))
        verts += [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for i in range(n)]
    for (r0, _, n0), (r1, _, n1), s0, s1 in zip(rings, rings[1:], starts, starts[1:]):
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
    m.add(verts, faces, mat)


def flush(radius, n):
    """The outer rings for web of a floor that turns inside a round cut-out: its solid rim goes on under the edge of the platforms, so no
    wheel drops in between. Moving parts don't collide with fixed things. It comes up 1.5 cm where they end, that is no lip either way"""
    return [(radius + GAP + 0.07, 0.015, n), (radius + GAP + 0.16, -0.05, n)]


def tub(m, x, y, profile, mat, n=8, **kw):
    m.lathe(profile, mat, n=n, matrix=T((x, y, 0)), **kw)


def drips(m, points, mat, z, seed, low=0.5, high=1.6, r=0.3, every=1):
    """Icing or syrup that runs down a side: points (x, y) along the edge"""
    dice = random.Random(seed)
    for x, y in points[::every]:
        long, w = dice.uniform(low, high), r * dice.uniform(0.75, 1.3)
        m.lathe([(0.3 * w, z - long - w), (w * 0.8, z - long - w * 0.6), (w * 0.9, z - long + w * 0.3), (w * 0.8, z), (w * 0.5, z + 0.05)], mat, n=8, matrix=T((x, y, 0)))


def circle(r, n=48, x=0.0, y=0.0, start=0.0):
    return L.circle(r, n, x, y, start)


# ---------------------------------------------------------------- where the edges are


def ellipse(a, b, x, y, n=64):
    return [(x + a * cos(2 * pi * i / n), y + b * sin(2 * pi * i / n)) for i in range(n)]


SUSAN_EDGE, PIZZA_EDGE = (0, 0, SUSAN + GAP), (*PIZZA, PIZZA_R + GAP)
BOARD_LINE = fillet([(-20, -39), (20, -39), (20, -36.6), (33.2, -36.6), (33.2, -28.4), (20, -28.4), (20, -21.5), (10.5, -11.4), (-10.5, -11.4), (-20, -21.5)],
                    [3, 3, 1.2, 0.5, 0.5, 1.2, 3, 2.5, 2.5, 3])
BOARD = bite(bite(BOARD_LINE, *SUSAN_EDGE), PANCAKE[0], PANCAKE[1], PANCAKE_R + 0.04)
WAFFLE_LINE = bite(circle(WAFFLE_R, 60, *WAFFLE), *SUSAN_EDGE)
MARBLE_LINE = bite(bite(circle(MARBLE_R, 72, *MARBLE), *SUSAN_EDGE), *PIZZA_EDGE)
PLATTER_LINE = bite(bite(ellipse(*PLATTER_AXES, *PLATTER), *SUSAN_EDGE), *PIZZA_EDGE)
TOAST_LINE = fillet([(7.6, -7.2), (7.6, 7.2), (-2.6, 7.2), (-3.2, 8.3), (-7.6, 8.3), (-8.4, 5.0), (-8.4, -5.0), (-7.6, -8.3), (-3.2, -8.3), (-2.6, -7.2)][::1],
                    [1.0, 1.0, 0.4, 0.8, 2.6, 2.5, 2.5, 2.6, 0.8, 0.4])


def edge_towards(outline, start, end):
    """Where the line from start (outside) to end crosses the outline first"""
    for i in range(2000):
        t = i / 2000
        x, y = start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t
        inside = False
        for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                inside = not inside
        if inside:
            return x, y


def way_up(outline, target):
    """A ramp from a platform to the cake: where it starts, its direction in degrees and its length"""
    x, y = edge_towards(outline, CAKE, target)
    turn = atan2(CAKE[1] - y, CAKE[0] - x)
    return x, y, degrees(turn), hypot(CAKE[0] - x, CAKE[1] - y) - CAKE_R


RAMPS = [("RampWaffle", *way_up(WAFFLE_LINE, WAFFLE)), ("RampPlatter", *way_up(PLATTER_LINE, (-8, 24.6)))]
KNIFE = ((-41.2, -29.6), (-31.6, -6.4))  # from its handle on the toast to its point on the waffle

# ---------------------------------------------------------------- the moving parts


def olive(m, x, y, z, r=0.5, mat=green):
    m.ball((x, y, z), r, mat, n=10, scale=(1, 1, 0.85))
    m.ball((x, y, z + r * 0.7), r * 0.36, red, n=6)


def bowl(m, x, y, r, high, out, filling, z=0.0, n=22, foot=0.55, band=None, wall=0.14):
    """A round bowl with something in it up to 0.3 m below its rim"""
    at = T((x, y, z))
    mats = [out, out, out, band or out, out, out, out, filling]
    m.lathe([(r * foot, -0.02), (r * foot, high * 0.1), (r * 0.72, high * 0.3), (r * 0.93, high * 0.62), (r, high * 0.86), (r + 0.05, high), (r - wall, high), (r - wall - 0.08, high * 0.8), (0.05, high * 0.84)],
            mats + [out, filling], n=n, matrix=at)


def susan():
    """The lazy Susan: a wooden disc with a tureen in the middle and three dishes that come around"""
    v, c = Mesh(), Mesh()
    n = 56
    wide = [(11.9, -1.25), (SUSAN - 0.15, -1.0), (SUSAN, -0.85), (SUSAN, -0.2), (SUSAN - 0.16, 0), (SUSAN - 0.75, 0)]
    v.lathe([(9, -1.25), *wide, (SUSAN - 0.8, -0.03), (SUSAN - 0.98, -0.03), (SUSAN - 1.02, 0)], [wood_dark, wood_dark, wood_dark, brass, wood_dark, wood_dark, groove, brass, groove, wood_dark, wood], n=n, uv=6)
    for i in range(12):  # inlaid rays, so one sees it turn
        a, b = 30 * i, 30 * i + 15
        spot(v, L.sector(4.0, 11.2, a, b, 5), wood_light if i % 2 else wood_dark, high=0.02, uv=6)
    L.annulus(v, 11.25, 11.42, -0.03, 0.03, brass, n=n)
    L.annulus(v, 3.62, 3.95, -0.03, 0.05, brass, n=48)
    for i in range(6):  # which way it turns
        a = radians(60 * i + 37)
        turn = T((9.75 * cos(a), 9.75 * sin(a), 0)) @ R(a + pi / 2, 4, "Z")
        spot(v, [(-1.2, -1.0), (0.1, -1.0), (1.2, 0), (0.1, 1.0), (-1.2, 1.0), (-0.1, 0)], cream, high=0.04, matrix=turn)
    # tureen with tomato soup, a ladle in it
    v.lathe([(1.9, 0), (2.0, 0.25), (1.5, 0.45), (2.2, 0.8), (2.85, 1.5), (3.0, 2.2), (2.95, 2.65), (3.12, 2.8), (2.85, 2.86), (2.72, 2.5), (0.05, 2.52)],
            [china, china, china, ornament, ornament, blue, brass, china, china, jam, china, jam], n=28)
    L.revolve(v, [(2.0, 0.9), (2.9, 1.55), (3.03, 2.2), (2.9, 2.2)], ornament, 28, polar=(10, 1.6))
    for s in (-1, 1):
        L_ = [(s * (2.9 + 0.75 * sin(pi * i / 8)), 0.75 * cos(pi * i / 8), 2.05 + 0.25 * sin(pi * i / 8)) for i in range(9)]
        v.tube(L_, 0.17, blue, n=8)
    v.tube([(0.6, 0.5, 2.3), (1.4, 1.2, 3.4), (2.4, 2.1, 4.6), (2.75, 2.4, 4.75), (2.95, 2.55, 4.5)], [0.1, 0.11, 0.13, 0.12, 0.09], silver, n=8)
    for x, y in ((-0.8, 0.6), (-1.2, -0.8), (0.4, -1.4)):
        v.ball((x, y, 2.52), 0.42, crust, n=8, scale=(1, 1, 0.5))
    v.loft([[(0.5 + p[0], -0.3 + p[1], z) for p in blob(0, 0, 0.7, 0.35, 4, 12)] for z in (2.5, 2.57)], cream)
    dishes = [(7.4, 20), (7.4, 140), (7.4, 260)]
    spots = [(r * cos(radians(a)), r * sin(radians(a))) for r, a in dishes]
    x, y = spots[0]
    bowl(v, x, y, 1.75, 1.35, teal, green, band=mint)
    for i, a, p in kit.around(7, 1.0):
        olive(v, x + p[0], y + p[1], 1.32, 0.46, green if i % 3 else black)
    olive(v, x, y, 1.5, 0.5)
    x, y = spots[1]
    bowl(v, x, y, 1.75, 1.35, red, orange, band=white)
    for i in range(5):  # crisps in a dip
        a = radians(72 * i + 10)
        v.prism([(-0.75, 0), (0.75, 0), (0, 1.3)], 0.09, cheese, matrix=T((x + cos(a) * 0.85, y + sin(a) * 0.85, 1.05)) @ R(a + pi / 2, 4, "Z") @ R(radians(-22), 4, "X"))
    x, y = spots[2]
    bowl(v, x, y, 1.75, 1.35, china, cream, band=blue)
    for i, a, p in kit.around(6, 1.05):
        v.ball((x + p[0], y + p[1], 1.3), 0.5, (red, lemon, orange)[i % 3], n=10)
        v.lathe([(0.2, 1.72), (0.03, 1.84)], green, n=5, matrix=T((x + p[0], y + p[1], 0)))
    v.ball((x, y, 1.5), 0.55, red, n=10)
    web(c, [(3.3, 0, 8), (6.4, 0, 13), (9.6, 0, 19), *flush(SUSAN, 30), (11.6, -1.25, 10)], wood)
    c.lathe([(2.1, -0.4), (3.1, 2.85)], wood, n=7)
    for x, y in spots:
        tub(c, x, y, [(1.2, -0.4), (1.8, 1.4)], wood, n=5)
    prop("sumo_dinner_susan", "Lazy Susan", v, c, **GRIP)


def pizza():
    v, c = Mesh(), Mesh()
    r = PIZZA_R
    v.lathe([(8.6, -1.5), (9.6, -1.5), (r - 0.05, -1.15), (r - 0.05, -0.5), (9.4, -0.45)], [rind, wood_dark, brass, rind, wood_dark, rind], n=44)
    # the crust: bumps with dark blisters, the cheese in between
    dice = random.Random(3)
    bump = [dice.uniform(-0.09, 0.09) for _ in range(44)]
    v.lathe([(9.1, -0.5), (r - 0.3, -0.36), (r - 0.04, -0.14), (r - 0.03, -0.01), (r - 0.4, 0.06), (r - 0.9, 0.08), (8.72, 0.0)], crust, n=44, uv=5,  # low, so its edge is no lip
            wave=lambda i, a, q, z: (q - (abs(bump[round(a / 2 / pi * 44) % 44]) * 0.6 if i in (1, 2, 3) else 0), z + (bump[round(a / 2 / pi * 44) % 44] * 0.3 if i in (4, 5) else 0)))
    v.lathe([(8.9, -0.3), (8.9, 0.03), (8.8, 0.045)], pie, n=44, disc=8.95)
    for i in range(8):  # what is on it, the same on every slice but turned about
        for q, a, what in ((6.9, 11, 0), (6.6, 33, 0), (4.2, 22, 0), (7.7, 22, 1), (5.6, 20, 2), (2.6, 24, 1), (5.3, 38, 2)):
            a = radians(45 * i + a + dice.uniform(-3, 3))
            q += dice.uniform(-0.3, 0.3)
            x, y = q * cos(a), q * sin(a)
            if what == 0:
                v.lathe([(0.82, 0.0), (0.82, 0.075), (0.74, 0.09)], salami, n=12, matrix=T((x, y, 0)))
            elif what == 1:
                L.annulus(v, 0.14, 0.34, 0.02, 0.12, black, n=7, matrix=T((x, y, 0)))
            else:
                leaf(v, x, y, 0.05, dice.uniform(0, 6), 0.95)
    web(c, [(3.0, 0.04, 8), (6.0, 0.04, 14), (8.9, 0.04, 20), *flush(r, 28), (9.5, -1.5, 10)], pie)
    prop("sumo_dinner_pizza", "Pizza on a turning stone", v, c, **GRIP)


def leaf(m, x, y, z, turn, long, mat=green):
    """A leaf of basil or mint, folded along the middle"""
    at = T((x, y, z)) @ R(turn, 4, "Z")
    half = [(0, 0), (long * 0.3, long * 0.27), (long * 0.65, long * 0.27), (long, 0)]
    for s, shade in ((1, mat), (-1, green_light if mat == green else mat)):
        top = [(p[0], s * p[1], 0.03 + 0.16 * p[1]) for p in half]
        m.loft([[(p[0], p[1], p[2] - 0.03) for p in top], top], shade, matrix=at)


def pin():
    """The rolling pin. Its painted spirals show how it turns"""
    v, c = Mesh(), Mesh()
    lie = R(radians(90), 4, "Y")
    n, half = 40, PIN_LONG / 2
    v.lathe([(0.9, -half), (2.7, -half), (PIN_R - 0.08, -half + 0.12), (PIN_R, -half + 0.4), (PIN_R, -half + 0.9)], [wood_dark, wood_dark, wood_red, wood_red, wood_dark, wood_red], n=n, matrix=lie)
    v.lathe([(PIN_R, half - 0.9), (PIN_R, half - 0.4), (PIN_R - 0.08, half - 0.12), (2.7, half), (0.9, half)], [wood_red, wood_red, wood_dark, wood_dark, wood_red, wood_dark], n=n, matrix=lie)
    steps = 12
    rings = [[(PIN_R * cos(2 * pi * (i / n + 0.35 * j / steps)), PIN_R * sin(2 * pi * (i / n + 0.35 * j / steps)), -half + 0.9 + (PIN_LONG - 1.8) * j / steps) for i in range(n)] for j in range(steps + 1)]
    v.loft(rings, [wood_light if i % 10 < 8 else (wood_red if i % 20 < 10 else groove) for i in range(n)], around=5, repeat=4, matrix=lie)
    for s in (-1, 1):
        v.lathe([(0.4, 0), (0.32, 0.35), (0.48, 1.1), (0.5, 1.7), (0.4, 2.5), (0.2, 2.75)], [brass, wood_red, wood_red, wood_red, wood_red, brass, wood_red], n=16, matrix=T((s * half, 0, 0)) @ R(radians(90 * s), 4, "Y"))
        c.lathe([(0.42, -0.2), (0.5, 2.6)], wood, n=6, matrix=T((s * half, 0, 0)) @ R(radians(90 * s), 4, "Y"))
    kit.drum(c, PIN_R, -half, half, wood, n=32, rings=5)
    prop("sumo_dinner_pin", "Rolling pin", v, c, rolls=True, **GRIP)
    for name, edge in PIN_ENDS.items():
        static(name, *kit.cradle(PIN_R, abs(edge - PIN[0]) - half, wood_light, wood_red, up=0.005))


def cleaver():
    """Hangs on the hinge at its origin, the blade reaches to +y with its edge down"""
    v, c = Mesh(), Mesh()
    y0, y1 = CHOP
    shape = [(y0, -2.9), (y0 + 0.5, -3.35), (y1 - 0.5, -3.35), (y1, -2.9), (y1 + 0.1, 0.9), (y1 - 0.7, 1.55), (y0 + 1.2, 1.35), (y0, 0.6)]

    def layer(x, d):
        return [(x, *p) for p in L.inset(shape, d)]
    v.loft([layer(-0.29, 0.14), layer(-0.23, 0), layer(0.23, 0), layer(0.29, 0.14)], silver)
    v.loft([[(-0.24, y, -3.2), (0.24, y, -3.2), (0.05, y, -3.8), (-0.05, y, -3.8)] for y in (y0 + 0.45, y1 - 0.45)], shine)
    for s in (-1, 1):  # hammered dents, a name and a hole
        at = R(radians(90 * s), 4, "Z")
        L.letters(v, "CHOP", 1.9, 0.06, red, matrix=T((s * 0.31, (y0 + y1) / 2 - 0.4, -0.95)) @ at)
        v.lathe([(0.55, 0), (0.55, 0.04)], black, n=16, matrix=T((s * 0.28, y1 - 1.1, 0.55)) @ R(radians(90 * s), 4, "Y"))
        L.revolve(v, [(0.55, 0), (0.72, 0), (0.7, 0.07), (0.57, 0.07)], brass, 16, matrix=T((s * 0.28, y1 - 1.1, 0.55)) @ R(radians(90 * s), 4, "Y"))
        for i in range(4):
            v.ball((s * 0.42, 0.55 + 0.75 * i, 0), 0.2, brass, n=8)
    L.rbox(v, (0, 1.5, 0), (0.86, 4.0, 1.25), wood_red, r=0.3)
    L.rbox(v, (0, 3.45, -0.05), (0.8, 0.5, 1.7), brass, r=0.15)
    v.tube([(-1.75, 0, 0), (1.75, 0, 0)], 0.3, brass, n=12)
    for s in (-1, 1):
        v.lathe([(0.5, 0), (0.5, 0.25), (0.3, 0.35)], brass, n=6, matrix=T((s * 1.72, 0, 0)) @ R(radians(90 * s), 4, "Y"))
    ring = lambda y: [(-0.09, y, -3.8), (0.09, y, -3.8), (0.27, y, -3.1), (0.27, y, -0.9), (0.27, y, 1.3), (-0.27, y, 1.3), (-0.27, y, -0.9), (-0.27, y, -3.1)]
    c.loft([ring(y0 + 0.2 + (y1 - y0 - 0.3) * i / 5) for i in range(6)], silver)
    c.box((0, 1.4, 0), (0.8, 3.6, 1.1), silver)
    prop("sumo_dinner_cleaver", "Cleaver", v, c, reach=20)


FORK_RING = 11.2  # m behind its points, where the napkin ring holds it


def cutlery_fork(v, thick, mat=silver):
    """A fork along x with its points at 0, 4.6 m wide and thick m high"""
    h = thick / 2
    for i in range(4):
        y = -1.95 + 1.3 * i
        stations = ((-4.6, 0.36, 1.0), (-3.0, 0.34, 1.0), (-1.0, 0.31, 0.95), (-0.25, 0.22, 0.7), (0, 0.08, 0.3))
        v.loft([[(x, y - w, -h * f), (x, y + w, -h * f), (x, y + w, h * f * 0.6), (x, y + w * 0.6, h * f), (x, y - w * 0.6, h * f), (x, y - w, h * f * 0.6)] for x, w, f in stations], mat)
    back = ((-4.4, 2.31, 1.0), (-5.6, 2.3, 1.0), (-6.8, 1.9, 0.98), (-7.8, 1.15, 0.9), (-8.8, 0.65, 0.8), (-9.4, 0.6, 0.8), (-20.6, 0.62, 0.8), (-21.4, 1.0, 0.85), (-22.8, 1.25, 0.9), (-24.0, 0.9, 0.85), (-24.4, 0.3, 0.6))
    v.loft([[(x, -w, -h * f * 0.5), (x, -w * 0.8, -h * f), (x, w * 0.8, -h * f), (x, w, -h * f * 0.5), (x, w, h * f * 0.5), (x, w * 0.8, h * f), (x, -w * 0.8, h * f), (x, -w, h * f * 0.5)] for x, w, f in back], mat)


def fork():
    v, c = Mesh(), Mesh()
    cutlery_fork(v, 0.95)
    spot(v, L.sector(0.001, 0.8, 0, 350, 25), blue, 0.4, high=0.08, matrix=T((-22.7, 0, 0)))
    for i in range(3):
        L.rbox(v, (-6.0, -1.0 + i, 0.46), (0.9, 0.3, 0.1), blue, r=0.04)
    stations = ((0, 2.27, 0.3), (-0.4, 2.27, 0.46), (-2.6, 2.3, 0.47), (-4.8, 2.3, 0.47), (-6.6, 1.95, 0.47), (-8.8, 0.65, 0.4))
    c.loft([[(x, -w, -h), (x, 0, -h), (x, w, -h), (x, w, h), (x, 0, h), (x, -w, h)] for x, w, h in stations], silver)
    c.loft([[(x, -w, -0.36), (x, w, -0.36), (x, w, 0.36), (x, -w, 0.36)] for x, w in ((-8.9, 0.6), (-15, 0.6), (-20.6, 0.6), (-22.8, 1.2), (-24.3, 0.4))], silver)
    prop("sumo_dinner_fork", "Fork", v, c, reach=31)


# ---------------------------------------------------------------- food and crockery


def flat(x, y, z=0.0, turn=0.0):
    """For letters that lie on a floor and read along +x"""
    return T((x, y, z)) @ R(radians(turn), 4, "Z") @ R(radians(-90), 4, "X")


def standing(x, y, z, a, r):
    """For letters on something round, a: the side in degrees, r: its radius there"""
    return T((x + r * cos(radians(a)), y + r * sin(radians(a)), z)) @ R(radians(a + 90), 4, "Z")


def around_can(m, text, x, y, z, a, r, size, mat):
    """Letters that follow a round label"""
    step = degrees(size * 0.98 / r)
    for i, sign in enumerate(text):
        if sign != " ":
            L.letters(m, sign, size, 0.08, mat, matrix=standing(x, y, z, a + (i - (len(text) - 1) / 2) * step, r))


def tin(m, x, y, r, low, high, paper, stripe, text, facing=250):
    h = high - low
    ribs = []
    for i in range(2):
        ribs += [(r - 0.03, low + 0.35 + 0.16 * i), (r - 0.12, low + 0.43 + 0.16 * i)]
    m.lathe([(r - 0.1, low), (r + 0.06, low + 0.02), (r + 0.06, low + 0.2), *ribs, (r, low + 0.95), (r + 0.03, low + 0.97), (r + 0.03, high - 0.75), (r - 0.05, high - 0.7), (r - 0.05, high - 0.2), (r + 0.06, high - 0.18), (r + 0.06, high), (r - 0.1, high)],
            [silver] * 7 + [silver, paper] + [silver] * 7, n=24, matrix=T((x, y, 0)))
    for z in (low + 1.15, high - 1.1):
        L.revolve(m, [(r, z), (r + 0.07, z), (r + 0.07, z + 0.22), (r, z + 0.22)], stripe, 24, matrix=T((x, y, 0)))
    if text:
        around_can(m, text, x, y, low + h * 0.47, facing, r + 0.05, h * 0.2, stripe)


def dish(m, x, y, z, r, rim=ornament, middle=china, high=0.8, n=30):
    """A plate with the ornament on its rim"""
    at = T((x, y, z))
    m.lathe([(r * 0.55, 0), (r * 0.6, 0.1), (r * 0.97, high * 0.86), (r, high), (r * 0.985, high + 0.06), (r * 0.72, high * 0.42), (r * 0.66, high * 0.26), (0.05, high * 0.24)], [china, china, blue, blue, china, blue, middle, china, middle], n=n, matrix=at)
    L.revolve(m, [(r * 0.73, high * 0.38), (r * 0.975, high * 0.98), (r * 0.975, high + 0.1), (r * 0.73, high * 0.38 + 0.12)], ornament if rim == ornament else rim, n, polar=(max(6, round(r * 1.3)), r * 0.245 + 0.4), matrix=at)


def berry(m, x, y, r=0.42, z=0.0, mat=blue):
    m.lathe([(0.2 * r, 0), (0.85 * r, 0.3 * r), (r, 0.85 * r), (0.8 * r, 1.5 * r), (0.45 * r, 1.72 * r), (0.4 * r, 1.55 * r)], mat, n=9, matrix=T((x, y, z)))


def strawberry(m, x, y, z, r, turn=0.0, tip=60, c=None):
    """Lies on its side: tip says how far"""
    at = T((x, y, z + r * 0.8)) @ R(turn, 4, "Z") @ R(radians(tip), 4, "X")
    m.lathe([(0.08 * r, -1.5 * r), (0.5 * r, -1.1 * r), (0.9 * r, -0.4 * r), (r, 0.15 * r), (0.75 * r, 0.6 * r), (0.2 * r, 0.75 * r)], red, n=12, matrix=at)
    for ring, zz, q in ((4, -0.8, 0.72), (6, -0.1, 0.98)):
        for i, a, p in kit.around(ring, q * r, zz):
            m.ball((p[0], p[1], zz * r), 0.09 * r, butter, n=4, matrix=at)
    for i in range(6):
        a = 2 * pi * i / 6
        m.loft([[(0.1 * r * cos(a + 1.6), 0.1 * r * sin(a + 1.6), 0.74 * r), (0.5 * r * cos(a + 0.35), 0.5 * r * sin(a + 0.35), 0.72 * r), (0.98 * r * cos(a), 0.98 * r * sin(a), 0.5 * r), (0.5 * r * cos(a - 0.35), 0.5 * r * sin(a - 0.35), 0.72 * r)],
                [(0.1 * r * cos(a + 1.6), 0.1 * r * sin(a + 1.6), 0.82 * r), (0.5 * r * cos(a + 0.35), 0.5 * r * sin(a + 0.35), 0.8 * r), (0.98 * r * cos(a), 0.98 * r * sin(a), 0.56 * r), (0.5 * r * cos(a - 0.35), 0.5 * r * sin(a - 0.35), 0.8 * r)]], green, matrix=at)
    if c:
        c.lathe([(0.5 * r, -0.2), (r, 0.6 * r), (0.6 * r, 1.6 * r)], red, n=7, matrix=T((x, y, z)))


def swirl(m, x, y, z, r, mat=cream, c=None, n=25):
    """A dollop of whipped cream"""
    def wave(i, a, q, h):
        return q * (1 + 0.1 * cos(5 * a + i * 0.7)), h
    if n < 16:  # a small one
        m.lathe([(0.9 * r, -0.05), (r, 0.3 * r), (0.72 * r, 0.7 * r), (0.45 * r, 1.05 * r), (0.04, 1.6 * r)], mat, n=n, matrix=T((x, y, z)))
        return
    m.lathe([(0.8 * r, -0.05), (r, 0.2 * r), (0.92 * r, 0.45 * r), (0.7 * r, 0.62 * r), (0.74 * r, 0.75 * r), (0.6 * r, 0.98 * r), (0.4 * r, 1.12 * r), (0.4 * r, 1.25 * r), (0.2 * r, 1.5 * r), (0.03, 1.75 * r)], mat, n=n, wave=wave, matrix=T((x, y, z)))
    if c:
        c.lathe([(r, z - 0.2), (0.95 * r, z + 0.5 * r), (0.3 * r, z + 1.5 * r)], mat, n=8, matrix=T((x, y, 0)))


def candle(m, x, y, z, r, high, holder=brass):
    m.lathe([(r * 2.6, z), (r * 2.7, z + 0.2), (r * 1.5, z + 0.5), (r * 0.8, z + 1.0), (r * 1.2, z + 1.5), (r * 0.7, z + 2.2), (r * 0.7, z + high * 0.35), (r * 1.3, z + high * 0.4), (r * 2.0, z + high * 0.43), (r * 1.9, z + high * 0.45), (r * 1.1, z + high * 0.45)], holder, n=16, matrix=T((x, y, 0)))
    m.lathe([(r, z + high * 0.42), (r, z + high - 0.3), (r * 0.8, z + high), (r * 0.3, z + high - 0.12)], wax, n=12, matrix=T((x, y, 0)))
    for i, a, p in kit.around(4, r, x):
        m.lathe([(0.05, z + high * (0.62 + 0.06 * i)), (r * 0.26, z + high * (0.65 + 0.06 * i)), (r * 0.16, z + high - 0.25)], wax, n=6, matrix=T((x + p[0], y + p[1], 0)))
    fire(m, x, y, z + high, r * 0.75)


def fire(m, x, y, z, r):
    m.tube([(x, y, z - 0.2), (x, y, z + r * 0.7)], 0.07 * r + 0.03, black, n=5)
    m.lathe([(0.15 * r, z + r * 0.35), (0.85 * r, z + r * 1.0), (r * 0.9, z + r * 1.5), (0.45 * r, z + r * 2.7), (0.03, z + r * 3.9)], flame, n=8, matrix=T((x, y, 0)))


def plates(m, x, y, r, low, high, count):
    """A stack of plates that holds something up"""
    step = (high - low) / count
    dice = random.Random(int(r * 100))
    for i in range(count):
        z, dx, dy = low + step * i, dice.uniform(-0.25, 0.25), dice.uniform(-0.25, 0.25)
        q = r * (1 - 0.018 * i)
        m.lathe([(q * 0.6, z + 0.02), (q * 0.65, z + step * 0.25), (q * 0.97, z + step * 0.62), (q, z + step * 0.72), (q * 0.99, z + step * 0.84), (q * 0.7, z + step * 0.62)], [china, china, (blue, teal, blue_light)[i % 3], blue, china, china, china], n=28, matrix=T((x + dx, y + dy, 0)))
    m.lathe([(r * 0.62, low), (r * 0.58, high)], china, n=24, matrix=T((x, y, 0)))


def macarons(m, x, y, low, high, mats, r=1.9):
    count = max(1, round((high - low) / 1.7))
    step = (high - low) / count
    dice = random.Random(int(x * 10 + y))
    for i in range(count):
        z, shell = low + step * i, mats[i % len(mats)]
        at = T((x + dice.uniform(-0.12, 0.12), y + dice.uniform(-0.12, 0.12), z))
        m.lathe([(r * 0.85, 0), (r * 1.03, step * 0.34), (r * 0.93, step * 0.4), (r * 0.93, step * 0.58), (r * 1.03, step * 0.64), (r * 0.85, step)],
                [shell, shell, cream, shell, shell, shell, shell], n=14, matrix=at)


# ---------------------------------------------------------------- the platforms


def table():
    """The tabletop with its cloth, which hangs down in waves"""
    v, c = Mesh(), Mesh()
    corner = L.rounded((133, 132), 14, 5)
    line = []
    for p, q in zip(corner, corner[1:] + corner[:1]):
        count = max(1, round(hypot(q[0] - p[0], q[1] - p[1]) / 4.0))
        line += [(p[0] + (q[0] - p[0]) * i / count, p[1] + (q[1] - p[1]) * i / count) for i in range(count)]
    n = len(line)

    def ring(out, z, fold):
        moved = L.inset(line, -out)
        return [(x + (x - a) / max(out, 0.01) * fold * sin(2 * pi * i / 6), y + (y - b) / max(out, 0.01) * fold * sin(2 * pi * i / 6), z + 0.3 * fold * cos(2 * pi * i / 12)) for i, ((x, y), (a, b)) in enumerate(zip(moved, line))]
    v.loft([ring(1.0, CLOTH - 9.5, 0), ring(2.6, CLOTH - 9.6, 1.0), ring(1.6, CLOTH - 4, 0.6), ring(0.9, CLOTH - 1.2, 0.15), ring(0.5, CLOTH - 0.3, 0), [(*p, CLOTH) for p in line]], cloth, uv=10)
    L.plate(c, L.rounded((133, 132), 14, 3), CLOTH, 2, cloth)
    # a runner and mats below the big things
    for x, y, r, mat in ((0, 0, 14.5, teal), (*PIZZA, 11.5, linen), (PANCAKE[0], PANCAKE[1], 13.5, linen), (*CAKE, 12, linen)):
        L.annulus(v, r * 0.5, r, CLOTH - 0.05, CLOTH + 0.12, mat, n=28, matrix=T((x, y, 0)))
        L.annulus(v, r * 0.93, r * 0.96, CLOTH, CLOTH + 0.17, brass if mat == teal else hem, n=28, matrix=T((x, y, 0)))
    # what the lazy Susan and the pizza stone stand on
    v.lathe([(9.5, CLOTH), (9.6, CLOTH + 0.7), (8.0, CLOTH + 1.2), (3.6, CLOTH + 2.0), (2.5, -4.8), (3.2, -3.2), (6.5, -2.0), (7.5, -1.7)], [wood_dark, brass, wood_dark, wood, wood, wood, wood_dark, wood_dark, wood_dark], n=30, uv=6)
    tin(v, *PIZZA, 5.2, CLOTH, -1.95, red, white, "SAUCE", 250)
    static("Table", v, c)


def board():
    v, c = Mesh(), Mesh()
    L.plate(c, BOARD, 0, 1.6, block)
    slab(v, BOARD, [(0.5, -1.6, 0), (0.0, -1.3, wood_dark), (0.0, -0.22, wood), (0.2, 0.0, wood_light), (0.75, 0.0, wood_light), (0.85, -0.03, groove), (1.15, -0.03, groove), (1.25, 0.0, wood_light)], block, uv=9)
    for x, y, paper, stripe, text in ((-12.5, -31, green, white, "PEAS"), (12.5, -31, orange, white, "BEANS")):
        tin(v, x, y, 4.6, CLOTH, -1.6, paper, stripe, text)
    v.lathe([(3.4, CLOTH), (3.4, CLOTH + 1), (3.4, -2.6), (3.4, -1.6)], [lemon, teal, lemon, lemon, lemon], n=22, matrix=T((0, -18.5, 0)))
    # where the cleaver comes down
    y0, y1 = HINGE[1] + CHOP[0], HINGE[1] + CHOP[1]
    y0 = max(y0, -37.6)
    spot(v, [(-1.15, y0), (1.15, y0), (1.15, y1 + 0.3), (-1.15, y1 + 0.3)], wood_light, high=0.02)
    dice = random.Random(8)
    for i in range(16):
        x, y, long, a = dice.uniform(-0.8, 0.8), dice.uniform(y0 + 1.2, y1 - 1), dice.uniform(1, 3.4), radians(90 + dice.uniform(-7, 7))
        spot(v, [(-long / 2, -0.03), (long / 2, -0.03), (long / 2, 0.03), (-long / 2, 0.03)], groove, high=0.03, matrix=T((x, y, 0)) @ R(a, 4, "Z"))
    for s in (-1, 1):  # dashes along it
        for i in range(7):
            y = y0 + 0.5 + i * (y1 - y0 - 0.4) / 7
            spot(v, [(s * 1.6 - 0.2, y), (s * 1.6 + 0.2, y), (s * 1.6 + 0.2, y + 0.95), (s * 1.6 - 0.2, y + 0.95)], red, high=0.035)
    L.letters(v, "CHEF'S BOARD", 1.5, 0.05, groove, matrix=flat(0.0, -15.2, 0.01))
    # a carrot, half of it in slices
    x, y, turn = 15.2, -36.6, 6
    at = T((x, y, 0.85)) @ R(radians(turn), 4, "Z")
    v.loft([[(q, 0.02 + r * cos(2 * pi * i / 14), r * sin(2 * pi * i / 14)) for i in range(14)] for q, r in ((-3.8, 0.86), (-2.6, 0.9), (-2.5, 0.82), (-1.4, 0.93), (0, 0.95), (1.4, 0.98), (1.5, 0.9), (2.6, 0.95), (3.3, 0.8), (3.6, 0.4))], orange, matrix=at)
    v.lathe([(0.55, 0), (0.5, 0.03)], orange_light, n=12, matrix=at @ T((-3.8, 0, 0)) @ R(radians(-90), 4, "Y"))
    for i, a, p in kit.around(5, 0.3):
        v.tube([(3.4, p[0], p[1]), (4.3, p[0] * 2.4, p[1] * 2 + 0.1), (5.0, p[0] * 5, p[1] * 2)], [0.13, 0.12, 0.04], green, n=5, matrix=at)
    c.box((0, 0, 0), (7.4, 1.7, 1.7), orange, matrix=at)
    for x, y in ((9.2, -36.4), (7.6, -35.2), (6.2, -36.6), (4.2, -35.6)):
        v.lathe([(0.9, 0.0), (0.92, 0.16), (0.86, 0.2), (0.5, 0.2), (0.48, 0.215)], [orange, orange, orange, orange_light, orange_light, orange, orange_light], n=14, matrix=T((x, y, -0.02)))
    # tomato halves, cucumber, parsley
    for x, y, r in ((-17.4, -36.2, 1.35), (-14.6, -37.0, 1.1)):
        v.lathe([(r * 0.6, -0.02), (r, r * 0.35), (r * 1.02, r * 0.7), (r * 0.96, r * 0.8), (r * 0.8, r * 0.82), (r * 0.78, r * 0.76), (0.04, r * 0.78)], [red, red, red, red, jam, orange, red, orange], n=18, matrix=T((x, y, 0)))
        for i, a, p in kit.around(6, r * 0.5):
            v.ball((x + p[0], y + p[1], r * 0.78), r * 0.13, lemon, n=5)
        c.lathe([(r * 0.8, -0.1), (r, r * 0.8)], red, n=8, matrix=T((x, y, 0)))
    for x, y in ((-18.2, -31.8), (-18.4, -26.4), (-8.0, -36.8), (-10.0, -37.2), (18.0, -23.0), (13.0, -16.0)):
        v.lathe([(0.98, -0.02), (1.0, 0.12), (0.88, 0.16), (0.86, 0.13), (0.04, 0.14)], [green, green, green_light, green_light, green, green_light], n=14, matrix=T((x, y, 0)))
        for i, a, p in kit.around(4, 0.45, x):
            v.ball((x + p[0], y + p[1], 0.13), 0.11, white, n=4)
    for i, (x, y) in enumerate(((17.2, -27.0), (-15.6, -19.6), (-4.0, -36.4), (23.5, -29.8), (28, -35.4))):
        for j in range(4):
            leaf(v, x, y, 0.02, i + j * 1.5, 0.9 + 0.1 * j)
    # the knife block that holds the cleaver
    x, y, z = HINGE
    v.prism([(-1.0, CLOTH), (-8.0, CLOTH), (-8.0, 2.0), (-1.0, 6.2)], 9.0, wood, matrix=T((0, y, 0)) @ R(radians(90), 4, "Z") @ T((0, 0, 0)), uv=6)
    for s in (-1, 1):
        v.prism([(-1.1, 1.4), (0.3, 3.2), (0.7, 4.0), (0.3, 4.8), (-0.5, 5.2), (-1.1, 5.2)], 0.6, wood_dark, matrix=T((s * 1.2, y, 0)) @ R(radians(90), 4, "Z"))
    slope = atan2(4.2, 7.0)
    for i, (dx, back, long) in enumerate(((-3.0, 3.0, 3.4), (-3.0, 5.6, 2.6), (3.0, 3.0, 3.0), (3.0, 5.6, 3.6), (0, 4.6, 2.8))):
        at = T((dx, y - 1.0 - back, 6.2 - back * 0.6)) @ R(-slope + radians(62), 4, "X")
        L.rbox(v, (0, 0, long / 2), (0.75, 1.15, long), (wood_red, black, teal)[i % 3], r=0.2, matrix=at)
        L.rbox(v, (0, 0, 0.1), (0.85, 1.25, 0.5), silver, r=0.1, matrix=at)
        for q in (0.3, 0.7):
            v.tube([(-0.42, 0, long * q), (0.42, 0, long * q)], 0.12, brass, n=6, matrix=at)
    c.box((0, y - 4.5, -2.4), (9, 7, 13), wood)
    for s in (-1, 1):
        L.annulus(v, 0.32, 0.55, -0.05, 0.06, brass, n=12, matrix=T((s * 1.52, y, z)) @ R(radians(90), 4, "Y"))
    around_label = T((0, y - 8.02, -1.2))
    L.letters(v, "SHARP!", 1.7, 0.12, cream, matrix=around_label)
    static("Board", v, c)


def scan(outline, value, axis):
    """Where the line x = value (axis 0) or y = value (axis 1) is inside the outline: pairs of the other coordinate"""
    hits = []
    for p, q in zip(outline, outline[1:] + outline[:1]):
        if (p[axis] > value) != (q[axis] > value):
            hits.append(p[1 - axis] + (q[1 - axis] - p[1 - axis]) * (value - p[axis]) / (q[axis] - p[axis]))
    hits.sort()
    return list(zip(hits[::2], hits[1::2]))


def waffle():
    v, c = Mesh(), Mesh()
    cx, cy = WAFFLE
    L.plate(c, WAFFLE_LINE, 0, 1.5, batter)
    slab(v, WAFFLE_LINE, [(1.0, -1.5, 0), (0.15, -1.25, batter_dark), (0.0, -0.8, batter_dark), (0.12, -0.3, batter), (0.4, 0.0, batter_dark), (1.1, 0.0, batter), (1.3, -0.16, batter_dark)], batter_dark, uv=5)
    inner, pitch = inward(WAFFLE_LINE, 1.0), 2.75
    lines = [i * pitch for i in range(-5, 6)]
    for axis, top in ((0, -0.012), (1, -0.03)):
        for d in lines:
            at = (cx if axis == 0 else cy) + d
            for a, b in scan(inner, at, axis):
                ring = lambda q: [(at - 0.5, q, -0.22), (at + 0.5, q, -0.22), (at + 0.36, q, top), (at - 0.36, q, top)]
                rings = [ring(a), ring(b)]
                v.loft([[(p[1], p[0], p[2]) for p in r] for r in rings] if axis else rings, batter, uv=5)
    dice = random.Random(5)
    inside = lambda x, y: hypot(x - cx, y - cy) < 11.2 and hypot(x, y) > 15.8
    for i in lines[:-1]:  # syrup in some of the holes
        for j in lines[:-1]:
            x, y = cx + i + pitch / 2, cy + j + pitch / 2
            if inside(x, y) and hypot(x + 28, y - 1.5) < dice.uniform(3, 9.5):
                v.box((x, y, -0.13), (pitch - 0.8, pitch - 0.8, 0.16), syrup)
    spot(v, blob(-28.6, 1.6, 4.2, 3.0, 11), syrup, high=0.035)
    spot(v, blob(-28.6, 1.6, 2.6, 2.1, 12), butter, high=0.055)
    at = T((-28.6, 1.6, 0.5)) @ R(radians(24), 4, "Z")
    L.cushion(v, (0, 0, 0), (2.9, 2.7, 1.2), butter, matrix=at, round_=7, n=24, rings=6)
    c.box((0, 0, 0), (2.7, 2.5, 1.1), butter, matrix=at)
    for a, r, size, turn in ((205, 12.4, 1.15, 1), (213, 11.4, 0.95, 3), (96, 12.6, 1.1, 2), (285, 12.3, 1.05, 5), (293, 12.8, 0.85, 0.4)):
        strawberry(v, cx + r * cos(radians(a)), cy + r * sin(radians(a)), 0, size, turn, c=c)
    for a, r, size in ((157, 12.3, 1.5), (55, 12.6, 1.2), (246, 12.4, 1.3)):
        swirl(v, cx + r * cos(radians(a)), cy + r * sin(radians(a)), -0.02, size, c=c)
    for a, r in ((163, 10.2), (150, 10.6), (62, 11.2), (240, 10.8), (252, 10.7), (220, 12.8), (135, 11.0)):
        berry(v, cx + r * cos(radians(a)), cy + r * sin(radians(a)), 0.42)
    plates(v, cx - 0.5, cy, 11.0, CLOTH, -1.45, 4)
    static("Waffle", v, c)


def marble_board():
    v, c = Mesh(), Mesh()
    cx, cy = MARBLE
    L.plate(c, MARBLE_LINE, 0, 1.4, marble)
    slab(v, MARBLE_LINE, [(0.6, -1.4, 0), (0.05, -1.15, marble), (0.0, -0.5, marble), (0.0, -0.12, brass), (0.12, 0.0, brass), (0.5, 0.0, brass)], marble, uv=16)
    for r in (7.9, 8.5):
        L.annulus(v, r, r + (0.32 if r < 8 else 0.12), -0.03, 0.025, brass, n=44, matrix=T((cx, cy, 0)))
    spot(v, L.star(7.8, 3.0, 8, 0), rind, high=0.02, matrix=T((cx, cy, 0)))
    spot(v, L.star(4.6, 1.9, 8, 22.5), brass, high=0.035, matrix=T((cx, cy, 0)))
    # the copper pan it lies on, upside down
    v.lathe([(11.4, CLOTH), (11.6, CLOTH + 0.1), (11.5, CLOTH + 0.7), (10.9, CLOTH + 0.9), (10.6, -3.2), (9.6, -2.0), (8.0, -1.4)], [copper, brass, copper, copper, copper, copper, copper, copper], n=32, matrix=T((cx + 1, cy, 0)))
    for a in (200, 20):
        at = T((cx + 1, cy, -5.2)) @ R(radians(a), 4, "Z")
        v.tube([(10.6, -2.2, 0), (12.6, -2.0, 0), (13.2, 0, 0), (12.6, 2.0, 0), (10.6, 2.2, 0)], 0.4, brass, n=8, matrix=at)
    # a wedge of cheese to jump from
    x0, x1, high, wide = 41.6, 32.6, 1.75, 6.2
    side = [(x1, 0.0), (x0, 0.0), (x0 - 0.2, 0.05), (x1 + 0.25, high), (x1, high - 0.12)]
    for m in (v, c):
        m.prism([(x, z - (0.06 if z <= 0 else 0)) for x, z in side], wide, cheese, matrix=T((0, 0.6, 0)))
    slope = atan2(high, x0 - x1)
    dice = random.Random(2)
    for s in (-1, 1):
        for x, z, r in ((33.6, 0.95, 0.42), (35.1, 0.55, 0.3), (35.6, 1.0, 0.17), (36.9, 0.45, 0.25), (34.5, 1.32, 0.12), (38.4, 0.26, 0.16)):
            v.lathe([(r, -0.04), (r, 0.03), (r * 0.8, 0.035)], cheese_dark, n=9, matrix=T((x, 0.6 + s * wide / 2, z)) @ R(radians(-90 * s), 4, "X"))
    for y, z, r in ((-1.6, 0.8, 0.4), (0.4, 1.2, 0.24), (1.8, 0.6, 0.5), (0.2, 0.45, 0.2)):
        v.lathe([(r, -0.04), (r, 0.03)], cheese_dark, n=9, matrix=T((x1, 0.6 + y, z)) @ R(radians(-90), 4, "Y"))
    for x, y, r in ((35.2, -1.4, 0.55), (37.2, 1.4, 0.42), (34.6, 1.9, 0.3), (38.6, -0.8, 0.36), (36.6, -0.3, 0.2), (39.4, 1.8, 0.24), (35.6, 0.5, 0.22), (37.6, -2.0, 0.24)):
        z = high * (x0 - x) / (x0 - x1)
        v.lathe([(r, -0.05), (r, 0.03), (r * 0.8, 0.035)], cheese_dark, n=11, matrix=T((x, 0.6 + y, z)) @ R(slope, 4, "Y"))
    # a round one with a piece cut out
    x, y = 25.5, -14.6
    at = T((x, y, 0))
    L.plate(v, L.sector(0.02, 2.3, 60, 370, 14), 1.35, 1.4, rind, side=rind, matrix=at)
    L.plate(v, L.sector(0.05, 2.12, 60.5, 369.5, 14), 1.1, 0.9, butter, matrix=at @ T((0.03, 0.05, 0)))
    c.lathe([(2.3, -0.1), (2.3, 1.35)], rind, n=10, matrix=at)
    L.plate(v, L.sector(0.02, 2.2, -12, 22, 14), 1.3, 1.32, rind, side=butter, matrix=at @ T((1.6, 1.0, 0)))
    v.tube([(x - 0.8, y - 0.4, 1.2), (x - 0.8, y - 0.4, 4.0)], 0.06, wood_light, n=5)
    v.prism([(0, 0), (1.8, 0.5), (0, 1.0)], 0.06, red, matrix=T((x - 0.8, y - 0.4, 2.95)) @ R(radians(-20), 4, "Z"))
    # grapes, crackers, walnuts
    dice = random.Random(6)
    gx, gy = 21.2, 12.0
    for layer, (count, spread, z) in enumerate(((9, 1.75, 0.55), (5, 1.0, 1.25), (1, 0.0, 1.85))):
        for i, a, p in kit.around(count, spread, layer):
            v.ball((gx + p[0] * 1.15, gy + p[1] * 0.9, z), 0.66, grape, n=8)
    v.ball((gx, gy, 0.6), 0.66, grape, n=8)
    v.tube([(gx, gy, 2.2), (gx + 0.3, gy + 0.3, 2.9), (gx + 1.0, gy + 0.4, 3.1)], 0.12, wood_dark, n=5)
    c.lathe([(2.4, -0.1), (2.3, 0.9), (0.9, 2.3)], grape, n=9, matrix=T((gx, gy, 0)))
    for x, y, a in ((29.0, 14.4, 0), (40.5, -10.6, 20), (42.0, -9.6, 50), (45.2, 8.4, 10), (24.0, -6.0, 30), (17.6, -8.4, 0)):
        v.lathe([(1.2, -0.02), (1.25, 0.08), (1.15, 0.14)], crust, n=16, matrix=T((x, y, 0)))
        for i, b, p in kit.around(4, 0.6, a):
            v.lathe([(0.08, 0.1), (0.08, 0.15)], wood_dark, n=5, matrix=T((x + p[0], y + p[1], 0)))
    for x, y in ((43.4, 11.6), (44.8, 10.4), (41.6, -13.2), (15.6, 6.8)):
        olive(v, x, y, 0.42, 0.52, black if x > 44 else green)
    static("Marble", v, c)


def platter():
    v, c = Mesh(), Mesh()
    cx, cy = PLATTER
    L.plate(c, PLATTER_LINE, 0, 1.3, china)
    slab(v, PLATTER_LINE, [(2.2, -1.5, 0), (0.7, -1.2, china), (0.05, -0.55, china), (0.0, -0.15, blue), (0.12, 0.0, blue), (0.45, 0.0, china), (2.9, 0.0, (ornament, 3.6)), (3.05, 0.0, blue)], china)
    foot = M.Diagonal((1.62, 1, 1, 1))
    v.lathe([(9.4, CLOTH), (9.5, CLOTH + 0.6), (8.2, CLOTH + 1.0), (6.6, -5.6), (6.8, -3.4), (8.6, -1.9), (10.0, -1.4)], [blue, china, blue_light, china, china, blue, china, china], n=32, matrix=T((cx - 1.5, cy + 0.6, 0)) @ foot)
    L.revolve(v, [(8.18, CLOTH + 1.05), (6.75, -5.55), (6.95, -5.5), (8.4, CLOTH + 1.15)][::-1], ornament, 32, polar=(14, 2.8), matrix=T((cx - 1.5, cy + 0.6, 0)) @ foot)
    # the painted fish
    at = T((cx - 1.5, cy + 0.6, 0)) @ R(radians(-4), 4, "Z")
    body = [(10.5 * cos(t) - 1.0, (4.3 + 0.5 * cos(t)) * sin(t) * (1 if cos(t) < 0 else 1 - 0.55 * cos(t) ** 3)) for t in (2 * pi * i / 40 for i in range(40))]
    spot(v, [(8.0, 0.8), (13.6, 4.6), (12.4, 0.2), (13.2, -4.4), (8.0, -0.8)][::-1], blue, high=0.02, matrix=at)
    spot(v, [(3.5, 3.4), (1.5, 6.2), (-4.5, 6.4), (-6.0, 3.6)], blue, high=0.018, matrix=at)
    spot(v, [(-1.0, -4.0), (0.8, -6.0), (3.6, -5.8), (3.6, -3.2)], blue, high=0.018, matrix=at)
    spot(v, body, blue_light, high=0.03, matrix=at)
    spot(v, L.inset(body, 0.35), china, high=0.04, matrix=at)
    for i in range(6):  # scales
        x = -3.6 + 2.0 * i
        half = 3.6 * (1 - ((x + 1.0) / 11.5) ** 2) ** 0.5 * (1 if x < 0 else 1 - 0.045 * x)
        rows = max(1, int(half * 2 / 1.7))
        for j in range(rows):
            y = (j - (rows - 1) / 2) * 1.7
            spot(v, L.sector(0.6, 0.95, 95, 265, 43), blue if (i + j) % 2 else blue_light, high=0.05, matrix=at @ T((x + 0.4, y, 0)))
    spot(v, L.sector(3.9, 4.3, 130, 230, 9), blue, high=0.05, matrix=at @ T((-3.2, 0, 0)))
    spot(v, circle(0.85, 18, -8.2, 1.0), blue, high=0.05, matrix=at)
    spot(v, circle(0.5, 14, -8.2, 1.0), lemon, high=0.06, matrix=at)
    spot(v, circle(0.25, 10, -8.2, 1.0), black, high=0.07, matrix=at)
    spot(v, [(-11.2, -1.0), (-9.6, -1.5), (-8.6, -1.25), (-9.6, -1.7)][::-1], blue, high=0.05, matrix=at)
    # sushi and lemon along the back
    for x, y, r, inside in ((19.0, 32.6, 1.25, orange), (16.6, 34.9, 1.2, green_light), (-20.0, 20.6, 1.25, orange), (-17.6, 18.4, 1.15, lemon)):
        v.lathe([(r * 0.98, -0.02), (r, 0.1), (r, 1.3), (r * 0.95, 1.4), (r * 0.88, 1.4), (r * 0.86, 1.34), (r * 0.45, 1.36), (r * 0.42, 1.43), (0.04, 1.43)], [teal, black, teal, teal, white, white, inside, inside, black, inside], n=18, matrix=T((x, y, 0)))
        for i, a, p in kit.around(6, r * 0.66, x):
            v.ball((x + p[0], y + p[1], 1.36), 0.24, white, n=5)
        c.lathe([(r, -0.1), (r, 1.4)], black, n=8, matrix=T((x, y, 0)))
    for x, y, a in ((-18.6, 30.6, 40), (8.4, 38.4, 0)):
        at = T((x, y, 0.02)) @ R(radians(a), 4, "Z")
        L.cushion(v, (0, 0, 0.55), (3.6, 1.7, 1.1), white, matrix=at, round_=4, n=20, rings=6)
        L.cushion(v, (0, 0, 1.12), (4.1, 1.75, 0.55), orange, matrix=at, round_=4, n=20, rings=5)
        for i in range(4):
            v.tube([(-1.4 + 0.85 * i, -0.8, 1.16), (-1.2 + 0.85 * i, 0, 1.4), (-1.4 + 0.85 * i, 0.8, 1.16)], 0.05, cream, n=5, matrix=at)
        c.box((0, 0, 0.6), (3.7, 1.6, 1.4), white, matrix=at)
    for x, y, a in ((12.8, 16.2, 0.3), (-8.8, 14.8, 1.2), (20.4, 30.2, 2.0), (-3.4, 38.8, 0.8)):
        v.lathe([(1.15, -0.02), (1.2, 0.08), (1.1, 0.14), (1.0, 0.14), (0.98, 0.12), (0.03, 0.12)], [lemon, lemon, lemon, white, lemon, lemon, lemon], n=20, matrix=T((x, y, 0)))
        for i in range(8):
            spot(v, L.sector(0.15, 0.86, 45 * i + 5, 45 * i + 40, 35), butter, 0.12, high=0.03, matrix=T((x, y, 0)) @ R(a, 4, "Z"))
    static("Platter", v, c)


def pancakes():
    v, c = Mesh(), Mesh()
    cx, cy = PANCAKE
    L.plate(c, circle(PANCAKE_R, 40, cx, cy), 0, 9, batter)
    dish(v, cx, cy, CLOTH + 0.1, 12.6, high=0.9)
    dice, count = random.Random(4), 5
    step = (-CLOTH - 0.5) / count
    for i in range(count):
        top = i == count - 1
        dx, dy = (0, 0) if top else (dice.uniform(-0.35, 0.35), dice.uniform(-0.35, 0.35))
        z = CLOTH + 0.5 + step * i
        r = PANCAKE_R + (0 if top else 0.3 + dice.uniform(0, 0.4))
        w = 0.0 if top else 0.05
        v.lathe([(r - 0.9, z + 0.02), (r - 0.2, z + step * 0.16), (r, z + step * 0.45), (r - 0.06, z + step * 0.72), (r - 0.3, z + step * 0.92), (r - 1.0, z + step), (r - 1.25, z + step)], [batter_dark, batter, batter, batter, batter_dark, batter, batter, batter_dark], n=28, uv=5,
                matrix=T((cx + dx, cy + dy, 0)), wave=lambda k_, a, q, h, w=w, i=i: (q * (1 + w * 0.35 * sin(3 * a + i)), h))
    spill = blob(cx + 0.6, cy + 0.6, 6.6, 5.6, 21, 40, rough=0.16)
    spot(v, spill, syrup, high=0.05)
    for a, out in ((195, 1), (232, 1), (258, 1), (300, 1), (325, 1), (20, 1), (62, 1), (140, 1)):  # and over the edge
        a = radians(a)
        d = Vector((cos(a), sin(a), 0))
        side = Vector((-sin(a), cos(a), 0)) * dice.uniform(0.5, 0.8)
        low = dice.uniform(1.6, 5.5)
        o = Vector((cx, cy, 0))
        path = [(3.0, 0.03), (PANCAKE_R - 0.9, 0.04), (PANCAKE_R - 0.12, -0.12), (PANCAKE_R + 0.1, -0.8), (PANCAKE_R + 0.55, -1.7), (PANCAKE_R + 0.62, -low)]
        rings = []
        for j, (r, z) in enumerate(path):
            w = (0.9, 1.05, 0.9, 0.85, 0.9, 0.6)[j]
            n_ = Vector((0, 0, 0.05)) if j < 2 else d * 0.16
            p = o + d * r + Vector((0, 0, z))
            rings.append([p - side * w - n_, p + side * w - n_, p + side * w * 0.8 + n_, p - side * w * 0.8 + n_])
        v.loft([[tuple(q) for q in ring] for ring in rings], syrup)
    at = T((cx + 3.2, cy + 3.0, 0.45)) @ R(radians(-18), 4, "Z")
    spot(v, blob(cx + 3.2, cy + 3.0, 2.3, 1.9, 5), butter, high=0.075)
    L.cushion(v, (0, 0, 0), (2.4, 2.4, 1.0), butter, matrix=at, round_=7, n=20, rings=6)
    c.box((0, 0, 0), (2.2, 2.2, 1.0), butter, matrix=at)
    for x, y in ((-6.4, -4.4), (-5.6, -5.4), (-6.8, -3.2), (6.6, -3.6), (6.0, -4.8), (-6.6, 3.8)):
        berry(v, cx + x, cy + y, 0.5)
    strawberry(v, cx + 5.6, cy - 5.6, 0, 0.95, 2.2, c=c)
    leaf(v, cx - 5.4, cy - 4.0, 0.05, 0.6, 1.5)
    leaf(v, cx - 5.4, cy - 4.0, 0.05, -0.6, 1.3)
    static("Pancakes", v, c)


BRIDGE = bite(bite([(37.6, -26), (43.4, -26), (43.4, -8), (37.6, -8)], PANCAKE[0], PANCAKE[1], PANCAKE_R + 0.02), MARBLE[0], MARBLE[1], MARBLE_R + 0.02)


def bridge():
    """A chocolate wafer between pancakes and marble. The fork stabs over it"""
    v, c = Mesh(), Mesh()
    L.plate(c, BRIDGE, 0, 1.2, wafer)
    slab(v, BRIDGE, [(0.05, -1.2, 0), (0.0, -0.85, chocolate), (0.0, -0.8, wafer), (0.12, -0.78, wafer), (0.12, -0.52, icing), (0.0, -0.5, wafer), (0.0, -0.1, wafer), (0.1, 0.0, chocolate), (0.4, 0.0, chocolate)], wafer, uv=3)
    for y in (-21.75, -19.6, -17.45):  # this way over the edge
        for x in (42.0, 40.3, 38.6):
            spot(v, [(x + 0.75, y - 0.8), (x - 0.05, y - 0.8), (x - 0.75, y), (x - 0.05, y + 0.8), (x + 0.75, y + 0.8), (x + 0.05, y)][::-1], red if x > 42 or x < 39 else chocolate, high=0.045)
    macarons(v, 40.5, -19.4, CLOTH, -1.2, (mint, icing, lemon, icing_light), r=2.3)
    # the napkin ring that carries the fork, on an egg cup
    x, y, z = FORK[0] + FORK_RING, FORK[1], 0.95
    at = T((x, y, z)) @ R(radians(90), 4, "Y")
    L.revolve(v, [(1.25, -0.9), (1.55, -0.9), (1.72, -0.5), (1.6, 0), (1.72, 0.5), (1.55, 0.9), (1.25, 0.9)], [silver, silver, blue, blue, silver, silver, silver], 24, matrix=at)
    v.lathe([(2.9, CLOTH), (3.0, CLOTH + 0.3), (1.6, CLOTH + 0.8), (0.75, CLOTH + 2.2), (0.7, -4.2), (1.3, -2.6), (2.2, -1.6), (2.4, -0.7), (2.2, -0.62), (1.0, -0.75)], [blue, china, china, china, china, china, china, blue, china, china, china], n=26, matrix=T((x, y, 0)))
    c.lathe([(1.0, -3), (2.3, -0.8)], china, n=8, matrix=T((x, y, 0)))
    static("Bridge", v, c)


def toast():
    v, c = Mesh(), Mesh()
    L.plate(c, TOAST_LINE, 0, 1.4, bread)
    slab(v, TOAST_LINE, [(0.5, -1.4, 0), (0.05, -1.1, crust), (0.0, -0.4, crust), (0.12, -0.08, crust), (0.35, 0.0, crust), (0.8, 0.0, crust), (1.0, -0.02, batter_dark)], bread, uv=5)
    spot(v, blob(-1.2, -1.2, 5.6, 5.0, 31, 40, rough=0.13), jam, high=0.05)
    dice = random.Random(12)
    for i in range(9):
        a, r = dice.uniform(0, 6.28), dice.uniform(1, 4.6)
        v.ball((-1.2 + r * cos(a), -1.2 + r * sin(a), 0.03), dice.uniform(0.2, 0.45), jam, n=7, scale=(1, 1, 0.35))
    strawberry(v, -6.2, -6.2, 0, 1.1, 0.6, c=c)
    strawberry(v, -6.0, 6.3, 0, 1.2, 2.4, c=c)
    for i in range(3):  # a curl of butter
        v.tube([(5.6 + 0.5 * cos(t), -5.2 + 0.55 * i, 0.5 + 0.45 * sin(t)) for t in (0.6 * j for j in range(10))], 0.28, butter, n=6)
    c.box((5.6, -4.6, 0.5), (1.5, 2.0, 1.1), butter)
    # the jar it lies on
    x, y = -0.4, 0
    v.lathe([(3.3, CLOTH), (3.6, CLOTH + 0.3), (3.65, -3.6), (3.2, -2.9)], jam, n=22, matrix=T((x, y, 0)))
    v.lathe([(3.5, CLOTH - 0.02), (3.85, CLOTH + 0.3), (3.9, -3.5), (3.4, -2.7), (3.3, -2.5)], glass, n=22, matrix=T((x, y, 0)))
    v.lathe([(3.5, -2.75), (3.75, -2.7), (3.75, -1.7), (3.5, -1.38)], [brass, brass, brass, brass, brass], n=22, matrix=T((x, y, 0)))
    L.revolve(v, [(3.85, -7.6), (3.98, -7.6), (3.98, -4.6), (3.85, -4.6)], rind, 22, matrix=T((x, y, 0)))
    around_can(v, "JAM", x, y, -6.1, 250, 3.98, 1.5, red)
    # cradles for the handles of the rolling pin
    for px in (PIN[0] - PIN_LONG / 2 - 1.7, PIN[0] + PIN_LONG / 2 + 1.7):
        x, y = px - TOAST[0], PIN[1] - TOAST[1]
        v.lathe([(1.5, CLOTH), (1.5, CLOTH + 0.3), (0.55, CLOTH + 0.8), (0.5, -5.9 + PIN_UP), (1.0, -4.7 + PIN_UP), (0.9, -4.6 + PIN_UP)], wood_red, n=16, matrix=T((x, y, 0)))
    static("Toast", v, c)


SLICE = (186, 228)  # degrees of the cake that somebody already ate


def cake():
    v, c = Mesh(), Mesh()
    a0, a1 = SLICE
    cut = [(3.5 * cos(radians(a)), 3.5 * sin(radians(a))) for a in (a1, (a0 + a1) / 2, a0)]
    rim = [(CAKE_R * cos(radians(a)), CAKE_R * sin(radians(a))) for a in np.linspace(a1, a0 + 360, 44)]
    line = rim + cut[::-1]
    low, n = -0.55, len(line)
    L.plate(c, line, CAKE_TOP, CAKE_TOP - low, icing)
    c.lathe([(10.4, -0.9), (10.4, -0.55)], china, n=22)
    # sponge with cream and jam where it is cut, icing around it
    wall = [(r * cos(radians(a)), r * sin(radians(a))) for r, a in ((CAKE_R - 0.05, a0), (CAKE_R - 0.05, a0 - 3), (3.2, a0 - 8), (3.2, a1 + 8), (CAKE_R - 0.05, a1 + 3), (CAKE_R - 0.05, a1))]
    wall += [(3.56 * cos(radians(a)), 3.56 * sin(radians(a))) for a in (a1, (a0 + a1) / 2, a0)]
    wall = wall[::-1]
    bands = [(low, 0.35, sponge), (0.35, 0.55, jam), (0.55, 0.75, cream), (0.75, 1.65, sponge), (1.65, 1.85, cream), (1.85, CAKE_TOP - 0.02, sponge)]
    for z0, z1, what in bands:
        L.plate(v, wall, z1, z1 - z0, what)
    shell = [(CAKE_R * cos(radians(a)), CAKE_R * sin(radians(a))) for a in np.linspace(a1, a0 + 360, 44)]
    ring = shell + [(x * 0.985, y * 0.985) for x, y in reversed(shell)]
    L.plate(v, ring, CAKE_TOP - 0.1, CAKE_TOP - 0.1 - low, icing_light)
    slab(v, line, [(0.0, CAKE_TOP - 0.3, 0), (-0.1, CAKE_TOP - 0.2, icing), (-0.05, CAKE_TOP - 0.03, icing), (0.1, CAKE_TOP, icing)], icing)
    edge = [(CAKE_R * 1.003 * cos(radians(a)), CAKE_R * 1.003 * sin(radians(a))) for a in np.arange(a1 + 5, a0 + 356, 9.5)]
    drips(v, edge, icing, CAKE_TOP - 0.15, 3, 0.4, 1.5, 0.5)
    for i, a in enumerate(np.arange(a1 + 6, a0 + 356, 14)):
        swirl(v, 9.35 * cos(radians(a)), 9.35 * sin(radians(a)), -0.55, 0.62, cream if i % 2 else icing, n=8)
    dice = random.Random(9)
    for i in range(40):  # sprinkles
        a, r = radians(dice.uniform(a1 + 6, a0 + 354)), dice.uniform(3.6, 8.5)
        v.box((0, 0, 0), (0.42, 0.12, 0.08), (mint, lemon, white, orange, blue_light)[i % 5], matrix=T((r * cos(a), r * sin(a), CAKE_TOP + 0.02)) @ R(dice.uniform(0, 3), 4, "Z"))
    # the upper tier with its candles
    z = CAKE_TOP
    v.lathe([(3.0, z - 0.05), (3.0, z + 1.75), (2.85, z + 1.95), (2.6, z + 2.0)], chocolate, n=28)
    drips(v, circle(3.0, 13), cream, z + 1.85, 7, 0.2, 0.9, 0.3)
    v.lathe([(2.95, z + 1.8), (3.05, z + 1.9), (2.8, z + 2.06)], cream, n=28)
    for i, a, p in kit.around(11, 3.15):
        v.ball((*p, z + 0.12), 0.27, red if i % 2 else cream, n=8)
    for i, a, p in kit.around(6, 1.9):
        L.barber(v, (*p, z + 2.0), (*p, z + 4.2), 0.2, ((mint, white), (red, white), (blue_light, white))[i % 3], turns=2, n=9, step=0.25)
        fire(v, *p, z + 4.2, 0.3)
    v.ball((0, 0, z + 2.6), 0.75, red, n=14)
    v.tube([(0, 0, z + 3.2), (0.15, 0.1, z + 4.0), (0.6, 0.3, z + 4.7)], 0.07, green, n=5)
    c.lathe([(3.0, z - 0.2), (3.0, z + 2.0)], chocolate, n=14)
    # its stand
    v.lathe([(6.5, CLOTH + 0.12), (6.6, CLOTH + 0.5), (4.6, CLOTH + 1.1), (1.7, CLOTH + 2.4), (1.3, -5.4), (2.0, -4.6), (1.4, -3.8), (2.6, -2.2), (7.5, -1.3), (10.3, -1.0), (10.6, -0.7), (10.4, -0.55), (8.0, -0.58)],
            [mint, china, mint, mint, mint, china, mint, mint, mint, mint, china, mint, mint, mint, mint], n=32)
    for i, a, p in kit.around(9, 10.5):
        v.ball((*p, -1.15), 0.45, mint, n=8)
    static("Cake", v, c)


def ramp(name, long):
    """A wafer with cream between its layers, up to the cake"""
    v, c = Mesh(), Mesh()
    up = CAKE_TOP
    slope = atan2(up, long)

    def layer(z0, z1):  # both ends go on over the round floors they meet, else there is a gap beside the middle
        line = [(-0.9, 0), (0, 0), (long, up), (long + 0.9, up)]
        return [(x, z + z0) for x, z in line] + [(x, z + z1) for x, z in line[::-1]]
    c.prism(layer(-0.9, 0), 5.6, wafer)
    for z0, z1, mat_, wide in ((-0.9, -0.64, wafer, 5.6), (-0.64, -0.52, cream, 5.44), (-0.52, -0.32, wafer, 5.6), (-0.32, -0.2, icing, 5.44), (-0.2, 0, wafer, 5.6)):
        v.prism(layer(z0, z1), wide, mat_, uv=3)
    at = R(-slope, 4, "Y")
    for s in (-1, 1):
        L.rbox(v, (long / 2 / cos(slope), s * 2.6, 0.02), (long / cos(slope) - 0.5, 0.28, 0.07), chocolate, r=0.03, matrix=at)
    count = int(long / 1.15)
    for i in range(count):
        v.box(((0.8 + i * (long - 1.2) / (count - 1)) / cos(slope), 0, 0.0), (0.18, 4.7, 0.06), batter_dark, matrix=at)
    for i in range(int(long / 4)):
        x = 2.4 + 3.8 * i
        spot(v, [(x - 0.7, -1.1), (x + 0.4, 0), (x - 0.7, 1.1), (x - 0.1, 1.1), (x + 1.0, 0), (x - 0.1, -1.1)][::-1], icing, high=0.05, matrix=at)
    for i, q in enumerate((0.5,) if long < 12 else (0.3, 0.72)):
        macarons(v, long * q, 0, CLOTH, up * q - 0.95, (lemon, mint, icing_light, orange_light)[i:] + (icing,), r=2.0)
    static(name, v, c)


def table_knife(v, mat=silver, handle=teal, thick=0.2, wide=4.4, rise=0.05):
    """Lies along x: the handle from 0 to 8.6, the point at 25"""
    w = wide / 2
    outline = [(8.4, -w * 0.62), (9.6, -w * 0.95), (22.4, -w), (24.0, -w * 0.8), (24.8, -w * 0.3), (25.0, w * 0.4), (24.6, w * 0.85), (23.6, w), (9.6, w * 0.95), (8.4, w * 0.62)]
    v.loft([[(*p, 0) for p in outline], [(*p, thick * 0.4) for p in outline], [(*p, thick) for p in L.inset(outline, 0.22)]], mat)
    grip = fillet([(-0.6, -w * 0.8), (8.8, -w * 0.62), (8.8, w * 0.62), (-0.6, w * 0.8)], [1.2, 0.3, 0.3, 1.2], 25)
    v.loft([[(*p, 0) for p in grip], [(*p, thick * 0.6) for p in grip], [(*p, thick + rise) for p in L.inset(grip, 0.2)]], handle)
    L.rbox(v, (8.8, 0, thick / 2), (0.6, wide * 0.72, thick + 3 * rise), brass, r=0.06)
    for x in (1.6, 4.2, 6.8):
        v.lathe([(0.34, 0), (0.34, thick + 1.6 * rise), (0.26, thick + 2 * rise)], brass, n=10, matrix=T((x, 0, 0)))


def knife():
    v, c = Mesh(), Mesh()
    table_knife(v, thick=0.3, rise=0.005)
    spot(v, blob(21.4, 0.4, 2.2, 1.1, 40), butter, 0.3, high=0.05)
    for i in range(3):
        L.rbox(v, (12.5 + 2.6 * i, 0, 0.3), (1.5, 0.16, 0.03), shine, r=0.01, matrix=M())
    low = [(-0.6, -1.7), (8.6, -1.5), (9.6, -2.15), (22.4, -2.2), (25.0, -0.8), (25.0, 1.0), (23.6, 2.2), (9.6, 2.15), (8.6, 1.5), (-0.6, 1.7)]
    c.loft([[(*p, 0) for p in low], [(*p, 0.15) for p in low], [(*p, 0.3) for p in L.inset(low, 0.25)]], silver)
    static("Knife", v, c)


# ---------------------------------------------------------------- the rest of the table


def teapot():
    v = Mesh()
    v.lathe([(4.6, 0), (4.9, 0.4), (4.4, 0.8), (6.6, 2.4), (7.9, 5.0), (7.8, 7.4), (6.4, 9.8), (4.2, 11.2), (4.0, 11.6)], [blue, china, china, china, china, china, china, blue, china, china], n=32)
    L.revolve(v, [(7.9, 4.6), (7.96, 4.6), (8.02, 6.1), (7.86, 7.5), (7.75, 7.5)], ornament, 32, polar=(14, 3.0))
    v.lathe([(4.5, 11.45), (4.4, 11.75), (3.4, 12.6), (1.6, 13.2), (0.7, 13.4)], [blue, china, blue_light, china, china, china], n=28)
    v.ball((0, 0, 14.0), 0.95, blue, n=14)
    v.tube([(6.6, 0, 4.0), (9.0, 0, 5.0), (10.4, 0, 7.4), (11.2, 0, 9.6), (12.6, 0, 10.8)], [1.9, 1.5, 1.05, 0.85, 0.95], china, n=16)
    v.lathe([(0.95, -0.12), (1.08, 0), (0.95, 0.14)], blue, n=16, matrix=T((12.55, 0, 10.75)) @ R(radians(50), 4, "Y"))
    v.tube([(-6.4, 0, 9.4), (-9.0, 0, 10.4), (-11.2, 0, 9.0), (-11.4, 0, 6.2), (-9.6, 0, 3.8), (-7.0, 0, 3.4)], [0.6, 0.75, 0.8, 0.8, 0.7, 0.55], blue, n=12)
    for i, (x, y, z, r) in enumerate(((13.4, 0, 12.6, 0.9), (14.2, 0.3, 14.6, 1.35), (13.6, -0.3, 17.2, 1.8), (14.8, 0.4, 20.4, 2.3), (14.0, 0, 24.2, 2.8))):
        v.ball((x, y, z), r, steam, n=9, scale=(1, 0.9, 1.25))
    static("Teapot", v)


def mills():
    v = Mesh()
    for x, y, body, top, sign in ((0, 0, wood_dark, brass, "P"), (7.6, -2.4, wood_light, silver, "S")):
        at = T((x, y, 0))
        v.lathe([(2.6, 0), (2.8, 0.4), (2.7, 1.4), (2.1, 2.0), (2.4, 2.6), (1.7, 5.0), (1.5, 7.4), (2.1, 9.4), (2.3, 10.2), (2.3, 10.5), (2.35, 10.55), (2.35, 11.0), (2.1, 11.05), (2.4, 12.2), (2.2, 13.6), (1.3, 14.6), (0.5, 14.8)],
                [top, body, body, top, body, body, body, body, body, body, top, top, body, body, body, body, body, body], n=18, uv=5, matrix=at)
        v.ball((x, y, 15.2), 0.6, top, n=12)
        L.letters(v, sign, 1.8, 0.2, top, matrix=standing(x, y, 12.4, 235, 2.32))
    for i, a, p in kit.around(9, 4.6):
        v.ball((p[0] + 1, p[1] - 1, 0.22), 0.26, black if i % 2 else white, n=6)
    static("Mills", v)


def candles():
    v = Mesh()
    candle(v, 0, 0, 0, 1.25, 19)
    candle(v, 6.2, 3.0, 0, 1.15, 14.5)
    candle(v, -6.0, 3.4, 0, 1.15, 12)
    static("Candles", v)


def wineglass():
    v = Mesh()
    v.lathe([(4.2, 0), (4.3, 0.15), (1.2, 0.6), (0.42, 1.2), (0.36, 5.6), (0.8, 6.4), (3.0, 7.6), (4.5, 10.0), (4.7, 12.4), (4.0, 16.0), (3.9, 16.05), (3.85, 15.9)], glass, n=24)
    v.lathe([(0.7, 6.6), (2.85, 7.75), (4.32, 10.0), (4.42, 11.2)], wine, n=24)
    L.revolve(v, [(3.88, 15.95), (4.02, 15.95), (4.02, 16.1), (3.88, 16.1)], shine, 24)
    static("WineGlass", v)


def fruit():
    v = Mesh()
    v.lathe([(4.6, 0), (4.8, 0.4), (3.4, 1.0), (4.0, 1.6), (7.6, 3.2), (9.4, 5.6), (9.6, 5.9), (9.2, 5.9), (7.2, 4.0), (0.1, 3.4)], [blue, china, china, china, ornament, blue, china, china, china, china, china], n=30)
    for x, y, z, r, what in ((-4.4, -3.0, 6.0, 2.9, red), (1.6, -5.0, 6.0, 2.7, orange), (5.4, 0.4, 6.0, 2.8, green_light), (0.4, 1.0, 7.0, 3.0, red), (-3.6, 3.8, 6.0, 2.7, orange), (2.6, 4.8, 6.0, 2.6, lemon)):
        if what in (orange, lemon):
            v.ball((x, y, z), r, what, n=14, scale=(1, 1, 0.95 if what == orange else 1.15))
            v.ball((x, y, z + r * (0.95 if what == orange else 1.15)), 0.22, green, n=6)
        else:
            v.lathe([(0.3 * r, -0.86 * r), (0.62 * r, -0.92 * r), (0.95 * r, -0.4 * r), (1.02 * r, 0.2 * r), (0.85 * r, 0.72 * r), (0.45 * r, 0.9 * r), (0.08 * r, 0.66 * r)], what, n=20, matrix=T((x, y, z)))
            v.tube([(x, y, z + 0.66 * r), (x + 0.1, y, z + 1.0 * r), (x + 0.4, y + 0.1, z + 1.28 * r)], 0.13, wood_dark, n=5)
            leaf(v, x + 0.2, y, z + 1.0 * r, x, 1.8)
    for i in range(3):  # bananas
        line = [(-7.4 + 0.5 * i + 0.4 * j, -5.8 + 1.7 * j, 6.6 + 2.6 * sin(pi * j / 7) + 0.2 * i) for j in range(8)]
        v.tube([(x + i * 1.1, y, z) for x, y, z in line], [0.25, 0.7, 0.95, 1.05, 1.05, 0.95, 0.65, 0.22], lemon, n=6)
    for layer, (count, spread, z) in enumerate(((7, 1.4, 5.6), (6, 1.2, 4.6), (3, 0.6, 3.7))):
        for i, a, p in kit.around(count, spread, layer):
            v.ball((8.6 + p[0], -4.0 + p[1], z), 0.8, grape, n=8)
    static("Fruit", v)


def setting():
    """A place at the table: plate, napkin and cutlery, seen from above with the guest at -y"""
    v = Mesh()
    dish(v, 0, 0, 0.12, 9.6, high=1.0)
    dish(v, 0, 0, 0.6, 6.4, rim=blue, high=0.8, n=24)
    spot(v, L.rounded((7.6, 17), 0.6, 2, -15.2, 0), linen, high=0.12)
    spot(v, L.rounded((7.0, 16.4), 0.4, 2, -15.2, 0), hem, high=0.15)
    spot(v, L.rounded((6.6, 16.0), 0.4, 2, -15.2, 0), linen, high=0.18)
    small_fork, small_knife = Mesh(), Mesh()
    cutlery_fork(small_fork, 0.5)
    join(v, small_fork, T((-15.2, 7.0, 0.5)) @ R(radians(90), 4, "Z") @ M.Diagonal((0.56, 0.8, 0.8, 1)))
    table_knife(small_knife, silver, wood_dark, 0.35, 3.0)
    join(v, small_knife, T((13.0, -8.4, 0.05)) @ R(radians(90), 4, "Z") @ M.Diagonal((0.66, 0.8, 1, 1)))
    join(v, spoon(), T((17.0, -8.4, 0.1)) @ R(radians(90), 4, "Z") @ M.Diagonal((0.66, 0.72, 0.8, 1)))
    static("Setting", v)


def spoon():
    m = Mesh()
    stations = ((-0.2, 0.5), (1.0, 0.95), (3, 0.8), (6, 0.5), (14, 0.42), (15.5, 0.6), (16.5, 1.3), (18.5, 2.3), (21, 2.5), (23.2, 1.9), (24.4, 0.8))
    m.loft([[(x, -w, 0.25), (x, -w * 0.7, 0), (x, w * 0.7, 0), (x, w, 0.25), (x, w * 0.8, 0.4 if x < 16 else 0.2), (x, -w * 0.8, 0.4 if x < 16 else 0.2)] for x, w in stations], silver)
    return m


def join(m, other, matrix):
    """Adds all of another mesh"""
    other.bm.verts.index_update()
    by = {}
    names = [other.materials[f.material_index] for f in other.bm.faces]
    verts = [tuple(p.co) for p in other.bm.verts]
    faces = [tuple(p.index for p in f.verts) for f in other.bm.faces]
    given = [[tuple(l[other.uv].uv) for l in f.loops] for f in other.bm.faces]
    new = [m.bm.verts.new(matrix @ Vector(p)) for p in verts]
    for f, name, uv in zip(faces, names, given):
        face = m.bm.faces.new([new[i] for i in f])
        if name not in m.materials:
            m.materials.append(name)
        face.material_index, face.smooth = m.materials.index(name), True
        for loop, q in zip(face.loops, uv):
            loop[m.uv].uv = q
    other.bm.free()


def egg():
    v = Mesh()
    v.lathe([(3.0, 0), (3.1, 0.35), (1.6, 0.9), (0.8, 1.8), (1.4, 2.8), (3.0, 4.0), (3.4, 5.6), (3.25, 5.7), (2.9, 5.0)], [teal, white, teal, teal, teal, white, teal, teal, teal, teal], n=22)
    v.lathe([(1.6, 3.4), (2.8, 5.0), (3.05, 6.4), (2.75, 7.8), (2.6, 7.95)], eggshell, n=26, wave=lambda i, a, r, z: (r, z + (0.22 * (1 if round(a / 2 / pi * 26) % 2 else -1) if i >= 3 else 0)))
    v.lathe([(2.4, 7.6), (2.35, 7.75), (1.5, 7.8), (1.2, 8.05), (0.2, 8.15)], [white, white, white, butter, orange_light, butter, orange_light], n=22)
    v.lathe([(2.75, 0.1), (2.7, 0.4), (2.3, 1.5), (1.4, 2.4), (0.2, 2.7)], eggshell, n=22, matrix=T((5.4, -3.4, 0)) @ R(radians(14), 4, "X"))
    static("Egg", v)


def cup():
    v = Mesh()
    dish(v, 0, 0, 0, 6.6, high=0.9)
    v.lathe([(2.4, 0.3), (2.5, 0.6), (3.6, 1.6), (4.3, 3.6), (4.5, 5.6), (4.55, 5.75), (4.3, 5.7), (4.15, 5.0), (0.1, 5.05)], [china, china, china, ornament, blue, china, china, china, chocolate, chocolate], n=28)
    v.tube([(4.2, 0, 4.8), (6.2, 0, 5.0), (6.9, 0, 3.8), (6.0, 0, 2.5), (3.9, 0, 2.2)], 0.36, blue, n=8)
    spot(v, blob(0.3, 0.2, 2.6, 2.2, 3), cream, 5.05, high=0.05)
    spot(v, blob(0.3, 0.2, 1.5, 1.2, 6), chocolate, 5.09, high=0.05)
    for x, y, z, r in ((0, 0.4, 7.4, 1.1), (0.7, 0, 9.4, 1.4), (-0.2, 0.2, 12.0, 1.8)):
        v.ball((x, y, z), r, steam, n=8, scale=(1, 0.9, 1.3))
    for x, y, a in ((-5.4, -5.2, 20), (-7.4, -3.8, 50), (-6.4, -4.4, 5)):
        L.rbox(v, (0, 0, 0.85 if a != 5 else 2.45), (1.6, 1.6, 1.6), white, r=0.16, matrix=T((x, y, 0)) @ R(radians(a), 4, "Z"))
    static("Cup", v)


def croissants():
    v = Mesh()
    dish(v, 0, 0, 0, 8.6, rim=teal, high=1.1)
    spot(v, L.rounded((10, 10), 0.4, 2), hem, 0.35, high=0.12)
    for x, y, z, turn in ((-3.4, -2.4, 1.9, 20), (3.4, -2.6, 1.9, 150), (0, 3.6, 1.9, 260), (0.2, -0.2, 3.9, 60)):
        at = T((x, y, z - 0.1)) @ R(radians(turn), 4, "Z")
        points, radii = [], []
        for j in range(16):
            a = radians(-105 + 210 * j / 15)
            points.append((3.0 * cos(a) - 1.2, 3.4 * sin(a), 0))
            bulk = 1.65 * (1 - abs(j - 7.5) / 8.6) ** 0.7
            radii.append(bulk * (1.0 if j % 3 else 0.8) + 0.08)
        v.tube(points, radii, batter if turn != 60 else crust, n=8, matrix=at)
    static("Croissants", v)


def dressing(put):
    z = CLOTH
    for name, x, y, turn in (("Teapot", -13, 54, 0), ("Candles", 13, 53, 0), ("WineGlass", 39, 52, 0), ("WineGlass", -33, 55, 0), ("Mills", 53, 25, 0), ("Fruit", -54, 9, 0),
                             ("Setting", 20, -53.5, 0), ("Egg", -20, -51, 0), ("Egg", -60, -21, 100), ("Cup", 57.5, -46, 30), ("Croissants", -48, -53, 0), ("Candles", -58, 28, 80)):
        put(name, x, y, z, turn=turn, solid=False)


# ---------------------------------------------------------------- the arena


def layout():
    a = k.arena(deep=DEEP)

    def put(name, *args, **kw):
        a.put("Turntables_" + name, *args, **kw)
    for name in ("Table", "Board", "Waffle", "Marble", "Platter", "Pancakes", "Bridge"):
        put(name, 0, 0)
    put("Toast", *TOAST)
    for name, edge in PIN_ENDS.items():
        put(name, edge, PIN[1], turn=0 if edge > PIN[0] else 180)
    put("Cake", *CAKE)
    for name, x, y, turn, _ in RAMPS:
        put(name, x, y, 0.008, turn=turn)
    (x0, y0), (x1, y1) = KNIFE
    put("Knife", x0, y0, 0.01 - 0.3, turn=degrees(atan2(y1 - y0, x1 - x0)))
    dressing(put)

    for x, y, z in ((-12.5, -30.0, 0), (9.5, -31.0, 0), (PANCAKE[0], -34.0, 0), (36.0, -7.5, 0), (37.5, 9.0, 0), (9.0, 30.0, 0), (-11.5, 25.0, 0),
                    (-31.5, 6.0, 0), (-23.5, -6.5, 0), (-44.0, -33.0, 0), (CAKE[0] + 1.0, CAKE[1] - 5.9, CAKE_TOP)):
        a.goal(x, y, z)
    for x, y, t in ((-16.0, -23.5, 60), (-9.0, -19.0, 90), (9.0, -19.0, 90), (16.0, -23.5, 120),
                    (-36.5, 0.0, 0), (-32.0, -9.0, 30), (-32.0, 9.0, -30), (-22.6, 9.0, -60),
                    (45.0, 4.0, 180), (45.0, -4.0, 180), (31.0, -13.5, 135), (38.5, -13.0, 135),
                    (-14.0, 32.0, -60), (-6.0, 35.5, -90), (3.0, 36.0, -90), (11.5, 34.5, -110)):
        a.spawn(x, y, t)

    warm, candle, cool = (1.0, 0.84, 0.64), (1.0, 0.66, 0.34), (0.75, 0.86, 1.0)
    for x, y, z, color, bright, radius in (
            (0, 0, 14, warm, 10, 38), (0, -28, 13, warm, 11, 38), (-27, 0, 12, warm, 11, 36), (33, 2, 13, warm, 11, 38), (0, 27, 13, warm, 11, 38),
            (32, 27, 12, candle, 9, 34), (-41, 34, 14, candle, 10, 36), (41, -31, 12, candle, 10, 36), (-42, -31, 12, candle, 10, 36),
            (58, 50, 14, candle, 12, 45), (-20, 62, 14, candle, 12, 45), (-68, 4, 12, warm, 10, 42), (70, -8, 12, warm, 10, 42), (0, -62, 10, warm, 10, 42),
            (-20, 14, -4, cool, 6, 30), (20, -18, -4, cool, 6, 30)):
        a.light(x, y, z, color, bright, radius)

    y = HINGE[1]
    parts = [
        dict(type="turntable", model="sumo_dinner_susan", position=kit.world(0, 0), startAngle=0, speedStart=0.2, speedEnd=0.36, speedUpTime=120, reach=13, deck=True,
             things=[[0, 0, 3.1], *([round(7.4 * cos(radians(a)), 2), round(7.4 * sin(radians(a)), 2), 1.8] for a in (20, 140, 260))]),
        dict(type="turntable", model="sumo_dinner_pizza", position=kit.world(*PIZZA), startAngle=0, speedStart=-0.24, speedEnd=-0.42, speedUpTime=120, reach=10.4),
        dict(type="roll", model="sumo_dinner_pin", position=kit.world(*PIN, kit.drum_rise(PIN_R) - PIN_R), heading=0, startAngle=0, speedStart=0.25, speedEnd=0.4, speedUpTime=120, reach=10),
        dict(type="snap", model="sumo_dinner_cleaver", position=kit.world(*HINGE), heading=0, **{"from": 44, "to": 0}, windup=6, phase=0, wait=3.0, warn=1.2, out=1.8, hold=0.8, back=2.2, warnSound="creak",
             hitSound="bite", reach=15, crush={"from": kit.world(-0.9, y + CHOP[0], -0.5), "to": kit.world(0.9, y + CHOP[1], 1.8)}),
        dict(type="punch", model="sumo_dinner_fork", position=kit.world(*FORK, 0.95), heading=180, travel=FORK_OUT, windup=0.5, wait=3.0, warn=1.2, out=1.35, hold=0.4, back=2.6, phase=3.5, warnSound="bell",
             hitSound="punch", reach=9),
    ]
    k.save(a, parts, safezone=35, environment={"theme": "night"})


for make in (susan, pizza, pin, cleaver, fork, table, board, waffle, marble_board, platter, pancakes, bridge, toast, cake, knife, teapot, mills, candles, wineglass, fruit, setting, egg, cup, croissants):
    make()
for name, _, _, _, long in RAMPS:
    ramp(name, long)
layout()
