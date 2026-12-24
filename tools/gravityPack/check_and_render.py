"""Loads the exported models the way the arena files place them, checks the arenas and renders pictures.

Run from the repo root:
blender -b --factory-startup --python tools/gravityPack/check_and_render.py -- <picture folder> <arena> [--no-render] [--day]
<arena> is one of the names in CHECKS at the bottom. They are independent, so run a few at the same time.
"""
import json
import os
import re
import sys
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Server/Sumo/Data"
args = sys.argv[sys.argv.index("--") + 1:]
PICTURES, ARENA = Path(args[0]).resolve(), args[1]
PICTURES.mkdir(parents=True, exist_ok=True)
MATERIALS = json.loads((ROOT / "Client/levels/sumo_dojo/main/MissionGroup/gravityPack/main.materials.json").read_text())
FLOOR = 415.0 if ARENA == "VolcanoClimb" else 435.0
CENTER = Vector((-106.7, 230.6, FLOOR))
# The free space in the hall of the Sumo dojo, the official map (measured in its model, with 4 m to spare)
HALL_LOW, HALL_HIGH = Vector((-246, 78, 400)), Vector((30, 400, 526))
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
    for key in ("baseColorMap", "normalMap", "emissiveMap"):
        if key not in stage:
            continue
        file = ROOT / "Client" / stage[key].lstrip("/")
        if not file.exists():
            fail(f"missing texture {file}")
            continue
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(file), check_existing=True)
        if key == "emissiveMap":
            links.new(image.outputs[0], shader.inputs["Emission"])
        elif key == "baseColorMap":  # the game multiplies the picture with the color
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


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
verts, faces, triggers, lights, placed = [], [], [], [], []
low, high = Vector((1e9,) * 3), Vector((-1e9,) * 3)
for entry in (json.loads(l) for l in (DATA / "arenas" / ARENA / "obstacles.prefab.json").read_text().splitlines()):
    if entry["class"] == "BeamNGTrigger":
        triggers.append(entry)
    if entry["class"] == "PointLight":
        lights.append((Vector(entry["position"]) - CENTER, entry))
    if entry["class"] != "TSStatic":
        continue
    visual, collision, names = load(entry["shapeName"])
    r = entry["rotationMatrix"]
    turn = Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4()  # the file lists the x, y and z axes
    if abs(turn.determinant() - 1) > 1e-3:
        fail(f"{entry['shapeName']} is mirrored")
    matrix = Matrix.Translation(Vector(entry["position"]) - CENTER) @ turn @ Matrix.Diagonal((*entry["scale"], 1))
    obj = bpy.data.objects.new(ARENA, visual)
    obj.matrix_world = matrix
    bpy.context.scene.collection.objects.link(obj)
    for v in visual.vertices:
        p = matrix @ v.co
        low, high = Vector(map(min, low, p)), Vector(map(max, high, p))
    if entry["collisionType"] == "None":
        continue
    if not collision:
        fail(f"{entry['shapeName']} is solid but has no collision mesh")
        continue
    placed.append((entry["shapeName"], matrix))
    offset = len(verts)
    verts += [matrix @ v.co for v in collision.vertices]
    faces += [[offset + i for i in p.vertices] for p in collision.polygons]
tree = BVHTree.FromPolygons(verts, faces)
arena = json.loads((DATA / "arenas.json").read_text())[ARENA]


def check_hall():
    a, b = low + CENTER, high + CENTER
    print("SIZE x %.0f..%.0f  y %.0f..%.0f  z %.0f..%.0f" % (a.x, b.x, a.y, b.y, a.z, b.z))
    for i, axis in enumerate("xyz"):
        if a[i] < HALL_LOW[i] or b[i] > HALL_HIGH[i]:
            fail(f"sticks out of the dojo along {axis}: {a[i]:.1f}..{b[i]:.1f}")


def ground(x, y, top, down=-1):
    hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, down)))
    return hit[0].z if hit[0] else None


