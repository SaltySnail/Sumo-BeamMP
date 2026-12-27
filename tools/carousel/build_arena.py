"""Lays out the arena Carousel: writes its obstacles and moving parts and adds its goals, spawns and safezone time to arenas.json.

Run from the repo root: python tools/carousel/build_arena.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.

    R R R R R R R R      R  ring, 4 m above the middle
    R . . . D . . R      M  middle, floor at 0
    R . M M M M . R      L  lift between the middle and the ring
    R L M M M M . R      D  drop pad, floor at 0: the quick way down from the ring
    R . M M M M L R      .  open
    R . M M M M . R      The arm turns around the middle and reaches 18 m.
    R . . D . . . R      Every cell is one platform of 10 x 10 m.
    R R R R R R R R
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "halloweenPack"))
import build_arenas as base  # noqa: E402
from build_arenas import Arena  # noqa: E402

base.ART = "/art/"
PLATFORM_TOP = 0.0738  # m, the top of ind_platform_10x10.dae above its origin
RING_UP = 4.0
LIFTS = ((-25, 5, 0), (25, -5, 7))  # x, y and seconds ahead in the cycle: one is up when the other is down
PADS = ((5, 25), (-5, -25))
WHITE, WARM, BLUE = (0.92, 0.95, 1.0), (1.0, 0.86, 0.66), (0.35, 0.6, 1.0)


def carousel():
    a = Arena(30, deep=15)

    def platform(x, y, up=0.0):
        a.put("ind_platform_10x10", x, y, up - PLATFORM_TOP)

    def block(x, y, size, up=0.0):
        a.put("buildingblock_concrete", x, y, up)  # 4 x 1 x 2 m, standing on its origin
        a.lines[-1]["scale"] = [round(size[0] / 4, 4), round(size[1], 4), round(size[2] / 2, 4)]

    cells = [-35 + 10 * i for i in range(8)]
    for x in cells:
        for y in cells:
            if max(abs(x), abs(y)) == 35:
                platform(x, y, RING_UP)
            elif max(abs(x), abs(y)) < 20 or (x, y) in PADS:
                platform(x, y)
    block(0, 0, (2.12, 2.12, 3))  # nobody hides in the hub of the arm
    for x, y, _ in LIFTS:  # a car that sticks out of a rising lift must not get under the ring
        side = 1 if x > 0 else -1
        block(side * 30.5, y, (1.0, 10.0, RING_UP - 0.02))
    for i in (-1, 1):
        for j in (-1, 1):
            a.spawn(17 * i, 17 * j, {(1, 1): 225, (-1, 1): 315, (-1, -1): 45, (1, -1): 135}[i, j])
            a.spawn(35 * i, 29 * j, 270 if j > 0 else 90, RING_UP)  # out of the arm's reach there is no room for more below
            a.spawn(29 * i, 35 * j, 180 if i > 0 else 0, RING_UP)
            a.light(12 * i, 12 * j, 14, WHITE, 11, 42)
            a.light(35 * i, 35 * j, RING_UP + 13, WARM, 11, 40)
            a.light(25 * i, 25 * j, -14, BLUE, 14, 42)
        a.light(35 * i, 0, RING_UP + 13, WHITE, 11, 42)
        a.light(0, 35 * i, RING_UP + 13, WHITE, 11, 42)
    for x, y in ((10, 0), (0, 10), (-10, 0), (0, -10)):
        a.goal(x, y)
    for x, y in ((-35, 15), (-35, -5), (35, -15), (35, 5)):
        a.goal(x, y, RING_UP)
    return a


def moving_parts():
    parts = [{"type": "arm", "position": [base.CX, base.CY, base.CZ], "startAngle": -90, "speedStart": 0.3, "speedEnd": 0.7, "speedUpTime": 240}]
    for x, y, phase in LIFTS:
        parts.append({"type": "lift", "position": [round(base.CX + x, 4), round(base.CY + y, 4), base.CZ], "travel": RING_UP, "wait": 3, "move": 4, "phase": phase})
    lines = ",\n".join("  " + json.dumps(p) for p in parts)
    (base.DATA / "arenas/Carousel/moving.json").write_text('{ "parts": [\n' + lines + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"Carousel": carousel}

if __name__ == "__main__":
    base.main()
    moving_parts()
