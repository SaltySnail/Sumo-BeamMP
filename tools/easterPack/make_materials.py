"""Draws the Easter pack textures and writes their materials for every level.

Run from the repo root (needs numpy and Pillow): python tools/easterPack/make_materials.py
"""
import json
from pathlib import Path

import numpy as np

import easter_shapes  # noqa: F401  makes the helpers of the Halloween pack importable
import make_materials as base  # noqa: E402  the one of the Halloween pack
from make_materials import ROAD, ROOT, S, TEXTURES, X, Y, mix, noise, tint  # noqa: E402

RELATIVE = Path("main/MissionGroup/easterPack/main.materials.json")
base.rng = np.random.default_rng(404)
PINK, BLUE, YELLOW, MINT, LILAC = (0.96, 0.45, 0.62), (0.36, 0.66, 0.95), (0.99, 0.82, 0.25), (0.42, 0.86, 0.64), (0.68, 0.50, 0.92)
CREAM = (0.97, 0.93, 0.84)


def save(name, rgb):
    base.Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("uint8"), "RGB").save(TEXTURES / f"ea_{name}.png", optimize=True)


def save_normal(name, height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    save(name + "_nm", n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5)


def surfaces():
    # wicker: strands that go over and under each other
    c = 64
    over = (X // c + Y // c) % 2 == 0
    u, v = (X % c) / c * 2 - 1, (Y % c) / c * 2 - 1
    across = np.where(over, v, u)
    along = np.where(over, u, v)
    strand = np.abs(np.sin(across * np.pi * 1.5))  # three thin canes per strand
    height = np.sqrt(np.clip(1 - along ** 2 * 0.75, 0, 1)) * (0.55 + 0.45 * strand) * np.clip((1 - np.abs(across)) * 8, 0, 1)
    save("wicker_b", tint((0.25 + 0.75 * height) * (0.8 + 0.35 * noise(9)), (0.86, 0.60, 0.33)))
    save_normal("wicker", height, 2.5)
    h = noise(120) * 0.5 + noise(220) * 0.3 + noise(9) * 0.4
    save("grass_b", mix(tint(0.5 + 0.75 * h, (0.36, 0.62, 0.20)), (0.62, 0.76, 0.28), np.clip(noise(6) * 2 - 1.1, 0, 0.5)))
    save_normal("grass", h, 3)
    h = noise(12) * 0.5 + noise(48) * 0.3 + noise(140) * 0.25
    save("dirt_b", tint(0.45 + 0.75 * h, (0.46, 0.29, 0.18)))
    save_normal("dirt", h, 5)
    h = noise(10) * 0.5 + noise(60) * 0.3 + noise(200) * 0.2
    save("shell_b", mix(tint(0.86 + 0.2 * h, CREAM), (0.80, 0.62, 0.45), (noise(110) > 0.86) * 0.35))
    save_normal("shell", h, 1)


def sweets():
    # chocolate bar: 2 x 2 pieces with sloping sides
    c = S // 2
    edge = np.minimum.reduce([X % c, c - 1 - X % c, Y % c, c - 1 - Y % c]) / c
    height = np.clip(edge / 0.09, 0, 1) - 0.35 * (np.clip((edge - 0.17) / 0.02, 0, 1) - np.clip((edge - 0.20) / 0.02, 0, 1))
    grain = 0.88 + 0.16 * noise(7) + 0.06 * noise(120)
    for name, color in (("dark", (0.27, 0.13, 0.07)), ("milk", (0.50, 0.28, 0.15))):
        save(name + "_b", tint((0.55 + 0.45 * height) * grain, color))
    save_normal("bar", height * 6, 1.2)
    # wafer: a waffle grid
    c = 64
    edge = np.minimum.reduce([X % c, c - 1 - X % c, Y % c, c - 1 - Y % c]) / c
    height = 1 - np.clip((edge - 0.1) / 0.12, 0, 1)
    save("wafer_b", tint((0.62 + 0.38 * height) * (0.85 + 0.25 * noise(20)), (0.93, 0.68, 0.36)))
    save_normal("wafer", height * 3, 1)
    # river
    h = noise(4, cells_y=9) * 0.6 + noise(11, cells_y=20) * 0.4
    save("river_b", tint(0.7 + 0.6 * h, (0.33, 0.16, 0.08)))
    save_normal("river", h * 8, 2)


def eggs():
    """Painted eggs: x goes around the egg, y from top to bottom"""
    u, v = X / S, Y / S
    paper = (0.94 + 0.08 * noise(30))[..., None]

    def bands(*stops):
        picture = np.empty((S, S, 3))
        for low, high, color in stops:
            picture[(v >= low) & (v < high)] = color
        return picture

    def draw(name, picture):
        save(name + "_b", picture * paper)
    zigzag = lambda n, size: size * (np.abs((u * n) % 1 - 0.5) * 2 - 0.5)
    # 1: zigzags
    k = v + zigzag(12, 0.07)
    picture = np.empty((S, S, 3))
    picture[:] = PINK
    for low, high, color in ((0.26, 0.32, CREAM), (0.36, 0.46, YELLOW), (0.50, 0.55, CREAM), (0.59, 0.69, BLUE), (0.73, 0.78, CREAM)):
        picture[(k > low) & (k < high)] = color
    draw("egg1", picture)
    # 2: dots
    picture = np.empty((S, S, 3))
    picture[:] = BLUE
    for row in range(8):
        n = 10
        x = ((u * n + (row % 2) * 0.5) % 1 - 0.5) / n
        d = np.hypot(x * 1.25, v - (row + 0.5) / 8)
        picture[d < 0.036] = (CREAM, YELLOW, PINK)[row % 3]
    draw("egg2", picture)
    # 3: stripes with flowers around the belly
    picture = bands((0, 0.22, YELLOW), (0.22, 0.26, CREAM), (0.26, 0.34, MINT), (0.34, 0.66, CREAM), (0.66, 0.74, MINT), (0.74, 0.78, CREAM), (0.78, 1.01, YELLOW))
    x, y = ((u * 8) % 1 - 0.5) / 8 * 1.25, v - 0.5
    r, a = np.hypot(x, y), np.arctan2(y, x)
    picture[r < 0.055 + 0.03 * np.cos(5 * a)] = PINK
    picture[r < 0.024] = YELLOW
    draw("egg3", picture)
    # 4: waves
    k = v + 0.035 * np.sin(2 * np.pi * 8 * u)
    picture = np.empty((S, S, 3))
    picture[:] = LILAC
    for i in range(1, 9):
        picture[np.abs(k - i / 9) < 0.024] = (YELLOW, CREAM, MINT)[i % 3]
    draw("egg4", picture)


def material(name, factor=(1, 1, 1), texture=None, normal=None, ground=ROAD, **kw):
    """Like the one of the Halloween pack, with the names of this pack"""
    result = base.material(name, factor, ground=ground, **kw)
    result["name"] = result["mapTo"] = "ea_" + name
    if texture:
        result["Stages"][0]["baseColorMap"] = f"/art/SumoMaterials/ea_{texture}_b.png"
    if normal:
        result["Stages"][0]["normalMap"] = f"/art/SumoMaterials/ea_{normal}_nm.png"
    return result


MATERIALS = [
    material("wicker", texture="wicker", normal="wicker", rough=0.8), material("grass", texture="grass", normal="grass", rough=0.95),
    material("dirt", texture="dirt", normal="dirt", rough=0.95), material("shell", texture="shell", normal="shell", rough=0.6),
    material("dark", texture="dark", normal="bar", rough=0.35), material("milk", texture="milk", normal="bar", rough=0.35),
    material("choco", (0.42, 0.21, 0.10), rough=0.3), material("wafer", texture="wafer", normal="wafer", rough=0.8),
    material("river", texture="river", normal="river", rough=0.12, ground=None),
    *(material(f"egg{i}", texture=f"egg{i}", rough=0.3) for i in (1, 2, 3, 4)),
    material("yolk", (1.0, 0.58, 0.04), rough=0.2), material("eggwhite", (0.93, 0.92, 0.88), rough=0.25),
    material("pink", PINK, rough=0.5), material("blue", BLUE, rough=0.5), material("yellow", YELLOW, rough=0.5), material("mint", MINT, rough=0.5),
    material("lilac", LILAC, rough=0.5), material("white", (0.92, 0.90, 0.87), rough=0.6), material("black", (0.03, 0.025, 0.03), rough=0.2),
    material("fur", (0.66, 0.46, 0.30), normal="grass", rough=0.9), material("fluff", (1.0, 0.80, 0.22), normal="grass", rough=0.9),
    material("orange", (0.96, 0.42, 0.06), rough=0.6), material("leaf", (0.22, 0.55, 0.16), rough=0.6), material("steel", (0.72, 0.74, 0.78), rough=0.25, metal=1.0),
]


def main():
    for draw in (surfaces, sweets, eggs):
        draw()
    text = json.dumps({m["name"]: m for m in MATERIALS}, indent=2)
    levels = sorted(p for p in (ROOT / "Client/levels").iterdir() if p.is_dir())
    for target in [ROOT / "materialsToCopy", *levels]:
        path = target / RELATIVE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"{len(MATERIALS)} materials written for {len(levels)} levels")


if __name__ == "__main__":
    main()
