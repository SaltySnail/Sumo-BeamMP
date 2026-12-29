"""Checks that the pieces of an arena join smoothly, with the solid meshes that cars touch. Run from the repo root:
blender -b --factory-startup --python tools/moving/joins.py -- <arena> ... [--approve] [--seen]
Joints: walks along every edge of every surface one can drive on, over its full width, and looks what a wheel meets right behind it.
Drums (parts of type roll): drives a car with four wheels on and off at both ends, from beside the middle too, at the lowest and the
highest speed of the drum, also after it stopped on it.
Prints PROBLEM lines and exits with 1. --seen looks at the visible models instead: only gaps, for what looks like it doesn't fit.
--approve writes the arenas that pass to joins_passed.json, tests/movingJoins_test.py wants every arena with moving parts in there.
Joints that are meant to be like that are in joins_allowed.json, with the reason.
"""
import json
import os
import sys
from collections import defaultdict
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from pathlib import Path

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import joins_stamp  # noqa: E402
import render  # noqa: E402
import smooth  # noqa: E402

ALONG_GAP = 0.015  # m, gaps are measured in steps of this, so up to one too wide
STEP, GAP = 0.012, 0.06  # m: a wheel of 0.33 m sinks 1.4 mm into a gap of 6 cm
STEP_ROLL = 0.025  # m, the same at a drum: it has flat sides, so its edge goes up and down a little while it turns
HIGHEST, WIDEST = 0.35, 0.6  # m, a higher step or a wider gap is an edge of the level and no joint
FLOOR = 0.7  # the z of the normal of what one drives on: 45 degrees
SHORT = {"step": 0.5, "gap": 1.5}  # m, a shorter joint is where the corner of a piece bends away: that is only a note
LOWEST = 1.0  # m below the lowest goal or spawn: what lies deeper is no road
ALONG, OUT = 0.2, 0.015  # m between the places along an edge, and between the places looked at behind it
DOWN, UP = Vector((0, 0, -1)), Vector((0, 0, 1))
ALLOWED = json.loads((Path(__file__).parent / "joins_allowed.json").read_text(encoding="utf-8"))
problems = 0


def problem(arena, text):
    global problems
    problems += 1
    print(f"PROBLEM {arena}: {text}")


# ---------------------------------------------------------------- what there is

def pieces(arena, seen):
    """name, points, triangles of everything that stands still"""
    out, missing = [], set()
    for line in (render.DATA / "arenas" / arena / "obstacles.prefab.json").read_text(encoding="utf-8").splitlines():
        o = json.loads(line) if line.strip() else {}
        if o.get("class") != "TSStatic" or o.get("collisionType") == "None":
            continue
        file = check.ROOT / "Client" / o["shapeName"].lstrip("/")
        if not file.exists():
            missing.add(o["shapeName"])
            continue
        visual, solid, _ = check.shapes(file)
        r, scale = o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1]), o.get("scale", [1, 1, 1])
        m = Matrix.Translation(Vector(o["position"]) - check.CENTER) @ Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4() @ Matrix.Diagonal((*scale, 1))
        mesh = visual if seen or o.get("collisionType") == "Visible Mesh" else solid
        points, faces = [], []
        for v, t in mesh:
            start = len(points)
            points += [m @ p for p in v]
            faces += [tuple(start + i for i in f) for f in t]
        if faces:
            out.append((file.stem, points, faces))
    if missing:
        print(f"{arena}: not looked at, no .dae in the repo: {', '.join(sorted(missing))}")
    return out


def body(part):
    """points and triangles of a part's collision, from its jbeam"""
    model = part.get("model") or "sumo_" + part["type"]
    raw = json.loads((check.ROOT / "Client/vehicles" / model / (model + ".jbeam")).read_text(encoding="utf-8"))[model]
    nodes, fixed = {}, False
    for row in raw["nodes"][1:]:
        if isinstance(row, dict):
            fixed = row.get("fixed", fixed)
        elif not fixed:
            nodes[row[0]] = Vector(row[1:4])
    order = {k: i for i, k in enumerate(nodes)}
    return model, list(nodes.values()), [tuple(order[k] for k in row) for row in raw["triangles"][1:] if isinstance(row, list)]


