"""Lays out the Lunar New Year arenas: writes their obstacles and adds their goals and spawns to arenas.json.

Run from the repo root: python tools/lunarNewYear/build_arenas.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
"""
import json
import sys
from math import atan2, cos, degrees, pi, radians, sin
from pathlib import Path

DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "Server/Sumo/Data"
CX, CY, CZ = -106.7, 230.6, 435.0  # same place in the sky as the Christmas arenas
ART = "/art/LunarNewYearAssets/"
HUMP, SADDLE = 1.2, 6.2  # shape of the dragon's back, see build_models.py


class Arena:
    def __init__(self):
        self.lines = [
            {"name": "outOfBoundTrigger", "class": "BeamNGTrigger", "__parent": "SimGroup_", "position": [CX, CY, 401.7],
             "luaFunction": "onSumoTrigger", "scale": [400, 400, 20], "triggerMode": "Overlaps", "triggerTestType": "Bounding box"},
            {"name": "SimGroup_", "class": "SimGroup", "groupPosition": "0 0 0"},
        ]
        self.goals, self.spawns = [], []

    def put(self, shape, x, y, z=0.0, turn=0.0, scale=(1, 1, 1), solid=True):
        """turn: degrees counter clockwise, seen from above"""
        c, s = cos(radians(turn)), sin(radians(turn))
        self.lines.append({
            "class": "TSStatic", "__parent": "SimGroup_", "position": [round(CX + x, 4), round(CY + y, 4), round(CZ + z, 4)],
            "collisionType": "Collision Mesh" if solid else "None", "decalType": "Collision Mesh" if solid else "None",
            "isRenderEnabled": False,
            "rotationMatrix": [round(v, 9) for v in (c, s, 0, -s, c, 0, 0, 0, 1)],
            "scale": list(scale), "shapeName": f"{ART}{shape}.dae", "useInstanceRenderData": True})

    def goal(self, x, y, z=0.0):
        self.goals.append({"x": CX + x, "y": CY + y, "z": CZ + z + 0.15, "rx": 0, "ry": 0, "rz": 0})

    def spawn(self, x, y, facing, z=0.0):
        """facing: direction the car looks in, degrees counter clockwise from +x"""
        rz = (90 - facing + 180) % 360 - 180
        self.spawns.append({"x": CX + x, "y": CY + y, "z": CZ + z + 0.35, "rx": 0, "ry": 0, "rz": rz})


def lantern_temple():
    """Five big drums and four temple courtyards in a grid, joined by arched bridges"""
    a, d = Arena(), 35.0
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            if (x + y) % 2 == 0:
                a.put("lnyDrum", x * d, y * d, turn=45 * (x + 2 * y))
            else:
                a.put("lnyPlatform", x * d, y * d)
            a.goal(x * d, y * d)
    middle = (8 + d - 13) / 2  # halfway between a courtyard's edge and a drum's edge
    for k in range(4):
        t = radians(90 * k)
        c, s = round(cos(t)), round(sin(t))
        inner = d - middle
        a.put("lnyBridge", c * inner, s * inner, turn=90 * k)
        for side in (-1, 1):
            a.put("lnyBridge", c * d - s * side * middle, s * d + c * side * middle, turn=90 * k + 90)
        # a gate over the inner side of each courtyard, with lanterns and firecrackers hanging from it
        gx, gy = c * (d - 5.6), s * (d - 5.6)
        a.put("lnyGate", gx, gy, turn=90 * k + 90)
        for side in (-1, 1):
            a.put("lnyFirecrackers", gx - s * side * 7.7, gy + c * side * 7.7, 8.7, solid=False)
            a.put("lnyLantern", gx - s * side * 3.4, gy + c * side * 3.4, 5.0 + 2.75, scale=(0.45, 0.45, 0.45), solid=False)
        # gold ingots on the far corner of each outer drum
        u = radians(45 + 90 * k)
        for off in (-28, 28):
            v = u + radians(off)
            ex, ey = d * (1 if cos(u) > 0 else -1), d * (1 if sin(u) > 0 else -1)
            a.put("lnyIngot", ex + cos(v) * 10.2, ey + sin(v) * 10.2, turn=degrees(v) + 90)
        # two cars per outer drum, looking along the bridges; one per courtyard, looking at the middle
        ex, ey = d * (1 if cos(u) > 0 else -1), d * (1 if sin(u) > 0 else -1)
        a.spawn(ex - 6 * ex / d, ey, 180 if ex > 0 else 0)
        a.spawn(ex, ey - 6 * ey / d, 270 if ey > 0 else 90)
        a.spawn(c * (d + 4), s * (d + 4), 90 * k + 180)
    for k in range(16):  # lanterns floating around the arena
        t = 2 * pi * k / 16 + pi / 16
        r = 66 if k % 2 else 60
        size = 2.2 if k % 2 else 1.6
        a.put("lnyLantern", cos(t) * r, sin(t) * r, (13, 6, 18, 9)[k % 4], scale=(size,) * 3, solid=False)
    a.put("lnyLantern", 0, 0, 19, scale=(3.2, 3.2, 3.2), solid=False)
    return a


