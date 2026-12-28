"""Makes the moving parts of arenas: Client/vehicles/sumo_arm and sumo_lift, with their models and materials.

Run from the repo root: python tools/carousel/build_parts.py
Both are props whose nodes only hang on four fixed anchors. lua/vehicle/extensions/sumoMover.lua moves them by changing the
lengths of those beams, so nothing a car does can shove them.
"""
import json
from math import cos, log, pi, radians, sin, tan
from pathlib import Path

VEHICLES = Path(__file__).resolve().parents[2] / "Client/vehicles"
# The arm, the same as in lua/common/sumoMoverPath.lua: m, m, and degrees its front face points outwards
ARM_FROM, ARM_TO, ARM_SWEEP = 2.0, 18.0, 30.0
ARM_LOW, ARM_HIGH, ARM_HALF = 0.3, 1.3, 0.5  # m above the floor, and half its thickness
STATIONS = (2.0, 3.0, 4.5, 6.5, 8.8, 11.1, 13.4, 15.7, 18.0)
LIFT_HALF, LIFT_DEEP = 4.7, 5.0
COLORS = {"sumo_arm_orange": (0.95, 0.30, 0.02), "sumo_arm_dark": (0.03, 0.03, 0.035),
          "sumo_lift_blue": (0.03, 0.17, 0.62), "sumo_lift_dark": (0.02, 0.05, 0.16), "sumo_lift_yellow": (0.95, 0.62, 0.02)}


def dae(name, faces):
    """faces: (material, corners in order, seen from outside)"""
    points, normals, by_material = [], [], {}
    for material, corners in faces:
        a, b, c = corners[0], corners[1], corners[2]
        u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        length = sum(x * x for x in n) ** 0.5
        start = len(points)
        points += corners
        normals.append([x / length for x in n])
        for k in range(1, len(corners) - 1):
            by_material.setdefault(material, []).extend((start + i, len(normals) - 1, uv) for i, uv in ((0, 0), (k, 1), (k + 1, 2)))

    def source(key, rows, names):
        flat = " ".join(f"{x:.5f}" for row in rows for x in row)
        params = "".join(f'<param name="{n}" type="float"/>' for n in names)
        return (f'<source id="{key}"><float_array id="{key}-a" count="{len(rows) * len(names)}">{flat}</float_array><technique_common>'
                f'<accessor source="#{key}-a" count="{len(rows)}" stride="{len(names)}">{params}</accessor></technique_common></source>')
    triangles = "".join(
        f'<triangles material="{m}" count="{len(v) // 3}"><input semantic="VERTEX" source="#v" offset="0"/><input semantic="NORMAL" source="#n" offset="1"/>'
        f'<input semantic="TEXCOORD" source="#t" offset="2" set="0"/><p>{" ".join(f"{a} {b} {c}" for a, b, c in v)}</p></triangles>' for m, v in by_material.items())
    effects = "".join(f'<effect id="{m}-e"><profile_COMMON><technique sid="common"><lambert><diffuse><color>{" ".join(map(str, COLORS[m]))} 1</color></diffuse></lambert></technique></profile_COMMON></effect>' for m in by_material)
    materials = "".join(f'<material id="{m}" name="{m}"><instance_effect url="#{m}-e"/></material>' for m in by_material)
    binds = "".join(f'<instance_material symbol="{m}" target="#{m}"/>' for m in by_material)
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1"><asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n'
            f'<library_effects>{effects}</library_effects>\n<library_materials>{materials}</library_materials>\n'
            f'<library_geometries><geometry id="{name}-m" name="{name}"><mesh>{source("p", points, "XYZ")}{source("n", normals, "XYZ")}{source("t", [(0, 0), (1, 0), (1, 1)], "ST")}'
            f'<vertices id="v"><input semantic="POSITION" source="#p"/></vertices>{triangles}</mesh></geometry></library_geometries>\n'
            f'<library_visual_scenes><visual_scene id="s" name="s"><node id="{name}" name="{name}" type="NODE"><instance_geometry url="#{name}-m"><bind_material><technique_common>{binds}'
            f'</technique_common></bind_material></instance_geometry></node></visual_scene></library_visual_scenes><scene><instance_visual_scene url="#s"/></scene></COLLADA>\n')


STEEP = 0.5  # the z of the normal of the steepest slope a tyre can stand on: 60 degrees


