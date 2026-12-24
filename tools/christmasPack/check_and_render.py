"""Loads the exported models the way the arena files place them, checks the arenas and renders pictures.

Run from the repo root:
blender -b --factory-startup --python tools/christmasPack/check_and_render.py -- <picture folder> <arena> [--no-render] [--day]
<arena> is one of the names in VIEWS at the bottom. They are independent, so run them at the same time.
"""
import json
import os
import sys
from math import ceil, cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Server/Sumo/Data"
args = sys.argv[sys.argv.index("--") + 1:]
PICTURES, ARENA = Path(args[0]).resolve(), args[1]
PICTURES.mkdir(parents=True, exist_ok=True)
MATERIALS = json.loads((ROOT / "Client/levels/sumo_dojo/main/MissionGroup/christmasPack/main.materials.json").read_text())
CENTER = Vector((-106.7, 230.6, 435.0))
problems = []


def fail(text):
    problems.append(text)
    print("PROBLEM", text)


def make_material(name):
    data = MATERIALS.get(name)
    mat = bpy.data.materials.new("render_" + name)
    if not data:
        fail(f"model uses material {name}, which has no definition")
        return mat
    stage = data["Stages"][0]
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes["Principled BSDF"]
    color = stage["baseColorFactor"]
    shader.inputs["Base Color"].default_value = (*color[:3], 1)
    shader.inputs["Roughness"].default_value = stage["roughnessFactor"]
    shader.inputs["Metallic"].default_value = stage["metallicFactor"]
    shader.inputs["Alpha"].default_value = stage.get("opacityFactor", 1)
    if "emissiveFactor" in stage:
        shader.inputs["Emission"].default_value = (*stage["emissiveFactor"], 1)
        shader.inputs["Emission Strength"].default_value = 1.5
    for key in ("baseColorMap", "normalMap"):
        if key not in stage:
            continue
        file = ROOT / "Client" / stage[key].lstrip("/")
        if not file.exists():
            fail(f"missing texture {file}")
            continue
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(file), check_existing=True)
        if key == "baseColorMap":  # the game multiplies the picture with the color
            multiply = nodes.new("ShaderNodeMixRGB")
            multiply.blend_type = "MULTIPLY"
            multiply.inputs[0].default_value = 1
            multiply.inputs[2].default_value = (*color[:3], 1)
            links.new(image.outputs[0], multiply.inputs[1])
            links.new(multiply.outputs[0], shader.inputs["Base Color"])
        else:
            image.image.colorspace_settings.name = "Non-Color"
            bump = nodes.new("ShaderNodeNormalMap")
            links.new(image.outputs[0], bump.inputs["Color"])
            links.new(bump.outputs[0], shader.inputs["Normal"])
    return mat


models, cache = {}, {}


def load(shape):
    """(visual mesh, collision mesh, collision material names) of a .dae, in the model's own space"""
    if shape in models:
        return models[shape]
    before = set(bpy.data.objects)
    bpy.ops.wm.collada_import(filepath=str(ROOT / "Client" / shape.lstrip("/")))
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    if not {"base00", "start01"} <= {o.name.split(".")[0] for o in new}:
        fail(f"{shape}: missing base00/start01")
    visual, collision, names = None, None, []
    for o in new:
        if o.type != "MESH":
            continue
        mesh = o.data.copy()
        mesh.transform(o.matrix_world)
        slots = [m.name.split(".")[0] for m in mesh.materials]
        if o.name.startswith("Colmesh"):
            collision, names = mesh, slots
            for name in slots:
                if not MATERIALS.get(name, {}).get("groundType"):
                    fail(f"{shape}: collision material {name} has no ground type")
        else:
            visual = mesh
            for i, name in enumerate(slots):
                cache[name] = cache.get(name) or make_material(name)
                mesh.materials[i] = cache[name]
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    models[shape] = visual, collision, names
    return models[shape]


