"""Looks for slots where a car hangs instead of falling: a drop beside the floor with something solid right behind it. joins.py looks at
gaps up to 0.6 m between two floors, this at 0.35 to 2.8 m between a floor and whatever is solid there. Run from the repo root:
blender -b --factory-startup --python tools/moving/slots.py -- <arena> ...
Prints SLOT lines, exits with 1 when there are any. What stands beside a floor belongs against its edge, or 3 m away. Only what stands still.
"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import joins  # noqa: E402
import render  # noqa: E402

NEAR, FAR = 0.35, 2.8  # m: over a smaller slot a wheel rolls or only dips in, a car falls through a wider one
HEIGHTS = (-0.35, 0.15, 0.6, 1.0)  # m above the floor at which the nose or the side of a car leans on something
LONG = 1.0  # m, a shorter one is only a corner or a post
ALONG = 0.25
ABOVE = 3.0  # m above the highest goal or spawn no car gets


def slots(arena):
    scene = joins.Scene(joins.pieces(arena, False))
    entry = json.loads((render.DATA / "arenas.json").read_text(encoding="utf-8")).get(arena, {})
    heights = [g["z"] - check.CENTER.z for g in entry.get("goals", []) + entry.get("spawnLocations", [])] or [-1e9, 1e9]
    lowest, highest = min(heights) - joins.LOWEST, max(heights) + ABOVE
    sides, found = defaultdict(list), []
    key = lambda p: (round(p.x, 3), round(p.y, 3), round(p.z, 3))  # noqa: E731
    for f, face in enumerate(scene.faces):
        a, b, c = (scene.points[i] for i in face)
        n = (b - a).cross(c - a)
        if n.length > 1e-7 and abs(n.normalized().z) >= joins.FLOOR:
            for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
                sides[frozenset((key(p), key(q)))].append((f, p, q, r))
    for same in sides.values():
        f, p, q, r = same[0]
        way = Vector((q.x - p.x, q.y - p.y, 0))
        if len({s[0] for s in same}) > 1 or max(p.z, q.z) < lowest or min(p.z, q.z) > highest or way.length < 0.05:
            continue
        out = Vector((way.y, -way.x, 0)).normalized()
        if out.dot(r - p) > 0:
            out = -out
        count = max(1, round(way.length / ALONG))
        for i in range(count):
            at = p.lerp(q, (i + 0.5) / count)
            top, back = scene.floor(at - out * 0.01), scene.floor(at - out * 1.5)
            if top is None or abs(top[0] - at.z) > 0.02 or back is None or abs(back[0] - at.z) > 0.6:
                continue  # something lies over it, or it is only a narrow beam
            if scene.tree.ray_cast(at - out * 0.5 + joins.UP * 0.3, joins.UP, 1.2)[0] or scene.tree.ray_cast(at - out * 1.2 + joins.UP * 0.4, out, 1.2)[0]:
                continue  # no car gets there
            wide, what = FAR + 1, None
            for h in HEIGHTS:
                hit = scene.tree.ray_cast(at + out * 0.005 + joins.UP * h, out, FAR)
                if hit[0] is not None and hit[3] < wide:
                    wide, what = hit[3], scene.owner[hit[2]]
            if not NEAR <= wide <= FAR or scene.floor(at + out * wide / 2, 0.3, 0.7) is not None:
                continue
            found.append((wide, at, out, scene.owner[f], what, way.length / count))
    groups = []
    for e in sorted(found, key=lambda e: e[0]):
        for g in groups:
            if g[0][3:5] == e[3:5] and any((e[1] - o[1]).length < 0.6 for o in g):
                g.append(e)
                break
        else:
            groups.append([e])
    bad = 0
    for g in sorted(groups, key=lambda g: -sum(e[5] for e in g)):
        long = sum(e[5] for e in g)
        if long < LONG:
            continue
        bad += 1
        m = sum((e[1] for e in g), Vector()) / len(g)
        print(f"SLOT {arena}: {g[0][0]:.2f} to {g[-1][0]:.2f} m wide, {long:.1f} m long, between {scene.names[g[0][3]]} and {scene.names[g[0][4]]} around {m.x:.1f}, {m.y:.1f}, {m.z:.1f}")
    return bad


if __name__ == "__main__":
    total = sum(slots(name) for name in sys.argv[sys.argv.index("--") + 1:])
    print("SLOTS", total)
    sys.stdout.flush()
    os._exit(1 if total else 0)
