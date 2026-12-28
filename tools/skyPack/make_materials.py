"""Draws the Sky pack textures and writes their materials for every level.

Run from the repo root (needs numpy and Pillow): python tools/skyPack/make_materials.py
Everything is drawn here.
"""
import json
from pathlib import Path

import numpy as np

import sky_shapes as Z  # first: it makes the helpers of the Halloween pack importable
import make_materials as base  # noqa: E402  the one of the Halloween pack
from make_materials import ROAD, ROOT, S, TEXTURES, X, Y, mix, noise, tint  # noqa: E402

RELATIVE = Path("main/MissionGroup/skyPack/main.materials.json")
base.rng = np.random.default_rng(1999)
CYAN, VIOLET, MAGENTA, GOLD = (0.10, 0.75, 1.0), (0.42, 0.16, 1.0), (1.0, 0.18, 0.62), (1.0, 0.72, 0.25)
SILVER = (0.72, 0.86, 1.0)
BIG = 1024


def save(name, rgb):
    base.Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("uint8"), "RGB").save(TEXTURES / f"sk_{name}.png", optimize=True)


def save_normal(name, height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    save(name + "_nm", n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5)


def surfaces():
    # hull: plates of different sizes
    edge = np.minimum.reduce([X % 256, 255 - X % 256, Y % 128, 127 - Y % 128])
    seam, tone = np.clip(edge / 4, 0, 1), base.rng.random((4, 2))[Y // 128, X // 256]
    save("hull_b", tint((0.6 + 0.35 * tone + 0.15 * noise(60)) * (0.3 + 0.7 * seam), (0.20, 0.22, 0.32)))
    save_normal("hull", seam, 2)
    save("deck_b", tint((0.7 + 0.25 * tone + 0.15 * noise(60)) * (0.4 + 0.6 * seam), (0.36, 0.37, 0.52)))
    # stone tiles
    row = Y // 128
    sx = (X + (row % 2) * 64) % S
    edge = np.minimum.reduce([sx % 128, 127 - sx % 128, Y % 128, 127 - Y % 128])
    joint, grit = np.clip((edge + 4 * noise(40)) / 8, 0, 1), noise(110) * 0.5 + noise(20) * 0.5
    tone = 0.68 + 0.2 * base.rng.random((4, 4))[row, sx // 128] + 0.25 * grit
    save("tiles_b", mix(tint(tone * (0.4 + 0.6 * joint), (0.80, 0.74, 0.62)), (0.33, 0.45, 0.20), np.clip(noise(8) * 3 - 1.9, 0, 0.5)))
    save_normal("tiles", joint + 0.25 * grit, 3)
    h = noise(9) * 0.5 + noise(34) * 0.3 + noise(130) * 0.25
    save("rock_b", tint(0.4 + 0.75 * h, (0.50, 0.42, 0.38)))
    save_normal("rock", h, 6)
    vein = np.clip(1 - np.abs(noise(5) * 0.6 + noise(14) * 0.4 - 0.5) * 22, 0, 1)
    save("marble_b", mix(tint(0.86 + 0.14 * noise(20), (0.90, 0.88, 0.93)), (0.58, 0.52, 0.72), vein * 0.6))
    bands = noise(2, cells_y=14) * 0.6 + noise(9, cells_y=40) * 0.4
    save("planet_b", mix(tint(0.6 + 0.5 * bands, (0.32, 0.42, 0.85)), (0.95, 0.62, 0.72), np.clip(bands * 3 - 1.4, 0, 0.9)))


def picture_grid(shape):
    """x and y in meters over a platform, and how far out a spot is: 1 is the edge"""
    row, column = np.mgrid[0:BIG, 0:BIG]
    x, y = ((column + 0.5) / BIG * 2 - 1) * shape[0], ((row + 0.5) / BIG * 2 - 1) * shape[1]
    out = ((np.abs(x) / shape[0]) ** shape[2] + (np.abs(y) / shape[1]) ** shape[2]) ** (1 / shape[2])
    return x, y, out


def soft(distance, width):
    """1 on a line, 0 further away than width"""
    return np.clip(1.5 - np.abs(distance) / width, 0, 1)


def rune_circle():
    x, y, out = picture_grid(Z.GROUND)
    a, r = np.arctan2(y, x), np.hypot(x, y)
    w = 5.0  # paving in rings around the middle
    ring = np.floor(r / w)
    count = np.maximum(1, np.round(2 * np.pi * (ring + 0.5) * w / 6))
    side = ((a / (2 * np.pi) + 0.37 * ring) * count) % 1
    joint = np.minimum(np.minimum(r % w, w - r % w), np.minimum(side, 1 - side) * 6)
    stone = tint((0.72 + 0.35 * noise(26, BIG)) * (0.45 + 0.55 * np.clip(joint / 0.25, 0, 1)), (0.56, 0.52, 0.50))
    grass = tint(0.55 + 0.6 * noise(150, BIG), (0.30, 0.44, 0.16))
    worn = np.clip((out - 0.78 + 0.35 * (noise(14, BIG) - 0.5)) * 12, 0, 1)
    color = stone * (1 - worn[..., None]) + grass * worn[..., None]
    # one arm of light to each terrace, and marks like those of a sundial in between
    arms = np.max([soft((a - 2 * np.pi * k / 3 - 0.05 * (r - 6) + np.pi) % (2 * np.pi) - np.pi, 0.35 / np.maximum(r, 1)) for k in range(3)], axis=0) * (r > 6) * (r < 27)
    marks = soft(((a * 24 / (2 * np.pi)) % 1 - 0.5) / 24 * 2 * np.pi * r, 0.25) * (r > 28) * (r < 31)
    glow = np.maximum.reduce([arms, marks, soft(r - 6, 0.25), soft(r - 32, 0.2)])
    save("rune_b", mix(color, (0.22, 0.20, 0.20), glow))
    save("rune_e", np.asarray(CYAN) * glow[..., None] * 0.9)


def moon_floor():
    x, y, out = picture_grid((1, 1, 2))
    r = np.hypot(x, y)
    crescent = np.minimum(0.62 - r, np.hypot(x - 0.24, y - 0.10) - 0.50)
    floor = mix(tint(0.85 + 0.2 * noise(20, BIG), (0.36, 0.44, 0.72)), (0.22, 0.27, 0.52), soft((r * 6) % 1 - 0.5, 0.03) * 0.8)
    save("moon_b", mix(floor, (0.86, 0.90, 0.98), np.clip(crescent * 80, 0, 1)))
    a = np.arctan2(y, x)
    beads = np.hypot(((a * 30 / (2 * np.pi)) % 1 - 0.5) / 30 * 2 * np.pi * r, r - 0.8) < 0.018
    glow = np.maximum.reduce([soft(crescent, 0.012), soft(out - 0.95, 0.015), beads * 1.0])
    save("moon_e", np.asarray(SILVER) * glow[..., None])


def material(name, factor=(1, 1, 1), texture=None, normal=None, glowmap=None, ground=ROAD, **kw):
    """Like the one of the Halloween pack, with the names of this pack"""
    result = base.material(name, factor, ground=ground, **kw)
    result["name"] = result["mapTo"] = "sk_" + name
    stage = result["Stages"][0]
    if texture:
        stage["baseColorMap"] = f"/art/SumoMaterials/sk_{texture}_b.png"
    if normal:
        stage["normalMap"] = f"/art/SumoMaterials/sk_{normal}_nm.png"
    if glowmap:
        stage["emissiveMap"], stage["emissiveFactor"] = f"/art/SumoMaterials/sk_{glowmap}_e.png", [1, 1, 1]
    return result


MATERIALS = [
    material("deck", texture="deck", normal="hull", rough=0.55, metal=0.1), material("rune", texture="rune", glowmap="rune", rough=0.9),
    material("moon", texture="moon", glowmap="moon", rough=0.4), material("crater", (0.95, 0.98, 1.0), normal="rock", rough=0.95),
    material("dark", (0.004, 0.004, 0.008), rough=1.0, ground=None),
    material("hull", texture="hull", normal="hull", rough=0.4, metal=0.5), material("tiles", texture="tiles", normal="tiles", rough=0.9),
    material("rock", texture="rock", normal="rock", rough=0.95), material("marble", texture="marble", rough=0.3),
    material("planet", texture="planet", rough=0.8, glow=(0.05, 0.05, 0.10), ground=None),
    material("gold", (0.92, 0.66, 0.26), rough=0.3, metal=1.0), material("roof", (0.24, 0.40, 0.62), normal="tiles", rough=0.7),
    material("grass", (0.32, 0.50, 0.17), normal="rock", rough=0.95), material("cloud", (0.95, 0.96, 1.0), rough=1.0, glow=(0.12, 0.13, 0.16), ground=None),
    *(material(name, color, rough=0.4, glow=color) for name, color in
      (("silver", SILVER), ("cyan", CYAN), ("violet", VIOLET), ("magenta", MAGENTA), ("amber", GOLD), ("white", (0.85, 0.92, 1.0)))),
    material("water", (0.35, 0.62, 1.0), rough=0.1, glow=(0.05, 0.12, 0.25), opacity=0.55, ground=None),
]


def main():
    for draw in (surfaces, rune_circle, moon_floor):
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