def dragon_ring():
    """A dragon curled around a drum, chasing its pearl. You drive on its back"""
    a, ring = Arena(), 36.0
    a.put("lnyDragonRoad", 0, 0)  # what you drive on, as one piece (build_dragon_road.py). The rest is only for show
    a.put("lnyDrum", 0, 0, solid=False)
    a.goal(0, 0)
    first = 22.5
    for k in range(7):
        a.put("lnyDragonBody", 0, 0, turn=first + 45 * k, solid=False)
    a.put("lnyDragonHead", 0, 0, turn=first + 45 * 7, solid=False)
    a.put("lnyDragonTail", 0, 0, turn=first, solid=False)
    a.put("lnyPearl", cos(radians(1)) * ring, sin(radians(1)) * ring, 4.6, solid=False)
    length = ring - 4.5 - 13 + 1.2
    for k in (1, 3, 4, 6):  # bridges reach the dragon where its back is low
        t = first + 45 * k
        r = 13 - 0.6 + length / 2
        a.put("lnyBridge", cos(radians(t)) * r, sin(radians(t)) * r, turn=t, scale=(round(length / 15.2, 5), 1, 1), solid=False)
        a.put("lnyDragonApron", 0, 0, turn=t, solid=False)
    for k in range(1, 7):
        t = radians(first + 45 * k)
        a.goal(cos(t) * ring, sin(t) * ring)
    for t in (90, 270):  # on top of a hump
        a.goal(cos(radians(t)) * ring, sin(radians(t)) * ring, HUMP)
    # around the ring, following the dragon; between the bridges and off the steepest bits
    for k in range(10):
        t = 36 + 32 * k
        local = min(1, max(0, ((t - first) % 45 - SADDLE) / (45 - 2 * SADDLE)))
        z = HUMP * (1 - cos(2 * pi * local)) / 2
        a.spawn(cos(radians(t)) * ring, sin(radians(t)) * ring, t + 90, z)
    for t in (0, 180):
        a.spawn(cos(radians(t)) * 7, sin(radians(t)) * 7, t + 180)
    for k in range(14):
        t = 2 * pi * k / 14
        size = 2.4 if k % 2 else 1.7
        a.put("lnyLantern", cos(t) * 58, sin(t) * 58, (12, 5, 17)[k % 3], scale=(size,) * 3, solid=False)
    for k in range(4):
        t = radians(45 + 90 * k)
        a.put("lnyLantern", cos(t) * 9, sin(t) * 9, 15, scale=(1.5, 1.5, 1.5), solid=False)
    return a


def main():
    path = DATA / "arenas.json"
    raw = path.read_text(encoding="utf-8")
    arenas = json.loads(raw)
    for name, arena in (("LanternTemple", lantern_temple()), ("DragonRing", dragon_ring())):
        folder = DATA / "arenas" / name
        folder.mkdir(parents=True, exist_ok=True)
        text = "\n".join(json.dumps(line, separators=(",", ":")) for line in arena.lines) + "\n"
        (folder / "obstacles.prefab.json").write_text(text, encoding="utf-8", newline="\n")
        arenas[name] = {"goals": arena.goals, "spawnLocations": arena.spawns}
        print(f"{name}: {len(arena.lines)} objects, {len(arena.goals)} goals, {len(arena.spawns)} spawns")
    indent = next((len(l) - len(l.lstrip()) for l in raw.splitlines()[1:] if l.strip()), None) if "\n" in raw.strip() else None
    path.write_text(json.dumps(arenas, indent=indent, separators=None if indent else (",", ":")), encoding="utf-8")


main()
