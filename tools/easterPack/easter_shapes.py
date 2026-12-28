"""Sizes and heights that build_models.py, build_arenas.py and check_and_render.py have to agree on. Meters.

Importing this also makes the helpers of tools/halloweenPack importable, the Easter pack uses the same ones.
"""
import sys
from math import hypot
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "halloweenPack"))
from shapes import at, ease, slope  # noqa: E402,F401

# EggBasket: floor, height of the rim, half the width of a gap in degrees (one every 60 degrees)
BASKET, RIM_UP, GAP = 41.0, 7.0, 13.0
# CrackedEgg: egg white, yolk and its height, a shell half: how far away, flat part, edge, height of the edge
WHITE, YOLK, YOLK_UP = 19.0, 9.0, 1.4
SHELL_AT, SHELL_FLAT, SHELL, SHELL_UP = 53.0, 18.0, 27.0, 9.0
CRACK = [(6.5, 0.1), (9.5, 2.0), (13.0, 2.4), (17.0, 2.1), (21.0, 1.5), (24.5, 0.1)]  # (distance from the middle, half width)
# BunnyBurrow
HILL, HILL_TOP, HILL_FOOT, HILL_UP, BURROW = 53.0, 12.0, 28.0, 5.0, 3.6
HOLES = [(45 * k + 22.5, 36.0) for k in range(8)] + [(90 * k, 45.5) for k in range(4)]  # (angle, distance)
# ChocolateFactory: half sizes, distances and heights
HUB, BAR, BAR_AT, BAR_UP, TRAY, TRAY_AT, TRAY_UP = 12.0, (9.0, 12.0), 44.0, 2.0, 10.5, 41.0, 4.0


def hill(x, y):
    return HILL_UP * (1 - slope((hypot(x, y) - HILL_TOP) / (HILL_FOOT - HILL_TOP)))


def yolk(x, y):
    return YOLK_UP * (1 - ease(hypot(x, y) / YOLK))
