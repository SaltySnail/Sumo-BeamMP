"""Makes the arena Turntables: its spinning discs (Client/vehicles/sumo_disc_*), the models of its fixed platforms
(Client/art/MovingPackAssets/disc_*.dae), its obstacles, moving parts, goals, spawns and safezone time.

Run from the repo root: python tools/moving/turntables.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.

            O               O  outer platform, one disc leads to it
        P   D   P           P  corner platform, between two discs
    O   D   M   D   O       M  middle, between all four
        P   D   P           D  disc, 18 m wide. Left and right turn counterclockwise, top and bottom clockwise
            O               Everything is 19 m apart, all floors are at 0. There is no way around the discs.

The platforms are octagons, their sides next to a disc follow its circle. The slanted sides are open: the discs carry you there.
"""
import json
import sys
from math import asin, cos, hypot, pi, sin
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "halloweenPack"), str(TOOLS / "carousel")]
import build_arenas as base  # noqa: E402
import build_parts as parts  # noqa: E402

base.ART = "/art/MovingPackAssets/"
MODELS = TOOLS.parent / "Client/art/MovingPackAssets"
PITCH = 19.0  # m between the middles of a disc and a platform
RADIUS, GAP = 9.0, 0.3  # of a disc, and the least room between it and a platform
HALF_WAY = 4.5  # half the width of a crossing
DISC_DEEP, DISC_FOOT = 1.5, 7.5  # narrower below, so a falling car can't get stuck
SPEED_START, SPEED_END, SPEED_UP = 0.2, 0.38, 240  # rad/s, rad/s, s: the rim moves 1.8 to 3.4 m/s
DISCS = ((1, 0), (0, 1), (-1, 0), (0, -1))
WHITE, WARM, BLUE = (0.92, 0.95, 1.0), (1.0, 0.86, 0.66), (0.35, 0.6, 1.0)
parts.COLORS.update({"sumo_disc_orange": (0.95, 0.30, 0.02), "sumo_disc_blue": (0.03, 0.25, 0.85), "sumo_disc_white": (0.8, 0.8, 0.8),
                     "sumo_disc_yellow": (0.95, 0.62, 0.02), "sumo_disc_dark": (0.03, 0.03, 0.035)})


def ring(radius, n, z=0.0):
    return [(radius * cos(2 * pi * k / n), radius * sin(2 * pi * k / n), z) for k in range(n)]


def disc(model, title, color, direction):
    """direction: 1 counterclockwise, -1 clockwise. The painted arms bend backwards"""
    nodes = {"m0": (0, 0, 0)}
    for key, points in (("i", ring(3.05, 6)), ("j", ring(6.1, 12)), ("t", ring(RADIUS, 24)), ("b", ring(DISC_FOOT, 12, -DISC_DEEP))):
        nodes.update({f"{key}{k}": p for k, p in enumerate(points)})
    triangles = [["m0", f"i{k}", f"i{(k + 1) % 6}"] for k in range(6)]
    for inner, outer, n in (("i", "j", 6), ("j", "t", 12)):  # the outer ring has twice as many nodes
        for k in range(n):
            a, b = f"{inner}{k}", f"{inner}{(k + 1) % n}"
            p, q, r = (f"{outer}{(2 * k + i) % (2 * n)}" for i in range(3))
            triangles += [[a, p, q], [a, q, b], [b, q, r]]
    skirt = []
    for k in range(12):
        a, b = f"b{k}", f"b{(k + 1) % 12}"
        p, q, r = (f"t{(2 * k + i) % 24}" for i in range(3))
        skirt += [[a, b, q], [a, q, p], [b, r, q]]
    triangles += skirt + [["b0", f"b{k + 1}", f"b{k}"] for k in range(1, 11)]

    faces = [("sumo_disc_yellow", ring(1, 24))]
    paint = [ring(r, 24) for r in (1, 2.6, 4.2, 5.8, 7.2, 8.5, RADIUS)]
    for i in range(6):
        for k in range(24):
            j, u, v = (k + direction * i) // 3 % 2, k, (k + 1) % 24
            faces.append(("sumo_disc_yellow" if i == 5 else (color, "sumo_disc_white")[j], [paint[i][u], paint[i + 1][u], paint[i + 1][v], paint[i][v]]))
    faces += [("sumo_disc_dark", [nodes[k] for k in t]) for t in skirt]
    faces.append(("sumo_disc_dark", ring(DISC_FOOT, 12, -DISC_DEEP)[::-1]))
    parts.write(model, title, nodes, triangles, RADIUS + 4.3, -DISC_DEEP - 5, 9, "asphalt", 0.9, faces)


