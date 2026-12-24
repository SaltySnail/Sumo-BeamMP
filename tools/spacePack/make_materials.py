"""Draws the space pack textures and writes their materials for every level.

Run from the repo root (needs numpy and Pillow): python tools/spacePack/make_materials.py
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "Client/art/SumoMaterials"
RELATIVE = Path("main/MissionGroup/spacePack/main.materials.json")
rng = np.random.default_rng(2001)


def noise(size, cells):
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


def save(name, rgb):
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("uint8"), "RGB").save(TEXTURES / name, optimize=True)


def save_normal(name, height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(height)])
    save(name, n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5)


def tint(value, base):
    return np.asarray(base)[None, None, :] * value[..., None]


def mix(a, b, t):
    return a * (1 - t[..., None]) + np.asarray(b) * t[..., None]


def split(x, y, w, h, small):
    """Cuts a square into plates of different sizes, like the skin of a ship"""
    if max(w, h) <= small or (max(w, h) <= 4 * small and rng.random() < 0.28):
        return [(x, y, w, h)]
    k = rng.choice((0.25, 0.5, 0.5, 0.75))
    if w >= h:
        a = int(w * k)
        return split(x, y, a, h, small) + split(x + a, y, w - a, h, small)
    a = int(h * k)
    return split(x, y, w, a, small) + split(x, y + a, w, h - a, small)


def hull():
    s = 1024
    tone, seam = np.zeros((s, s)), np.ones((s, s))
    y, x = np.mgrid[0:s, 0:s]
    for px, py, w, h in split(0, 0, s, s, 96):
        part = np.s_[py:py + h, px:px + w]
        tone[part] = rng.random() ** 2 * (1 if rng.random() < 0.8 else 2.2)
        edge = np.minimum.reduce([x[part] - px, px + w - 1 - x[part], y[part] - py, py + h - 1 - y[part]])
        seam[part] = np.clip(edge / 3.0, 0, 1)
        if min(w, h) > 100 and rng.random() < 0.5:  # a vent or a hatch
            vx, vy = px + w // 4, py + h // 4
            vent = np.s_[vy:vy + h // 4, vx:vx + w // 2]
            seam[vent] = np.minimum(seam[vent], np.where(y[vent] % 10 < 4, 0.35, 1))
    streaks = np.repeat(noise(s, 128)[:1], s, 0) * noise(s, 6)
    shade = (0.98 - 0.13 * tone - 0.10 * streaks - 0.06 * noise(s, 5)) * (0.42 + 0.58 * seam)
    save("sp_hull_b.png", tint(shade, (0.93, 0.95, 0.98)))
    save_normal("sp_hull_nm.png", seam + tone * 0.15, 2)


def deck():
    """Square plates with a fine grip pattern"""
    s, n = 1024, 4
    c = s // n
    y, x = np.mgrid[0:s, 0:s]
    edge = np.minimum.reduce([x % c, c - 1 - x % c, y % c, c - 1 - y % c])
    seam = np.clip(edge / 3.0, 0, 1)
    a, b = (x + y) % 32, (x - y) % 32
    grip = np.where((x // 16 + y // 16) % 2 == 0, np.abs(a - 16) < 3, np.abs(b - 16) < 3) & (edge > 14)
    bolt = np.minimum.reduce([np.hypot(x % c - bx, y % c - by) for bx in (12, c - 13) for by in (12, c - 13)]) < 4
    tone = rng.random((n, n))[y // c, x // c]
    wear = np.clip(noise(s, 7) * 1.5 - 0.5, 0, 1) * noise(s, 80)
    shade = (0.80 + 0.14 * tone + 0.10 * grip + 0.18 * wear + 0.05 * noise(s, 200)) * (0.35 + 0.65 * seam) * (1 - 0.3 * bolt)
    save("sp_deck_b.png", tint(shade, (0.30, 0.325, 0.37)))
    save_normal("sp_deck_nm.png", seam + grip * 0.35 + bolt * 0.5, 1.6)


def hazard():
    s = 256
    y, x = np.mgrid[0:s, 0:s]
    stripe = ((x + y) // 64) % 2
    worn = 0.8 + 0.25 * noise(s, 30)
    save("sp_hazard_b.png", np.where(stripe[..., None], (0.98, 0.62, 0.04), (0.045, 0.05, 0.06)) * worn[..., None])


def windows():
    """Rows of cabin windows in a dark band"""
    s = 512
    image, glow = Image.new("RGB", (s, s), (38, 42, 52)), Image.new("RGB", (s, s))
    a, b = ImageDraw.Draw(image), ImageDraw.Draw(glow)
    for j in range(8):
        a.rectangle([0, j * 64, s, j * 64 + 2], fill=(20, 22, 28))
        x = 6
        while x < s - 20:
            w = int(rng.choice((14, 14, 14, 38)))
            if rng.random() < 0.82 and x + w < s - 4:
                lit = rng.random() < 0.7
                color = (255, 226, 178) if rng.random() < 0.72 else (170, 222, 255)
                k = 0.55 + 0.45 * rng.random()
                fill = tuple(int(v * k) for v in color) if lit else (10, 13, 20)
                a.rounded_rectangle([x, j * 64 + 20, x + w, j * 64 + 44], 5, fill=fill)
                if lit:
                    b.rounded_rectangle([x, j * 64 + 20, x + w, j * 64 + 44], 5, fill=fill)
            x += w + 10
    image.save(TEXTURES / "sp_windows_b.png", optimize=True)
    glow.save(TEXTURES / "sp_windows_e.png", optimize=True)


def pad():
    """A landing pad seen from above"""
    s, k = 1024, 2
    image = Image.new("RGB", (s * k, s * k), (52, 57, 68))
    d, m = ImageDraw.Draw(image), s * k // 2
    glow = Image.new("RGB", (s * k, s * k))
    g = ImageDraw.Draw(glow)

    def circle(draw, r, width, fill, start=0, stop=360):
        draw.arc([m - r, m - r, m + r, m + r], start, stop, fill=fill, width=width)

    circle(d, 1000, 70, (235, 158, 20))
    circle(d, 760, 26, (225, 230, 238))
    for i in range(12):
        circle(d, 690, 60, (225, 230, 238), i * 30 + 4, i * 30 + 14)
    for i in range(4):  # arrows towards the middle
        points = [(m + 560, m), (m + 640, m - 70), (m + 640, m + 70)]
        turn = np.pi / 2 * i
        d.polygon([(m + (x - m) * np.cos(turn) - (y - m) * np.sin(turn), m + (x - m) * np.sin(turn) + (y - m) * np.cos(turn)) for x, y in points], fill=(235, 158, 20))
    for draw, color in ((d, (120, 230, 255)), (g, (30, 190, 255))):
        circle(draw, 890, 16, color)
        circle(draw, 420, 14, color)
    # a rocket shaped mark
    d.polygon([(m, m - 300), (m + 90, m - 90), (m + 90, m + 90), (m + 220, m + 250), (m, m + 170), (m - 220, m + 250), (m - 90, m + 90), (m - 90, m - 90)], fill=(225, 230, 238))
    small = image.resize((s, s), Image.LANCZOS)
    worn = 0.82 + 0.2 * noise(s, 60) + 0.08 * noise(s, 200)
    save("sp_pad_b.png", np.asarray(small) / 255.0 * worn[..., None])
    glow.resize((s, s), Image.LANCZOS).save(TEXTURES / "sp_pad_e.png", optimize=True)


def number():
    """The number on the bow, on the same gray as the deck"""
    s = 512
    image = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(image)
    font = ImageFont.truetype("arialbd.ttf", 400)
    left, top, right, bottom = d.textbbox((0, 0), "07", font=font)
    d.text(((s - right - left) / 2, (s - bottom - top) / 2), "07", fill=255, font=font)
    mark = np.asarray(image.filter(ImageFilter.GaussianBlur(0.7))) / 255.0 * (0.75 + 0.3 * noise(s, 50))
    save("sp_number_b.png", mix(tint(0.8 + 0.2 * noise(s, 100), (0.17, 0.185, 0.21)), (0.93, 0.95, 0.98), np.clip(mark, 0, 1)))


def planet():
    """Bands of a gas giant, with storms"""
    w, h = 1024, 512
    lon, lat = np.meshgrid(np.linspace(0, 2 * np.pi, w, endpoint=False), np.linspace(-1, 1, h))
    swirl = sum(np.sin(lon * k + lat * f + p) / k for k, f, p in ((2, 9, 0.4), (3, -14, 2.0), (5, 22, 4.0), (9, -31, 1.0), (14, 40, 3.0)))
    t = lat * 7 + 0.16 * swirl
    bands = 0.5 + 0.28 * np.sin(t * 2.3) + 0.16 * np.sin(t * 5.1 + 1) + 0.09 * np.sin(t * 13 + swirl)
    for cx, cy, r in ((1.2, 0.33, 0.20), (4.1, -0.22, 0.12), (3.0, 0.52, 0.07)):
        d = np.hypot((lon - cx) * 0.7, (lat - cy) * 1.7) / r
        bands += np.exp(-d ** 2) * 0.5 * np.cos(d * 5)
    low, middle, high = np.array((0.36, 0.13, 0.20)), np.array((0.83, 0.45, 0.28)), np.array((0.99, 0.86, 0.68))
    b = np.clip(bands, 0, 1)
    save("sp_planet_b.png", np.where((b < 0.5)[..., None], mix(np.broadcast_to(low, (h, w, 3)), middle, np.clip(b * 2, 0, 1)),
                                     mix(np.broadcast_to(middle, (h, w, 3)), high, np.clip(b * 2 - 1, 0, 1))))


def material(name, factor=(1, 1, 1), texture=None, normal=None, rough=0.6, metal=0.0, glow=None, glowmap=None, ground=None, opacity=None):
    stage = {"baseColorFactor": [*factor, 1], "roughnessFactor": rough, "metallicFactor": metal, "useAnisotropic": True}
    if texture:
        stage["baseColorMap"] = f"/art/SumoMaterials/sp_{texture}_b.png"
    if normal:
        stage["normalMap"] = f"/art/SumoMaterials/sp_{normal}_nm.png"
    if glowmap:
        stage["emissiveMap"] = f"/art/SumoMaterials/sp_{glowmap}_e.png"
    if glow or glowmap:
        stage["emissiveFactor"] = list(glow or (1, 1, 1))
    result = {"name": name, "mapTo": name, "class": "Material", "Stages": [stage, {}, {}, {}], "translucentBlendOp": "None", "version": 1.5}
    if opacity:
        stage["baseColorFactor"][3] = opacity
        stage["opacityFactor"] = opacity
        result.update(translucent=True, translucentBlendOp="LerpAlpha", translucentZWrite=False, doubleSided=True, castShadows=False)
    if ground:
        result["groundType"] = ground
    return result


ROAD = "ASPHALT"  # everything you drive on has normal grip
MATERIALS = [
    material("sp_hull", texture="hull", normal="hull", rough=0.42, metal=0.15, ground=ROAD),
    material("sp_hull_gray", (0.42, 0.46, 0.54), texture="hull", normal="hull", rough=0.42, metal=0.4, ground=ROAD),
    material("sp_hull_dark", (0.13, 0.15, 0.19), texture="hull", normal="hull", rough=0.45, metal=0.5, ground=ROAD),
    material("sp_deck", texture="deck", normal="deck", rough=0.62, metal=0.2, ground=ROAD),
    material("sp_deck_light", (0.58, 0.61, 0.67), texture="hull", normal="deck", rough=0.6, metal=0.2, ground=ROAD),
    material("sp_hazard", texture="hazard", rough=0.55, ground=ROAD),
    material("sp_windows", texture="windows", glowmap="windows", rough=0.25, ground=ROAD),
    material("sp_pad", texture="pad", glowmap="pad", rough=0.6, ground=ROAD),
    material("sp_number", texture="number", rough=0.6, ground=ROAD),
    material("sp_blue", (0.03, 0.16, 0.52), rough=0.35, metal=0.2, ground=ROAD),
    material("sp_orange", (0.92, 0.27, 0.03), rough=0.38, metal=0.1, ground=ROAD),
    material("sp_yellow", (0.95, 0.58, 0.03), rough=0.45, metal=0.1, ground=ROAD),
    material("sp_white", (0.86, 0.88, 0.92), rough=0.4, ground=ROAD),
    material("sp_tank", (0.60, 0.24, 0.07), normal="hull", rough=0.85, ground=ROAD),
    material("sp_metal", (0.50, 0.53, 0.58), rough=0.28, metal=1.0, ground=ROAD),
    material("sp_black", (0.018, 0.02, 0.025), rough=0.35, ground=ROAD),
    material("sp_canopy", (0.015, 0.03, 0.06), rough=0.04, metal=0.6, glow=(0.0, 0.02, 0.05), ground=ROAD),
    material("sp_planet", texture="planet", rough=0.9, glow=(0.10, 0.05, 0.04)),
    material("sp_planet_ring", (0.85, 0.70, 0.55), rough=0.9, glow=(0.10, 0.07, 0.05), opacity=0.45),
    material("sp_shield", (0.25, 0.65, 1.0), rough=0.1, glow=(0.03, 0.16, 0.32), opacity=0.16),
    material("sp_glow_blue", (0.15, 0.65, 1.0), rough=0.4, glow=(0.05, 0.55, 1.0)),
    material("sp_glow_core", (0.75, 0.92, 1.0), rough=0.4, glow=(0.65, 0.9, 1.0)),
    material("sp_glow_orange", (1.0, 0.45, 0.08), rough=0.4, glow=(1.0, 0.33, 0.03)),
    material("sp_glow_white", (1.0, 0.97, 0.9), rough=0.4, glow=(1.0, 0.95, 0.85)),
    material("sp_glow_red", (1.0, 0.05, 0.03), rough=0.4, glow=(1.0, 0.03, 0.02)),
    material("sp_glow_green", (0.05, 1.0, 0.25), rough=0.4, glow=(0.03, 1.0, 0.18)),
]


def main():
    for draw in (hull, deck, hazard, windows, pad, number, planet):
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
