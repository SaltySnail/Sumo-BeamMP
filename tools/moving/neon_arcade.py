"""Makes the arena NeonArcade ("Coin Pusher"): the inside of a giant neon coin pusher machine. The cars are the coins.

Run from the repo root: blender -b --factory-startup --python tools/moving/neon_arcade.py

            ==========  M A R Q U E E  ==========        (back, +y)    glass walls of the cabinet on three sides, 7.5 m beyond the floor
      t t t T T T T [ top pusher ] T T T T t t t                     T  top shelf, floor at 4      t  its lanes
      / /   T T T T [            ] T T T T   / /                     P  middle pusher, slides out from under the top shelf
      / /   T T T T  ^^^^^^^^^^^^  T T T T   / /                     ^  hazard stripes: the reach of a pusher
      / /   M M M M [ middle     ] M M C M   / /                     M  middle shelf, floor at 2   l  its landings
      l l l M M M M [ pusher     ] M M C M l l l                     C  where the claw strikes
      l l l M M M M  ^^^^^^^^^^^^  M M M M l l l                     /  ramps, 9 m wide: the long way up that needs no part
      / /   F F L L F F F F F F F F F F F F  / /                     L  the coin lift from the front shelf to the middle shelf
      / /   F F F F F F F F F F F F F F F F  / /                     F  front shelf, floor at 0
      f f f F F F F F  ( wheel )  F F F F F f f f                    (  ) the prize wheel, half of it over the void
                          (void, -y)
The front edges of the top and the middle shelf are drops of 2 m onto the shelf below, the front edge of the front shelf is the void.
Five moving parts:
    top pusher     (slide)      a plate as wide as half the shelf at its back: shoves whatever stands in front of it over the edge
                                onto the middle pusher. Its back hangs over the void, so nothing ever gets behind it
    middle pusher  (slide)      out of phase with the top one, comes out from under the top shelf and shoves cars down to the front
                                shelf. 14 m of it always stick out: a stage that rocks to and fro, where cars land that the top one shoved.
                                A wedge leads down to it from the top shelf, and it is slippery
    prize wheel    (turntable)  flush in the front shelf, carries cars round and over the void
    claw           (snap)       hangs from the gantry, winds up with an alarm and sweeps over the hazard stripes on the middle shelf:
                                knocks cars forward over the edge, never against a wall
    coin lift      (lift)       a short and risky way from the front to the middle shelf. So deep that no car gets under it
What only looks: the reels of the marquee and the coin on top of it, beacons, coins that spin in the chutes, a mirror ball,
flying cars and drones.
"""
import math
import sys
from math import asin, cos, degrees, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import neon  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, cloud, rbox, tint  # noqa: E402
from neon import COLORS, DOCK, rect  # noqa: E402

A = "NeonArcade_"
k = neon.City("NeonArcade")
m = k.m
FLAT = R(radians(-90), 4, "X")  # letters() that lie on a floor

FRONT, MID, TOP = 0.0, 2.0, 4.0  # heights of the three shelves
CORE = 21.0  # half the width of the shelves
LANE = (26.0, 35.0)  # x of the side lanes with the ramps, on both sides
RAMP_X = sum(LANE) / 2
FRONT_EDGE, LOW_LANE = -26.0, -12.0  # y: the front edge, and where the lanes of the front shelf end
LANDING = (4.0, 14.0)  # y of the landings of the middle shelf
TOP_FRONT, TOP_LANE, BACK = 22.0, 30.0, 38.0  # y: the front edge of the top shelf, where its lanes begin, its back edge
PUSH_W, H, TRAVEL = 11.0, 1.2, 7.0  # half the width of the pushers, their height, how far they go
TOP_PUSH, MID_PUSH = (22.5, 16.0), (0.5, 23.0)  # y of the front face when out, depth
TUNNEL = PUSH_W + 0.06  # half the width of the tunnel under the top shelf that the middle pusher comes out of
TUNNEL_BACK = MID_PUSH[0] + MID_PUSH[1] + TRAVEL + 0.35
SLAB = MID + DOCK + H + DOCK  # the underside of the top shelf over the tunnel
CHUTE = (19.42, 0.01)  # y of the lower end of the wedge from the top shelf to the middle pusher, m it is above that
WHEEL, WHEEL_R, SLIT = (0.0, -24.0), 8.5, 0.06
LIFT_AT, LIFT = (-15.5, -3.5 - DOCK), (7.0, 7.0)  # middle of the coin lift, its size
NOTCH = (LIFT_AT[0] - LIFT[0] / 2 - DOCK, LIFT_AT[0] + LIFT[0] / 2 + DOCK, LIFT_AT[1] - LIFT[1] / 2 - DOCK)  # the hole it rests in
CLAW, CLAW_L = (16.0, 4.5), 11.0  # where the claw strikes, m from its axle to the tips of its fingers
PIVOT = MID + 0.6 + CLAW_L
CLAW_ZONE = (0.4, 8.4)  # y where its front is lower than 1.2 m: there it hits the side of a car, not its roof
WALL, WALL_BACK, WALL_FRONT, WALL_LOW, WALL_HIGH = 42.5, 49.0, -27.5, -4.0, 18.0  # the glass cabinet: so far out that no car can hang between it and a floor
GANTRY = PIVOT + 2.0  # z of the beam the claw hangs from
MARQUEE = (0.0, 51.0, 18.0, 32.0)  # x, y, from z to z
REELS = ((-10.0, 1.3), (0.0, -1.1), (10.0, 1.45))  # x of the reels in the marquee, how fast they turn


def d(v):
    return radians(v)


def paint(v, outline, z, mat, matrix=None, uv=3.0, up=0.0):
    """On a floor: 1 cm high, no collision"""
    looks.plate(v, outline, z + 0.01 + up, 0.05, m[mat], matrix=matrix, uv=uv)


def write(v, text, size, x, y, z, turn=0, mat="white"):
    looks.letters(v, text, size, 0.02, m[mat], T((x, y, z + 0.002)) @ R(d(turn), 4, "Z") @ FLAT)


def grid(c, counts, place, mat):
    """A closed box of counts = (nx, ny, nz) cells, place(i, j, k) says where its corners are: collision with small triangles"""
    ids, verts, faces = {}, [], []

    def p(*at):
        if at not in ids:
            ids[at] = len(verts)
            verts.append(place(*at))
        return ids[at]
    for axis in range(3):
        a, b = (axis + 1) % 3, (axis + 2) % 3
        for end in (0, counts[axis]):
            for i in range(counts[a]):
                for j in range(counts[b]):
                    corners = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        at = [0, 0, 0]
                        at[axis], at[a], at[b] = end, i + di, j + dj
                        corners.append(p(*at))
                    faces.append(tuple(corners if end else corners[::-1]))
    c.add(verts, faces, mat)


def block(c, center, size, counts, mat):
    grid(c, counts, lambda *at: tuple(center[q] + size[q] * (at[q] / counts[q] - 0.5) for q in range(3)), mat)


