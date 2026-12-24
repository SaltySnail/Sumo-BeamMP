"""Loads the exported models the way the arena files place them, checks the arenas and renders pictures.

Run from the repo root:
blender -b --factory-startup --python tools/halloweenPack/check_and_render.py -- <picture folder> <arena> [--no-render] [--day] [--view=overview]
<arena> is one of the names in CHECKS at the bottom. They are independent, so run a few at the same time.
"""
import json
import os
import re
import sys
from math import atan2, cos, degrees, pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shapes as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Server/Sumo/Data"
args = sys.argv[sys.argv.index("--") + 1:]
PICTURES, ARENA = Path(args[0]).resolve(), args[1]
PICTURES.mkdir(parents=True, exist_ok=True)
MATERIALS = json.loads((ROOT / "Client/levels/sumo_dojo/main/MissionGroup/halloweenPack/main.materials.json").read_text())
CENTER = Vector((-106.7, 230.6, 435.0))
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
    for top, down in ((5.2, -1), (16, -1)) if ARENA in ("HauntedBallroom", "BoneSerpent") else ((8.0, -1),):
        spots = []
        for x in range(-104, 105, 3):
            for y in range(-104, 105, 3):
                hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, down)))
                if hit[0] and abs(hit[1].z) > 0.85 and hit[0].z > -1.5:
                    spots.append((lux(hit[0]), x, y))
        dark = sum(s[0] < 100 for s in spots)
        spots.sort()
        print(f"LIGHT {'floor' if top < 10 else 'top'}: darkest {spots[0][0]:.0f} lux at {spots[0][1:]}, middle {spots[len(spots) // 2][0]:.0f}, brightest {spots[-1][0]:.0f}, {dark} of {len(spots)} spots under 100")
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


def check_jump(label, start, angle, base, lip_height, slope, gravity=9.81):
    """Which speeds get a car from the end of a ramp onto something level?"""
    good = []
    for kmh in range(15, 91, 5):
        v = kmh / 3.6
        vx, vz = v * cos(slope), v * sin(slope)
        t, landed = 0, False
        while t < 12 and not landed:
            t += 0.02
            z = base + lip_height + vz * t - gravity * t * t / 2
            x, y = start[0] + cos(radians(angle)) * vx * t, start[1] + sin(radians(angle)) * vx * t
            floor = ground(x, y, base + 3.0) if vz < gravity * t else None
            if z < base - 1.5:
                break
            landed = floor is not None and z <= floor
        if landed:
            good.append(kmh)
    print(f"JUMP {label}: lands from {good} km/h")
    if len(good) < 5 or good[0] > 60:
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
    scene.cycles.samples = 9
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.transparent_max_bounces = 12
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, os.cpu_count() // 5)  # a few arenas at once still leave the computer usable
    scene.render.resolution_x, scene.render.resolution_y = 880, 495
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


def ring(radius, z=0.0, start=0, stop=360):
    n = int(radius * radians(abs(stop - start)) / 0.1)
    return [Vector((*polar(start + (stop - start) * i / n, radius), 0)) for i in range(n + 1)]


NIGHT = ((0.10, 0.10, 0.22), (0.7, 0.8, 1.0), 2.0)


def jack_o_lantern():
    drive("around the candle", ring(24))
    for k in range(3):
        drive(f"mouth {k} to its leaf", line(polar(120 * k, 12), polar(120 * k, 70)))
        for y in (-5, 5):  # out between the teeth, over the edge
            eye = Vector((*polar(120 * k, 20, y), 1.4))
            hit = tree.ray_cast(eye, Vector((*polar(120 * k, 1), 0)), 25)
            if hit[0]:
                fail(f"mouth {k} is closed at {y} m")
    return NIGHT, (("overview", (118, -62, 40), (0, 0, 14), 26), ("inside", (-27, -14, 7), (30, 4, 9), 17))


def witch_cauldron():
    check_bridges("hwPlankBridge")
    drive("around the rim", ring(32))
    for k in range(3):
        drive(f"rim {k} to the lid", line(polar(120 * k, 34), polar(120 * k, 3)))
        drive(f"rim to table {k}", line(polar(120 * k + 60, 31), polar(120 * k + 60, 58)))
    drive("around the hat", [Vector((polar(300, 66)[0] + polar(a * 0.1, 10)[0], polar(300, 66)[1] + polar(a * 0.1, 10)[1], 0)) for a in range(3601)])
    return NIGHT, (("overview", (92, -84, 52), (0, 0, -4), 26), ("closeup", (38, -30, 9), (-8, 10, 2), 20))


def graveyard():
    for x, y, turn in S.GRAVES:
        if ground(x, y, 3) is not None and ground(x, y, 3) > -14:
            fail(f"grave at {x}, {y} has a bottom at {ground(x, y, 3):.1f}")
    drive("over the hill", line((-30, 6), (30, 6)))
    drive("the other way", line((5, -31), (5, 31)))
    for s in (-1, 1):
        drive(f"through crypt {s}", line((s * 26, 0), (s * 53, 0)))
    drive("around the hill, between the old and the open graves", ring(24.5))
    return NIGHT, (("overview", (88, -76, 46), (-4, 4, 4), 26), ("closeup", (27, -31, 4.5), (-6, 8, 8), 20))


