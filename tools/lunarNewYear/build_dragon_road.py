"""Joins everything you drive on in DragonRing into one collision mesh: lnyDragonRoad.dae.

Separate pieces always have walls inside each other where they overlap. Those are level with the road, so you
can't see them, but tires sink in a little and catch on them. One closed mesh has no insides to catch on.

Run from the repo root, after build_models.py and build_arenas.py:
blender -b --factory-startup --python tools/lunarNewYear/build_dragon_road.py
"""
import json
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "Client/art/LunarNewYearAssets"
PREFAB = ROOT / "Server/Sumo/Data/arenas/DragonRing/obstacles.prefab.json"
PIECES = ("lnyDrum", "lnyDragonBody", "lnyDragonHead", "lnyDragonTail", "lnyBridge", "lnyDragonApron")

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.context.scene


def collision(shape, cache={}):
    if shape not in cache:
        before = set(bpy.data.objects)
        bpy.ops.wm.collada_import(filepath=str(ART / f"{shape}.dae"))
        bpy.context.view_layer.update()
        for o in [o for o in bpy.data.objects if o not in before]:
            if o.name.startswith("Colmesh"):
                cache[shape] = o.data.copy()
                cache[shape].transform(o.matrix_world)
            bpy.data.objects.remove(o, do_unlink=True)
    return cache[shape].copy()


lines = [json.loads(l) for l in PREFAB.read_text(encoding="utf-8").splitlines()]
road_line = next(l for l in lines if l.get("shapeName", "").endswith("lnyDragonRoad.dae"))
center = Vector(road_line["position"])
parts = []
for l in lines:
    shape = Path(l.get("shapeName", "")).stem
    if shape not in PIECES:
        continue
    r = l["rotationMatrix"]
    turn = Matrix((r[0:3], r[3:6], r[6:9])).transposed().to_4x4()
    mesh = collision(shape)
    mesh.transform(Matrix.Translation(Vector(l["position"]) - center) @ turn @ Matrix.Diagonal((*l["scale"], 1)))
    mesh.materials.clear()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    for v in bm.verts:  # what should be level is exactly level
        if abs(v.co.z) < 0.001:
            v.co.z = 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(shape, mesh)
    scene.collection.objects.link(obj)
    # the head is a few closed shapes stuck into each other: take them apart
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.mesh.separate(type="LOOSE")
    parts += list(bpy.context.selected_objects)

print(f"{len(parts)} closed shapes")


def holes(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    count = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bm.free()
    return count


print(f"{sum(map(holes, parts))} open edges before joining")


def join(a, b):
    union = a.modifiers.new("union", "BOOLEAN")
    union.operation, union.solver, union.object = "UNION", "EXACT", b
    done = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    a.modifiers.clear()
    a.data = done
    bpy.data.objects.remove(b, do_unlink=True)
    return a


while len(parts) > 1:  # in pairs, so most of the steps are small
    began = time.time()
    parts = [join(*parts[i:i + 2]) if i + 1 < len(parts) else parts[i] for i in range(0, len(parts), 2)]
    print(f"joined to {len(parts)} in {time.time() - began:.1f} s, {sum(map(holes, parts))} open edges", flush=True)
road = parts[0]
bm = bmesh.new()
bm.from_mesh(road.data)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
bm.to_mesh(road.data)
bm.free()
road.data.materials.clear()

base, start = bpy.data.objects.new("base00", None), bpy.data.objects.new("start01", None)
for o in (base, start):
    scene.collection.objects.link(o)
start.parent = base
road.name = "Colmesh-1"
road.parent = start
# the game wants something to draw as well: a little block hidden in the drum
bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, -3))
block = bpy.context.object
block.name = "lnyDragonRoad"
block.data.materials.append(bpy.data.materials.new("lny_lacquer"))
block.parent = start
bpy.ops.object.select_all(action="SELECT")
bpy.ops.wm.collada_export(filepath=str(ART / "lnyDragonRoad.dae"), selected=True, triangulate=True, use_texture_copies=False)
print(f"MODEL lnyDragonRoad: {len(road.data.polygons)} collision triangles")
if open_edges:
    raise SystemExit(f"PROBLEM the road is not closed: {open_edges} open edges")
