"""Checks arenas with moving parts with their real models. Run from the repo root:
blender -b --factory-startup --python tools/moving/check.py -- <arena> ...
Prints PROBLEM lines and exits with 1 when something is wrong. What only play can tell, like fun, it does not know.
It also drives: a careful car of 8 m/s that avoids every part and waits for the ones it can ride has to reach every goal in time,
from every spawn at the start and from every other goal at some moments later on.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from math import ceil, pi
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402  its part_matrix and materials

ROOT, CENTER = render.ROOT, render.CENTER
LOW, HIGH = Vector((-246, 78, 400)) - CENTER, Vector((30, 400, 526)) - CENTER  # the free space in the hall
GAP, FLOOR, ROOM = 0.15, 0.6, 2.2  # a drum may come closer, see SLIT. m a part stays away from everything, m a goal or spawn is above a floor at most, m free above it
SLIT, CLOSE = 0.015, ("roll", "lift", "swing", "slide")  # m, the same for parts that a car drives onto: wheels may not feel the gap
# A plate that slides under the end of a slope: that end lies this close above it, more is a step for wheels. Parts and fixed things don't collide
LIPS = {("NeonArcade", "sumo_na_midpusher"): 0.008}
problems = 0


def problem(arena, text):
    global problems
    problems += 1
    print(f"PROBLEM {arena}: {text}")


def shapes(file, cache={}):
    """(visual, collision) as lists of (points, triangles), and the names of the materials"""
    if file not in cache:
        before = set(bpy.data.objects)
        bpy.ops.wm.collada_import(filepath=str(file))
        bpy.context.view_layer.update()
        found = ([], [], set())
        new = [o for o in bpy.data.objects if o not in before]
        for o in [o for o in new if not render.far_away(o, new)]:
            if o.type == "MESH":
                o.data.calc_loop_triangles()
                solid = o.name.lower().startswith("colmesh")
                found[solid].append(([o.matrix_world @ v.co for v in o.data.vertices], [tuple(t.vertices) for t in o.data.loop_triangles]))
                if not solid:
                    found[2].update(m.name.split(".")[0] for m in o.data.materials if m)
                    if re.search(r"\d$", o.name.split(".")[0]) and not render.LOD.search(o.name):
                        print(f"NOTE {file.name}: the mesh name {o.name} ends in a digit, the game takes that for a level of detail")
        for o in [o for o in bpy.data.objects if o not in before]:
            bpy.data.objects.remove(o, do_unlink=True)
        cache[file] = found
    return cache[file]


def cycle(part):
    if part["type"] in ("arm", "turntable", "roll"):
        return 2 * pi / max(0.05, abs(part["speedStart"]))
    if part["type"] == "swing":
        return part["period"]
    return sum(part[k] for k in ("wait", "warn", "out", "hold", "back")) if "out" in part else 2 * (part["wait"] + part["move"])


FLAT, STEP_HIGH = 0.3, 0.04  # m a platform next to a turning floor is higher or lower at most, m a wheel gets over without a bump
CORNER = 8  # degrees along the edge of a turning floor in which the corner of a platform bends away from it


def rim(arena, name, part, where, faces, solid):
    """Drives over the edge of a turning floor in every direction: a gap or a lip there catches wheels. Its solid rim has to go on under
    the edge of the platforms, that is why a turntable may touch fixed things up to the height of its floor"""
    o, down = render.part_matrix(part, 0).translation, Vector((0, 0, -1))
    flat = [f for f in faces if all(abs(where[i].z) < 0.1 for i in f)]
    if not flat:
        return
    edges = [max(Vector(where[i][:2]).length for f in flat for i in f)]
    inner = min(Vector(where[i][:2]).length for f in flat for i in f)
    if inner > 5:  # a ring, with something in the middle
        edges.append(inner)
    turns = [BVHTree.FromPolygons([render.part_matrix(part, t) @ p for p in where], faces) for t in (0, 0.31)]
    for edge in edges:
        bad = []  # per half degree: the highest step, the widest gap
        for half in range(720):
            a = half * pi / 360 + 0.001
            way, step, wide = Vector((np.cos(a), np.sin(a), 0)), 0, 0
            for tree in turns:
                before, gap = None, 0
                for i in range(56):
                    p = o + way * (edge - 0.7 + 0.025 * i) + Vector((0, 0, 1))
                    hits = [h[0].z - o.z for h in (tree.ray_cast(p, down, 1 + FLAT), solid.ray_cast(p, down, 1 + FLAT)) if h[0] is not None]
                    if not hits:
                        gap += 0.025
                        continue
                    if before is not None:
                        step, wide = max(step, abs(max(hits) - before)), max(wide, gap)
                    before, gap = max(hits), 0
            bad.append((step, wide))
        wrong = [step > STEP_HIGH or wide > 0 for step, wide in bad]
        first = next((i for i in range(720) if not wrong[i]), 0)
        runs, run = [], []
        for i in [(first + j) % 720 for j in range(721)]:
            if wrong[i]:
                run.append(i)
            elif run:
                runs.append(run)
                run = []
        if all(wrong):
            runs = [list(range(720))]
        smooth = [bad[i] for i in range(720) if not wrong[i]]
        print(f"{arena} {name}: its edge at {edge:.1f} m has steps of {max([b[0] for b in smooth], default=0) * 100:.1f} cm at most, platforms bend away from it in {[len(q) / 2 for q in runs]} degrees")
        for q in runs:
            if len(q) / 2 > CORNER:
                problem(arena, f"{name}: a gap or lip at its edge from {q[0] / 2:.0f} to {q[-1] / 2:.0f} degrees, up to {max(bad[i][1] for i in q) * 100:.0f} cm wide and {max(bad[i][0] for i in q) * 100:.0f} cm high: wheels catch on it")


DECOR_ROOM, DECOR_HIGH = 3.0, 3.0  # m around and above a goal or spawn where a decor part may never be

SPEED, STEP = 8.0, 0.2  # m/s, s. A car moves one square of 1.6 m per step
SQUARE = SPEED * STEP
CLIMB, DROP, BODY = 1.3, 4.0, 1.4  # m up and down to the next square, height of a car
LAYERS = 3  # floors above each other


def drive(arena, entry, bodies, solid):
    """Where a car can be at every moment: per square of the map a layer for each fixed floor above it and one for each part.
    Everything is a bit per place it left from, so one run does them all"""
    low = [-60.137, -60.071]  # not a round number: a ray right along the edge of a triangle can miss both sides
    n = int(-2 * low[0] / SQUARE) + 1
    down, up = Vector((0, 0, -1)), Vector((0, 0, 1))
    xy = [(low[0] + i * SQUARE, low[1] + j * SQUARE) for i in range(n) for j in range(n)]
    floors = np.full((LAYERS, n * n), np.nan)
    for c, (x, y) in enumerate(xy):
        z, layer = 45.0, 0
        while layer < LAYERS:
            hit = max((solid.ray_cast(Vector((x + d, y + d, z)), down, z + 25) for d in (0, 0.13)), key=lambda h: h[0].z if h[0] else -99)
            if hit[0] is None:
                break
            z = hit[0].z - 0.05
            if hit[1].z < 0.6:
                continue
            top = hit[0] + Vector((0, 0, 0.15))
            if solid.ray_cast(top, up, BODY)[0] is None and all(  # not a narrow beam
                    any(solid.ray_cast(top + Vector((dx * d, dy * d, 0.6)), down, 1.6)[0] is not None for d in (1, 0.8, -0.8, -1)) for dx, dy in ((0.5, 0), (0, 0.5))):
                floors[layer, c] = hit[0].z
                layer += 1
    ways = [(1, 0), (0, 1), (-1, 0), (0, -1)]

    def shift(a, way, fill):  # what the square on the other side of the step has
        b = np.full(a.shape, fill, a.dtype).reshape(*a.shape[:-1], n, n)
        a = a.reshape(b.shape)
        i, j = way
        b[..., max(0, i):n + min(0, i), max(0, j):n + min(0, j)] = a[..., max(0, -i):n + min(0, -i), max(0, -j):n + min(0, -j)]
        return b.reshape(*b.shape[:-2], n * n)
    # fixed walls between a square and the next, per layer of fixed floor
    open_ = {}
    for way in ways:
        ok = np.zeros((LAYERS, n * n), bool)
        for layer in range(LAYERS):
            for c in np.flatnonzero(~np.isnan(floors[layer])):
                start = Vector((*xy[c], floors[layer, c] + 0.9))
                ok[layer, c] = solid.ray_cast(start, Vector((*way, 0)), SQUARE)[0] is None
        open_[way] = ok
    count = LAYERS + len(bodies)
    spawns, goals = entry["spawnLocations"], entry["goals"]
    assert len(goals) + len(spawns) <= 64
    center = [Vector((g["x"], g["y"], g["z"])) - CENTER for g in [*goals, *spawns]]
    local = [(BVHTree.FromPolygons(where, faces), max(Vector((p.x, p.y)).length if part["type"] in ("arm", "turntable", "lift") else p.length for p in where) + 1.5) for part, where, faces in bodies]
    squares = np.array(xy)

    def moving(t):
        """Per part: how high its top is where one can ride it, and which fixed floors it is in the way of"""
        tops, blocked = np.full((len(bodies), n * n), np.nan), np.zeros((LAYERS, n * n), bool)
        for k, (part, _, _) in enumerate(bodies):
            m = render.part_matrix(part, t)
            back, turn, (tree, reach) = m.inverted(), m.to_3x3().inverted(), local[k]
            o = m.translation
            fast = part["type"] in ("arm", "punch") or part["type"] == "snap" or part["type"] == "slide" and part["travel"] / 2 * pi / part["move"] > 4
            for c in np.flatnonzero((squares[:, 0] - o.x) ** 2 + (squares[:, 1] - o.y) ** 2 < reach ** 2):
                p = Vector((*xy[c], 45))
                hit = tree.ray_cast(back @ p, turn @ down, 70)
                for dx, dy in ((0.45, 0), (-0.45, 0), (0, 0.45), (0, -0.45)):  # a car reaches over the gap between a part and the floor
                    if hit[0] is None:
                        hit = tree.ray_cast(back @ (p + Vector((dx, dy, 0))), turn @ down, 70)
                z = 45 - hit[3] if hit[0] is not None else None
                if z is not None and not fast and (m.to_3x3() @ hit[1]).z > 0.8:
                    tops[k, c] = z
                for layer in range(LAYERS):
                    f = floors[layer, c]
                    if not np.isnan(f) and not blocked[layer, c]:
                        near = tree.find_nearest(back @ Vector((*xy[c], f + 0.9)), 1.3)
                        blocked[layer, c] = near[0] is not None and (m @ near[0]).z > f + 0.35  # lower is a platform next to it
        return tops, blocked

    reached = {}
    late = [40.0, 137.0, 251.0]
    for start in [0.0, *late]:
        first = range(len(goals)) if start else range(len(goals), len(center))
        bits, seen = np.zeros((count, n * n), np.uint64), np.zeros((count, n * n), np.uint64)
        limit = int(min(120, entry["safezoneTime"] * 1.5) / STEP)
        everyone, wanted = np.uint64(sum(1 << i for i in first)), {}
        for step in range(limit):
            tops, blocked = moving(start + step * STEP)
            height = np.vstack([np.where(blocked, np.nan, floors), tops])
            if step == 0:
                for i in first:
                    away = (squares[:, 0] - center[i].x) ** 2 + (squares[:, 1] - center[i].y) ** 2 + (np.nan_to_num(floors, nan=1e3) - center[i].z) ** 2 * 9
                    bits[:LAYERS][away < (2.6 if start == 0 else 4.5) ** 2] |= np.uint64(1 << i)
            here = ~np.isnan(height)
            bits[~here] = 0
            new = bits.copy()
            for way in ways:
                a, h = shift(bits, way, 0), shift(height, way, np.nan)
                a[:LAYERS][~shift(open_[way], way, False)] = 0
                for target in range(count):
                    with np.errstate(invalid="ignore"):
                        rise = height[target] - h
                        ok = (rise < (CLIMB if target < LAYERS else 0.5)) & (rise > -DROP)
                    new[target] |= np.bitwise_or.reduce(np.where(ok, a, 0), axis=0)
            for target in range(count):  # onto or off a part without moving
                with np.errstate(invalid="ignore"):
                    rise = height[target] - height
                    new[target] |= np.bitwise_or.reduce(np.where((rise < 0.4) & (rise > -DROP), bits, 0), axis=0)
            bits = new
            for g in range(len(goals)):
                near = ((squares[:, 0] - center[g].x) ** 2 + (squares[:, 1] - center[g].y) ** 2 < 3.2 ** 2) & (np.abs(np.nan_to_num(floors, nan=1e3) - center[g].z) < 1.5)
                got = np.bitwise_or.reduce(bits[:LAYERS][near], initial=np.uint64(0)) if near.any() else np.uint64(0)
                for i in first:
                    if (g, i) not in wanted and int(got) >> i & 1:
                        wanted[g, i] = step * STEP
            if len(wanted) == len(goals) * len(first):
                break
        for g in range(len(goals)):
            for i in first:
                reached[start, i, g] = wanted.get((g, i))
    never = {(i, g) for (_, i, g), t in reached.items() if t is None}
    for g in range(len(goals)):
        lost = sorted(i for i, other in never if other == g)
        if lost:
            problem(arena, f"goal {g} at {center[g].x:.0f}, {center[g].y:.0f} can't be reached from " + ", ".join(
                f"{'goal' if i < len(goals) else 'spawn'} at {center[i].x:.0f}, {center[i].y:.0f}" for i in lost[:4]) + (" .." if len(lost) > 4 else ""))
    times = [(t, k) for k, t in reached.items() if t is not None]
    if times:
        worst, (start, i, g) = max(times)
        print(f"{arena}: slowest way {worst:.1f} s of {entry['safezoneTime']} s, from {center[i].x:.0f}, {center[i].y:.0f} to goal {g} at {start:.0f} s; half of the ways take under {sorted(t for t, _ in times)[len(times) // 2]:.1f} s")
        if worst > entry["safezoneTime"] * 0.8:
            problem(arena, "that is too slow, 80% of the safezone time is the most")


def check(arena):
    folder = render.DATA / "arenas" / arena
    entry = json.loads((render.DATA / "arenas.json").read_text(encoding="utf-8")).get(arena)
    entry = entry or json.loads((folder / "arena.json").read_text(encoding="utf-8"))
    parts = json.loads((folder / "moving.json").read_text(encoding="utf-8"))["parts"]
    points, triangles, lights, visible = [], [], 0, 0
    known = set(render.materials)
    for line in (folder / "obstacles.prefab.json").read_text(encoding="utf-8").splitlines():
        o = json.loads(line)
        lights += o["class"] == "PointLight"
        if o["class"] != "TSStatic":
            continue
        file = ROOT / "Client" / o["shapeName"].lstrip("/")
        if not file.exists():
            problem(arena, f"no model {o['shapeName']}")
            continue
        visual, collision, used = shapes(file)
        visible += sum(len(t) for _, t in visual)
        if "MovingPackAssets" in o["shapeName"] and used - known:
            problem(arena, f"{file.name}: materials without a definition: {used - known}")
        if "MovingPackAssets" in o["shapeName"] and file.stem[-1].isdigit():
            problem(arena, f"{file.name}: the name ends in a digit")
        r = o["rotationMatrix"]
        matrix = Matrix.Translation(Vector(o["position"]) - CENTER) @ Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4() @ Matrix.Diagonal((*o["scale"], 1))
        for v, _ in visual:
            for p in v:
                q = matrix @ p
                if any(q[i] < LOW[i] or q[i] > HIGH[i] for i in range(3)):
                    problem(arena, f"{file.name} sticks out of the hall at {tuple(round(c) for c in q)}")
                    break
        if o["collisionType"] != "None":
            if not collision:
                problem(arena, f"{file.name} is solid but has no collision mesh")
            for v, t in collision:
                start = len(points)
                points += [matrix @ p for p in v]
                triangles += [tuple(start + i for i in c) for c in t]
    solid = BVHTree.FromPolygons(points, triangles)

    decor = [part for part in parts if part.get("decor")]
    parts = [part for part in parts if not part.get("decor")]
    if len(parts) > 8 or len(decor) > 24:
        problem(arena, f"{len(parts)} parts, {len(decor)} decor parts")
    places = [Vector((g["x"], g["y"], g["z"])) - CENTER for g in entry["goals"] + entry["spawnLocations"]]
    for n, part in enumerate(decor):  # a shape without collision: cars drive through it, so it has to stay out of their way
        file = render.part_file(part)
        if not file.exists():
            problem(arena, f"decor {n}: no model {part['shape']}")
            continue
        visual, collision, used = shapes(file)
        visible += sum(len(t) for _, t in visual)
        if used - known:
            problem(arena, f"{file.name}: materials without a definition: {used - known}")
        points_of = [p for v, _ in visual for p in v[::max(1, len(v) // 400)]]
        closest = 1e9
        for i in range(25):
            m = render.part_matrix(part, cycle(part) * i / 25)
            for q in points_of:
                q = m @ q
                closest = min(closest, min(max(abs(q.x - g.x), abs(q.y - g.y)) if g.z - 0.5 < q.z < g.z + DECOR_HIGH else 1e9 for g in places))
        print(f"{arena} decor {n} {part['type']} {file.stem}: {len(points_of)} points looked at, {min(closest, 99):.1f} m from a goal or spawn")
        if closest < DECOR_ROOM:
            problem(arena, f"decor {n} {file.stem} comes within {closest:.1f} m of a goal or spawn, a car would drive through it")
    swept, bodies = [], []
    for n, part in enumerate(parts):
        model = part.get("model") or "sumo_" + part["type"]
        path = ROOT / "Client/vehicles" / model
        raw = json.loads((path / (model + ".jbeam")).read_text(encoding="utf-8"))[model]
        nodes, fixed = {}, False
        for row in raw["nodes"][1:]:
            if isinstance(row, dict):
                fixed = row.get("fixed", fixed)
            elif not fixed:
                nodes[row[0]] = Vector(row[1:4])
        order = {k: i for i, k in enumerate(nodes)}
        faces = [tuple(order[k] for k in row) for row in raw["triangles"][1:] if isinstance(row, list)]
        where = list(nodes.values())
        longest = max((where[a] - where[b]).length for f in faces for a, b in zip(f, f[1:] + f[:1]))
        if longest > 4.5:
            print(f"NOTE {arena}: {model} has collision triangles {longest:.1f} m long, cars sink into those")
        bodies.append((part, where, faces))
        volume = sum(where[a].dot(where[b].cross(where[c])) for a, b, c in faces)
        if volume <= 0:
            problem(arena, f"{model} is inside out")
        vehicle = json.loads((path / "main.materials.json").read_text(encoding="utf-8"))
        root = ET.parse(path / (model + ".dae")).getroot()
        used = {m.get("name") for m in root.iter("{http://www.collada.org/2005/11/COLLADASchema}material")}
        if {m.removesuffix("-material") for m in used} - set(vehicle):
            problem(arena, f"{model}: materials without a definition: {used - set(vehicle)}")
        if not any(node.get("name") == model + "_mesh" for node in root.iter("{http://www.collada.org/2005/11/COLLADASchema}node")):
            problem(arena, f"{model}.dae has no mesh {model}_mesh")
        length = cycle(part)
        steps = min(400, max(60, ceil(length / 0.05)))
        nearest, fastest, before = (1e9, None, 0), 0, None
        flush = part["position"][2] - CENTER.z + 0.05 if part["type"] == "turntable" else -1e9  # up to here a turning floor may touch, see rim
        if part["type"] == "turntable":
            rim(arena, f"part {n} {model}", part, where, faces, solid)
        for i in range(steps + 1):
            t = length * i / steps
            m = render.part_matrix(part, t)
            now = [m @ p for p in where]
            if any(max(points[k].z for k in triangles[s]) > flush for s, _ in solid.overlap(BVHTree.FromPolygons(now, faces))):
                nearest = min(nearest, (0, None, t), key=lambda e: e[0])
            for p in now:
                hit = solid.find_nearest(p, 1.0)
                if hit[0] is not None and hit[0].z > p.z and hit[3] >= LIPS.get((arena, model), 1e9):
                    continue
                if hit[0] is not None and hit[3] < nearest[0] and hit[0].z > flush:
                    nearest = (hit[3], tuple(round(c, 1) for c in p), t)
            if before:
                fastest = max(fastest, max((a - b).length for a, b in zip(now, before)) / (length / steps))
            before = now
            if i % 4 == 0:
                swept.append((n, BVHTree.FromPolygons(now, faces)))
        print(f"{arena} part {n} {part['type']} {model}: {len(nodes)} nodes, closest to something fixed {min(nearest[0], 1):.2f} m, up to {fastest:.1f} m/s, cycle {length:.1f} s")
        if nearest[0] < (SLIT if part["type"] in CLOSE else part.get("joint", GAP)):  # joint: cars drive onto it, a wide gap there is worse
            problem(arena, f"part {n} {model} is {nearest[0]:.2f} m from something fixed at {nearest[1]}, {nearest[2]:.2f} s in its cycle")

    for i in range(240):  # parts that touch each other
        t = i * 0.37
        trees = [BVHTree.FromPolygons([render.part_matrix(part, t) @ p for p in where], faces) for part, where, faces in bodies]
        for a in range(len(trees)):
            for b in range(a):
                if (a, b) not in swept and trees[a].overlap(trees[b]):
                    problem(arena, f"parts {b} and {a} go through each other at {t:.1f} s")
                    swept.append((a, b))
    swept = [s for s in swept if not isinstance(s[1], int)]

    places = [("goal", g) for g in entry["goals"]] + [("spawn", s) for s in entry["spawnLocations"]]
    for kind, g in places:
        p = Vector((g["x"], g["y"], g["z"])) - CENTER
        name = f"{kind} at {p.x:.1f}, {p.y:.1f}"
        around = ((0, 0), (1.2, 0), (-1.2, 0), (0, 1.2), (0, -1.2))
        if sum(solid.ray_cast(p + Vector((dx, dy, 0.3)), Vector((0, 0, -1)), 0.3 + FLOOR)[0] is not None for dx, dy in around) < 2:
            problem(arena, f"{name}: no floor")  # there can be a seam between two platforms right below it
        for dx, dy in around:
            up = solid.ray_cast(p + Vector((dx, dy, 0.1)), Vector((0, 0, 1)), ROOM)
            if up[0] is not None:
                problem(arena, f"{name}: something is {up[3]:.1f} m above it")
                break
        if kind == "spawn":
            for n, tree in swept:
                hit = tree.find_nearest(p + Vector((0, 0, 0.5)), 3)
                if hit[0] is not None:
                    problem(arena, f"{name}: part {n} comes within {hit[3]:.1f} m")
                    break
    spawns = [Vector((s["x"], s["y"], s["z"])) for s in entry["spawnLocations"]]
    if len(spawns) < 12 or len(entry["goals"]) < 8:
        problem(arena, f"{len(spawns)} spawns, {len(entry['goals'])} goals")
    if any((a - b).length < 4.5 for i, a in enumerate(spawns) for b in spawns[:i]):
        problem(arena, "two spawns are less than 4.5 m apart")
    if lights > 30:
        problem(arena, f"{lights} lights")
    drive(arena, entry, bodies, solid)
    print(f"{arena}: {lights} lights, {visible} visible triangles, {len(triangles)} collision triangles, {len(spawns)} spawns, {len(entry['goals'])} goals, {entry['safezoneTime']} s")
    if visible > 400000:
        problem(arena, "too many triangles")


if __name__ == "__main__":
    for name in sys.argv[sys.argv.index("--") + 1:]:
        check(name)
    print("CHECK", "failed" if problems else "ok", problems)
    sys.stdout.flush()
    if problems:
        import os
        os._exit(1)
