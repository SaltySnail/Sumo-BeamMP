"""Makes the arena PistonAlley: the prop sumo_piston_ram, the obstacles, moving.json, and its entry in arenas.json.

Run from the repo root: python tools/moving/piston_alley.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. The prop always goes to Client/vehicles.

    O O O O O O O O     O  platform of 10 x 10 m, all at the same height
    O . . . . . . O     N  north lane, 6 m between the core and the open edge: three rams push north (up)
    O . . . . . . O     C  the core between the lanes, 40 x 8 m, with the rams inside
    O O N N N N O O     S  south lane: two rams push south (down)
    O O S S S S O O     .  open
    O . . . . . . O     The outer road is the long way round without rams.
    O O O O O O O O     (The rows y = 15 and -15 are one cell each; the core lies over the seam of the two lanes.)

A ram that is out closes its lane: past its nose is 0.5 m. In the north lane the gates open one after another from west to
east, a steady 6.5 m/s gets through all three. In the south lane they open from east to west.
"""
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "halloweenPack"), str(TOOLS / "carousel")]
import build_arenas as base  # noqa: E402
import build_parts as props  # noqa: E402

base.ART = "/art/"
PLATFORM_TOP = 0.0738  # m, the top of ind_platform_10x10.dae above its origin
CORE_X, CORE_Y, CORE_UP = 20.0, 4.0, 2.2  # half its length, half its width, its height
RAM_LONG, RAM_WIDE, RAM_LOW, RAM_HIGH = 7.0, 3.0, 0.3, 1.5
GAP, BACK, ROOF = 0.3, 0.5, 0.4  # m beside a ram, and the thickness of the wall behind it and of the roof
TRAVEL, WAIT, MOVE = 5.5, 2.5, 1.2  # top speed 7.2 m/s
CYCLE = 2 * (WAIT + MOVE)
# x, side of the core (1 north), and when it is back inside for the first time, as a part of the cycle
RAMS = ((-16, 1, 0), (0, 1, 1 / 3), (16, 1, 2 / 3), (8, -1, 1 / 2), (-8, -1, 5 / 6))
WHITE, WARM, RED, BLUE = (0.92, 0.95, 1.0), (1.0, 0.86, 0.66), (1.0, 0.16, 0.08), (0.35, 0.6, 1.0)


def ram():
    """A closed beam with its nose at x = 0. Longer than its travel, so its tail never leaves the core and nothing hooks a car"""
    props.COLORS.update({"sumo_piston_red": (0.80, 0.04, 0.02), "sumo_piston_yellow": (0.95, 0.62, 0.02), "sumo_piston_dark": (0.03, 0.03, 0.035)})
    nx, half = 4, RAM_WIDE / 2
    xs, ys, zs = [-RAM_LONG * (1 - i / nx) for i in range(nx + 1)], (-half, 0.0, half), (RAM_LOW, RAM_HIGH)
    nodes = {f"n{i}_{j}_{k}": (x, y, z) for i, x in enumerate(xs) for j, y in enumerate(ys) for k, z in enumerate(zs)}
    quads = []  # corners counterclockwise from outside
    for i in range(nx):
        color = "sumo_piston_yellow" if i % 2 else "sumo_piston_dark"
        for j in range(2):
            quads.append((color, ((i, j, 1), (i + 1, j, 1), (i + 1, j + 1, 1), (i, j + 1, 1))))
            quads.append(("sumo_piston_dark", ((i, j, 0), (i, j + 1, 0), (i + 1, j + 1, 0), (i + 1, j, 0))))
        quads.append((color, ((i, 0, 0), (i + 1, 0, 0), (i + 1, 0, 1), (i, 0, 1))))
        quads.append((color, ((i + 1, 2, 0), (i, 2, 0), (i, 2, 1), (i + 1, 2, 1))))
    for j in range(2):
        quads.append(("sumo_piston_red", ((nx, j, 0), (nx, j + 1, 0), (nx, j + 1, 1), (nx, j, 1))))
        quads.append(("sumo_piston_dark", ((0, j + 1, 0), (0, j, 0), (0, j, 1), (0, j + 1, 1))))
    triangles, faces = [], []
    for color, corners in quads:
        a, b, c, d = ("n%d_%d_%d" % q for q in corners)
        triangles += [[a, b, c], [a, c, d]]
        faces.append((color, [nodes[n] for n in (a, b, c, d)]))
    # slippery: a ram that goes back must not take along a car that leans on its side
    props.write("sumo_piston_ram", "Sumo arena piston", nodes, triangles, RAM_LONG + TRAVEL + 2, -6, 9, "metal", 0.2, faces)


def piston_alley():
    a = base.Arena(30, deep=9)

    def block(x0, x1, y0, y1, z0, z1):
        a.put("buildingblock_concrete", (x0 + x1) / 2, (y0 + y1) / 2, z0)  # 4 x 1 x 2 m, standing on its origin
        a.lines[-1]["scale"] = [round((x1 - x0) / 4, 4), round(y1 - y0, 4), round((z1 - z0) / 2, 4)]

    for i in range(8):
        for j in range(6):
            x, y = -35 + 10 * i, -25 + 10 * j
            if abs(x) == 35 or abs(y) != 15:
                a.put("ind_platform_10x10", x, y, -PLATFORM_TOP)
    room, at = RAM_WIDE / 2 + GAP, -CORE_X
    for x, side, _ in sorted(RAMS):
        block(at, x - room, -CORE_Y, CORE_Y, 0, CORE_UP)
        block(x - room, x + room, *sorted((-side * CORE_Y, -side * (CORE_Y - BACK))), 0, CORE_UP - ROOF)
        block(x - room, x + room, -CORE_Y, CORE_Y, CORE_UP - ROOF, CORE_UP)
        a.light(x, side * 7.5, 5.5, RED, 4, 13)  # where it strikes
        at = x + room
    block(at, CORE_X, -CORE_Y, CORE_Y, 0, CORE_UP)

    for s in (-1, 1):
        for y in (-25, -15, -5, 5, 15, 25):
            a.spawn(s * 35, y, 0 if s < 0 else 180)
        for y in (-25, 25):
            a.spawn(s * 25, y, 0 if s < 0 else 180)
            a.light(s * 32, y, 13, WARM, 11, 42)
        a.light(s * 30, 0, 13, WHITE, 11, 42)
        a.light(0, s * 25, 13, WARM, 11, 42)
        a.light(0, s * 9, 13, WHITE, 9, 36)
        a.light(0, s * 15, -13, BLUE, 14, 42)
    # in the lanes a zone lies exactly between two rams
    for x, y in ((-30, 0), (30, 0), (-8, 7), (8, 7), (0, -7), (0, 25), (0, -25), (-35, -25), (35, 25)):
        a.goal(x, y)
    return a


def moving_parts():
    lines = ",\n".join("  " + json.dumps({
        "type": "slide", "model": "sumo_piston_ram", "reach": 3, "position": [round(base.CX + x, 4), round(base.CY + side * CORE_Y, 4), base.CZ],
        "heading": 90 * side, "travel": TRAVEL, "wait": WAIT, "move": MOVE, "phase": round((1 - opens) % 1 * CYCLE, 4)}) for x, side, opens in RAMS)
    (base.DATA / "arenas/PistonAlley/moving.json").write_text('{ "parts": [\n' + lines + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"PistonAlley": piston_alley}

if __name__ == "__main__":
    ram()
    base.main()
    moving_parts()
