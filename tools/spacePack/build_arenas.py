"""Lays out the space pack arenas: writes their obstacles and adds their goals, spawns and safezone time to arenas.json.

Run from the repo root: python tools/spacePack/build_arenas.py [path to a Data folder]
Works like tools/gravityPack/build_arenas.py, and uses its helpers.
"""
import sys
from math import atan2, degrees
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gravityPack"))
import build_arenas as pack  # noqa: E402
from build_arenas import COLD, WARM, WHITE, at  # noqa: E402

pack.ART = "/art/SpacePackAssets/sp"
BLUE, ORANGE, RED = (0.25, 0.62, 1.0), (1.0, 0.45, 0.12), (1.0, 0.10, 0.06)


class Arena(pack.Arena):
    def glow(self, x, y, z, color, brightness=4.0, radius=25):
        """Engines, beacons and runway lights burn during the day as well"""
        self.light(x, y, z, color, brightness, radius)
        self.lines[-1]["nightLight"] = "0"


def star_carrier():
    """The flight deck of a big ship, with a hangar pod on both sides"""
    a = Arena(45)

    def deck(x, y=0.0):  # the ship points along +y
        return -y, x

    a.put("Carrier", 0, 0, turn=90)
    for s in (-1, 1):
        a.put("Hangar", *deck(8, s * 47), turn=90)
        for x in (-12, 28):
            a.put("Link12", *deck(x, s * 32))
        a.put("Fighter", *deck(52, s * 17), turn=90 + s * 145)
        a.put("Fighter", *deck(10, s * 19.5), turn=90 + s * 145)
        for x in (-48, -20, 8, 36, 64):
            a.light(*deck(x, s * 15), 15, (WHITE, COLD)[(x // 4) % 2], 14, 45)
        a.light(*deck(-72, s * 18), 17, WHITE, 11, 38)
        a.light(*deck(-94, s * 27), 15, COLD, 12, 40)
        for x in (-15, 31):
            a.light(*deck(x, s * 47), 12, WARM, 9, 34)
        a.glow(*deck(8, s * 47), 6.2, WARM, 2.2, 20)
        for x in (-40, 0, 40, 78):
            a.glow(*deck(x, s * (24 if x < 70 else 15)), 3.2, BLUE, 1.2, 18)
        a.goal(*deck(8, s * 47))
        a.goal(*deck(-88, s * 17.5), 4)
        for x, facing in ((-14, 0), (30, 180)):
            a.spawn(*deck(x, s * 47), 90 + facing)
        a.spawn(*deck(-30, s * 6), 90)
        a.spawn(*deck(66, s * 10), 270)
        a.spawn(*deck(-70, s * 6), 90, 4)
        a.spawn(*deck(-85, s * 30), 90)
        a.glow(*deck(-122, s * 20), -9.5, BLUE, 9, 36)
    a.glow(*deck(-122, 0), -9.5, BLUE, 9, 36)
    a.glow(*deck(-88, 0), 38, RED, 3, 24)
    a.light(*deck(92), 14, WHITE, 13, 42)
    a.light(*deck(-78, 0), 24, COLD, 10, 30)  # on the face of the tower
    for x in (78, 34, -22):
        a.goal(*deck(x))
    a.goal(*deck(-73), 4)
    a.spawn(*deck(102), 270)
    a.put("Planet", 88, 112, 56, tilt=24, turn=30, solid=False)
    a.put("Frigate", -108, -20, 26, turn=80, solid=False)
    for k, (x, y, z) in enumerate(((84, -10, 30), (96, -24, 33), (74, -26, 33))):
        a.put("FighterFlying", x, y, z, turn=70, solid=False)
    a.light(-88, -12, 44, WHITE, 16, 50)  # on the ships around it
    a.light(82, -26, 44, WHITE, 9, 34)
    return a


def shuttle_launch():
    """A launch pad with a shuttle that is ready to go. Ramps lead up to four platforms, joined by landing pads"""
    a, d, side = Arena(60), 80.0, 56.5685
    a.put("LaunchPad", 0, 0)
    a.put("LaunchStack", 0, 0)
    for k in range(4):
        t, high = 90 * k, (3, 6)[k % 2]
        x, y = at(t, d)
        a.put("ServicePlatform", x, y, high)
        a.put(f"Link30Up{high}", *at(t, 53), high / 2, turn=t)
        lx, ly = at(t + 45, side)
        a.put("LandingPad", lx, ly, 4.5, turn=t)
        for near in (t, t + 90):  # the bridges from the platforms on both sides to this landing pad
            px, py = at(near, d)
            low = (near // 90) % 2 == 0
            away = degrees(atan2(ly - py, lx - px))
            f = (14 + side - 11) / 2 / side
            a.put("Link35", px + (lx - px) * f, py + (ly - py) * f, 3.75 if low else 5.25, turn=away if low else away + 180)
        a.put("LightMast", *at(t + 45, 76), 4, turn=t + 225, solid=False)
        a.light(*at(t + 45, 70), 26, WHITE, 24, 52)
        a.light(x, y, high + 13, WHITE, 13, 40)
        a.light(*at(t, 53), 15, COLD, 9, 34)
        for off in (22.5, 67.5):
            a.light(*at(t + off, 30), 14, (WHITE, COLD)[k % 2], 11, 38)
            a.spawn(*at(t + off, 32), t + off + 90)
        a.light(*at(t + 45, 19), 30, WHITE, 10, 34)  # on the shuttle
        a.goal(x, y, high)
        a.goal(lx, ly, 4.5)
        a.goal(*at(t + 45, 29.5))
        for s in (-1, 1):
            a.spawn(*at(t, d + 4, s * 6), t + 180, high)
            a.glow(*at(t, 38, s * 4), 2, BLUE, 1.2, 16)
    for s in (-1, 1):
        a.glow(5, s * 13.5, 4.2, ORANGE, 5, 26)
    a.glow(-10, 0, 7, BLUE, 5, 24)
    a.glow(17.5, 0, 72, RED, 4, 28)
    a.put("FuelFarm", 0, -116, 2, solid=False)
    a.light(0, -104, 14, WARM, 9, 32)
    a.put("Planet", -96, 116, 58, tilt=-20, turn=20, solid=False)
    a.put("Hauler", 98, -92, 34, turn=130, solid=False)
    a.light(82, -78, 48, WHITE, 11, 40)
    return a


def ring_station():
    """Low gravity. Drive from the hub to the ring over the two bridges, or jump. Four cargo ships are docked outside"""
    a = Arena(60, deep=18.0)
    a.gravity("gravityTrigger", (0, 0, 20), (260, 260, 90), -3.5)
    a.put("Hub", 0, 0)
    a.put("Ring", 0, 0)
    a.put("HabitatRing", 0, 0, 27, turn=20, solid=False)
    for t in (0, 180):
        a.put("Link32", *at(t, 44), turn=t)
        a.goal(*at(t, 67))
        a.light(*at(t, 44), 13, WHITE, 8, 32)
    for t in (90, 270):
        a.put("JumpArm", *at(t, 26), turn=t)
        a.put("JumpArm", *at(t, 66), turn=t + 180)
        a.put("JumpRamp", *at(t, 27, 4), turn=t)
        a.put("JumpRamp", *at(t, 65, -4), turn=t + 180)
        a.goal(*at(t, 71))
        a.light(*at(t, 46), 14, WHITE, 9, 34)
        a.glow(*at(t, 46), -5, ORANGE, 4, 24)
    for k in range(4):
        t = 90 * k + 45
        a.put("Hauler", *at(t, 92), turn=t + 90)
        a.put("Link12", *at(t, 80), turn=t)
        a.goal(*at(t, 92))
        for s in (-1, 1):
            a.light(*at(t, 93, s * 10), 13, WARM, 9, 34)
        a.glow(*at(t, 92, -40), -1.5, ORANGE, 7, 30)
        a.glow(*at(90 * k + 45, 8), 12, BLUE, 3, 22)
        a.light(*at(t, 20), 13, COLD, 10, 36)
    for k in range(12):
        a.light(*at(30 * k + 15, 67), 14, (WHITE, COLD)[k % 2], 13, 40)
        a.spawn(*at(30 * k + 15, 67), 30 * k + 105 + 180 * (k % 2))
    a.goal(*at(45, 19))
    a.goal(*at(225, 19))
    a.glow(0, 0, -29, BLUE, 7, 30)
    a.glow(0, 0, 56, RED, 3, 24)
    a.light(0, 0, 38, COLD, 6, 34)
    a.put("Planet", 92, 120, 60, tilt=28, turn=40, solid=False)
    a.put("Frigate", -92, -96, 34, turn=35, solid=False)
    for x, y, z in ((-60, 118, 34), (-74, 126, 37), (-74, 110, 37)):
        a.put("FighterFlying", x, y, z, turn=0, solid=False)
    a.light(-72, -80, 52, WHITE, 16, 50)  # on the ships around it
    a.light(-64, 108, 48, WHITE, 9, 34)
    return a


def shipyard():
    """A half-built ship between four pieces of the next one. Bridges join them in the middle, elsewhere there is no
    gravity in between: drive off and you float across, like in AsteroidBelt"""
    a, d, half, along = Arena(75), 75.0, 15.0, 48.0
    a.put("HullFrame", 0, 0, turn=90)
    a.put("Frigate", 0, -4, 38, turn=90, solid=False)
    for y in (-1, 1):
        a.goal(0, y * along)
        a.goal(0, y * 16)
        a.light(0, y * along, 15, WHITE, 17, 44)
        a.light(0, y * 71, 9, WARM, 8, 36)
        a.light(0, y * 26, 10, COLD, 6, 32)
        a.spawn(-5, y * 32, 90 * y)
        a.spawn(5, y * 32, 90 * y)
        a.spawn(0, y * 62, -90 * y)
        a.light(0, y * 30, 25, COLD, 16, 36)  # on the ship above
    a.light(0, 0, 11, WHITE, 6, 30)
    a.glow(0, -42, 38, BLUE, 7, 30)
    for i, s in enumerate((-1, 1)):
        a.put("DockNode", s * d, 0)
        a.goal(s * d, 0)
        a.light(s * d, 0, 13, WHITE, 9, 34)
        a.light(s * 40.5, 0, 13, WHITE, 9, 34)
        a.put("Link55", s * 40.5, 0)
        for j, y in enumerate((-1, 1)):
            turn = 90 if s > 0 else -90
            a.put("HullSection", s * d, y * along, turn=turn)
            a.put("Link21", s * d, y * 17.5, turn=90)
            a.put("Crane", s * 99, y * along, turn=180 if s > 0 else 0, solid=False)
            a.goal(s * d, y * along)
            for off in (-13, 13):
                a.light(s * 72, y * along + off, 14, (WHITE, WARM)[off > 0], 15, 42)
                a.spawn(s * 74, y * along + off, 180 if s > 0 else 0)
            a.glow(s * 37.5, y * along, -12, BLUE, 8, 32)
            a.glow(s * 83, y * along, 32, WHITE, 6, 30)
            near, far = (s * half, y * along), (s * (d - half), y * along)
            # from edge to edge like in AsteroidBelt, and between the gantries
            a.gravity(f"gravityTrigger{i}{j}", (s * d / 2, y * along, 5), (d - 2 * half, 42, 38), 0, 6, (near, far))
    a.put("Planet", 94, 120, 58, tilt=22, turn=10, solid=False)
    a.put("Shuttle", -62, 108, 30, turn=20, solid=False)
    a.light(-52, 94, 42, WHITE, 11, 38)
    return a


pack.ARENAS = {"StarCarrier": star_carrier, "ShuttleLaunch": shuttle_launch, "RingStation": ring_station, "Shipyard": shipyard}

if __name__ == "__main__":
    pack.main()
