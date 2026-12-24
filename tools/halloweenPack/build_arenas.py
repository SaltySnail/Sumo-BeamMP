"""Lays out the Halloween pack arenas: writes their obstacles and adds their goals, spawns and safezone time to arenas.json.

Run from the repo root: python tools/halloweenPack/build_arenas.py [path to a Data folder]
Without a path it writes to Server/Sumo/Data. Other arenas in arenas.json are left as they are.
Everything has to fit in the hall of the Sumo dojo, check_and_render.py knows its size. No arena changes gravity.
"""
import json
import sys
from math import atan2, cos, degrees, hypot, radians, sin
from pathlib import Path

import shapes as S
from shapes import at

DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "Server/Sumo/Data"
CX, CY, CZ = -106.7, 230.6, 435.0  # same place in the sky as the Christmas arenas
ART = "/art/HalloweenPackAssets/hw"
# The dojo is dark inside, so every arena brings its own light
CANDLE, FIRE, MOONLIGHT = (1.0, 0.72, 0.42), (1.0, 0.42, 0.10), (0.66, 0.78, 1.0)
GREEN, PURPLE, RED, WHITE = (0.35, 1.0, 0.30), (0.62, 0.30, 1.0), (1.0, 0.16, 0.10), (1.0, 0.93, 0.84)


class Arena:
    def __init__(self, safezone_time, deep=9.0):
        """deep: how far below z = 0 a car is out"""
        self.time, self.lines, self.goals, self.spawns = safezone_time, [], [], []
        self.lines.append({
            "name": "outOfBoundTrigger", "class": "BeamNGTrigger", "__parent": "SimGroup_", "position": self.world(0, 0, -deep - 10),
            "luaFunction": "onSumoTrigger", "scale": [400, 400, 20], "triggerMode": "Overlaps", "triggerTestType": "Bounding box"})
        self.lines.append({"name": "SimGroup_", "class": "SimGroup", "groupPosition": "0 0 0"})

    def world(self, x, y, z):
        return [round(CX + x, 4), round(CY + y, 4), round(CZ + z, 4)]

    def put(self, shape, x, y, z=0.0, turn=0.0, scale=1.0, solid=True, tilt=0.0):
        """turn: degrees counter clockwise, seen from above. tilt: degrees its front (+x) goes up"""
        c, s = cos(radians(turn)), sin(radians(turn))
        k, t = cos(radians(tilt)), sin(radians(tilt))
        axes = (c * k, s * k, t, -s, c, 0, -c * t, -s * t, k)
        self.lines.append({
            "class": "TSStatic", "__parent": "SimGroup_", "position": self.world(x, y, z),
            "collisionType": "Collision Mesh" if solid else "None", "decalType": "Collision Mesh" if solid else "None",
            "isRenderEnabled": False, "rotationMatrix": [round(v, 9) for v in axes],
            "scale": [scale] * 3, "shapeName": f"{ART}{shape}.dae", "useInstanceRenderData": True})

    def light(self, x, y, z, color=WHITE, brightness=10.0, radius=40):
        """No shadows: dozens of lights with shadows would cost too many frames"""
        self.lines.append({"class": "PointLight", "__parent": "SimGroup_", "position": self.world(x, y, z), "brightness": brightness,
                           "castShadows": False, "color": [*color, 1], "radius": radius})

    def goal(self, x, y, z=0.0):
        x, y, z = self.world(x, y, z + 0.15)
        self.goals.append({"x": x, "y": y, "z": z, "rx": 0, "ry": 0, "rz": 0})

    def spawn(self, x, y, facing, z=0.0):
        """facing: direction the car looks in, degrees counter clockwise from +x"""
        x, y, z = self.world(x, y, z + 0.35)
        self.spawns.append({"x": x, "y": y, "z": z, "rx": 0, "ry": 0, "rz": round((90 - facing + 180) % 360 - 180, 4)})


