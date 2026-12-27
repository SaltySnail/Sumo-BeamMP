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
import re
import sys
import time
from math import radians
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/halloweenPack"), str(ROOT / "tools/carousel")]
import bpy  # noqa: E402
import build_arenas as base  # noqa: E402
import build_parts as props  # noqa: E402
import meshes  # noqa: E402
import numpy as np  # noqa: E402
from build_arenas import Arena, at  # noqa: E402,F401
from mathutils import Matrix as M, Vector  # noqa: E402
from meshes import Mesh, R, T, around  # noqa: E402,F401

base.ART = "/art/MovingPackAssets/"
meshes.OUT = ROOT / "Client/art/MovingPackAssets"
TEXTURES = ROOT / "Client/art/SumoMaterials"
DATA = ROOT / "Server/Sumo/Data"
VEHICLES = ROOT / "Client/vehicles"
MAX_NODES = 130
for o in list(bpy.data.objects):  # Blender starts with a cube, a lamp and a camera, those would end up in the first model
    bpy.data.objects.remove(o, do_unlink=True)
CENTER = (base.CX, base.CY, base.CZ)


def world(x, y, z=0.0):
    """For position and crush in moving.json: the arena's middle is 0, 0, 0"""
    return [round(CENTER[0] + x, 4), round(CENTER[1] + y, 4), round(CENTER[2] + z, 4)]


def decor(name, **motion):
    """A part of moving.json for a shape made with Kit.decor: the same motion fields as any other part of that type, plus
    offset (where on the part the shape hangs) and upright (it keeps its heading, like a gondola)"""
    return dict(motion, decor=True, shape=f"{base.ART}{name}.dae")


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


def slim(file):
    """Makes an exported .dae a lot smaller: fewer digits, and every normal and place in a texture only once"""
    text = file.read_text(encoding="utf-8")

    def block(found):
        part = found[0]
        remap = []
        for name, digits, wide in (("positions", 3, 3), ("normals", 2, 3), ("map-0", 3, 2)):
            array = re.search(r'(<float_array id="[^"]*-' + name + r'-array" count=")(\d+)(">)([^<]*)(</float_array>)', part)
            if not array:
                remap.append(None)
                continue
            values = array[4].split()
            seen, index = {}, []
            for i in range(0, len(values), wide):
                key = " ".join(f"{round(float(q), digits) + 0.0:.{digits}f}".rstrip("0").rstrip(".") for q in values[i:i + wide])
                index.append(seen.setdefault(key, len(seen)))
            remap.append(index)
            part = part[:array.start()] + array[1] + str(len(seen) * wide) + array[3] + " ".join(seen) + array[5] + part[array.end():]
            part = re.sub(r'(<accessor source="#[^"]*-' + name + r'-array" count=")\d+', lambda q: q[1] + str(len(seen)), part)

        def indices(q):
            count = part[:q.start()].rfind("<triangles")
            inputs = part[count:q.start()].count("<input")
            numbers = q[1].split()
            return "<p>" + " ".join(str(remap[i % inputs][int(n)]) for i, n in enumerate(numbers)) + "</p>"
        return re.sub(r"<p>([^<]*)</p>", indices, part)
    file.write_text(re.sub(r"<geometry .*?</geometry>", block, text, flags=re.S), encoding="utf-8", newline="\n")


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

    def material(self, name, color=(1, 1, 1), texture=None, normal=None, rough=0.6, metal=0.0, glow=None, glowmap=None, opacity=None, ground="ASPHALT"):
        """color: 0..1 linear, also tints the texture. texture, normal, glowmap: file names in Client/art/SumoMaterials (hw_*, sk_*, ... exist).
        glow: a color it shines in by itself. Returns the full name, that is what Mesh wants"""
        full = self.prefix + name
        stage = {"baseColorFactor": [*color, opacity or 1], "roughnessFactor": rough, "metallicFactor": metal, "useAnisotropic": True}
        for key, file in (("baseColorMap", texture), ("normalMap", normal), ("emissiveMap", glowmap)):
            if file:
                assert (TEXTURES / file).exists(), file
                stage[key] = "/art/SumoMaterials/" + file
        if glow or glowmap:
            stage["emissiveFactor"] = list(glow or (1, 1, 1))
        entry = {"name": full, "mapTo": full, "class": "Material", "Stages": [stage, {}, {}, {}], "translucentBlendOp": "None", "version": 1.5, "groundType": ground}
        if opacity:
            stage["opacityFactor"] = opacity
            entry.update(translucent=True, translucentBlendOp="LerpAlpha", translucentZWrite=False, doubleSided=True, castShadows=False)
        self.materials[full] = entry
        return full

    def _known(self, *used):
        missing = {m for mesh in used if mesh for m in mesh.materials} - set(self.materials)
        assert not missing, f"no material() for {missing}"

    def static(self, name, visual, collision=None, sharp=38, far=None):
        """The name must not end in a digit: the game takes that for a level of detail.
        far: a Mesh with a lot fewer triangles that the game shows instead when the model is small on screen"""
        assert not name[-1].isdigit(), name
        self._known(visual, collision, *([far] if far else []))
        meshes.export(name, visual, collision, radians(sharp), far)
        slim(meshes.OUT / f"{name}.dae")

    def decor(self, name, visual, far=None, sharp=38):
        """A shape that moves but that no car can reach, so without collision and without physics: the clients move it
        themselves. Put it in the parts with decor(name, type=..., ...) below"""
        self.static(name, visual, None, sharp, far)

    def prop(self, model, title, visual, collision, ground="metal", friction=0.5, reach=None, sharp=38):
        """collision: a coarse Mesh of closed shapes, every corner becomes a node (at most 130) and every triangle something to hit.
        Edges that cars touch should be 2.5 m at most: Mesh.loft and lathe with more rings, or several boxes.
        ground: asphalt and friction 0.9 to drive on, metal or rubber to be hit by. reach: m from the origin to the anchors, bigger than the model"""
        assert model.startswith("sumo_") and not model[-1].isdigit(), model
        self._known(visual)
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
        assert len(nodes) <= MAX_NODES, f"{model}: {len(nodes)} nodes"
        size = max(max(abs(p[0]), abs(p[1])) for p in nodes.values())
        low, high = min(p[2] for p in nodes.values()), max(p[2] for p in nodes.values())
        reach = reach or size + 5
        props.write(model, title, nodes, triangles, reach, min(low, 0) - max(6, size / 3), max(high, 0) + max(9, size / 2), ground, friction, [])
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
            arenas[self.name] = entry
            indent = next((len(l) - len(l.lstrip()) for l in raw.splitlines()[1:] if l.strip()), None) if "\n" in raw.strip() else None
            path.write_text(json.dumps(arenas, indent=indent, separators=None if indent else (",", ":")), encoding="utf-8")
        finally:
            os.rmdir(lock)
