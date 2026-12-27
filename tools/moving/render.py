"""Makes the vote pictures of the arenas with moving parts: the obstacles with the parts where they are a few seconds after GO.

Run from the repo root: blender -b --factory-startup --python tools/moving/render.py -- <arena>[:<degrees>[:<seconds>]] ... [--out <folder>]
Writes Server/Sumo/Data/arenas/<arena>/picture.jpg (640 x 360), or <folder>/<arena>.jpg. An admin's game can take real ones.
With --out also: --size 1280x720, and --look <x>,<y>,<z>,<distance>,<degrees down> to look at one place (arena coordinates) from <degrees>.
"""
import json
import re
import sys
from math import cos, pi, radians, sin, tan
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Server/Sumo/Data"
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(args[args.index("--out") + 1]).resolve() if "--out" in args else None
if OUT:
    del args[args.index("--out"):args.index("--out") + 2]
SIZE, LOOK = (640, 360), None
if "--size" in args:
    SIZE = tuple(int(v) for v in args.pop(args.index("--size") + 1).split("x"))
    args.remove("--size")
if "--look" in args:
    LOOK = [float(v) for v in args.pop(args.index("--look") + 1).split(",")]
    args.remove("--look")
CENTER = Vector((-106.7, 230.6, 435.0))
materials = {}
for file in [*(ROOT / "Client/levels/sumo_dojo/main/MissionGroup").glob("*/main.materials.json"), *(ROOT / "Client/vehicles").glob("sumo_*/main.materials.json")]:
    materials.update(json.loads(file.read_text(encoding="utf-8")))
cache, models = {}, {}


def material(name):
    if name in cache:
        return cache[name]
    mat = cache[name] = bpy.data.materials.new("r_" + name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    data = materials.get(name)
    lower = name.lower()
    stage = data["Stages"][0] if data and data.get("Stages") else {}
    color = stage.get("baseColorFactor") or stage.get("diffuseColor") or ((0.30, 0.31, 0.33) if "concrete" in lower else (0.36, 0.38, 0.42))
    shader.inputs["Base Color"].default_value = (*color[:3], 1)
    shader.inputs["Roughness"].default_value = stage.get("roughnessFactor", 0.7)
    shader.inputs["Metallic"].default_value = min(0.4, stage.get("metallicFactor", 0))
    nodes, links = mat.node_tree.nodes, mat.node_tree.links

    def picture(key, tint, target, data=False):
        if not stage.get(key):
            return
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(ROOT / "Client" / stage[key].lstrip("/")), check_existing=True)
        out = image.outputs[0]
        if data:
            image.image.colorspace_settings.name = "Non-Color"
            bump = nodes.new("ShaderNodeNormalMap")
            links.new(out, bump.inputs["Color"])
            out = bump.outputs[0]
        elif tint:
            mix = nodes.new("ShaderNodeMixRGB")
            mix.blend_type, mix.inputs[0].default_value, mix.inputs[2].default_value = "MULTIPLY", 1, (*tint[:3], 1)
            links.new(out, mix.inputs[1])
            out = mix.outputs[0]
        links.new(out, shader.inputs[target])
    if name in materials:
        picture("baseColorMap", color, "Base Color")
        picture("normalMap", None, "Normal", True)
        picture("emissiveMap", stage.get("emissiveFactor"), "Emission")
    if stage.get("opacityFactor"):
        shader.inputs["Alpha"].default_value, mat.blend_method = stage["opacityFactor"], "BLEND"
    if stage.get("emissiveFactor"):
        shader.inputs["Emission"].default_value = (*stage["emissiveFactor"][:3], 1)
        shader.inputs["Emission Strength"].default_value = 1.5
    return mat


LOD = re.compile(r"_L(\d+)$")


def far_away(o, others):
    """A simpler level of detail of a model (name_L12 next to name_L120), which only shows when it is small on screen"""
    size = LOD.search(o.name.split(".")[0])
    return bool(size) and any(o is not p and LOD.search(p.name.split(".")[0]) and int(LOD.search(p.name.split(".")[0])[1]) > int(size[1]) for p in others)


def load(file):
    if file in models:
        return models[file]
    before = set(bpy.data.objects)
    bpy.ops.wm.collada_import(filepath=str(file))
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    meshes = []
    for o in new:
        if o.type == "MESH" and not o.name.lower().startswith("colmesh") and not far_away(o, new):
            mesh = o.data.copy()
            mesh.transform(o.matrix_world)
            for i, m in enumerate(mesh.materials):
                mesh.materials[i] = material(m.name.split(".")[0] if m else "none")
            meshes.append(mesh)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    models[file] = meshes
    return meshes


def place(file, matrix, points):
    for mesh in load(file):
        obj = bpy.data.objects.new("a", mesh)
        obj.matrix_world = matrix
        bpy.context.scene.collection.objects.link(obj)
        points += [matrix @ Vector(c) for c in obj.bound_box]


