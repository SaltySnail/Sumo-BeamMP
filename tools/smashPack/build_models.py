"""Builds the Smash pack models and exports them as .dae for BeamNG. All shapes are our own.

Run from the repo root (needs Blender 3.x or 4.x, Blender 5 has no Collada export):
blender -b --factory-startup --python tools/smashPack/build_models.py [-- <model or arena name> ...]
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

import smash_shapes as S  # noqa: E402
import meshes  # noqa: E402
from build_models import both, revolve, strand, wobble  # noqa: E402  of the Halloween pack
from meshes import R, T, Mesh, around, export  # noqa: E402

meshes.OUT = Path(__file__).resolve().parents[2] / "Client/art/SmashPackAssets"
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


def floating_rock(name, shape, deep, top, picture=False, seed=1, band="sm_gold"):
    m, c = Mesh(), Mesh()
    profile = [(r, z * deep) for r, z in ROCK] + [(1.0, -1.1), (1.0, -0.6)]
    platform(m, c, shape, profile, ["sm_rock"] * 5 + [band], top, picture, rough=0.09, seed=seed)
    export(name, m, c)


# ---------------------------------------------------------------- FinalDestination

def final():
    m, c = Mesh(), Mesh()
    profile = [(0.03, -27), (0.08, -21), (0.16, -16), (0.17, -15.4), (0.34, -11.5), (0.35, -10.9), (0.62, -6.6), (0.63, -6.1), (0.90, -2.9), (1.0, -1.5), (1.0, -1.1), (1.0, -0.6)]
    h = "sm_hull"
    platform(m, c, S.FINAL, profile, ["sm_cyan", h, "sm_cyan", h, "sm_violet", h, "sm_magenta", h, h, "sm_cyan", h], "sm_final", True, n=128)
    for i in range(14):  # fins that hold the hull together
        a = 2 * pi * (i + 0.5) / 14
        r = S.reach(S.FINAL, a)
        path = [(0.97, -1.9), (0.86, -5.2), (0.62, -9.0), (0.40, -13.5), (0.26, -20), (0.22, -24)]
        m.tube([(k * r * cos(a), k * r * sin(a), z) for k, z in path], [0.7, 1.2, 1.3, 1.0, 0.6, 0.05], h, n=8)
    export("smFinal", m, c)


def vortex():
    """A galaxy to look down on: arms of light around a bright core, open in between"""
    m = Mesh()
    m.ball((0, 0, 0), 9, "sm_white", n=32, scale=(1, 1, 0.35))
    for arm in range(6):
        mat, n = ("sm_cyan", "sm_violet", "sm_magenta")[arm % 3], 90
        for wide, lift, turn in ((1.0, 0.0, 0.0), (0.35, 1.2, 0.22)):
            rings = []
            for i in range(n + 1):
                t = i / n
                a, r = 2 * pi * arm / 6 + turn + 3.6 * t ** 0.7, 7 + 108 * t
                half = wide * (0.4 + 7 * sin(pi * min(1, t * 1.05)) ** 0.8 * (1 - 0.5 * t)) if t < 0.95 else wide * 0.3
                z = lift + 1.5 * sin(5 * t + arm)
                rings.append([((r + d) * cos(a), (r + d) * sin(a), z + e) for d, e in ((-half, 0), (0, -0.25), (half, 0), (0, 0.25))])
            m.loft(rings, mat)
    export("smVortex", m)


def stars():
    """Points of light all around, the hall of the dojo has no sky"""
    m, pick = Mesh(), random.Random(64)
    for i in range(420):
        a, z = pick.random() * 2 * pi, -24 + 108 * pick.random()
        r, size = pick.uniform(88, 126), 0.12 + 0.4 * pick.random() ** 3
        x, y = r * cos(a), r * sin(a)
        verts = [(x + size, y, z), (x, y + size, z), (x - size, y, z), (x, y - size, z), (x, y, z + size * 1.6), (x, y, z - size * 1.6)]
        faces = [(k, (k + 1) % 4, 4) for k in range(4)] + [((k + 1) % 4, k, 5) for k in range(4)]
        m.add(verts, faces, ("sm_white", "sm_white", "sm_cyan", "sm_amber")[i % 4])
    export("smStars", m)


def planet():
    m = Mesh()
    m.lathe([(max(0.02, sin(pi * i / 24)) * 20, -cos(pi * i / 24) * 20) for i in range(25)], "sm_planet", n=48, uv=40)
    for near, far, mat in ((25, 30, "sm_violet"), (31, 34, "sm_cyan"), (35, 35.7, "sm_white")):
        revolve(m, [(near, -0.1), (far, -0.1), (far, 0.1), (near, 0.1)], mat, n=72)
    export("smPlanet", m)


def crystal():
    m, pick = Mesh(), random.Random(3)
    for i, a, (x, y) in around(5, 1.7):
        h = pick.uniform(4, 7)
        lean = T((x, y, 0)) @ R(0.32, 4, (-y, x, 0))
        m.lathe([(0.05, -h * 0.7), (1.1, -h * 0.1), (0.9, h * 0.5), (0.03, h)], ("sm_cyan", "sm_violet")[i % 2], n=6, matrix=lean)
    m.lathe([(0.05, -7), (1.7, -1), (1.4, 5), (0.03, 10)], "sm_magenta", n=6)
    export("smCrystal", m)


# ---------------------------------------------------------------- Battlefield

def raised(name, shape):
    m, c = Mesh(), Mesh()
    platform(m, c, shape, [(0.80, -1.1), (0.97, -0.85), (1.0, -0.8), (1.0, -0.45)], ["sm_rock", "sm_gold", "sm_cyan"], "sm_tiles", thick=0.45, n=72)
    export(name, m, c)


def pillar(m, c, height, broken=True, radius=1.3):
    """Stands on z = 0"""
    m.box((0, 0, 0.35), (3.6, 3.6, 0.9), "sm_marble")
    groove = lambda k, a, r, z: (r * (1 - 0.05 * abs(sin(7 * a))), z + (1.3 * sin(a + 1) + 0.4 * sin(5 * a) if broken and k == 2 else 0))
    m.lathe([(radius, 0.7), (radius * 0.94, height * 0.6), (radius * 0.86, height)], "sm_marble", n=42, wave=groove, uv=4)
    if not broken:
        m.box((0, 0, height + 0.35), (3.4, 3.4, 0.8), "sm_marble")
    if c:
        c.lathe([(1.8, -0.2), (1.7, height)], "sm_marble", n=10)


def broken_pillar():
    m, c = Mesh(), Mesh()
    pillar(m, c, 7)
    export("smPillar", m, c)


def ruin():
    """A piece of an arcade on its own rock, for the background"""
    m = Mesh()
    bump = wobble(9)
    m.lathe([(0.5, -13), (4, -8), (9, -3), (11, -0.4), (10.6, 0)], ["sm_rock"] * 4 + ["sm_rock", "sm_grass"], n=40, wave=lambda k, a, r, z: (r * (1 + 0.14 * bump(a, z)), z), uv=6)
    for x in (-6, 0, 6):
        q = Mesh()
        pillar(q, None, 11, broken=False)
        q.bm.verts.ensure_lookup_table()
        index = {v: i for i, v in enumerate(q.bm.verts)}
        m.add([v.co.copy() for v in q.bm.verts], [[index[v] for v in f.verts] for f in q.bm.faces], "sm_marble", uv=4, matrix=T((x, 0, 0)))
        q.bm.free()
    m.box((-1.5, 0, 12.5), (13, 3, 1.5), "sm_marble", uv=4)
    export("smRuin", m)


# ---------------------------------------------------------------- SkyTemple

def shrine():
    """A roof on eight pillars, high enough to drive through"""
    m, c = Mesh(), Mesh()
    for x in (-10, 10):
        for y in (-15, -5, 5, 15):
            for mesh, n in ((m, 28), (c, 10)):
                mesh.lathe([(1.7, -0.2), (1.7, 0.6), (1.15, 0.8), (1.0, 8.2), (1.6, 8.8), (1.6, 9.2)], "sm_marble", n=n, matrix=T((x, y, 0)), uv=4)
    both(m, c, "box", (0, 0, 9.9), (25, 35, 1.6), "sm_marble", uv=5)
    both(m, c, "prism", [(-13.5, 10.6), (13.5, 10.6), (0, 16.5)], 37, "sm_roof", uv=5)
    for y in (-18.7, 18.7):
        m.lathe([(2.0, -0.2), (2.0, 0.2)], "sm_gold", n=32, matrix=T((0, y, 12.8)) @ R(pi / 2, 4, "X"))
    export("smShrine", m, c)


def cloud():
    m, pick = Mesh(), random.Random(12)
    for i in range(11):
        t = i / 10 * 2 - 1
        m.ball((t * 15, pick.uniform(-4, 4), pick.uniform(-1, 2)), 6.5 * (1 - 0.55 * t * t) * pick.uniform(0.85, 1.15), "sm_cloud", n=22, scale=(1.2, 1, 0.62))
    export("smCloud", m)


# ---------------------------------------------------------------- StarFountain

def star_outline(long, short):
    return [((long if i % 2 == 0 else short) * cos(pi / 2 + pi * i / 5), (long if i % 2 == 0 else short) * sin(pi / 2 + pi * i / 5)) for i in range(10)]


def star_solid(m, size, thick, mat, matrix):
    """A thick star that stands upright, flat side along y"""
    outline = star_outline(size, size * 0.48)
    verts = [(x, 0, z) for x, z in outline] + [(0, -thick, 0), (0, thick, 0)]
    m.add(verts, [((i + 1) % 10, i, 10) for i in range(10)] + [(i, (i + 1) % 10, 11) for i in range(10)], mat, matrix=matrix)


def marble_island(name, radius, deep):
    m, c = Mesh(), Mesh()
    profile = [(0.04, -deep), (0.10, -deep * 0.72), (0.34, -deep * 0.44), (0.36, -deep * 0.40), (0.78, -deep * 0.17), (0.97, -1.5), (1.0, -1.1), (1.0, -0.6)]
    marble = "sm_marble"
    platform(m, c, (radius, radius, 2.0), profile, ["sm_gold", marble, "sm_amber", marble, marble, "sm_gold", "sm_violet"], "sm_star", True, n=80)
    export(name, m, c)


def fountain():
    """Two bowls under a star. The jets are only light and water, the foot is solid"""
    m, c = Mesh(), Mesh()
    m.lathe([(5.2, -0.2), (5.2, 0.7), (4.7, 0.9), (4.4, 0.6), (1.6, 0.55), (1.1, 1.4), (0.9, 4.2), (3.4, 5.6), (3.6, 6.1), (3.2, 6.0), (0.8, 5.4), (0.6, 8.6), (1.9, 9.5), (2.0, 9.9), (0.5, 9.6), (0.4, 11)], "sm_marble", n=48, uv=3)
    for r, z in ((5.0, 0.8), (3.5, 6.05), (1.95, 9.8)):
        revolve(m, [(r - 0.22, z - 0.1), (r + 0.25, z - 0.1), (r + 0.25, z + 0.18), (r - 0.22, z + 0.18)], "sm_gold", n=48)
    star_solid(m, 3.4, 0.9, "sm_amber", T((0, 0, 13.6)))
    for i, a, (x, y) in around(10, 1.0):
        for near, far, top, low, thin in ((1.8, 3.1, 11.0, 6.1, 0.14), (3.3, 4.6, 7.3, 0.8, 0.2)):
            path = [(near + (far - near) * t / 8, top - (top - low) * max(0, t / 8 * 1.25 - 0.25) ** 2 - (0.8 * (1 - t / 2) if t < 2 else 0)) for t in range(9)]
            m.tube([(x * r, y * r, z) for r, z in path], thin, "sm_water", n=6)
    c.lathe([(5.3, -0.2), (5.2, 0.9), (2.4, 5), (2.4, 12)], "sm_marble", n=20)
    export("smFountain", m, c)


def waterfall():
    """Falls from the edge of an island at the origin, along +x"""
    m = Mesh()
    path = [(-0.1, -0.8), (0.8, -1.4), (1.5, -4), (1.9, -9), (2.1, -16), (2.2, -22)]
    m.loft([[(x - 0.12, -w, z), (x + 0.12, -w * 0.5, z), (x + 0.2, 0, z), (x + 0.12, w * 0.5, z), (x - 0.12, w, z), (x - 0.12, 0, z)]
            for (x, z), w in zip(path, (2.2, 2.2, 2.0, 1.7, 1.3, 0.6))], "sm_water", uv=4)
    export("smWaterfall", m)


def hanging_star():
    m = Mesh()
    star_solid(m, 3, 0.8, "sm_amber", T((0, 0, 0)))
    export("smHangingStar", m)


# ---------------------------------------------------------------- everything

def bridge(name, length, rise, deck, rail, width=6.4):
    return lambda: strand("sm" + name, length, rise, width, deck, rail=rail, thick=0.6)


FIELD_GAP = S.SIDE_AT - S.SIDE[0] - S.TOP[0]
PAD_GAP = S.PAD_AT - S.PAD - S.BASIN
GROUPS = {
    "FinalDestination": {"smFinal": final, "smVortex": vortex, "smStars": stars, "smPlanet": planet, "smCrystal": crystal},
    "Battlefield": {
        "smField": lambda: floating_rock("smField", S.FIELD, 27, "sm_field", True, seed=5),
        "smSide": lambda: raised("smSide", S.SIDE), "smTop": lambda: raised("smTop", S.TOP),
        "smRamp": bridge("Ramp", 30, S.SIDE_UP, "sm_tiles", "sm_cyan", 8.0),
        "smRise": bridge("Rise", FIELD_GAP + 2 * S.TUCK, S.TOP_UP - S.SIDE_UP, "sm_tiles", "sm_cyan", 7.0),
        "smPillar": broken_pillar, "smRuin": ruin},
    "SkyTemple": {
        "smPlaza": lambda: floating_rock("smPlaza", S.PLAZA, 22, "sm_tiles", seed=2),
        "smTerrace": lambda: floating_rock("smTerrace", S.TERRACE, 20, "sm_tiles", seed=3),
        "smRound": lambda: floating_rock("smRound", S.ROUND, 15, "sm_tiles", seed=4),
        "smCorner": lambda: floating_rock("smCorner", S.CORNER, 14, "sm_grass", seed=6),
        "smShrine": shrine, "smCloud": cloud,
        **{"sm" + S.link_name(*l): bridge(S.link_name(*l), *l, "sm_tiles", "sm_gold") for l in sorted({l[4:] for l in S.TEMPLE_LINKS})}},
    "StarFountain": {
        "smBasin": lambda: marble_island("smBasin", S.BASIN, 26), "smPad": lambda: marble_island("smPad", S.PAD, 17),
        "smFountain": fountain, "smWaterfall": waterfall, "smHangingStar": hanging_star,
        "smSpokeFlat": bridge("SpokeFlat", PAD_GAP + 2 * S.TUCK, 0, "sm_marble", "sm_amber"),
        "smSpokeUp": bridge("SpokeUp", PAD_GAP + 2 * S.TUCK, S.PAD_UP, "sm_marble", "sm_amber"),
        "smArc": bridge("Arc", S.PAD_AT - 2 * S.PAD + 2 * S.TUCK, S.PAD_UP, "sm_marble", "sm_violet")},
}
BUILDS = {name: build for group in GROUPS.values() for name, build in group.items()}

if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for name in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(GROUPS):
        for build in GROUPS[name].values() if name in GROUPS else [BUILDS[name]]:
            build()
