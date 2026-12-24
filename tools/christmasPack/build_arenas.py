"""Lays out the Christmas pack arenas: writes their obstacles and adds their goals and spawns to arenas.json.

Run from the repo root: python tools/christmasPack/build_arenas.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
"""
import json
import sys
from math import cos, hypot, pi, radians, sin
from pathlib import Path

from lights import lights_of

DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "Server/Sumo/Data"
CX, CY, CZ = -106.7, 230.6, 435.0  # same place in the sky as the first Christmas arena
ART = "/art/ChristmasPackAssets/"
GUMDROPS = ("Red", "Green", "Yellow", "Purple")
WARM, COLD = (1.0, 0.84, 0.64), (0.70, 0.85, 1.0)  # colors of the lights that light up the arena itself
BAUBLES = ("Bauble", "BaubleGreen", "BaubleBlue")
SAFEZONE_TIMES = {"SpiralTree": 60}  # seconds per safezone, other arenas use the default. The whole climb is about 440 m


class Arena:
    def __init__(self):
        self.lines = [
            {"name": "outOfBoundTrigger", "class": "BeamNGTrigger", "__parent": "SimGroup_", "position": [CX, CY, 401.7],
             "luaFunction": "onSumoTrigger", "scale": [400, 400, 20], "triggerMode": "Overlaps", "triggerTestType": "Bounding box"},
            {"name": "SimGroup_", "class": "SimGroup", "groupPosition": "0 0 0"},
        ]
        self.goals, self.spawns, self.lights = [], [], []

    def put(self, shape, x, y, z=0.0, turn=0.0, scale=1.0, solid=True):
        """turn: degrees counter clockwise, seen from above"""
        c, s = cos(radians(turn)), sin(radians(turn))
        self.lines.append({
            "class": "TSStatic", "__parent": "SimGroup_", "position": [round(CX + x, 4), round(CY + y, 4), round(CZ + z, 4)],
            "collisionType": "Collision Mesh" if solid else "None", "decalType": "Collision Mesh" if solid else "None",
            "isRenderEnabled": False,
            "rotationMatrix": [round(v, 9) for v in (c, s, 0, -s, c, 0, 0, 0, 1)],
            "scale": [scale] * 3, "shapeName": f"{ART}xp{shape}.dae", "useInstanceRenderData": True})
        for lx, ly, lz, color, radius, brightness, flare in lights_of(shape):
            self.light(x + (c * lx - s * ly) * scale, y + (s * lx + c * ly) * scale, z + lz * scale, color, radius, brightness, flare)

    def light(self, x, y, z, color=WARM, radius=32, brightness=6, flare=0):
        """No shadows: dozens of lights with shadows would cost too many frames"""
        light = {"class": "PointLight", "__parent": "SimGroup_", "position": [round(CX + x, 4), round(CY + y, 4), round(CZ + z, 4)],
                 "brightness": brightness, "castShadows": False, "color": [*color, 1], "radius": radius}
        if flare:  # the visible glow around a bulb
            light |= {"flareType": "BNG_LightFlare_1", "flareScale": flare}
        self.lights.append(light)

    def goal(self, x, y, z=0.0):
        self.goals.append({"x": round(CX + x, 4), "y": round(CY + y, 4), "z": round(CZ + z + 0.15, 4), "rx": 0, "ry": 0, "rz": 0})

    def spawn(self, x, y, facing, z=0.0):
        """facing: direction the car looks in, degrees counter clockwise from +x"""
        rz = (90 - facing + 180) % 360 - 180
        self.spawns.append({"x": round(CX + x, 4), "y": round(CY + y, 4), "z": round(CZ + z + 0.35, 4), "rx": 0, "ry": 0, "rz": round(rz, 4)})


def at(angle, radius, across=0.0):
    """Point at an angle and distance from the middle, moved sideways by across"""
    c, s = cos(radians(angle)), sin(radians(angle))
    return c * radius - s * across, s * radius + c * across


