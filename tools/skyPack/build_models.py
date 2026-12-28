"""Builds the Sky pack models and exports them as .dae for BeamNG.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/skyPack/build_models.py [-- <model or arena name> ...]
Without names it builds everything. Names are the keys of BUILDS and GROUPS at the bottom, the groups can run at the same time.

Everything you drive on has its origin on the driving surface (z = 0), props stand on z = 0.
Collision meshes keep their materials: those decide the grip.
"""
import random
import sys
from math import cos, pi, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402

import sky_shapes as S  # noqa: E402
import meshes  # noqa: E402
from build_models import both, revolve, strand, wobble  # noqa: E402  of the Halloween pack
from meshes import R, T, Mesh, around, export  # noqa: E402

meshes.OUT = Path(__file__).resolve().parents[2] / "Client/art/SkyPackAssets"
meshes.OUT.mkdir(parents=True, exist_ok=True)


def platform(m, c, shape, profile, bands, top, picture=False, thick=0.6, n=96, uv=6, rough=0.0, seed=1):
    """A floating platform. profile: (part of the full size, z) from the bottom up to z = -thick, bands: their materials.
    picture: the top material is one picture over the whole platform. rough: how uneven the underside is"""
    bump = wobble(seed)

    def wave(k, a, r, z):
        uneven = rough if k < len(profile) - 1 else 0
        return r * S.reach(shape, a) * (1 + uneven * bump(a, z)), z + 5 * uneven * bump(a + 1, z)
    both(m, c, "lathe", profile, [*bands, bands[0], bands[-1]], n=n, wave=wave, uv=uv)
    plate = [(1, -thick), (1, -0.12), (0.997, 0)]
    m.lathe(plate, top, n=n, wave=lambda k, a, r, z: (r * S.reach(shape, a), z), uv=uv, disc=shape[:2] if picture else None)
    c.lathe(plate, top, n=n, wave=lambda k, a, r, z: (r * S.reach(shape, a), z))


ROCK = [(0.06, -1.0), (0.32, -0.74), (0.62, -0.42), (0.88, -0.2), (0.99, -0.09)]


def floating_rock(name, shape, deep, top, picture=False, seed=1, band="sk_gold"):
    m, c = Mesh(), Mesh()
    profile = [(r, z * deep) for r, z in ROCK] + [(1.0, -1.1), (1.0, -0.6)]
    platform(m, c, shape, profile, ["sk_rock"] * 5 + [band], top, picture, rough=0.09, seed=seed)
    export(name, m, c)


# ---------------------------------------------------------------- EventHorizon

def horizon():
    """A ring around nothing: you can fall off the outside and into the middle"""
    m, c = Mesh(), Mesh()
    near, far = S.HOLE, S.RING
    loop = [(near, 0), (far, 0), (far, -0.6), (far, -1.5), (far - 4, -4), (far - 11, -8), (far - 12, -8.2), (near + 12, -8.2), (near + 11, -8), (near + 4, -4), (near, -1.5), (near, -0.6)]
    h = "sk_hull"
    revolve(m, loop, ["sk_deck", "sk_cyan", h, h, h, "sk_violet", h, "sk_violet", h, h, h, "sk_amber"], n=128, uv=8)
    revolve(c, loop, "sk_deck", n=72, uv=8)
    for r, mat in ((near + 1.2, "sk_amber"), (22, "sk_violet"), (38, "sk_violet"), (far - 1.2, "sk_cyan")):  # orbits, 1.5 cm above the deck
        revolve(m, [(r, -0.1), (r + 0.35, -0.1), (r + 0.35, 0.015), (r, 0.015)], mat, n=128)
    for i in range(9):  # ribs around the underside
        a = 2 * pi * (i + 0.5) / 9
        m.tube([(r * cos(a), r * sin(a), z) for r, z in ((far - 0.8, -1.8), (far - 5, -5.4), (30, -9.3), (near + 5, -5.4), (near + 0.8, -1.8))], [0.5, 1.0, 1.4, 1.0, 0.5], h, n=8)
    export("skHorizon", m, c)


def black_hole():
    """Sits below the hole of the ring, with rings of light around it"""
    m = Mesh()
    m.ball((0, 0, 0), 9, "sk_dark", n=40)
    pick = random.Random(17)
    r = 10.5
    revolve(m, [(9.6, -0.3), (10.4, -0.3), (10.4, 0.3), (9.6, 0.3)], "sk_white", n=96)
    for i in range(17):
        wide = pick.uniform(1.2, 4.2)
        mat = "sk_white" if i < 2 else "sk_amber" if i < 6 else "sk_magenta" if i < 11 else "sk_violet"
        tilt, turn = 0.022 * pick.uniform(-1, 1), pick.random() * 6.3
        revolve(m, [(r, -0.12), (r + wide, -0.12), (r + wide, 0.12), (r, 0.12)], mat, n=96, wave=lambda j, a, q, z, k=tilt, b=turn: (q, z + k * q * cos(a - b)))
        r += wide + pick.uniform(0.8, 2.6)
    export("skBlackHole", m)