def facing(nodes, triangle):
    """The unit normal of a collision triangle, its corners counterclockwise seen from outside, as BeamNG wants them"""
    a, b, c = (nodes[k] for k in triangle)
    u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = sum(x * x for x in n) ** 0.5 or 1
    return [x / length for x in n]


def loose(nodes, triangles, rolls=False):
    """The nodes of every surface a tyre can stand on. Those must not collide themselves: the triangles still carry the car, but a node
    that collides catches the tyre when it sinks into the surface a little, and pops it. BeamNG's own ramps do the same at their edges.
    rolls: a drum along x, any side of it comes up sooner or later"""
    if rolls:
        return {k for t in triangles for n in [facing(nodes, t)] if (n[1] ** 2 + n[2] ** 2) ** 0.5 >= STEEP for k in t}
    return {k for t in triangles if facing(nodes, t)[2] >= STEEP for k in t}


def write(model, title, nodes, triangles, reach, low, high, ground, friction, faces, rolls=False):
    anchors = {"a1": (reach, reach, low), "a2": (-reach, -reach, low), "a3": (reach, -reach, high), "a4": (-reach, reach, high)}
    r = lambda p: [round(x, 4) for x in p]
    soft = loose(nodes, triangles, rolls)
    part = {
        "information": {"authors": "Sumo", "name": title, "value": 1}, "slotType": "main",
        "refNodes": [["ref:", "back:", "left:", "up:"], ["ref", "back", "left", "up"]],
        "flexbodies": [["mesh", "[group]:"], [model + "_mesh", ["mover"]]],
        "nodes": [["id", "posX", "posY", "posZ"],
                  {"fixed": True, "collision": False, "selfCollision": False, "nodeWeight": 25, "group": ""},
                  ["ref", 0, 0, 0], ["back", 0, 1, 0], ["left", 1, 0, 0], ["up", 0, 0, 1], *([k, *p] for k, p in anchors.items()),
                  {"fixed": False, "collision": True, "staticCollision": False, "nodeWeight": 40, "nodeMaterial": "|NM_METAL",
                   "frictionCoef": friction, "group": "mover"},
                  *([k, *r(p)] for k, p in nodes.items() if k not in soft), {"collision": False},
                  *([k, *r(p)] for k, p in nodes.items() if k in soft), {"collision": True, "group": ""}],
        "beams": [["id1:", "id2:"], {"beamSpring": 4000000, "beamDamp": 3000, "beamDeform": "FLT_MAX", "beamStrength": "FLT_MAX", "mover": True},
                  *([a, n] for n in nodes for a in anchors)],
        "triangles": [["id1:", "id2:", "id3:"], {"groundModel": ground, "dragCoef": 0, "liftCoef": 0}, *triangles],
    }
    folder = VEHICLES / model
    folder.mkdir(parents=True, exist_ok=True)

    def save(name, text):
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    save(model + ".jbeam", json.dumps({model: part}, indent=1) + "\n")
    save(model + ".dae", dae(model + "_mesh", faces))
    save("base.pc", json.dumps({"format": 2, "model": model, "parts": {}, "vars": {}}) + "\n")
    save("info.json", json.dumps({"Name": title, "Brand": "Sumo", "Type": "Prop", "default_pc": "base", "isAuxiliary": True}, indent=1) + "\n")
    save("main.materials.json", json.dumps({m: {
        "name": m, "mapTo": m, "class": "Material", "version": 1.5,
        "Stages": [{"baseColorFactor": [*COLORS[m], 1], "roughnessFactor": 0.45, "metallicFactor": 0.1}, {}, {}, {}],
    } for m in sorted({f[0] for f in faces})}, indent=1) + "\n")
    print(f"{model}: {len(nodes)} nodes, {4 * len(nodes)} beams, {len(triangles)} triangles")


