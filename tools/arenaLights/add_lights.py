"""Hangs lights above every arena that has none of its own, and checks that no floor, goal or spawn stays dark.

Run from the repo root:
blender -b --factory-startup --python tools/arenaLights/add_lights.py -- [--check] [--data=path to a Data folder] [arena ...]
Without arena names it does all of them. Arenas with their own lights are left alone, lights from an earlier run are
replaced, so run it again after changing an arena. --check only looks. --data is for arenas that are only on a server.

Sumo.lua makes every arena light a night light: they only burn when it's dark.
"""
import json
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DATA = next((Path(a[7:]) for a in args if a.startswith("--data=")), ROOT / "Server/Sumo/Data")
NAME = "arenaLight_"
# height above the floor, brightness and radius: about 390 lux right below a light. The big ones are for arenas that would need too many
LAMPS, MANY = ((16, 20, 50), (24, 45, 75)), 40
CLEARANCE = 7  # to every surface, goal and spawn, closer is a blinding spot
SPACING = 10  # between lights
BRIGHTEST = 5000
WHITE, CHRISTMAS, LANTERN = (1.0, 0.95, 0.88), (1.0, 0.82, 0.60), (1.0, 0.66, 0.36)
FLOOR_LUX, PLACE_LUX = 100, 150  # the same limits as the checkers of the arena packs
DECORATION = re.compile(r"candycane|tree|presents|snowman|deer|sled|lantern|firecracker|drum|gate|pearl|ingot|dragon(body|head|tail)", re.I)
models = {}


def model(shape):
    """(corners, triangles) of a .dae, in the model's own space"""
    if shape not in models:
        before = set(bpy.data.objects)
        bpy.ops.wm.collada_import(filepath=str(ROOT / "Client" / shape.lstrip("/")))
        bpy.context.view_layer.update()
        corners, triangles = [], []
        for o in [o for o in bpy.data.objects if o not in before]:
            if o.type == "MESH":
                o.data.calc_loop_triangles()
                triangles += [[len(corners) + i for i in t.vertices] for t in o.data.loop_triangles]
                corners += [o.matrix_world @ v.co for v in o.data.vertices]
        for o in [o for o in bpy.data.objects if o not in before]:
            bpy.data.objects.remove(o, do_unlink=True)
        if not triangles:
            raise ValueError(f"{shape} is empty")
        models[shape] = corners, triangles
    return models[shape]


def floor_of(objects, low, high):
    """Points every 4 m on everything level enough to drive on, between two heights. And the surfaces themselves"""
    corners, triangles = [], []
    for o in objects:
        if o["class"] != "TSStatic" or DECORATION.search(o["shapeName"].rsplit("/", 1)[1]):
            continue
        r = o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1])
        turn = Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4()  # the file lists the x, y and z axes
        matrix = Matrix.Translation(Vector(o["position"])) @ turn @ Matrix.Diagonal((*o.get("scale", [1, 1, 1]), 1))
        c, t = model(o["shapeName"])
        triangles += [[len(corners) + i for i in x] for x in t]
        corners += [matrix @ v for v in c]
    tree, points = BVHTree.FromPolygons(corners, triangles), []
    box = [(min(c[i] for c in corners), max(c[i] for c in corners)) for i in range(2)]
    for x in np.arange(box[0][0] + 1, box[0][1], 4):
        for y in np.arange(box[1][0] + 1, box[1][1], 4):
            z = high
            while True:
                hit = tree.ray_cast(Vector((x, y, z)), Vector((0, 0, -1)), z - low)
                if not hit[0]:
                    break
                if abs(hit[1].z) > 0.7:
                    points.append(tuple(hit[0]))
                z = hit[0].z - 0.05
    return np.array(points), tree


def lux(points, lights):
    """Light from every light (columns) on every point (rows), without shadows. Brightness 1 is about 5000 candela"""
    d = np.maximum(1, np.linalg.norm(points[:, None] - lights[None, :, :3], axis=2))
    return 5000 * lights[:, 3] / d ** 2 * np.maximum(0, 1 - (d / lights[:, 4]) ** 4) ** 2