def stars():
    """Points of light all around, the hall of the dojo has no sky"""
    m, pick = Mesh(), random.Random(64)
    for i in range(420):
        a, z = pick.random() * 2 * pi, -24 + 108 * pick.random()
        r, size = pick.uniform(88, 126), 0.12 + 0.4 * pick.random() ** 3
        x, y = r * cos(a), r * sin(a)
        verts = [(x + size, y, z), (x, y + size, z), (x - size, y, z), (x, y - size, z), (x, y, z + size * 1.6), (x, y, z - size * 1.6)]
        faces = [(k, (k + 1) % 4, 4) for k in range(4)] + [((k + 1) % 4, k, 5) for k in range(4)]
        m.add(verts, faces, ("sk_white", "sk_white", "sk_cyan", "sk_amber")[i % 4])
    export("skStars", m)


def planet():
    m = Mesh()
    m.lathe([(max(0.02, sin(pi * i / 24)) * 20, -cos(pi * i / 24) * 20) for i in range(25)], "sk_planet", n=48, uv=40)
    for near, far, mat in ((25, 30, "sk_violet"), (31, 34, "sk_cyan"), (35, 35.7, "sk_white")):
        revolve(m, [(near, -0.1), (far, -0.1), (far, 0.1), (near, 0.1)], mat, n=72)
    export("skPlanet", m)


def crystal():
    m, pick = Mesh(), random.Random(3)
    for i, a, (x, y) in around(5, 1.7):
        h = pick.uniform(4, 7)
        lean = T((x, y, 0)) @ R(0.32, 4, (-y, x, 0))
        m.lathe([(0.05, -h * 0.7), (1.1, -h * 0.1), (0.9, h * 0.5), (0.03, h)], ("sk_cyan", "sk_violet")[i % 2], n=6, matrix=lean)
    m.lathe([(0.05, -7), (1.7, -1), (1.4, 5), (0.03, 10)], "sk_magenta", n=6)
    export("skCrystal", m)


# ---------------------------------------------------------------- RuneCircle

def monolith():
    """Marks the middle, cars bounce off it"""
    m, c = Mesh(), Mesh()
    m.lathe([(2.6, -0.3), (2.6, 0.5), (2.1, 0.8)], "sk_marble", n=3, uv=4)
    m.lathe([(1.9, 0.6), (1.5, 9), (0.05, 11.5)], "sk_rock", n=3, uv=5)
    for z in (2.5, 4.5, 6.5):
        r = 1.95 - 0.05 * z
        m.lathe([(r, z), (r, z + 0.3)], "sk_cyan", n=3)
    c.lathe([(2.6, -0.3), (2.3, 1), (1.4, 9)], "sk_rock", n=3)
    export("skMonolith", m, c)


def raised(name, shape):
    m, c = Mesh(), Mesh()
    platform(m, c, shape, [(0.80, -1.1), (0.97, -0.85), (1.0, -0.8), (1.0, -0.45)], ["sk_rock", "sk_gold", "sk_cyan"], "sk_tiles", thick=0.45, n=72)
    export(name, m, c)


def pillar(m, c, height, broken=True, radius=1.3):
    """Stands on z = 0"""
    m.box((0, 0, 0.35), (3.6, 3.6, 0.9), "sk_marble")
    groove = lambda k, a, r, z: (r * (1 - 0.05 * abs(sin(7 * a))), z + (1.3 * sin(a + 1) + 0.4 * sin(5 * a) if broken and k == 2 else 0))
    m.lathe([(radius, 0.7), (radius * 0.94, height * 0.6), (radius * 0.86, height)], "sk_marble", n=42, wave=groove, uv=4)
    if not broken:
        m.box((0, 0, height + 0.35), (3.4, 3.4, 0.8), "sk_marble")
    if c:
        c.lathe([(1.8, -0.2), (1.7, height)], "sk_marble", n=10)


def broken_pillar():
    m, c = Mesh(), Mesh()
    pillar(m, c, 7)
    export("skPillar", m, c)