def arm():
    """Its tip points to +x. The inner end is ahead, so the front (counterclockwise) side faces outwards"""
    s, nodes, triangles, faces = radians(ARM_SWEEP), {}, [], []
    for i, radius in enumerate(STATIONS):
        a = tan(s) * log(ARM_TO / radius)
        x, y = radius * cos(a), radius * sin(a)
        nx, ny = cos(a + pi / 2 - s) * ARM_HALF, sin(a + pi / 2 - s) * ARM_HALF  # towards the front
        for c, (side, z) in enumerate(((-1, ARM_LOW), (1, ARM_LOW), (1, ARM_HIGH), (-1, ARM_HIGH))):
            nodes[f"s{i}_{c}"] = (x + side * nx, y + side * ny, z)
    last = len(STATIONS) - 1
    quads = [((i, c), (i + 1, c), (i + 1, (c + 1) % 4), (i, (c + 1) % 4)) for i in range(last) for c in range(4)]
    quads += [((0, 0), (0, 1), (0, 2), (0, 3)), ((last, 3), (last, 2), (last, 1), (last, 0))]
    for q in quads:
        # the side of each quad that points away from the middle of the arm is the outside
        ids = [f"s{i}_{c}" for i, c in q]
        middle = [sum(nodes[f"s{i}_{c}"][k] for i in {j for j, _ in q} for c in range(4)) / (4 * len({j for j, _ in q})) for k in range(3)]
        if len({j for j, _ in q}) == 1:  # an end: away from the neighbouring station
            j = 1 if q[0][0] == 0 else last - 1
            middle = [sum(nodes[f"s{j}_{c}"][k] for c in range(4)) / 4 for k in range(3)]
        a, b, c = (nodes[k] for k in ids[:3])
        u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if sum(n[k] * (a[k] - middle[k]) for k in range(3)) < 0:
            ids.reverse()
        triangles += [[ids[0], ids[1], ids[2]], [ids[0], ids[2], ids[3]]]
        faces.append(("sumo_arm_dark" if q[0][0] % 2 else "sumo_arm_orange", [nodes[k] for k in ids]))
    write("sumo_arm", "Sumo arena arm", nodes, triangles, 23, -6, 12, "metal", 0.3, faces)


def block(model, title, size, deep, top, side, edge, ground="asphalt", friction=0.9, cell=2.4):
    """A closed block with its top at z = 0: size (x, y) in m, colours are names in COLORS. Cars can stand on it and can't get under it"""
    hx, hy = size[0] / 2, size[1] / 2
    nx, ny = max(1, round(size[0] / cell)), max(1, round(size[1] / cell))
    nodes, triangles, faces = {}, [], []
    ax, ay = [-hx + 2 * hx * i / nx for i in range(nx + 1)], [-hy + 2 * hy * j / ny for j in range(ny + 1)]
    for i in range(nx + 1):
        for j in range(ny + 1):
            nodes[f"t{i}_{j}"] = (ax[i], ay[j], 0)
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    for i, j in rim:
        nodes[f"b{i}_{j}"] = (ax[i], ay[j], -deep)
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = f"t{i}_{j}", f"t{i + 1}_{j}", f"t{i + 1}_{j + 1}", f"t{i}_{j + 1}"
            triangles += [[a, b, c], [a, c, d]]
    for k, (i, j) in enumerate(rim):  # counterclockwise from above
        u, v = rim[(k + 1) % len(rim)]
        a, b, c, d = f"b{i}_{j}", f"b{u}_{v}", f"t{u}_{v}", f"t{i}_{j}"
        triangles += [[a, b, c], [a, c, d]]
    corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    inner = [(x * (hx - 0.45) / hx, y * (hy - 0.45) / hy) for x, y in corners]
    band = min(0.35, deep / 2)
    faces.append((top, [(*p, 0) for p in inner]))
    faces.append((side, [(*p, -deep) for p in reversed(corners)]))
    for k in range(4):
        a, b, p, q = corners[k], corners[(k + 1) % 4], inner[(k + 1) % 4], inner[k]
        faces.append((edge, [(*a, 0), (*b, 0), (*p, 0), (*q, 0)]))
        faces.append((edge, [(*a, -band), (*b, -band), (*b, 0), (*a, 0)]))
        faces.append((side, [(*a, -deep), (*b, -deep), (*b, -band), (*a, -band)]))
    write(model, title, nodes, triangles, max(hx, hy) + 4.3, -deep - 5, 9, ground, friction, faces)


def lift():
    block("sumo_lift", "Sumo arena lift", (2 * LIFT_HALF, 2 * LIFT_HALF), LIFT_DEEP, "sumo_lift_blue", "sumo_lift_dark", "sumo_lift_yellow")


if __name__ == "__main__":
    arm()
    lift()