def jack_o_lantern():
    """Inside a giant pumpkin. The only ways out are the three mouths, over a tongue to a leaf"""
    a = Arena(30)
    for shape in ("PumpkinShell", "PumpkinFloor", "Candle"):
        a.put(shape, 0, 0)
    a.put("PumpkinLid", 3, 0, 41, turn=35, tilt=14, solid=False)
    for k in range(3):
        t = 120 * k
        a.put("Tongue", *at(t, 45), turn=t)
        a.put("Leaf", *at(t, S.LEAF_AT), turn=t)
        a.goal(*at(t, S.LEAF_AT))
        a.goal(*at(t, 25))
        a.goal(*at(t + 60, 17))
        a.put("Pumpkin" + "AB"[k % 2], *at(t, S.LEAF_AT + 10), turn=t + 180)
        for s in (-1, 1):
            a.put("Pumpkin" + "BA"[k % 2], *at(t + 60 + 9 * s, 31.5), turn=t + 240)
            a.light(*at(t + 60 * s / 2, 24), 11, CANDLE, 9, 38)
        a.light(*at(t, 50), 11, FIRE, 9, 34)
        a.light(*at(t, S.LEAF_AT + 3), 11, CANDLE, 11, 36)
        a.light(*at(t + 60, 64), 16, CANDLE, 34, 48)  # on the skin
        a.light(*at(t + 60, 50), 34, PURPLE, 14, 40)
        a.light(*at(t + 60, 60), -10, FIRE, 12, 40)
    a.light(0, 0, 21, FIRE, 12, 40)
    for k in range(12):
        a.spawn(*at(30 * k + 15, 22 if k % 2 else 28 if (k // 2) % 2 else 27), 30 * k + 105)
    for k in range(3):
        a.put("Bats", *at(120 * k + 80, 82), 26 + 8 * k, turn=50 * k, solid=False)
    return a


def witch_cauldron():
    """The rim of a boiling cauldron, with a lid afloat in the brew and a book, a tray and a hat around it"""
    a = Arena(45, deep=8.5)
    a.put("Cauldron", 0, 0)
    for shape in ("Brew", "Bonfire"):
        a.put(shape, 0, 0, solid=False)
    a.put("Lid", 0, 0)
    a.put("CrystalBall", 0, 0, 9.5, solid=False)
    a.goal(0, 0)
    for k, shape in enumerate(("SpellBook", "PotionTray", "WitchHat")):
        t = 120 * k
        a.put("PlankBridge", *at(t, 18.2), turn=t)
        u = t + 60
        a.put("PlankBridge", *at(u, 44.5), turn=u)
        far = 66.0 if shape == "WitchHat" else 65.0 if shape == "PotionTray" else S.TABLE_AT
        a.put(shape, *at(u, far), turn=u)
        a.goal(*at(u, far - (10 if shape == "WitchHat" else 1)))
        a.light(*at(u, far - 3), 13, CANDLE, 13, 40)
        a.light(*at(u, 46), 11, GREEN, 7, 34)
        a.light(*at(t, 33), 12, CANDLE, 9, 36)
        a.light(*at(u, 31), 12, CANDLE, 9, 36)
        a.light(*at(t, 48), -14, FIRE, 16, 40)
        a.light(*at(u, 14), 5, GREEN, 5, 30)
        a.light(*at(t, 15), 10, GREEN, 5, 30)
        a.goal(*at(t, 32))
        a.goal(*at(t + 30, 32))
    a.put("Ladle", *at(30, 13), -4, turn=30, tilt=42, solid=False)
    a.put("Broom", -58, 34, 30, turn=20, tilt=12, scale=1.3, solid=False)
    a.put("Bats", 40, 62, 34, solid=False)
    a.put("Bats", -50, -40, 28, turn=80, solid=False)
    for k in range(12):
        t = 30 * k + 15
        a.spawn(*at(t, 30.5 if k % 2 else 33.5), t + (90 if k % 2 else -90))
    return a


def graveyard():
    """A cemetery with open graves to fall into, and the Reaper on the hill"""
    a = Arena(30)
    a.put("Graveyard", 0, 0)
    a.put("Reaper", 0, 0, 2.8, turn=-50, scale=1.35)
    a.put("Moon", -104, 78, 40, turn=-37, scale=1.6, solid=False)
    a.put("Bats", -74, 48, 32, solid=False)
    a.put("Bats", 30, 66, 30, turn=60, solid=False)
    for x, y, turn in S.GRAVES:
        long = turn == 90
        head = 1 if (y if long else x) > 0 else -1
        k = len(a.lines) % 3
        hx, hy = (x, y + head * 5.2) if long else (x + head * 5.2, y)
        a.put("Tomb" + ("Round", "Point", "Cross")[k], hx, hy, turn=(90 * head + 180 if long else (180 if head > 0 else 0)), scale=1.15)
        a.put("Hand", x - (0 if long else head * 4.5), y - (head * 4.5 if long else 0), turn=40 * k, scale=0.7, solid=False)
    for s in (-1, 1):
        a.put("Crypt", s * 43, 0, turn=0)
        a.goal(s * 43, 0)
        a.goal(s * 7, 0, S.yard(7, 0))
        a.goal(0, s * 27)
        a.goal(s * 38, s * 25)
        a.light(s * 43, 0, 4.6, GREEN, 1.6, 16)
        a.light(s * 43, 0, 15, MOONLIGHT, 9, 40)
        a.put("DeadTree", s * 44, -s * 26, turn=60 * s, scale=1.3)
        a.put("DeadTree", s * 15, s * 41, turn=140 * s)
        for q in (-1, 1):
            a.light(s * 24, q * 21, 13, MOONLIGHT, 12, 42)
            a.light(s * 42, q * 25, 13, MOONLIGHT, 11, 42)
            a.put("Lamp", s * 28.5, q * 12, turn=90 + 90 * s, scale=0.9)
            a.light(s * 27, q * 12, 5.0, FIRE, 1.2, 18)
            a.put("PumpkinA", s * 3.5, q * 22 * 1.8, turn=-90 * q, scale=0.7)
    for q in (-1, 1):
        a.light(0, q * 32, 13, MOONLIGHT, 11, 42)
        a.light(0, q * 12, 14, CANDLE, 8, 38)
    a.light(-75, 58, 34, FIRE, 12, 45)
    # older graves, in rows with room to drive in between
    for i, (x, y) in enumerate(((17, 11), (17, -11), (11, 17.5), (11, -17.5), (35, 31), (44, 13), (30.5, 34.5), (52, 14), (52, -14), (27, 37.5), (36, -36), (28, -38.5), (0, 40))):
        for s in (1, -1):
            turn = (0 if s * x > 0 else 180) + (11, -14, 6, -5)[(i + s) % 4]
            a.put("Tomb" + ("Cross", "Round", "Point")[(i + (s < 0)) % 3], s * x, s * y, turn=turn, scale=(1.0, 1.2, 0.9)[i % 3])
    for k in range(20):  # the fence has gaps to be pushed through
        t = radians(18 * k + 9)
        c, s = abs(cos(t)) / S.YARD_X, abs(sin(t)) / S.YARD_Y
        r = (c ** 3 + s ** 3) ** (-1 / 3) - 1.2
        x, y = r * cos(t), r * sin(t)
        nx, ny = cos(t) * abs(cos(t)) / S.YARD_X ** 3, sin(t) * abs(sin(t)) / S.YARD_Y ** 3
        if k % 5 != 2:
            a.put("Fence", x, y, turn=degrees(atan2(ny, nx)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.spawn(sx * 26, sy * 21.5, 180 if sx > 0 else 0)
            a.spawn(sx * 13, sy * 22, -90 * sy)
            a.spawn(sx * 31, sy * 5, 180 if sx > 0 else 0)
    return a


def spider_web():
    """Roads of silk. The spider stands in the middle, you drive under it"""
    a = Arena(60)
    a.put("WebHub", 0, 0)
    a.put("Spider", 0, 0, solid=False)
    a.put("WebAnchors", 0, 0, solid=False)
    (near, up), (far, top) = S.WEB_NEAR, S.WEB_FAR
    broken = (1, 4, 6)
    for k in range(8):
        t = 45 * k
        a.put("StrandHub", *at(t, 22.7), turn=t)  # 10.7 .. 34.7
        a.put("WebPad", *at(t, near), up)
        a.put("StrandFar", *at(t, 58), up, turn=t)  # 45 .. 71
        a.put("WebPad", *at(t, far), top)
        a.put("StrandNear", *at(t + 22.5, near * cos(radians(22.5))), up, turn=t + 112.5)
        if k not in broken:
            a.put("StrandOuter", *at(t + 22.5, far * cos(radians(22.5))), top, turn=t + 112.5)
            a.light(*at(t + 22.5, 71), top + 12, MOONLIGHT if k % 2 else PURPLE, 13, 40)
        a.light(*at(t, 40), up + 12.5, MOONLIGHT, 8, 34)
        a.light(*at(t, 58), up + 13, MOONLIGHT, 7, 32)
        a.light(*at(t, far), top + 11, MOONLIGHT if k % 2 else PURPLE, 11, 34)
        a.goal(*at(t, far if k % 2 else near), top if k % 2 else up)
        if k % 2 == 0:
            a.put("Cocoon", *at(t, far + 4.6), top, turn=t + 180)
        else:
            a.spawn(*at(t, near), t + 180, up)
        a.spawn(*at(t, far - 1.5), t + 180, top)
    a.goal(0, 0)
    a.light(0, 0, 6.2, RED, 3, 24)
    for t in (45, 135, 225, 315):
        a.light(*at(t, 15), 7, WHITE, 4, 28)
        a.light(*at(t, 17), 27, PURPLE, 14, 38)  # on the spider's back
    return a


def haunted_ballroom():
    """Two floors: a dance floor, and a balcony all around it. Fall through the ruined walls and you are out"""
    a = Arena(45)
    h, mid, up = S.HALL, (S.HALL + S.BALCONY) / 2, S.FLOOR_2
    a.put("Ballroom", 0, 0)
    a.put("Chandelier", 0, 0, 19, solid=False)
    for k in range(4):
        t = 90 * k
        for s in (-1, 1):
            a.put("Wall", *at(t, h - 0.1, s * 29.5), turn=t)
            a.light(*at(t, mid + 0.5, s * 15), 4.4, CANDLE, 1.5, 18)  # below the balcony
            a.light(*at(t, 22, s * 20), 14, CANDLE, 7, 36)
            a.put("Candelabra", *at(t, 38.6, s * 20.5), up, turn=t + 180)
            a.light(*at(t, 34, s * 19), up + 8, CANDLE, 5, 28)
        a.light(*at(t + 45, mid * 2 ** 0.5), 3.9, PURPLE, 2.0, 18)
        a.light(*at(t + 45, mid * 2 ** 0.5), up + 8, PURPLE if k % 2 else CANDLE, 6, 28)
        a.goal(*at(t + 45, mid * 2 ** 0.5), up)
        if k % 2:
            a.put("Organ" if k == 1 else "Wall", *at(t, h + 1.2 if k == 1 else h - 0.1), up if k == 1 else 0, turn=t)
            a.goal(*at(t, 21))
            a.goal(*at(t, 34.5), up)
            for s in (-1, 1):
                a.spawn(*at(t, 24, s * 12), t + 180)
        else:
            for s in (-1, 1):
                a.spawn(*at(t, 25, s * 19), t + 180)
                a.spawn(*at(t, mid + 0.5, s * 12), t - 90 * s, up)
    a.goal(0, 0)
    for t, r, z in ((20, 13, 2.2), (155, 15, 3.0), (200, 11, 1.8), (330, 16, 2.6), (75, 24, 8), (260, 27, 9), (130, 40, 12), (300, 44, 14)):
        a.put("Ghost", *at(t, r), z, turn=t + 115, scale=1.0 if r < 20 else 1.4, solid=False)
    for k in range(4):
        a.light(*at(90 * k + 45, 11), 15, CANDLE, 5, 34)
        a.light(*at(90 * k + 20, 62), 10, MOONLIGHT, 14, 42)
    a.put("Bats", -10, 12, 27, solid=False)
    a.put("Moon", -100, 88, 46, turn=-41, scale=1.3, solid=False)
    return a


def bone_serpent():
    """A road over the back of a coiled skeleton, up to its skull. Leg bones are the shortcuts"""
    a = Arena(75)
    a.put("Serpent", 0, 0)
    up = S.COIL_UP
    a.put("SerpentHead", *at(265, 9.3), up, turn=85, scale=1.2)
    a.goal(*at(60, 9), up)
    for turned in (20, 105, 190, 250, 320, 375, 455):
        r, z = S.coil(turned)
        a.goal(*at(turned, r), z)
    for k, turned in enumerate((8, 38, 80, 125, 165, 210, 235, 275, 300, 345, 435, 480)):
        r, z = S.coil(turned)
        a.spawn(*at(turned, r), turned + (90 if turned < 270 else -90), z)
    for k in range(24):
        turned = 6 + 532 * k / 23
        r, z = S.coil(turned)
        a.light(*at(turned, r + 1), z + 11.5, (MOONLIGHT, CANDLE, GREEN)[k % 3], 9, 38)
    a.light(*at(60, 6), up + 13, WHITE, 9, 34)
    a.light(*at(275, 6), up + 3, GREEN, 3, 20)
    for low, high in S.SHORTCUTS:
        a.light(*at(low, sum(S.shortcut(low, high)) / 2), 19, PURPLE, 12, 38)
    a.put("Bats", 60, 40, 34, solid=False)
    a.put("Bats", -40, -60, 38, turn=70, solid=False)
    a.put("Moon", -104, 78, 44, turn=-37, scale=1.6, solid=False)
    return a


def mad_lab():
    """A giant brain above a sea of acid. Six decks around it: three with a bridge to the next, three with a jump"""
    a = Arena(45, deep=9)
    a.put("LabHub", 0, 0, turn=30)
    a.put("BrainJar", 0, 0)
    a.put("Acid", 0, 0, -15, solid=False)
    d, up, half = S.LAB_AT, S.LAB_UP, S.LAB_PAD
    side = d * cos(radians(30))
    for k in range(6):
        t = 60 * k
        a.put("LabPad", *at(t, d), up, turn=t + 30)
        a.put("Catwalk", *at(t, 27.6), turn=t)
        a.goal(*at(t, d - 1), up)
        a.light(*at(t, d), up + 13, (GREEN, MOONLIGHT)[k % 2], 9, 36)
        a.light(*at(t, d - 6), up + 11, WHITE, 6, 34)
        a.light(*at(t + 30, 20), 13, WHITE, 7, 34)
        a.light(*at(t, 46), -9, GREEN, 9, 30)
        a.put("Tesla" if k % 2 else "Specimen", *at(t, d + 9.2), up, turn=t + 180)
        for s in (-1, 1):
            a.spawn(*at(t, d - 0.5, s * 5.5), t + 180, up)
        if k % 2:
            a.put("LabBridge", *at(t + 30, side), up, turn=t + 120)
        else:  # one ramp each way, next to each other
            for s, turn in ((-1, t + 120), (1, t - 60)):
                x, y = at(t + 30, side + 3.8 * s, s * (d / 2 - half + 2.0))
                a.put("JumpRamp", x, y, up, turn=turn)
        a.light(*at(t + 30, side), up + 11, MOONLIGHT, 8, 34)
    a.goal(*at(30, 12.5))
    a.goal(*at(210, 12.5))
    for k in (1, 3, 5):  # lightning from coil to coil
        x, y = at(60 * k + 60, (d + 9.2) / 2)
        a.put("Lightning", x, y, up + 12, turn=60 * k + 150, scale=(d + 9.2) * 3 ** 0.5 / 50, solid=False)
    a.put("Switch", -84, 72, 26, turn=-40, scale=1.8, solid=False)
    a.light(-68, 58, 34, WHITE, 14, 45)
    a.light(0, 0, 16, PURPLE, 9, 36)
    return a


def creepy_carnival():
    """A roller coaster you drive on, around a stage with a clown who swallows cars"""
    a = Arena(45, deep=8.5)
    for shape in ("Stage", "Clown", "Track"):
        a.put(shape, 0, 0)
    middle = (S.TRACK_IN + S.TRACK_OUT) / 2
    a.goal(0, 0)
    for s in (-1, 1):
        a.goal(0, s * 15.5)
    for k in range(4):
        t = 90 * k
        a.put("Pier", *at(t, 37), turn=t)
        a.goal(*at(t + (0 if k % 2 else 22.5), middle), S.track(0 if k % 2 else 22.5))
        a.goal(*at(t + 45, middle))
        a.light(*at(t, 37), 13, (PURPLE, CANDLE)[k % 2], 10, 38)
        a.light(*at(t + 45, 15), 13, WHITE, 6, 34)
        for off in (22.5, 67.5):  # on top of the humps
            a.spawn(*at(t + off, middle - 2.5), t + off + 90, S.track(off))
        a.spawn(*at(t + 45, 17.5), t + 135)
    for k in range(12):
        a.light(*at(30 * k, 58), 14, (CANDLE, RED, CANDLE, GREEN)[k % 4], 12, 38)
        a.light(*at(30 * k + 15, 58), 14, WHITE, 5, 34)
    for s in (-1, 1):
        a.light(s * 16, 0, 9, CANDLE, 6, 30)
    a.light(0, 0, 4, RED, 1.2, 14)
    a.put("FerrisWheel", -62, 74, 24, turn=-50, solid=False)
    a.light(-44, 54, 30, WHITE, 14, 45)
    a.put("Tent", 72, 62, -4, turn=-140, solid=False)
    a.put("Tent", 80, -58, -6, turn=145, scale=0.9, solid=False)
    a.put("Tent", -78, -56, -5, turn=35, scale=1.1, solid=False)
    for x, y in ((58, 52), (64, -46), (-62, -45)):
        a.light(x, y, 14, CANDLE, 10, 38)
    for t in (45, 135, 225, 315):
        a.put("Balloons", *at(t, 44), -3, turn=t, solid=False)
    return a


ARENAS = {"JackOLantern": jack_o_lantern, "WitchCauldron": witch_cauldron, "Graveyard": graveyard, "SpiderWeb": spider_web,
          "HauntedBallroom": haunted_ballroom, "BoneSerpent": bone_serpent, "MadLab": mad_lab, "CreepyCarnival": creepy_carnival}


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
