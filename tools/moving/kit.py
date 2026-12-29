"""What the generators of the arenas with moving parts share. Import it in a script that runs inside Blender, see README.md.

    import kit
    from kit import M, Mesh, R, T
    k = kit.Kit("Seesaw")                            # the arena, its materials are called seesaw_<name>
    k.material("red", (0.8, 0.05, 0.03), rough=0.4)  # see Kit.material for textures and glow
    k.static("Seesaw_Island", visual, collision)     # Client/art/MovingPackAssets/Seesaw_Island.dae
    k.prop("sumo_toy_glove", "Toy glove", visual, collision, ground="rubber")  # Client/vehicles/sumo_toy_glove
    k.decor("Seesaw_Flag", visual)                   # moves, but no car can reach it: no collision, no physics
    k.material("wood", texture=k.texture("wood", rgb), normal=k.normal("wood", height))  # rgb, height = looks.planks()
    a = k.arena(deep=20); a.put("Seesaw_Island", 0, 0); a.goal(..); a.spawn(..); a.light(..)
    k.save(a, parts, safezone=40, environment={"theme": "night"})
"""
import json
import os
import sys
import time
from math import cos, pi, radians, sqrt, tan
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/halloweenPack"), str(ROOT / "tools/carousel")]
import bpy  # noqa: E402
import build_arenas as base  # noqa: E402
import build_parts as props  # noqa: E402
from layers import spread  # noqa: E402
from dae import slim  # noqa: E402,F401  kit.slim, used by the generators
import meshes  # noqa: E402
import smooth  # noqa: E402
import numpy as np  # noqa: E402
from build_arenas import Arena, at  # noqa: E402,F401
from mathutils import Matrix as M, Vector  # noqa: E402
from meshes import Mesh, R, T, around  # noqa: E402,F401

base.ART = "/art/MovingPackAssets/"
meshes.OUT = ROOT / "Client/art/MovingPackAssets"
TEXTURES = ROOT / "Client/art/SumoMaterials"
DATA = ROOT / "Server/Sumo/Data"
VEHICLES = ROOT / "Client/vehicles"
MAX_NODES = 170
MAX_ROLL = 200  # a drum needs many sides to be round
for o in list(bpy.data.objects):  # Blender starts with a cube, a lamp and a camera, those would end up in the first model
    bpy.data.objects.remove(o, do_unlink=True)
CENTER = (base.CX, base.CY, base.CZ)


def world(x, y, z=0.0):
    """For position and crush in moving.json: the arena's middle is 0, 0, 0"""
    return [round(CENTER[0] + x, 4), round(CENTER[1] + y, 4), round(CENTER[2] + z, 4)]


def decor(name, **motion):
    """A part of moving.json for a shape made with Kit.decor: the same motion fields as any other part of that type, plus
    offset (where on the part the shape hangs), upright (it keeps its heading, like a gondola) and spin (on a turntable: it rolls around
    its own x axis too. A ball of radius r at offset (q, 0, 0) rolls over the floor with spin=-q / r)"""
    return dict(motion, decor=True, shape=f"{base.ART}{name}.dae")


def gravity(arena, center, size, strength, push=None, guide=None, name="gravityTrigger"):
    """A box (center and size in arena coordinates) in which cars weigh less: strength -9.81 is normal, -3.5 the moon, 0 floats.
    push and guide: see onSumoGravityTrigger in Sumo.lua. Several boxes need their own name. A box that covers everything one drives on
    is best, 260 x 260 x 90 at (0, 0, 20): cars on an edge of it change weight halfway"""
    call = f"onSumoGravityTrigger(data, {strength}" + (f", {push}" if push is not None or guide else "")
    call += ", {" + ", ".join(str(v) for v in guide) + "}" if guide else ""
    arena.lines.insert(1, {"name": name, "class": "BeamNGTrigger", "__parent": "SimGroup_", "position": arena.world(*center),
                           "luaFunction": f"local function zoneGravity(data)\n\t{call})\nend\n\nzoneGravity", "scale": list(size),
                           "triggerMode": "Overlaps", "triggerTestType": "Bounding box"})