def check_places():
    for i, p in enumerate(arena["goals"], 1):
        pos = Vector((p["x"], p["y"], p["z"])) - CENTER
        ceiling = ARENA in ("MirrorCity", "Hourglass") and pos.z > 5
        for x, y in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)):  # a car has to be able to stand in it
            z = ground(pos.x + x, pos.y + y, pos.z + (-3.5 if ceiling else 3.5), 1 if ceiling else -1)
            if z is None or abs(z - pos.z) > (0.6 if x == y == 0 else 1.0):
                fail(f"goal {i} at {tuple(round(c, 1) for c in pos)}: ground is {z}")
                break
    spots = []
    for i, p in enumerate(arena["spawnLocations"], 1):
        pos = Vector((p["x"], p["y"], p["z"])) - CENTER
        facing = radians(90 - p["rz"])
        f, s = Vector((cos(facing), sin(facing), 0)), Vector((-sin(facing), cos(facing), 0))
        clear = True
        for a in (-2.8, -1.4, 0, 1.4, 2.8):  # a 5.6 x 2.4 m car needs ground under all of it and nothing in it
            for b in (-1.2, 0, 1.2):
                q = pos + f * a + s * b
                z = ground(q.x, q.y, pos.z + 3.5)
                clear = clear and z is not None and abs(z - pos.z) < 0.9
        if not clear:
            fail(f"spawn {i} at {tuple(round(c, 1) for c in pos)}: a car hangs over an edge or sticks in something")
        for j, other in spots:
            if (other - pos).length < 6.5:
                fail(f"spawns {i} and {j} are {(other - pos).length:.1f} m apart")
        spots.append((i, pos))
        ahead = tree.ray_cast(pos + Vector((0, 0, 0.6)), f, 9)
        if ahead[0] and abs(ahead[1].z) < 0.6:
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
    for kind in ("goals", "spawnLocations"):
        values = [lux(Vector((p["x"], p["y"], p["z"])) - CENTER) for p in arena[kind]]
        print(f"LIGHT {kind}: {min(values):.0f} to {max(values):.0f} lux")
        if min(values) < 150:
            fail(f"{kind} {values.index(min(values)) + 1} is dark: {min(values):.0f} lux")
    views = [(4.4, -1)] if ARENA != "VolcanoClimb" else [(50, -1)]
    if ARENA in ("MirrorCity", "Hourglass"):
        views.append((13, 1))
    for top, down in views:
        spots = []
        for x in range(-104, 105, 3):
            for y in range(-104, 105, 3):
                hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, down)))
                if hit[0] and abs(hit[1].z) > 0.85 and hit[0].z > -1.5:
                    spots.append((lux(hit[0]), x, y))
        dark = sum(s[0] < 100 for s in spots)
        spots.sort()
        print(f"LIGHT {'floor' if down < 0 else 'ceiling'}: darkest {spots[0][0]:.0f} lux at {spots[0][1:]}, middle {spots[len(spots) // 2][0]:.0f}, brightest {spots[-1][0]:.0f}, {dark} of {len(spots)} spots under 100")
        if dark > len(spots) * 0.03:
            fail(f"{dark / len(spots):.0%} is dark")
    overlap = max(sum((pos - q).length < light["radius"] for pos, light in lights) for q, _ in lights)
    print(f"LIGHT {len(lights)} lights, at most {overlap} reach the same spot")


def drive(label, path, z=0.0, most=0.45):
    """Follows a route (points every 10 cm or so) for the middle and both wheels: no holes, steps, walls or steep bits"""
    steepest = 0
    for side in (-0.9, 0, 0.9):
        height, last = z, None
        for i in range(len(path) - 1):
            d = (path[i + 1] - path[i]).normalized()
            q = path[i] + Vector((-d.y, d.x, 0)) * side
            found = ground(q.x, q.y, height + 1.9)
            if found is None or height - found > 1:
                return fail(f"{label}: hole at {q.x:.1f}, {q.y:.1f}")
            if last is not None:
                if abs(found - height) > 0.08:
                    return fail(f"{label}: step of {found - height:.2f} m at {q.x:.1f}, {q.y:.1f}, height {height:.1f}")
                if i % 5 == 0:
                    steepest = max(steepest, abs(found - last) / (path[i] - path[i - 5]).length)
            height = found
            if i % 5 == 0:
                last = found
    print(f"ROUTE {label}: ok, steepest {steepest * 100:.0f}%, ends at height {height:.1f}")
    if steepest > most:
        fail(f"{label}: {steepest * 100:.0f}% is too steep")


