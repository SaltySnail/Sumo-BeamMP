"""Draws the Halloween pack textures and writes their materials for every level.

Run from the repo root (needs numpy and Pillow): python tools/halloweenPack/make_materials.py
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "Client/art/SumoMaterials"
RELATIVE = Path("main/MissionGroup/halloweenPack/main.materials.json")
rng = np.random.default_rng(1031)
S = 512
Y, X = np.mgrid[0:S, 0:S]


def noise(cells, size=S, cells_y=None):
    """Seamless smooth noise, 0..1. cells_y: another number of cells upwards, for stretched noise"""
    cy = cells_y or cells
    grid = rng.random((cy, cells))

    def steps(n):
        t = np.arange(size) * n / size
        i = t.astype(int)
        f = t - i
        return i % n, (i + 1) % n, f * f * (3 - 2 * f)

    (a, b, fx), (c, d, fy) = steps(cells), steps(cy)
    top = grid[np.ix_(c, a)] * (1 - fx) + grid[np.ix_(c, b)] * fx
    bottom = grid[np.ix_(d, a)] * (1 - fx) + grid[np.ix_(d, b)] * fx
    return top * (1 - fy[:, None]) + bottom * fy[:, None]


def save(name, rgb):
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("uint8"), "RGB").save(TEXTURES / f"hw_{name}.png", optimize=True)


def save_normal(name, height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    save(name + "_nm", n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5)


def tint(value, base):
    return np.asarray(base)[None, None, :] * value[..., None]


def mix(a, b, t):
    return a * (1 - t[..., None]) + np.asarray(b) * t[..., None]


def surfaces():
    # pumpkin: skin, and stringy flesh
    h = noise(7) * 0.5 + noise(40) * 0.3 + noise(150) * 0.2
    save("rind_b", mix(tint(0.62 + 0.55 * h, (0.95, 0.36, 0.04)), (0.42, 0.13, 0.02), np.clip(noise(22) * 2.4 - 1.6, 0, 0.6)))
    save_normal("rind", h, 2)
    h = noise(70, cells_y=9) * 0.5 + noise(170, cells_y=20) * 0.3 + noise(6) * 0.4
    save("flesh_b", mix(tint(0.55 + 0.5 * h, (1.0, 0.52, 0.10)), (0.98, 0.78, 0.34), np.clip(h * 2.4 - 1.5, 0, 0.7)))
    save_normal("flesh", h, 3)
    h = np.abs(noise(9) - 0.5) + noise(50) * 0.4 + noise(130) * 0.2
    save("leaf_b", mix(tint(0.5 + 0.7 * h, (0.20, 0.36, 0.09)), (0.45, 0.50, 0.14), np.clip(1 - np.abs(noise(6) - 0.5) * 22, 0, 0.8)))
    save_normal("leaf", h, 3)
    # graveyard
    h = noise(120) * 0.5 + noise(220) * 0.3 + noise(9) * 0.4
    grass = tint(0.5 + 0.75 * h, (0.33, 0.42, 0.21))
    save("grass_b", mix(grass, (0.27, 0.19, 0.13), np.clip(noise(6) * 2.6 - 1.35, 0, 0.85)))
    save_normal("grass", h, 3)
    h = noise(12) * 0.5 + noise(48) * 0.3 + noise(140) * 0.25
    save("dirt_b", tint(0.4 + 0.75 * h, (0.34, 0.23, 0.16)))
    save_normal("dirt", h, 5)
    # metal, bone, silk
    h = noise(100) * 0.5 + noise(28) * 0.5
    save("iron_b", mix(tint(0.6 + 0.5 * h, (0.20, 0.20, 0.23)), (0.36, 0.17, 0.08), np.clip(noise(11) * 3 - 2.0, 0, 0.6)))
    save_normal("iron", h, 2)
    h = noise(12) * 0.4 + noise(90, cells_y=20) * 0.35 + noise(200) * 0.2
    save("bone_b", mix(tint(0.62 + 0.45 * h, (0.90, 0.83, 0.66)), (0.36, 0.26, 0.16), np.clip(1 - np.abs(noise(9) - 0.5) * 26, 0, 0.55)))
    save_normal("bone", h - 0.4 * np.clip(1 - np.abs(noise(9) - 0.5) * 26, 0, 1), 3)
    threads = np.sin((X + 26 * noise(5)) * 2 * np.pi / 32) * 0.5 + np.sin((Y + X) * 2 * np.pi / 64) * 0.25 + noise(150) * 0.4
    save("silk_b", tint(0.62 + 0.22 * threads, (0.80, 0.83, 0.92)))
    save_normal("silk", threads, 2)
    # brain: a maze of folds
    fold = np.abs(noise(9) * 0.5 + noise(16) * 0.5 - 0.5) * 2 + noise(60) * 0.06
    fold = np.clip(fold * 5, 0, 1)
    save("brain_b", mix(tint(0.3 + 0.7 * fold, (0.95, 0.45, 0.55)), (0.45, 0.05, 0.14), (1 - fold) * 0.7))
    save_normal("brain", fold, 4)


def tiles():
    # black and bone marble, two tiles per picture
    vein = np.clip(1 - np.abs(noise(5) * 0.6 + noise(14) * 0.4 - 0.5) * 20, 0, 1)
    odd = ((X // 256 + Y // 256) % 2).astype(bool)
    edge = np.minimum.reduce([X % 256, 255 - X % 256, Y % 256, 255 - Y % 256])
    light = mix(tint(0.85 + 0.15 * noise(20), (0.80, 0.75, 0.68)), (0.45, 0.38, 0.40), vein * 0.6)
    dark = mix(tint(0.8 + 0.4 * noise(20), (0.115, 0.07, 0.15)), (0.42, 0.30, 0.50), vein * 0.6)
    save("marble_b", np.where(odd[..., None], light, dark) * np.clip(0.4 + edge / 5, 0, 1)[..., None])
    # stone blocks
    n, c = 4, 128
    row = Y // c
    sx = (X + (row % 2) * c) % S
    edge = np.minimum.reduce([sx % 256, 255 - sx % 256, Y % c, c - 1 - Y % c])
    joint, grit = np.clip((edge + 5 * noise(40)) / 10, 0, 1), noise(110) * 0.5 + noise(20) * 0.5
    tone = 0.62 + 0.25 * rng.random((n, n))[row, sx // 256] + 0.3 * grit
    save("stone_b", mix(tint(tone * (0.35 + 0.65 * joint), (0.44, 0.43, 0.49)), (0.17, 0.25, 0.14), np.clip(noise(8) * 3 - 1.9, 0, 0.55)))
    save_normal("stone", joint + 0.25 * grit, 3)
    # old planks
    c = 64
    row = Y // c
    joint = (X + rng.integers(0, S, 8)[row]) % S
    seam = np.clip(np.minimum.reduce([Y % c, c - 1 - Y % c, joint, S - 1 - joint]) / 4, 0, 1)
    grain = noise(8, cells_y=170) * 0.6 + noise(30, cells_y=90) * 0.4
    save("planks_b", tint((0.6 + 0.4 * rng.random(8)[row]) * (0.5 + 0.8 * grain) * (0.2 + 0.8 * seam), (0.42, 0.29, 0.22)))
    save_normal("planks", seam + grain * 0.5, 2.5)
    # laboratory plates with rivets
    c = 128
    px, py = X % (2 * c), Y % c
    seam = np.clip(np.minimum.reduce([px, 2 * c - 1 - px, py, c - 1 - py]) / 3, 0, 1)
    bolt = np.minimum.reduce([np.hypot(px - a, py - b) for a in (13, 2 * c - 14) for b in (13, c - 14)]) < 4.5
    grip = ((X // 16 + Y // 16) % 2) * (np.abs((X % 16) - 7.5) < 2.5) * (np.abs((Y % 16) - 7.5) < 6) + (((X // 16 + Y // 16) % 2) == 0) * (np.abs((Y % 16) - 7.5) < 2.5) * (np.abs((X % 16) - 7.5) < 6)
    save("plate_b", mix(tint((0.7 + 0.3 * noise(9) + 0.1 * noise(150) + 0.12 * grip) * (0.35 + 0.65 * seam) * (1 - 0.3 * bolt), (0.47, 0.52, 0.53)), (0.30, 0.16, 0.08), np.clip(noise(7) * 3 - 2.0, 0, 0.5)))
    save_normal("plate", seam + bolt + 0.5 * grip, 1.5)
    stripe = ((X + Y) // 64) % 2
    save("hazard_b", np.where(stripe[..., None], (0.62, 0.90, 0.10), (0.05, 0.06, 0.05)) * (0.7 + 0.35 * noise(30))[..., None])
    # wallpaper with a damask pattern
    u, v = (X % 128) / 64 - 1, (Y % 256) / 128 - 1
    curl = np.cos(3 * np.arctan2(v, u) + 5 * np.hypot(u, v)) * np.exp(-1.6 * (u * u + v * v)) + np.cos(6 * np.pi * u) * np.cos(4 * np.pi * v) * 0.25
    paper = mix(tint(0.8 + 0.3 * noise(9), (0.22, 0.07, 0.24)), (0.50, 0.30, 0.42), np.clip(curl * 5 - 1, 0, 1) * 0.75)
    save("wallpaper_b", mix(paper, (0.06, 0.05, 0.05), np.clip(noise(5, cells_y=3) * 2.8 - 1.7, 0, 0.8)))


def goo():
    heat, dots = noise(6) * 0.6 + noise(17) * 0.4, np.zeros((S, S))
    for _ in range(70):
        cx, cy, r = rng.random() * S, rng.random() * S, 5 + 26 * rng.random() ** 2
        dx, dy = np.abs(X - cx), np.abs(Y - cy)
        d = np.hypot(np.minimum(dx, S - dx), np.minimum(dy, S - dy)) / r
        dots = np.maximum(dots, np.where(d < 1, 0.25 + 0.75 * d ** 4, 0))
    k = np.clip(0.25 + 0.7 * heat + 0.45 * dots, 0, 1.2)
    save("goo_e", np.dstack([0.30 * k ** 2, 0.85 * k, 0.10 * k ** 2]))
    save("goo_b", np.dstack([0.12 * k, 0.40 * k, 0.05 * k]))


def book():
    """Two pages of a spell book, drawn over the whole platform"""
    s = 1024
    image = Image.new("RGB", (s, s), (206, 184, 138))
    d = ImageDraw.Draw(image)
    ink, red = (52, 28, 20), (130, 20, 16)
    pick = np.random.default_rng(13)
    for left in (50, 550):
        for row in range(24):
            y = 70 + row * 38
            if left == 50 and 5 < row < 18 or left == 550 and row > 15:
                continue
            x = left
            while x < left + 380:
                w = int(pick.integers(14, 60))
                d.line([x, y, min(x + w, left + 420), y + int(pick.integers(-3, 4))], fill=red if row == 0 else ink, width=9 if row == 0 else 6)
                x += w + 14
    cx, cy, r = 260, 510, 190  # pentagram
    for q in (r, r - 22):
        d.ellipse([cx - q, cy - q, cx + q, cy + q], outline=red, width=8)
    star = [(cx + (r - 24) * np.sin(2 * np.pi * i * 2 / 5), cy - (r - 24) * np.cos(2 * np.pi * i * 2 / 5)) for i in range(6)]
    d.line(star, fill=red, width=9)
    d.ellipse([660, 700, 880, 900], fill=ink)  # a skull
    d.rectangle([710, 860, 830, 950], fill=ink)
    for x in (712, 828):
        d.ellipse([x - 32, 770, x + 32, 840], fill=(206, 184, 138))
    d.rectangle([506, 0, 518, s], fill=(70, 45, 30))
    age = np.asarray(image.filter(ImageFilter.GaussianBlur(1))) / 255
    big = lambda n: np.asarray(Image.fromarray((noise(n) * 255).astype("uint8")).resize((s, s))) / 255
    age = age * (0.72 + 0.4 * big(12))[..., None]
    yy, xx = np.mgrid[0:s, 0:s]
    save("book_b", mix(age, (0.22, 0.12, 0.05), np.clip(1 - np.minimum.reduce([xx, s - 1 - xx, yy, s - 1 - yy]) / 60 - 0.3 * big(30), 0, 0.8)))


def discs():
    s = 1024
    y, x = (np.mgrid[0:s, 0:s] + 0.5) / s * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    big = lambda n: np.asarray(Image.fromarray((noise(n) * 255).astype("uint8")).resize((s, s))) / 255
    # circus floor
    red = (np.floor(a / (2 * np.pi) * 24) % 2).astype(bool)
    floor = np.where(red[..., None], (0.62, 0.06, 0.07), (0.86, 0.78, 0.60)) * (0.65 + 0.4 * big(9) + 0.1 * big(200))[..., None]
    for low, high in ((0.90, 1.5), (0.50, 0.53)):
        floor = np.where(((r > low) & (r < high))[..., None], np.array((0.85, 0.55, 0.10)) * (0.7 + 0.4 * big(30))[..., None], floor)
    save("circus_b", mix(floor, (0.10, 0.07, 0.06), np.clip(big(7) * 3 - 2, 0, 0.6)))
    # moon
    h = np.zeros((s, s))
    for _ in range(130):
        cx, cy, q = rng.random() * 2 - 1, rng.random() * 2 - 1, 0.02 + 0.13 * rng.random() ** 3
        d = np.hypot(x - cx, y - cy) / q
        h += np.where(d < 1, d ** 2 - 0.75, 0.3 * np.exp(-((d - 1) / 0.3) ** 2)) * (d < 2)
    k = np.clip(0.72 + 0.18 * h + 0.25 * big(60) - 0.35 * np.clip(big(5) * 2 - 0.8, 0, 1), 0, 1)
    save("moon_e", tint(k, (1.0, 0.62, 0.26)))


def material(name, factor=(1, 1, 1), texture=None, normal=None, rough=0.7, metal=0.0, glow=None, glowmap=None, ground=None, opacity=None, double=False):
    stage = {"baseColorFactor": [*factor, 1], "roughnessFactor": rough, "metallicFactor": metal, "useAnisotropic": True}
    if texture:
        stage["baseColorMap"] = f"/art/SumoMaterials/hw_{texture}_b.png"
    if normal:
        stage["normalMap"] = f"/art/SumoMaterials/hw_{normal}_nm.png"
    if glowmap:
        stage["emissiveMap"] = f"/art/SumoMaterials/hw_{glowmap}_e.png"
    if glow or glowmap:
        stage["emissiveFactor"] = list(glow or (1, 1, 1))
    name = "hw_" + name
    result = {"name": name, "mapTo": name, "class": "Material", "Stages": [stage, {}, {}, {}], "translucentBlendOp": "None", "version": 1.5}
    if opacity:
        stage["baseColorFactor"][3] = opacity
        stage["opacityFactor"] = opacity
        result.update(translucent=True, translucentBlendOp="LerpAlpha", translucentZWrite=False, doubleSided=True, castShadows=False)
    if double:
        result["doubleSided"] = True
    if ground:
        result["groundType"] = ground
    return result


ROAD = "ASPHALT"  # everything you drive on has normal grip


def solid(name, texture=None, **kw):
    return material(name, texture=texture or name, normal=texture or name, ground=ROAD, **kw)


MATERIALS = [
    solid("rind", rough=0.45), solid("flesh", rough=0.6), solid("leaf", rough=0.7),
    solid("grass", rough=0.95), solid("dirt", rough=0.95), solid("iron", rough=0.5, metal=0.6), solid("bone", rough=0.75),
    solid("silk", rough=0.55), solid("stone", rough=0.9), solid("planks", rough=0.75), solid("plate", rough=0.45, metal=0.4),
    solid("statue", "bone", factor=(0.32, 0.34, 0.42), rough=0.85), solid("tongue", "flesh", factor=(0.85, 0.12, 0.16), rough=0.35),
    solid("bark", "planks", factor=(0.45, 0.42, 0.45), rough=0.95),
    material("marble", texture="marble", rough=0.18, ground=ROAD),
    material("wallpaper", texture="wallpaper", rough=0.9, ground=ROAD),
    material("hazard", texture="hazard", rough=0.55, ground=ROAD),
    material("book", texture="book", rough=0.9, ground=ROAD),
    material("circus", texture="circus", rough=0.5, ground=ROAD),
    material("red", (0.55, 0.03, 0.04), rough=0.45, ground=ROAD), material("cream", (0.84, 0.76, 0.60), rough=0.6, ground=ROAD),
    material("white", (0.86, 0.84, 0.80), rough=0.5, ground=ROAD), material("black", (0.022, 0.02, 0.028), rough=0.4, ground=ROAD),
    material("fur", (0.05, 0.035, 0.055), normal="grass", rough=0.6), material("cloth", (0.075, 0.045, 0.12), normal="dirt", rough=0.9, ground=ROAD),
    material("gold", (0.90, 0.58, 0.20), rough=0.3, metal=1.0, ground=ROAD), material("wax", (0.90, 0.82, 0.62), rough=0.4, glow=(0.16, 0.08, 0.02), ground=ROAD),
    material("purple", (0.30, 0.06, 0.45), rough=0.5, ground=ROAD), material("green", (0.12, 0.42, 0.10), rough=0.5, ground=ROAD),
    material("brain", texture="brain", normal="brain", rough=0.3, glow=(0.10, 0.02, 0.04)),
    material("goo", texture="goo", glowmap="goo", rough=0.15),
    material("moon", (0.0, 0.0, 0.0), glowmap="moon", rough=1.0),
    material("fire", (1.0, 0.35, 0.05), glow=(1.0, 0.30, 0.03)), material("flame", (1.0, 0.75, 0.3), glow=(1.0, 0.68, 0.20)),
    material("glow_green", (0.2, 1.0, 0.2), glow=(0.12, 1.0, 0.10)), material("glow_red", (1.0, 0.05, 0.03), glow=(1.0, 0.02, 0.01)),
    material("glow_purple", (0.6, 0.15, 1.0), glow=(0.45, 0.06, 1.0)), material("glow_blue", (0.4, 0.75, 1.0), glow=(0.30, 0.65, 1.0)),
    material("glass", (0.60, 0.85, 0.80), rough=0.05, opacity=0.2), material("potion_green", (0.10, 0.9, 0.15), rough=0.1, glow=(0.03, 0.40, 0.04), opacity=0.6),
    material("potion_purple", (0.55, 0.10, 0.9), rough=0.1, glow=(0.20, 0.02, 0.40), opacity=0.6),
    material("ghost", (0.65, 0.88, 1.0), rough=0.6, glow=(0.22, 0.40, 0.55), opacity=0.42),
]


def main():
    for draw in (surfaces, tiles, goo, book, discs):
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
