"""Makes the roof props of the Haunted Pack and Space Pack cars, and their materials.

Run from the repo root: python tools/makeCarProps.py
Models are in meters, x = left, y = back (the car drives towards -y), z = up, with the roof at z = 0.
"""
import json
import math
from pathlib import Path

OUT = Path("Client/vehicles/common/themepacks")
SMOOTH = math.cos(math.radians(40))  # faces that meet at a sharper angle than this get a hard edge

# name: (color, roughness, metallic, glow, opacity)
MATERIALS = {
    "tp_wood": ((0.09, 0.035, 0.015), 0.35, 0, None, 1),
    "tp_gold": ((0.85, 0.55, 0.12), 0.25, 1, None, 1),
    "tp_wax": ((0.85, 0.78, 0.6), 0.5, 0, None, 1),
    "tp_flame": ((1, 0.5, 0.1), 0.8, 0, (1.6, 0.75, 0.15), 1),
    "tp_sheet": ((0.9, 0.93, 0.95), 0.8, 0, (0.10, 0.14, 0.12), 1),
    "tp_black": ((0.01, 0.01, 0.012), 0.4, 0, None, 1),
    "tp_navy": ((0.015, 0.025, 0.09), 0.5, 0, None, 1),
    "tp_pumpkin": ((0.85, 0.22, 0.02), 0.45, 0, None, 1),
    "tp_stem": ((0.07, 0.16, 0.03), 0.8, 0, None, 1),
    "tp_horn": ((0.16, 0.01, 0.01), 0.3, 0, None, 1),
    "tp_wing": ((0.05, 0.01, 0.02), 0.5, 0, None, 1),
    "tp_stone": ((0.27, 0.28, 0.29), 0.9, 0, None, 1),
    "tp_dirt": ((0.07, 0.04, 0.02), 1, 0, None, 1),
    "tp_moss": ((0.06, 0.16, 0.03), 1, 0, None, 1),
    "tp_iron": ((0.12, 0.12, 0.13), 0.45, 1, None, 1),
    "tp_hull": ((0.88, 0.9, 0.92), 0.3, 0, None, 1),
    "tp_silver": ((0.62, 0.65, 0.7), 0.2, 1, None, 1),
    "tp_red": ((0.7, 0.03, 0.02), 0.3, 0, None, 1),
    "tp_alien": ((0.2, 0.6, 0.1), 0.45, 0, (0.03, 0.1, 0.02), 1),
    "tp_solar": ((0.01, 0.03, 0.2), 0.12, 0.6, None, 1),
    "tp_glass": ((0.45, 0.9, 1), 0.05, 0, None, 0.25),
    "tp_glow_green": ((0.2, 1, 0.2), 0.8, 0, (0.15, 1.5, 0.15), 1),
    "tp_glow_cyan": ((0.2, 0.9, 1), 0.8, 0, (0.1, 1.2, 1.6), 1),
    "tp_glow_red": ((1, 0.1, 0.1), 0.8, 0, (1.6, 0.08, 0.05), 1),
    "tp_glow_blue": ((0.1, 0.2, 1), 0.8, 0, (0.05, 0.25, 1.6), 1),
}