def push_off(label, start, out, z, reach):
    """Slides sideways off an edge: no wall to run into or to end up on top of, only a gentle lip, then down"""
    step, height, lip = 0.02, z, 0
    for i in range(int(reach / step) + 1):
        found = ground(start[0] + out[0] * i * step, start[1] + out[1] * i * step, z + 1.5)
        if found is None or found < z - 1.5:
            print(f"EDGE {label}: ok, lip of {lip * 100:.0f} cm")
            return
        if found - height > 0.4 * step + 0.004:
            return fail(f"{label}: wall of {found - height:.2f} m, {i * step:.2f} m out")
        height, lip = found, max(lip, found - z)
        if lip > 0.25:
            return fail(f"{label}: lip of more than 25 cm, cars get stuck on top")
    fail(f"{label}: no way down within {reach} m")


def check_bridges(*names):
    """A car can be pushed off both sides of these, all along the middle part"""
    before = len(problems)
    for shape, matrix in placed:
        if Path(shape).stem not in names:
            continue
        reach = max(v.co.x for v in models[shape][1].vertices)
        for k in range(-3, 4):
            for s in (-1, 1):
                spot = matrix @ Vector((reach * 0.2 * k, 0, 0))
                out = (matrix.to_3x3() @ Vector((0, s, 0))).normalized()
                z = ground(spot.x, spot.y, spot.z + 4)
                push_off(f"{Path(shape).stem} at {spot.x:.0f}, {spot.y:.0f}, side {s}", spot, out, z, 6)
    print(f"BRIDGES {len(problems) - before} places to get stuck")


def line(*corners):
    path = []
    for a, b in zip(corners, corners[1:]):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        n = max(1, int((b - a).length / 0.1))
        path += [a.lerp(b, i / n) for i in range(n + 1)][bool(path):]
    return path


def polar(angle, radius, across=0.0):
    c, s = cos(radians(angle)), sin(radians(angle))
    return c * radius - s * across, s * radius + c * across


def check_loops(edge, radius, width):
    """The curved walls: smooth all the way, joined to the floor and the ceiling, and turning gravity around inside the zone"""
    for k in range(4):
        for across in (-width / 2 + 1, 0, width / 2 - 1):
            last = None
            for i in range(-30, 211):  # 0 is straight down, 180 straight up; outside of that it is the floor and the ceiling
                a = radians(max(0, min(180, i)) - 90)
                out = edge + (i * 0.1 if i < 0 else -(i - 180) * 0.1 if i > 180 else 0)
                eye = Vector((*polar(90 * k, out + 0.003, across + 0.003), radius))
                x, y = polar(90 * k, cos(a))
                hit = tree.ray_cast(eye, Vector((x, y, sin(a))))
                if not hit[0]:
                    return fail(f"loop {k}: hole at {i} degrees")
                if abs(hit[3] - radius) > 0.06 or last and abs(hit[3] - last) > 0.03:
                    return fail(f"loop {k}: bump at {i} degrees, {hit[3]:.2f} m from the middle")
                last = hit[3]
    zone = next(t for t in triggers if t["luaFunction"] == "onReverseGravityTrigger")
    bottom = zone["position"][2] - zone["scale"][2] / 2 - CENTER.z
    if abs(bottom - radius) > 0.01:
        fail(f"gravity turns around at {bottom:.1f} m, not halfway at {radius:.1f} m")
    print(f"LOOPS ok, a car needs about {sqrt(2 * 9.81 * radius) * 3.6:.0f} km/h to reach the other side")


def check_jump(label, start, angle, lip_height, slope, gravity):
    """Which speeds get a car from the end of a ramp onto something level?"""
    good = []
    for kmh in range(15, 91, 5):
        v = kmh / 3.6
        vx, vz = v * cos(slope), v * sin(slope)
        t, landed = 0, False
        while t < 12 and not landed:
            t += 0.02
            z = lip_height + vz * t - gravity * t * t / 2
            x, y = start[0] + cos(radians(angle)) * vx * t, start[1] + sin(radians(angle)) * vx * t
            floor = ground(x, y, 3.0) if vz < gravity * t else None
            if z < -1.5:
                break
            landed = floor is not None and z <= floor
        if landed:
            good.append(kmh)
    print(f"JUMP {label}: lands from {good} km/h")
    if len(good) < 5 or good[0] > 40:
        fail(f"{label}: only {good} km/h land")


def picture(file, eye, target, lens=28):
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


