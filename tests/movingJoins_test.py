"""Checks that cars can get on and off the rolling drums, and that tools/moving/joins.py approved every arena with moving parts as it is now.

Run from the repo root: python tests/movingJoins_test.py
"""
import json
import sys
import unittest
from math import cos, hypot, radians, sin, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools/moving"))
import joins_stamp  # noqa: E402

HOLDS, HALF_CAR = 0.485, 0.75  # as in tools/moving/kit.py: sin of the steepest place a car stays on, m from its middle to its wheels
TESTBEDS = {"MoverTestbed"}  # one part of every kind next to each other to try them, no level to drive through
listed = json.loads((ROOT / "Server/Sumo/Data/arenas.json").read_text(encoding="utf-8"))
ARENAS = [a for a in sorted(listed) if (joins_stamp.ARENAS / a / "moving.json").exists()]


def drum_problems(part, jbeam, things):
    """What keeps a car on a drum. part: from moving.json, jbeam: of its model, things: the lines of the prefab"""
    nodes, hard, moves, collides = {}, set(), True, True
    for row in jbeam["nodes"][1:]:
        if isinstance(row, dict):
            moves, collides = not row.get("fixed", not moves), row.get("collision", collides)
        elif moves and len(row) > 3:
            nodes[row[0]] = row[1:4]
            if collides:
                hard.add(row[0])
    size = {k: hypot(p[1], p[2]) for k, p in nodes.items()}
    most = max(size.values())
    ends = [f(nodes[k][0] for k in nodes if size[k] > most * 0.85) for f in (min, max)]
    radius = max(size[k] for k in nodes if min(abs(nodes[k][0] - e) for e in ends) < 0.01)
    found = []
    if any(size[k] > radius * 0.9 for k in hard):
        found.append("nodes on its round side collide and catch tyres")
    use = radius * HOLDS + HALF_CAR
    needed = radius - sqrt(radius * radius - use * use)
    x, y, z = part["position"]
    c, s = cos(radians(part["heading"])), sin(radians(part["heading"]))
    for e in ends:
        near = [o["position"] for o in things if "Cradle" in o.get("shapeName", "")
                and hypot(o["position"][0] - x - e * c, o["position"][1] - y - e * s) < 1]
        if not near:
            found.append("nothing leads onto it at an end (kit.cradle)")
        elif z + radius - max(p[2] for p in near) < needed - 0.03:
            found.append(f"its top is less than {needed:.2f} m above the floor (kit.drum_rise)")
    return found


class MovingJoins(unittest.TestCase):
    def test_drums(self):
        drums = 0
        for arena in ARENAS:
            text = (joins_stamp.ARENAS / arena / "obstacles.prefab.json").read_text(encoding="utf-8")
            things = [json.loads(line) for line in text.splitlines() if line.strip()]
            for part in joins_stamp.drives_on(arena):
                if part["type"] == "roll":
                    drums += 1
                    model = part["model"]
                    jbeam = json.loads((ROOT / f"Client/vehicles/{model}/{model}.jbeam").read_text(encoding="utf-8"))[model]
                    self.assertEqual(drum_problems(part, jbeam, things), [], f"{arena}: {model}")
        self.assertGreaterEqual(drums, 7)

    def test_joints_approved(self):
        passed = json.loads(joins_stamp.PASSED.read_text(encoding="utf-8"))
        old = [a for a in ARENAS if a not in TESTBEDS and passed.get(a) != joins_stamp.stamp(a)]
        self.assertEqual(old, [], "changed since their joints were checked. Run: blender -b --factory-startup --python "
                                  "tools/moving/joins.py -- " + " ".join(old) + " --approve")


if __name__ == "__main__":
    unittest.main()
