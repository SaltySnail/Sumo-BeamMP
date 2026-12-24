"""Loads the exported models the way the arena files place them, checks the arenas and renders pictures.

Run from the repo root:
blender -b --factory-startup --python tools/lunarNewYear/check_and_render.py -- <picture folder> [LanternTemple | DragonRing] [--no-render]
The arenas are independent, so they can be checked at the same time in two Blenders.
"""
import json
import os
import sys
from math import atan2, cos, degrees, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Server/Sumo/Data"
args = sys.argv[sys.argv.index("--") + 1:]
PICTURES = Path(args[0]).resolve()
PICTURES.mkdir(parents=True, exist_ok=True)
MATERIALS = json.loads((ROOT / "Client/levels/sumo_dojo/main/MissionGroup/lunarNewYear/main.materials.json").read_text())
CENTER = Vector((-106.7, 230.6, 435.0))
problems = []


def fail(text):
    problems.append(text)
    print("PROBLEM", text)


def make_material(name):
    data = MATERIALS.get(name)
    if not data:
        fail(f"model uses material {name}, which has no definition")
        return bpy.data.materials.new(name)
    stage = data["Stages"][0]
    mat = bpy.data.materials.new("render_" + name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = stage["baseColorFactor"]
    shader.inputs["Roughness"].default_value = stage["roughnessFactor"]
    shader.inputs["Metallic"].default_value = stage["metallicFactor"]
    if "emissiveFactor" in stage:
        shader.inputs["Emission"].default_value = (*stage["emissiveFactor"], 1)
        shader.inputs["Emission Strength"].default_value = 0.8
    for key in ("baseColorMap", "normalMap"):
        if key not in stage:
            continue
        file = ROOT / "Client" / stage[key].lstrip("/")
        if not file.exists():
            fail(f"missing texture {file}")
            continue
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(file), check_existing=True)
        if key == "baseColorMap":
            links.new(image.outputs[0], shader.inputs["Base Color"])
        else:
            image.image.colorspace_settings.name = "Non-Color"
            bump = nodes.new("ShaderNodeNormalMap")
            links.new(image.outputs[0], bump.inputs["Color"])
            links.new(bump.outputs[0], shader.inputs["Normal"])
    return mat


models, cache = {}, {}


def load(shape):
    """(visual mesh, collision mesh) of a .dae, in the model's own space"""
    if shape in models:
        return models[shape]
    file = ROOT / "Client" / shape.lstrip("/")
    before = set(bpy.data.objects)
    bpy.ops.wm.collada_import(filepath=str(file))
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    names = {o.name.split(".")[0] for o in new}
    if not {"base00", "start01"} <= names:
        fail(f"{shape}: missing base00/start01")
    visual = collision = None
    for o in new:
        if o.type != "MESH":
            continue
        mesh = o.data.copy()
        mesh.transform(o.matrix_world)
        if o.name.startswith("Colmesh"):
            collision = mesh
        else:
            visual = mesh
            for i, slot in enumerate(mesh.materials):
                name = slot.name.split(".")[0]
                cache[name] = cache.get(name) or make_material(name)
                mesh.materials[i] = cache[name]
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    models[shape] = visual, collision
    return models[shape]


def place(line):
    r, s = line["rotationMatrix"], line["scale"]
    turn = Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4()  # the file lists the x, y and z axes
    return Matrix.Translation(Vector(line["position"]) - CENTER) @ turn @ Matrix.Diagonal((*s, 1))


def build(name):
    lines = [json.loads(l) for l in (DATA / "arenas" / name / "obstacles.prefab.json").read_text().splitlines()]
    verts, faces, objects = [], [], []
    for line in lines:
        if line["class"] != "TSStatic":
            continue
        visual, collision = load(line["shapeName"])
        matrix = place(line)
        obj = bpy.data.objects.new(name, visual)
        obj.matrix_world = matrix
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)
        if line["collisionType"] == "None":
            continue
        if not collision:
            fail(f"{line['shapeName']} is solid but has no collision mesh")
            continue
        offset = len(verts)
        verts += [matrix @ v.co for v in collision.vertices]
        faces += [[offset + i for i in p.vertices] for p in collision.polygons]
    return objects, BVHTree.FromPolygons(verts, faces)