def gingerbread_village():
    """A big cookie with a house you can drive through, ringed by cookies and peppermints"""
    a, d = Arena(), 46.0
    a.put("CookieBig", 0, 0)
    a.put("GingerbreadHouse", 0, 0)
    for t in (90, 270):
        a.put("GingerbreadMan", *at(t, 13), turn=t)
    for k in range(6):
        t = 60 * k
        minty = k % 2
        a.put("Peppermint" if minty else "Cookie", *at(t, d), turn=t)
        a.put("WaferBridgeShort", *at(t, 28), turn=t)
        a.put("WaferBridgeLong", *at(t + 30, d * cos(radians(30))), turn=t + 120)
        if minty:
            a.put("CaneArch", *at(t, 19.5), turn=t)
            for s in (-1, 1):
                a.put("Lollipop", *at(t, d + 8.8, s * 4.5), turn=t + 90)
        else:
            a.put("GingerbreadMan", *at(t, d + 9.6), turn=t + 180, scale=0.8)
            for s in (-1, 1):
                a.put("Gumdrop" + GUMDROPS[(k + (s > 0)) % 4], *at(t, d + 7.2, s * 7.0), scale=0.8)
        a.put("Gumdrop" + GUMDROPS[k % 4], *at(t + 30, 19))
        a.goal(*at(t, d))
        for s in (-1, 1):
            a.spawn(*at(t, d + 1, s * 4.5), t + 180)
    for t in (0, 180):
        a.goal(*at(t, 15))
    for k in range(12):  # sweets floating around the village
        x, y = at(30 * k + 15, 74 if k % 2 else 82)
        z = (10, -4, 18, 4)[k % 4]
        if k % 3 == 2:
            a.put(BAUBLES[k // 3 % 3], x, y, z, scale=1.5, solid=False)
        elif k % 3:
            a.put("Lollipop", x, y, z - 6, turn=30 * k + 105, scale=1.6, solid=False)
        else:
            a.put("Gumdrop" + GUMDROPS[k % 4], x, y, z, scale=2.4, solid=False)
    for k in range(6):
        a.light(*at(60 * k, d), 11)
        a.light(*at(60 * k + 30, 20), 11)
        a.light(*at(60 * k + 30, 42), 9, radius=24, brightness=3)
    return a


def globe_height(x, y):
    """The same hills as in build_models.py"""
    h = 0.0
    for k in range(4):
        d = hypot(x - at(45 + 90 * k, 29)[0], y - at(45 + 90 * k, 29)[1]) / 9
        if d < 1:
            h += 1.5 * (1 + cos(pi * d)) / 2
    return h


def snow_globe():
    """Inside a snow globe: a frozen lake around the tree, and gaps between the pillars to be pushed out of"""
    a = Arena()
    for shape in ("GlobeFloor", "GlobeGlass"):
        a.put(shape, 0, 0)
    a.put("Snowflakes", 0, 0, solid=False)
    a.put("BigTree", 0, 0)
    for t in (0, 180):
        a.put("Cabin", *at(t, 32), turn=t + 180)
    for t in (90, 270):
        a.put("Snowman", *at(t, 32), turn=t + 180)
    for k in range(4):
        a.put("LampPost", *at(22.5 + 90 * k, 22), turn=202.5 + 90 * k)
        a.put("SnowyFir", *at(22.5 + 90 * k, 35.5), turn=40 * k)
        a.put("SnowyFir", *at(67.5 + 90 * k, 35.5), turn=70 * k, scale=0.8)
        a.goal(*at(90 * k, 14))
        a.goal(*at(45 + 90 * k, 29), 1.5)
    for k in range(12):
        t = 15 + 30 * k
        x, y = at(t, 27)
        a.spawn(x, y, t + 180, globe_height(x, y))
    for k in range(10):
        a.put(BAUBLES[k % 3], *at(36 * k, 66 if k % 2 else 60), (16, 0, 26, 8, 34)[k % 5], scale=2.2 if k % 2 else 1.6, solid=False)
    for k in range(8):
        a.light(*at(45 * k + 22.5, 28), 13, COLD, brightness=8)
    return a


def toy_express():
    """A toy train you drive on, with ramps up to big presents on both sides"""
    a = Arena()
    for i, x in enumerate((-33, -11, 11, 33)):
        a.put("Wagon", x, 0)
        a.put("Coupler", x + 11, 0)
        a.goal(x, 0)
        a.spawn(x, 0, 0 if i % 2 == 0 else 180)
    a.put("Locomotive", 45, 0)
    a.put("Smoke", 66.8, 0, 12.8, solid=False)
    for i in range(7):
        a.put("Track", -46 + 20 * i, 0, solid=False)
    letters = iter("XMAS")
    for sy in (1, -1):
        a.put("ToyBridge", 0, sy * 30, 2.2)
        for sx in (-1, 1):
            gx, gy = sx * 22, sy * 30
            a.put("GiftRed" if sx * sy > 0 else "GiftGreen", gx, gy, 2.2)
            for x in (16, 28):
                a.put("Ramp", sx * x, sy * 6, turn=90 * sy)
            a.put("Nutcracker", sx * 29.6, sy * 37.6, 2.2, turn=-135 * sy if sx > 0 else -45 * sy)
            a.put("Block" + next(letters), sx * 14.6, sy * 37.4, 2.2, turn=-90 * sy + 12 * sx)
            a.put("Bow", gx, sy * 37.0, 2.2)
            a.goal(gx, gy, 2.2)
            for off in (-5.5, 5.5):
                a.spawn(gx + off, sy * 29, -90 * sy, 2.2)
    for k in range(12):
        x, y = at(30 * k + 15, 1)
        a.put(BAUBLES[k % 3], x * 82, y * 62, (12, 2, 20, 7)[k % 4], scale=2.4 if k % 2 else 1.7, solid=False)
    for x in (-33, -11, 11, 33, 55):
        a.light(x, 0, 12)
    for sy in (-1, 1):
        for x in (-22, 0, 22):
            a.light(x, sy * 31, 13)
    return a


def ice_rink():
    """Hockey on real ice. Boards all around, except in the goals and at three spots on each side"""
    a = Arena()
    a.put("Rink", 0, 0)
    a.put("RinkLights", 0, 0)
    a.put("Scoreboard", 0, 0, 14.5, solid=False)
    for s in (-1, 1):
        a.put("Puck", s * 12, 0)
        a.put("Snowman", s * 36, 0, turn=90 + 90 * s, scale=0.8)  # goalies
        for x in (-30, -18, -6, 6, 18, 30):
            a.spawn(x, s * 14, -90 * s)
        for x in (-22, 22):
            a.goal(x, s * 11)
    for x in (-24, 0, 24):
        a.goal(x, 0)
    for k in range(10):
        x, y = at(36 * k + 18, 1)
        a.put(BAUBLES[k % 3], x * 72, y * 56, (12, 2, 20, 6, 15)[k % 5], scale=2.2 if k % 2 else 1.6, solid=False)
    for x in (-28, 0, 28):
        for sy in (-1, 1):
            a.light(x, sy * 10, 13, COLD)
    return a


def yule_log():
    """A chocolate log cake. The top is rounded, so the further from the middle, the harder you slide off"""
    a = Arena()
    a.put("YuleLog", 0, 0)
    for s in (-1, 1):
        a.put("Holly", s * 43.5, 0, turn=90 - 90 * s, scale=0.7)
        for x in (7, 17, 26, 35):
            a.spawn(s * x, 0, 90 + 90 * s)
        for x in (12, 35):
            a.goal(s * x, 0)
    for x, sy in ((-16, 1), (20, -1)):  # the two branches
        a.goal(x, sy * 27)
        for d in (19, 28):
            a.spawn(x, sy * d, -90 * sy)
        a.put("Mushroom", x + 5.5, sy * 33, -0.6, turn=40)
        a.put("Mushroom", x - 6, sy * 24, -0.7, turn=100, scale=0.7)
    for x, y, scale in ((-34, -8, 1), (-5, 8.5, 0.8), (3, -8.5, 1), (32, 8, 0.8), (-22, -9, 0.6), (38, -8.5, 0.7)):
        a.put("Mushroom", x, y, -0.014 * y * y, turn=x * 9, scale=scale)
    for k in range(12):
        x, y = at(30 * k + 15, 1)
        z = (12, 0, 20, 7)[k % 4]
        if k % 2:
            a.put("Mushroom", x * 74, y * 62, z, scale=2.0, solid=False)
        else:
            a.put(BAUBLES[k // 2 % 3], x * 74, y * 62, z, scale=1.9, solid=False)
    for x in (-38, -19, 0, 19, 38):
        a.light(x, 0, 11, brightness=12)
    for x, sy in ((-16, 1), (20, -1)):
        a.light(x, sy * 27, 10, brightness=12)
    return a


def north_pole():
    """Ice floes around the North Pole: slippery bridges to the middle and along the outside"""
    a, d = Arena(), 40.0
    a.put("FloeBig", 0, 0)
    a.put("NorthPole", 0, 0, turn=36)
    for k in range(5):
        t = 72 * k
        a.put("Floe", *at(t, d), turn=t)
        a.put("IceBridge", *at(t, 23), turn=t)
        a.put("FloeSmall", *at(t + 36, d * cos(radians(36))), turn=t + 36)
        for s in (-1, 1):  # from the small floe to the big ones on both sides of it
            a.put("IceBridgeShort", *at(t + 36, d * cos(radians(36)), s * 9.5), turn=t + 126)
        a.goal(*at(t, d))
        if k < 3:
            a.goal(*at(t * 2 + 36, d * cos(radians(36))))
        if k % 2 == 0:
            a.put("Igloo", *at(t, d + 8.8), turn=t + 180, scale=0.8)
        else:
            for across, size, r in ((-3, 1.0, 9.0), (0, 0.75, 9.6), (2.6, 1.15, 8.8)):
                a.put("Penguin", *at(t, d + r, across), turn=t + 180 - across * 8, scale=size)
        a.put("SnowyFir", *at(t + 36, d * cos(radians(36)) + 6.2), turn=t, scale=0.8)
        a.put("Crystals", *at(t + 36, 15.5), turn=50 * k, scale=0.8)
        for s in (-1, 1):
            a.spawn(*at(t, d - 2, s * 5.0), t + 180)
    for t in (36, 216):
        a.spawn(*at(t, 9), t + 90)
    for k in range(9):  # icebergs further out, some with a passenger
        x, y = at(40 * k + 20, 78 if k % 2 else 88)
        z = (-6, 2, -12)[k % 3]
        a.put("FloeSmall", x, y, z, turn=33 * k, scale=1.3, solid=False)
        a.put("Penguin" if k % 3 else "SnowyFir", x, y, z, turn=40 * k + 200, scale=1.6, solid=False)
    a.light(0, 0, 16, COLD, brightness=14)
    for k in range(5):
        a.light(*at(72 * k, d), 11, COLD)
        a.light(*at(72 * k + 36, d * cos(radians(36))), 11, COLD)
    return a


TURNS, WIDTH, PITCH, CLIMB, FOOT = 2.4, 8.5, 10.6, 9.0, 42.0  # the same numbers are in build_models.py


def spiral_tree():
    """A road that winds up a huge Christmas tree, to a ring around its decorated top"""
    a = Arena()

    def road(t, across=0.0):
        """Point on the road after t turns, with its height and the direction uphill"""
        x, y = at(360 * t, FOOT - PITCH * t + across)
        return x, y, CLIMB * t, 360 * t + 90

    a.put("SpiralTree", 0, 0)
    a.put("BigTree", 0, 0, CLIMB * TURNS)
    a.put("GiftRed", FOOT, -9.4, -0.015)  # where the road starts
    a.put("Bow", FOOT + 5.5, -15, -0.015)
    a.spawn(FOOT - 3, -9.4, 90)
    a.goal(FOOT, -9.4)
    length = [0.0]  # meters driven after every hundredth of a turn
    for i in range(int(TURNS * 100)):
        length.append(length[-1] + 2 * pi * (FOOT - PITCH * i / 100) / 100)

    def after(share):
        return next(i for i, d in enumerate(length) if d >= share * length[-1]) / 100

    for k in range(11):
        x, y, z, uphill = road(after(0.05 + 0.088 * k))
        a.spawn(x, y, uphill if k % 2 else uphill + 180, z)
    for k in range(7):
        x, y, z, _ = road(after(0.13 + 0.125 * k))
        a.goal(x, y, z)
    a.goal(*at(300, 9.3), CLIMB * TURNS)
    for share in (0.02, 0.36, 0.71):
        x, y, z, uphill = road(after(share))
        a.put("CaneArch", x, y, z - 0.1, turn=uphill, scale=0.88)
    for k, share in enumerate((0.2, 0.29, 0.45, 0.555, 0.64, 0.8)):
        x, y, z, _ = road(after(share), 2.6 if k % 2 else -2.4)
        a.put("Gumdrop" + GUMDROPS[k % 4], x, y, z - 0.1, scale=0.75)
    for k in range(12):
        a.put(BAUBLES[k % 3], *at(30 * k + 15, 74 if k % 2 else 82), (18, -4, 34, 8)[k % 4], scale=2.4 if k % 2 else 1.7, solid=False)
    a.light(FOOT + 2, -13, 9)
    for k in range(13):
        x, y, z, _ = road(after(0.02 + 0.079 * k))
        a.light(x, y, z + 9, brightness=4)
    return a


def main():
    path = DATA / "arenas.json"
    raw = path.read_text(encoding="utf-8")
    arenas = json.loads(raw)
    for name, arena in (("GingerbreadVillage", gingerbread_village()), ("SnowGlobe", snow_globe()), ("ToyExpress", toy_express()),
                        ("IceRink", ice_rink()), ("YuleLog", yule_log()), ("NorthPole", north_pole()), ("SpiralTree", spiral_tree())):
        folder = DATA / "arenas" / name
        folder.mkdir(parents=True, exist_ok=True)
        text = "\n".join(json.dumps(line, separators=(",", ":")) for line in arena.lines + arena.lights) + "\n"
        (folder / "obstacles.prefab.json").write_text(text, encoding="utf-8", newline="\n")
        arenas[name] = {"goals": arena.goals, "spawnLocations": arena.spawns}
        if name in SAFEZONE_TIMES:
            arenas[name] = {"safezoneTime": SAFEZONE_TIMES[name], **arenas[name]}
        print(f"{name}: {len(arena.lines)} objects, {len(arena.lights)} lights, {len(arena.goals)} goals, {len(arena.spawns)} spawns")
    path.write_text(json.dumps(arenas, indent=4), encoding="utf-8")


main()
