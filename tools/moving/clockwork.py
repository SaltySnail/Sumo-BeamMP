"""Makes the arena Clockwork: its two hands (Client/vehicles/sumo_clock_*), the clock face (Client/art/MovingPackAssets/clock_*)
and the layout.

Run from the repo root: python tools/moving/clockwork.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are. Checked by tests/movingClockwork_test.lua.

Seen from above, distances from the middle in m, all floor at the same height:
     0 ..  2    axle, 2.8 m high
     2 .. 15    inner disc, swept by the short hand (to 16)
    15 .. 21    open, with six spokes at 0, 60, .. 300 degrees
    21 .. 33    outer ring, swept by the long hand (to 32.5), with six slots to fall through at 30, 90, .. 330 degrees
    33 .. 41    eight hour pads at 30 and 60 degrees of every quarter, a back alley (41 .. 45.5) joins the two of a quarter
    33 .. 52    islands with a hour block at 0, 90, 180 and 270 degrees, over a short bridge
Both hands turn clockwise. The long one passes over the short one and dips down behind its tip.
"""
import json
import sys
from math import cos, log, pi, radians, sin, tan
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/halloweenPack"), str(ROOT / "tools/carousel")]
import build_arenas as base  # noqa: E402
import build_parts as props  # noqa: E402
from build_arenas import Arena, at  # noqa: E402

ART = ROOT / "Client/art/MovingPackAssets"
base.ART = "/art/MovingPackAssets/clock_"
props.COLORS.update({"sumo_clock_gold": (0.85, 0.52, 0.10), "sumo_clock_black": (0.025, 0.025, 0.03), "sumo_clock_red": (0.80, 0.04, 0.03)})
# color, roughness, metallic
MATERIALS = {"clock_cream": ((0.72, 0.65, 0.48), 0.6, 0.0), "clock_ivory": ((0.90, 0.86, 0.74), 0.6, 0.0), "clock_ink": ((0.03, 0.035, 0.06), 0.5, 0.0),
             "clock_brass": ((0.80, 0.50, 0.14), 0.35, 0.6), "clock_wood": ((0.20, 0.09, 0.04), 0.6, 0.0)}
MARBLE = ("clock_cream", "clock_ivory")
SWEEP = radians(30)  # how far the front faces point outwards
SHORT_TIP, LONG_TIP = 16.0, 32.5
DEEP = 1.2  # m, thickness of the floor
AXLE, AXLE_UP = 2.0, 2.8
WHITE, WARM, AMBER = (0.95, 0.96, 1.0), (1.0, 0.86, 0.66), (1.0, 0.55, 0.18)


# ---------------------------------------------------------------- hands

def hand(model, title, stations, colors):
    """stations: (radius, angle, direction of the front, half its thickness, low, high) from the inner to the outer end"""
    nodes, triangles, faces = {}, [], []
    for i, (r, a, front, half, low, high) in enumerate(stations):
        for c, (side, z) in enumerate(((-1, low), (1, low), (1, high), (-1, high))):
            nodes[f"s{i}_{c}"] = (r * cos(a) + side * half * cos(front), r * sin(a) + side * half * sin(front), z)
    last = len(stations) - 1
    quads = [((i, c), (i + 1, c), (i + 1, (c + 1) % 4), (i, (c + 1) % 4)) for i in range(last) for c in range(4)]
    for q in [*quads, [(0, c) for c in range(4)], [(last, c) for c in range(4)]]:
        near = {i for i, _ in q}
        if len(near) == 1:  # an end
            near |= {1, last - 1} if last == 1 else {1} if near == {0} else {last - 1}
        middle = [sum(nodes[f"s{i}_{c}"][k] for i in near for c in range(4)) / (4 * len(near)) for k in range(3)]
        ids = [f"s{i}_{c}" for i, c in q]
        for tri in (ids[:3], [ids[0], ids[2], ids[3]]):
            a, b, c = (nodes[k] for k in tri)
            u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            if sum(n[k] * (a[k] - middle[k]) for k in range(3)) < 0:  # points inwards
                tri = tri[::-1]
            triangles.append(tri)
            faces.append((colors[q[0][0] % 2], [nodes[k] for k in tri]))
    reach = max(max(abs(x), abs(y)) for x, y, _ in nodes.values()) + 5
    props.write(model, title, nodes, triangles, reach, -8, 16, "metal", 0.3, faces)