def outline(sides):
    """Corners of a platform, counterclockwise, and for each whether the edge to the next one is a crossing. sides: directions with a disc"""
    n = 10
    reach = asin(HALF_WAY / (RADIUS + GAP))
    r = (RADIUS + GAP) / cos(reach / n)  # so the straight pieces stay GAP away as well
    reach = asin(HALF_WAY / r)
    points, crossing = [], []
    for side in range(4):
        c, s = DISCS[side]
        angles = [pi + reach - 2 * reach * k / n for k in range(n + 1)] if side in sides else [pi + reach, pi - reach]
        for k, a in enumerate(angles):
            x, y = PITCH + r * cos(a), r * sin(a)
            points.append((x * c - y * s, x * s + y * c))
            crossing.append(side in sides and k < n)
    return points, crossing


def platform(name, sides):
    points, crossing = outline(sides)
    scaled = lambda f, z: [(x * f, y * f, z) for x, y in points]
    inner, middle, rim = scaled(0.95, 0), scaled(0.5, 0), scaled(1, 0)
    band, wall, foot = scaled(1, -0.3), scaled(1, -1.3), scaled(0.45, -5)
    top, side, n = [], [], len(points)
    for k in range(n):
        j = (k + 1) % n
        edge = "sk_cyan" if crossing[k] else "sk_amber"  # blue: a disc comes along here, yellow: nothing does
        top += [("sk_deck", [(0, 0, 0), middle[k], middle[j]]), ("sk_deck", [middle[k], inner[k], inner[j], middle[j]]), (edge, [inner[k], rim[k], rim[j], inner[j]])]
        side += [(edge, [band[k], band[j], rim[j], rim[k]]), ("sk_hull", [wall[k], wall[j], band[j], band[k]]),
                 ("sk_hull", [foot[k], foot[j], wall[j], wall[k]]), ("sk_hull", [(0, 0, -5), foot[j], foot[k]])]
    MODELS.mkdir(parents=True, exist_ok=True)
    (MODELS / f"{name}.dae").write_text(static_dae(name, top + side), encoding="utf-8", newline="\n")