def part_matrix(part, t):  # the same as Client/lua/common/sumoMoverPath.lua
    position, angle, tilt = Vector(part["position"]) - CENTER, radians(part.get("heading", 0)), 0
    kind = part["type"]
    if kind in ("arm", "turntable", "roll"):
        gain, faster = (part["speedEnd"] - part["speedStart"]) / part["speedUpTime"], min(t, part["speedUpTime"])
        turned = radians(part["startAngle"]) + part["speedStart"] * t + gain * faster * faster / 2 + gain * faster * (t - faster)
        angle, tilt = (angle, turned) if kind == "roll" else (turned, (turned - radians(part["startAngle"])) * part.get("spin", 0))
    elif kind in ("punch", "snap"):
        p = (t + part["phase"]) % sum(part[k] for k in ("wait", "warn", "out", "hold", "back"))
        way = part["travel"] if kind == "punch" else abs(part["to"] - part["from"])
        wind = -part.get("windup", 0.25 if kind == "punch" else 4)
        for k, a, b in (("wait", 0, 0), ("warn", 0, wind), ("out", wind, way), ("hold", way, way), ("back", way, 0)):
            if p < part[k]:
                break
            p -= part[k]
        moved = a + (b - a) * (0.5 - 0.5 * cos(pi * p / part[k]))
        if kind == "snap":
            tilt = radians(part["from"] + (moved if part["to"] > part["from"] else -moved))
        else:
            pitch = radians(part.get("pitch", 0))
            position += Vector((cos(pitch) * cos(angle), cos(pitch) * sin(angle), sin(pitch))) * moved
    elif kind == "swing":
        tilt = radians(part["angle"]) * sin(2 * pi / part["period"] * (t + part["phase"]))
    else:
        half = part["wait"] + part["move"]
        p = (t + part["phase"]) % (2 * half)
        back = p >= half
        moved = part["travel"] * (0.5 - 0.5 * cos(pi * max(0, p - half * back - part["wait"]) / part["move"]))
        moved = part["travel"] - moved if back else moved
        position += Vector((0, 0, moved)) if kind == "lift" else Vector((cos(radians(part.get("pitch", 0))) * cos(angle), cos(radians(part.get("pitch", 0))) * sin(angle), sin(radians(part.get("pitch", 0))))) * moved
    turn = Matrix.Rotation(angle, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
    if part.get("offset"):  # a decor shape that hangs on the part, see pose() in sumoMoverPath.lua
        position += turn.to_3x3() @ Vector(part["offset"])
    if part.get("upright"):
        turn = Matrix.Rotation(radians(part.get("heading", 0)), 4, "Z")
    return Matrix.Translation(position) @ turn


def part_file(part):
    """The model of a part: a vehicle's, or the shape of a decor part"""
    if part.get("decor"):
        return ROOT / "Client" / part["shape"].lstrip("/")
    model = part.get("model") or "sumo_" + part["type"]
    return ROOT / "Client/vehicles" / model / (model + ".dae")


def render(name, degrees, t):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    scene, points = bpy.context.scene, []
    folder = DATA / "arenas" / name
    for line in (folder / "obstacles.prefab.json").read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry["class"] == "PointLight":
            light = bpy.data.lights.new("l", "POINT")
            light.color, light.energy, light.shadow_soft_size = entry["color"][:3], entry["radius"] ** 2 * 3, 1
            obj = bpy.data.objects.new("l", light)
            obj.location = Vector(entry["position"]) - CENTER
            scene.collection.objects.link(obj)
        if entry["class"] == "TSStatic":
            r = entry["rotationMatrix"]
            turn = Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4()
            place(ROOT / "Client" / entry["shapeName"].lstrip("/"),
                  Matrix.Translation(Vector(entry["position"]) - CENTER) @ turn @ Matrix.Diagonal((*entry["scale"], 1)), points)
    for part in json.loads((folder / "moving.json").read_text(encoding="utf-8"))["parts"]:
        place(part_file(part), part_matrix(part, t), points)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 1.5, (radians(35), radians(15), radians(40))
    scene.collection.objects.link(sun)
    camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    camera.data.angle, camera.data.clip_end = radians(45), 1000
    scene.collection.objects.link(camera)
    scene.camera = camera
    points = [p for p in points if p.z > -4]
    a, down = radians(degrees), radians(38)
    view = Vector((cos(a) * cos(down), sin(a) * cos(down), sin(down)))
    camera.rotation_euler = view.to_track_quat("Z", "Y").to_euler()
    right, up = view.to_track_quat("Z", "Y") @ Vector((1, 0, 0)), view.to_track_quat("Z", "Y") @ Vector((0, 1, 0))
    wide, high = tan(radians(22.5)), tan(radians(22.5)) * 9 / 16
    # the closest place on the view line that shows every point, slid sideways to the middle
    middle, distance = Vector(), 0
    for _ in range(8):
        distance = max(max(abs((p - middle).dot(right)) / wide, abs((p - middle).dot(up)) / high) + (p - middle).dot(view) for p in points)
        seen = [((p - middle).dot(up) / (distance - (p - middle).dot(view)), (p - middle).dot(right) / (distance - (p - middle).dot(view))) for p in points]
        middle += up * (max(s[0] for s in seen) + min(s[0] for s in seen)) / 2 * distance + right * (max(s[1] for s in seen) + min(s[1] for s in seen)) / 2 * distance
    camera.location = middle + view * distance * 1.03
    if LOOK:
        view = Vector((cos(a) * cos(radians(LOOK[4])), sin(a) * cos(radians(LOOK[4])), sin(radians(LOOK[4]))))
        camera.rotation_euler = view.to_track_quat("Z", "Y").to_euler()
        camera.location = Vector(LOOK[:3]) + view * LOOK[3]
    world = scene.world or bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.05, 0.09, 1)
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.use_gtao = True
    scene.eevee.taa_render_samples = 32
    scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", -0.9
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.image_settings.file_format, scene.render.image_settings.quality = "JPEG", 88
    file = OUT / (name + ".jpg") if OUT else folder / "picture.jpg"
    scene.render.filepath = str(file)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name, f"{distance:.0f} m away", file.stat().st_size // 1024, "KB")


def main():
    for arg in args:
        name, degrees, t = [*arg.split(":"), *["", "250", "5"][arg.count(":") + 1:]]
        render(name, float(degrees), float(t))


if __name__ == "__main__":
    main()
