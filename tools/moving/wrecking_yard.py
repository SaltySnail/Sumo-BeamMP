"""Makes the arena WreckingYard: its prop sumo_wreck_hammer, its obstacles and moving parts, and its entry in arenas.json.

Run from the repo root: python tools/moving/wrecking_yard.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
The prop always goes to Client/vehicles.

    W W . . N N N N . . E E     N, S  40 x 20 m
    W W = X N N N N X = E E     W, E  10 x 60 m, with a bay of 10 x 20 m on the inside
    W W . . . . # . . . E E     =, #  bridges, 5 m wide: four of 20 m and one of 30 m
    W W W . . . X . . W E E     X     a hammer over the middle of each bridge, swinging across it
    W W . . . . # . . . E E
    W W = X S S S S X = E E     Each hammer hangs from a beam on two portals, which stand on the platforms.
    W W . . S S S S . . E E
"""
import json
import sys
from math import cos, hypot, pi, sin
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "halloweenPack"), str(TOOLS / "carousel")]
import build_arenas as base  # noqa: E402
import build_parts as parts  # noqa: E402
from build_arenas import Arena  # noqa: E402

base.ART = "/art/"
PLATFORM_TOP = 0.0738  # m, the top of the ind_platform models above their origin
HAMMER = "sumo_wreck_hammer"
LENGTH = 12.0  # m, from the axis to the underside of the head
HEAD_ACROSS, HEAD_LONG = 2.2, 2.4  # m, the head is an octagonal bar that lies in the direction of the swing
ABOVE_FLOOR = 0.4  # m, at the lowest point of the edges of the head
AXIS_UP = ABOVE_FLOOR + hypot(LENGTH, HEAD_LONG / 2)
HUB = 0.4  # m, radius
ANGLE, PERIOD = 42, 6.5  # degrees to each side, s
# x, y, heading of the axis (along the bridge), half the length of the bridge, phase. A bridge is free twice per period, so
# the phases are spread evenly over half a period
HAMMERS = ((-30, 25, 0, 10, 0.0), (30, 25, 0, 10, 1.3), (30, -25, 0, 10, 2.6), (-30, -25, 0, 10, 3.9), (0, 0, 90, 15, 5.2))
WHITE, WARM, AMBER = (0.92, 0.95, 1.0), (1.0, 0.86, 0.66), (1.0, 0.55, 0.18)

parts.COLORS.update({"sumo_wreck_yellow": (0.95, 0.58, 0.02), "sumo_wreck_black": (0.025, 0.025, 0.03), "sumo_wreck_steel": (0.20, 0.21, 0.23)})


def hammer():
    """Hangs down from its axis, the model's x axis, and swings along y"""
    nodes, triangles, faces = {}, [], []

    def solid(quads, colour):
        for ids in quads:
            triangles.extend([ids[0], ids[k], ids[k + 1]] for k in range(1, len(ids) - 1))
            faces.append((colour, [nodes[k] for k in ids]))

    half, middle, r = HEAD_LONG / 2, HEAD_ACROSS / 2 - LENGTH, HEAD_ACROSS / 2 / cos(pi / 8)
    for i, y in enumerate((-half, half)):
        for k in range(8):
            a = pi / 8 + pi / 4 * k
            nodes[f"h{i}_{k}"] = (r * cos(a), y, middle + r * sin(a))
        nodes[f"h{i}_c"] = (0, y, middle)
    for k in range(8):
        n = (k + 1) % 8
        solid([[f"h0_{k}", f"h1_{k}", f"h1_{n}", f"h0_{n}"]], "sumo_wreck_yellow" if k % 2 else "sumo_wreck_black")
        solid([[f"h0_c", f"h0_{k}", f"h0_{n}"], [f"h1_c", f"h1_{n}", f"h1_{k}"]], "sumo_wreck_steel")
    top = middle + HEAD_ACROSS / 2 - 0.05  # the arm stands a little way in the head
    corners = ((-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3))
    levels = [top + (0 - top) * i / 4 for i in range(5)]
    for i, z in enumerate(levels):
        for c, (x, y) in enumerate(corners):
            nodes[f"a{i}_{c}"] = (x, y, z)
    for i in range(4):
        solid([[f"a{i}_{c}", f"a{i}_{(c + 1) % 4}", f"a{i + 1}_{(c + 1) % 4}", f"a{i + 1}_{c}"] for c in range(4)],
              "sumo_wreck_black" if i % 2 else "sumo_wreck_yellow")
    solid([["a0_3", "a0_2", "a0_1", "a0_0"], ["a4_0", "a4_1", "a4_2", "a4_3"]], "sumo_wreck_black")
    # the hub on the axis is only to look at, nothing gets up there
    ring = [(HUB * cos(pi / 8 + pi / 4 * k), HUB * sin(pi / 8 + pi / 4 * k)) for k in range(8)]
    for k in range(8):
        (y, z), (v, w) = ring[k], ring[(k + 1) % 8]
        faces.append(("sumo_wreck_steel", [(0.6, y, z), (-0.6, y, z), (-0.6, v, w), (0.6, v, w)]))
    faces.append(("sumo_wreck_black", [(0.6, y, z) for y, z in ring]))
    faces.append(("sumo_wreck_black", [(-0.6, y, z) for y, z in reversed(ring)]))
    parts.write(HAMMER, "Sumo arena wrecking hammer", nodes, triangles, 13, -17, 6, "metal", 0.3, faces)