SEAM = 0.04  # m between a fixed floor and a part that cars drive onto. Give that part joint=JOINT in moving.json, check.py allows it then
JOINT = 0.03


def hinged_floor(m, length, width, deep, lean, mat, cell=2.5, seam=SEAM):
    """A floor that tilts at its hinge and joins a fixed floor there without a step, for a swing or snap: the hinge is the model's x axis
    at the height of the floor, right at the edge of the fixed floor, and the floor reaches from there to +y (length) and is width wide.
    lean: a little more than the most degrees it tilts, its underside slopes away that much so it never touches the fixed floor.
    For the collision, and good enough for the visual too. At most 170 corners: 28 x 20 m with cells of 2.5"""
    nx, ny = max(1, round(width / cell)), max(1, round((length - seam) / cell))
    xs, ys = [width * (i / nx - 0.5) for i in range(nx + 1)], [seam + (length - seam) * j / ny for j in range(ny + 1)]
    low = [-min(deep, 0.08 + (y - seam) / tan(radians(lean))) for y in ys]
    verts = [(x, y, 0.0) for y in ys for x in xs] + [(x, y, z) for y, z in zip(ys, low) for x in (xs[0], xs[-1])]
    row, below = nx + 1, (nx + 1) * (ny + 1)
    faces = [(j * row + i, j * row + i + 1, (j + 1) * row + i + 1, (j + 1) * row + i) for j in range(ny) for i in range(nx)]
    for j in range(ny):
        a, b = below + 2 * j, below + 2 * j + 2
        faces += [(a, b, b + 1, a + 1), (j * row, (j + 1) * row, b, a), (j * row + nx, a + 1, b + 1, (j + 1) * row + nx)]
    faces.append((below, below + 1, *[i for i in range(nx, -1, -1)]))
    faces.append((below + 2 * ny + 1, below + 2 * ny, *[ny * row + i for i in range(nx + 1)]))
    m.add(verts, faces, mat)


def floor_cells(m, size, deep, mat, cell=2.4, x=0.0, y=0.0, top=0.0):
    """Collision of a block that cars drive on: squares of at most cell m, all one closed shape, its top at z = top"""
    nx, ny = max(1, round(size[0] / cell)), max(1, round(size[1] / cell))
    xs, ys = [x - size[0] / 2 + size[0] * i / nx for i in range(nx + 1)], [y - size[1] / 2 + size[1] * j / ny for j in range(ny + 1)]
    ids, verts, faces = {}, [], []

    def v(i, j, up):
        if (i, j, up) not in ids:
            ids[i, j, up] = len(verts)
            verts.append((xs[i], ys[j], top if up else top - deep))
        return ids[i, j, up]
    faces += [(v(i, j, 1), v(i + 1, j, 1), v(i + 1, j + 1, 1), v(i, j + 1, 1)) for i in range(nx) for j in range(ny)]
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        faces.append((v(*a, 0), v(*b, 0), v(*b, 1), v(*a, 1)))
    faces.append(tuple(v(*a, 0) for a in reversed(rim)))
    m.add(verts, faces, mat)


# ---------------------------------------------------------------- drums that cars drive along, and what they lie between
# A drum curves down beside its middle. A flat floor at its end is a step up there, and a car never gets off. So a drum lies higher than
# the floor, and at both ends a cradle has its curve and flattens out towards the floor.

HOLDS, HALF_CAR, SLIT = 0.485, 0.75, 0.05  # sin of the steepest place a car stays on, m from its middle to its wheels, m between drum and cradle


def drum_use(radius):
    """m beside its middle where a wheel can be of a car that still holds on to a drum"""
    return radius * HOLDS + HALF_CAR


