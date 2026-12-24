"""Lays out the Easter pack arenas: writes their obstacles and adds their goals, spawns and safezone time to arenas.json.

Run from the repo root: python tools/easterPack/build_arenas.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
Everything has to fit in the hall of the Sumo dojo, check_and_render.py knows its size. No arena changes gravity.
"""
import easter_shapes as S  # first: it makes the scripts of the Halloween pack importable
import build_arenas as base
from build_arenas import Arena
from easter_shapes import at

base.ART = "/art/EasterPackAssets/ea"
# The dojo is dark inside, so every arena brings its own light
SUN, SKY, PINK, MINT = (1.0, 0.93, 0.80), (0.80, 0.90, 1.0), (1.0, 0.70, 0.82), (0.75, 1.0, 0.86)


def egg_basket():
    """The floor of a basket. Six gaps in its rim are the ways out, painted eggs stand in between"""
    a = Arena(30)
    a.put("Basket", 0, 0)
    a.put("Handle", 0, 0, solid=False)
    a.put("Egg3", 0, 0, scale=1.6)
    a.light(0, 0, 30, SUN, 16, 50)
    for k in range(6):
        t = 60 * k
        a.put(f"Egg{(1, 2, 4)[k % 3]}", *at(t + 30, 23), turn=50 * k)
        a.goal(*at(t, 33))
        a.light(*at(t, 34), 13, SUN, 9, 38)
        a.light(*at(t + 30, 33), 13, (PINK, SKY, MINT)[k % 3], 9, 38)
        a.light(*at(t, 14), 13, SUN, 6, 34)
        a.light(*at(t + 30, 52), -6, PINK, 10, 36)  # on the outside of the basket
        if k % 2 == 0:
            a.goal(*at(t, 14))
            a.put("Chick", *at(t + 30, S.BASKET + 2.9), S.RIM_UP + 0.9, turn=t + 210, scale=1.5, solid=False)
    for k in range(12):
        t = 30 * k + 15
        a.spawn(*at(t, 34), t + (90 if k % 2 else -90))
    return a


def cracked_egg():
    """Both halves of a broken egg next to its yolk. The cracks go all the way through"""
    a = Arena(45)
    a.put("EggWhite", 0, 0)
    a.goal(0, 0, S.yolk(0, 0))
    a.light(0, 0, 14, SUN, 9, 38)
    for k in range(2):
        t = 180 * k
        a.put("ShellHalf", *at(t, S.SHELL_AT), turn=t)
        for s in (-1, 1):
            a.put("ShellBridge", *at(t, 22.2, 8 * s), turn=t)
        for out, across in ((0, 0), (12.5, 0), (-17, 0)):
            a.goal(*at(t, S.SHELL_AT + out, across))
        for out, across, turn in ((-14, 10, -36), (-14, -10, 36), (11, 9, 180), (11, -9, 180), (-22, 0, 0)):
            a.spawn(*at(t, S.SHELL_AT + out, across), t + turn)
        a.spawn(*at(t + 90, 14.5), t)
        a.goal(*at(t + 90, 14))
        a.light(*at(t + 90, 17), 13, PINK if k else SKY, 9, 36)
        a.light(*at(t, 25), 13, SUN, 8, 36)
        for out, across, color in ((-14, 12, SUN), (-14, -12, SKY), (10, 14, PINK), (10, -14, SUN), (0, 0, SUN)):
            a.light(*at(t, S.SHELL_AT + out, across), 14, color, 8, 38)
        a.light(*at(t, S.SHELL_AT + 8), -16, SKY, 12, 40)
        a.put("Hatchling", *at(t + 90, 52), -2, turn=t + 270, scale=5, solid=False)
        a.light(*at(t + 90, 34), 14, SUN, 12, 40)
    return a


def bunny_burrow():
    """A giant bunny on its hill, which is full of holes"""
    a = Arena(45)
    a.put("Burrow", 0, 0)
    a.put("Bunny", 0, 0, S.HILL_UP, turn=-40)
    a.light(*at(-40, 13), S.HILL_UP + 12, SUN, 10, 40)
    a.light(*at(140, 13), S.HILL_UP + 12, SKY, 8, 40)
    for s in (0, 180):
        a.goal(*at(s + 50, 8.5), S.HILL_UP)
    for k in range(4):
        t = 90 * k
        a.goal(*at(t, 33))
        a.goal(*at(t + 45, 41.5))
        a.put(f"Egg{k + 1}", *at(t + 45, 49), turn=70 * k, scale=0.6)
        a.spawn(*at(t, 31.5), t + 180)
        for s in (-1, 1):
            a.spawn(*at(t + 45 + 10 * s, 42), t + 225 + 10 * s)
            for r, off in ((49, 19.5), (49, 25.5), (44.5, 22.5)):  # carrot patches
                a.put("Carrot", *at(t + 45 + off * s, r), turn=40 * r + off)
            a.put("Tulips", *at(t + 45 + 7 * s, 50), turn=70 * k + 30 * s, scale=1.3, solid=False)
            a.put("Tulips", *at(t + 45 * s + 15, 29.5), turn=50 * k, scale=1.2, solid=False)
    for k in range(8):
        a.light(*at(45 * k, 44), 13, SUN if k % 2 else SKY, 10, 38)
        a.light(*at(45 * k + 22.5, 27), 14, (PINK, SUN)[k % 2], 7, 36)
        a.light(*at(45 * k + 22.5, 57), 10, SUN, 8, 34)
    return a


def chocolate_factory():
    """Chocolate bars and egg moulds above a chocolate river, with bridges of wafer"""
    a = Arena(60)
    a.put("Hub", 0, 0)
    a.put("River", 0, 0, -12, solid=False)
    a.goal(0, 0)
    a.light(0, 0, 14, SUN, 10, 38)
    d, up, top = S.TRAY_AT, S.BAR_UP, S.TRAY_UP
    for k in range(4):
        t = 90 * k
        a.put("WaferIn", *at(t, 23.5), turn=t)
        a.put("Bar", *at(t, S.BAR_AT), up, turn=t)
        a.goal(*at(t, S.BAR_AT), up)
        for s in (-1, 1):
            a.put("WaferOut", *at(t, 42.5, 21.25 * s), up, turn=t + 90 * s)
            a.spawn(*at(t, 42.5, 6.5 * s), t + 90 * s, up)
            a.light(*at(t, 42, 21 * s), up + 12, PINK if s > 0 else SUN, 7, 34)
        x, y = at(t, d, d)
        a.put("Tray", x, y, top, turn=t)
        a.goal(x, y, top)
        a.light(x, y, top + 12, SUN, 10, 36)
        a.put("ChocoBunny", *at(t, d + 7, d + 7), top, turn=t + 225, scale=0.45)
        a.spawn(*at(t + 45, 11), t + 135)
        a.light(*at(t, 45), up + 13, SKY, 9, 36)
        a.light(*at(t, 23), 13, SUN, 8, 36)
        a.put("Pour", *at(t + 45, 30), turn=t + 45, solid=False)
        a.light(*at(t + 45, 25), -2, PINK, 7, 34)
        a.light(*at(t + 22, 66), 2, SUN, 14, 44)
        a.light(*at(t + 68, 66), 2, SUN, 14, 44)
    return a


base.ARENAS = {"EggBasket": egg_basket, "CrackedEgg": cracked_egg, "BunnyBurrow": bunny_burrow, "ChocolateFactory": chocolate_factory}

if __name__ == "__main__":
    base.main()