def bent(radius, tip):
    """Angle and front direction of a hand that turns clockwise and throws cars outwards"""
    a = -tan(SWEEP) * log(tip / radius)
    return a, a - pi / 2 + SWEEP


def hands():
    low, high = 0.3, 1.3
    hand("sumo_clock_short", "Sumo clock hand, short", [(r, *bent(r, SHORT_TIP), 0.5, low, high) for r in (2.6, 3.6, 5, 6.8, 8.6, 10.4, 12.3, 14.2, SHORT_TIP)],
         ("sumo_clock_red", "sumo_clock_black"))
    root, front = bent(21.5, LONG_TIP)
    side = root - pi / 2
    stations = [(-5, root, side, 0.9, 3.2, 4.0), (0, root, side, 1.4, 3.2, 4.0), (6, root, side, 0.6, 3.2, 4.0), (13, root, side, 0.5, 3.2, 4.0),
                (19.5, root, side, 0.5, 3.2, 4.0), (20.6, root, (side + front) / 2, 0.5, 1.3, 2.9)]
    stations += [(r, *bent(r, LONG_TIP), 0.5, low, high) for r in (21.5, 23.3, 25.1, 27, 28.8, 30.7, LONG_TIP)]
    hand("sumo_clock_long", "Sumo clock hand, long", stations, ("sumo_clock_gold", "sumo_clock_black"))


# ---------------------------------------------------------------- clock face

def off(angle, first, every):
    """degrees to the nearest of first, first + every, .."""
    return abs((angle - first + every / 2) % every - every / 2)


def floor(r, t):
    """Whether there is floor at this distance and angle (degrees)"""
    pad, island = min(off(t, 30, 90), off(t, 60, 90)), off(t, 0, 90)
    return (r < 15 or r < 21 and off(t, 0, 60) < 12 or 21 < r < 33 and not (24.5 < r < 29.5 and off(t, 30, 60) < 8)
            or 33 < r < 41 and pad < 6 or 41 < r < 45.5 and off(t, 45, 90) < 21 or 33 < r < 38 and island < 4 or 38 < r < 52 and island < 8)


def paint(r, t):
    if 31 < r < 33 and off(t, 0, 6) < 1 or 29.5 < r < 33 and off(t, 0, 30) < 2:
        return "clock_ink"  # the minutes and hours
    if 14 < r < 15 or 33 < r < 41 and off(t, 0, 90) > 20:
        return "clock_brass"
    return "clock_ivory" if 21 < r < 33 else "clock_cream" if r < 45.5 and off(t, 0, 90) > 8 or r < 21 else "clock_wood"


def polar(radii, step, solid, low, high, color, side, bottom=True):
    """Closed shape out of the cells between the radii, every step degrees, for which solid(r, t) holds"""
    faces, n = [], 360 // step

    def p(r, k, z):
        a = radians(k % n * step)
        return (r * cos(a), r * sin(a), z)
    rings = list(zip(radii, radii[1:]))
    full = [[solid((r + s) / 2, (k + 0.5) * step) for k in range(n)] for r, s in rings]
    for i, (r, s) in enumerate(rings):
        for k in range(n):
            if not full[i][k]:
                continue
            faces.append((color((r + s) / 2, (k + 0.5) * step), [p(r, k, high), p(s, k, high), p(s, k + 1, high), p(r, k + 1, high)]))
            if bottom:
                faces.append((side, [p(r, k + 1, low), p(s, k + 1, low), p(s, k, low), p(r, k, low)]))
            for open_, a, b in ((i + 1 == len(rings) or not full[i + 1][k], (s, k), (s, k + 1)), (i == 0 or not full[i - 1][k], (r, k + 1), (r, k)),
                                (not full[i][(k + 1) % n], (s, k + 1), (r, k + 1)), (not full[i][k - 1], (r, k), (s, k))):
                if open_:
                    faces.append((side, [p(*a, low), p(*b, low), p(*b, high), p(*a, high)]))
    return faces


def drum(radius, low, high, sides, material):
    ring = [(radius * cos(2 * pi * k / sides), radius * sin(2 * pi * k / sides)) for k in range(sides)]
    walls = [(material, [(*a, low), (*b, low), (*b, high), (*a, high)]) for a, b in zip(ring, ring[1:] + ring[:1])]
    return walls + [(material, [(*q, high) for q in ring]), (material, [(*q, low) for q in reversed(ring)])]


