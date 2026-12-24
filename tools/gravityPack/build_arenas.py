"""Lays out the gravity pack arenas: writes their obstacles and adds their goals, spawns and safezone time to arenas.json.

Run from the repo root: python tools/gravityPack/build_arenas.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
Everything has to fit in the hall of the Sumo dojo, check_and_render.py knows its size.
"""
import json
import sys
from math import atan2, cos, degrees, hypot, pi, radians, sin
from pathlib import Path

DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "Server/Sumo/Data"
CX, CY = -106.7, 230.6  # same place in the sky as the Christmas arenas
ART = "/art/GravityPackAssets/ga"
# The dojo is dark inside, so every arena brings its own light
WHITE, WARM, COLD = (1.0, 0.95, 0.88), (1.0, 0.80, 0.56), (0.76, 0.87, 1.0)
PINK, CYAN, VIOLET, LAVA = (1.0, 0.35, 0.72), (0.35, 0.88, 1.0), (0.50, 0.25, 1.0), (1.0, 0.36, 0.08)


class Arena:
    def __init__(self, safezone_time, floor=435.0, deep=16.0):
        """floor: height of z = 0, deep: how far below that a car is out"""
        self.time, self.floor = safezone_time, floor
        self.lines = []
        self.trigger("outOfBoundTrigger", (0, 0, -deep - 10), (400, 400, 20), "onSumoTrigger")
        self.lines.append({"name": "SimGroup_", "class": "SimGroup", "groupPosition": "0 0 0"})
        self.goals, self.spawns = [], []

    def world(self, x, y, z):
        return [round(CX + x, 4), round(CY + y, 4), round(self.floor + z, 4)]

    def trigger(self, name, center, size, function):
        self.lines.append({
            "name": name, "class": "BeamNGTrigger", "__parent": "SimGroup_", "position": self.world(*center), "luaFunction": function,
            "scale": list(size), "triggerMode": "Overlaps", "triggerTestType": "Bounding box"})

    def gravity(self, name, center, size, strength, push=None, guide=None):
        """guide: the middles of the two edges of a gap, cars are helped across to the other one"""
        call = f"onSumoGravityTrigger(data, {strength}{f', {push}' if push else ''}"
        if guide:
            (ax, ay, z), (bx, by, _) = (self.world(*edge, 0) for edge in guide)
            call += f", {{{ax}, {ay}, {bx}, {by}, {z}}}"
        call += ")"
        self.trigger(name, center, size, f"local function zoneGravity(data)\n\t{call}\nend\n\nzoneGravity")

    def put(self, shape, x, y, z=0.0, turn=0.0, scale=1.0, solid=True, flip=False, tilt=0.0):
        """turn: degrees counter clockwise, seen from above. flip: upside down, for ceilings. tilt: stand it up, for props"""
        c, s = cos(radians(turn)), sin(radians(turn))
        k, t = cos(radians(tilt)), sin(radians(tilt))
        axes = (c, s, 0, s, -c, 0, 0, 0, -1) if flip else (c, s, 0, -s * k, c * k, t, s * t, -c * t, k)
        self.lines.append({
            "class": "TSStatic", "__parent": "SimGroup_", "position": self.world(x, y, z),
            "collisionType": "Collision Mesh" if solid else "None", "decalType": "Collision Mesh" if solid else "None",
            "isRenderEnabled": False, "rotationMatrix": [round(v, 9) for v in axes],
            "scale": [scale] * 3, "shapeName": f"{ART}{shape}.dae", "useInstanceRenderData": True})

    def light(self, x, y, z, color=WHITE, brightness=10.0, radius=40):
        """No shadows: dozens of lights with shadows would cost too many frames"""
        self.lines.append({"class": "PointLight", "__parent": "SimGroup_", "position": self.world(x, y, z), "brightness": brightness,
                           "castShadows": False, "color": [*color, 1], "radius": radius})

    def goal(self, x, y, z=0.0, ceiling=False):
        """The safezone is a dome around this point, so it works on a ceiling as well"""
        x, y, z = self.world(x, y, z + (-0.15 if ceiling else 0.15))
        self.goals.append({"x": x, "y": y, "z": z, "rx": 0, "ry": 0, "rz": 0})

    def spawn(self, x, y, facing, z=0.0):
        """facing: direction the car looks in, degrees counter clockwise from +x"""
        x, y, z = self.world(x, y, z + 0.35)
        self.spawns.append({"x": x, "y": y, "z": z, "rx": 0, "ry": 0, "rz": round((90 - facing + 180) % 360 - 180, 4)})


def at(angle, radius, across=0.0):
    """Point at an angle and distance from the middle, moved sideways by across"""
    c, s = cos(radians(angle)), sin(radians(angle))
    return c * radius - s * across, s * radius + c * across