def ruin():
    """A piece of an arcade on its own rock, for the background"""
    m = Mesh()
    bump = wobble(9)
    m.lathe([(0.5, -13), (4, -8), (9, -3), (11, -0.4), (10.6, 0)], ["sk_rock"] * 4 + ["sk_rock", "sk_grass"], n=40, wave=lambda k, a, r, z: (r * (1 + 0.14 * bump(a, z)), z), uv=6)
    for x in (-6, 0, 6):
        q = Mesh()
        pillar(q, None, 11, broken=False)
        q.bm.verts.ensure_lookup_table()
        index = {v: i for i, v in enumerate(q.bm.verts)}
        m.add([v.co.copy() for v in q.bm.verts], [[index[v] for v in f.verts] for f in q.bm.faces], "sk_marble", uv=4, matrix=T((x, 0, 0)))
        q.bm.free()
    m.box((-1.5, 0, 12.5), (13, 3, 1.5), "sk_marble", uv=4)
    export("skRuin", m)


# ---------------------------------------------------------------- CloudTemple

def shrine():
    """A roof on eight pillars, high enough to drive through"""
    m, c = Mesh(), Mesh()
    for x in (-10, 10):
        for y in (-15, -5, 5, 15):
            for mesh, n in ((m, 28), (c, 10)):
                mesh.lathe([(1.7, -0.2), (1.7, 0.6), (1.15, 0.8), (1.0, 8.2), (1.6, 8.8), (1.6, 9.2)], "sk_marble", n=n, matrix=T((x, y, 0)), uv=4)
    both(m, c, "box", (0, 0, 9.9), (25, 35, 1.6), "sk_marble", uv=5)
    both(m, c, "prism", [(-13.5, 10.6), (13.5, 10.6), (0, 16.5)], 37, "sk_roof", uv=5)
    for y in (-18.7, 18.7):
        m.lathe([(2.0, -0.2), (2.0, 0.2)], "sk_gold", n=32, matrix=T((0, y, 12.8)) @ R(pi / 2, 4, "X"))
    export("skShrine", m, c)


def cloud():
    m, pick = Mesh(), random.Random(12)
    for i in range(11):
        t = i / 10 * 2 - 1
        m.ball((t * 15, pick.uniform(-4, 4), pick.uniform(-1, 2)), 6.5 * (1 - 0.55 * t * t) * pick.uniform(0.85, 1.15), "sk_cloud", n=22, scale=(1.2, 1, 0.62))
    export("skCloud", m)


# ---------------------------------------------------------------- MoonlitFountain

def crescent(m, size, mat, matrix):
    """An upright moon, thin at its tips"""
    n = 28
    arc = [pi * (0.28 + 1.44 * i / n) for i in range(n + 1)]
    m.tube([(size * 0.78 * cos(a), 0, size * 0.78 * sin(a)) for a in arc], [0.03 + size * 0.27 * sin(pi * i / n) for i in range(n + 1)], mat, n=14, matrix=matrix)


def marble_island(name, radius, deep):
    m, c = Mesh(), Mesh()
    profile = [(0.04, -deep), (0.10, -deep * 0.72), (0.34, -deep * 0.44), (0.36, -deep * 0.40), (0.78, -deep * 0.17), (0.97, -1.5), (1.0, -1.1), (1.0, -0.6)]
    marble = "sk_marble"
    platform(m, c, (radius, radius, 2.0), profile, ["sk_gold", marble, "sk_silver", marble, marble, "sk_gold", "sk_cyan"], "sk_moon", True, n=80)
    export(name, m, c)


def fountain():
    """Two bowls under a crescent moon. The jets are only light and water, the foot is solid"""
    m, c = Mesh(), Mesh()
    m.lathe([(5.2, -0.2), (5.2, 0.7), (4.7, 0.9), (4.4, 0.6), (1.6, 0.55), (1.1, 1.4), (0.9, 4.2), (3.4, 5.6), (3.6, 6.1), (3.2, 6.0), (0.8, 5.4), (0.6, 8.6), (1.9, 9.5), (2.0, 9.9), (0.5, 9.6), (0.4, 11)], "sk_marble", n=48, uv=3)
    for r, z in ((5.0, 0.8), (3.5, 6.05), (1.95, 9.8)):
        revolve(m, [(r - 0.22, z - 0.1), (r + 0.25, z - 0.1), (r + 0.25, z + 0.18), (r - 0.22, z + 0.18)], "sk_gold", n=48)
    crescent(m, 3.4, "sk_silver", T((0, 0, 13.6)))
    for i, a, (x, y) in around(10, 1.0):
        for near, far, top, low, thin in ((1.8, 3.1, 11.0, 6.1, 0.14), (3.3, 4.6, 7.3, 0.8, 0.2)):
            path = [(near + (far - near) * t / 8, top - (top - low) * max(0, t / 8 * 1.25 - 0.25) ** 2 - (0.8 * (1 - t / 2) if t < 2 else 0)) for t in range(9)]
            m.tube([(x * r, y * r, z) for r, z in path], thin, "sk_water", n=6)
    c.lathe([(5.3, -0.2), (5.2, 0.9), (2.4, 5), (2.4, 12)], "sk_marble", n=20)
    export("skFountain", m, c)