def sub(a, b): return tuple(p - q for p, q in zip(a, b))
def dot(a, b): return sum(p * q for p, q in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    length = math.sqrt(dot(a, a))
    return tuple(p / length for p in a) if length > 1e-9 else (0.0, 0.0, 1.0)


class Shape:
    """Points and outward facing polygons."""

    def __init__(self, points, faces):
        self.points, self.faces = points, faces

    def map(self, change):
        return Shape([change(*p) for p in self.points], self.faces)

    def move(self, x=0, y=0, z=0):
        return self.map(lambda a, b, c: (a + x, b + y, c + z))

    def scale(self, x, y, z):
        return self.map(lambda a, b, c: (a * x, b * y, c * z))

    def turn(self, axis, degrees):
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        return self.map({
            "x": lambda x, y, z: (x, y * c - z * s, y * s + z * c),
            "y": lambda x, y, z: (x * c + z * s, y, z * c - x * s),
            "z": lambda x, y, z: (x * c - y * s, x * s + y * c, z),
        }[axis])

    def mirror(self):
        return Shape([(-x, y, z) for x, y, z in self.points], [f[::-1] for f in self.faces])


def box(sx, sy, sz):
    """A box standing on z = 0."""
    return prism([(-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)], sz)


def prism(outline, height):
    """An outline (counterclockwise in x, y) pulled up from z = 0. Concave outlines are cut into triangles."""
    n = len(outline)
    points = [(x, y, 0.0) for x, y in outline] + [(x, y, height) for x, y in outline]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    for a, b, c in triangulate(outline):
        faces += [(n + a, n + b, n + c), (c, b, a)]
    return Shape(points, faces)


def upright(outline, thickness):
    """An outline drawn in x, z (counterclockwise seen from the front of the car), centered on y = 0."""
    return prism(outline, thickness).turn("x", 90).move(y=thickness / 2)


def triangulate(outline):
    left, result = list(range(len(outline))), []

    def area(a, b, c):
        (ax, ay), (bx, by), (cx, cy) = outline[a], outline[b], outline[c]
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)

    assert sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(outline, outline[1:] + outline[:1])) > 0, "outline is clockwise"
    while len(left) > 3:
        for i, b in enumerate(left):
            a, c = left[i - 1], left[(i + 1) % len(left)]
            if area(a, b, c) > 1e-12 and not any(
                    area(a, b, p) >= 0 and area(b, c, p) >= 0 and area(c, a, p) >= 0 for p in left if p not in (a, b, c)):
                result.append((a, b, c))
                left.pop(i)
                break
        else:
            raise ValueError("outline crosses itself")
    return result + [tuple(left)]


def lathe(profile, segments=24, ripple=None):
    """Spins (radius, z) points, listed from bottom to top, around the z axis. ripple(angle, z) scales the radius."""
    points, faces, rings = [], [], []
    for radius, z in profile:
        if radius < 1e-6:
            rings.append([len(points)] * segments)
            points.append((0.0, 0.0, z))
        else:
            rings.append(list(range(len(points), len(points) + segments)))
            for i in range(segments):
                angle = 2 * math.pi * i / segments
                r = radius * (ripple(angle, z) if ripple else 1)
                points.append((r * math.cos(angle), r * math.sin(angle), z))
    for low, high in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            face = tuple(dict.fromkeys((low[i], low[j], high[j], high[i])))
            if len(face) > 2:
                faces.append(face)
    if profile[0][0] > 1e-6:
        faces.append(tuple(reversed(rings[0])))
    if profile[-1][0] > 1e-6:
        faces.append(tuple(rings[-1]))
    return Shape(points, faces)


def ball(radius, segments=20):
    steps = segments // 2
    return lathe([(radius * math.sin(math.pi * i / steps), -radius * math.cos(math.pi * i / steps)) for i in range(steps + 1)], segments)


def tube(path, radii, segments=12):
    """A tube along a path of points. A radius of 0 at an end makes a tip."""
    points, faces, rings = [], [], []
    side = None
    for i, (center, radius) in enumerate(zip(path, radii)):
        along = unit(sub(path[min(i + 1, len(path) - 1)], path[max(i - 1, 0)]))
        side = side or ((1, 0, 0) if abs(along[0]) < 0.9 else (0, 1, 0))
        side = unit(sub(side, tuple(dot(side, along) * a for a in along)))
        up = cross(along, side)
        ring = []
        for k in range(segments):
            c, s = math.cos(2 * math.pi * k / segments), math.sin(2 * math.pi * k / segments)
            ring.append(len(points))
            points.append(tuple(center[a] + max(radius, 1e-4) * (side[a] * c + up[a] * s) for a in range(3)))
        rings.append(ring)
    for low, high in zip(rings, rings[1:]):
        for k in range(segments):
            j = (k + 1) % segments
            faces.append((low[k], low[j], high[j], high[k]))
    return Shape(points, faces + [tuple(reversed(rings[0])), tuple(rings[-1])])