def moon_base():
    """Low gravity everywhere. A landing site and six plateaus: drive around over the causeways, or jump"""
    a, d = Arena(45), 57.2
    a.gravity("gravityTrigger", (0, 0, 20), (260, 260, 90), -3.5)
    a.put("MoonHub", 0, 0)
    a.put("Lander", 0, 0, turn=20)
    a.put("Flag", *at(100, 7), turn=100, solid=False)
    a.put("Earth", -70, 78, 38, turn=200, solid=False)
    for k in range(6):
        t = 60 * k
        a.put("MoonPlateau" + "AB"[k % 2], *at(t, d), turn=t)
        a.put("Causeway29", *at(t + 30, d * cos(radians(30))), turn=t + 120)
        a.light(*at(t, d), 15, COLD if k % 2 else WHITE, 18, 45)
        a.light(*at(t + 30, 49), 12, WHITE, 8, 34)
        a.light(*at(t + 30, 17), 14, WHITE, 8, 38)
        if k % 2:
            a.put("Causeway17", *at(t, 26 + (d - 41) / 2), turn=t)
            a.put("Habitat", *at(t, d + 8), turn=t + 180)
            a.put("SolarArray", *at(t, d + 7, 7.5), turn=t)
            a.goal(*at(t, d - 3))
            for s in (-1, 1):
                a.spawn(*at(t, d - 3.5, s * 5), t + 180)
        else:
            a.put("MoonRamp", *at(t, 15, 4), turn=t)
            a.put("MoonRamp", *at(t, d - 4, -4), turn=t + 180)
            a.put("Rover", *at(t, d + 10, -3), turn=t + 70)
            a.goal(*at(t, d + 3))
            for s in (-1, 1):
                a.spawn(*at(t, d + 4, s * 5), t + 180)
    a.goal(*at(60, 13))
    a.goal(*at(240, 13))
    a.light(-52, 58, 44, COLD, 16, 45)  # on the side of Earth that you see
    for k in range(14):  # rocks drifting around the base
        a.put("Boulder", *at(360 * k / 14 + 9, 88 + 9 * (k % 3)), (-6, 9, 22, 3, 15)[k % 5], turn=70 * k, scale=(1.6, 0.8, 1.2)[k % 3], solid=False)
    return a


def asteroid_belt():
    """Eight asteroids around a wrecked station. There is no gravity in between: drive off towards the next one and
    you float across. The zones are wider and deeper than the asteroids, so they also catch cars that go a bit wrong"""
    a, d, half = Arena(75), 75.0, 15.0
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            if x == y == 0:
                a.put("Station", 0, 0)
                a.goal(9.5, 0)
                a.goal(-9.5, 0)
                continue
            k = 3 * x + y
            a.put("Asteroid" + "AB"[k % 2], x * d, y * d, turn=90 * (k % 4))
            a.light(x * d, y * d, 15, (WARM, COLD)[k % 2], 22, 48)
            a.light(x * d, y * d, -19, VIOLET, 8, 30)
            a.goal(x * d, y * d)
            inward = degrees(atan2(-y, -x)) if x == 0 or y == 0 else (0 if x < 0 else 180)
            c, s = cos(radians(inward)), sin(radians(inward))
            for side in (-1, 1):
                a.spawn(x * d - c * 5 - s * side * 6, y * d - s * 5 + c * side * 6, inward)
    gap = d - 2 * half
    for i, across in enumerate((-1, 0, 1)):
        for j, along in enumerate((-0.5, 0.5)):  # exactly from edge to edge: gravity lets go when the nose sticks out
            near, far, side = along * d - gap / 2, along * d + gap / 2, across * d
            a.gravity(f"gravityTriggerX{i}{j}", (along * d, side, 5), (gap, 2 * half + 12, 38), 0, 6, ((near, side), (far, side)))
            a.gravity(f"gravityTriggerY{i}{j}", (side, along * d, 5), (2 * half + 12, gap, 38), 0, 6, ((side, near), (side, far)))
    for k in range(4):
        a.light(*at(90 * k + 45, 9), 10, COLD, 7, 34)
    a.light(0, 0, 27, WHITE, 12, 42)
    a.light(0, 0, -16, CYAN, 6, 30)
    a.put("StationRing", 0, 0, 21, turn=15, solid=False)
    for k in range(22):
        t, r = 137.5 * k, 26 + 3.2 * k
        x, y = at(t, r)
        lane = min(abs(abs(x) - d), abs(x)) < 24 and min(abs(abs(y) - d), abs(y)) < 60 or min(abs(abs(y) - d), abs(y)) < 24
        a.put("Boulder", x, y, (30 if lane else -5) + (k * 7) % 11, turn=50 * k, scale=0.7 + (k * 3 % 5) * 0.35, solid=False)
    return a