def static_dae(name, faces):
    """A model for a TSStatic, with the same mesh as its collision. faces: (material of the Sky pack, corners counterclockwise from outside)"""
    points, normals, uvs, by_material = [], [], [], {}
    for material, corners in faces:
        a, b, c = corners[:3]
        u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        length = hypot(*n)
        start = len(points)
        points += corners
        uvs += [(x / 6, y / 6) if abs(n[2]) > 0.7 * length else ((x + y) / 6, z / 6) for x, y, z in corners]
        normals.append([x / length for x in n])
        for k in range(1, len(corners) - 1):
            by_material.setdefault(material, []).extend(f"{start + i} {len(normals) - 1} {start + i}" for i in (0, k, k + 1))

    def geometry(key):
        def source(part, rows, names):
            flat = " ".join(f"{x:.4f}" for row in rows for x in row)
            params = "".join(f'<param name="{p}" type="float"/>' for p in names)
            return (f'<source id="{key}-{part}"><float_array id="{key}-{part}-a" count="{len(rows) * len(names)}">{flat}</float_array><technique_common>'
                    f'<accessor source="#{key}-{part}-a" count="{len(rows)}" stride="{len(names)}">{params}</accessor></technique_common></source>\n')
        triangles = "\n".join(
            f'<triangles material="{m}" count="{len(v) // 3}"><input semantic="VERTEX" source="#{key}-v" offset="0"/><input semantic="NORMAL" source="#{key}-n" offset="1"/>'
            f'<input semantic="TEXCOORD" source="#{key}-t" offset="2" set="0"/><p>{" ".join(v)}</p></triangles>' for m, v in by_material.items())
        return (f'<geometry id="{key}-mesh" name="{key}"><mesh>\n{source("p", points, "XYZ")}{source("n", normals, "XYZ")}{source("t", uvs, "ST")}'
                f'<vertices id="{key}-v"><input semantic="POSITION" source="#{key}-p"/></vertices>\n{triangles}\n</mesh></geometry>\n')
    binds = "".join(f'<instance_material symbol="{m}" target="#{m}"/>' for m in by_material)
    node = lambda key: (f'<node id="{key}" name="{key}" type="NODE"><instance_geometry url="#{key}-mesh"><bind_material><technique_common>{binds}'
                        f'</technique_common></bind_material></instance_geometry></node>\n')
    effects = "".join(f'<effect id="{m}-e"><profile_COMMON><technique sid="common"><lambert><diffuse><color>0.8 0.8 0.8 1</color></diffuse></lambert></technique></profile_COMMON></effect>' for m in by_material)
    materials = "".join(f'<material id="{m}" name="{m}"><instance_effect url="#{m}-e"/></material>' for m in by_material)
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1"><asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n'
            f'<library_effects>{effects}</library_effects>\n<library_materials>{materials}</library_materials>\n'
            f'<library_geometries>\n{geometry(name)}{geometry("Colmesh-1")}</library_geometries>\n'
            f'<library_visual_scenes><visual_scene id="Scene" name="Scene"><node id="base00" name="base00" type="NODE"><node id="start01" name="start01" type="NODE">\n'
            f'{node(name)}{node("Colmesh-1")}</node></node></visual_scene></library_visual_scenes><scene><instance_visual_scene url="#Scene"/></scene></COLLADA>\n')


def turntables():
    a = base.Arena(30)
    a.put("disc_tile_middle", 0, 0)
    a.goal(0, 0)
    a.light(0, 0, 13, WHITE, 10, 40)
    for k, (c, s) in enumerate(DISCS):
        turned = lambda x, y: (x * c - y * s, x * s + y * c)
        a.put("disc_tile_corner", *turned(PITCH, PITCH), turn=90 * k)
        a.put("disc_tile_outer", *turned(2 * PITCH, 0), turn=90 * k)
        a.goal(*turned(PITCH, PITCH))
        a.goal(*turned(2 * PITCH, 0))
        for x, y in ((PITCH + 6, PITCH - 1), (PITCH - 1, PITCH + 6)):
            a.spawn(*turned(x, y), 90 * k + 225)
        for y in (-3.5, 3.5):
            a.spawn(*turned(2 * PITCH + 4, y), 90 * k + 180)
        a.light(*turned(PITCH, PITCH), 13, WARM, 10, 40)
        a.light(*turned(2 * PITCH + 2, 0), 13, WARM, 10, 40)
        a.light(*turned(PITCH, 0), 13, WHITE, 9, 38)
        a.light(*turned(PITCH, 0), -13, BLUE, 12, 40)
    return a


def moving_parts():
    lines = []
    for k, (x, y) in enumerate(DISCS):
        way = -1 if k % 2 else 1
        lines.append("  " + json.dumps({
            "type": "turntable", "model": "sumo_disc_cw" if k % 2 else "sumo_disc_ccw", "reach": 9,
            "position": [round(base.CX + PITCH * x, 4), round(base.CY + PITCH * y, 4), base.CZ],
            "startAngle": 0, "speedStart": way * SPEED_START, "speedEnd": way * SPEED_END, "speedUpTime": SPEED_UP}))
    (base.DATA / "arenas/Turntables/moving.json").write_text('{ "parts": [\n' + ",\n".join(lines) + "\n] }\n", encoding="utf-8", newline="\n")


base.ARENAS = {"Turntables": turntables}

if __name__ == "__main__":
    disc("sumo_disc_ccw", "Sumo arena disc, counterclockwise", "sumo_disc_orange", 1)
    disc("sumo_disc_cw", "Sumo arena disc, clockwise", "sumo_disc_blue", -1)
    platform("disc_tile_middle", (0, 1, 2, 3))
    platform("disc_tile_corner", (2, 3))
    platform("disc_tile_outer", (2,))
    base.main()
    moving_parts()