def resting(part):
    """The moments at which a part lies against the floor beside it"""
    if part["type"] in ("lift", "slide"):
        half = part["wait"] + part["move"]
        return [(part["wait"] / 2 - part["phase"]) % (2 * half), (half + part["wait"] / 2 - part["phase"]) % (2 * half)]
    if part["type"] == "swing":
        return [-part["phase"] % part["period"]]
    if part["type"] == "snap" and "joint" in part:  # a floor that tilts up now and then
        return [(part["wait"] / 2 - part["phase"]) % sum(part[k] for k in ("wait", "warn", "out", "hold", "back"))]
    if part["type"] == "turntable":
        return [0, 1.3]
    return []


class Scene:
    def __init__(self, items):
        self.points, self.faces, self.names, self.owner = [], [], [n for n, _, _ in items], []
        for n, (_, points, faces) in enumerate(items):
            start = len(self.points)
            self.points += points
            self.faces += [tuple(start + i for i in f) for f in faces]
            self.owner += [n] * len(faces)
        self.tree = BVHTree.FromPolygons(self.points, self.faces) if self.faces else None

    def floor(self, p, above=0.3, below=0.9):
        """The highest surface from above to below p: its height, the z of its normal and whose it is"""
        hit = self.tree.ray_cast(p + UP * above, DOWN, above + below) if self.tree else (None,)
        return (hit[0].z, abs(hit[1].z), self.owner[hit[2]]) if hit[0] is not None else None


# ---------------------------------------------------------------- joints

def joints(scene, lowest, wanted=None):
    """(kind, size, place, whose, whose) of every place along an edge where a wheel feels something. wanted: only those of these pieces"""
    found, sides, normals = [], defaultdict(list), {}
    key = lambda p: (round(p.x, 3), round(p.y, 3), round(p.z, 3))  # noqa: E731
    for f, face in enumerate(scene.faces):
        a, b, c = (scene.points[i] for i in face)
        n = (b - a).cross(c - a)
        if n.length < 1e-7:
            continue
        n.normalize()
        if abs(n.z) < FLOOR:
            continue
        normals[f] = n
        for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
            sides[frozenset((key(p), key(q)))].append((f, p, q, r))
    for same in sides.values():
        if len({s[0] for s in same}) > 1:
            continue  # the surface just goes on
        f, p, q, r = same[0]
        way = Vector((q.x - p.x, q.y - p.y, 0))
        if max(p.z, q.z) < lowest:
            continue
        if way.length < 0.02:
            continue
        out = Vector((way.y, -way.x, 0)).normalized()
        if out.dot(r - p) > 0:
            out = -out
        me, count = scene.owner[f], max(1, round(way.length / ALONG))
        for i in range(count):
            at = p.lerp(q, (i + 0.5) / count)
            top = scene.floor(at - out * 0.004)
            if top is None or abs(top[0] - at.z) > 0.01:
                continue  # another surface lies over it, or over that one stands something
            place = at + out * 0.004
            first = None
            for j in range(int(WIDEST / OUT) + 1):
                far = 0.004 + OUT * j
                hit = scene.floor(at + out * far)
                if hit and hit[1] >= FLOOR:
                    first = far, hit
                    break
            if first is None:
                continue
            far, (z, up, other) = first
            if wanted is not None and me not in wanted and other not in wanted:
                continue
            level = at.z  # what this surface would be there is not known, so a joint of two slopes counts from the edge
            high = z - level
            # both sides have to be floor: more than a beam, and nothing right above it
            back, on = scene.floor(at - out * 0.6), scene.floor(at + out * (far + 0.6))
            if not back or not on or abs(back[0] - level) > HIGHEST or abs(on[0] - z) > HIGHEST or min(back[1], on[1]) < FLOOR:
                continue
            if scene.tree.ray_cast(at - out * 0.3 + UP * 0.35, UP, 1.0)[0] or scene.tree.ray_cast(at + out * (far + 0.3) + UP * 0.35, UP, 1.0)[0]:
                continue
            if far > GAP + ALONG_GAP and abs(high) <= HIGHEST:
                found.append(("gap", far, place, me, other))
            elif STEP + far * 0.6 < abs(high) <= HIGHEST:
                found.append(("step", abs(high), place, me, other))
    return found