def write_dae(name, pieces):
    """pieces: list of (material, Shape). Writes one mesh with a triangle list per material."""
    positions, normals, groups = [], [], {}
    for material, shape in pieces:
        face_normals = []
        around = {}
        for index, face in enumerate(shape.faces):
            total = (0.0, 0.0, 0.0)
            for a, b in zip(face, face[1:] + face[:1]):  # Newell's method, also right for polygons with many corners
                total = tuple(t + c for t, c in zip(total, cross(shape.points[a], shape.points[b])))
            face_normals.append((total, unit(total)))
            for corner in face:
                around.setdefault(corner, []).append(index)
        start = len(positions)
        positions += shape.points
        triangles = groups.setdefault(material, [])
        for index, face in enumerate(shape.faces):
            corners = []
            for corner in face:
                blend = (0.0, 0.0, 0.0)
                for other in around[corner]:
                    if dot(face_normals[index][1], face_normals[other][1]) >= SMOOTH:
                        blend = tuple(b + n for b, n in zip(blend, face_normals[other][0]))
                corners.append((start + corner, len(normals)))
                normals.append(unit(blend))
            for i in range(1, len(corners) - 1):
                triangles += [corners[0], corners[i], corners[i + 1]]

    def source(part, rows, axes):
        numbers = " ".join(f"{v:.5g}" for row in rows for v in row)
        params = "".join(f'<param name="{a}" type="float"/>' for a in axes)
        return (f'<source id="{name}-{part}"><float_array id="{name}-{part}-array" count="{len(rows) * len(axes)}">{numbers}</float_array>'
                f'<technique_common><accessor source="#{name}-{part}-array" count="{len(rows)}" stride="{len(axes)}">{params}</accessor>'
                f'</technique_common></source>\n')

    used = list(groups)
    effects = "".join(
        f'<effect id="{m}-effect"><profile_COMMON><technique sid="common"><lambert><diffuse><color>'
        f'{" ".join(str(c) for c in MATERIALS[m][0])} 1</color></diffuse></lambert></technique></profile_COMMON></effect>\n' for m in used)
    materials = "".join(f'<material id="{m}-material" name="{m}"><instance_effect url="#{m}-effect"/></material>\n' for m in used)
    lists = "".join(
        f'<triangles material="{m}-material" count="{len(corners) // 3}">'
        f'<input semantic="VERTEX" source="#{name}-vertices" offset="0"/><input semantic="NORMAL" source="#{name}-normals" offset="1"/>'
        f'<input semantic="TEXCOORD" source="#{name}-map" offset="2" set="0"/>'
        f'<p>{" ".join(f"{p} {n} 0" for p, n in corners)}</p></triangles>\n' for m, corners in groups.items())
    binds = "".join(f'<instance_material symbol="{m}-material" target="#{m}-material"/>' for m in used)
    text = (
        '<?xml version="1.0" encoding="utf-8"?>\n<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">\n'
        '<asset><created>2026-12-24T00:00:00</created><modified>2026-12-24T00:00:00</modified><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n'
        f'<library_effects>\n{effects}</library_effects>\n<library_materials>\n{materials}</library_materials>\n'
        f'<library_geometries><geometry id="{name}-mesh" name="{name}"><mesh>\n'
        f'{source("positions", positions, "XYZ")}{source("normals", normals, "XYZ")}{source("map", [(0.5, 0.5)], "ST")}'
        f'<vertices id="{name}-vertices"><input semantic="POSITION" source="#{name}-positions"/></vertices>\n{lists}'
        '</mesh></geometry></library_geometries>\n<library_visual_scenes><visual_scene id="Scene" name="Scene">\n'
        f'<node id="{name}" name="{name}" type="NODE"><matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>'
        f'<instance_geometry url="#{name}-mesh" name="{name}"><bind_material><technique_common>{binds}</technique_common></bind_material></instance_geometry></node>\n'
        '</visual_scene></library_visual_scenes>\n<scene><instance_visual_scene url="#Scene"/></scene>\n</COLLADA>\n')
    (OUT / f"{name}.dae").write_text(text, encoding="utf-8", newline="\n")
    print(f"{name}: {sum(len(c) for c in groups.values()) // 3} triangles, {len(used)} materials")