def drum_rise(radius):
    """m that the top of a drum has to be above the floor: position it at floor + drum_rise(radius) - radius"""
    return radius - sqrt(radius * radius - drum_use(radius) ** 2)


def drum(m, radius, x0, x1, mat, n=28, rings=5, matrix=None):
    """Collision of a drum along x: enough sides to be round, half of what is left of them outside and half inside of the radius"""
    m.lathe([(radius * (1.5 - cos(pi / n) / 2), x0 + (x1 - x0) * i / (rings - 1)) for i in range(rings)], mat, n=n,
            matrix=(matrix or M()) @ R(pi / 2, 4, "Y"))


def cradle(radius, gap, floor, trim, length=4.5, wide=24, steps=12, up=0.008, seen=0.012):
    """What leads from a floor onto a drum, as (visual, collision) for static(). Its origin is the edge of the floor right in front of the
    end of the drum, +x points away from the drum. gap: m from the edge of the floor to the end of the drum. It lies up m above the floor,
    so no wheel feels it, and looks seen m higher than that, so it doesn't flicker"""
    use, rise, over = drum_use(radius), drum_rise(radius), gap - SLIT
    xs = [-over, 0.0] + [length * i / steps for i in range(1, steps + 1)]
    ys = [-use + 2 * use * j / wide for j in range(wide + 1)]

    def z(x, y):
        t = min(1, max(0, x / length))
        return max(0.0, rise - radius + sqrt(radius * radius - y * y)) * (1 - t * t * (3 - 2 * t)) + up
    verts = [(x, y, z(x, y)) for x in xs for y in ys] + [(x, y, z(x, y) - 0.25 if x < 0 else -0.25) for x in xs for y in ys]
    row, half = wide + 1, len(xs) * (wide + 1)
    faces, mats = [], []
    for i in range(len(xs) - 1):
        for j in range(wide):
            a = i * row + j
            faces += [(a, a + row, a + row + 1, a + 1), (half + a, half + a + 1, half + a + row + 1, half + a + row)]
            mats += [trim if j in (0, wide - 1) or i == 0 else floor, trim]
        for j, turn in ((0, 1), (wide, -1)):
            a = i * row + j
            faces.append((a, half + a, half + a + row, a + row)[::turn])
            mats.append(trim)
    for i, turn in ((0, -1), (len(xs) - 1, 1)):
        for j in range(wide):
            a = i * row + j
            faces.append((a, half + a, half + a + 1, a + 1)[::turn])
            mats.append(trim)
    v, c = Mesh(), Mesh()
    v.add([(x, y, z + seen) for x, y, z in verts], faces, mats, uv=3.0)
    c.add(verts, faces, floor)
    return v, c