def report(arena, scene, found, when=""):
    """One line per joint: what lies within 3 m of each other between the same two pieces"""
    groups = []
    for kind, size, place, a, b in sorted(found, key=lambda e: -e[1]):
        pair = (kind, *sorted((scene.names[a], scene.names[b])))
        for g in groups:
            if g[0] == pair and any((place - q).length < 3 for q in g[2]):
                g[2].append(place)
                break
        else:
            groups.append((pair, size, [place]))
    for (kind, a, b), size, places in groups:
        reason = next((r["why"] for r in ALLOWED.get(arena, []) if (sorted(r["between"]) == [a, b] if "between" in r else r["piece"] in (a, b)) and size <= r["upto"]), None)
        if len(places) * ALONG < SHORT[kind]:
            reason = "a corner that bends away"
        text = f"{kind} of {size * 100:.1f} cm between {a} and {b} at {places[0].x:.1f}, {places[0].y:.1f}, {places[0].z:.2f}, about {len(places) * ALONG:.1f} m long{when}"
        if reason:
            print(f"meant {arena}: {text}: {reason}")
        else:
            problem(arena, text)


# ---------------------------------------------------------------- drums

TRACK, BASE, WHEEL = 1.5, 2.6, 0.33  # m, a small car: between its wheels, between its axles, the radius of a wheel
SPEED, PUSH, STEER = 6.0, 3.5, radians(28)  # m/s and m/s2 at most, and how far it turns against the drum
GRIP, HOLDS, NEED = 0.55, 0.485, 0.8  # HOLDS is the sine of that slope. what holds it on the slope of the drum, m beside the middle from where it has to get off again
BLOCK = 0.09  # m, a step up that stops a car that starts from rest