CITY, CITY_GAP = 55.0, 24.0


def mirror_city():
    """Two neon cities facing each other. Halfway up the curved walls gravity turns around"""
    a = Arena(60)
    a.trigger("outOfBoundTrigger1", (0, 0, CITY_GAP + 26), (400, 400, 20), "onSumoTrigger")
    a.trigger("gravityTrigger", (0, 0, CITY_GAP / 2 + 14), (170, 170, 28), "onReverseGravityTrigger")
    a.put("City", 0, 0)
    a.put("City", 0, 0, CITY_GAP, flip=True)
    a.put("Portal", 0, 0, CITY_GAP / 2, solid=False)
    for k in range(4):
        t = 90 * k
        a.put("CityLoop", *at(t, CITY), turn=t)
        # halfway up, so they light the floor and the ceiling alike
        a.light(*at(t, 43), 12, CYAN, 9, 36)
        a.light(*at(t + 45, 60), 12, PINK, 11, 38)
        for s in (-1, 1):
            a.light(*at(t, 43, s * 22), 12, WHITE, 7, 32)
        a.light(*at(t, 20), 12, PINK if k % 2 else CYAN, 9, 34)
        a.goal(*at(t, 42))
        a.goal(*at(t + 45, 43 * 2 ** 0.5), CITY_GAP, ceiling=True)
        for z, flip in ((-9, False), (CITY_GAP + 9, True)):
            a.put("Billboard", *at(t + 45, 88), z, turn=t + 45, solid=False)
        for s in (-1, 1):
            a.spawn(*at(t, 43, s * 17), t + 90 * s + 180)
            a.spawn(*at(t, 22, s * 4.5), t)
    a.light(0, 0, CITY_GAP / 2, WHITE, 6, 28)
    a.goal(0, 0)
    a.goal(0, 0, CITY_GAP, ceiling=True)
    return a


CAP, CAP_GAP = 32.0, 18.0


def hourglass():
    """Small and quick: the two caps of an hourglass, joined by four curved walls. Gravity turns around in the middle"""
    a = Arena(30)
    a.trigger("outOfBoundTrigger1", (0, 0, CAP_GAP + 27), (400, 400, 20), "onSumoTrigger")
    a.trigger("gravityTrigger", (0, 0, CAP_GAP / 2 + 14), (130, 130, 28), "onReverseGravityTrigger")
    a.put("HourCap", 0, 0)
    a.put("HourCap", 0, 0, CAP_GAP, flip=True)
    a.put("HourGlass", 0, 0)
    for k in range(4):
        t = 90 * k
        a.put("HourLoop", *at(t, CAP - 0.6), turn=t)
        a.put("HourPillar", *at(t + 45, 28.5))
        a.light(*at(t + 45, 21), CAP_GAP / 2, WARM, 7, 32)
        a.light(*at(t, 27), CAP_GAP / 2, WARM, 6, 30)
        a.light(*at(t + 45, 50), CAP_GAP / 2, WARM, 14, 45)  # the outside and the clockwork
        a.goal(*at(t + 22.5, 20))
        a.goal(*at(t + 67.5, 20), CAP_GAP, ceiling=True)
        for off in (20, 45, 70):
            a.spawn(*at(t + off, 20 if off == 45 else 25), t + off + 90)
    for k in range(6):  # the clockwork behind it
        t = 60 * k + 30
        a.put("Gear", *at(t, 66 + 8 * (k % 2)), 4 + 9 * (k % 3), turn=t + 90, tilt=90, scale=(1.5, 1.0, 1.25)[k % 3], solid=False)
    return a


SUMMIT = 34.0


def volcano_climb():
    """Two roads wind up to the crater. Anyone pushed into the lava is out"""
    a = Arena(90, floor=415.0, deep=16.0)
    a.put("Volcano", 0, 0)
    a.put("Volcano", 0, 0, turn=180)
    a.put("LavaPool", 0, 0)
    a.put("Eruption", 0, 0, SUMMIT - 3, solid=False)
    a.trigger("outOfBoundTriggerLava", (0, 0, SUMMIT - 3.8), (14, 14, 2.4), "onSumoTrigger")
    for half in (0, 180):
        for t in (0.3, 0.8):  # on the lower and the upper turn of each road
            a.goal(*at(half + 180 * t, 74 - 20 * t), SUMMIT / 2 * t)
            a.goal(*at(half + 180 * (1.1 - t), 54 - 20 * (1.1 - t)), SUMMIT / 2 * (2.1 - t))
        a.goal(*at(half + 45, 21), SUMMIT)
        a.goal(*at(half + 40, 88))
        a.goal(*at(half + 130, 88))
    for k in range(12):
        a.spawn(*at(30 * k, 88), 30 * k + 90)
        a.light(*at(30 * k + 15, 88), 14, WARM, 16, 46)
    for half in (0, 180):
        for k in range(12):  # along the roads
            t = (k + 0.5) / 6
            a.light(*at(half + 180 * t, 76 - 20 * t), SUMMIT / 2 * t + 11, WARM, 10, 38)
    for k in range(4):
        a.light(*at(90 * k + 45, 22), SUMMIT + 11, WARM, 9, 34)
    a.light(0, 0, SUMMIT + 3, LAVA, 7, 26)
    a.light(0, 0, SUMMIT + 26, LAVA, 14, 40)
    for k in range(9):
        a.put("Columns", *at(40 * k + 15, 95), turn=77 * k)
    return a