def waterfall():
    """Falls from the edge of an island at the origin, along +x"""
    m = Mesh()
    path = [(-0.1, -0.8), (0.8, -1.4), (1.5, -4), (1.9, -9), (2.1, -16), (2.2, -22)]
    m.loft([[(x - 0.12, -w, z), (x + 0.12, -w * 0.5, z), (x + 0.2, 0, z), (x + 0.12, w * 0.5, z), (x - 0.12, w, z), (x - 0.12, 0, z)]
            for (x, z), w in zip(path, (2.2, 2.2, 2.0, 1.7, 1.3, 0.6))], "sk_water", uv=4)
    export("skWaterfall", m)


def hanging_moon():
    m = Mesh()
    crescent(m, 3.4, "sk_silver", T((0, 0, 0)))
    export("skHangingMoon", m)


# ---------------------------------------------------------------- everything

def bridge(name, length, rise, deck, rail, width=6.4):
    return lambda: strand("sk" + name, length, rise, width, deck, rail=rail, thick=0.6)


PAD_GAP = S.PAD_AT - S.PAD - S.BASIN
GROUPS = {
    "EventHorizon": {
        "skHorizon": horizon, "skBlackHole": black_hole, "skStars": stars, "skPlanet": planet, "skCrystal": crystal,
        "skMoon": lambda: floating_rock("skMoon", (S.MOON, S.MOON, 2.0), 13, "sk_crater", seed=8, band="sk_violet"),
        **{f"skMoonLink{k}": bridge(f"MoonLink{k}", S.MOON_LINK, up, "sk_deck", "sk_violet") for k, up in enumerate(S.MOON_UP)}},
    "RuneCircle": {
        "skGround": lambda: floating_rock("skGround", S.GROUND, 27, "sk_rune", True, seed=5),
        "skStep": lambda: raised("skStep", S.STEP), "skMonolith": monolith, "skPillar": broken_pillar, "skRuin": ruin,
        **{f"skRamp{k}": bridge(f"Ramp{k}", length, S.STEP_UP[k], "sk_tiles", "sk_cyan", 8.0) for k, length in enumerate(S.RAMPS)},
        **{f"skStepLink{k}": bridge(f"StepLink{k}", S.STEP_LINK, S.STEP_UP[b] - S.STEP_UP[a], "sk_tiles", "sk_cyan") for k, (a, b) in enumerate(S.STEP_LINKS)}},
    "CloudTemple": {
        "skPlaza": lambda: floating_rock("skPlaza", S.PLAZA, 22, "sk_tiles", seed=2),
        "skTerrace": lambda: floating_rock("skTerrace", S.TERRACE, 20, "sk_tiles", seed=3),
        "skRound": lambda: floating_rock("skRound", S.ROUND, 15, "sk_tiles", seed=4),
        "skCorner": lambda: floating_rock("skCorner", S.CORNER, 14, "sk_grass", seed=6),
        "skShrine": shrine, "skCloud": cloud,
        **{"sk" + S.link_name(*l): bridge(S.link_name(*l), *l, "sk_tiles", "sk_gold") for l in sorted({l[4:] for l in S.TEMPLE_LINKS})}},
    "MoonlitFountain": {
        "skBasin": lambda: marble_island("skBasin", S.BASIN, 26), "skPad": lambda: marble_island("skPad", S.PAD, 17),
        "skFountain": fountain, "skWaterfall": waterfall, "skHangingMoon": hanging_moon,
        "skSpokeFlat": bridge("SpokeFlat", PAD_GAP + 2 * S.TUCK, 0, "sk_marble", "sk_silver"),
        "skSpokeUp": bridge("SpokeUp", PAD_GAP + 2 * S.TUCK, S.PAD_UP, "sk_marble", "sk_silver"),
        "skArc": bridge("Arc", S.PAD_AT - 2 * S.PAD + 2 * S.TUCK, S.PAD_UP, "sk_marble", "sk_cyan")},
}
BUILDS = {name: build for group in GROUPS.values() for name, build in group.items()}

if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for name in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(GROUPS):
        for build in GROUPS[name].values() if name in GROUPS else [BUILDS[name]]:
            build()