def write_materials():
    result = {}
    for name, (color, roughness, metallic, glow, opacity) in MATERIALS.items():
        stage = {"baseColorFactor": [*color, 1], "roughnessFactor": roughness, "metallicFactor": metallic, "useAnisotropic": True}
        if glow:
            stage["emissiveFactor"] = list(glow)
        if opacity < 1:
            stage["opacityFactor"] = opacity
        material = {"name": name, "mapTo": name, "class": "Material", "Stages": [stage, {}, {}, {}], "translucentBlendOp": "None",
                    "dynamicCubemap": True, "activeLayers": 1, "materialTag0": "beamng", "materialTag1": "vehicle", "version": 1.5}
        if opacity < 1:
            material.update(translucent=True, translucentBlendOp="LerpAlpha", translucentZWrite=False, doubleSided=True, castShadows=False)
        result[name] = material
    (OUT / "main.materials.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


def both(material, shape):
    return [(material, shape), (material, shape.mirror())]


def candle(x, y, z, height):
    return [("tp_wax", lathe([(0.028, 0), (0.028, height)], 12).move(x, y, z)),
            ("tp_flame", lathe([(0, 0), (0.018, 0.02), (0.012, 0.05), (0, 0.09)], 10).move(x, y, z + height + 0.005))]


def pumpkin(radius, x, y, z, face=True):
    ribs = lambda angle, _: 1 - 0.09 * abs(math.sin(angle * 5))
    steps = 14
    body = [(radius * math.sin(math.pi * i / steps) ** 0.8, radius * 0.78 * (1 - math.cos(math.pi * i / steps))) for i in range(steps + 1)]
    top = body[-1][1]
    pieces = [("tp_pumpkin", lathe(body, 60, ribs)),
              ("tp_stem", tube([(0, 0, top - 0.06 * radius), (0, 0, top + 0.18 * radius), (0.12 * radius, 0, top + 0.36 * radius)],
                               [0.14 * radius, 0.09 * radius, 0.08 * radius], 8))]
    if face:
        r = radius
        front = 0.62 * r  # the face goes from inside the pumpkin to just out of its skin
        features = [[(-0.14, 0.02), (0.16, 0.02), (0.0, 0.26)], [(-0.07, -0.16), (0.07, -0.16), (0, -0.03)]]
        mouth = [(-0.46, -0.24), (-0.26, -0.44), (-0.14, -0.38), (-0.05, -0.49), (0.05, -0.49), (0.14, -0.38), (0.26, -0.44), (0.46, -0.24),
                 (0.24, -0.29), (0.16, -0.24), (0.08, -0.32), (-0.08, -0.32), (-0.16, -0.24), (-0.24, -0.29)]
        for outline, dx, out in ((features[0], -0.34, 1.0), (features[0], 0.34, 1.0), (features[1], 0, 1.04), (mouth, 0, 1.0)):
            carved = upright([((u + dx) * r, (v + 0.78) * r) for u, v in outline], 0.4 * r)
            # bend the face around the pumpkin
            pieces.append(("tp_flame", carved.map(lambda px, py, pz, out=out: (
                px, py - front * out - 0.2 * r + 0.55 * px * px / r, pz))))
    return [(m, s.move(x, y, z)) for m, s in pieces]


def coffin():
    def outline(grow):
        half = [(0.17, -0.80), (0.33, -0.42), (0.18, 0.78)]
        half = [(x + grow, y + math.copysign(grow, y) if abs(y) > 0.5 else y) for x, y in half]
        return half + [(-x, y) for x, y in reversed(half)]
    pieces = [("tp_wood", prism(outline(0), 0.27)), ("tp_gold", prism(outline(0.012), 0.025).move(z=0.262)),
              ("tp_wood", prism(outline(0.03), 0.045).move(z=0.287)), ("tp_wood", prism(outline(-0.04), 0.03).move(z=0.332)),
              ("tp_gold", box(0.05, 0.62, 0.02).move(y=-0.25, z=0.36)), ("tp_gold", box(0.26, 0.05, 0.02).move(y=-0.38, z=0.3605))]
    for y, x in ((-0.2, 0.31), (0.3, 0.25)):
        pieces += both("tp_gold", tube([(x - 0.02, y - 0.1, 0.17), (x + 0.045, y - 0.09, 0.15), (x + 0.045, y + 0.09, 0.15), (x - 0.04, y + 0.1, 0.17)], [0.014] * 4, 8))
    for x, y, height in ((0.41, -0.4, 0.22), (0.36, 0.42, 0.17)):
        for side in (1, -1):
            pieces += [("tp_gold", lathe([(0.055, 0), (0.05, 0.015), (0.015, 0.03), (0.04, 0.05)], 12).move(side * x, y))]
            pieces += candle(side * x, y, 0.05, height)
    return [(m, s.scale(1, 0.85, 1)) for m, s in pieces]


def ghost():
    def hem(angle, z):
        return 1 + 0.13 * max(0, 1 - z / 0.55) * math.sin(angle * 7)
    sheet = lathe([(0.36, 0), (0.33, 0.12), (0.27, 0.3), (0.235, 0.45), (0.22, 0.58), (0.2, 0.68), (0.15, 0.76), (0.08, 0.805), (0, 0.82)], 56, hem)
    pieces = [("tp_sheet", sheet)]
    pieces += both("tp_sheet", tube([(0.15, 0, 0.46), (0.32, -0.06, 0.47), (0.43, -0.14, 0.55), (0.46, -0.17, 0.62)], [0.1, 0.075, 0.05, 0.02], 14))
    pieces += both("tp_black", ball(0.045, 14).scale(0.8, 0.5, 1.25).move(0.075, -0.2, 0.62))
    pieces += [("tp_black", ball(0.045, 14).scale(0.9, 0.5, 1.5).move(0, -0.215, 0.48))]
    cap = [("tp_navy", lathe([(0.165, 0), (0.165, 0.06), (0.225, 0.12), (0.2, 0.15), (0, 0.165)], 28)),
           ("tp_black", lathe([(0.17, 0.005), (0.17, 0.04)], 28)),
           ("tp_black", prism([(0.16 * math.cos(a), 0.16 * math.sin(a) * 1.7) for a in [math.pi + math.pi * i / 12 for i in range(13)]], 0.015).move(z=-0.005)),
           ("tp_gold", ball(0.032, 12).scale(1, 0.4, 1.2).move(0, -0.195, 0.085))]
    pieces += [(m, s.turn("x", 6).move(0, -0.01, 0.725)) for m, s in cap]
    for side, glow in ((1, "tp_glow_blue"), (-1, "tp_glow_red")):
        pieces += [("tp_black", box(0.2, 0.2, 0.03).move(side * 0.52)), (glow, lathe([(0.08, 0), (0.075, 0.09), (0.045, 0.125), (0, 0.135)], 20).move(side * 0.52, 0, 0.03))]
    return pieces


def demon():
    pieces = pumpkin(0.3, 0, -0.05, -0.02)
    path, radii = [], []
    for i in range(13):
        t = i / 12
        path.append((0.3 + 0.26 * math.sin(t * 2.3), -0.02 - 0.28 * t * t, 0.62 * t ** 0.9))
        radii.append(0.095 * (1 - t) ** 0.75 * (1.07 if i % 2 else 0.97))
    pieces += both("tp_horn", tube(path, radii, 16))
    pieces += both("tp_gold", lathe([(0.105, 0), (0.115, 0.02), (0.105, 0.045)], 20).move(0.3, -0.02, -0.005))
    wing = [(0.05, 0.05), (0.2, 0.16), (0.28, 0.1), (0.4, 0.22), (0.5, 0.17), (0.66, 0.36), (0.74, 0.62), (0.45, 0.56), (0.3, 0.6), (0.14, 0.34)]
    pieces += both("tp_wing", upright(wing, 0.02).turn("z", 22).move(0.02, 0.38, -0.02))
    for tip in ((0.28, 0.1), (0.5, 0.17), (0.66, 0.36)):
        bone = tube([(0.3, 0, 0.59), (tip[0], 0, tip[1])], [0.022, 0.012], 8)
        pieces += both("tp_horn", bone.turn("z", 22).move(0.02, 0.38, -0.02))
    return pieces


def graveyard():
    def stone(width, height, x, y, lean, turn):
        w = width / 2
        arc = [(w * math.cos(a), height - w + w * math.sin(a)) for a in [math.pi * i / 12 for i in range(13)]]
        shape = upright([(-w, 0), (w, 0)] + arc, 0.09)
        plate = upright([(-w * 0.55, height * 0.45), (w * 0.55, height * 0.45), (w * 0.55, height * 0.53), (-w * 0.55, height * 0.53)], 0.105)
        line = upright([(-w * 0.35, height * 0.32), (w * 0.35, height * 0.32), (w * 0.35, height * 0.38), (-w * 0.35, height * 0.38)], 0.105)
        base = box(width * 1.25, 0.17, 0.06)
        return [(m, s.turn("x", lean).turn("z", turn).move(x, y, 0.05)) for m, s in
                (("tp_stone", shape), ("tp_black", plate), ("tp_black", line), ("tp_stone", base))]
    ripple = lambda angle, _: 1 + 0.05 * math.sin(angle * 5) + 0.03 * math.sin(angle * 11)
    pieces = [("tp_dirt", lathe([(0.5, -0.03), (0.48, 0.05), (0.36, 0.09), (0, 0.1)], 40, ripple).scale(1.15, 1.45, 1)),
              ("tp_moss", lathe([(0.52, -0.03), (0.5, 0.025), (0.42, 0.05)], 40, ripple).scale(1.15, 1.45, 1))]
    pieces += stone(0.38, 0.58, 0.0, 0.1, 4, 0) + stone(0.27, 0.4, 0.36, -0.18, -7, -9) + stone(0.27, 0.36, -0.36, 0.28, 8, 12)
    grave_cross = [("tp_stone", box(0.075, 0.07, 0.46)), ("tp_stone", box(0.27, 0.068, 0.075).move(z=0.27))]
    pieces += [(m, s.turn("y", 9).move(0.33, 0.42, 0.04)) for m, s in grave_cross]
    spade = [("tp_wood", tube([(0, 0, 0.1), (0, 0, 0.62)], [0.016, 0.016], 8)), ("tp_wood", tube([(-0.065, 0, 0.62), (0.065, 0, 0.62)], [0.017, 0.017], 8)),
             ("tp_iron", upright([(-0.02, -0.08), (0.02, -0.08), (0.075, 0), (0.075, 0.14), (-0.075, 0.14), (-0.075, 0)], 0.012))]
    pieces += [(m, s.turn("y", -14).move(-0.17, -0.2, 0.06)) for m, s in spade]
    pieces += pumpkin(0.13, -0.33, -0.36, 0.05)
    lantern = [("tp_iron", lathe([(0.06, 0), (0.06, 0.02)], 12)), ("tp_glow_green", lathe([(0.042, 0.02), (0.048, 0.07), (0.042, 0.12)], 12)),
               ("tp_iron", lathe([(0.062, 0.12), (0.03, 0.165), (0, 0.175)], 12)),
               ("tp_iron", tube([(-0.05, 0, 0.13), (-0.04, 0, 0.21), (0.04, 0, 0.21), (0.05, 0, 0.13)], [0.006] * 4, 6))]
    pieces += [(m, s.move(0.12, -0.45, 0.07)) for m, s in lantern]
    return pieces


def forward(shape):
    """Lays a shape that was made standing up on its back, with its top towards the front of the car."""
    return shape.turn("x", 90)


def rocket():
    height = 0.24
    body = [("tp_hull", lathe([(0.12, -0.6), (0.16, -0.35), (0.17, 0), (0.155, 0.3)], 32)),
            ("tp_red", lathe([(0.157, 0.3), (0.125, 0.48), (0.075, 0.64), (0.02, 0.75), (0, 0.76)], 32)),
            ("tp_red", lathe([(0.171, -0.3), (0.177, -0.2)], 32)), ("tp_silver", lathe([(0.075, -0.6), (0.11, -0.75), (0.1, -0.75), (0.07, -0.66)], 24)),
            ("tp_glow_cyan", lathe([(0, -0.71), (0.097, -0.735), (0, -0.70)], 24))]
    pieces = [(m, forward(s).move(z=height)) for m, s in body]
    fin = prism([(0.1, 0.25), (0.42, 0.66), (0.42, 0.8), (0.1, 0.62)], 0.025).move(z=-0.0125)
    for angle in (18, 162, 90):
        pieces.append(("tp_red", fin.turn("y", -angle).move(z=height)))
    for y in (-0.22, 0.05):
        pieces += both("tp_silver", lathe([(0.062, 0), (0.062, 0.02), (0.045, 0.028)], 20).turn("y", 72).move(0.155, y, height + 0.05))
        pieces += both("tp_glow_cyan", lathe([(0.044, 0.015), (0.03, 0.032), (0, 0.036)], 20).turn("y", 72).move(0.155, y, height + 0.05))
    for y in (-0.28, 0.3):
        pieces.append(("tp_silver", upright([(-0.3, -0.03), (0.3, -0.03), (0.15, 0.17), (-0.15, 0.17)], 0.06).move(y=y)))
    return pieces


def ufo():
    lift = 0.24
    hull = lathe([(0.12, -0.12), (0.3, -0.08), (0.6, 0.0), (0.64, 0.025), (0.6, 0.05), (0.38, 0.11), (0.27, 0.13)], 48)
    pieces = [("tp_silver", hull.move(z=lift)), ("tp_glow_green", lathe([(0, -0.16), (0.11, -0.15), (0.13, -0.115)], 32).move(z=lift)),
              ("tp_iron", lathe([(0.285, 0.12), (0.285, 0.15), (0.265, 0.155)], 40).move(z=lift)),
              ("tp_glass", lathe([(0.265, 0.15), (0.26, 0.24), (0.22, 0.33), (0.15, 0.39), (0.07, 0.42), (0, 0.425)], 32).move(z=lift))]
    colors = ("tp_glow_cyan", "tp_glow_green")
    for i in range(12):
        angle = 2 * math.pi * i / 12
        pieces.append((colors[i % 2], ball(0.034, 12).move(0.5 * math.cos(angle), 0.5 * math.sin(angle), lift + 0.083)))
    alien = [("tp_alien", lathe([(0.09, 0.12), (0.075, 0.18), (0.03, 0.22)], 16)), ("tp_alien", ball(0.085, 20).scale(1, 0.85, 1.1).move(z=0.285))]
    alien += both("tp_black", ball(0.03, 12).scale(0.8, 0.5, 1.3).turn("y", 24).move(0.038, -0.063, 0.29))
    pieces += [(m, s.move(z=lift)) for m, s in alien]
    for angle in (90, 210, 330):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        pieces.append(("tp_iron", tube([(0.26 * c, 0.26 * s, lift - 0.06), (0.36 * c, 0.36 * s, -0.04)], [0.022, 0.022], 10)))
    return pieces


def shuttle():
    height = 0.2
    body = lathe([(0.13, -0.62), (0.15, -0.5), (0.15, 0.32), (0.13, 0.5), (0.085, 0.64), (0.03, 0.72), (0, 0.73)], 32)
    pieces = [("tp_hull", forward(body).move(z=height))]
    wing = [(0.08, -0.35), (0.16, -0.12), (0.27, 0.18), (0.6, 0.46), (0.6, 0.58), (0.08, 0.6)]
    pieces += both("tp_hull", prism(wing, 0.03).move(z=height - 0.09)) + both("tp_black", prism(wing, 0.02).scale(1.02, 1.01, 1).move(z=height - 0.111))
    pieces += both("tp_red", prism([(0.36, 0.42), (0.6, 0.52), (0.6, 0.55), (0.36, 0.45)], 0.005).move(z=height - 0.061))
    fin = [(0.28, 0.1), (0.6, 0.1), (0.72, 0.46), (0.58, 0.46)]  # y, z
    pieces.append(("tp_hull", prism(fin, 0.03).map(lambda a, b, c: (c - 0.015, a, b)).move(z=height)))
    pieces.append(("tp_black", prism([(0.60, 0.1), (0.63, 0.1), (0.75, 0.46), (0.72, 0.46)], 0.032).map(lambda a, b, c: (c - 0.016, a, b)).move(z=height)))
    pieces.append(("tp_black", ball(0.1, 20).scale(0.95, 1, 0.55).move(0, -0.5, height + 0.075)))
    pieces += both("tp_hull", forward(lathe([(0.05, -0.64), (0.06, -0.55), (0.055, -0.36), (0, -0.28)], 16)).move(0.095, 0, height + 0.1))
    for x, z in ((0, 0.06), (0.065, -0.04), (-0.065, -0.04)):
        pieces.append(("tp_silver", forward(lathe([(0.03, -0.61), (0.055, -0.7), (0.048, -0.7), (0.028, -0.64)], 16)).move(x, 0, height + z)))
        pieces.append(("tp_glow_cyan", forward(lathe([(0, -0.685), (0.046, -0.69), (0, -0.67)], 16)).move(x, 0, height + z)))
    for y in (-0.25, 0.3):
        pieces.append(("tp_iron", box(0.14, 0.07, 0.14).move(y=y, z=-0.03)))
    return pieces


def rover():
    pieces = [("tp_gold", box(0.5, 0.72, 0.17).move(y=0.05, z=0.12)), ("tp_hull", box(0.54, 0.76, 0.03).move(y=0.05, z=0.29))]
    for y in (-0.27, 0.05, 0.37):
        wheel = lathe([(0.05, -0.045), (0.1, -0.045), (0.105, 0), (0.1, 0.045), (0.05, 0.045)], 20).turn("y", 90).move(0.34, y, 0.08)
        pieces += both("tp_iron", wheel) + both("tp_silver", lathe([(0.045, 0), (0.04, 0.056)], 14).turn("y", 90).move(0.34, y, 0.08))
        pieces += both("tp_silver", tube([(0.24, y, 0.18), (0.33, y, 0.08)], [0.015, 0.015], 8))
    # camera mast
    pieces += [("tp_silver", tube([(0.14, -0.22, 0.3), (0.14, -0.22, 0.6)], [0.02, 0.016], 10)), ("tp_hull", box(0.2, 0.1, 0.1).move(0.14, -0.23, 0.59))]
    for x in (0.09, 0.19):
        pieces += [("tp_black", forward(lathe([(0.034, 0), (0.034, 0.03)], 16)).move(x, -0.275, 0.64)), ("tp_glow_cyan", forward(lathe([(0.022, 0), (0.02, 0.034), (0, 0.036)], 14)).move(x, -0.275, 0.64))]
    # dish, tilted up and to the front
    dish = lathe([(0.03, -0.01), (0.12, 0.02), (0.2, 0.085), (0.205, 0.09), (0.195, 0.09), (0.115, 0.035), (0, 0.01)], 32)
    horn = tube([(0, 0, 0.01), (0, 0, 0.15)], [0.01, 0.008], 8)
    pieces += [("tp_silver", tube([(-0.12, -0.12, 0.3), (-0.12, -0.12, 0.48)], [0.02, 0.018], 10))]
    pieces += [(m, s.turn("x", 40).move(-0.12, -0.13, 0.48)) for m, s in (("tp_hull", dish), ("tp_silver", horn), ("tp_red", ball(0.022, 10).move(z=0.155)))]
    # solar panels
    for tilt, y in ((-14, 0.2),):
        panel = [("tp_silver", box(0.44, 0.44, 0.015)), ("tp_solar", box(0.41, 0.41, 0.006).move(z=0.0145))]
        panel += [("tp_silver", box(0.41, 0.006, 0.004).move(y=o, z=0.0195)) for o in (-0.1, 0, 0.1)] + [("tp_silver", box(0.006, 0.41, 0.004).move(z=0.0196))]
        for side in (1, -1):
            pieces += [(m, s.move(side * 0.24).turn("y", side * tilt).move(0, y, 0.42)) for m, s in panel]
    pieces += [("tp_silver", tube([(0, 0.2, 0.3), (0, 0.2, 0.43)], [0.025, 0.02], 10)), ("tp_silver", tube([(-0.2, 0.4, 0.3), (-0.2, 0.42, 0.75)], [0.008, 0.005], 8)),
               ("tp_glow_red", ball(0.022, 12).move(-0.2, 0.42, 0.76))]
    return pieces


PROPS = {"tp_coffin": coffin, "tp_ghost": ghost, "tp_demon": demon, "tp_graveyard": graveyard,
         "tp_rocket": rocket, "tp_ufo": ufo, "tp_shuttle": shuttle, "tp_rover": rover}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for prop_name, make in PROPS.items():
        write_dae(prop_name, make())
    write_materials()