def ground(tree, x, y, top=4.5):
    hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, -1)))
    return hit[0].z if hit[0] else None


def check(name, tree):
    arena = json.loads((DATA / "arenas.json").read_text())[name]
    for kind in ("goals", "spawnLocations"):
        for i, p in enumerate(arena[kind], 1):
            pos = Vector((p["x"], p["y"], p["z"])) - CENTER
            z = ground(tree, pos.x, pos.y)
            if z is None or not 0 < pos.z - z < 0.6:
                fail(f"{name} {kind} {i} at {tuple(round(c, 1) for c in pos)}: ground is {z}")
    spots = []
    for i, p in enumerate(arena["spawnLocations"], 1):
        pos = Vector((p["x"], p["y"], p["z"])) - CENTER
        facing = radians(90 - p["rz"])
        f, s = Vector((cos(facing), sin(facing), 0)), Vector((-sin(facing), cos(facing), 0))
        # a 5.6 x 2.4 m car needs ground under all of it and nothing in it
        for a in (-2.8, -1.4, 0, 1.4, 2.8):
            for b in (-1.2, 0, 1.2):
                q = pos + f * a + s * b
                z = ground(tree, q.x, q.y)
                if z is None or abs(z - pos.z) > 1.1:
                    fail(f"{name} spawn {i}: a car hangs over an edge or sticks in something (ground {z}, spawn {pos.z:.2f})")
                    break
        for j, other in spots:
            if (other - pos).length < 7:
                fail(f"{name} spawns {i} and {j} are {(other - pos).length:.1f} m apart")
        spots.append((i, pos))
        ahead = tree.ray_cast(pos + Vector((0, 0, 0.6)), f, 9)
        if ahead[0] and ahead[1].z < 0.6:
            fail(f"{name} spawn {i} faces an obstacle {ahead[3]:.1f} m ahead")


def drive(tree, name, label, path):
    """Follows a route and looks for holes, bumps and steep bits, for the middle and both wheels"""
    steepest = 0
    for side in (-0.9, 0, 0.9):
        last = None
        for i in range(len(path) - 1):
            p, d = path[i], (path[i + 1] - path[i]).normalized()
            q = p + Vector((-d.y, d.x, 0)) * side
            z = ground(tree, q.x, q.y)
            if z is None:
                fail(f"{name} {label}: hole at {q.x:.1f}, {q.y:.1f}")
                return
            if last is not None:
                steepest = max(steepest, abs(z - last) / (path[i] - path[i - 1]).length)
            if last is not None and abs(z - last) > 0.08:
                fail(f"{name} {label}: step of {abs(z - last):.2f} m at {q.x:.1f}, {q.y:.1f}")
                return
            last = z
    print(f"ROUTE {name} {label}: ok, steepest {steepest * 100:.0f}%")


def ledges(tree, name, half, skip, step=0.05, lip=0.01):
    """Scans everything you can drive on, in both directions, for edges that catch a tire when a car slides into them.

    An edge is a sudden change in slope: a lip of 1 cm or more. The outer 20 cm next to a drop
    is left out, and so is every spot where skip(x, y) is true.
    """
    n = int(2 * half / step) + 1
    z = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(n):
            h = ground(tree, i * step - half, j * step - half)
            if h is not None and h > -0.15:
                z[i, j] = h
    near_drop = np.isnan(z)
    for _ in range(4):
        grown = near_drop.copy()
        grown[1:] |= near_drop[:-1]
        grown[:-1] |= near_drop[1:]
        grown[:, 1:] |= near_drop[:, :-1]
        grown[:, :-1] |= near_drop[:, 1:]
        near_drop = grown
    kink = np.zeros((n, n))
    kink[1:-1] = np.abs(z[2:] - 2 * z[1:-1] + z[:-2])
    kink[:, 1:-1] = np.fmax(kink[:, 1:-1], np.abs(z[:, 2:] - 2 * z[:, 1:-1] + z[:, :-2]))
    kink[near_drop | np.isnan(kink)] = 0
    for i, j in np.argwhere(kink > lip):
        if skip(i * step - half, j * step - half):
            kink[i, j] = 0
    spots = {}  # worst edge per 4 x 4 m
    for i, j in np.argwhere(kink > lip):
        x, y = i * step - half, j * step - half
        key = round(x / 4), round(y / 4)
        spots[key] = max(spots.get(key, (0, 0, 0)), (float(kink[i, j]), x, y))
    for size, x, y in sorted(spots.values(), reverse=True):
        fail(f"{name}: ledge of {size * 100:.0f} cm at {x:.1f}, {y:.1f}")
    print(f"LEDGES {name}: {len(spots)} places, {int((~near_drop).sum())} points checked, worst {kink.max() * 100:.1f} cm")


