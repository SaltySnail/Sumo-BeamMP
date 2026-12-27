"""Makes the arena Equalizer: tiny cars on a gigantic hi-fi at night, where the bars of the spectrum analyser are what you drive over.

Run from the repo root: blender -b --factory-startup --python tools/moving/equalizer.py

    W / / / / N N / / / / E      W  west deck, the mixing desk, floor at 0      B  bars of the analyser: the first of each side waits
    W                     E      I  island, a speaker cabinet, floor at 2           at 0.5 below the floor it joins, the second at 1.5,
    W         I I         E      E  east deck, the amplifier, floor at 4            and both rise to the next floor. A wave runs from
    W  B  B   I I   B  B  E      N  north and south monitors, floor at 2            west to east, one bar after the other
                                 the south one is split, O is the tape reel between its halves
    W         I I         E      /  ramps of 7 m wide, the way around that always works
    W                     E      Everything else is open. The island is only reached over the bars.
    W / / / / NON / / / / E      Behind the west deck a record player, behind the east deck the speakers, north the VU meters.
Seven moving parts: the four bars, and one obstacle on three of the sides. North is the way without any.
    west   the tonearm (snap): drops its needle on the middle of the mixing desk, whoever is under it is out
    east   the subwoofer (punch): booms over the amplifier in time with the bars, every second time while the bar beside it is down
    south  the tape reel (roll): a drum to cross along its axis while it turns away under the wheels
"""
import sys
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, cloud, noise, rbox, revolve, tint  # noqa: E402

A = "Equalizer_"
k = kit.Kit("Equalizer")
WEST, MIDDLE, EAST = 0.0, 2.0, 4.0  # m, the floors
BAR, BAR_DEEP = (10.8, 14.4), 5.0  # m, a bar along x and y, and its height
GAP, BETWEEN, HOLE = 0.05, 0.15, 0.3  # m between a bar and a floor, so little that no wheel feels it, between two bars, and between the reel and the floors
PIT, STEP = 1.5, 0.5  # m below the lower floor of its pair: the second bar of a side, and the first, low enough to drive on while it waits
WAIT, MOVE, LAG, ISLAND_LAG = 3.0, 3.5, 2.0, 4.0  # s; LAG: how much later the next bar to the east does the same
ISLAND = 10.0  # m, half its size
DECK = ISLAND + 2 * BAR[0] + 2 * GAP + BETWEEN  # m, where the decks begin
DECK_W, DECK_Y = 10.0, 30.0  # m wide, and from -30 to 30
ROAD, ROAD_W = 25.0, 7.0  # m, y of the monitors and ramps, and how wide the ramps are
BOTTOM = -8.5  # m, how far the floors reach down: a car that falls between the bars never gets under them
BANDS = ("bass", "low", "mid", "high")
REEL_R, REEL = 5.0, 4.2  # m, the radius of the tape reel and half its length
PAD = REEL + HOLE  # m, where the halves of the south monitor begin
CONE_R, CONE_UP = 2.6, 0.35  # m, the subwoofer and how far it stays above the deck
CONE_X, CONE_Z = DECK + DECK_W + 0.5, EAST + CONE_UP + CONE_R  # its front at rest
CONE_TRAVEL, SHAFT = 8.2, 9.0  # m; the shaft stays in the cabinet
CABINET = (DECK + DECK_W + 1.1, DECK + DECK_W + 11.9)  # m, from and to along x
ARM, ARM_X, ARM_Z = 9.5, -DECK - DECK_W - 4.5, 3.2  # m from the hinge to the needle, and where the hinge is


def d(v):
    return radians(v)


def bars():
    """x, lowest top, highest top and seconds behind the first bar, from west to east"""
    found = []
    for i in range(4):
        n, east = i % 2, i > 1
        x = (ISLAND if east else -DECK) + GAP + BAR[0] / 2 + n * (BAR[0] + BETWEEN)
        found.append((x, (MIDDLE if east else WEST) - (PIT if n else STEP), EAST if east else MIDDLE, i * LAG + (ISLAND_LAG - LAG if east else 0)))
    return found


# ---------------------------------------------------------------- textures and materials: 8 pictures

def flat(v, steps=48):
    return np.round(np.clip(v, 0, 1) * steps) / steps


def leds():
    """Rows of light segments, green at the bottom, amber, red at the top. Made for the side of a bar, 5 m high and wide"""
    row, col = Y * 20, X * 6
    lit = (np.minimum(row % 1, 1 - row % 1) > 0.12) & (np.minimum(col % 1, 1 - col % 1) > 0.06)
    level = np.floor(row).astype(int)  # 0 is the top row
    color = np.where(level[..., None] < 4, (1.0, 0.1, 0.05), np.where(level[..., None] < 9, (1.0, 0.62, 0.04), (0.15, 1.0, 0.2)))
    glow = 0.82 + 0.18 * np.minimum(row % 1, 1 - row % 1) * 2
    return flat(np.where(lit[..., None], color * glow[..., None], 0.03), 32)


def grille():
    """Perforated metal: round holes in rows that shift"""
    u, v = X * 32, Y * 32
    u = u + (np.floor(v) % 2) * 0.5
    hole = np.hypot(u % 1 - 0.5, v % 1 - 0.5) < 0.3
    return flat(np.where(hole[..., None], 0.02, tint(0.32 + 0.1 * cloud(4), (1, 1, 1))), 24), np.where(hole, 0.0, 1.0)