def model(name, visual, collision):
    """Writes a static model like Blender exports them for the other packs: base00 / start01 / the mesh and Colmesh-1"""
    used = sorted({f[0] for f in visual + collision})
    geometry = scene = ""
    for key, faces in ((name, visual), ("Colmesh-1", collision)):
        points, normals, uvs, by_material = {}, {}, {}, {}
        for material, corners in faces:
            a, b, c = corners[:3]
            u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            length = sum(x * x for x in n) ** 0.5
            n = tuple(round(x / length, 5) + 0.0 for x in n)
            drop = max(range(3), key=lambda i: abs(n[i]))
            index = []
            for q in corners:
                q = tuple(round(x, 5) + 0.0 for x in q)
                uv = tuple(round(q[i] / 4, 5) for i in range(3) if i != drop)
                index.append(f"{points.setdefault(q, len(points))} {normals.setdefault(n, len(normals))} {uvs.setdefault(uv, len(uvs))}")
            for k in range(1, len(corners) - 1):
                by_material.setdefault(material, []).extend((index[0], index[k], index[k + 1]))

        def source(part, rows, names):
            params = "".join(f'<param name="{x}" type="float"/>' for x in names)
            return (f'<source id="{key}-{part}"><float_array id="{key}-{part}-a" count="{len(rows) * len(names)}">{" ".join(f"{x:g}" for r in rows for x in r)}</float_array>'
                    f'<technique_common><accessor source="#{key}-{part}-a" count="{len(rows)}" stride="{len(names)}">{params}</accessor></technique_common></source>\n')
        triangles = "".join(
            f'<triangles material="{m}-material" count="{len(v) // 3}"><input semantic="VERTEX" source="#{key}-v" offset="0"/><input semantic="NORMAL" source="#{key}-n" offset="1"/>'
            f'<input semantic="TEXCOORD" source="#{key}-t" offset="2" set="0"/><p>{" ".join(v)}</p></triangles>\n' for m, v in by_material.items())
        geometry += (f'<geometry id="{key}-mesh" name="{key}"><mesh>{source("p", points, "XYZ")}{source("n", normals, "XYZ")}{source("t", uvs, "ST")}'
                     f'<vertices id="{key}-v"><input semantic="POSITION" source="#{key}-p"/></vertices>\n{triangles}</mesh></geometry>\n')
        binds = "".join(f'<instance_material symbol="{m}-material" target="#{m}-material"/>' for m in by_material)
        scene += (f'<node id="{key}" name="{key}" type="NODE"><instance_geometry url="#{key}-mesh" name="{key}"><bind_material><technique_common>{binds}'
                  f'</technique_common></bind_material></instance_geometry></node>\n')
    effects = "".join(f'<effect id="{m}-effect"><profile_COMMON><technique sid="common"><lambert><diffuse><color>{" ".join(map(str, MATERIALS[m][0]))} 1</color></diffuse></lambert></technique></profile_COMMON></effect>\n' for m in used)
    materials = "".join(f'<material id="{m}-material" name="{m}"><instance_effect url="#{m}-effect"/></material>\n' for m in used)
    text = (f'<?xml version="1.0" encoding="utf-8"?>\n<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1"><asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n'
            f'<library_effects>{effects}</library_effects>\n<library_materials>{materials}</library_materials>\n<library_geometries>{geometry}</library_geometries>\n'
            f'<library_visual_scenes><visual_scene id="Scene" name="Scene"><node id="base00" name="base00" type="NODE"><node id="start01" name="start01" type="NODE">\n{scene}</node></node></visual_scene></library_visual_scenes>\n'
            f'<scene><instance_visual_scene url="#Scene"/></scene></COLLADA>\n')
    ART.mkdir(parents=True, exist_ok=True)
    (ART / f"clock_{name}.dae").write_text(text, encoding="utf-8", newline="\n")
    print(f"clock_{name}: {sum(len(f[1]) - 2 for f in visual)} triangles, {sum(len(f[1]) - 2 for f in collision)} collision triangles")


RADII = (9, 14, 15, 21, 24.5, 29.5, 31, 33, 38, 41, 45.5, 52)