def place(points, needed, tree, lamp):
    """Every next light goes where it helps the dark points most"""
    height, brightness, radius = lamp
    floor = points[np.unique(np.round(points / 4), axis=0, return_index=True)[1]]
    spots = np.vstack([floor + (0, 0, height), floor + (0, 0, height * 0.6)])  # lower where something is in the way
    spots = spots[[tree.find_nearest(Vector(s), CLEARANCE)[0] is None and np.linalg.norm(points - s, axis=1).min() > CLEARANCE for s in spots]]
    spots = np.hstack([spots, np.tile((brightness, radius), (len(spots), 1))])
    gives, have, chosen = lux(points, spots), np.zeros(len(points)), []
    while (have < needed).any():
        missing = np.maximum(0, needed - have)
        helps = np.minimum(gives, missing[:, None]).sum(axis=0)
        best = int(helps.argmax())
        if helps[best] < 1e-6:
            raise ValueError("no light can reach the last dark points")
        chosen.append(best)
        have += gives[:, best]
        gives[:, np.linalg.norm(spots[:, :3] - spots[best, :3], axis=1) < SPACING] = 0
    return [([round(float(v), 3) for v in spots[i][:3]], brightness, radius) for i in chosen]


problems = 0
arenas = json.loads((DATA / "arenas.json").read_text("utf8"))
for name, arena in arenas.items():
    file = DATA / "arenas" / name / "obstacles.prefab.json"
    names = [a for a in args if not a.startswith("--")]
    if names and name not in names or not file.exists():
        continue
    raw = file.read_bytes().decode("utf8")
    lines = [l for l in raw.splitlines() if l.strip()]
    kept = [l for l in lines if not json.loads(l).get("name", "").startswith(NAME)]
    objects = [json.loads(l) for l in kept]
    if any(o["class"] in ("PointLight", "SpotLight") for o in objects):
        print(f"ARENA {name}: has its own lights")
        continue
    places = np.array([(p["x"], p["y"], p["z"]) for p in arena["goals"] + arena["spawnLocations"]])
    floor, tree = floor_of(objects, places[:, 2].min() - 15, places[:, 2].max() + 10)
    points = np.vstack([floor, places])
    needed = np.array([FLOOR_LUX] * len(floor) + [PLACE_LUX] * len(places))
    if "--check" not in args:
        color = CHRISTMAS if name.startswith("Christmas") else LANTERN if any("LunarNewYear" in o.get("shapeName", "") for o in objects) else WHITE
        chosen = place(points, needed, tree, LAMPS[0])
        if len(chosen) > MANY:
            chosen = place(points, needed, tree, LAMPS[1])
        kept += [json.dumps({"name": f"{NAME}{i}", "class": "PointLight", "__parent": "SimGroup_", "position": position, "brightness": brightness,
                             "castShadows": False, "color": [*color, 1], "nightLight": "1", "radius": radius}, separators=(",", ":"))
                 for i, (position, brightness, radius) in enumerate(chosen, 1)]
        end = "\r\n" if "\r\n" in raw else "\n"
        file.write_bytes((end.join(kept) + end).encode("utf8"))
        lines = kept
    lights = np.array([(*o["position"], o["brightness"], o["radius"]) for o in map(json.loads, lines) if o["class"] == "PointLight"]).reshape(-1, 5)
    have = lux(points, lights).sum(axis=1)
    dark = int((have < needed).sum())
    problems += dark > 0 or have.max() > BRIGHTEST
    reach = (np.linalg.norm(points[:, None] - lights[None, :, :3], axis=2) < lights[:, 4]).sum(axis=1).max()
    print(f"ARENA {name}: {len(lights)} lights, {dark} of {len(points)} points dark, floor {have[:len(floor)].min():.0f} to {have.max():.0f} lux, "
          f"goals and spawns from {have[len(floor):].min():.0f}, at most {reach} lights reach the same spot")
print("PROBLEMS" if problems else "OK", problems)
sys.exit(problems > 0)
