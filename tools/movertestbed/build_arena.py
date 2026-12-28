"""Lays out the test arena MoverTestbed: one moving part of every kind, each in its own zone. Writes its obstacles and moving
parts, adds its goals, spawns and safezone time to arenas.json, and writes tools/movertestbed/spots/MoverTestbed.json: where
an automated test parks a car on or next to each part, and what should happen to it.

Run from the repo root: python tools/movertestbed/build_arena.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
Run tools/movertestbed/build_parts.py first for the props. Checked by tests/movertestbed_test.lua.

Top view around the middle (-106.7, 230.6, 435), x to the right and y up, m. The zones are islands with open air between them:

        x = -60              x = 0               x = 60
     +-----------+       +---------+         +---------+
     | 1 ARM     |       | 2 LIFT  |         | 4 TURN- |       y = 40
     | 40 x 40 m |       | 3 x 3,  |         | TABLE   |
     | hub in the|       | lift in |         | 3 x 3,  |
     | middle    |       | the hole|         | disc in |
     +-----------+       +---------+         | the hole|
                                             +---------+
                            |   |               [===]
     [A A]  slide  [B]      | 5 |             6 [ S ]
     3 SLIDE: from A        |HAM|  hammer       [ E ]  seesaw:
     over a 20 m gap        |MER|  in a gantry  [ E ]  floor at
     to B and back          |   |  over a strip [===]  both ends            y = -40

Every zone has its own number of small concrete cubes (1 to 6, its part's number in moving.json) and a light in its own colour
next to them: 1 orange, 2 blue, 3 green, 4 purple, 5 red, 6 yellow. Its obstacles are called testbed_<zone>_...
Two spawns per zone, on fixed floor out of reach of the parts, facing the zone. The zones can't be driven between, so a goal can
only be reached from the spawns of its own zone.
"""
import importlib.util
import json
import sys
from math import ceil, cos, hypot, pi, radians, sin
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "halloweenPack"))
import build_arenas as base  # noqa: E402
from build_arenas import Arena  # noqa: E402

spec = importlib.util.spec_from_file_location("testbed_parts", HERE / "build_parts.py")
props = importlib.util.module_from_spec(spec)
spec.loader.exec_module(props)

base.ART = "/art/"
PLATFORM_TOP = 0.0738  # m, the top of ind_platform_10x10.dae above its origin
SPOTS = HERE / "spots/MoverTestbed.json"
ZONES = {"arm": (-60, 40), "lift": (0, 40), "slide": (-60, -40), "turntable": (60, 40), "hammer": (0, -40), "seesaw": (60, -40)}
COLORS = {"arm": (1.0, 0.45, 0.1), "lift": (0.25, 0.5, 1.0), "slide": (0.3, 1.0, 0.35), "turntable": (0.7, 0.3, 1.0),
          "hammer": (1.0, 0.15, 0.1), "seesaw": (1.0, 0.85, 0.2)}
WHITE = (0.92, 0.95, 1.0)
CAR_UP = 0.5  # m above its surface, where a test car is spawned
SLIDE_GAP = 20  # m between floor A and floor B
SLIDE_TRAVEL = 10
SEESAW_ANGLE = 7
HAMMER_ANGLE = 60
# The axis of the hammer: so high that the lowest corner of its head passes 0.4 m above the floor
HAMMER_UP = ceil((hypot(props.HAMMER_LENGTH, props.HEAD_SIZE[1] / 2) + 0.4) * 20) / 20
SEESAW_END = 7.4  # m from its axis to the floor at both ends: its corners reach 7.07 m


