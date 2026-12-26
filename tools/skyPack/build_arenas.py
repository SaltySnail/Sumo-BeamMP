"""Lays out the Sky pack arenas: writes their obstacles and adds their goals, spawns and safezone time to arenas.json.

Run from the repo root: python tools/skyPack/build_arenas.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
Everything has to fit in the hall of the Sumo dojo, check_and_render.py knows its size. No arena changes gravity.
"""
from math import atan2, degrees

import sky_shapes as S  # first: it makes the scripts of the Halloween pack importable
import build_arenas as base
from build_arenas import Arena
from sky_shapes import at

base.ART = "/art/SkyPackAssets/sk"
# The dojo is dark inside, so every arena brings its own light
WHITE, CYAN, VIOLET, PINK = (0.92, 0.95, 1.0), (0.45, 0.85, 1.0), (0.66, 0.50, 1.0), (1.0, 0.55, 0.82)
SUN, GOLD = (1.0, 0.86, 0.66), (1.0, 0.78, 0.45)


def event_horizon():
    """A ring around a black hole, with three moons on bridges"""
    a = Arena(45)
    a.put("Horizon", 0, 0)
    a.put("BlackHole", 0, 0, -24, solid=False)
    a.put("Stars", 0, 0, solid=False)
    a.put("Planet", 45, 122, 32, turn=30, tilt=24, solid=False)
    for k in range(3):
        t, up = 120 * k + 30, S.MOON_UP[k]
        a.put("Moon", *at(t, S.MOON_AT), up, turn=100 * k)
        a.put(f"MoonLink{k}", *at(t, (S.RING + S.MOON_AT - S.MOON) / 2), turn=t)
        a.goal(*at(t, S.MOON_AT), up)
        a.light(*at(t, S.MOON_AT), up + 14, WHITE, 11, 38)
        a.light(*at(t, 56), 15, VIOLET, 9, 36)
    for k in range(6):
        a.goal(*at(60 * k, 30))
        a.light(*at(60 * k, 38), 15, (CYAN, WHITE)[k % 2], 11, 40)
        a.light(*at(60 * k + 30, 24), 14, (PINK, WHITE)[k % 2], 9, 38)
        a.light(*at(60 * k, 40), -18, (CYAN, VIOLET, PINK)[k % 3], 14, 42)  # on the hull
        a.put("Crystal", *at(60 * k, 100), -6 + 9 * (k % 3), turn=70 * k, tilt=12, solid=False)
    for k in range(12):
        a.spawn(*at(30 * k + 15, 34 if k % 2 else 26), 30 * k + (105 if k % 2 else -75))
    return a


def rune_circle():
    """A monolith with three terraces that climb around it. Two have a ramp, the highest is only reached over the others"""
    a = Arena(45)
    a.put("Ground", 0, 0)
    a.put("Monolith", 0, 0, turn=60)
    a.light(0, 0, 17, WHITE, 9, 40)
    for k in range(3):
        t, up = 120 * k, S.STEP_UP[k]
        a.put("Step", *at(t, S.TERRACES_AT), up)
        a.goal(*at(t, S.TERRACES_AT), up)
        a.light(*at(t, S.TERRACES_AT), up + 13, SUN, 10, 40)
        a.light(*at(t, S.TERRACES_AT + 4), up - 1.6, CYAN, 2, 20)  # under the terrace
        a.goal(*at(t + 60, 45))
        a.goal(*at(t + 32, 52))
        a.goal(*at(t - 32, 52))
        for off in (30, 50, 70, 90):
            a.spawn(*at(t + off, 48), t + off + 180)
        a.put("Pillar", *at(t + 60, 56), turn=40 * k)
        a.put("Ruin", *at(t + 45, 96), 8 * k - 6, turn=t, solid=False)
        for off in (30, 60, 90):
            a.light(*at(t + off, 48), 15, WHITE if off == 60 else SUN, 11, 42)
        a.light(*at(t + 60, 20), 14, SUN, 8, 36)
        a.light(*at(t, 58), 9, WHITE, 6, 32)
        a.light(*at(t + 20, 40), -18, GOLD, 16, 45)
    for k, length in enumerate(S.RAMPS):
        a.put(f"Ramp{k}", *at(120 * k, S.TERRACES_AT - S.STEP[0] + S.TUCK - length / 2), turn=120 * k)
    for k, (low, high) in enumerate(S.STEP_LINKS):
        (x, y), (u, v) = at(120 * low, S.TERRACES_AT), at(120 * high, S.TERRACES_AT)
        a.put(f"StepLink{k}", *at(60 * (low + high) + (180 if high - low == 2 else 0), S.TERRACES_AT / 2 + S.LINK_OUT), S.STEP_UP[low], turn=degrees(atan2(v - y, u - x)))
    return a