def drum(arena, scene, part, model, where, faces):
    o = Vector(part["position"]) - check.CENTER
    axis = Vector((cos(radians(part["heading"])), sin(radians(part["heading"])), 0))
    side = Vector((-axis.y, axis.x, 0))
    tree = BVHTree.FromPolygons(where, faces)
    most = max(hypot(p.y, p.z) for p in where)
    wide = [p.x for p in where if hypot(p.y, p.z) > most * 0.85]
    ends = (min(wide), max(wide))
    radius = max(hypot(p.y, p.z) for p in where if min(abs(p.x - e) for e in ends) < 0.01)  # at its ends, there can be lobes between

    def looks(x, y, turned):
        """The height of the floor at x along the axis and y beside it, and whether that is the drum"""
        p = o + axis * x + side * y
        fixed = scene.floor(Vector((p.x, p.y, o.z + radius)), 1.5, radius + 1.5)
        turn = Matrix.Rotation(turned, 3, "X")
        hit = tree.ray_cast(turn.transposed() @ Vector((x, y, radius + 1.5)), turn.transposed() @ DOWN, radius + 1.4)
        a, b = fixed[0] if fixed else -99, o.z + (turn @ hit[0]).z if hit[0] is not None else -99
        return max(a, b), b > a

    round_ = [(d, sqrt(WHEEL * WHEEL - d * d) - WHEEL) for d in (0, 0.1, -0.1, 0.2, -0.2, 0.28, -0.28)]

    def wheel(x, y, turned):
        """How high a wheel is that rolls there: it reaches over a gap"""
        best = (-99, False)
        for d, lower in round_:
            z, on = looks(x + d, y, turned)
            best = max(best, (z + lower, on))
        return best

    # over both ends, from side to side and at several angles
    use = (radius * HOLDS + TRACK / 2) * 0.98
    worst = {}
    for e, s in ((ends[0], -1), (ends[1], 1)):
        step, wide_gap, at = 0, 0, 0
        for q in range(9):
            for i in range(-12, 13):
                y, last, gap = use * i / 12, None, 0
                for j in range(-20, 61):
                    z = looks(e + s * 0.01 * j, y, q * 0.0731)[0]
                    if last is not None and z < last - HIGHEST * 3:
                        gap += 0.01
                        continue
                    slope = 0.004
                    if last is not None and abs(z - last) - slope > step:
                        step, at = abs(z - last) - slope, y
                    wide_gap, gap, last = max(wide_gap, gap), 0, z
                wide_gap = max(wide_gap, gap if gap < 0.55 else 0)
        worst[s] = step, wide_gap, at
        name = f"{model}: its end at {(o + axis * e).x:.0f}, {(o + axis * e).y:.0f}"
        print(f"{arena} {name}: steps up to {step * 100:.1f} cm at {at:.1f} m beside the middle, gap {wide_gap * 100:.0f} cm")
        if step > STEP_ROLL or wide_gap > GAP + ALONG_GAP:
            problem(arena, f"{name} has a step of {step * 100:.1f} cm and a gap of {wide_gap * 100:.0f} cm")

    def ride(x, y, s, speed, omega, turned):
        """Drives to the side s. Returns what became of it"""
        yaw, t, dt = 0.0, 0.0, 0.025
        before = None
        while t < 14:
            t += dt
            turned += omega * dt
            heights, carried = [], 0
            for f in (1, -1):
                for l in (1, -1):
                    wx, wy = f * BASE / 2, l * TRACK / 2
                    z, on = wheel(x + s * wx * cos(yaw), y + wx * sin(yaw) + wy * cos(yaw), turned)
                    heights.append(z)
                    carried += on / 4
            if sum(h < o.z + radius * 0.2 for h in heights) > 1 or abs(y) > radius * 0.8 and carried > 0:
                return "slid off", t
            if before and speed < 3:
                rise = max(a - b for a, b in zip(heights, before))
                if rise > BLOCK:
                    return "stuck", t
            elif before and max(a - b for a, b in zip(heights, before)) > 2.5 * BLOCK:
                return "stuck", t
            before = heights
            slope = y / sqrt(max(0.01, radius * radius - y * y)) * carried
            if abs(slope) > GRIP:
                return "slid off", t  # nothing holds it there
            belt = -omega * radius * carried  # the top of a drum that turns around +x goes to -y
            want = max(-STEER, min(STEER, atan2(-y * 1.2 - belt, max(speed, 1.0))))
            yaw += max(-1.2 * dt, min(1.2 * dt, want - yaw)) * min(1, speed / 1.5)
            speed = min(SPEED, speed + PUSH * dt)
            x += s * speed * cos(yaw) * dt
            y += (speed * sin(yaw) + belt) * dt
            if s * (x - (ends[1] if s > 0 else ends[0])) > BASE / 2 + 0.6:
                return "off", t
        return "stuck", t

    middle = (ends[0] + ends[1]) / 2
    tried = bad = 0
    for omega in (part["speedStart"], part["speedEnd"]):
        out, reach = defaultdict(list), []
        for s in (-1, 1):
            rest = s * (ends[1] - ends[0]) / 2 - s * (BASE / 2 + 0.5)  # the last place where all four wheels are on it
            starts = [(middle + rest * k, 0.0, "stopped") for k in ((0, 0.6, 1) if ends[1] - ends[0] < 12 else (0.4, 0.75, 1))]
            starts.append(((ends[0] if s > 0 else ends[1]) - s * (BASE / 2 + 1), 5.0, "across"))
            for x, speed, how in starts:
                for y in [0.4 * i for i in range(-6, 7) if abs(0.4 * i) < radius * HOLDS]:
                    result, _ = ride(x, y, s, speed, omega, 0.1 + y)
                    tried += 1
                    out[result, how].append((round(y, 1), s))
        for (result, how), places in sorted(out.items()):
            ys = sorted({y for y, _ in places})
            print(f"{arena} {model} at {omega:.2f} rad/s, {how}: {len(places)} times {result}, from {ys[0]} to {ys[-1]} m beside the middle")
            if result == "stuck":
                bad += len(places)
            if result == "slid off" and min(abs(y) for y in ys) <= NEED:
                problem(arena, f"{model} at {omega:.2f} rad/s, {how}: a car {min(ys, key=abs)} m beside the middle can't get off before it is carried over the side")
    if bad:
        problem(arena, f"{model}: a car gets stuck on it {bad} of {tried} times, the end of the floor is a step up")
    hard = colliding(part, model)
    if hard:
        problem(arena, f"{model}: {hard} nodes that collide come up to where tyres roll as it turns, tyres catch on those and pop")


