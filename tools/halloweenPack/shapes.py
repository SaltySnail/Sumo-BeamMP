"""Sizes and heights that build_models.py, build_arenas.py and check_and_render.py have to agree on. Meters."""
from math import atan2, cos, degrees, hypot, pi, radians, sin

PUMPKIN, LEAF, LEAF_AT = 37.0, 12.0, 66.0  # JackOLantern: floor, the leaves outside and how far away they are
RIM_IN, RIM_OUT, TABLE_AT = 27.0, 37.0, 62.0  # WitchCauldron
YARD_X, YARD_Y, HOLE = 58.0, 48.0, (3.8, 7.6)  # Graveyard: half sizes, and the size of an open grave
WEB_HUB, WEB_PAD, WEB_NEAR, WEB_FAR = 13.0, 7.0, (40.0, 2.0), (76.0, 5.0)  # SpiderWeb: radii, and (distance, height) of the pads
HALL, BALCONY, FLOOR_2 = 40.0, 30.0, 6.0  # HauntedBallroom
NEST, COIL_OUT, COIL_IN, COIL_UP, COIL_WIDE = 17.0, 84.0, 15.5, 12.0, 9.0  # BoneSerpent
LAB_HUB, LAB_PAD, LAB_AT, LAB_UP = 18.0, 13.0, 50.0, 3.0  # MadLab
STAGE, TRACK_IN, TRACK_OUT, HUMP = 22.0, 52.0, 64.0, 2.6  # CreepyCarnival

# x, y, heading of the long side
GRAVES = [(-22, 27, 0), (-8, 34, 90), (8, 34, 90), (22, 27, 0), (-22, -27, 0), (-8, -34, 90), (8, -34, 90), (22, -27, 0),
          (-33, 14, 90), (33, -14, 90)]


def at(angle, radius, across=0.0):
    """Point at an angle and distance from the middle, moved sideways by across"""
    c, s = cos(radians(angle)), sin(radians(angle))
    return c * radius - s * across, s * radius + c * across


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def slope(t, soft=0.2):
    """0..1 as a straight ramp with rounded ends, less steep in the middle than ease"""
    t = max(0.0, min(1.0, t))
    k = 1 / (1 - soft)
    if t < soft:
        return k * t * t / (2 * soft)
    if t > 1 - soft:
        return 1 - k * (1 - t) ** 2 / (2 * soft)
    return k * (t - soft / 2)


def yard(x, y):
    """The hill in the middle of the graveyard"""
    return 2.8 * (1 - slope((hypot(x, y) - 9) / 15))


def coil(turned):
    """(distance, height) of the middle of the serpent's back after this many degrees, 0..540"""
    u = turned / 540
    return COIL_OUT + (COIL_IN - COIL_OUT) * u, COIL_UP * min(1, u / 0.94)


# bones across the gaps of the serpent: degrees turned at the low end, and at the high end (None: the nest)
SHORTCUTS = [(60, 420), (135, 495), (400, None)]


def shortcut(low, high):
    """(start, end) distance from the middle along the heading of low"""
    return coil(low)[0] - COIL_WIDE / 2 + 0.6, (coil(high)[0] + COIL_WIDE / 2 if high else NEST) - 0.6


def track(angle):
    """Height of the roller coaster road: eight humps, level where the bridges join"""
    return HUMP * ease(((1 - cos(radians(8 * angle))) / 2 - 0.15) / 0.85)
