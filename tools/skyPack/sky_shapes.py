"""Sizes and heights that build_models.py, build_arenas.py and check_and_render.py have to agree on. Meters.

Importing this also makes the helpers of tools/halloweenPack importable, this pack uses the same ones.
"""
import sys
from math import cos, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "halloweenPack"))
from shapes import at, ease, slope  # noqa: E402,F401

# Platforms are (half x, half y, roundness): 2 is an ellipse, higher is closer to a rectangle
# EventHorizon: the ring, and the moons around it: distance, size and heights
HOLE, RING, MOON_AT, MOON, MOON_UP = 14.0, 46.0, 76.0, 11.0, (1.5, 3.0, 4.0)
# RuneCircle: the ground, and three terraces that climb around the monolith
GROUND, TERRACES_AT, STEP, STEP_UP = (60.0, 60.0, 2.0), 42.0, (10.0, 10.0, 2.0), (3.5, 5.0, 7.0)
# CloudTemple: (x, y, height, platform)
PLAZA, TERRACE, ROUND, CORNER = (26.0, 24.0, 8.0), (20.0, 24.0, 8.0), (14.0, 14.0, 2.0), (12.0, 12.0, 2.0)
TEMPLE = {"C": (0, 0, 0, PLAZA), "W": (-72, 0, 6, TERRACE), "E": (72, 0, -6, TERRACE), "N": (0, 62, 3, ROUND), "S": (0, -62, 3, ROUND),
          "NW": (-72, 62, 4.5, CORNER), "SW": (-72, -62, 4.5, CORNER), "NE": (72, 62, -1.5, CORNER), "SE": (72, -62, -1.5, CORNER)}
# MoonlitFountain
BASIN, PAD, PAD_AT, PAD_UP = 24.0, 12.0, 52.0, 3.0
TUCK = 3.0  # how far a bridge lies under what it joins


def reach(shape, angle):
    """Distance from the middle of a platform to its edge, angle in radians"""
    x, y, p = shape
    return ((abs(cos(angle)) / x) ** p + (abs(sin(angle)) / y) ** p) ** (-1 / p)


def edge(shape, degrees, part=1.0):
    r = reach(shape, radians(degrees)) * part
    return r * cos(radians(degrees)), r * sin(radians(degrees))


def link(a, b, across=0.0):
    """A bridge between two platforms of TEMPLE that lie along x or y: (x, y, height, heading, length, rise), from low to high"""
    a, b = TEMPLE[a], TEMPLE[b]
    if a[2] > b[2]:
        a, b = b, a
    i = 0 if a[1] == b[1] else 1
    s = 1 if b[i] > a[i] else -1
    start, stop = a[i] + s * (a[3][i] - TUCK), b[i] - s * (b[3][i] - TUCK)
    middle = [0, 0]
    middle[i], middle[1 - i] = (start + stop) / 2, a[1 - i] + across
    return *middle, a[2], (0 if i == 0 else 90) + (0 if s > 0 else 180), abs(stop - start), b[2] - a[2]


TEMPLE_LINKS = [link(*l) for l in (("C", "W", 12), ("C", "W", -12), ("C", "E", 12), ("C", "E", -12), ("C", "N"), ("C", "S"), ("N", "NW"), ("N", "NE"),
                                   ("S", "SW"), ("S", "SE"), ("NW", "W"), ("SW", "W"), ("NE", "E"), ("SE", "E"))]


def link_name(length, rise):
    return f"Link{length:.0f}Up{rise * 10:.0f}"


MOON_LINK = MOON_AT - MOON - RING + 2 * TUCK
STEP_LINK = 2 * TERRACES_AT * sin(radians(60)) - 2 * STEP[0] + 2 * (TUCK + 1)  # from terrace to terrace
LINK_OUT = 4.0  # they lie this much further out than the middles of the terraces, so they stay clear of the ramps
STEP_LINKS = [(0, 1), (1, 2), (0, 2)]  # from the low one to the high one
RAMPS = [22.0, 27.5]  # from the ground to the two lowest terraces
