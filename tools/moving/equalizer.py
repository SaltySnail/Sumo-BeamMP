"""Makes the arena Equalizer: its props, its obstacles and moving parts, and its goals, spawns and safezone time in arenas.json.

Run from the repo root: python tools/moving/equalizer.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. The props always go to Client/vehicles/sumo_eq_*. Look: README.md, tests/movingEqualizer_test.lua

    W / / / / N N / / / / E      W  west deck, floor at 0          1-3  bars from -1.5 (the first -0.5) to 2 m
    W                     E      I  island, floor at 2             4-6  bars from 0.5 (the first 1.5) to 4 m
    W         I I         E      E  east deck, floor at 4          A wave runs through the bars from west to east.
    W 1 1 2 2 3 I I 4 5 5 6 E    N  north and south pads, floor at 2
    W         I I         E      /  ramps of 7 m wide, the way around that always works
    W                     E      Everything else is open. The island is only reached over the bars.
    W / / / / N N / / / / E
"""
import json
import sys
from math import atan2, cos, degrees, hypot, pi, sin
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "carousel"), str(TOOLS / "halloweenPack")]
import build_arenas as base  # noqa: E402
import build_parts as props  # noqa: E402
from build_arenas import Arena  # noqa: E402

base.ART = "/art/"
PLATFORM_TOP = 0.0738  # m, the top of ind_platform_10x10.dae above its origin
WEST, MIDDLE, EAST = 0.0, 2.0, 4.0  # m, the floors
BAR, GAP, DEEP = (7.2, 14.4), 0.3, 5.0  # m, a bar along x and y, the space around it and its height
PIT = 1.5  # m, how far a bar sinks below the lower of the two floors its row joins
STEP = 0.5  # m, the same for the first bar of a row: low enough for a pit, high enough to drive on to while it waits
WAIT, MOVE, LAG = 3.0, 3.5, 2.0  # s; LAG: how much later the next bar to the east does the same
ISLAND_LAG = 4.0  # s the wave takes over the island
ISLAND = 10.0  # m, half its size
DECK = ISLAND + 3 * BAR[0] + 4 * GAP  # m, where the decks begin
ROAD = 25.0  # m, y of the pads and ramps
SHADES = ((0.02, 0.55, 0.06), (0.16, 0.62, 0.03), (0.45, 0.66, 0.02), (0.85, 0.55, 0.01), (0.90, 0.22, 0.01), (0.80, 0.02, 0.02))
WHITE, GREEN, YELLOW, RED = (0.92, 0.95, 1.0), (0.45, 1.0, 0.5), (1.0, 0.85, 0.45), (1.0, 0.4, 0.3)


def bars():
    """x, lowest top, highest top and seconds behind the first bar, from west to east"""
    found = []
    for i in range(6):
        k, east = i % 3, i > 2
        x = (ISLAND if east else -DECK) + GAP + BAR[0] / 2 + k * (BAR[0] + GAP)
        found.append((x, (MIDDLE if east else WEST) - (PIT if k else STEP), EAST if east else MIDDLE, i * LAG + (ISLAND_LAG - LAG if east else 0)))
    return found


def make_props():
    for i, shade in enumerate(SHADES, 1):
        top, side, edge = (f"sumo_eq_{i}_{part}" for part in ("top", "side", "edge"))
        props.COLORS.update({top: shade, side: tuple(round(c * 0.5, 3) for c in shade), edge: tuple(round(0.6 + 0.4 * c, 3) for c in shade)})
        props.block(f"sumo_eq_bar{i}", f"Sumo equalizer bar {i}", BAR, DEEP, top, side, edge)