def testbed():
    a = Arena(60, deep=15)
    counts = {}

    def named(zone, what):
        counts[zone, what] = counts.get((zone, what), 0) + 1
        a.lines[-1]["name"] = f"testbed_{zone}_{what}_{counts[zone, what]}"

    def platform(zone, x, y):
        zx, zy = ZONES[zone]
        a.put("ind_platform_10x10", zx + x, zy + y, -PLATFORM_TOP)
        named(zone, "floor")

    def block(zone, what, x, y, size, up=0.0):
        zx, zy = ZONES[zone]
        a.put("buildingblock_concrete", zx + x, zy + y, up)  # 4 x 1 x 2 m, standing on its origin
        a.lines[-1]["scale"] = [round(size[0] / 4, 4), round(size[1], 4), round(size[2] / 2, 4)]
        named(zone, what)

    def marker(zone, x, y, step):
        """as many cubes as the part's number, in a row, with the zone's light above them"""
        count = list(ZONES).index(zone) + 1
        for k in range(count):
            block(zone, "marker", x + k * step[0], y + k * step[1], (1, 1, 1))
        middle = (count - 1) / 2
        light(zone, x + middle * step[0], y + middle * step[1], 3.5, COLORS[zone], 5, 18)

    def light(zone, x, y, z, color=WHITE, brightness=11, radius=42):
        zx, zy = ZONES[zone]
        a.light(zx + x, zy + y, z, color, brightness, radius)
        named(zone, "light")

    def spawn(zone, x, y, facing):
        zx, zy = ZONES[zone]
        a.spawn(zx + x, zy + y, facing)

    def goal(zone, x, y):
        zx, zy = ZONES[zone]
        a.goal(zx + x, zy + y)

    ring = [(x, y) for x in (-10, 0, 10) for y in (-10, 0, 10) if (x, y) != (0, 0)]  # around a hole for the part

    # 1 the arm: a 40 x 40 m floor, the arm reaches 18 m from the hub
    for x in (-15, -5, 5, 15):
        for y in (-15, -5, 5, 15):
            platform("arm", x, y)
    block("arm", "hub", 0, 0, (2.12, 2.12, 3))  # nobody hides in the hub
    marker("arm", 17.5, 17.5, (1.6, 0))
    for side in (-1, 1):
        spawn("arm", 17 * side, -17, 90 + 45 * side)
    goal("arm", -17, 17)
    light("arm", -10, -10, 14)
    light("arm", 10, 10, 14)

    # 2 the lift, in a hole in a 3 x 3 floor
    for x, y in ring:
        platform("lift", x, y)
    marker("lift", 8.5, 13, (1.6, 0))
    for side in (-1, 1):
        spawn("lift", 10 * side, -10, 90 + 45 * side)
    goal("lift", -10, 10)
    goal("lift", 0, 10)
    light("lift", 0, 0, 14)

    # 3 the slide: floor A (x -30 .. -10), a gap of 20 m, floor B (x 10 .. 20). It carries cars from A to B and back
    for x in (-25, -15, 15):
        platform("slide", x, 0)
    marker("slide", 18.5, -1.6, (0, 1.6))
    for y in (-2.5, 2.5):
        spawn("slide", -25, y, 0)
    goal("slide", -17, 0)
    goal("slide", 13, 0)
    light("slide", -20, 0, 14)
    light("slide", 10, 0, 14)

    # 4 the turntable, in a hole in a 3 x 3 floor
    for x, y in ring:
        platform("turntable", x, y)
    marker("turntable", 7.6, 13, (1.6, 0))
    for side in (-1, 1):
        spawn("turntable", 10 * side, -10, 90 + 45 * side)
    goal("turntable", -10, 10)
    goal("turntable", 0, 10)
    light("turntable", 0, 0, 14)

    # 5 the hammer swings along y over a strip of floor 10 m wide. Its gantry stands in the air beside the strip
    for y in (-15, -5, 5, 15):
        platform("hammer", 0, y)
    for side in (-1, 1):
        block("hammer", "gantry", 7 * side, 0, (1, 1, HAMMER_UP + 4.8), -3)
    block("hammer", "gantry", 0, 0, (15, 1, 1), HAMMER_UP + 0.8)
    marker("hammer", -3.2, 18.5, (1.6, 0))
    for x in (-2.5, 2.5):
        spawn("hammer", x, -16, 90)
    goal("hammer", 0, 13)
    light("hammer", 0, -12, 14)
    light("hammer", 0, 12, 14)

    # 6 the seesaw tilts around the x axis, with a floor beyond both of its ends
    for side in (-1, 1):
        platform("seesaw", 0, side * (SEESAW_END + 5))
    marker("seesaw", -4, 16.4, (1.6, 0))
    for x in (-2.5, 2.5):
        spawn("seesaw", x, -13, 90)
    goal("seesaw", 0, 11.5)
    light("seesaw", 0, 0, 14)
    return a