def wrecking_yard():
    a = Arena(35)

    def platform(x, y):
        a.put("ind_platform_10x10", x, y, -PLATFORM_TOP)

    def block(x, y, z, size):
        a.put("buildingblock_concrete", x, y, z)  # 4 x 1 x 2 m, standing on its origin
        a.lines[-1]["scale"] = [round(size[0] / 4, 4), round(size[1], 4), round(size[2] / 2, 4)]

    for s in (-1, 1):
        for x in (-15, -5, 5, 15):
            for y in (20, 30):
                platform(x, s * y)
        for y in (-25, -15, -5, 5, 15, 25):
            platform(s * 45, y)
        for y in (-5, 5):
            platform(s * 35, y)
        a.put("s_containers_40_beamng", 0, s * 33.4, turn=90)

    beam = AXIS_UP + HUB + 0.35  # its underside
    for x, y, heading, half, _ in HAMMERS:
        along = (lambda u, v: (x + u, y + v)) if heading == 0 else (lambda u, v: (x - v, y + u))
        size = (lambda u, v, w: (u, v, w)) if heading == 0 else (lambda u, v, w: (v, u, w))
        for u in range(-half + 5, half, 10):
            a.put("ind_platform_10x5", *along(u, 0), -PLATFORM_TOP, turn=heading)
        for end in (-1, 1):  # portals on the platforms: 7 m wide, the bridge is 5 m
            for v in (-4, 4):
                block(*along(end * (half + 1), v), -0.02, size(0.9, 0.9, beam - 0.78))
            block(*along(end * (half + 1), 0), beam - 0.8, size(0.8, 9.2, 0.81))
            block(*along(end * 1.05, 0), AXIS_UP - 0.6, size(0.24, 0.7, beam - AXIS_UP + 0.62))  # holds the axis
        block(*along(0, 0), beam, size(2 * half + 3.2, 1.0, 1.2))
        a.light(*along(5, 0), beam - 1, AMBER, 9, 34)

    for i in (-1, 1):
        for j in (-1, 1):
            a.spawn(i * 15.5, j * 30.5, -90 * j)
            a.spawn(i * 9.5, j * 19, 90 * j)
            a.spawn(i * 47, j * 13, 180 if i > 0 else 0)
            a.spawn(i * 33, j * 6, 0 if i > 0 else 180)
            a.light(i * 12, j * 26, 11, WHITE, 11, 40)
            a.light(i * 45, j * 18, 11, WARM, 11, 40)
        a.light(i * 40, 0, 11, WHITE, 11, 40)
        for x, y in ((-14, 25), (0, 25), (14, 25)):
            a.goal(x, i * y)
        for y in (-20, 0, 20):
            a.goal(i * (45 if y else 40), y)
    return a


def moving_parts():
    lines = ",\n".join("  " + json.dumps({
        "type": "swing", "model": HAMMER, "reach": 14, "position": [round(base.CX + x, 4), round(base.CY + y, 4), round(base.CZ + AXIS_UP, 4)],
        "heading": heading, "angle": ANGLE, "period": PERIOD, "phase": phase}) for x, y, heading, _, phase in HAMMERS)
    (base.DATA / "arenas/WreckingYard/moving.json").write_text('{ "parts": [\n' + lines + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"WreckingYard": wrecking_yard}

if __name__ == "__main__":
    hammer()
    base.main()
    moving_parts()