verts, faces, grounds, lights = [], [], [], []
objects = 0
for entry in (json.loads(l) for l in (DATA / "arenas" / ARENA / "obstacles.prefab.json").read_text().splitlines()):
    if entry["class"] == "PointLight":
        lights.append((Vector(entry["position"]) - CENTER, entry))
    if entry["class"] != "TSStatic":
        continue
    visual, collision, names = load(entry["shapeName"])
    r = entry["rotationMatrix"]
    turn = Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4()  # the file lists the x, y and z axes
    matrix = Matrix.Translation(Vector(entry["position"]) - CENTER) @ turn @ Matrix.Diagonal((*entry["scale"], 1))
    obj = bpy.data.objects.new(ARENA, visual)
    obj.matrix_world = matrix
    bpy.context.scene.collection.objects.link(obj)
    objects += 1
    if entry["collisionType"] == "None":
        continue
    if not collision:
        fail(f"{entry['shapeName']} is solid but has no collision mesh")
        continue
    offset = len(verts)
    verts += [matrix @ v.co for v in collision.vertices]
    faces += [[offset + i for i in p.vertices] for p in collision.polygons]
    grounds += [MATERIALS[names[p.material_index]].get("groundType") for p in collision.polygons]
tree = BVHTree.FromPolygons(verts, faces)
for o in [o for o in bpy.data.objects if o.name in ("Cube", "Light", "Camera")]:
    bpy.data.objects.remove(o, do_unlink=True)


def ground(x, y, top=4.4):
    hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, -1)))
    return hit[0].z if hit[0] else None


def grip(x, y):
    hit = tree.ray_cast(Vector((x, y, 4.4)), Vector((0, 0, -1)))
    return grounds[hit[2]] if hit[0] else None


def check_places():
    arena = json.loads((DATA / "arenas.json").read_text())[ARENA]
    for kind in ("goals", "spawnLocations"):
        for i, p in enumerate(arena[kind], 1):
            pos = Vector((p["x"], p["y"], p["z"])) - CENTER
            z = ground(pos.x, pos.y, pos.z + 3.5)
            if z is None or not 0 < pos.z - z < 0.6:
                fail(f"{kind} {i} at {tuple(round(c, 1) for c in pos)}: ground is {z}")
    spots = []
    for i, p in enumerate(arena["spawnLocations"], 1):
        pos = Vector((p["x"], p["y"], p["z"])) - CENTER
        facing = radians(90 - p["rz"])
        f, s = Vector((cos(facing), sin(facing), 0)), Vector((-sin(facing), cos(facing), 0))
        for a in (-2.8, -1.4, 0, 1.4, 2.8):  # a 5.6 x 2.4 m car needs ground under all of it and nothing in it
            for b in (-1.2, 0, 1.2):
                q = pos + f * a + s * b
                z = ground(q.x, q.y, pos.z + 3.5)
                if z is None or abs(z - pos.z) > 1.1:
                    fail(f"spawn {i}: a car hangs over an edge or sticks in something (ground {z}, spawn {pos.z:.2f})")
                    break
        for j, other in spots:
            if (other - pos).length < 7:
                fail(f"spawns {i} and {j} are {(other - pos).length:.1f} m apart")
        spots.append((i, pos))
        ahead = tree.ray_cast(pos + Vector((0, 0, 0.6)), f, 9)
        if ahead[0] and ahead[1].z < 0.6:
            fail(f"spawn {i} faces an obstacle {ahead[3]:.1f} m ahead")
    print(f"PLACES {len(arena['goals'])} goals and {len(spots)} spawns looked at")


def lux(p):
    """Light that reaches a spot, without shadows. Brightness 1 is 5000 candela, and nothing gets past the radius"""
    total = 0
    for pos, light in lights:
        d = max(1, (pos - p).length)
        total += 5000 * light["brightness"] / d ** 2 * max(0, 1 - (d / light["radius"]) ** 4) ** 2
    return total


def check_lights():
    arena = json.loads((DATA / "arenas.json").read_text())[ARENA]
    for kind in ("goals", "spawnLocations"):
        values = [lux(Vector((p["x"], p["y"], p["z"])) - CENTER) for p in arena[kind]]
        print(f"LIGHT {kind}: {min(values):.0f} to {max(values):.0f} lux")
        if min(values) < 150:
            fail(f"{kind} {values.index(min(values)) + 1} is dark: {min(values):.0f} lux")
    top = 40 if ARENA == "SpiralTree" else 4.4
    reach = ceil(max(max(abs(v.x), abs(v.y)) for v in verts))
    spots = []
    for x in range(-reach, reach + 1, 2):
        for y in range(-reach, reach + 1, 2):
            hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, -1)))
            if hit[0] and hit[1].z > 0.85 and hit[0].z > -1.5:
                spots.append((lux(hit[0]), x, y))
    dark = [s for s in spots if s[0] < 100]
    spots.sort()
    print(f"LIGHT floor: darkest {spots[0][0]:.0f} lux at {spots[0][1:]}, middle {spots[len(spots) // 2][0]:.0f}, brightest {spots[-1][0]:.0f}, {len(dark)} of {len(spots)} spots under 100")
    if len(dark) > len(spots) * 0.03:
        fail(f"{len(dark) / len(spots):.0%} of the floor is dark")
    overlap = max(sum((pos - q).length < light["radius"] for pos, light in lights) for q in (pos for pos, _ in lights))
    print(f"LIGHT {len(lights)} lights, at most {overlap} reach the same spot")