def world(zone, x, y, z=0.0):
    zx, zy = ZONES[zone]
    return [round(base.CX + zx + x, 4), round(base.CY + zy + y, 4), round(base.CZ + z, 4)]


def moving_parts():
    return [
        {"type": "arm", "position": world("arm", 0, 0), "startAngle": -90, "speedStart": 0.3, "speedEnd": 0.5, "speedUpTime": 120},
        {"type": "lift", "position": world("lift", 0, 0), "travel": 3, "wait": 2, "move": 3, "phase": 0},
        {"type": "slide", "model": "sumo_testbed_slide", "reach": 7, "position": world("slide", -SLIDE_GAP / 2 + 0.35 + props.SLIDE_SIZE[0] / 2, 0),
         "heading": 0, "travel": SLIDE_TRAVEL, "wait": 2, "move": 10, "phase": 0},
        {"type": "turntable", "model": "sumo_testbed_turntable", "reach": 5, "position": world("turntable", 0, 0), "startAngle": 0,
         "speedStart": 0.02, "speedEnd": 0.3, "speedUpTime": 10},
        {"type": "swing", "model": "sumo_testbed_hammer", "reach": 10, "position": world("hammer", 0, 0, HAMMER_UP), "heading": 0,
         "angle": HAMMER_ANGLE, "period": 8, "phase": 2},  # starts swung out to +y, passes the bottom 2 s after GO
        {"type": "swing", "model": "sumo_testbed_seesaw", "reach": 8, "position": world("seesaw", 0, 0), "heading": 0,
         "angle": SEESAW_ANGLE, "period": 12, "phase": 3},  # starts with its +y end up, so it starts moving gently
    ]


def spots(parts):
    """Where a parked car goes, at the parts' start, and what has to happen to it within 40 s"""
    def at(part, dx, dy, z=0.0):
        p = part["position"]
        return [round(p[0] + dx, 4), round(p[1] + dy, 4), round(base.CZ + z + CAR_UP, 4)]
    arm, lift, slide, turntable, hammer, seesaw = parts
    tilt = radians(seesaw["angle"]) * sin(2 * pi * seesaw["phase"] / seesaw["period"])  # as in lua/common/sumoMoverPath.lua
    return [
        {"part": 1, "position": at(arm, 10, 0), "heading": 90, "expect": "knocked", "amount": 2},  # 70 degrees ahead of the arm
        {"part": 2, "position": at(lift, 0, 0), "heading": 90, "expect": "lifted", "amount": round(0.7 * lift["travel"], 2)},
        {"part": 3, "position": at(slide, 0, 0), "heading": 0, "expect": "carried", "amount": round(0.6 * slide["travel"], 2)},
        {"part": 4, "position": at(turntable, 1.5, 0), "heading": 90, "expect": "turned", "amount": 45},
        {"part": 5, "position": [hammer["position"][0], hammer["position"][1], round(base.CZ + CAR_UP, 4)], "heading": 0, "expect": "knocked", "amount": 2},
        # on the +y end, which is tilted up at the start: above the point of its top 4.4 m from the axis
        {"part": 6, "position": at(seesaw, 0, round(4.4 * cos(tilt), 4), round(4.4 * sin(tilt), 4)), "heading": 90, "expect": "tilted", "amount": 0.5},
    ]


def write_moving():
    parts = moving_parts()
    lines = ",\n".join("  " + json.dumps(p) for p in parts)
    (base.DATA / "arenas/MoverTestbed/moving.json").write_text('{ "parts": [\n' + lines + "\n] }\n", encoding="utf-8", newline="\n")
    SPOTS.parent.mkdir(parents=True, exist_ok=True)
    cars = ",\n".join("  " + json.dumps(s) for s in spots(parts))
    SPOTS.write_text('{"cars": [\n' + cars + "\n]}\n", encoding="utf-8", newline="\n")


base.ARENAS = {"MoverTestbed": testbed}

if __name__ == "__main__":
    base.main()
    write_moving()
