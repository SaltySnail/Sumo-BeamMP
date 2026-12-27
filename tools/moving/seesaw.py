"""Makes the arena Seesaw: its props Client/vehicles/sumo_seesaw_* and its obstacles, moving parts, goals, spawns and safezone time.

Run from the repo root: python tools/moving/seesaw.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. The props always go to Client/vehicles.

              B B = B B              B  bank, fixed floor, 20 x 50 m
    I I       B B   B B              I  island, fixed floor, 20 x 20 m
    I I # # # B B   B B              =  roller: tilts to its long, open sides
              B B = B B              #  seesaw: its two ends go up and down
              B B   B B # # # I I    The rollers bridge 20 m, the seesaws 15 m.
              B B   B B       I I
              B B = B B
"""
import json
import sys
from math import sqrt
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "halloweenPack"), str(TOOLS / "carousel")]
import build_arenas as base  # noqa: E402
import build_parts as props  # noqa: E402
from build_arenas import Arena  # noqa: E402

base.ART = "/art/"
props.COLORS.update({"sumo_seesaw_ice": (0.42, 0.68, 0.85), "sumo_seesaw_red": (0.75, 0.07, 0.04), "sumo_seesaw_green": (0.03, 0.36, 0.20),
                     "sumo_seesaw_white": (0.9, 0.9, 0.88), "sumo_seesaw_yellow": (0.95, 0.62, 0.02), "sumo_seesaw_dark": (0.05, 0.06, 0.09)})
ICE, RED, GREEN, PALE, YELLOW, DARK = (f"sumo_seesaw_{c}" for c in ("ice", "red", "green", "white", "yellow", "dark"))

PLATFORM_TOP = 0.0738  # m, the top of ind_platform_10x10.dae above its origin
DEEP = 2.4
ROLLER = (19.2, 9.6)  # m along and across its axis
SEESAW = (12.0, 14.3)
ROLLERS = ((17.5, 13, 11, 2.75), (0, 16, 8, 2), (-17.5, 13, 11, 8.25))  # y, degrees, period and phase in s: all start at a full tilt
SEESAWS = ((-37.5, 10, 2.5), (37.5, -10, 7.5))  # x, y and phase: they start with the end at the bank down
SEESAW_ANGLE, SEESAW_PERIOD = 5, 10
WHITE, WARM, BLUE = (0.92, 0.95, 1.0), (1.0, 0.86, 0.66), (0.35, 0.6, 1.0)


def deck(model, title, size, cells, below, bottom_y, bands, ground):
    """A closed deck that tilts around the x axis, its top is at z = 0.
    below: which nodes of the top's rim also have one at the bottom, in x and y. bottom_y: half the bottom's size in y.
    bands: (up to this distance from the axis in m, colour)"""
    hx, hy = size[0] / 2, size[1] / 2
    nx, ny = cells
    ax, ay = [-hx + size[0] * i / nx for i in range(nx + 1)], [-hy + size[1] * j / ny for j in range(ny + 1)]
    nodes = {f"t{i}_{j}": (ax[i], ay[j], 0) for i in range(nx + 1) for j in range(ny + 1)}
    triangles = []
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = f"t{i}_{j}", f"t{i + 1}_{j}", f"t{i + 1}_{j + 1}", f"t{i}_{j + 1}"
            triangles += [[a, b, c], [a, c, d]]
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    nodes["b"] = (0, 0, -DEEP)
    low = "b0_0"
    for k, (i, j) in enumerate(rim):  # counterclockwise from above
        if i in below[0] and j in below[1]:
            nodes[f"b{i}_{j}"] = (ax[i], ay[j] * bottom_y / hy, -DEEP)
        u, v = rim[(k + 1) % len(rim)]
        triangles.append([low, f"t{u}_{v}", f"t{i}_{j}"])
        if u in below[0] and v in below[1]:
            triangles += [[low, f"b{u}_{v}", f"t{u}_{v}"], ["b", f"b{u}_{v}", low]]
            low = f"b{u}_{v}"

    faces, edge, inner = [], 0.4, 0
    for to, color in bands:
        for low, high in ((inner, to), (-to, -inner)) if inner else ((-to, to),):
            faces.append((color, [(-hx + edge, low, 0), (hx - edge, low, 0), (hx - edge, high, 0), (-hx + edge, high, 0)]))
        inner = to
    for s in (-1, 1):
        x, y = sorted((s * hx, s * (hx - edge))), sorted((s * hy, s * inner))
        faces.append((YELLOW, [(x[0], -hy, 0), (x[1], -hy, 0), (x[1], hy, 0), (x[0], hy, 0)]))
        faces.append((YELLOW, [(-hx + edge, y[0], 0), (hx - edge, y[0], 0), (hx - edge, y[1], 0), (-hx + edge, y[1], 0)]))
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

    def at(corner, z):
        return corner[0] * hx, corner[1] * (hy + (hy - bottom_y) * z / DEEP), z
    for k, a in enumerate(corners):
        b = corners[(k + 1) % 4]
        faces.append((YELLOW, [at(a, -0.35), at(b, -0.35), at(b, 0), at(a, 0)]))
        faces.append((DARK, [at(a, -DEEP), at(b, -DEEP), at(b, -0.35), at(a, -0.35)]))
    faces.append((DARK, [at(c, -DEEP) for c in reversed(corners)]))
    props.write(model, title, nodes, triangles, max(hx, hy) + 4.3, -DEEP - 5, 9, ground, 0.9, faces)