def setup_render(sky, sun_color, sun_energy):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.transparent_max_bounces = 12
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, os.cpu_count() // 5)  # a few arenas at once still leave the computer usable
    scene.render.resolution_x, scene.render.resolution_y = 1120, 630
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    back = scene.world.node_tree.nodes["Background"]
    back.inputs[0].default_value, back.inputs[1].default_value = (*sky, 1), 0.6
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = sun_energy, sun_color, radians(2)
    sun.rotation_euler = (radians(48), radians(12), radians(35))
    scene.collection.objects.link(sun)
    if "--day" in args:
        return
    back.inputs[1].default_value, sun.data.energy = 0.15, 0.04  # like in the dark hall of the dojo
    for pos, light in lights:
        lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT"))
        lamp.location = pos
        lamp.data.energy, lamp.data.color = 250 * light["brightness"], light["color"][:3]  # the exposure is a guess, the balance is not
        lamp.data.cycles.cast_shadow, lamp.data.shadow_soft_size = light["castShadows"], 0.1
        lamp.visible_camera = False
        scene.collection.objects.link(lamp)


def moon_base():
    check_bridges("gaCauseway17", "gaCauseway29")
    for k in range(6):
        t = 60 * k
        a, b = polar(t, 57.2), polar(t + 60, 57.2)
        drive(f"causeway {k}", line(polar(t + 25, 57.2 * cos(radians(30)) / cos(radians(5))), polar(t + 35, 57.2 * cos(radians(30)) / cos(radians(5)))), 0.9)
        unit = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
        drive(f"plateau {k} to {(k + 1) % 6}", line((a[0] + unit.x * 9, a[1] + unit.y * 9), (b[0] - unit.x * 9, b[1] - unit.y * 9)))
        if k % 2:
            drive(f"hub to plateau {k}", line(polar(t, 9), polar(t, 57)))
        else:
            slope = 1.6 * 1.7 / 11
            check_jump(f"hub to plateau {k}", polar(t, 26, 4), t, 1.7, slope, 3.5)
            check_jump(f"plateau {k} to hub", polar(t, 42.2, -4), t + 180, 1.7, slope, 3.5)
    return ((0.10, 0.12, 0.18), (1, 0.97, 0.92), 4.5), (("overview", (96, -92, 62), (0, 8, 6)), ("closeup", (46, -34, 9), (-14, 16, 9)))


def asteroid_belt():
    zones = [t for t in triggers if t["name"].startswith("gravityTrigger")]
    if len(zones) != 12:
        fail(f"{len(zones)} zero gravity zones instead of 12")
    for t in zones:
        center, size = Vector(t["position"]) - CENTER, Vector(t["scale"])
        center.z = 0
        along = Vector((1, 0, 0)) if size.x > size.y else Vector((0, 1, 0))
        numbers = [float(n) for n in re.search(r"\{(.+?)\}", t["luaFunction"]).group(1).split(",")]
        for s, (x, y) in ((-1, numbers[0:2]), (1, numbers[2:4])):
            if (Vector((x, y, numbers[4])) - CENTER - center - along * s * max(size.x, size.y) / 2).length > 0.01:
                fail(f"{t['name']}: guides cars to the wrong place")
        side = Vector((-along.y, along.x, 0))
        for s in (-1, 1):
            for across in (-9, 0, 9):  # solid ground right up to the zone, and no lip that stops a car that floats in
                edge = center + along * s * max(size.x, size.y) / 2 + side * across
                q = edge + along * s * 0.6
                z = ground(q.x, q.y, 3)
                if z is None or not -0.8 < z < 0.05:
                    fail(f"{t['name']}: edge at {q.x:.0f}, {q.y:.0f} is at {z}")
                q = edge + along * s * 1.6  # the corners are round
                z = ground(q.x, q.y, 3)
                if z is None or abs(z) > 0.05:
                    fail(f"{t['name']}: slopes down at the edge, cars dive off at {q.x:.0f}, {q.y:.0f}")
                hit = tree.ray_cast(center + side * across + Vector((0, 0, 0.3)), along * s, 34)
                if hit[0]:
                    fail(f"{t['name']}: something is in the way at {tuple(round(c) for c in hit[0])}")
    drive("across an asteroid", line((-75, 62), (-75, 88)))
    drive("across the station", line((5, -14), (5, 14)))
    print("FLOATS 12 gaps are clear")
    return ((0.07, 0.07, 0.14), (1, 0.92, 0.85), 4.0), (("overview", (128, -118, 78), (0, 0, -4)), ("closeup", (52, -20, 9), (0, 2, 6)))