def spider_web():
    (near, up), (far, top) = S.WEB_NEAR, S.WEB_FAR
    for k in range(8):
        t = 45 * k
        drive(f"spoke {k}", line(polar(t, 0), polar(t, far)))
        drive(f"inner ring {k}", line(polar(t, near), polar(t + 45, near)), up)
        if k not in (1, 4, 6):
            drive(f"outer ring {k}", line(polar(t, far), polar(t + 45, far)), top)
    return NIGHT, (("overview", (96, -92, 50), (0, 0, 4), 26), ("closeup", (39, 3, 5.2), (0, 0, 9.5), 20))


def haunted_ballroom():
    up = S.FLOOR_2
    for k in (0, 2):
        drive(f"stairs {k}", line(polar(90 * k, 1), polar(90 * k, 35)))
        drive(f"below the balcony {k}", line(polar(90 * k, 34.5, -30), polar(90 * k, 34.5, 30)))
    drive("around the balcony", line((-35, -35), (35, -35), (35, 35), (-35, 35), (-35, -35)), up)
    drive("across the dance floor", line((0, -29), (0, 29)))
    return NIGHT, (("overview", (76, -72, 52), (0, 0, 4), 26), ("closeup", (24, -27, 9.5), (-10, 16, 5), 18))


def bone_serpent():
    path = [Vector((*polar(t * 0.05, S.coil(t * 0.05)[0]), 0)) for t in range(0, 10741)]
    drive("the whole back", path)
    last = path[-1]
    drive("into the nest", line(last.to_2d(), polar(degrees(atan2(last.y, last.x)) + 25, 9)), S.COIL_UP)
    for low, high in S.SHORTCUTS:
        near, far = S.shortcut(low, high)
        drive(f"shortcut at {low}", line(polar(low, near + 3), polar(low, far - 3)), S.coil(low)[1])
    return NIGHT, (("overview", (104, -98, 66), (0, 0, 4), 26), ("closeup", (15, 24, 21), (0, -12, 16), 22))


def mad_lab():
    check_bridges("hwCatwalk", "hwLabBridge")
    up, d = S.LAB_UP, S.LAB_AT
    drive("around the brain", ring(11.5))
    for k in range(6):
        t = 60 * k
        drive(f"hub to deck {k}", line(polar(t, 9), polar(t, d + 4)))
        if k % 2:
            drive(f"deck {k} to {(k + 1) % 6}", line(polar(t, d), polar(t + 60, d)), up)
        else:
            side, reach = d * cos(radians(30)), d / 2 - S.LAB_PAD + 2
            for s, turn in ((-1, t + 120), (1, t - 60)):
                start = polar(t + 30, side + 3.8 * s, s * (reach - 11))
                check_jump(f"from deck {k if s < 0 else (k + 1) % 6}", start, turn, up, 1.7, 1.6 * 1.7 / 11)
    return NIGHT, (("overview", (88, -84, 50), (0, 0, 0), 26), ("closeup", (24, -14, 6), (-4, 6, 6.5), 20))


def creepy_carnival():
    for r in (55, 58, 61):
        drive(f"around the track at {r} m", ring(r))
    for k in range(4):
        drive(f"stage to track {k}", line(polar(90 * k, 17), polar(90 * k, 60)))
        for along in (-14, -7, 0, 7, 14):
            t = max(0, min(1, (along + 13.5) / 27))
            for s in (-1, 1):
                push_off(f"pier {k} at {along}, side {s}", polar(90 * k, 37 + along, s * 1.5), polar(90 * k, 0, s), 0.8 * (1 - cos(2 * pi * t)) / 2 - 0.015, 4)
    for t in range(0, 360, 5):
        for r, s in ((S.TRACK_OUT - 3, 1), (S.TRACK_IN + 3, -1)):
            if s > 0 or t % 90:  # the piers land on the inside
                push_off(f"track at {t}, side {s}", polar(t, r), polar(t, s), S.track(t), 5)
        if 10 < t % 90 < 80:  # next to the piers
            push_off(f"stage at {t}", polar(t, S.STAGE - 3), polar(t, 1), 0, 5)
    drive("through the clown", line((-20, 0), (20, 0)))
    drive("around the clown", ring(16))
    return NIGHT, (("overview", (102, -90, 50), (-6, 6, 4), 26), ("closeup", (33, -13, 7), (0, 0, 8.5), 22))


CHECKS = {"JackOLantern": jack_o_lantern, "WitchCauldron": witch_cauldron, "Graveyard": graveyard, "SpiderWeb": spider_web,
          "HauntedBallroom": haunted_ballroom, "BoneSerpent": bone_serpent, "MadLab": mad_lab, "CreepyCarnival": creepy_carnival}
if any("gravity" in t["luaFunction"].lower() for t in triggers):
    fail("changes gravity")
check_hall()
check_places()
check_lights()
light, views = CHECKS[ARENA]()
if "--no-render" not in args:
    setup_render(*light)
    only = next((a[7:] for a in args if a.startswith("--view=")), None)
    for view in views:
        if only in (None, view[0]):
            picture(*view)
print(f"RESULT {ARENA}: {len(problems)} problem(s)")