def parts():
    # packed snow: a car stands still on it, but slides on once it slips
    deck("sumo_seesaw_roller", "Sumo arena rolling deck", ROLLER, (8, 4), ((0, 2, 4, 6, 8), (0, 2, 4)), ROLLER[1] / 2,
         ((0.25, PALE), (2.4, ICE), (4.4, RED)), "snow_packed")
    # its bottom is shorter: everything stays within a circle around the axis, so the ends keep their distance to the floor
    deck("sumo_seesaw_deck", "Sumo arena seesaw", SEESAW, (5, 6), ((0, 2, 3, 5), (0, 2, 4, 6)), sqrt((SEESAW[1] / 2) ** 2 - DEEP ** 2) - 0.01,
         ((0.25, PALE), (6.75, GREEN)), "asphalt")


def seesaw():
    a = Arena(45, deep=10)

    def wall(x, y, width):
        """Below the edge of the floor at x: a car on the low side of a deck must not get under it"""
        a.put("buildingblock_concrete", x, y, -4.0)  # 4 x 1 x 2 m, standing on its origin
        a.lines[-1]["scale"] = [0.25, width, 1.99]

    for s in (-1, 1):  # the west side, and the east side turned half a turn
        for y in range(-20, 21, 10):
            for x in (15, 25):
                a.put("ind_platform_10x10", s * x, y, -PLATFORM_TOP)
        for x in (50, 60):
            for y in (5, 15):
                a.put("ind_platform_10x10", s * x, -s * y, -PLATFORM_TOP)
        for y, *_ in ROLLERS:
            wall(s * 10.52, y, 12)
        wall(s * 29.42, -s * 10, 16)
        wall(s * 45.52, -s * 10, 16)
        for y in (18, 0, -18):
            a.goal(s * 20, y)
            a.light(s * 20, y, 14, WHITE, 11, 42)
        a.goal(s * 55, -s * 10)
        facing = 180 if s > 0 else 0
        for x, y in ((23, 21), (17, 13), (23, 4), (17, -4), (23, -13), (17, -21), (58, 4), (58, 16)):
            a.spawn(s * x, -s * y, facing)
        a.light(s * 55, -s * 10, 14, WARM, 11, 42)
        a.light(s * 37.5, -s * 10, 12, WARM, 9, 38)
        a.light(0, s * 17.5, 12, WHITE, 9, 38)
        a.light(s * 37.5, -s * 10, -12, BLUE, 14, 42)
        a.light(0, s * 9, -12, BLUE, 14, 42)
    a.light(0, 0, 13, WARM, 9, 38)
    return a


def moving_parts():
    def swing(model, x, y, heading, angle, period, phase):
        return {"type": "swing", "model": model, "reach": 11, "position": [round(base.CX + x, 4), round(base.CY + y, 4), base.CZ],
                "heading": heading, "angle": angle, "period": period, "phase": phase}
    out = [swing("sumo_seesaw_roller", 0, y, 0, angle, period, phase) for y, angle, period, phase in ROLLERS]
    out += [swing("sumo_seesaw_deck", x, y, 90, SEESAW_ANGLE, SEESAW_PERIOD, phase) for x, y, phase in SEESAWS]
    lines = ",\n".join("  " + json.dumps(p) for p in out)
    (base.DATA / "arenas/Seesaw/moving.json").write_text('{ "parts": [\n' + lines + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"Seesaw": seesaw}

if __name__ == "__main__":
    parts()
    base.main()
    moving_parts()