def pirate_cove():
    """Skull island, three islands and a fort, and four galleons, joined by long rope bridges"""
    a, d, isle, ship = Arena(75, deep=9.5), 84.0, 14.0, 22.0
    a.put("Sea", 0, 0, -5, solid=False)
    a.put("SkullIsle", 0, 0)
    a.put("SkullRock", 0, 0, turn=-90)
    a.put("Chest", *at(90, 8), turn=0)
    a.goal(*at(0, 13))
    a.goal(*at(180, 13))
    for t in (20, 160, 200, 340, 70, 110, 250, 290):
        a.put("Palm", *at(t, 17.5), turn=t + 15)
    for k in range(4):
        t = 90 * k
        a.put("Galleon", *at(t, d), turn=t + 90)
        for s in (-1, 1):
            a.light(*at(t, d, s * 12), 14, WARM, 9, 36)
            a.light(*at(t + 45 * s, d - 6, -s * 24), 13, WARM, 7, 32)
        a.light(*at(t + 45, d), 14, WARM, 11, 38)
        a.light(*at(t + 45, 45), 14, COLD, 9, 38)
        a.light(*at(t + 45, 16), 15, WARM, 8, 36)
        a.goal(*at(t, d))
        for s in (-1, 1):
            a.spawn(*at(t, d + s * 3.2, s * 15), t - 90 * s)
        u = t + 45
        fort = k == 0
        ix, iy = at(u, d)
        a.put("FortIsle" if fort else "Isle", ix, iy, turn=u)
        a.goal(*at(u, d + 1))
        a.spawn(*at(u, d - 5, 5), u + 180)
        a.spawn(*at(u, d - 5, -5), u + 180)
        a.put("RopeBridge51", *at(u, 20 + (d - isle - 20) / 2), turn=u)
        if fort:
            for off in (0, 50, -50, 140, -140):
                x, y = at(u + off, 11.0)
                a.put("FortTower", ix + x, iy + y, turn=u + off)
        else:
            for off in (0, 45, -45, 135, -135):
                x, y = at(u + off, 11.5)
                a.put("Palm", ix + x, iy + y, turn=u + off + 20, scale=(1.0, 0.85, 1.1)[off % 3])
            x, y = at(u + 22, 11)
            a.put("Chest", ix + x, iy + y, turn=u - 68)
        for near, end in ((t, 1), (t + 90, -1)):  # from the ends of the two ships next to this island
            ex, ey = at(near, d, end * (ship - 2.2))
            away = hypot(ex - ix, ey - iy)
            f = (isle - 0.8 + 33.6 / 2) / away  # middle of the bridge, seen from the island
            a.put("RopeBridge33", ix + (ex - ix) * f, iy + (ey - iy) * f, turn=degrees(atan2(ey - iy, ex - ix)))
    return a


ARENAS = {"MoonBase": moon_base, "AsteroidBelt": asteroid_belt, "MirrorCity": mirror_city, "Hourglass": hourglass,
          "VolcanoClimb": volcano_climb, "PirateCove": pirate_cove}


def main():
    path = DATA / "arenas.json"
    raw = path.read_text(encoding="utf-8")
    arenas = json.loads(raw)
    for name, build in ARENAS.items():
        arena = build()
        folder = DATA / "arenas" / name
        folder.mkdir(parents=True, exist_ok=True)
        text = "\n".join(json.dumps(line, separators=(",", ":")) for line in arena.lines) + "\n"
        (folder / "obstacles.prefab.json").write_text(text, encoding="utf-8", newline="\n")
        arenas[name] = {"goals": arena.goals, "spawnLocations": arena.spawns, "safezoneTime": arena.time}
        print(f"{name}: {len(arena.lines)} objects ({sum(l['class'] == 'PointLight' for l in arena.lines)} lights), {len(arena.goals)} goals, {len(arena.spawns)} spawns, {arena.time} s")
    indent = next((len(l) - len(l.lstrip()) for l in raw.splitlines()[1:] if l.strip()), None) if "\n" in raw.strip() else None
    path.write_text(json.dumps(arenas, indent=indent, separators=None if indent else (",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