def cloud_temple():
    """Floating ruins on several heights, with two loops of bridges"""
    a = Arena(60, deep=15)
    shapes = {S.PLAZA: "Plaza", S.TERRACE: "Terrace", S.ROUND: "Round", S.CORNER: "Corner"}
    for name, (x, y, z, shape) in S.TEMPLE.items():
        a.put(shapes[shape], x, y, z)
        a.goal(x, y, z)
        a.light(x, y, z + (7.5 if name == "W" else 14), SUN, 10, 42)
        if shape in (S.PLAZA, S.TERRACE):
            for i in (-1, 1):
                for j in (-1, 1):
                    a.light(x + 14 * i, y + 15 * j, z + 15, WHITE if i > 0 else SUN, 9, 38)
        a.light(x, y - 6, z - 16, CYAN, 10, 40)
    for x, y, z, turn, length, rise in S.TEMPLE_LINKS:
        a.put(S.link_name(length, rise), x, y, z, turn=turn)
        a.light(x, y, z + rise / 2 + 14, SUN, 8, 38)
    a.put("Shrine", -72, 0, 6)
    a.goal(-10, 14)
    a.goal(10, -14)
    for i in (-1, 1):
        for j in (-1, 1):
            a.put("Pillar", 21 * i, 19.5 * j, turn=60 * i + 25 * j)
            a.put("Pillar", 72 + 16 * i, 19.5 * j, -6, turn=50 * j + 80 * i)
            a.spawn(17 * i, 4 * j, 90 + 90 * i)
            a.spawn(72 + 11 * i, 10 * j, 90 + 90 * i, -6)
            a.spawn(-72 + 4 * i, 9 * j, -90 * j, 6)
            a.spawn(4.5 * i, 62 * j, -90 * j, 3)
    for k in range(9):
        a.put("Cloud", *at(40 * k + 10, 60 + 30 * (k % 3) / 2), -26 + 3 * (k % 2), turn=65 * k, solid=False)
    return a


def moonlit_fountain():
    """A fountain with six islands around it, every other one higher"""
    a = Arena(45)
    a.put("Basin", 0, 0)
    a.put("Fountain", 0, 0, turn=20)
    a.put("Stars", 0, 0, solid=False)
    a.light(0, 0, 18, GOLD, 10, 40)
    for k in range(6):
        t, up = 60 * k, S.PAD_UP * (k % 2)
        a.put("Pad", *at(t, S.PAD_AT), up, turn=t - 90)
        a.goal(*at(t, S.PAD_AT), up)
        a.put("SpokeUp" if up else "SpokeFlat", *at(t, (S.BASIN + S.PAD_AT - S.PAD) / 2), turn=t)
        a.put("Arc", *at(t + 30, S.PAD_AT * 0.8660254), turn=t + 30 + (-90 if up else 90))  # from the low one to the high one
        for s in (-1, 1):
            a.spawn(*at(t, S.PAD_AT + 1, 6 * s), t + 180, up)
        if k % 2:
            a.goal(*at(t + 30, 15))
        a.put("Waterfall", *at(t, S.PAD_AT + S.PAD), up, turn=t, solid=False)
        a.put("HangingMoon", *at(t + 30, 74), 15 + 8 * (k % 2), turn=t + 120, solid=False)
        a.light(*at(t, S.PAD_AT), up + 14, (WHITE, CYAN)[k % 2], 11, 38)
        a.light(*at(t + 30, 42), 14, WHITE, 9, 38)
        a.light(*at(t, 20), 14, (VIOLET, CYAN)[k % 2], 9, 36)
        a.light(*at(t + 30, 40), -16, (VIOLET, PINK)[k % 2], 14, 42)
    return a


base.ARENAS = {"EventHorizon": event_horizon, "RuneCircle": rune_circle, "CloudTemple": cloud_temple, "MoonlitFountain": moonlit_fountain}

if __name__ == "__main__":
    base.main()
