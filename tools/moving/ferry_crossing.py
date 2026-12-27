"""Makes the ferry prop and lays out the arena FerryCrossing.

Run from the repo root: python tools/moving/ferry_crossing.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.

           +---- P ----+         I  island, 20 x 20 m, middle at 21 m from both axes
           |           |         F  ferry, 9.36 x 9.36 m, slides 12 m between the inner halves of two islands
       +-- I  F->    I --+       P  pad of 10 x 10 m, halfway a bridge
       |      <-         |       -  bridge, 3 m wide with 7 x 7 m corners: always there, but a long way around
       P   F         F   P       The middle is open. All floors are at the same height.
       |                 |
       +-- I     F   I --+       Ferry k starts at island k and goes to island k + 1 (counterclockwise), so there is
           |           |         always one ferry at every island, or on its way to it.
           +---- P ----+
"""
import json
import sys
from math import pi
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "halloweenPack"), str(TOOLS / "carousel")]
import build_arenas as base  # noqa: E402
import build_parts as parts  # noqa: E402

base.ART = "/art/"
PLATFORM_TOP = 0.0738  # m, the top of ind_platform_10x10.dae above its origin
SAFEZONE_TIME = 55
INNER, OUTER = 11.0, 31.0  # m, the edges of an island
FERRY, TRAVEL, WAIT, MOVE = 9.36, 12.0, 4, 5.5  # m, m, s, s
DOCK = 16.0  # m, the line a ferry sails along
STUB, BRIDGE = 26.0, 47.0  # m, where a bridge leaves the island, and how far out it runs
LANE, CORNER, THICK = 3.0, 7.0, 1.0
WHITE, WARM, BLUE = (0.92, 0.95, 1.0), (1.0, 0.86, 0.66), (0.35, 0.6, 1.0)
assert TRAVEL / 2 * (pi / MOVE) ** 2 <= 2, "parked cars slide off"

parts.COLORS.update({"sumo_ferry_deck": (0.04, 0.30, 0.30), "sumo_ferry_hull": (0.55, 0.05, 0.03), "sumo_ferry_edge": (0.95, 0.62, 0.02)})


def quarter(k, x, y):
    """The point, turned k quarters counterclockwise"""
    for _ in range(k % 4):
        x, y = -y, x
    return x, y


def ferry_crossing():
    a = base.Arena(SAFEZONE_TIME)

    def platform(x, y):
        a.put("ind_platform_10x10", x, y, -PLATFORM_TOP)

    def slab(k, x0, x1, y0, y1):
        """Concrete between these edges, turned k quarters. In pieces, or its texture would be stretched"""
        pieces = max(1, round(max(x1 - x0, y1 - y0) / 7))
        for i in range(pieces):
            if x1 - x0 > y1 - y0:
                w, d = (x1 - x0) / pieces, y1 - y0
                x, y = x0 + w * (i + 0.5), (y0 + y1) / 2
            else:
                w, d = x1 - x0, (y1 - y0) / pieces
                x, y = (x0 + x1) / 2, y0 + d * (i + 0.5)
            a.put("buildingblock_concrete", *quarter(k, x, y), -THICK)  # 4 x 1 x 2 m, standing on its origin
            if k % 2:
                w, d = d, w
            a.lines[-1]["scale"] = [round(w / 4, 4), round(d, 4), THICK / 2]

    middle = (INNER + OUTER) / 2
    for k in range(4):
        for x in (INNER + 5, OUTER - 5):
            for y in (INNER + 5, OUTER - 5):
                platform(*quarter(k, x, y))
        platform(*quarter(k, 0, BRIDGE))
        for s in (-1, 1):
            half, wide = LANE / 2, CORNER / 2
            slab(k, s * STUB - half, s * STUB + half, OUTER, BRIDGE - wide)
            slab(k, s * STUB - wide, s * STUB + wide, BRIDGE - wide, BRIDGE + wide)
            slab(k, *sorted((s * 5, s * (STUB - wide))), BRIDGE - half, BRIDGE + half)
        a.goal(*quarter(k, 17, 24))  # next to the docks
        a.goal(*quarter(k, 24, 17))
        a.goal(*quarter(k, 0, BRIDGE))
        for x, y, facing in ((28, 14, 135), (28, 20.5, 180), (20.5, 28, 270), (14, 28, 315)):
            a.spawn(*quarter(k, x, y), facing + 90 * k)
        a.light(*quarter(k, middle, middle), 14, WHITE, 11, 42)
        a.light(*quarter(k, 0, DOCK), 13, WARM, 9, 38)
        a.light(*quarter(k, 0, BRIDGE), 13, WHITE, 10, 40)
        a.light(*quarter(k, 34, 34), 13, WARM, 9, 38)
    a.light(0, 0, -12, BLUE, 14, 42)
    return a


def moving_parts():
    lines = []
    for k in range(4):
        x, y = quarter(k, TRAVEL / 2, DOCK)
        lines.append("  " + json.dumps({
            "type": "slide", "model": "sumo_ferry_deck", "reach": 7, "position": [round(base.CX + x, 4), round(base.CY + y, 4), base.CZ],
            "heading": (180 + 90 * k) % 360, "travel": TRAVEL, "wait": WAIT, "move": MOVE, "phase": 0}))
    (base.DATA / "arenas/FerryCrossing/moving.json").write_text('{ "parts": [\n' + ",\n".join(lines) + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"FerryCrossing": ferry_crossing}

if __name__ == "__main__":
    parts.block("sumo_ferry_deck", "Sumo arena ferry", (FERRY, FERRY), 2.0, "sumo_ferry_deck", "sumo_ferry_hull", "sumo_ferry_edge")
    base.main()
    moving_parts()