def cone():
    """A speaker cone made for one picture over the round: paper with rings, the dust cap in the middle"""
    x, y = X * 2 - 1, Y * 2 - 1
    r = np.hypot(x, y)
    rings = 0.5 + 0.5 * np.cos(r * 2 * pi * 9)
    paper = 0.12 + 0.05 * noise(64) + 0.04 * rings
    rgb = tint(paper, (1, 1, 1))
    rgb = np.where((r < 0.28)[..., None], tint(0.2 + 0.25 * (1 - r / 0.28), (1, 1, 1)), rgb)
    rgb = np.where(((r > 0.9) & (r < 0.98))[..., None], tint(0.07 + 0.05 * rings, (1, 1, 1)), rgb)  # the rubber surround
    return flat(rgb, 32)


def ribs():
    """Ribbed rubber: low ridges across"""
    return np.abs(np.sin(pi * Y * 24)) ** 0.5


def knurl():
    return np.clip(1.6 - 2.2 * np.maximum(np.abs((X + Y) * 16 % 1 - 0.5), np.abs((X - Y) * 16 % 1 - 0.5)), 0, 1)


line = noise(3, 256) * 0.6 + noise(7, 128) * 0.4
BRUSH = k.texture("brushed", flat(tint(0.72 + 0.28 * line, (1, 1, 1)), 32))
LEDS = k.texture("leds", leds())
rgb, bump = grille()
GRILLE, GRILLE_NM = k.texture("grille", rgb), k.normal("grille", bump, 1.5)
CONE = k.texture("cone", cone())
RIBS_NM = k.normal("ribs", ribs(), 2.0)
KNURL_NM = k.normal("knurl", knurl(), 3.0)
rgb, _ = looks.planks((0.62, 0.34, 0.16), count=4, worn=0.0)
VENEER = k.texture("veneer", flat(rgb, 64))

alu = k.material("alu", (0.78, 0.8, 0.84), texture=BRUSH, rough=0.3, metal=0.75)
darkalu = k.material("darkalu", (0.16, 0.17, 0.2), texture=BRUSH, rough=0.35, metal=0.7)
chrome = k.material("chrome", (0.9, 0.92, 0.96), rough=0.08, metal=0.95)
knob = k.material("knob", (0.85, 0.86, 0.9), normal=KNURL_NM, rough=0.2, metal=0.9)
rubber = k.material("rubber", (0.03, 0.03, 0.035), normal=RIBS_NM, rough=0.75)
grill = k.material("grill", texture=GRILLE, normal=GRILLE_NM, rough=0.5, metal=0.5)
cone_ = k.material("cone", (0.13, 0.13, 0.14), texture=CONE, normal=RIBS_NM, rough=0.8)
wood = k.material("wood", texture=VENEER, rough=0.35)
black = k.material("black", (0.02, 0.02, 0.025), rough=0.3)
led = k.material("led", texture=LEDS, glowmap=LEDS, rough=0.3, glow=(0.85, 0.85, 0.85))
white = k.material("white", (0.92, 0.92, 0.88), rough=0.35)
vinyl = k.material("vinyl", (0.025, 0.025, 0.03), normal=RIBS_NM, rough=0.15)
label = k.material("label", (0.85, 0.06, 0.12), rough=0.4)
NEON = {"green": (0.1, 1.0, 0.3), "amber": (1.0, 0.6, 0.05), "red": (1.0, 0.12, 0.08), "cyan": (0.1, 0.75, 1.0), "magenta": (1.0, 0.1, 0.7)}
neon = {name: k.material("neon" + name, color, rough=0.3, glow=color) for name, color in NEON.items()}
dial = k.material("dial", (1.0, 0.82, 0.5), rough=0.5, glow=(0.75, 0.5, 0.2))
BAND_NEON = (neon["green"], neon["green"], neon["red"], neon["red"])
BAND_TOP = [k.material("top" + band, (0.05, 0.05, 0.06), normal=RIBS_NM, rough=0.6) for band in BANDS]


# ---------------------------------------------------------------- shapes

UP_X = R(d(90), 4, "Y")
UP_Y = R(d(-90), 4, "X")  # what is made along z then points to +y


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def screws(v, x0, x1, y0, y1, z, every=4.0, inset=0.6):
    """Chrome screw heads around the edge of a panel, nearly flush"""
    for (ax, ay), (bx, by) in zip(rect(x0 + inset, x1 - inset, y0 + inset, y1 - inset), rect(x0 + inset, x1 - inset, y0 + inset, y1 - inset)[1:] +
                                  rect(x0 + inset, x1 - inset, y0 + inset, y1 - inset)[:1]):
        count = max(1, round(hypot(bx - ax, by - ay) / every))
        for i in range(count):
            p = (ax + (bx - ax) * i / count, ay + (by - ay) * i / count)
            v.lathe([(0.16, z), (0.16, z + 0.02), (0.1, z + 0.04)], chrome, n=8, matrix=T((*p, 0)))


def woofer(v, matrix, r):
    """A speaker sunk into a face: chrome ring, rubber surround, the cone going in. Made facing +z at z = 0"""
    looks.revolve(v, [(r * 0.99, -0.05), (r * 1.12, -0.05), (r * 1.12, 0.06), (r * 0.99, 0.09)], chrome, n=40, matrix=matrix)
    looks.revolve(v, [(r * 0.98, 0.0), (r * 0.98, 0.07), (r * 0.3, -r * 0.3), (r * 0.02, -r * 0.25), (r * 0.02, -r * 0.4)],
                  [cone_, cone_, cone_, cone_, cone_], n=40, matrix=matrix, polar=(1, r * 2))
    v.ball((0, 0, -r * 0.27), r * 0.3, black, n=16, scale=(1, 1, 0.55), matrix=matrix)


def neon_line(v, a, b, mat, r=0.08):
    v.tube([a, b], r, mat, n=6)