class Kit:
    def __init__(self, arena):
        self.name, self.prefix, self.materials = arena, arena.lower() + "_", {}

    def texture(self, name, rgb):
        """rgb: array of rows x columns x 3, 0..1 (sRGB), sizes a power of 2. The first row is the top. Returns the name to use in material()"""
        rgb = np.clip(np.asarray(rgb, dtype=np.float32), 0, 1)[::-1]
        h, w = rgb.shape[:2]
        image = bpy.data.images.new(name, w, h)
        image.pixels.foreach_set(np.dstack([rgb, np.ones((h, w), np.float32)]).ravel())
        image.filepath_raw, image.file_format = str(TEXTURES / f"mv_{self.prefix}{name}.png"), "PNG"
        image.save()
        return f"mv_{self.prefix}{name}.png"

    def normal(self, name, height, strength=4.0):
        """The normal map of a height picture (0..1), for material(normal=..)"""
        dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
        dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
        n = np.dstack([-dx, dy, np.ones_like(height)])
        return self.texture(name + "_nm", n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5)

    def material(self, name, color=(1, 1, 1), texture=None, normal=None, rough=0.6, metal=0.0, glow=None, glowmap=None, opacity=None, ground="ASPHALT", scroll=None):
        """color: 0..1 linear, also tints the texture. texture, normal, glowmap: file names in Client/art/SumoMaterials (hw_*, sk_*, ... exist).
        glow: a color it shines in by itself. ground: ASPHALT, ASPHALT_WET, DIRT, ICE, ... how fixed floors grip.
        scroll: (x, y, speed), the texture slides that way: water, waterfalls, clouds, code. Costs nothing, but render.py shows it still. Returns the full name, that is what Mesh wants"""
        full = self.prefix + name
        stage = {"baseColorFactor": [*color, opacity or 1], "roughnessFactor": rough, "metallicFactor": metal, "useAnisotropic": True}
        for key, file in (("baseColorMap", texture), ("normalMap", normal), ("emissiveMap", glowmap)):
            if file:
                assert (TEXTURES / file).exists(), file
                stage[key] = "/art/SumoMaterials/" + file
        if glow or glowmap:
            stage["emissiveFactor"] = list(glow or (1, 1, 1))
        if scroll:
            stage.update(animFlags=1, scrollDir=list(scroll[:2]), scrollSpeed=scroll[2])
        entry = {"name": full, "mapTo": full, "class": "Material", "Stages": [stage, {}, {}, {}], "translucentBlendOp": "None", "version": 1.5, "groundType": ground}
        if opacity:
            stage["opacityFactor"] = opacity
            entry.update(translucent=True, translucentBlendOp="LerpAlpha", translucentZWrite=False, doubleSided=True, castShadows=False)
        self.materials[full] = entry
        return full

    def _known(self, *used):
        missing = {m for mesh in used if mesh for m in mesh.materials} - set(self.materials)
        assert not missing, f"no material() for {missing}"

    def static(self, name, visual, collision=None, sharp=38, far=None, apart=True, sink=0.0):
        """The name must not end in a digit: the game takes that for a level of detail.
        far: a Mesh with a lot fewer triangles that the game shows instead when the model is small on screen. apart: see layers.py.
        sink: m that it looks lower than it is, for a stall whose floor goes on below the edge of a walkway"""
        assert not name[-1].isdigit(), name
        self._known(visual, collision, *([far] if far else []))
        if apart:
            spread(visual, name)
        for v in visual.bm.verts if sink else ():
            v.co.z -= sink
        meshes.export(name, visual, collision, radians(sharp), far)
        slim(meshes.OUT / f"{name}.dae")

    def decor(self, name, visual, far=None, sharp=38):
        """A shape that moves but that no car can reach, so without collision and without physics: the clients move it
        themselves. Put it in the parts with decor(name, type=..., ...) below"""
        self.static(name, visual, None, sharp, far)

    def prop(self, model, title, visual, collision, ground="metal", friction=0.5, reach=None, sharp=38, rolls=False):
        """collision: a coarse Mesh of closed shapes, every corner becomes a node (at most 170) and every triangle something to hit.
        Edges that cars touch should be 2.5 m at most: Mesh.loft and lathe with more rings, or several boxes.
        ground: asphalt_wet and friction 0.6 to drive on (more grip snags tyres on what turns), metal or rubber to be hit by. reach: m from the origin to the anchors, bigger than the model.
        rolls: for a part of type roll, see drum() for its collision: no side of it may catch tyres"""
        assert model.startswith("sumo_") and not model[-1].isdigit(), model
        self._known(visual)
        spread(visual, model)
        solid = collision.to_object("c", radians(180))  # without split edges
        ids, nodes, triangles = {}, {}, []
        for v in solid.data.vertices:
            key = tuple(round(c, 3) for c in v.co)
            ids.setdefault(key, f"n{len(ids)}")
            nodes[ids[key]] = key
        for p in solid.data.polygons:
            corners = [ids[tuple(round(c, 3) for c in solid.data.vertices[i].co)] for i in p.vertices]
            if len(set(corners)) == 3:
                triangles.append(corners)
        assert len(nodes) <= (MAX_ROLL if rolls else MAX_NODES), f"{model}: {len(nodes)} nodes"
        size = max(max(abs(p[0]), abs(p[1])) for p in nodes.values())
        low, high = min(p[2] for p in nodes.values()), max(p[2] for p in nodes.values())
        reach = reach or size + 5
        props.write(model, title, nodes, triangles, reach, min(low, 0) - max(6, size / 3), max(high, 0) + max(9, size / 2), ground, friction, [], rolls)
        bpy.data.objects.remove(solid, do_unlink=True)
        used = list(visual.materials)
        folder = VEHICLES / model
        # the same materials under another name: those of a vehicle are in its own folder
        copies = {}
        for m in used:
            entry = json.loads(json.dumps(self.materials[m]))
            entry["name"] = entry["mapTo"] = "sumo_" + m
            copies["sumo_" + m] = entry
        (folder / "main.materials.json").write_text(json.dumps(copies, indent=1) + "\n", encoding="utf-8", newline="\n")
        visual.materials = ["sumo_" + m for m in used]
        shape = visual.to_object(model + "_mesh", radians(sharp))
        visual.materials = used
        print(f"PROP {model}: {len(nodes)} nodes, {len(triangles)} collision triangles, {len(shape.data.polygons)} triangles")
        bpy.ops.object.select_all(action="DESELECT")
        shape.select_set(True)
        bpy.ops.wm.collada_export(filepath=str(folder / (model + ".dae")), selected=True, triangulate=True, use_texture_copies=False)
        slim(folder / (model + ".dae"))
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)

    def arena(self, deep):
        """deep: m below the floor at which a car is out"""
        return Arena(0, deep)

    def save(self, arena, parts, safezone, environment=None, listed=True):
        """listed: False keeps it out of arenas.json, so nobody can play it"""
        folder = DATA / "arenas" / self.name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "obstacles.prefab.json").write_text("".join(json.dumps(l) + "\n" for l in arena.lines), encoding="utf-8", newline="\n")
        (folder / "moving.json").write_text(json.dumps({"parts": parts}, indent=1) + "\n", encoding="utf-8", newline="\n")
        smooth.run(self.name)
        for level in sorted((ROOT / "Client/levels").iterdir()):  # the game only finds materials in a level's own folder
            if level.is_dir():
                target = level / "main/MissionGroup" / ("moving_" + self.name)
                target.mkdir(parents=True, exist_ok=True)
                (target / "main.materials.json").write_text(json.dumps(self.materials, indent=1) + "\n", encoding="utf-8", newline="\n")
        entry = {"goals": arena.goals, "spawnLocations": arena.spawns, "safezoneTime": safezone}
        if environment:
            entry["environment"] = environment
        print(f"ARENA {self.name}: {len(arena.lines)} objects, {len(arena.goals)} goals, {len(arena.spawns)} spawns, {len(parts)} parts")
        if not listed:
            (folder / "arena.json").write_text(json.dumps(entry, indent=1) + "\n", encoding="utf-8", newline="\n")
            return
        lock, path = DATA / "arenas.lock", DATA / "arenas.json"
        for _ in range(200):  # another arena's generator can be writing it too
            try:
                os.mkdir(lock)
                break
            except FileExistsError:
                time.sleep(0.05)
        try:
            raw = path.read_text(encoding="utf-8")
            arenas = json.loads(raw)
            known = arenas.get(self.name, {}).get("name")  # what players see, written by hand
            arenas[self.name] = {"name": known, **entry} if known else entry
            indent = next((len(l) - len(l.lstrip()) for l in raw.splitlines()[1:] if l.strip()), None) if "\n" in raw.strip() else None
            path.write_text(json.dumps(arenas, indent=indent, separators=None if indent else (",", ":")), encoding="utf-8")
        finally:
            os.rmdir(lock)