def arc(r, a0, a1, x, y, step=4.0):
    n = max(2, round(abs(a1 - a0) / step))
    return [(x + r * cos(d(a0 + (a1 - a0) * i / n)), y + r * sin(d(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ---------------------------------------------------------------- pictures and materials: a coin of our own design

def pictures():
    r = np.hypot(X - 0.5, Y - 0.5) * 2
    a = np.arctan2(Y - 0.5, X - 0.5)
    rim = np.clip(1 - np.abs(r - 0.9) / 0.07, 0, 1)
    beads = ((np.abs(r - 0.77) < 0.03) & (np.cos(a * 40) > 0.1)) * 0.7
    ring = np.clip(1 - np.abs(r - 0.62) / 0.025, 0, 1) * 0.6
    flower = (r < 0.46 * (0.7 + 0.3 * np.cos(6 * a))) * 0.8  # six petals
    eye = np.clip(1 - np.abs(r - 0.14) / 0.04, 0, 1) * 0.5
    height = np.clip(rim + beads + ring + flower - eye, 0, 1.2)
    rgb = tint(0.5 + 0.4 * height + 0.12 * cloud(6), (1.0, 0.8, 0.36))
    k.texture("coin", neon.flat(rgb))
    k.normal("coin", height, 3)


pictures()
m["coin"] = k.material("coin", (1.0, 0.82, 0.42), "mv_neonarcade_coin.png", "mv_neonarcade_coin_nm.png", rough=0.3, metal=0.7)
m["gold"] = k.material("gold", (1.0, 0.7, 0.22), rough=0.25, metal=0.85)
m["glass"] = k.material("glass", (0.35, 0.6, 0.85), rough=0.05, glow=(0.02, 0.06, 0.1), opacity=0.13)


def coin(v, center, r, thick, matrix=None, n=32):
    """A big coin lying flat around center, the picture on both faces"""
    v.lathe([(r, -thick / 2), (r, thick / 2)], [m["gold"], m["coin"], m["coin"]], n=n, disc=r, matrix=(matrix or M()) @ T(center))
    looks.annulus(v, r - 0.02, r + 0.04, -thick * 0.2, thick * 0.2, m["amber"], n=n, matrix=(matrix or M()) @ T(center))


# ---------------------------------------------------------------- the shelves

def front_outline():
    r = WHEEL_R + SLIT
    a = degrees(asin((WHEEL[1] - FRONT_EDGE) / r))  # where the circle crosses the front edge
    x0, x1, y0 = NOTCH
    return [(-LANE[1], FRONT_EDGE), *arc(r, 180 + a, -a, *WHEEL), (LANE[1], FRONT_EDGE), (LANE[1], LOW_LANE), (CORE, LOW_LANE), (CORE, 0.5),
            (x1, 0.5), (x1, y0), (x0, y0), (x0, 0.5), (-CORE, 0.5), (-CORE, LOW_LANE), (-LANE[1], LOW_LANE)]


def mid_outline():
    a, b = LANDING
    return [(-CORE, 0), (CORE, 0), (CORE, a), (LANE[1], a), (LANE[1], b), (CORE, b), (CORE, TUNNEL_BACK + 0.4), (-CORE, TUNNEL_BACK + 0.4),
            (-CORE, b), (-LANE[1], b), (-LANE[1], a), (-CORE, a)]


def top_outline():
    return [(-CORE, TOP_FRONT), (CORE, TOP_FRONT), (CORE, TOP_LANE), (LANE[1], TOP_LANE), (LANE[1], BACK), (-LANE[1], BACK), (-LANE[1], TOP_LANE), (-CORE, TOP_LANE)]


def bulbs_along(v, a, b, every, mats, r=0.1):
    count = max(2, round((Vector(b) - Vector(a)).length / every) + 1)
    looks.bulbs(v, looks.spread(a, b, count), r, mats)


def fascia(v, x0, x1, y, z0, z1):
    """A lit face of a shelf that one drops from, facing -y at y: a band of glyphs and a row of prize lights"""
    v.box(((x0 + x1) / 2, y - 0.03, z0 + (z1 - z0) * 0.42), (x1 - x0 - 0.4, 0.04, (z1 - z0) * 0.32), m["black"])
    v.add([(x0 + 0.3, y - 0.055, z0 + (z1 - z0) * 0.3), (x1 - 0.3, y - 0.055, z0 + (z1 - z0) * 0.3), (x1 - 0.3, y - 0.055, z0 + (z1 - z0) * 0.54), (x0 + 0.3, y - 0.055, z0 + (z1 - z0) * 0.54),
           (x0 + 0.3, y - 0.05, z0 + (z1 - z0) * 0.3), (x1 - 0.3, y - 0.05, z0 + (z1 - z0) * 0.3), (x1 - 0.3, y - 0.05, z0 + (z1 - z0) * 0.54), (x0 + 0.3, y - 0.05, z0 + (z1 - z0) * 0.54)],
          [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], [m["sign_magenta"]] + [m["black"]] * 5,
          uvs=[[(0, 0), ((x1 - x0) / ((z1 - z0) * 0.24) / 4, 0), ((x1 - x0) / ((z1 - z0) * 0.24) / 4, 0.25), (0, 0.25)]] + [[(0, 0)] * 4] * 5)
    bulbs_along(v, (x0 + 0.5, y - 0.07, z0 + (z1 - z0) * 0.8), (x1 - 0.5, y - 0.07, z0 + (z1 - z0) * 0.8), 1.1, [m["amber"], m["white"], m["magenta"], m["white"]], r=0.09)


def chute(v, s):
    """The wedge from the edge of the top shelf down to the top of the middle pusher, which slides to and fro right under it: without it
    a car hangs on that edge with its belly. Its underside stays 5 cm clear, only the lip at its end comes down to the plate"""
    plate, (y0, up) = MID + DOCK + H, CHUTE
    line = [(TOP_FRONT + 0.35, TOP + neon.LAP), (TOP_FRONT, TOP + neon.LAP), (y0, plate + up), (y0, plate + up - 0.002), (y0 + 0.17, plate + 0.05), (TOP_FRONT + 0.03, plate + 0.05), (TOP_FRONT + 0.03, TOP - 0.1), (TOP_FRONT + 0.35, TOP - 0.1)]
    n, w, t = len(line), PUSH_W - 0.03, 0.35
    xs = [-w, -w + t, w - t, w]
    verts = [(x, y, z) for x in xs for y, z in line]
    faces = [(i * n + a, i * n + (a + 1) % n, (i + 1) * n + (a + 1) % n, (i + 1) * n + a) for i in range(3) for a in range(n)] + [tuple(range(n)), tuple(range(3 * n, 4 * n))[::-1]]
    mats = [m[("cyan" if i != 1 else "tile") if a < 2 else "dark"] for i in range(3) for a in range(n)] + [m["cyan"]] * 2
    v.add(verts, faces, mats, uv=6.0)
    s.add(verts, faces, m["tile"])
    for x in (-7, 0, 7):
        at = T((x, (TOP_FRONT + y0) / 2 + 0.25, (TOP + plate + up) / 2 + neon.LAP + 0.07)) @ R(math.atan2(TOP + neon.LAP - plate - up, TOP_FRONT - y0), 4, "X")
        looks.plate(v, [(-0.9, 0.5), (0, -0.4), (0.9, 0.5), (0.9, 0.1), (0, -0.8), (-0.9, 0.1)][::-1], 0.012, 0.05, m["white"], matrix=at)


def floor():
    v, s = Mesh(), Mesh()
    neon.deck(k, v, s, front_outline(), FRONT, 2.4, "asphalt")
    neon.deck(k, v, s, mid_outline(), MID, 2.6, "tile")
    neon.deck(k, v, s, top_outline(), TOP, TOP - SLAB, "asphalt", ribs=False)
    # what holds the top shelf up beside and behind the tunnel of the middle pusher, and under its lanes
    for q in (-1, 1):
        for mesh in (v, s):
            mesh.box((q * (TUNNEL + CORE - 0.05) / 2, (TOP_FRONT + 0.05 + BACK - 0.05) / 2, (MID - 1.0 + SLAB + 0.1) / 2), (CORE - 0.05 - TUNNEL, BACK - TOP_FRONT - 0.1, SLAB + 0.1 - MID + 1.0), m["dark"], uv=4.0)
        v.box((q * (CORE + LANE[1]) / 2, (TOP_LANE + BACK) / 2, SLAB - 0.6), (LANE[1] - CORE - 1.4, BACK - TOP_LANE - 1.4, 1.3), m["dark"])
        for x in (CORE + 2.5, LANE[1] - 2.5):
            v.tube([(q * x, TOP_LANE + 1, SLAB - 1.2), (q * x, BACK - 1, SLAB - 1.2)], 0.25, m["steel"], n=6)
        fascia(v, q * TUNNEL if q > 0 else -CORE, CORE if q > 0 else -TUNNEL, TOP_FRONT + 0.05, MID, SLAB)
        for i in range(3):  # lines of light down the supports, and a hazard frame around the mouth of the tunnel
            v.box((q * (TUNNEL + 0.9 + 3.2 * i), TOP_FRONT - 0.02, (MID + SLAB) / 2), (0.14, 0.04, SLAB - MID - 0.3), m["cyan" if i else "red"])
        v.box((q * (TUNNEL + 0.3), TOP_FRONT - 0.03, (MID + SLAB) / 2), (0.5, 0.04, SLAB - MID), m["hazard"], uv=1.0)
    for mesh in (v, s):
        mesh.box((0, (TUNNEL_BACK + BACK - 0.05) / 2, (MID - 1.0 + SLAB + 0.1) / 2), (2 * TUNNEL + 0.2, BACK - 0.05 - TUNNEL_BACK, SLAB + 0.1 - MID + 1.0), m["dark"])
    bulbs_along(v, (-CORE + 0.4, TOP_FRONT - 0.06, SLAB + 0.16), (CORE - 0.4, TOP_FRONT - 0.06, SLAB + 0.16), 1.0, [m["white"], m["amber"]], r=0.07)
    # the face of the middle shelf, but not where the coin lift goes up and down
    fascia(v, NOTCH[1] + 0.6, CORE, 0, FRONT, MID)
    for x in (NOTCH[0] - 0.3, NOTCH[1] + 0.3):  # rails of the lift
        v.box((x, -0.04, 0.7), (0.3, 0.08, 2.4), m["amber"])
    v.box(((NOTCH[0] - 0.45 - CORE) / 2, -0.03, 0.9), (CORE + NOTCH[0] - 0.6, 0.04, 0.5), m["circuit_cyan"])
    chute(v, s)
    # ramps: the long way up, and arrows on the way
    for q in (-1, 1):
        neon.road(k, v, s, (q * RAMP_X, LOW_LANE, FRONT), (q * RAMP_X, LANDING[0], MID), 9)
        neon.road(k, v, s, (q * RAMP_X, LANDING[1], MID), (q * RAMP_X, TOP_LANE, TOP), 9)
        for i in range(3):
            neon.arrow(k, v, q * RAMP_X, LOW_LANE - 2.2 - 2.2 * i, FRONT, 90, 1.8)
            neon.arrow(k, v, q * RAMP_X, LANDING[1] - 1.6 - 2.0 * i, MID, 90, 1.6)
            if i < 2:
                neon.arrow(k, v, q * (CORE + 2.2 - 1.8 * i), LANDING[0] + 2.0, MID, 90 + 90 * q, 1.4)
            neon.arrow(k, v, q * (CORE + 2.5 - 2.2 * i), (TOP_LANE + BACK) / 2, TOP, 90 + 90 * q, 1.6)
        write(v, "UP", 1.4, q * RAMP_X, LOW_LANE - 9.0, FRONT, 0, "green")
    # where the parts reach: hazard stripes, and the claw's ring
    neon.danger(k, v, -PUSH_W, PUSH_W, TOP_FRONT + 0.4, TOP_PUSH[0] + TRAVEL, TOP)
    neon.danger(k, v, -PUSH_W, PUSH_W, 0.4, MID_PUSH[0] + TRAVEL, MID)
    neon.danger(k, v, CLAW[0] - 3.0, CLAW[0] + 3.0, *CLAW_ZONE, MID)
    looks.annulus(v, 1.5, 1.85, MID - 0.03, MID + 0.012, m["red"], n=36, matrix=T((*CLAW, 0)))
    looks.annulus(v, 0.4, 0.6, MID - 0.03, MID + 0.012, m["red"], n=20, matrix=T((*CLAW, 0)))
    write(v, "PUSH ZONE", 1.0, 0, TOP_PUSH[0] + TRAVEL / 2, TOP, 0, "red")
    write(v, "PUSH ZONE", 1.0, 0, MID_PUSH[0] + TRAVEL / 2, MID, 0, "red")
    # the coin lift: an amber line around the hole it rests in
    x0, x1, y0 = NOTCH
    for r_ in (rect(x0 - 0.6, x0 - 0.35, y0 - 0.6, -0.2), rect(x1 + 0.35, x1 + 0.6, y0 - 0.6, -0.2), rect(x0 - 0.6, x1 + 0.6, y0 - 0.6, y0 - 0.35)):
        paint(v, r_, FRONT, "amber")
    for i in range(2):
        neon.arrow(k, v, LIFT_AT[0], y0 - 2.0 - 2.0 * i, FRONT, 90, 1.4)
    # lines on the front shelf towards the wheel, and the slots coins come out of in a real machine
    for q in (-1, 1):
        paint(v, rect(q * 10.6 - 0.15, q * 10.6 + 0.15, -20, -2.5), FRONT, "blue")
        paint(v, rect(q * 11.2 - 0.12, q * 11.2 + 0.12, 2.5, TOP_FRONT - 2.5), MID, "blue")
    write(v, "PRIZE WHEEL", 1.0, 0, WHEEL[1] + WHEEL_R + 2.3, FRONT, 0, "amber")
    k.static(A + "Floor", v, s)


# ---------------------------------------------------------------- the pushers, the wheel, the claw, the lift

def pusher(model, title, depth, rods, ground="asphalt", friction=0.9):
    """The top at the origin, its front face to -y (turned to +x at the end). rods: pistons at its back that go into the back wall"""
    v, c = Mesh(), Mesh()
    w, y = 2 * PUSH_W, depth / 2
    neon.ride(k, v, c, (w, depth), H, cell=2.4)
    rbox(v, (0, -y - 0.04, -0.14), (w + 0.02, 0.1, 0.26), m["red"], r=0.04)  # it strikes
    v.box((0, -y - 0.02, -0.66), (w - 0.8, 0.05, 0.6), m["hazard"], uv=1.2)
    v.box((0, -y - 0.03, -H + 0.12), (w - 0.2, 0.07, 0.14), m["red"])
    for i in range(8):  # lamps in its face
        rbox(v, (-w / 2 + 1.6 + (w - 3.2) * i / 7, -y - 0.04, -0.66), (0.6, 0.1, 0.36), m["white" if i % 2 else "red"], r=0.04)
    for q in (-1, 1):
        v.box((q * (PUSH_W + 0.005), 0, -0.62), (0.03, depth - 1.2, 0.34), m["circuit_violet"])
        for i in range(int(depth / 3)):
            v.box((q * (PUSH_W + 0.015), -y + 1.5 + 3 * i, -0.22), (0.03, 0.5, 0.12), m["amber"])
    for i in range(3):  # chevrons on top: the way it shoves
        for e in (-1, 1):
            neon.arrow(k, v, e * 6.5, -y + 2.2 + 2.0 * i, 0, -90, 2.2, "amber")
    looks.letters(v, "PUSH", 1.6, 0.02, m["white"], T((0, -y + 3.6, 0.002)) @ FLAT)
    paint(v, rect(-PUSH_W + 1.2, PUSH_W - 1.2, -y + 0.9, -y + 1.15), 0, "red")
    if rods:
        for x in (-6.0, 6.0):
            v.tube([(x, y - 0.2, -0.6), (x, y + TRAVEL + 1.8, -0.6)], 0.26, m["chrome"], n=10)
            rbox(v, (x, y + 0.25, -0.6), (1.2, 0.5, 0.9), m["steel"], r=0.1)
        rbox(v, (0, y + 0.06, -0.6), (w - 1, 0.12, 0.8), m["dark"], r=0.05)
        v.box((0, y + 0.13, -0.6), (w - 2, 0.04, 0.16), m["cyan"])
    for mesh in (v, c):  # a slide goes to +x of its model
        mesh.bm.transform(R(d(90), 4, "Z"))
    k.prop(model, title, v, c, ground=ground, friction=friction)


def wheel():
    """Flush with the front shelf: its solid rim goes on under their edge, see flush() in turntables.py"""
    v, c = Mesh(), Mesh()
    r, n = WHEEL_R, 72
    lap, under = r + SLIT + 0.07, r + SLIT + 0.16
    v.lathe([(6.4, -1.6), (r - 1.2, -1.3), (under, -0.05), (lap, 0.008), (r - 0.45, 0.005), (r - 1.1, 0)], [m[q] for q in ("dark", "steel", "amber", "amber", "ride", "dark", "ride")], n=n, uv=5.0)
    for i in range(12):  # the fields of the wheel, lines of light between them
        a0 = 30 * i
        paint(v, looks.sector(2.2, r - 0.6, a0 + 0.9, a0 + 29.1), 0, ("rose", "teal", "orange", "steel")[i % 4], up=0.002)
        paint(v, looks.sector(2.2, r - 0.6, a0 - 0.5, a0 + 0.5, 1.0), 0, "amber", up=0.002)
        a = d(a0 + 15)
        looks.letters(v, ("x2", "x5", "x10", "x1", "x3", "x50", "x2", "x5", "x20", "x1", "x3", "x100")[i], 0.9, 0.01, m["white"],
                      T((6.0 * cos(a), 6.0 * sin(a), 0.012)) @ R(a - pi / 2, 4, "Z") @ FLAT)
    v.lathe([(2.0, -0.04), (2.0, 0.012)], [m["gold"], m["coin"], m["coin"]], n=36, disc=2.0)  # a coin painted in the middle
    for i in range(24):  # lamps under its rim
        a = 2 * pi * i / 24
        v.ball(((r - 0.2) * cos(a), (r - 0.2) * sin(a), -0.5), 0.16, m["amber" if i % 2 else "white"], n=6)
    v.lathe([(1.0, -6.0), (1.6, -3.0), (3.0, -1.7)], [m[q] for q in ("steel", "dark", "dark", "dark")], n=16)
    looks.annulus(v, 1.55, 1.7, -4.4, -4.1, m["cyan"], n=16)
    rings = [(2.8, 0, 8), (5.6, 0, 16), (7.4, 0, 28), (lap, 0.008, 48), (under, -0.05, 48), (r - 1.2, -1.3, 12)]
    verts, faces, starts = [], [], []
    for radius, z, count in rings:
        starts.append(len(verts))
        verts += [(radius * cos(2 * pi * i / count), radius * sin(2 * pi * i / count), z) for i in range(count)]
    for (_, _, n0), (_, _, n1), s0, s1 in zip(rings, rings[1:], starts, starts[1:]):
        i = j = 0
        while i < n0 or j < n1:
            if j < n1 and (i >= n0 or (j + 0.5) / n1 <= (i + 0.5) / n0):
                faces.append((s0 + i % n0, s1 + j % n1, s1 + (j + 1) % n1))
                j += 1
            else:
                faces.append((s0 + i % n0, s1 + j % n1, s0 + (i + 1) % n0))
                i += 1
    faces += [tuple(range(rings[0][2])), tuple(range(starts[-1], starts[-1] + rings[-1][2]))[::-1]]
    c.add(verts, faces, m["ride"])
    k.prop("sumo_na_wheel", "Prize wheel", v, c, ground="asphalt_wet", friction=0.6)


def claw():
    """The axle at the origin along x, the claw hangs down: its fingertips CLAW_L m below. A positive angle lifts it to +y"""
    v, c = Mesh(), Mesh()
    low = -CLAW_L
    v.tube([(-1.8, 0, 0), (1.8, 0, 0)], 0.45, m["chrome"], n=14)
    rbox(v, (0, 0, -0.3), (1.6, 1.4, 1.6), m["armor"], r=0.2)
    v.ball((0, -0.72, -0.2), 0.22, m["red"], n=10)
    for q in (-1, 1):  # two rods and a cable between them
        v.tube([(q * 0.45, 0, -0.8), (q * 0.45, 0, low + 2.4)], 0.13, m["chrome"], n=8)
    v.tube([(0, 0, -0.8), (0, 0, low + 2.4)], 0.06, m["rubber"], n=5)
    for i in range(6):
        v.tube([(-0.45, 0, -1.6 - 1.15 * i), (0.45, 0, -2.1 - 1.15 * i)], 0.05, m["steel"], n=4)
    # the head: a dome with a ring of light and three fingers, closed
    v.lathe([(0.4, low + 3.2), (0.9, low + 2.9), (1.45, low + 2.3), (1.55, low + 1.8), (1.2, low + 1.5)], [m[q] for q in ("armor", "armor", "dark", "dark", "dark", "armor")], n=24)
    looks.annulus(v, 1.5, 1.62, low + 1.95, low + 2.15, m["red"], n=24)
    for i in range(3):
        a = d(90 + 120 * i)
        way = [Vector((cos(a) * r_, sin(a) * r_, low + z)) for r_, z in ((0.9, 1.55), (1.45, 1.0), (1.55, 0.45), (1.1, 0.02))]
        v.tube(way, [0.3, 0.26, 0.22, 0.12], m["steel"], n=8)
        v.ball(way[0], 0.34, m["dark"], n=10)
        v.ball(way[-1], 0.14, m["red"], n=8)
    v.box((0, -1.56, low + 2.05), (1.6, 0.06, 0.18), m["red"])  # its front strikes
    for q in (-1, 1):
        v.box((q * 1.58, 0, low + 1.75), (0.05, 1.2, 0.4), m["hazard"], uv=1.0)
    block(c, (0, 0, low + 1.45), (3.0, 3.0, 2.9), (2, 2, 1), m["armor"])
    block(c, (0, 0, (low + 2.9 - 0.2) / 2), (0.9, 0.5, -(low + 2.9) - 0.2), (1, 1, 4), m["armor"])
    k.prop("sumo_na_claw", "Prize claw", v, c, ground="metal", friction=0.4)


def lift():
    """The coin lift, its top at the origin. Deeper than it goes up, so no car gets under it"""
    v, c = Mesh(), Mesh()
    neon.ride(k, v, c, LIFT, 3.2, cell=2.4)
    for i in range(2):
        neon.arrow(k, v, 0, -1.4 + 2.2 * i, 0, 90, 1.6)
    looks.annulus(v, 1.25, 1.45, -0.03, 0.012, m["amber"], n=28, matrix=T((0, -2.4, 0)))
    for q in (-1, 1):
        paint(v, rect(q * 2.9 - 0.25, q * 2.9 + 0.25, -2.6, 2.6), 0, "hazard")
    x, y = LIFT[0] / 2, LIFT[1] / 2
    for i in range(5):  # stripes on its sides, one sees them when it is up
        v.box((0, -y - 0.02, -0.4 - 0.4 * i), (LIFT[0] - 0.6, 0.04, 0.16), m["amber" if i % 2 == 0 else "dark"])
        for q in (-1, 1):
            v.box((q * (x + 0.02), 0, -0.4 - 0.4 * i), (0.04, LIFT[1] - 0.6, 0.16), m["amber" if i % 2 == 0 else "dark"])
    looks.letters(v, "COIN LIFT", 0.5, 0.03, m["white"], T((0, -y - 0.03, -1.35)))
    k.prop("sumo_na_lift", "Coin lift", v, c, ground="asphalt", friction=0.9)


# ---------------------------------------------------------------- the cabinet

def cabinet():
    v, s, far = Mesh(), Mesh(), Mesh()
    posts = [WALL_FRONT + (WALL_BACK - WALL_FRONT) * i / 8 for i in range(9)]
    for q in (-1, 1):
        x = q * WALL
        # glass and its frame, solid so that a car that flies off bounces down into the gap
        v.box((x, (WALL_FRONT + WALL_BACK) / 2, (WALL_LOW + WALL_HIGH) / 2), (0.08, WALL_BACK - WALL_FRONT, WALL_HIGH - WALL_LOW), m["glass"])
        s.box((x, (WALL_FRONT + WALL_BACK) / 2, (WALL_LOW + WALL_HIGH) / 2), (0.3, WALL_BACK - WALL_FRONT, WALL_HIGH - WALL_LOW), m["dark"])
        far.box((x, (WALL_FRONT + WALL_BACK) / 2, (WALL_LOW + WALL_HIGH) / 2), (0.08, WALL_BACK - WALL_FRONT, WALL_HIGH - WALL_LOW), m["glass"])
        for y in posts:
            rbox(v, (x, y, (WALL_LOW + WALL_HIGH) / 2), (0.7, 0.7, WALL_HIGH - WALL_LOW + 0.6), m["dark"], r=0.12)
            v.box((x - q * 0.36, y, (WALL_LOW + WALL_HIGH) / 2), (0.04, 0.16, WALL_HIGH - WALL_LOW - 1), m["magenta" if posts.index(y) % 2 else "violet"])
            far.box((x, y, (WALL_LOW + WALL_HIGH) / 2), (0.7, 0.7, WALL_HIGH - WALL_LOW + 0.6), m["dark"])
        for z in (WALL_LOW, WALL_HIGH):
            rbox(v, (x, (WALL_FRONT + WALL_BACK) / 2, z), (0.9, WALL_BACK - WALL_FRONT + 0.7, 0.8), m["dark"], r=0.15)
            v.box((x - q * 0.46, (WALL_FRONT + WALL_BACK) / 2, z), (0.04, WALL_BACK - WALL_FRONT, 0.2), m["cyan"])
        for y in (WALL_FRONT + 6, 20.0):  # glyph panels on the glass, on both faces
            for e in (-1, 1):
                neon.signboard(k, v, T((x + e * 0.4, y, 9.5)) @ R(d(90 * e), 4, "Z"), 6.4, 3.4, ("cyan", "magenta")[y > 0])
    # the back wall, the piston housings of the top pusher go through it
    v.box((0, WALL_BACK, (WALL_LOW + WALL_HIGH) / 2), (2 * WALL, 0.08, WALL_HIGH - WALL_LOW), m["glass"])
    s.box((0, WALL_BACK, (WALL_LOW + WALL_HIGH) / 2), (2 * WALL, 0.3, WALL_HIGH - WALL_LOW), m["dark"])
    far.box((0, WALL_BACK, (WALL_LOW + WALL_HIGH) / 2), (2 * WALL, 0.08, WALL_HIGH - WALL_LOW), m["glass"])
    for i in range(9):
        x = -WALL + 2 * WALL * i / 8
        rbox(v, (x, WALL_BACK, (WALL_LOW + WALL_HIGH) / 2), (0.7, 0.7, WALL_HIGH - WALL_LOW + 0.6), m["dark"], r=0.12)
        v.box((x, WALL_BACK - 0.36, (WALL_LOW + WALL_HIGH) / 2), (0.16, 0.04, WALL_HIGH - WALL_LOW - 1), m["violet"])
    for z in (WALL_LOW, WALL_HIGH):
        rbox(v, (0, WALL_BACK, z), (2 * WALL + 0.7, 0.9, 0.8), m["dark"], r=0.15)
    for x in (-6.0, 6.0):
        z = TOP + DOCK + H - 0.6
        v.tube([(x, 46.6, z), (x, 56.0, z)], 0.55, m["steel"], n=12)
        rbox(v, (x, 46.8, z), (1.6, 0.5, 1.6), m["dark"], r=0.12)
        looks.annulus(v, 0.56, 0.66, 0, 0.12, m["cyan"], n=12, matrix=T((x, 47.3, z)) @ R(d(-90), 4, "X"))
        v.tube([(x, 55.5, z), (x, 55.5, WALL_LOW)], 0.4, m["dark"], n=8)
    # the header over the front with its lights and its words
    for mesh in (v, far):
        mesh.box((0, WALL_FRONT, WALL_HIGH + 0.6), (2 * WALL + 1.2, 1.2, 2.4), m["dark"])
    v.box((0, WALL_FRONT - 0.62, WALL_HIGH + 0.6), (2 * WALL, 0.04, 0.16), m["cyan"])
    v.box((0, WALL_FRONT + 0.62, WALL_HIGH + 0.6), (2 * WALL, 0.04, 0.16), m["magenta"])  # and what drivers see of it
    bulbs_along(v, (-WALL + 1, WALL_FRONT + 0.66, WALL_HIGH - 0.2), (WALL - 1, WALL_FRONT + 0.66, WALL_HIGH - 0.2), 2.4, [m["white"], m["cyan"]], r=0.14)
    bulbs_along(v, (-WALL, WALL_FRONT - 0.66, WALL_HIGH - 0.4), (WALL, WALL_FRONT - 0.66, WALL_HIGH - 0.4), 1.2, [m["amber"], m["white"], m["magenta"]], r=0.14)
    neon.signboard(k, v, T((0, WALL_FRONT - 0.75, WALL_HIGH + 0.9)), 30, 1.6, "amber", "PUSH YOUR LUCK")
    for x in (-27.0, 27.0):
        neon.signboard(k, v, T((x, WALL_FRONT - 0.75, WALL_HIGH + 0.9)), 9, 1.6, "cyan")
    # the gantry the claw hangs from, and its trolley
    for q in (-1, 1):
        v.tube([(-WALL, CLAW[1] + q * 0.7, GANTRY), (WALL, CLAW[1] + q * 0.7, GANTRY)], 0.32, m["orange"], n=8)
        far.tube([(-WALL, CLAW[1] + q * 0.7, GANTRY), (WALL, CLAW[1] + q * 0.7, GANTRY)], 0.32, m["orange"], n=4)
    for i in range(25):
        x = -WALL + 2 * WALL * i / 24
        v.tube([(x, CLAW[1] - 0.7, GANTRY), (x + WALL / 24, CLAW[1] + 0.7, GANTRY)], 0.08, m["steel"], n=4)
    x, y = CLAW
    rbox(v, (x, y, GANTRY + 0.2), (5.6, 2.6, 1.4), m["dark"], r=0.2)
    v.box((x, y - 1.32, GANTRY + 0.2), (4.6, 0.04, 0.3), m["red"])
    for q in (-1, 1):
        rbox(v, (x + q * 2.15, y, (GANTRY + PIVOT) / 2 - 0.4), (0.3, 1.6, GANTRY - PIVOT + 1.6), m["steel"], r=0.08)
        v.ball((x + q * 2.4, y - 0.8, GANTRY + 0.9), 0.26, m["red"], n=10)
        v.tube([(x + q * 2.6, y - 1.0, GANTRY + 0.9), (x + q * 2.6, y - 1.0, GANTRY + 2.6)], 0.06, m["steel"], n=4)
    neon.signboard(k, v, T((x, y - 1.6, GANTRY + 2.3)), 4.4, 1.0, "red", "CLAW")
    # chutes with the coins that fall in, at both front corners outside the glass
    for q in (-1, 1):
        cx = q * (WALL + 2.2)
        cy = WALL_FRONT + 3.0
        v.lathe([(1.5, -5.9), (1.5, 17.1)], m["glass"], n=20, matrix=T((cx, cy, 0)))
        for z in (-6, 0, 6, 12, 17):
            looks.annulus(v, 1.5, 1.75, z - 0.25, z + 0.25, m["dark"], n=20, matrix=T((cx, cy, 0)))
            looks.annulus(v, 1.76, 1.8, z - 0.08, z + 0.08, m["amber"], n=20, matrix=T((cx, cy, 0)))
        far.lathe([(1.7, -6.1), (1.7, 16.9)], m["dark"], n=8, matrix=T((cx, cy, 0)))
        for i in range(7):  # a pile of coins at the bottom
            coin(v, (0, 0, -5.5 + 0.32 * i), 1.15, 0.28, T((cx + 0.1 * sin(i * 2.1), cy + 0.1 * cos(i * 1.7), 0)) @ R(d(5 * sin(i)), 4, "X"), n=16)
        rbox(v, (cx, cy, 17.6), (4.2, 4.2, 1.2), m["dark"], r=0.2)
        neon.signboard(k, v, T((cx, cy - 1.95, 18.9)) @ R(d(0), 4, "Z"), 3.4, 1.0, "green", "COIN")
        for e in (-1, 1):
            v.box((cx - q * 1.6, cy + e * 1.2, 8), (0.8, 0.3, 0.3), m["steel"])
    k.static(A + "Cabinet", v, s, far=far)


def marquee():
    """The landmark at the back over the cabinet: a board with glyphs, three reels and a coin on top"""
    v, far = Mesh(), Mesh()
    x, y, z0, z1 = MARQUEE
    w = 46.0
    for mesh in (v, far):
        mesh.box((x, y, (z0 + z1) / 2), (w, 2.4, z1 - z0), m["dark"])
    for q in (-1, 1):  # posts from the back wall
        v.tube([(q * 19, y, WALL_LOW), (q * 19, y, z0)], 0.6, m["steel"], n=10)
        far.tube([(q * 19, y, WALL_LOW), (q * 19, y, z0)], 0.6, m["steel"], n=4)
        v.tube([(q * 19, y, z0 - 2), (q * 8, WALL_BACK, WALL_HIGH)], 0.25, m["steel"], n=6)
    for e, face in ((-1, 0), (1, 180)):  # both faces: glyphs across the top, a frame of bulbs
        at = T((x, y + e * 1.5, 0)) @ R(d(face), 4, "Z")
        neon.signboard(k, v, at @ T((0, 0, z1 - 2.9)), 40, 3.4, "magenta")
        neon.signboard(k, v, at @ T((0, 0, z0 + 1.8)), 36, 1.6, "cyan", "COIN PUSHER" if e < 0 else None)
        for zz in (z0 + 0.4, z1 - 0.4):
            bulbs_along(v, at @ Vector((-w / 2 + 0.6, 0.23, zz)), at @ Vector((w / 2 - 0.6, 0.23, zz)), 1.0, [m["amber"], m["white"], m["magenta"]], r=0.18)
        for xx in (-w / 2 + 0.4, w / 2 - 0.4):
            bulbs_along(v, at @ Vector((xx, 0.23, z0 + 1.2)), at @ Vector((xx, 0.23, z1 - 1.2)), 1.0, [m["white"], m["amber"]], r=0.18)
    # the window of the reels, in front
    rbox(v, (x, y - 1.3, z0 + 6.2), (32, 0.6, 5.4), m["black"], r=0.15)
    for xx, _ in REELS:
        rbox(v, (xx, y - 1.75, z0 + 6.2), (7.4, 0.4, 5.0), m["steel"], r=0.12)
        rbox(v, (xx, y - 1.6, z0 + 6.2), (6.8, 0.3, 4.4), m["black"], r=0.1)
    for zz in (z0 + 3.4, z0 + 9.0):
        v.box((x, y - 1.95, zz), (31, 0.08, 0.2), m["cyan"])
    rbox(v, (x, y, z1 + 0.5), (8, 3.0, 1.0), m["dark"], r=0.2)  # what the coin turns on
    v.lathe([(0.5, z1 + 1.0), (0.4, z1 + 1.6)], m["chrome"], n=12, matrix=T((x, y, 0)))
    k.static(A + "Marquee", v, far=far)


def reel(name, seed):
    """A drum of ten faces with glyphs along x, for a decor part that rolls"""
    v = Mesh()
    n, r, half = 10, 1.9, 3.1
    for i in range(n):
        a0, a1 = 2 * pi * i / n, 2 * pi * (i + 1) / n
        outer = [(-half, r * cos(a0), r * sin(a0)), (half, r * cos(a0), r * sin(a0)), (half, r * cos(a1), r * sin(a1)), (-half, r * cos(a1), r * sin(a1))]
        inner = [(px, py * 0.85, pz * 0.85) for px, py, pz in outer]
        cu, cv = (i * 3 + seed) % 4 / 4, (i + seed * 2) % 4 / 4
        v.add(outer + inner, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], [m[("sign_amber", "sign_cyan", "sign_magenta", "sign_green")[(i + seed) % 4]]] + [m["black"]] * 5,
              uvs=[[(cu, cv), (cu, cv + 0.25), (cu + 0.25, cv + 0.25), (cu + 0.25, cv)]] + [[(0, 0)] * 4] * 5)
    for e in (-1, 1):
        v.lathe([(r * 0.98, -0.1), (r * 0.98, 0.1)], m["chrome"], n=20, matrix=T((e * half, 0, 0)) @ R(d(90), 4, "Y"))
    k.decor(A + name, v)


def big_coin():
    """Stands on top of the marquee and spins"""
    v = Mesh()
    coin(v, (0, 0, 0), 5.0, 0.9, R(d(90), 4, "X"), n=48)
    looks.annulus(v, 5.05, 5.35, -0.3, 0.3, m["amber"], n=48, matrix=R(d(90), 4, "X"))
    k.decor(A + "BigCoin", v)


def chute_coin():
    v = Mesh()
    coin(v, (0, 0, 0), 1.15, 0.28, R(d(90), 4, "X"), n=24)
    k.decor(A + "ChuteCoin", v)


def beacon():
    v = Mesh()
    v.lathe([(0.9, -0.4), (0.9, 0.0), (0.8, 0.2)], m["dark"], n=16)
    v.lathe([(0.75, 0.2), (0.75, 0.9), (0.5, 1.4), (0.05, 1.55)], m["holo_amber"], n=16)
    v.box((0.25, 0, 0.75), (0.5, 0.9, 0.7), m["amber"])
    v.box((-0.2, 0, 0.75), (0.1, 0.8, 0.6), m["white"])
    k.decor(A + "Beacon", v)


def mirror_ball():
    v = Mesh()
    v.tube([(0, 0, 1.6), (0, 0, 4.6)], 0.05, m["steel"], n=4)
    v.ball((0, 0, 0), 1.5, m["chrome"], n=14)
    for i in range(14):  # spots of light on it
        a, b = 2 * pi * i / 14, (i % 5 - 2) * 0.32
        v.box((1.48 * cos(b) * cos(a), 1.48 * cos(b) * sin(a), 1.48 * sin(b)), (0.18, 0.18, 0.18), m[("cyan", "magenta", "amber", "white")[i % 4]])
    k.decor(A + "MirrorBall", v)


def flyers():
    v, far = Mesh(), Mesh()
    for i, (r, z) in enumerate(((104, 0), (108, 6), (102, 3), (106, -4), (105, 9))):
        a = d(72 * i + 17 * (i % 2))
        at = T((r * cos(a), r * sin(a), z)) @ R(a + pi / 2, 4, "Z")
        far.box((0, 0, 0), (5, 2.2, 1.0), m["rose"], matrix=at)
        sub = Mesh()
        neon.flyer(k, sub, ("rose", "teal", "orange")[i % 3], ("cyan", "magenta")[i % 2])
        sub.bm.verts.index_update()
        v.add([at @ vert.co for vert in sub.bm.verts], [[q.index for q in f.verts] for f in sub.bm.faces], [sub.materials[f.material_index] for f in sub.bm.faces])
    k.decor(A + "Flyers", v, far=far)


def drone():
    v = Mesh()
    v.ball((0, 0, 0), 0.6, m["armor"], n=12, scale=(1.3, 1, 0.7))
    v.box((0.7, 0, 0), (0.2, 0.7, 0.16), m["cyan"])
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        v.tube([(0, 0, 0.1), (x * 0.95, y * 0.95, 0.3)], 0.07, m["dark"], n=5)
        looks.annulus(v, 0.4, 0.55, 0.22, 0.36, m["dark"], n=14, matrix=T((x * 0.95, y * 0.95, 0)))
        v.lathe([(0.38, 0.27), (0.38, 0.3)], m["holo_cyan"], n=12, matrix=T((x * 0.95, y * 0.95, 0)))
    v.tube([(0, 0, -0.4), (0, 0, -1.0)], 0.04, m["rubber"], n=4)
    coin(v, (0, 0, -1.9), 0.9, 0.2, R(d(90), 4, "X"), n=16)
    k.decor(A + "Drone", v)


# ---------------------------------------------------------------- dressing: on brackets outside the edges, and coins

def ticket_machine(v, s, x, y, turn, z):
    """A machine on a bracket outside an edge, its screen to the floor (turn: where that is)"""
    at = T((x, y, z)) @ R(d(turn), 4, "Z")
    s.box((0, 0, 1.0), (1.4, 2.6, 3.2), m["dark"], matrix=at)
    rbox(v, (0, 0, 1.0), (1.4, 2.6, 3.2), m["teal"], r=0.15, matrix=at)
    v.box((0.71, 0, 1.6), (0.04, 2.0, 1.2), m["sign_cyan"], matrix=at, uv=1.6)
    v.box((0.72, 0, 0.6), (0.04, 1.0, 0.12), m["amber"], matrix=at)
    rbox(v, (0.2, 0, 2.75), (1.8, 2.9, 0.3), m["dark"], r=0.1, matrix=at)
    v.ball((0.2, 0, 3.1), 0.3, m["red"], n=10, matrix=at)
    v.box((-0.2, 0, -0.75), (1.8, 2.2, 0.3), m["steel"], matrix=at)
    for e in (-1, 1):
        v.tube([(-0.6, e * 0.9, -0.8), (-1.2, e * 0.9, -2.4)], 0.1, m["steel"], n=6, matrix=at)


def coin_stack(v, s, x, y, z, count, r=1.3):
    for i in range(count):
        coin(v, (x + 0.08 * sin(i * 2.3), y + 0.08 * cos(i * 1.9), z + 0.3 * i + 0.15), r, 0.28, n=20)
    s.lathe([(r, z - 0.6), (r, z + 0.3 * count)], m["gold"], n=10, matrix=T((x, y, 0)))
    v.box((x, y, z - 0.33), (2 * r + 0.6, 2 * r + 0.6, 0.6), m["dark"])
    v.tube([(x, y, z - 0.6), (x, y, z - 3.0)], 0.2, m["steel"], n=6)


def lamp(v, s, x, y, turn, z, color):
    """A prize light on a pole, on a bracket outside an edge, turn: where the floor is"""
    at = T((x, y, z)) @ R(d(turn), 4, "Z")
    v.box((0.25, 0, -0.7), (0.9, 0.5, 0.4), m["dark"], matrix=at)
    v.tube([(0, 0, -1.0), (0, 0, 5.4)], [0.16, 0.12], m["steel"], n=6, matrix=at)
    v.ball((0, 0, 5.8), 0.55, m[color], n=12, matrix=at)
    looks.annulus(v, 0.6, 0.7, -0.05, 0.05, m["dark"], n=12, matrix=at @ T((0, 0, 5.8)))
    s.box((0, 0, 2.2), (0.3, 0.3, 6.2), m["dark"], matrix=at)


def dressing():
    v, s = Mesh(), Mesh()
    for q in (-1, 1):  # giant coins on the back corners of the cabinet
        coin(v, (0, 0, 0), 2.6, 0.55, T((q * WALL, WALL_BACK, WALL_HIGH + 3.0)) @ R(d(45 * q), 4, "Z") @ R(d(90), 4, "X"), n=32)
    for q in (-1, 1):
        ticket_machine(v, s, q * (LANE[1] + 0.75), -19.0, 90 + 90 * q, FRONT)
        ticket_machine(v, s, q * (LANE[1] + 0.75), 34.0, 90 + 90 * q, TOP)
        coin_stack(v, s, q * (LANE[1] + 1.4), (LANDING[0] + LANDING[1]) / 2, MID, 6)
        for x, y, turn, z, color in ((q * (CORE + 0.6), -4.0, 90 + 90 * q, FRONT, "magenta"), (q * (CORE + 0.6), 18.0, 90 + 90 * q, MID, "cyan"),
                                     (q * 15.0, BACK + 0.6, -90, TOP, "amber"), (q * (LANE[1] + 0.6), -25.0, 90 + 90 * q, FRONT, "cyan")):
            lamp(v, s, x, y, turn, z, color)
    k.static(A + "Dressing", v, s)


# ---------------------------------------------------------------- below and around

def below():
    """The body of the machine under the shelves: gears, a hopper that coins fall out of, the engines that keep it in the air"""
    v, far = Mesh(), Mesh()
    rings = [(20.4, -25.5, 37.5, -2.7), (19.0, -23.5, 35.5, -6.0), (13.0, -14.0, 26.0, -10.0)]
    hull = [[(sx * w, y0 if sy < 0 else y1, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, y0, y1, z in rings]
    v.loft(hull, m["dark"])
    far.loft(hull, m["dark"])
    for w, y0, y1, z in rings[:2]:
        for sx in (-1, 1):
            v.box((sx * (w + 0.02), (y0 + y1) / 2, z - 0.5), (0.06, y1 - y0 - 1, 0.25), m["cyan"])
    for q in (-1, 1):  # gears in the sides
        for y, r, teeth in ((-14.0, 3.2, 16), (-6.0, 2.2, 12), (6.0, 3.6, 18), (20.0, 2.6, 14)):
            looks.cog(v, 0.6, r * 0.82, r, teeth, -0.3, 0.3, m["steel"], m["dark"], matrix=T((q * 19.6, y, -5.0)) @ R(d(90), 4, "Y"))
            v.tube([(q * 19.2, y, -5.0), (q * 20.1, y, -5.0)], 0.5, m["orange"], n=8)
    # the hopper under it
    v.lathe([(1.5, -17.0), (3.0, -15.5), (8.0, -11.0), (8.5, -10.0)], [m[q] for q in ("dark", "steel", "dark", "dark", "dark")], n=24, matrix=T((0, 6, 0)))
    looks.annulus(v, 8.0, 8.6, -10.4, -10.1, m["amber"], n=24, matrix=T((0, 6, 0)))
    for i in range(9):  # and what falls out of it
        coin(v, (0, 0, 0), 1.0, 0.24, T((0.5 * sin(2.1 * i), 6 + 0.5 * cos(1.7 * i), -18.4 - 1.5 * i)) @ R(d(47 * i), 4, "X") @ R(d(31 * i), 4, "Y"), n=14)
    for i in range(6):  # lines of light across its flat bottom, which is at -10
        if abs(i - 2.5) > 1:
            v.box((-10 + 4 * i, 6, -10.02), (0.2, 34 if abs(i - 2.5) > 2 else 36, 0.06), m["violet" if i % 2 else "magenta"])
    for x, y in ((-15, -21), (15, -21), (-15, 33), (15, 33), (0, -18)):  # engines, glowing
        v.lathe([(1.2, -9.5), (2.2, -8.6), (2.4, -6.0), (1.6, -4.8)], [m[q] for q in ("dark", "steel", "dark", "dark", "dark")], n=14, matrix=T((x, y, 0)))
        v.lathe([(0.2, -13.5), (1.8, -9.6)], m["holo_cyan"], n=14, matrix=T((x, y, 0)))
        looks.annulus(v, 2.25, 2.5, -7.6, -7.3, m["magenta"], n=14, matrix=T((x, y, 0)))
    for q in (-1, 1):  # cables that hang from the shelves along its sides
        for i in range(4):
            y = -22.0 + 14 * i
            looks.rope(v, (q * 20.6, y, -2.4), (q * 20.6, y + 13, -2.4), 2.6 + 0.5 * (i % 2), 0.1, m["rubber"], n=5)
            looks.rope(v, (q * 20.8, y + 1, -2.4), (q * 20.8, y + 11, -2.4), 3.6, 0.07, m[("rose", "teal")[i % 2]], n=5)
    for q in (-1, 1):  # what holds the lanes, from the hull
        for y in (-19.0, 9.0, 34.0):
            v.tube([(q * 19.0, y, -6.0), (q * RAMP_X, y, (FRONT if y < 0 else MID if y < 20 else TOP) - 2.8)], 0.35, m["steel"], n=6)
    k.static(A + "Below", v, far=far)


def city():
    v, far = Mesh(), Mesh()
    for i, (x, y, w, t, high, crown) in enumerate(((-116, 52, 17, 20, 60, "magenta"), (-104, -78, 18, 18, 40, "cyan"), (-46, 136, 24, 16, 64, "violet"),
                                                   (52, 132, 18, 16, 48, "cyan"), (116, 50, 18, 22, 62, "magenta"), (110, -70, 16, 16, 44, "violet"))):
        neon.tower(k, v, far, x, y, w, t, -33, high, crown, 2 + i % 2)
    neon.signboard(k, v, T((-46, 127.5, 22)), 5, 25, "cyan")
    neon.signboard(k, v, T((-107, 52, 24)) @ R(d(90), 4, "Z"), 5, 25, "amber")
    neon.signboard(k, v, T((106.6, 50, 26)) @ R(d(-90), 4, "Z"), 6, 24, "magenta")
    neon.signboard(k, v, T((52, 123.5, 18)), 14, 5, "green", "PRIZES")
    k.static(A + "City", v, far=far)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=15)
    for name in ("Floor", "Dressing", "Cabinet"):
        a.put(A + name, 0, 0)
    for name in ("Below", "Marquee", "City"):
        a.put(A + name, 0, 0, solid=False)
    for x, y, facing, z in ((-RAMP_X, -16, 90, FRONT), (RAMP_X, -16, 90, FRONT), (-RAMP_X, -22.5, 0, FRONT), (RAMP_X, -22.5, 180, FRONT),
                            (-15, -12, 0, FRONT), (15, -12, 180, FRONT), (-17, -20, 0, FRONT), (17, -20, 180, FRONT), (-6, -6.5, 180, FRONT), (6, -6.5, 0, FRONT),
                            (-16, 19, -90, MID), (-16, 8, 180, MID), (-16, 26, 90, TOP), (16, 26, 90, TOP)):
        a.spawn(x, y, facing, z)
    for x, y, z in ((-16, 32, TOP), (12, 26, TOP), (RAMP_X, 34, TOP), (-RAMP_X, 34, TOP), (CLAW[0], 18.5, MID), (RAMP_X, 9, MID), (-RAMP_X, 9, MID), (-12, 7, MID),
                    (-14, -9.5, FRONT), (14, -9.5, FRONT), (-RAMP_X, -19.5, FRONT), (RAMP_X, -19.5, FRONT)):
        a.goal(x, y, z)
    soft = {name: tuple(0.45 + 0.55 * q for q in COLORS[name]) for name in COLORS}
    white, cyan, amber, magenta = soft["white"], soft["cyan"], soft["amber"], soft["magenta"]
    for x, y, z, color, bright in ((0, 30, TOP + 12, white, 10), (-17, 33, TOP + 11, cyan, 9), (17, 33, TOP + 11, magenta, 9), (0, 8, MID + 11, white, 10),
                                   (-16, 12, MID + 10, cyan, 9), (CLAW[0], CLAW[1] + 4, MID + 9.5, white, 9), (-RAMP_X, 9, MID + 11, amber, 9), (RAMP_X, 9, MID + 11, cyan, 9),
                                   (0, -9, 12, white, 10), (-15, -16, 12, cyan, 9), (15, -16, 12, amber, 9), (0, -27, 11, magenta, 10),
                                   (-RAMP_X, -19, 12, white, 9), (RAMP_X, -19, 12, white, 9), (0, 44, 22, magenta, 10), (0, -45, 16, cyan, 12)):
        a.light(x, y, z, color, bright, 40)
    return a


floor()
cabinet()
marquee()
dressing()
below()
city()
pusher("sumo_na_toppusher", "Top pusher", TOP_PUSH[1], True)
pusher("sumo_na_midpusher", "Middle pusher", MID_PUSH[1], False, "asphalt_wet", 0.5)  # slippery: who sits up there is easily shoved off
wheel()
claw()
lift()
for i, (_, speed) in enumerate(REELS):
    reel("Reel" + "ABC"[i], i)
big_coin()
chute_coin()
beacon()
mirror_ball()
flyers()
drone()

wait, move = 2.5, 4.5
print(f"pushers: {TRAVEL / 2 * pi / move:.2f} m/s, {TRAVEL / 2 * (pi / move) ** 2:.2f} m/s2, every {2 * (wait + move):g} s")
SWING, BACK_SWING, WINDUP = (45, -35), 8.5, 6
beat = dict(wait=4.0, warn=1.2, out=2.4, hold=0.8, back=BACK_SWING)
print(f"claw: {radians(SWING[0] - SWING[1] + WINDUP) / 2 * pi / beat['out'] * CLAW_L:.1f} m/s, back {radians(SWING[0] - SWING[1]) / 2 * pi / BACK_SWING * CLAW_L:.1f} m/s")
lift_move = 3.0
print(f"lift: {MID / 2 * pi / lift_move:.2f} m/s")
w = kit.world
parts = [
    dict(type="slide", model="sumo_na_toppusher", position=w(0, TOP_PUSH[0] + TRAVEL + TOP_PUSH[1] / 2, TOP + DOCK + H), heading=270, travel=TRAVEL, wait=wait, move=move, phase=0,
         deck=True, reach=12),
    dict(type="slide", model="sumo_na_midpusher", position=w(0, MID_PUSH[0] + TRAVEL + MID_PUSH[1] / 2, MID + DOCK + H), heading=270, travel=TRAVEL, wait=wait, move=move, phase=wait + move,
         deck=True, reach=14),
    dict(type="turntable", model="sumo_na_wheel", position=w(*WHEEL, FRONT), startAngle=0, speedStart=0.25, speedEnd=0.4, speedUpTime=120, reach=10, deck=True),
    dict(type="snap", model="sumo_na_claw", position=w(*CLAW, PIVOT), heading=0, **{"from": SWING[0], "to": SWING[1]}, windup=WINDUP, phase=0,
         warnSound="alarm", hitSound="punch", reach=12, **beat),
    dict(type="lift", model="sumo_na_lift", position=w(*LIFT_AT, FRONT), travel=MID - FRONT, wait=3.5, move=lift_move, phase=0, reach=6)]
d_ = kit.decor
for i, (x, speed) in enumerate(REELS):
    parts.append(d_(A + "Reel" + "ABC"[i], type="roll", position=w(x, MARQUEE[1] - 1.6, MARQUEE[2] + 6.2), heading=0, startAngle=30 * i, speedStart=speed, speedEnd=speed, speedUpTime=60))
parts.append(d_(A + "BigCoin", type="turntable", position=w(MARQUEE[0], MARQUEE[1], MARQUEE[3] + 7.0), startAngle=0, speedStart=0.9, speedEnd=0.9, speedUpTime=60))
for q in (-1, 1):
    for i, z in enumerate((4.0, 11.0)):
        parts.append(d_(A + "ChuteCoin", type="turntable", position=w(q * (WALL + 2.2), WALL_FRONT + 3.0, z), startAngle=40 * i, speedStart=q * (1.1 + 0.3 * i), speedEnd=q * (1.1 + 0.3 * i), speedUpTime=60))
    parts.append(d_(A + "Beacon", type="turntable", position=w(q * WALL, WALL_FRONT, WALL_HIGH + 1.8), startAngle=90 * (q > 0), speedStart=1.5, speedEnd=1.5, speedUpTime=60))
parts.append(d_(A + "MirrorBall", type="turntable", position=w(WHEEL[0], WALL_FRONT + 1.0, WALL_HIGH - 4.0), startAngle=0, speedStart=0.5, speedEnd=0.5, speedUpTime=60))
for z, speed, angle in ((40, 0.09, 0), (54, -0.11, 40)):
    parts.append(d_(A + "Flyers", type="turntable", position=w(0, 6, z), startAngle=angle, speedStart=speed, speedEnd=speed, speedUpTime=60))
for x, y, z, heading, travel, move_ in ((-48, -30, 16, 90, 60, 13), (48, 55, 22, 270, 60, 13)):
    parts.append(d_(A + "Drone", type="slide", position=w(x, y, z), heading=heading, travel=travel, wait=2.5, move=move_, phase=0))
k.save(arena(), parts, safezone=45, environment={"theme": "night", "time": 0.5, "fog": 0.004, "clouds": 0.4})