def mirror_city():
    check_loops(55, 12, 16)
    drive("cross street", line((-54, 0), (54, 0)))
    drive("other cross street", line((0, -54), (0, 54)))
    drive("ring road", line((-43, -43), (43, -43), (43, 43), (-43, 43), (-43, -43)))
    return ((0.05, 0.04, 0.10), (0.5, 0.6, 1.0), 0.9), (("overview", (112, -104, 34), (0, 0, 11)), ("closeup", (40, -44, 5), (-6, 4, 11), 20))


def hourglass():
    check_loops(31.4, 9, 12)
    drive("around the glass", [Vector((21 * cos(t), 21 * sin(t), 0)) for t in (i * 0.005 for i in range(1258))])
    drive("wall to wall past the glass", line((-30, 4), (-14, 14), (14, 14), (30, 4)))
    return ((0.20, 0.17, 0.15), (1, 0.86, 0.66), 3.0), (("overview", (62, -58, 26), (0, 0, 8)), ("closeup", (24, -17, 3.5), (-4, 4, 9), 20))


def volcano_climb():
    for half in (0, 180):
        n = 7200
        path = []
        for i in range(n + 1):
            u = 2 * i / n  # half turns
            path.append(Vector((*polar(half + 180 * u, 74 - 20 * u), 0)))
        drive(f"road from {half} degrees", path)
        end = path[-1]
        drive(f"from road {half} around the crater", [Vector((*polar(half + a * 0.2, max(20, 34 - a * 0.05)), 0)) for a in range(1500)], 34)
    drive("around the plain", [Vector((*polar(a * 0.05, 88), 0)) for a in range(7201)])
    lava = next(t for t in triggers if t["name"] == "outOfBoundTriggerLava")
    box, size = Vector(lava["position"]) - CENTER, lava["scale"]
    if ground(0, 0, 34) is None or not box.z - size[2] / 2 < ground(0, 0, 34) + 0.6 < box.z + size[2] / 2:
        fail("a car on the bottom of the lava pool is not out")
    if box.z + size[2] / 2 > 33 or sqrt(2) * size[0] / 2 > 10:
        fail("the lava trigger reaches cars that are still on the rim")
    return ((0.30, 0.25, 0.28), (1, 0.75, 0.55), 2.6), (("overview", (128, -112, 78), (0, 0, 18)), ("closeup", (40, -34, 47), (0, 0, 34), 24))


def pirate_cove():
    check_bridges("gaRopeBridge33", "gaRopeBridge51")
    for k in range(4):
        t, d = 90 * k, 84
        ship = lambda along: polar(t, d + 2.5, along)
        drive(f"deck of ship {k}", line(ship(-20), ship(20)))
        isle, end = polar(t + 45, d), polar(t, d, 19.8)
        away = Vector((end[0] - isle[0], end[1] - isle[1], 0)).normalized()
        drive(f"ship {k} to island {k}", line(end, (isle[0] + away.x * 5, isle[1] + away.y * 5)))
        end = polar(t, d, -19.8)
        isle = polar(t - 45, d)
        away = Vector((end[0] - isle[0], end[1] - isle[1], 0)).normalized()
        drive(f"ship {k} to island {(k + 3) % 4}", line(end, (isle[0] + away.x * 5, isle[1] + away.y * 5)))
        drive(f"skull island to island {k}", line(polar(t + 45, 8), polar(t + 45, d + 4)))
    return ((0.42, 0.56, 0.80), (1, 0.9, 0.74), 3.4), (("overview", (112, -124, 70), (0, 4, -4)), ("closeup", (62, -44, 12), (92, 4, 7), 24), ("skull", (-3.5, -16.2, 4), (0, 0, 5.4), 20))


CHECKS = {"MoonBase": moon_base, "AsteroidBelt": asteroid_belt, "MirrorCity": mirror_city, "Hourglass": hourglass,
          "VolcanoClimb": volcano_climb, "PirateCove": pirate_cove}
check_hall()
check_places()
check_lights()
light, views = CHECKS[ARENA]()
if "--no-render" not in args:
    setup_render(*light)
    for view in views:
        picture(*view)
print(f"RESULT {ARENA}: {len(problems)} problem(s)")
