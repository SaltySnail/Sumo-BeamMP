"""Draws the Lunar New Year textures and writes their materials for every level.

Run from the repo root: python tools/lunarNewYear/make_materials.py
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "Client/art/SumoMaterials"
RELATIVE = Path("main/MissionGroup/lunarNewYear/main.materials.json")
rng = np.random.default_rng(2027)


def tile_noise(size, cells):
    """Seamless smooth noise, 0..1"""
    grid = rng.random((cells, cells))
    t = np.arange(size) * cells / size
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    a, b = i % cells, (i + 1) % cells
    fx, fy = f[None, :], f[:, None]
    top = grid[np.ix_(a, a)] * (1 - fx) + grid[np.ix_(a, b)] * fx
    bottom = grid[np.ix_(b, a)] * (1 - fx) + grid[np.ix_(b, b)] * fx
    return top * (1 - fy) + bottom * fy


def save_rgb(name, rgb):
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("uint8"), "RGB").save(TEXTURES / name, optimize=True)


def save_normal(name, height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    save_rgb(name, n * 0.5 + 0.5)


def color(value, base):
    return np.asarray(base)[None, None, :] * value[..., None]


def lacquer():
    s = 512
    grain = np.repeat(tile_noise(s, 64)[:1], s, 0) * 0.5 + tile_noise(s, 8) * 0.5
    save_rgb("lny_lacquer_b.png", color(0.82 + 0.3 * grain, (0.62, 0.035, 0.03)))


def stone():
    s, n = 512, 4
    y, x = np.mgrid[0:s, 0:s]
    c = s // n
    row = y // c
    sx = (x + (row % 2) * (c // 2)) % s
    edge = np.minimum.reduce([sx % c, c - 1 - sx % c, y % c, c - 1 - y % c])
    joint = np.clip(edge / 5.0, 0, 1)
    tone = rng.random((n, n))[row, sx // c]
    grit = tile_noise(s, 128) * 0.5 + tile_noise(s, 24) * 0.5
    save_rgb("lny_stone_b.png", color((0.72 + 0.16 * tone + 0.2 * grit) * (0.5 + 0.5 * joint), (0.62, 0.57, 0.5)))
    save_normal("lny_stone_nm.png", joint + 0.12 * grit, 1.4)


def overlapping(s, nx, ny):
    """Rows of rounded scales overlapping downwards: (distance to the scale's rim 0..1, row index)"""
    y, x = np.mgrid[0:s, 0:s].astype(float)
    w, h = s / nx, s / ny
    rim, best = np.zeros((s, s)), np.full((s, s), -1)
    for step in range(3):  # the topmost scale that covers a pixel wins
        row = np.floor(y / h) - step
        cx = (np.floor((x / w) - (row % 2) / 2) + 0.5 + (row % 2) / 2) * w
        dy = y - row * h
        d = np.sqrt(((x - cx) / (w * 0.56)) ** 2 + (dy / (h * 1.95)) ** 2)
        hit = d <= 1
        rim = np.where(hit, 1 - d, rim)
        best = np.where(hit, 1, best)
    return rim


def scales():
    s = 512
    rim = overlapping(s, 4, 8)
    gold = np.clip(1 - rim / 0.13, 0, 1)[..., None]
    red = color(0.65 + 0.6 * rim + 0.1 * tile_noise(s, 32), (0.60, 0.045, 0.03))
    save_rgb("lny_scales_b.png", red * (1 - gold) + np.array([0.86, 0.58, 0.16]) * gold)
    save_normal("lny_scales_nm.png", np.clip(rim * 3, 0, 1), 3)


def roof():
    s = 512
    y, x = np.mgrid[0:s, 0:s] / s
    ridge = np.abs(np.sin(x * np.pi * 8))
    lap = (y * 8) % 1
    save_rgb("lny_roof_b.png", color((0.45 + 0.55 * ridge) * (0.72 + 0.28 * lap), (0.06, 0.36, 0.27)))
    save_normal("lny_roof_nm.png", ridge + 0.3 * lap, 6)


def drumhead():
    s = 2048
    c = s / 2
    image = Image.new("RGB", (s, s), (226, 205, 165))
    d = ImageDraw.Draw(image)
    red, gold = (168, 26, 20), (206, 148, 48)

    def ring(radius, width, fill):
        r = radius * c
        d.ellipse([c - r, c - r, c + r, c + r], outline=fill, width=int(width * c))

    ring(0.99, 0.06, red)
    ring(0.91, 0.018, gold)
    ring(0.52, 0.03, red)
    ring(0.47, 0.012, gold)
    for k in range(16):  # curling clouds between the rings
        a = k * np.pi / 8
        for off, r, w in ((0, 0.085, 0.018), (0.13, 0.06, 0.015), (-0.13, 0.06, 0.015)):
            x, y = c + np.cos(a + off) * 0.72 * c, c + np.sin(a + off) * 0.72 * c
            rr = r * c
            start = np.degrees(a) + 40
            d.arc([x - rr, y - rr, x + rr, y + rr], start, start + 290, fill=red if k % 2 else gold, width=int(w * c))
            d.arc([x - rr / 2, y - rr / 2, x + rr / 2, y + rr / 2], start + 90, start + 330, fill=red if k % 2 else gold, width=int(w * c * 0.8))
    for k in range(8):  # plum blossom in the middle
        a = k * np.pi / 4
        x, y, r = c + np.cos(a) * 0.25 * c, c + np.sin(a) * 0.25 * c, 0.115 * c
        d.ellipse([x - r, y - r, x + r, y + r], fill=red, outline=gold, width=10)
    r = 0.13 * c
    d.ellipse([c - r, c - r, c + r, c + r], fill=gold)
    image = image.resize((1024, 1024), Image.LANCZOS)
    wear = 0.86 + 0.2 * tile_noise(1024, 12) * tile_noise(1024, 64)[::-1] + 0.05 * tile_noise(1024, 200)
    save_rgb("lny_drumhead_b.png", np.asarray(image) / 255.0 * wear[..., None])


def sign():
    image = Image.new("RGB", (256, 256), (140, 14, 12))
    d = ImageDraw.Draw(image)
    d.rectangle([8, 8, 247, 247], outline=(222, 164, 58), width=10)
    font = next((f for f in ("msyhbd.ttc", "msyh.ttc", "simsun.ttc") if Path("C:/Windows/Fonts", f).exists()), None)
    if not font:
        raise SystemExit("No Chinese font found for the gate sign")
    d.text((128, 126), "\u798f", font=ImageFont.truetype(f"C:/Windows/Fonts/{font}", 170), anchor="mm", fill=(236, 180, 70))  # "good fortune"
    image.filter(ImageFilter.SMOOTH).save(TEXTURES / "lny_sign_b.png", optimize=True)


def material(name, factor=(1, 1, 1), texture=None, normal=None, rough=0.6, metal=0.0, glow=None, ground=None):
    stage = {"baseColorFactor": [*factor, 1], "roughnessFactor": rough, "metallicFactor": metal, "useAnisotropic": True}
    if texture:
        stage["baseColorMap"] = f"/art/SumoMaterials/{texture}"
    if normal:
        stage["normalMap"] = f"/art/SumoMaterials/{normal}"
    if glow:
        stage["emissiveFactor"] = list(glow)
    result = {"name": name, "mapTo": name, "class": "Material", "Stages": [stage, {}, {}, {}], "translucentBlendOp": "None", "version": 1.5}
    if ground:
        result["groundType"] = ground
    return result


MATERIALS = [
    material("lny_lacquer", texture="lny_lacquer_b.png", rough=0.35, ground="ASPHALT"),
    material("lny_gold", (0.95, 0.62, 0.17), rough=0.3, metal=1.0),
    material("lny_stone", texture="lny_stone_b.png", normal="lny_stone_nm.png", rough=0.85, ground="ASPHALT"),
    material("lny_scales", texture="lny_scales_b.png", normal="lny_scales_nm.png", rough=0.55, ground="ASPHALT"),
    material("lny_roof", texture="lny_roof_b.png", normal="lny_roof_nm.png", rough=0.4),
    material("lny_drumhead", texture="lny_drumhead_b.png", rough=0.8, ground="ASPHALT"),
    material("lny_sign", texture="lny_sign_b.png", rough=0.5),
    material("lny_lantern", (0.85, 0.04, 0.02), rough=0.6, glow=(0.9, 0.07, 0.02)),
    material("lny_pearl", (1.0, 0.85, 0.6), rough=0.15, glow=(1.0, 0.6, 0.2)),
    material("lny_ivory", (0.9, 0.84, 0.7), rough=0.45),
    material("lny_dark", (0.03, 0.02, 0.02), rough=0.4),
]


def main():
    for draw in (lacquer, stone, scales, roof, drumhead, sign):
        draw()
    text = json.dumps({m["name"]: m for m in MATERIALS}, indent=2)
    levels = sorted(p for p in (ROOT / "Client/levels").iterdir() if p.is_dir())
    for target in [ROOT / "materialsToCopy", *levels]:
        path = target / RELATIVE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"{len(MATERIALS)} materials written for {len(levels)} levels")


main()