def equalizer():
    a = Arena(45, deep=16)

    def platform(x, y, up):
        a.put("ind_platform_10x10", x, y, up - PLATFORM_TOP)

    def block(x, y, z, size, tilt=0.0, color=None, solid=True):
        a.put("buildingblock_concrete", x, y, z, tilt=tilt, solid=solid)  # 4 x 1 x 2 m, standing on its origin
        a.lines[-1]["scale"] = [round(size[0] / 4, 4), round(size[1], 4), round(size[2] / 2, 4)]
        if color:
            a.lines[-1]["instanceColor"] = [*color, 1]

    def wall(x, low, high):  # behind it is a floor: a car that sticks out of a bar must not get under that
        block(x, 0, low, (1.0, 20.0, high - 0.02 - low))

    deck = DECK + 5
    for x, up in ((-deck, WEST), (deck, EAST)):
        for y in (-25, -15, -5, 5, 15, 25):
            platform(x, y, up)
    for x in (-5, 5):
        for y in (-ROAD, -5, 5, ROAD):
            platform(x, y, MIDDLE)
    wall(-DECK - 0.5, WEST - PIT - 1.5, WEST)
    wall(-ISLAND + 0.5, WEST - PIT - 1.5, MIDDLE)
    wall(ISLAND - 0.5, MIDDLE - PIT - 1.5, MIDDLE)
    wall(DECK + 0.5, MIDDLE - PIT - 1.5, EAST)
    long, thick = DECK - ISLAND, 0.8
    slope = atan2(EAST - MIDDLE, long)
    for s in (-1, 1):
        for side, up in ((-1, (WEST + MIDDLE) / 2), (1, (MIDDLE + EAST) / 2)):
            x = side * (ISLAND + DECK) / 2
            block(x + thick * sin(slope), s * ROAD, up - thick * cos(slope), (hypot(long, EAST - MIDDLE), 7.0, thick), tilt=degrees(slope))
        for x, up in ((-deck, WEST), (deck, EAST)):
            for y in (13, 19, 26):
                a.spawn(x, s * y, -90 * s, up)
            a.light(x, 20 * s, up + 13, GREEN if x < 0 else RED, 10, 40)
            a.light(x * 0.55, ROAD * s, 15, WHITE, 9, 40)
        for x in (-6, 6):
            a.spawn(x, ROAD * s, 180 if x < 0 else 0, MIDDLE)
        a.light(0, 15 * s, MIDDLE + 13, YELLOW, 10, 40)
        a.light(-21.4 * s, 0, 15, WHITE, 11, 40)  # above the bars
        a.light(21.4, 14 * s, -8, RED, 9, 36)  # on their sides
        a.light(-21.4, 14 * s, -8, GREEN, 9, 36)
    for x, y, up in ((-3.5, 3.5, MIDDLE), (3.5, -3.5, MIDDLE), (0, ROAD, MIDDLE), (0, -ROAD, MIDDLE), (-deck, 0, WEST), (deck, 0, EAST),
                     (-deck, 24, WEST), (deck, -24, EAST), (0, 0, MIDDLE)):
        a.goal(x, y, up)
    # a frozen equalizer behind the high deck, only to look at
    for k, level in enumerate((3, 5, 4, 7, 9, 6, 8, 4, 2)):
        for n in range(level):
            block(deck + 14, -32 + 8 * k, -4 + 2.4 * n, (2.0, 6.0, 2.0), color=SHADES[0 if n < 4 else 3 if n < 7 else 5], solid=False)
    return a


def moving_parts():
    speed, push = (MIDDLE + PIT) / 2 * pi / MOVE, (MIDDLE + PIT) / 2 * (pi / MOVE) ** 2
    print(f"bars: {speed:.2f} m/s, {push:.2f} m/s2, {2 * (WAIT + MOVE):g} s per cycle")
    parts = [{"type": "lift", "model": f"sumo_eq_bar{i}", "position": [round(base.CX + x, 4), base.CY, base.CZ + low],
              "travel": high - low, "wait": WAIT, "move": MOVE, "phase": -late % (2 * (WAIT + MOVE))} for i, (x, low, high, late) in enumerate(bars(), 1)]
    lines = ",\n".join("  " + json.dumps(p) for p in parts)
    (base.DATA / "arenas/Equalizer/moving.json").write_text('{ "parts": [\n' + lines + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"Equalizer": equalizer}

if __name__ == "__main__":
    make_props()
    base.main()
    moving_parts()