def line(a, b, step=0.1):
    a, b = Vector((*a, 0)), Vector((*b, 0))
    n = int((b - a).length / step)
    return [a.lerp(b, i / n) for i in range(n + 1)]


def picture(file, eye, target, lens=32):
    cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if cam.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(cam)
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.clip_end = 1000
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.filepath = str(PICTURES / file)
    bpy.ops.render.render(write_still=True)
    print("PICTURE", scene.render.filepath)


def setup_render():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, os.cpu_count() // 2 - 1)
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.view_settings.view_transform = "Filmic"
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.58, 0.82, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.data.color = (1, 0.9, 0.76)
    sun.data.angle = radians(2)
    sun.rotation_euler = (radians(48), radians(12), radians(35))
    scene.collection.objects.link(sun)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
render = "--no-render" not in args
if render:
    setup_render()


def lantern_temple():
    objects, tree = build("LanternTemple")
    check("LanternTemple", tree)
    # only the roads over the bridges: beside them are posts, gates and ingots you are meant to hit
    ledges(tree, "LanternTemple", 41, lambda x, y: min(abs(v - s) for v in (x, y) for s in (-35, 0, 35)) > 3.4)
    drive(tree, "LanternTemple", "west to east", line((-41, 0), (41, 0)))
    drive(tree, "LanternTemple", "south to north", line((0, -41), (0, 41)))
    for s in (-35, 35):
        drive(tree, "LanternTemple", f"along x at y={s}", line((-40, s), (40, s)))
        drive(tree, "LanternTemple", f"along y at x={s}", line((s, -40), (s, 40)))
    if render:
        picture("LanternTemple_overview.png", (88, -92, 62), (0, 0, -4))
        picture("LanternTemple_closeup.png", (17, -13, 5.5), (31, 6, 3.2), 24)
    return objects


def dragon_ring():
    objects, tree = build("DragonRing")
    check("DragonRing", tree)

    def no_road(x, y):
        r, a = (x * x + y * y) ** 0.5, degrees(atan2(y, x)) % 360
        if r > 28 and 345.3 < a < 359.9:  # past the top of the skull up to the tip of the tail: the dragon's face
            return True
        # the far ends of the aprons beside the bridges: narrow, and lower than the edge they lie against
        aside = radians(min(abs(a - t) for t in (67.5, 157.5, 202.5, 292.5))) * r - 3.05
        return 12.7 < r < 31.6 and aside > 2

    ledges(tree, "DragonRing", 41, no_road)
    arc = [Vector((36 * cos(t), 36 * sin(t), 0)) for t in (radians(23 + 0.15 * i) for i in range(int(314 / 0.15)))]
    drive(tree, "DragonRing", "along the dragon", arc)
    for t in (67.5, 157.5, 202.5, 292.5):
        d = (cos(radians(t)), sin(radians(t)))
        drive(tree, "DragonRing", f"bridge at {t}", line((0, 0), (d[0] * 38, d[1] * 38)))
    if render:
        picture("DragonRing_overview.png", (96, -46, 52), (4, 0, -4))
        picture("DragonRing_closeup.png", (62, 10, 9), (34, -7, 1), 35)
    return objects


for name, run in (("LanternTemple", lantern_temple), ("DragonRing", dragon_ring)):
    if any(n in args for n in ("LanternTemple", "DragonRing")) and name not in args:
        continue
    for o in run():
        bpy.data.objects.remove(o, do_unlink=True)

print(f"RESULT {len(problems)} problem(s)")
