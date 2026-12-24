"""Works out which lights belong to a model, from the glowing parts in its .dae file. Used by build_arenas.py.

A real light for every bulb would be far too many (the rink has 150), so each group of bulbs gets a few
lights, spread out over the bulbs and evenly divided over their colors.

Brightness 1 is about 5000 candela in the game, so what reaches the ground is 5000 * brightness / distance^2 lux.
"""
import xml.etree.ElementTree as ET
from functools import lru_cache
from math import dist, hypot
from pathlib import Path

ART = Path(__file__).resolve().parents[2] / "Client/art/ChristmasPackAssets"
NS = {"c": "http://www.collada.org/2005/11/COLLADASchema"}
COLORS = {"xp_glow_warm": (1.0, 0.62, 0.27), "xp_glow_red": (1.0, 0.10, 0.06), "xp_glow_green": (0.12, 1.0, 0.20),
          "xp_glow_blue": (0.14, 0.32, 1.0), "xp_crystal": (0.25, 0.70, 1.0)}


def outward(meters, lift=0.0):
    """Moves a light away from the middle of the model, so it shines on the wall it hangs on"""
    def move(x, y, z):
        r = hypot(x, y) or 1
        return x + x / r * meters, y + y / r * meters, z + lift
    return move


def forward(meters):
    return lambda x, y, z: (x + meters, y, z)


# model: groups of (smallest and largest size of the glowing part, number of lights, how to move them, radius, brightness, flare size)
GROUPS = {
    "BigTree": [((0, 1), 12, outward(0.7), 9, 1.5, 0.5), ((3, 4), 1, outward(0), 20, 5, 1.5)],
    "Cabin": [((1, 2), 2, forward(0.8), 9, 1.5, 0), ((0, 0.5), 4, forward(0.6), 7, 0.8, 0.4)],
    "Crystals": [((5, 6), 1, outward(0), 9, 1.5, 0)],
    "GingerbreadHouse": [((2, 3), 8, outward(0.9), 10, 1.5, 0),
                         ((0, 1), 6, lambda x, y, z: (x, y * 0.8, z), 7, 0.6, 0.4)],  # the tunnel
    "GlobeFloor": [((1, 2), 12, outward(1.5), 10, 2, 0.8)],
    "Igloo": [((2, 3), 1, forward(-1.0), 7, 1, 0), ((0, 0.5), 4, forward(0.6), 6, 0.6, 0.4)],
    "LampPost": [((0, 1), 1, outward(0), 14, 2.5, 1)],
    "Locomotive": [((2, 4), 4, outward(0.8), 9, 1.2, 0), ((1, 2), 1, forward(1.5), 16, 4, 2)],
    "RinkLights": [((0, 1), 28, outward(0), 16, 7, 0.7)],
    "SpiralTree": [((0, 1), 32, outward(-1.4, 4.6), 11, 2.5, 0)],  # these bulbs hang below the road, so their light is moved above it
}


@lru_cache(None)
def glowing_parts(shape):
    """[(material, middle, size)] of the separate glowing pieces of a model. Nodes in these files have no transform"""
    root = ET.parse(ART / f"xp{shape}.dae").getroot()
    found = []
    for geometry in root.iterfind(".//c:geometry", NS):
        if geometry.get("name").startswith("Colmesh"):
            continue
        numbers = geometry.find(".//c:source[@id='%s-positions']/c:float_array" % geometry.get("id"), NS).text.split()
        points = [tuple(round(float(v), 3) for v in numbers[i:i + 3]) for i in range(0, len(numbers), 3)]
        for triangles in geometry.iterfind(".//c:triangles", NS):
            material = triangles.get("material").removesuffix("-material")
            if material not in COLORS:
                continue
            stride = 1 + max(int(i.get("offset")) for i in triangles.iterfind("c:input", NS))
            corners = [points[int(v)] for v in triangles.find("c:p", NS).text.split()[::stride]]
            parent = {p: p for p in corners}

            def top(p):
                while parent[p] != p:
                    parent[p] = parent[parent[p]]
                    p = parent[p]
                return p

            for i in range(0, len(corners), 3):
                for p in corners[i + 1:i + 3]:
                    parent[top(p)] = top(corners[i])
            pieces = {}
            for p in parent:
                pieces.setdefault(top(p), []).append(p)
            for piece in pieces.values():
                low, high = [min(a) for a in zip(*piece)], [max(a) for a in zip(*piece)]
                found.append((material, tuple((a + b) / 2 for a, b in zip(low, high)), max(b - a for a, b in zip(low, high))))
    return sorted(found)


@lru_cache(None)
def lights_of(shape):
    """[(x, y, z, color, radius, brightness, flare)] in the model's own space"""
    lights = []
    for (small, large), count, move, radius, brightness, flare in GROUPS.get(shape, ()):
        parts = [p for p in glowing_parts(shape) if small <= p[2] <= large]
        if len(parts) < count:
            raise ValueError(f"{shape} has {len(parts)} glowing parts of {small}-{large} m, expected at least {count}")
        colors = [m for m in COLORS if any(p[0] == m for p in parts)]
        chosen = []
        while len(chosen) < count:  # every next light is the bulb furthest from the others, in the next color
            color = colors[len(chosen) % len(colors)]
            left = [p for p in parts if p not in chosen and p[0] == color] or [p for p in parts if p not in chosen]
            chosen.append(max(left, key=lambda p: min((dist(p[1], c[1]) for c in chosen), default=0)))
        lights += [(*move(*middle), COLORS[material], radius, brightness, flare) for material, middle, _ in chosen]
    return lights
