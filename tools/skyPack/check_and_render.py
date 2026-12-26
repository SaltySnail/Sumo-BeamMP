"""Loads the exported models the way the arena files place them, checks the arenas and renders pictures.

Run from the repo root:
blender -b --factory-startup --python tools/skyPack/check_and_render.py -- <picture folder> <arena> [--no-render] [--day] [--view=overview]
<arena> is one of the names in CHECKS at the bottom. They are independent, so run a few at the same time.
"""
import json
import os
import re
import sys
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sky_shapes as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Server/Sumo/Data"
args = sys.argv[sys.argv.index("--") + 1:]
PICTURES, ARENA = Path(args[0]).resolve(), args[1]
PICTURES.mkdir(parents=True, exist_ok=True)
MATERIALS = json.loads((ROOT / "Client/levels/sumo_dojo/main/MissionGroup/skyPack/main.materials.json").read_text())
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
    for top, down in ((13.0, -1),):
        spots = []
        for x in range(-104, 105, 3):
            for y in range(-104, 105, 3):
                hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, down)))
                if hit[0] and abs(hit[1].z) > 0.85 and hit[0].z > -7:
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


def check_bridges(*names, part=0.6):
    """A car can be pushed off both sides of these, all along the middle part"""
    before = len(problems)
    for shape, matrix in placed:
        if Path(shape).stem not in names:
            continue
        reach = max(v.co.x for v in models[shape][1].vertices)
        for k in range(-3, 4):
            for s in (-1, 1):
                spot = matrix @ Vector((reach * part / 3 * k, 0, 0))
                out = (matrix.to_3x3() @ Vector((0, s, 0))).normalized()
                z = ground(spot.x, spot.y, spot.z + 8)  # bridges climb up to 6 m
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


NIGHT = ((0.30, 0.36, 0.50), (1.0, 0.95, 0.85), 2.0)


def way_down(label, x, y):
    found = ground(x, y, 9)
    if found is not None:
        fail(f"{label}: has a bottom at {found:.1f}")


def edges(label, shape, x, y, z, angles):
    """Cars slide off a platform at these angles"""
    for t in angles:
        px, py = S.edge(shape, t, 0.93)
        push_off(f"{label} at {t}", (x + px, y + py), polar(t, 1), z, 9)


def event_horizon():
    check_bridges("skMoonLink0", "skMoonLink1", "skMoonLink2", part=0.3)
    drive("around the outside", ring(43))
    drive("around the hole", ring(17))
    way_down("the hole", 0, 0)
    for k in range(3):
        t = 120 * k + 30
        drive(f"to moon {k}", line(polar(t, 20), polar(t, 85)))
        x, y = polar(t, S.MOON_AT)
        edges(f"moon {k}", (S.MOON, S.MOON, 2), x, y, S.MOON_UP[k], (t, t + 70, t - 70))
    for t in (0, 60, 90, 120, 180, 210, 240, 300, 330):
        push_off(f"outside at {t}", polar(t, 43), polar(t, 1), 0, 6)
        push_off(f"inside at {t}", polar(t, 17), polar(t + 180, 1), 0, 6)
    return NIGHT, (("overview", (96, -92, 62), (0, 4, -4), 24), ("closeup", (44, -26, 9), (0, 6, -4), 18))


def rune_circle():
    check_bridges("skStepLink0", "skStepLink1", "skStepLink2", part=0.6)
    drive("around the monolith", ring(5))
    drive("around the outside", ring(53))
    for k, length in enumerate(S.RAMPS):
        t = 120 * k
        drive(f"up ramp {k}", line(polar(t, S.TERRACES_AT - S.STEP[0] + S.TUCK - length - 1), polar(t, S.TERRACES_AT + 8)))
    for k, (low, high) in enumerate(S.STEP_LINKS):
        drive(f"terrace {low} to {high}", line(*(tuple(p + q for p, q in zip(polar(120 * n, S.TERRACES_AT), polar(60 * (low + high) + (180 if high - low == 2 else 0), S.LINK_OUT))) for n in (low, high))), S.STEP_UP[low])
    for k in range(3):
        x, y = polar(120 * k, S.TERRACES_AT)
        edges(f"terrace {k}", S.STEP, x, y, S.STEP_UP[k], (120 * k, 120 * k + 60, 120 * k - 60))
        drive(f"under link {k}", line(polar(120 * k + 60, 50), polar(120 * k + 60, 6)))
    edges("ground", S.GROUND, 0, 0, 0, [t for t in range(0, 360, 20) if t % 120 != 60])  # a pillar stands at the others
    return NIGHT, (("overview", (92, -94, 62), (0, 0, 0), 24), ("closeup", (30, -44, 8), (10, 10, 5), 18))


def cloud_temple():
    check_bridges(*{"sk" + S.link_name(*l[4:]) for l in S.TEMPLE_LINKS}, part=0.5)
    for x, y, z, turn, length, rise in S.TEMPLE_LINKS:
        d = Vector((*polar(turn, 1), 0))
        far = length / 2 + 4
        middle = Vector((x, y, 0))
        drive(f"link at {x:.0f}, {y:.0f}", line((middle - d * far).xy, (middle + d * far).xy), z)
    drive("through the shrine", line((-88, 0), (-55, 0)), 6)
    for name, (x, y, z, shape) in S.TEMPLE.items():
        corners = (30, 60, 120, 150, 210, 240, 300, 330) if name == "C" else (45, 60, 120, 135, 225, 240, 300, 315)
        edges(name, shape, x, y, z, corners)  # between the bridges and the pillars
    return NIGHT, (("overview", (104, -118, 66), (0, 0, -4), 24), ("closeup", (-20, -30, 13), (-72, 4, 8), 20))


def moonlit_fountain():
    check_bridges("skSpokeFlat", "skSpokeUp", "skArc", part=0.35)
    drive("around the fountain", ring(13))
    for k in range(6):
        t, up = 60 * k, S.PAD_UP * (k % 2)
        drive(f"spoke {k}", line(polar(t, 12), polar(t, S.PAD_AT + 9)))
        drive(f"arc {k}", line(polar(t, S.PAD_AT), polar(t + 60, S.PAD_AT)), up)
        x, y = polar(t, S.PAD_AT)
        edges(f"pad {k}", (S.PAD, S.PAD, 2), x, y, up, (t, t + 60, t - 60))
        edges(f"basin {k}", (S.BASIN, S.BASIN, 2), 0, 0, 0, (t + 30,))
    return NIGHT, (("overview", (84, -84, 54), (0, 0, 0), 24), ("closeup", (30, -40, 9), (0, 0, 6), 20))


CHECKS = {"EventHorizon": event_horizon, "RuneCircle": rune_circle, "CloudTemple": cloud_temple, "MoonlitFountain": moonlit_fountain}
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