def slab(c_or_v, x0, x1, y0, y1, z0, z1, mat):
    """A closed block, its top sloped from z0 at x0 to z1 at x1, 0.8 m thick: the ramps"""
    t = 0.8
    verts = [(x0, y0, z0 - t), (x1, y0, z1 - t), (x1, y1, z1 - t), (x0, y1, z0 - t), (x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    c_or_v.add(verts, faces, mat)


# ---------------------------------------------------------------- the stage: decks, island, monitors, ramps

def stage():
    v, c = Mesh(), Mesh()
    west, east = -DECK - DECK_W / 2, DECK + DECK_W / 2
    # the west deck: the mixing desk, green
    looks.plate(v, rect(-DECK - DECK_W, -DECK, -DECK_Y, DECK_Y), WEST, WEST - BOTTOM, alu, darkalu, trim=neon["green"], width=0.3, band=0.25)
    c.box((west, 0, (WEST + BOTTOM) / 2), (DECK_W, 2 * DECK_Y, WEST - BOTTOM), alu)
    screws(v, -DECK - DECK_W, -DECK, -DECK_Y, DECK_Y, WEST)
    for q, r in enumerate((2.6, 2.0, 1.4, 0.8)):  # where the needle lands: a target
        looks.plate(v, looks.circle(r, 40, west, 0), WEST + 0.02 + 0.012 * q, 0.04, (neon["red"], black)[q % 2])
    for y in (-16, -8, 8, 16):  # channel strips: a slot with its scale
        looks.plate(v, rect(west - 0.25, west + 0.25, y - 3.0, y + 3.0), WEST + 0.02, 0.04, black)
        for q in range(7):
            v.box((west + 0.6, y - 2.7 + 0.9 * q, WEST + 0.015), (0.5 if q % 3 else 0.9, 0.06, 0.03), white)
        v.box((west, y - 1.0 + 0.5 * (y % 3), WEST + 0.03), (1.6, 0.6, 0.06), chrome)  # its fader, nearly flush
    # the east deck: the amplifier, red
    looks.plate(v, rect(DECK, DECK + DECK_W, -DECK_Y, DECK_Y), EAST, EAST - BOTTOM, alu, darkalu, trim=neon["red"], width=0.3, band=0.25)
    c.box((east, 0, (EAST + BOTTOM) / 2), (DECK_W, 2 * DECK_Y, EAST - BOTTOM), alu)
    screws(v, DECK, DECK + DECK_W, -DECK_Y, DECK_Y, EAST)
    for q in range(3):  # where the subwoofer strikes: arrows away from it, between two lines
        x = DECK + 2.2 + 2.6 * q
        looks.plate(v, [(x, 0), (x + 1.6, -1.9), (x + 2.6, -1.9), (x + 1.0, 0), (x + 2.6, 1.9), (x + 1.6, 1.9)], EAST + 0.02, 0.04, neon["amber"])
    for s in (-1, 1):
        v.box((east, s * (CONE_R + 0.4), EAST + 0.01), (DECK_W - 1.4, 0.16, 0.04), neon["amber"])
    for y in (-20, 20):
        looks.plate(v, looks.circle(2.6, 40, east, y), EAST + 0.03, 0.06, black)
        looks.letters(v, "VOLUME" if y > 0 else "BASS", 0.7, 0.03, white, T((east, y - 5.4 * (1 if y > 0 else -1), EAST + 0.015)) @ R(d(90), 4, "Z") @ R(d(-90), 4, "X"))
    # the island: a speaker cabinet in veneer, woofers on its open sides
    looks.plate(v, rect(-ISLAND, ISLAND, -ISLAND, ISLAND), MIDDLE, MIDDLE - BOTTOM, wood, darkalu, trim=neon["amber"], width=0.3, band=0.25)
    c.box((0, 0, (MIDDLE + BOTTOM) / 2), (2 * ISLAND, 2 * ISLAND, MIDDLE - BOTTOM), wood)
    looks.annulus(v, 6.3, 7.0, MIDDLE, MIDDLE + 0.03, chrome, n=64)
    looks.annulus(v, 2.2, 2.6, MIDDLE, MIDDLE + 0.03, chrome, n=40)
    looks.letters(v, "SUMO", 1.0, 0.03, white, T((0, 0, MIDDLE + 0.015)) @ R(d(-90), 4, "X"))
    for s in (-1, 1):
        for x in (-5.0, 5.0):
            woofer(v, T((x, s * ISLAND, MIDDLE - 3.8)) @ R(d(-90 * s), 4, "X"), 3.4)
        woofer(v, T((0, s * ISLAND, MIDDLE - 8.0 + 1.2)) @ R(d(-90 * s), 4, "X"), 0.9)
    # the monitors north and south: wedges in grille
    for s in (-1, 1):
        y0, y1 = s * ROAD - 5, s * ROAD + 5
        y0, y1 = min(y0, y1), max(y0, y1)
        for x0, x1 in ((-ISLAND, ISLAND),) if s > 0 else ((-ISLAND, -PAD), (PAD, ISLAND)):
            looks.plate(v, rect(x0, x1, y0, y1), MIDDLE, MIDDLE - BOTTOM + 4, grill, darkalu, trim=neon["cyan"], width=0.3, band=0.25)
            c.box(((x0 + x1) / 2, s * ROAD, (MIDDLE + BOTTOM - 4) / 2), (x1 - x0, 10, MIDDLE - BOTTOM + 4), grill)
        for x in (-7.2, 7.2):
            woofer(v, T((x, s * (ROAD + 5), MIDDLE - 3.4)) @ R(d(-90 * s), 4, "X"), 2.2)
        # the ramps: ribbed rubber between chrome rails
        for side, low, high in ((-1, WEST, MIDDLE), (1, EAST, MIDDLE)):
            x_deck, x_pad = side * DECK, side * ISLAND
            y_lo, y_hi = s * ROAD - ROAD_W / 2, s * ROAD + ROAD_W / 2
            slab(v, x_pad, x_deck, y_lo, y_hi, high, low, rubber) if side > 0 else slab(v, x_deck, x_pad, y_lo, y_hi, low, high, rubber)
            slab(c, x_pad, x_deck, y_lo, y_hi, high, low, rubber) if side > 0 else slab(c, x_deck, x_pad, y_lo, y_hi, low, high, rubber)
            for y in (y_lo, y_hi):
                v.tube([(x_pad, y, high - 0.85), (x_deck, y, low - 0.85)], 0.18, chrome, n=8)
                neon_line(v, (x_pad, y, high - 0.45), (x_deck, y, low - 0.45), neon["magenta"], 0.06)
    # the faces of the decks and the island towards the bars: lit edges, and the analyser's scale on the deck sides
    for x, top, glow in ((-DECK, WEST, neon["green"]), (DECK, EAST, neon["red"]), (-ISLAND, MIDDLE, neon["amber"]), (ISLAND, MIDDLE, neon["amber"])):
        for z in (top - 2.0, top - 4.0, top - 6.0):
            neon_line(v, (x, -DECK_Y if abs(x) > ISLAND else -ISLAND, z), (x, DECK_Y if abs(x) > ISLAND else ISLAND, z), glow, 0.05)
    # knobs on the outer faces of the decks, where nobody drives
    for side, top in ((-1, WEST), (1, EAST)):
        x = side * (DECK + DECK_W)
        for y in (-22, -11, 11, 22):  # not in the middle, there are the tonearm and the subwoofer
            turn = T((x, y, top - 2.6)) @ R(d(90 * side), 4, "Y")
            v.lathe([(1.9, 0.0), (1.9, 0.8), (1.6, 1.15), (0.5, 1.2)], [knob, knob, chrome, chrome, chrome], n=40, matrix=turn)
            v.box((0, 1.0, 1.22), (0.18, 1.2, 0.04), neon["cyan"], matrix=turn)
            c.lathe([(1.9, 0.0), (1.9, 1.2)], knob, n=8, matrix=turn)
    k.static(A + "Stage", v, c)


# ---------------------------------------------------------------- around it, only to look at

def record_player():
    """West, behind the mixing desk: a turntable whose record turns (a decor part, see platter)"""
    v, far = Mesh(), Mesh()
    base = T(RECORD)
    rbox(v, (0, 0, -1.4), (40, 46, 2.8), darkalu, r=0.6, matrix=base)
    v.lathe([(0.5, 0.8), (0.5, 1.6)], chrome, n=16, matrix=base)
    arm = base @ T((14.5, 18.5, 0))
    v.lathe([(2.0, 0.0), (2.0, 1.4), (1.5, 1.8)], [darkalu, chrome, chrome, chrome], n=32, matrix=arm)
    v.tube([(0, 0, 2.6), (-5, -6, 2.8), (-11.5, -12.5, 2.2), (-12.5, -14.5, 1.6)], 0.35, chrome, n=10, matrix=arm)
    rbox(v, (-12.8, -15.0, 1.3), (1.6, 2.6, 0.9), black, r=0.15, matrix=arm)
    v.ball((3.0, 3.0, 2.6), 1.3, chrome, n=16, matrix=arm)
    far.box((0, 0, -1.4), (40, 46, 2.8), darkalu, matrix=base)
    k.static(A + "RecordPlayer", v, far=far)


def cassette():
    """South, behind the tape reel: a compact cassette as big as a house, its hubs turn (decor parts, see hub)"""
    v, far = Mesh(), Mesh()
    panel = T(CASSETTE) @ R(d(-90), 4, "X")  # faces +y, its +y is down
    rbox(v, (0, 0, 0), (40, 25, 3.0), darkalu, r=0.7, matrix=panel)
    far.box((0, 0, 0), (40, 25, 3.0), darkalu, matrix=panel)
    looks.plate(v, looks.rounded((36, 17), 1.0), 1.56, 0.1, white, matrix=panel @ T((0, -2.4, 0)))
    looks.plate(v, looks.rounded((35.9, 3.0), 0.4), 1.6, 0.1, neon["magenta"], matrix=panel @ T((0, -5.4, 0)))
    looks.plate(v, looks.rounded((35.9, 1.2), 0.3), 1.6, 0.1, neon["amber"], matrix=panel @ T((0, -3.0, 0)))
    looks.plate(v, looks.rounded((25, 7.5), 1.2), 1.64, 0.12, black, matrix=panel @ T((0, 1.6, 0)))
    for x, r in ((-HUB, 3.1), (HUB, 2.7)):  # the tape on both sides
        looks.annulus(v, 1.9, r, 1.64, 1.72, vinyl, n=40, matrix=panel @ T((x, 1.6, 0)))
    for x in (-18.4, 18.4):
        for y in (-11, 11):
            v.lathe([(0.6, 1.4), (0.6, 1.6), (0.4, 1.7)], chrome, n=12, matrix=panel @ T((x, y, 0)))
    looks.plate(v, [(-13, 7.4), (13, 7.4), (15, 12.3), (-15, 12.3)], 2.1, 0.8, black, matrix=panel)
    looks.letters(v, "SUMO MIX 90", 2.0, 0.06, black, T((0, CASSETTE[1] + 1.6, CASSETTE[2] + 9.1)) @ R(pi, 4, "Z"))
    back = panel @ R(pi, 4, "Y")
    looks.plate(v, looks.rounded((36, 17), 1.0), 1.56, 0.1, white, matrix=back @ T((0, -2.4, 0)))
    looks.plate(v, looks.rounded((35.9, 5.0), 0.4), 1.6, 0.1, neon["cyan"], matrix=back @ T((0, 1.6, 0)))
    looks.letters(v, "SIDE B", 4.0, 0.06, black, T((0, CASSETTE[1] - 1.58, CASSETTE[2] + 5.6)))
    for x in (-15, 15):
        v.tube([(x, CASSETTE[1], CASSETTE[2] - 12), (x, CASSETTE[1], -18)], 1.0, darkalu, n=10)
    k.static(A + "Cassette", v, far=far)


CASSETTE, HUB = (0, -50, -2), 7.0  # the middle of the cassette, and m from there to a hub


def hub():
    """A hub of the cassette with its six teeth, made along x: a roll turns around that"""
    v = Mesh()
    looks.revolve(v, [(1.25, -0.2), (1.8, -0.2), (1.8, 0.15), (1.25, 0.15)], white, n=32, matrix=UP_X)
    for q in range(6):
        v.box((0, 0, 1.05), (0.34, 0.36, 0.6), white, matrix=R(q * pi / 3, 4, "X"))
    k.decor(A + "Hub", v)


def tower():
    """East: the cabinet the subwoofer comes out of. Hollow, open to the deck"""
    v, c = Mesh(), Mesh()
    x0, x1 = CABINET
    deep, x, hole, wide = x1 - x0, (x0 + x1) / 2, CONE_R + 0.5, 4.3
    low, high = CONE_Z - hole, CONE_Z + hole
    blocks = [((x, 0, (low + BOTTOM) / 2), (deep, 2 * wide, low - BOTTOM)), ((x, 0, high + 0.6), (deep, 2 * wide, 1.2)),
              ((x1 - 0.25, 0, CONE_Z), (0.5, 2 * hole, 2 * hole))]
    blocks += [((x, s * (wide + hole) / 2, CONE_Z), (deep, wide - hole, 2 * hole)) for s in (-1, 1)]
    for center, size in blocks:
        c.box(center, size, wood)
        v.box(center, size, wood if size[0] > 1 else black, uv=5.0)
    front = T((x0 - 0.03, 0, 0)) @ R(d(-90), 4, "Y")  # faces the deck, its +x is up
    looks.annulus(v, CONE_R + 0.06, CONE_R + 0.45, 0.0, 0.06, chrome, n=48, matrix=T((x0 + 0.1, 0, CONE_Z)) @ R(d(-90), 4, "Y"))
    for s in (-1, 1):
        neon_line(v, (x0 - 0.05, s * (wide - 0.15), BOTTOM + 0.3), (x0 - 0.05, s * (wide - 0.15), high + 1.0), neon["red"], 0.08)
        for q in range(5):  # a level meter beside the hole
            v.box((x0 - 0.02, s * (hole + 0.55), low + 0.7 + 1.1 * q), (0.1, 0.5, 0.8), neon["green" if q < 3 else "amber" if q < 4 else "red"])
    neon_line(v, (x0 - 0.05, -wide + 0.15, high + 1.0), (x0 - 0.05, wide - 0.15, high + 1.0), neon["red"], 0.08)
    looks.plate(v, rect(BOTTOM + 0.5, EAST - 1.4, -3.4, 3.4), 0.03, 0.06, grill, matrix=front)
    looks.letters(v, "BOOM", 2.2, 0.2, neon["amber"], T((x0 + 0.6, 0, high + 2.4)) @ R(d(-90), 4, "Z"))
    v.box((x0 + 0.6, 0, high + 1.3), (0.5, 7.4, 0.3), darkalu)
    k.static(A + "Tower", v, c)


def subwoofer():
    """The cone on its shaft: its front at x = 0 and pointing to +x"""
    v, c = Mesh(), Mesh()
    woofer(v, UP_X @ T((0, 0, -0.06)), 2.28)
    looks.revolve(v, [(2.5, -0.95), (CONE_R, -0.95), (CONE_R, -0.02), (2.5, -0.02)], neon["amber"], n=40, matrix=UP_X)
    v.lathe([(2.52, -1.05), (2.52, -0.93)], darkalu, n=40, matrix=UP_X)
    folds = 18  # the bellows around the shaft
    v.lathe([(1.5 if i % 2 else 1.25, -1.0 - SHAFT + (SHAFT - 0.02) * i / folds) for i in range(folds + 1)], rubber, n=24, matrix=UP_X)
    c.lathe([(1.3, -1.02), (CONE_R, -0.95), (CONE_R, 0.0), (1.3, 0.1)], chrome, n=14, matrix=UP_X)
    c.lathe([(1.4, -1.06 - (SHAFT - 0.06) * (4 - i) / 4) for i in range(5)], rubber, n=8, matrix=UP_X)
    k.prop("sumo_eq_woofer", "Equalizer subwoofer", v, c, ground="rubber", friction=0.5)


def arm_post():
    """West: the fork the tonearm hinges in, on a column beside the mixing desk"""
    v, c = Mesh(), Mesh()
    looks.revolve(v, [(0.05, BOTTOM - 2), (2.3, BOTTOM - 2), (2.3, BOTTOM - 1), (1.7, BOTTOM), (1.7, -1.2), (2.0, -1.0), (2.0, -0.5), (0.05, -0.5)], darkalu, n=40, matrix=T((ARM_X, 0, 0)))
    looks.annulus(v, 1.98, 2.08, -0.85, -0.65, neon["red"], n=40, matrix=T((ARM_X, 0, 0)))
    c.box((ARM_X, 0, (BOTTOM - 2 - 0.5) / 2), (3.4, 3.4, -0.5 - BOTTOM + 2), darkalu)
    for s in (-1, 1):
        rbox(v, (ARM_X, s * 1.35, 1.7), (1.3, 0.5, 4.7), darkalu, r=0.12)
        c.box((ARM_X, s * 1.35, 1.7), (1.3, 0.5, 4.7), darkalu)
        v.lathe([(0.5, 0.0), (0.5, 0.25), (0.3, 0.35)], chrome, n=20, matrix=T((ARM_X, s * 1.58, ARM_Z)) @ R(d(-90 * s), 4, "X"))
        v.ball((ARM_X, s * 1.35, 4.25), 0.32, neon["red"], n=12)  # warning lamps
    v.box((ARM_X - 5.0, 0, -7.2), (8.0, 2.4, 1.6), darkalu)  # to the record player
    k.static(A + "ArmPost", v, c)


def tonearm():
    """Its hinge at the origin, the arm along -y, the needle hanging down at its end. It lands flat"""
    v, c = Mesh(), Mesh()
    under = CONE_UP - ARM_Z  # the bottom of the head
    v.tube([(0, 2.9, 0), (0, -2, 0), (0, -5, 0.35), (0, -ARM + 1.2, 0.1)], 0.32, chrome, n=14)
    v.lathe([(0.45, -0.95), (0.45, 0.95)], knob, n=20, matrix=UP_X)
    v.lathe([(0.95, 1.5), (1.05, 1.6), (1.05, 2.8), (0.95, 2.9)], knob, n=32, matrix=UP_Y)  # the counterweight
    v.lathe([(1.07, 2.0), (1.07, 2.2)], neon["amber"], n=32, matrix=UP_Y)
    rbox(v, (0, -ARM, -0.45), (2.3, 3.2, 0.9), black, r=0.12)  # the head
    looks.letters(v, "HI-FI", 0.75, 0.04, neon["amber"], T((0, -ARM, 0.01)) @ R(d(-90), 4, "Z") @ R(d(-90), 4, "X"))
    rbox(v, (0, -ARM, (under + 0.3 - 0.8) / 2), (2.0, 2.8, -0.8 - under - 0.3), label, r=0.12)  # the cartridge
    v.box((0, -ARM, under + 0.3), (2.06, 2.86, 0.1), chrome)
    v.lathe([(0.12, 0.0), (0.7, 0.32)], chrome, n=16, matrix=T((0, -ARM, under)))  # the needle
    for s in (-1, 1):  # the finger lift
        v.tube([(s * 1.1, -ARM - 0.8, -0.4), (s * 1.5, -ARM - 1.2, -0.3), (s * 1.6, -ARM - 1.8, 0.1)], 0.08, chrome, n=8)
    kit.floor_cells(c, (2.2, 3.1), 0.0 - under - 0.05, black, cell=1.6, y=-ARM, top=0.0)
    kit.floor_cells(c, (0.6, ARM - 1.65 + 1.3), 0.6, chrome, cell=2.4, y=(1.3 - ARM + 1.65) / 2, top=0.3)
    kit.floor_cells(c, (1.6, 1.4), 1.6, knob, cell=2.4, y=2.2, top=0.8)
    k.prop("sumo_eq_tonearm", "Equalizer tonearm", v, c, ground="metal", friction=0.4)


def reel():
    """The tape reel along x, its axis at the origin: tape with splices of light, so one sees it turn, between chrome rims"""
    v, c = Mesh(), Mesh()
    v.lathe([(REEL_R - 0.03, -REEL), (REEL_R, -REEL + 0.03), (REEL_R, -REEL + 0.4), (REEL_R, REEL - 0.4), (REEL_R, REEL - 0.03), (REEL_R - 0.03, REEL)],
            [chrome, chrome, vinyl, chrome, chrome, chrome, chrome], n=60, matrix=UP_X)
    for q in range(10):
        v.box((0, 0, REEL_R - 0.03), (2 * REEL - 1.0, 0.5 if q % 5 else 1.0, 0.1), neon["magenta"] if q % 5 else neon["amber"], matrix=R(q * pi / 5, 4, "X"))
    for s in (-1, 1):  # spokes on the faces
        for q in range(3):
            v.box((s * REEL, 0, 2.6), (0.1, 1.6, 3.4), label, matrix=R(q * 2 * pi / 3, 4, "X"))
        v.lathe([(1.0, 0.0), (1.0, 0.12)], chrome, n=24, matrix=T((s * REEL, 0, 0)) @ R(d(90 * s), 4, "Y"))
    kit.drum(c, REEL_R, -REEL, REEL, vinyl, n=40, rings=4)
    k.prop("sumo_eq_reel", "Equalizer tape reel", v, c, ground="asphalt_wet", friction=0.6, rolls=True)
    k.static(A + "Cradle", *kit.cradle(REEL_R, HOLE, rubber, neon["magenta"], length=5.0))


RECORD = (-72, 0, -6)  # the middle of the record player's platter


def platter():
    """The platter with the record, turning around its middle. Strobe dots and a label with a stripe show that it turns"""
    v, far = Mesh(), Mesh()
    v.lathe([(16.5, 0.0), (16.5, 0.6), (16.3, 0.7)], [chrome, chrome, chrome, chrome], n=96)
    looks.revolve(v, [(1.2, 0.7), (16.0, 0.7), (16.0, 0.82), (1.2, 0.82)], vinyl, n=96, polar=(16, 2.0))
    v.lathe([(5.2, 0.81), (5.2, 0.86)], label, n=48)
    v.box((0, 0, 0.875), (9.6, 1.1, 0.03), neon["amber"])
    for q in range(48):  # the strobe dots on the platter's edge
        a = 2 * pi * q / 48
        v.box((0, 0, 0), (0.12, 0.5, 0.25), neon["cyan"] if q % 2 else chrome, matrix=T((16.55 * cos(a), 16.55 * sin(a), 0.35)) @ R(a, 4, "Z"))
    far.lathe([(16.5, 0.0), (16.5, 0.82)], vinyl, n=24)
    k.decor(A + "Platter", v, far=far)


def needle():
    """The needle of a VU meter, standing up from its pivot: a decor part that swings in the plane of the panel"""
    v = Mesh()
    v.tube([(0, 0, 0), (0, 0, 7.4)], 0.07, black, n=4)
    v.ball((0, 0, 0), 0.35, black, n=8)
    k.decor(A + "Needle", v)


def speakers():
    """East, behind the amplifier: two stacks of cabinets, woofers and horns"""
    v, far = Mesh(), Mesh()
    for y in (-20, 20):
        x = DECK + DECK_W + 16
        for i, (high, wide, kind) in enumerate(((10, 14, "woofer"), (8, 12, "woofer"), (4.5, 10, "horn"))):
            z = -14 + sum(h for h, _, _ in ((10, 14, ""), (8, 12, ""), (4.5, 10, ""))[:i])
            rbox(v, (x, y, z + high / 2), (8, wide, high), black, r=0.4)
            far.box((x, y, z + high / 2), (8, wide, high), black)
            front = T((x - 4.01, y, z + high / 2)) @ R(d(-90), 4, "Y")
            looks.plate(v, rect(-high / 2 + 0.4, high / 2 - 0.4, -wide / 2 + 0.4, wide / 2 - 0.4), 0.02, 0.04, grill, matrix=front)
            if kind == "woofer":
                woofer(v, T((x - 4.05, y, z + high / 2)) @ R(d(-90), 4, "Y"), high * 0.38)
            else:
                for s in (-1, 1):
                    v.loft([[(x - 4.0 - depth, y + s * 2.4 + w * cos(d(a)) * 1.6, z + high / 2 + w * sin(d(a))) for a in range(0, 360, 30)]
                            for depth, w in ((-0.5, 0.6), (0.06, 1.8))], chrome)
                    v.loft([[(x - 4.0 - depth, y + s * 2.4 + w * cos(d(a)) * 1.6, z + high / 2 + w * sin(d(a))) for a in range(0, 360, 30)]
                            for depth, w in ((0.0, 1.5), (0.09, 1.5))], black)  # its mouth
            neon_line(v, (x - 4.1, y - wide / 2, z + 0.1), (x - 4.1, y + wide / 2, z + 0.1), neon["magenta"], 0.07)
    k.static(A + "Speakers", v, far=far)


def vu_meters():
    """North, behind the monitor: a panel with two big lit VU meters"""
    v, far = Mesh(), Mesh()
    y = ROAD + 22
    panel = T((0, y, 6)) @ R(d(90), 4, "X")  # faces -y
    rbox(v, (0, 0, 0), (42, 18, 2.0), darkalu, r=0.5, matrix=panel)
    far.box((0, 0, 0), (42, 18, 2.0), darkalu, matrix=panel)
    for x in (-10.5, 10.5):
        meter = panel @ T((x, 0, 1.0))
        looks.plate(v, looks.rounded((17, 12), 1.0), 0.1, 0.1, dial, matrix=meter)
        for q in range(11):  # the scale, red at the end
            a = d(140 - 10 * q)
            v.box((0, 0, 0.12), (0.9, 0.14, 0.04), neon["red"] if q > 7 else black, matrix=meter @ T((7.0 * cos(a), 7.0 * sin(a) - 6.0, 0)) @ R(a, 4, "Z"))
        looks.letters(v, "VU", 1.0, 0.04, black, meter @ T((0, -1.4, 0.13)) @ R(d(-90), 4, "X"))
    for x in (-21.6, 21.6):
        neon_line(v, (x, y - 1.1, -3), (x, y - 1.1, 15), neon["cyan"], 0.1)
    v.tube([(-20, y + 0.5, -3.0), (-20, y + 0.5, -18)], 1.0, darkalu, n=10)
    v.tube([(20, y + 0.5, -3.0), (20, y + 0.5, -18)], 1.0, darkalu, n=10)
    k.static(A + "Meters", v, far=far)


# ---------------------------------------------------------------- the bars

def bar(i):
    """A column of the analyser with its top at z = 0: lit segments on its sides, ribbed rubber on top, a neon edge"""
    v, c = Mesh(), Mesh()
    hx, hy = BAR[0] / 2, BAR[1] / 2
    v.box((0, 0, -BAR_DEEP / 2 - 0.08), (BAR[0], BAR[1], BAR_DEEP - 0.16), led, uv=BAR_DEEP)
    looks.plate(v, rect(-hx, hx, -hy, hy), 0.0, 0.16, BAND_TOP[i], darkalu, trim=BAND_NEON[i], width=0.25, band=0.12)
    for s in (-1, 1):  # the band it shows, on its top
        looks.letters(v, BANDS[i].upper(), 1.1, 0.03, white, T((0, s * (hy - 1.4), 0.015)) @ R(d(0 if s < 0 else 180), 4, "Z") @ R(d(-90), 4, "X"))
    kit.floor_cells(c, BAR, BAR_DEEP, BAND_TOP[i], cell=2.4)
    k.prop("sumo_eq_" + BANDS[i], f"Equalizer bar, {BANDS[i]}", v, c, ground="asphalt", friction=0.9)


# ---------------------------------------------------------------- the arena

def ramp(x):
    """The height of the ramps at x"""
    return MIDDLE + (abs(x) - ISLAND) / (DECK - ISLAND) * ((WEST if x < 0 else EAST) - MIDDLE)


def arena():
    a = k.arena(deep=16)
    a.put(A + "Stage", 0, 0)
    a.put(A + "Tower", 0, 0)
    a.put(A + "ArmPost", 0, 0)
    for s in (-1, 1):
        a.put(A + "Cradle", s * PAD, -ROAD, MIDDLE, turn=90 - 90 * s)
    for name in ("RecordPlayer", "Speakers", "Meters", "Cassette"):
        a.put(A + name, 0, 0, solid=False)
    deck = DECK + DECK_W / 2
    green, red, amber, white_, cyan = NEON["green"], NEON["red"], NEON["amber"], (1.0, 0.93, 0.84), NEON["cyan"]
    for s in (-1, 1):
        for x, up in ((-deck, WEST), (deck, EAST)):
            for y in (13, 19, 26):
                a.spawn(x, s * y, -90 * s, up)
            a.light(x, 20 * s, up + 13, green if x < 0 else red, 10, 40)
            a.light(x * 0.55, ROAD * s, 15, white_, 9, 40)
        for side in (-1, 1):  # north on the monitor, south on the ramps: there the cradles of the reel fill it
            if s > 0:
                a.spawn(side * 7.6, ROAD, 180 if side < 0 else 0, MIDDLE)
            else:
                a.spawn(side * 16, -ROAD, 90 - 90 * side, ramp(side * 16) + 0.1)
        a.light(0, 15 * s, MIDDLE + 13, amber, 10, 40)
        a.light(-21.4 * s, 0, 15, white_, 11, 40)  # above the bars
        a.light(21.4, 14 * s, -8, red, 9, 36)  # on their sides
        a.light(-21.4, 14 * s, -8, green, 9, 36)
    a.light(-60, 0, 10, cyan, 10, 45)
    a.light(0, -40, 12, NEON["magenta"], 10, 40)  # the cassette and the reel
    for x, y, up in ((-3.5, 3.5, MIDDLE), (3.5, -3.5, MIDDLE), (0, ROAD, MIDDLE), (22, -ROAD, ramp(22)), (-22, -ROAD, ramp(-22)), (-deck, 0, WEST), (deck, 0, EAST),
                     (-deck, 24, WEST), (deck, -24, EAST), (0, 0, MIDDLE)):
        a.goal(x, y, up)
    return a


stage()
record_player()
platter()
needle()
speakers()
vu_meters()
cassette()
hub()
tower()
arm_post()
subwoofer()
tonearm()
reel()
for i in range(4):
    bar(i)
speed, push = (MIDDLE + PIT) / 2 * pi / MOVE, (MIDDLE + PIT) / 2 * (pi / MOVE) ** 2
print(f"bars: {speed:.2f} m/s, {push:.2f} m/s2, {2 * (WAIT + MOVE):g} s per cycle")
parts = [dict(type="lift", model="sumo_eq_" + BANDS[i], position=kit.world(x, 0, low), travel=high - low, wait=WAIT, move=MOVE,
              phase=-late % (2 * (WAIT + MOVE)), reach=10) for i, (x, low, high, late) in enumerate(bars())]
# a boom per half cycle of the bars: every second one while the last bar is down, so there is nothing to land on
boom = dict(wait=1.8, warn=1.2, out=1.3, hold=0.5, back=1.7)
period = sum(boom.values())
assert abs(2 * period - 2 * (WAIT + MOVE)) < 1e-6
lowest = bars()[3][3] + WAIT / 2  # s, the middle of the time the last bar waits below
parts += [
    dict(type="punch", model="sumo_eq_woofer", position=kit.world(CONE_X, 0, CONE_Z), heading=180, travel=CONE_TRAVEL, windup=0.4,
         phase=round((boom["wait"] + boom["warn"] + boom["out"] / 2 - lowest) % period, 3), warnSound="rumble", hitSound="bass", reach=4, **boom),
    dict(type="snap", model="sumo_eq_tonearm", position=kit.world(ARM_X, 0, ARM_Z), heading=90, **{"from": -58, "to": 0}, windup=5,
         wait=2.8, warn=1.3, out=1.7, hold=0.6, back=2.6, phase=0, warnSound="creak", hitSound="gong", reach=11,
         crush={"from": kit.world(ARM_X + ARM - 1.6, -1.4, -0.5), "to": kit.world(ARM_X + ARM + 1.6, 1.4, 2.4)}),
    dict(type="roll", model="sumo_eq_reel", position=kit.world(0, -ROAD, MIDDLE + kit.drum_rise(REEL_R) - REEL_R), heading=0, startAngle=0, speedStart=0.24, speedEnd=0.42, speedUpTime=120, reach=8)]
for s, speed in ((-1, 0.9), (1, 1.1)):
    parts.append(kit.decor(A + "Hub", type="roll", position=kit.world(s * HUB, CASSETTE[1] + 1.75, CASSETTE[2] - 1.6), heading=90, startAngle=0, speedStart=speed, speedEnd=speed, speedUpTime=60))
parts.append(kit.decor(A + "Platter", type="turntable", position=kit.world(*RECORD), startAngle=0, speedStart=1.2, speedEnd=1.2, speedUpTime=60))
for x, period in ((-10.5, 2.0), (10.5, 2.6)):  # the needles dance, each to its own beat, in the plane of the panel (it faces -y)
    parts.append(kit.decor(A + "Needle", type="swing", position=kit.world(x, ROAD + 22 - 1.3, 0), heading=90, angle=32, period=period, phase=0))
k.save(arena(), parts, safezone=45, environment={"theme": "night"})
