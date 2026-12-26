"""Lays out the Smash pack arenas: writes their obstacles and adds their goals, spawns and safezone time to arenas.json.

Run from the repo root: python tools/smashPack/build_arenas.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
Everything has to fit in the hall of the Sumo dojo, check_and_render.py knows its size. No arena changes gravity.
"""
from math import atan2, degrees

import smash_shapes as S  # first: it makes the scripts of the Halloween pack importable
import build_arenas as base
from build_arenas import Arena
from smash_shapes import at

base.ART = "/art/SmashPackAssets/sm"
# The dojo is dark inside, so every arena brings its own light
WHITE, CYAN, VIOLET, PINK = (0.92, 0.95, 1.0), (0.45, 0.85, 1.0), (0.66, 0.50, 1.0), (1.0, 0.55, 0.82)
SUN, GOLD = (1.0, 0.86, 0.66), (1.0, 0.78, 0.45)


def final_destination():
    """One flat platform and nothing else. No rails, no obstacles, nowhere to hide"""
    a = Arena(30)
    a.put("Final", 0, 0)
    a.put("Vortex", 0, 0, -31, solid=False)
    a.put("Stars", 0, 0, solid=False)
    a.put("Planet", 45, 122, 32, turn=30, tilt=24, solid=False)
    for x, y in ((0, 0), (22, 0), (-22, 0), (46, 0), (-46, 0), (0, 21), (0, -21), (30, 17), (-30, -17), (-30, 17), (30, -17)):
        a.goal(x, y)
    for k in range(12):
        x, y = S.edge(S.FINAL, 30 * k + 15, 0.78)
        a.spawn(x, y, degrees(atan2(-y, -x)))
    for x in (-50, -25, 0, 25, 50):
        for y in (-20, 20) if abs(x) < 40 else (-13, 13):
            a.light(x, y, 15, CYAN if abs(x) < 20 else WHITE if abs(x) < 40 else PINK, 11, 42)
    a.light(0, 0, 16, WHITE, 8, 40)
    for k in range(6):
        a.put("Crystal", *at(60 * k + 20, 92), -6 + 9 * (k % 3), turn=70 * k, tilt=12, solid=False)
        a.light(*at(60 * k, 30), -20, (CYAN, VIOLET, PINK)[k % 3], 18, 45)  # on the hull
    return a


def battlefield():
    """A stage with a platform on both sides and one above, you can drive over and under them"""
    a = Arena(45)
    a.put("Field", 0, 0)
    a.put("Top", 0, 0, S.TOP_UP)
    a.goal(0, 0)
    a.goal(0, 0, S.TOP_UP)
    a.light(0, 0, S.TOP_UP + 13, SUN, 10, 42)
    ramp = S.SIDE[1] - S.TUCK + 15
    for s in (0, 180):
        a.put("Side", *at(s, S.SIDE_AT), S.SIDE_UP)
        a.goal(*at(s, S.SIDE_AT), S.SIDE_UP)
        a.put("Rise", *at(s, (S.SIDE_AT - S.SIDE[0] + S.TOP[0]) / 2), S.SIDE_UP, turn=s + 180)
        for t in (-1, 1):
            a.put("Ramp", *at(s, S.SIDE_AT, t * ramp), turn=s - 90 * t)
            a.goal(*at(s, 22, 30 * t))
            a.spawn(*at(s, 14, 38 * t), s - 90 * t)
            a.spawn(*at(s, 30, 38 * t), s - 90 * t)
            a.spawn(*at(s, S.SIDE_AT, 5 * t), s + 90 * t, S.SIDE_UP)
            a.put("Pillar", *at(s, 60, 30 * t), turn=40 * t + s)
            a.light(*at(s, S.SIDE_AT, 26 * t), 15, SUN, 12, 42)
            a.light(*at(s, 20, 30 * t), 14, WHITE, 11, 42)
            a.light(*at(s, S.SIDE_AT, 9 * t), 3.6, CYAN, 2.5, 20)  # under the platform
            a.light(*at(s, 35, 40 * t), -18, GOLD, 16, 45)
            a.put("Ruin", *at(s, 86, 52 * t), -4 + 8 * t, turn=30 * t + s, solid=False)
        a.goal(*at(s, 24))
        a.light(*at(s, S.SIDE_AT), S.SIDE_UP + 13, SUN, 10, 38)
        a.light(*at(s, 22), 4, CYAN, 3, 24)
    for t in (-1, 1):
        a.goal(0, 30 * t)
        a.light(0, 18 * t, 8, WHITE, 7, 34)
    return a


def sky_temple():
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


def star_fountain():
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
        a.put("HangingStar", *at(t + 30, 74), 15 + 8 * (k % 2), turn=t + 120, solid=False)
        a.light(*at(t, S.PAD_AT), up + 14, (GOLD, PINK)[k % 2], 11, 38)
        a.light(*at(t + 30, 42), 14, WHITE, 9, 38)
        a.light(*at(t, 20), 14, (VIOLET, CYAN)[k % 2], 9, 36)
        a.light(*at(t + 30, 40), -16, (VIOLET, PINK)[k % 2], 14, 42)
    return a


base.ARENAS = {"FinalDestination": final_destination, "Battlefield": battlefield, "SkyTemple": sky_temple, "StarFountain": star_fountain}

if __name__ == "__main__":
    base.main()