def face(step):
    faces = [f for f in polar(RADII, step, floor, -DEEP, 0.0, paint, "clock_brass")
             if not all(abs(x * x + y * y - 81) < 0.01 for x, y, _ in f[1])]  # no wall where the middle joins on
    for k in range(36):  # the middle: ten degrees at the axle, finer further out
        near = [at(10 * k + 10 * j, AXLE) for j in (0, 1)]
        far = [at(10 * k + step * j, 9) for j in range(10 // step + 1)]
        for a, b, c in [(near[0], p, q) for p, q in zip(far, far[1:])] + [(near[0], far[-1], near[1])]:
            faces.append(("clock_cream", [(*a, 0), (*b, 0), (*c, 0)]))
            faces.append(("clock_brass", [(*c, -DEEP), (*b, -DEEP), (*a, -DEEP)]))
    faces += [f for f in drum(AXLE, 0, AXLE_UP, 36, "clock_brass") if f[1][0][2] or len(f[1]) == 4]
    faces += [f for f in drum(AXLE, -16, -DEEP, 36, "clock_brass") if f[1][0][2] == -16]
    # the hour blocks at the back of the islands, far out of reach of the hands
    faces += polar((50.5, 51.8), step, lambda r, t: off(t, 0, 90) < 6, 0.0, 1.0, lambda r, t: "clock_ink", "clock_brass", bottom=False)
    return faces


def models():
    model("face", face(1), face(2))
    gear = polar((2.5, 4.5, 9, 11, 12.5), 5, lambda r, t: r < 4.5 or 9 < r < 11 or r < 9 and off(t, 0, 60) < 10 or r > 11 and off(t, 0, 20) < 5,
                 -1.4, 0.0, lambda r, t: "clock_brass", "clock_wood")
    model("gear", gear, gear)
    materials = json.dumps({name: {
        "name": name, "mapTo": name, "class": "Material", "version": 1.5, "groundType": "ASPHALT", "translucentBlendOp": "None",
        "Stages": [{"baseColorFactor": [*color, 1], "roughnessFactor": rough, "metallicFactor": metal,
                    **({"baseColorMap": "/art/SumoMaterials/hw_marble_b.png"} if name in MARBLE else {})}, {}, {}, {}],
    } for name, (color, rough, metal) in MATERIALS.items()}, indent=1) + "\n"
    for level in sorted((ART.parents[1] / "levels").iterdir()):  # the game only finds materials in a level's own folder
        folder = level / "main/MissionGroup/movingPack"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "main.materials.json").write_text(materials, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- arena

def clockwork():
    a = Arena(35, deep=9)
    a.put("face", 0, 0)
    for x, y, z, scale, turn in ((0, 0, -14, 1.3, 0), (27.7, 0, -14.4, 0.9, 10), (-9, 27, -15, 1.0, 4), (-23, -20, -14.4, 1.15, 7)):
        a.put("gear", x, y, z, turn=turn, scale=scale, solid=False)
    for t in (30, 60, 120, 150, 210, 240, 300, 330):
        a.spawn(*at(t, 38), t + 180)
    for t in (45, 135, 225, 315):
        a.spawn(*at(t, 43.2), t + 90)
        a.light(*at(t, 40), 12, WARM, 10, 40)
        a.goal(*at(t - 45, 44.5))
        a.light(*at(t - 45, 46), 12, WHITE, 10, 38)
    for t in (30, 150, 270):
        a.goal(*at(t, 9))
    for t in (60, 180, 300):
        a.goal(*at(t, 27))
    for t in range(0, 360, 60):
        a.light(*at(t, 24), 13, WHITE, 10, 40)
    a.light(0, 0, 15, WARM, 8, 36)
    for t in (0, 120, 240):
        a.light(*at(t, 18), -8, AMBER, 12, 38)  # on the gears
    return a


def moving_parts():
    middle = [base.CX, base.CY, base.CZ]
    parts = [{"type": "turntable", "model": "sumo_clock_short", "reach": 16, "position": middle, "startAngle": 90, "speedStart": -0.32, "speedEnd": -0.6, "speedUpTime": 240},
             {"type": "turntable", "model": "sumo_clock_long", "reach": 32.5, "position": middle, "startAngle": -30, "speedStart": -0.15, "speedEnd": -0.3, "speedUpTime": 240}]
    lines = ",\n".join("  " + json.dumps(p) for p in parts)
    (base.DATA / "arenas/Clockwork/moving.json").write_text('{ "parts": [\n' + lines + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"Clockwork": clockwork}

if __name__ == "__main__":
    hands()
    models()
    base.main()
    moving_parts()