def drive(label, *corners, top=4.4):
    """Follows a route and looks for holes, bumps and steep bits, for the middle and both wheels"""
    path = []
    for a, b in zip(corners, corners[1:]):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        n = max(1, int((b - a).length / 0.1))
        path.append([a.lerp(b, i / n) for i in range(n + 1)])
    steepest = 0
    for leg in path:
        d = (leg[-1] - leg[0]).normalized()
        for side in (-0.9, 0, 0.9):
            last = None
            follow = top
            for p in leg:
                q = p + Vector((-d.y, d.x, 0)) * side
                z = ground(q.x, q.y, follow)
                if z is None:
                    return fail(f"{label}: hole at {q.x:.1f}, {q.y:.1f}")
                if last is not None:
                    steepest = max(steepest, abs(z - last) / 0.1 if abs(z - last) > 0.02 else 0)
                    if abs(z - last) > 0.08:
                        return fail(f"{label}: step of {abs(z - last):.2f} m at {q.x:.1f}, {q.y:.1f}")
                last = z
                if top != 4.4:
                    follow = z + 3
                    if side == 0:
                        top = follow  # climbing routes: look just above the road
    if not getattr(drive, "quiet", False):
        print(f"ROUTE {label}: ok, steepest {steepest * 100:.0f}%")


def polar(angle, radius, across=0.0):
    c, s = cos(radians(angle)), sin(radians(angle))
    return c * radius - s * across, s * radius + c * across


def picture(file, eye, target, lens=30):
    scene = bpy.context.scene
    cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens, cam.data.clip_end = lens, 1000
    scene.camera = cam
    scene.render.filepath = str(PICTURES / f"{ARENA}_{file}.png")
    bpy.ops.render.render(write_still=True)
    print("PICTURE", scene.render.filepath)


def setup_render():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.transparent_max_bounces = 12
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, os.cpu_count() // 5)  # four arenas at once still leave the computer usable
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes["Background"]
    day = "--day" in args
    sky.inputs[0].default_value, sky.inputs[1].default_value = ((0.36, 0.50, 0.80, 1), 0.6) if day else ((0.05, 0.09, 0.22, 1), 0.12)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = 3.2 if day else 0.04, (1, 0.88, 0.72) if day else (0.6, 0.75, 1), radians(2)
    sun.rotation_euler = (radians(48), radians(12), radians(35))
    scene.collection.objects.link(sun)
    for pos, light in lights:
        lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT"))
        lamp.location = pos
        lamp.data.energy, lamp.data.color = 250 * light["brightness"], light["color"][:3]  # the exposure is a guess, the balance is not
        lamp.data.cycles.cast_shadow, lamp.data.shadow_soft_size = light["castShadows"], 0.1
        lamp.visible_camera = False
        scene.collection.objects.link(lamp)


def gingerbread_village():
    drive("through the house", (-21, 0), (21, 0))
    for k in range(6):
        t = 60 * k
        drive(f"bridge to platform {k + 1}", polar(t, 15 if t % 180 == 0 else 17), polar(t, 53))
        drive(f"ring bridge {k + 1}", polar(t, 46), polar(t + 60, 46))
    return [("overview", (57, -99, 58), (0, 0, -3), 30), ("house", (30, -13, 6.5), (0, 1, 5.5), 24), ("platform", (52, -33, 6), (18, 6, 3), 26)]


def snow_globe():
    for t in (0, 45, 90, 135):
        for s in (0, 180):
            drive(f"lake to the edge at {t + s}", polar(t + s, 7), polar(t + s, 27 if t in (0, 90) else 37.5))  # stop before the cabins and pillars
    ring = [polar(6 * i, 14) for i in range(61)]
    drive("around the lake", *ring)
    for r, expected in ((7, "ASPHALT"), (9, "ICE"), (14, "ICE"), (19, "ICE"), (21.5, "ASPHALT"), (36, "ASPHALT")):
        found = {grip(*polar(t, r)) for t in range(3, 360, 15)}
        if found != {expected}:
            fail(f"grip at radius {r} is {found}, expected {expected}")
        else:
            print(f"GRIP radius {r}: {expected}")
    return [("overview", (71, -98, 46), (0, 0, 13), 28), ("inside", (31, -20, 7), (0, 2, 7.5), 20), ("lake", (6, -26, 3.2), (-3, 4, 7), 20)]


