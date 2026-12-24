"""Loads the exported models the way the arena files place them, checks the arenas and renders pictures.

Run from the repo root:
blender -b --factory-startup --python tools/spacePack/check_and_render.py -- <picture folder> <arena> [--no-render] [--day]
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
MATERIALS = json.loads((ROOT / "Client/levels/sumo_dojo/main/MissionGroup/spacePack/main.materials.json").read_text())
FLOOR = 435.0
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
        for x, y in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)):  # a car has to be able to stand in it
            z = ground(pos.x + x, pos.y + y, pos.z + 3.5)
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
    spots = []
    for x in range(-122, 123, 3):
        for y in range(-122, 123, 3):
            hit = tree.ray_cast(Vector((x, y, 7.0)), Vector((0, 0, -1)))
            if hit[0] and abs(hit[1].z) > 0.85 and hit[0].z > -1.5:
                spots.append((lux(hit[0]), x, y))
    dark = sum(s[0] < 100 for s in spots)
    spots.sort()
    print(f"LIGHT floor: darkest {spots[0][0]:.0f} lux at {spots[0][1:]}, middle {spots[len(spots) // 2][0]:.0f}, brightest {spots[-1][0]:.0f}, {dark} of {len(spots)} spots under 100")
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


def deck(x, y=0.0):
    """A place on the carrier, which points along +y"""
    return -y, x


def edges(label, outline, z=0.0):
    """Cars can be pushed off all along these sides, given as (from, to), with outside on the right"""
    for (ax, ay), (bx, by) in outline:
        long = Vector((bx - ax, by - ay, 0))
        out = Vector((long.y, -long.x, 0)).normalized()
        for k in range(5):
            spot = Vector((ax, ay, 0)) + long * k / 4 - out * 1.5
            push_off(f"{label} at {spot.x:.0f}, {spot.y:.0f}", spot, out, z, 6)


def star_carrier():
    check_bridges("spLink12")
    drive("runway", line(deck(-40), deck(112)))
    for s in (-1, 1):
        drive(f"ramp to the stern {s}", line(deck(-34, s * 16), deck(-74, s * 16)))
        drive(f"around the tower {s}", line(deck(-73), deck(-73, s * 17), deck(-98.5, s * 17), deck(-98.5)), 4)
        drive(f"alley {s}", line(deck(-48, s * 24.5), deck(-60, s * 26), deck(-72, s * 30), deck(-100, s * 30)))
        for x in (-12, 28):
            drive(f"to hangar {s} at {x}", line(deck(x, s * 14), deck(x, s * 47)))
        drive(f"through hangar {s}", line(deck(-16, s * 47), deck(32, s * 47)))
        edges("carrier", [(deck(-50, 28), deck(38, 28))[::-1] if s > 0 else (deck(-50, -28), deck(38, -28))])
    return ((0.05, 0.06, 0.11), (0.9, 0.94, 1), 3.0), (("overview", (128, -122, 74), (0, 4, -2)), ("deck", (20, -50, 9), (-2, 40, 3), 22), ("engines", (62, -168, 14), (0, -96, 2), 24), ("hangar", (-47, -22, 3.2), (-47, 14, 3.4), 20))


def shuttle_launch():
    check_bridges("spLink30Up3", "spLink30Up6", "spLink35")
    for k in range(4):
        t, high = 90 * k, (3, 6)[k % 2]
        drive(f"ramp {k}", line(polar(t, 34), polar(t, 90)))
        landing = polar(t + 45, 56.5685)
        drive(f"platform {k} to landing pad {k}", line(polar(t, 80), landing), high)
        drive(f"landing pad {k} to platform {(k + 1) % 4}", line(landing, polar(t + 90, 80)), 4.5)
    drive("around the launch table", line((30, -20), (30, 20), (-20, 20), (-20, -20), (30, -20)))
    return ((0.06, 0.07, 0.12), (1, 0.93, 0.85), 3.0), (("overview", (150, -60, 66), (0, 0, 16)), ("shuttle", (-46, -30, 5), (3, 0, 27), 20), ("platforms", (-92, 14, 14), (-30, -34, 6), 22), ("ramp", (66, -20, 13), (6, 6, 14), 20))


def ring_station():
    check_bridges("spLink12", "spLink32")
    drive("around the ring", [Vector((*polar(a * 0.08, 71), 0)) for a in range(4501)])
    drive("around the hub", [Vector((*polar(a * 0.2, 19), 0)) for a in range(1801)])
    for t in (0, 180):
        drive(f"bridge at {t}", line(polar(t, 12), polar(t, 72)))
    for k in range(4):
        drive(f"to ship {k}", line(polar(90 * k + 45, 64), polar(90 * k + 45, 97)))
        drive(f"deck of ship {k}", line(polar(90 * k + 45, 92, -16), polar(90 * k + 45, 92, 15)))
    slope = 1.6 * 1.7 / 11
    for t in (90, 270):
        check_jump(f"hub to ring at {t}", polar(t, 38, 4), t, 1.7, slope, 3.5)
        check_jump(f"ring to hub at {t}", polar(t, 54, -4), t + 180, 1.7, slope, 3.5)
    return ((0.05, 0.06, 0.11), (0.95, 0.96, 1), 3.0), (("overview", (128, -122, 78), (0, 4, 0)), ("ring", (71, -34, 6), (30, 40, 8), 20), ("jump", (-16, 14, 8), (3, 70, 1), 22), ("docked", (100, 24, 13), (62, 72, 0), 22))


def shipyard():
    check_bridges("spLink21", "spLink55")
    zones = [t for t in triggers if t["name"].startswith("gravityTrigger")]
    for t in zones:
        center, size = Vector(t["position"]) - CENTER, Vector(t["scale"])
        center.z = 0
        if abs(size.x - 45) > 0.01:
            fail(f"{t['name']}: the gap is {size.x} m, the guide is tested with 45")
        numbers = [float(n) for n in re.search(r"\{(.+?)\}", t["luaFunction"]).group(1).split(",")]
        for x, y in (numbers[0:2], numbers[2:4]):
            end = Vector((x, y, numbers[4])) - CENTER - center
            if abs(abs(end.x) - size.x / 2) > 0.01 or abs(end.y) > 0.01 or abs(end.z) > 0.01:
                fail(f"{t['name']}: guides cars to the wrong place")
        for s in (-1, 1):
            for across in range(-14, 15, 2):  # solid ground right up to the zone, room to stop, and nothing in the way
                for deep, low in ((0.6, -0.05), (1.6, -0.05), (15, -0.05), (24, -0.05)):
                    q = center + Vector((s * (size.x / 2 + deep), across, 0))
                    z = ground(q.x, q.y, 3)
                    if z is None or not low < z < 0.05:
                        fail(f"{t['name']}: ground at {q.x:.0f}, {q.y:.0f} is at {z}")
                for high in (0.3, 1.1, 2.6):
                    hit = tree.ray_cast(center + Vector((0, across, high)), Vector((s, 0, 0)), 45)
                    if hit[0]:
                        fail(f"{t['name']}: something is in the way at {tuple(round(c) for c in hit[0])}")
    print(f"FLOATS {len(zones)} gaps looked at")
    drive("along the hull", line((0, -76), (0, 76)))
    for s in (-1, 1):
        drive(f"bridge {s}", line((s * 8, 0), (s * 75, 0)))
        drive(f"along the sections {s}", line((s * 75, -66), (s * 75, 66)))
    return ((0.06, 0.06, 0.10), (1, 0.94, 0.86), 3.0), (("overview", (132, -124, 80), (0, 4, 2)), ("hull", (5, -62, 6), (-1, 20, 6), 18), ("gap", (82, 26, 11), (0, 56, 3), 20), ("stern", (-40, -124, 22), (0, -40, 18), 22))


CHECKS = {"StarCarrier": star_carrier, "ShuttleLaunch": shuttle_launch, "RingStation": ring_station, "Shipyard": shipyard}
check_hall()
check_places()
check_lights()
light, views = CHECKS[ARENA]()
if "--no-render" not in args:
    setup_render(*light)
    for view in views:
        picture(*view)
print(f"RESULT {ARENA}: {len(problems)} problem(s)")