def colliding(part, model):
    raw = json.loads((check.ROOT / "Client/vehicles" / model / (model + ".jbeam")).read_text(encoding="utf-8"))[model]
    nodes, fixed, collides, hard = {}, False, True, set()
    for row in raw["nodes"][1:]:
        if isinstance(row, dict):
            fixed, collides = row.get("fixed", fixed), row.get("collision", collides)
        elif not fixed:
            nodes[row[0]] = Vector(row[1:4])
            if collides:
                hard.add(row[0])
    found = set()
    for row in raw["triangles"][1:]:
        if isinstance(row, list):
            a, b, c = (nodes[k] for k in row)
            n = (b - a).cross(c - a).normalized()
            if hypot(n.y, n.z) > 0.7:  # the round side, whatever is up now
                found |= set(row) & hard
    return len(found)


# ----------------------------------------------------------------

def run(arena, seen=False):
    folder = render.DATA / "arenas" / arena
    still = pieces(arena, seen)
    moving = folder / "moving.json"
    parts = [p for p in json.loads(moving.read_text(encoding="utf-8"))["parts"] if not p.get("decor")] if moving.exists() else []
    scene = Scene(still)
    entry = json.loads((render.DATA / "arenas.json").read_text(encoding="utf-8")).get(arena, {})
    lowest = min([g["z"] - check.CENTER.z for g in entry.get("goals", []) + entry.get("spawnLocations", [])], default=-1e9) - LOWEST
    if seen:
        found = [f for f in joints(scene, lowest) if f[0] == "gap"]
        report(arena, scene, found, ", what one sees")
        return
    report(arena, scene, joints(scene, lowest))
    walls = smooth.run(arena, look=True)
    if walls > 0.5:
        problem(arena, f"{walls:.1f} m of hidden wall at the joints, tyres catch it and burst: run tools/moving/smooth.py -- {arena}")
    for part in parts:
        model, where, faces = body(part)
        if part["type"] == "roll":
            drum(arena, scene, part, model, where, faces)
            continue
        for t in resting(part):
            m = render.part_matrix(part, t)
            both = Scene([*still, (model, [m @ p for p in where], faces)])
            report(arena, both, joints(both, lowest, {len(still)}), f", {t:.1f} s after GO")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    for name in [a for a in args if a not in ("--seen", "--approve")]:
        before = problems
        run(name, "--seen" in args)
        if "--approve" in args and "--seen" not in args:
            joins_stamp.approve(name, problems == before)
    print("JOINS", "failed" if problems else "ok", problems)
    sys.stdout.flush()
    os._exit(1 if problems else 0)