def toy_express():
    drive("over the train", (-42, 0), (50, 0))
    for sy in (-1, 1):
        for sx in (-1, 1):
            for x in (16, 28):
                drive(f"ramp at {sx * x}, {sy * 6}", (sx * x, 0), (sx * x, sy * 33))
        drive(f"bridge between presents at {sy * 30}", (-31, sy * 30), (31, sy * 30))
    return [("overview", (68, -108, 58), (6, 0, -4), 30), ("train", (38, -17, 8), (56, 1, 3.5), 24), ("presents", (6, -19, 8.5), (24, -37, 4), 24)]


def ice_rink():
    drive("goal to goal, past the pucks", (-41, 5), (41, 5))
    for x in (-22, 0, 22):
        drive(f"across at {x}", (x, -22.5), (x, 22.5))
    found = {grip(x, y) for x in range(-40, 41, 4) for y in (-17, -10, 5, 17) if abs(x) < 33}
    print("GRIP rink", found) if found == {"ICE"} else fail(f"grip on the rink is {found}")
    return [("overview", (62, -80, 48), (0, 0, 0), 30), ("ice", (-20, -17, 5), (14, 6, 4.5), 20), ("goal", (18, 9, 4), (42, -1, 1.5), 22)]


def yule_log():
    drive("along the log", (-40, 0), (40, 0))
    drive("up to the first branch", (-16, -11), (-16, 34))
    drive("up to the second branch", (20, 11), (20, -34))
    return [("overview", (46, -95, 46), (0, 0, -6), 30), ("top", (-44, -15, 8), (0, 4, -1), 22), ("end", (74, 26, 6), (40, 0, -6), 28)]


def north_pole():
    for k in range(5):
        drive(f"bridge to floe {k + 1}", polar(72 * k, 7), polar(72 * k, 42.5 if k % 2 == 0 else 46))
        a, b = Vector(polar(72 * k, 40)), Vector(polar(72 * k + 72, 40))
        d = (b - a).normalized()
        misses = [ground(*(a + d * i * 0.05)) is None for i in range(int((b - a).length / 0.05))]
        cracks, run = [], 0
        for miss in misses + [False]:
            if miss:
                run += 0.05
            elif run:
                cracks.append(round(run, 2))
                run = 0
        print(f"CRACKS from floe {k + 1}: {cracks} m")
        if len(cracks) != 2 or not all(1.0 < c < 3.2 for c in cracks):
            fail(f"cracks from floe {k + 1} are {cracks} m")
    return [("overview", (-58, -92, 56), (0, 6, -2), 28), ("floe", (17, -30, 6), (39, 6, 2), 22), ("pole", (-24, -24, 5.5), (4, 6, 7.5), 20)]


def spiral_tree():
    road = []
    for i in range(int(2.38 * 100)):
        t = i / 100
        road.append(polar(360 * t, 42 - 10.6 * t))
    # follow the road leg by leg, starting every leg at the height the last one ended
    before = len(problems)
    for i, (a, b) in enumerate(zip(road, road[1:])):
        drive.quiet = True
        drive(f"road after {i / 100:.2f} turns", a, b, top=9 * i / 100 + 3)
    if len(problems) == before:
        print("ROUTE up the whole spiral: ok")
    drive.quiet = False
    drive("present to road", (42, -18), (42, 1))
    end = polar(360 * 2.37, 42 - 10.6 * 2.37)
    drive("last bit to the top", end, polar(360 * 2.37, 7.2), top=24.3)
    return [("overview", (58, -106, 50), (0, 0, 12), 30), ("road", (54, -24, 9), (32, 16, 8), 20), ("top", (30, -30, 31), (-2, 4, 26), 22)]


VIEWS = {"GingerbreadVillage": gingerbread_village, "SnowGlobe": snow_globe, "ToyExpress": toy_express,
         "IceRink": ice_rink, "YuleLog": yule_log, "NorthPole": north_pole, "SpiralTree": spiral_tree}
check_places()
check_lights()
views = VIEWS[ARENA]()
if "--no-render" not in args:
    setup_render()
    for view in views:
        picture(*view)
print(f"RESULT {ARENA}: {objects} objects, {len(problems)} problem(s)")
