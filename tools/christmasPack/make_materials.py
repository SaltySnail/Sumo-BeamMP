"""Draws the Christmas pack textures and writes their materials for every level.

Run from the repo root (needs numpy and Pillow): python tools/christmasPack/make_materials.py
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "Client/art/SumoMaterials"
RELATIVE = Path("main/MissionGroup/christmasPack/main.materials.json")
rng = np.random.default_rng(2412)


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


def gingerbread():
    s = 512
    fine, soft = noise(s, 128), noise(s, 10)
    pores = np.clip((noise(s, 40) - 0.78) * 8, 0, 1)
    save("xp_gingerbread_b.png", tint((0.8 + 0.25 * soft + 0.14 * fine) * (1 - 0.35 * pores), (0.60, 0.31, 0.12)))
    save_normal("xp_gingerbread_nm.png", fine * 0.35 + soft - pores * 0.8, 2.0)


def snow():
    s = 512
    soft, fine = noise(s, 8), noise(s, 170)
    sparkle = np.clip((rng.random((s, s)) - 0.996) * 250, 0, 1)
    save("xp_snow_b.png", mix(tint(0.88 + 0.08 * soft + 0.05 * fine, (0.93, 0.96, 1.0)), (1, 1, 1), sparkle))
    save_normal("xp_snow_nm.png", soft * 2 + fine * 0.35 + noise(s, 40) * 0.6, 1.6)


def ice():
    s = 1024
    y, x = np.mgrid[0:s, 0:s]
    # cracks are the borders between random cells, warped so they are not straight
    wx, wy = x + 40 * noise(s, 10), y + 40 * noise(s, 10)
    first, second = np.full((s, s), 1e9), np.full((s, s), 1e9)
    for px, py in rng.random((16, 2)) * s:
        dx, dy = np.abs(wx - px) % s, np.abs(wy - py) % s
        d = np.hypot(np.minimum(dx, s - dx), np.minimum(dy, s - dy))
        second = np.minimum(second, np.maximum(d, first))
        first = np.minimum(first, d)
    crack = np.clip(1 - (second - first) / 7, 0, 1) * (0.35 + 0.65 * noise(s, 14))
    frost = np.clip(noise(s, 7) * 0.6 + noise(s, 48) * 0.5 - 0.35, 0, 1)
    base = tint(0.75 + 0.3 * noise(s, 5), (0.32, 0.62, 0.80))
    save("xp_ice_b.png", mix(mix(base, (0.80, 0.92, 0.98), frost * 0.75), (0.95, 0.99, 1), crack * 0.85))


def stripes():
    """Diagonal and seamless: wrapped around a tube it becomes a candy cane"""
    s = 512
    y, x = np.mgrid[0:s, 0:s] / s
    t = (x + y) % 1
    red = (t < 0.5).astype(float)
    thin = ((t > 0.70) & (t < 0.76)).astype(float)
    rgb = mix(np.ones((s, s, 3)) * (0.95, 0.93, 0.90), (0.72, 0.02, 0.04), red)
    save("xp_stripes_b.png", mix(rgb, (0.05, 0.40, 0.13), thin))


def mint():
    s = 1024
    y, x = (np.mgrid[0:s, 0:s] + 0.5) / s * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    wave = np.sin(a * 7 + r * 4.2)
    red = np.clip(wave * 9 * np.maximum(r, 0.05) + 0.5, 0, 1) * np.clip((r - 0.10) * 40, 0, 1)
    rgb = mix(np.ones((s, s, 3)) * (0.94, 0.92, 0.89), (0.74, 0.03, 0.05), red)
    save("xp_mint_b.png", rgb * (0.93 + 0.09 * noise(s, 40))[..., None])


def wafer():
    s, n = 512, 4
    y, x = np.mgrid[0:s, 0:s] / s
    groove = np.minimum(np.abs((x * n) % 1 - 0.5), np.abs((y * n) % 1 - 0.5))
    height = np.clip(groove / 0.07, 0, 1)
    save("xp_wafer_b.png", tint((0.55 + 0.45 * height) * (0.86 + 0.2 * noise(s, 60)), (0.86, 0.62, 0.30)))
    save_normal("xp_wafer_nm.png", height, 2.0)


def planks():
    s, n = 512, 4
    y, x = np.mgrid[0:s, 0:s]
    row = y * n // s
    edge = np.minimum(y % (s // n), s // n - 1 - y % (s // n))
    joint = np.clip(edge / 4, 0, 1)
    grain = np.repeat(rng.random((s, 1)), s, 1) * 0.5 + noise(s, 6) * 0.5
    grain = 0.6 * grain + 0.4 * np.sin((y + 14 * noise(s, 5)) * 0.55) ** 2
    tone = np.array([0.95, 0.82, 1.05, 0.9])[row]
    save("xp_planks_b.png", tint((0.72 + 0.32 * grain) * tone * (0.4 + 0.6 * joint), (0.70, 0.46, 0.24)))
    save_normal("xp_planks_nm.png", joint + 0.1 * grain, 1.5)
    # the same wood in grey, for the painted parts
    save("xp_paint_b.png", tint(0.80 + 0.22 * grain, (1, 1, 1)))


def flake(d, x, y, r, fill, width):
    for k in range(6):
        a = np.radians(60 * k + 30)
        c, s = np.cos(a), np.sin(a)
        d.line([x, y, x + c * r, y + s * r], fill=fill, width=width)
        for at, size in ((0.45, 0.30), (0.72, 0.22)):
            for turn in (-1, 1):
                b = a + turn * np.radians(55)
                px, py = x + c * r * at, y + s * r * at
                d.line([px, py, px + np.cos(b) * r * size, py + np.sin(b) * r * size], fill=fill, width=width)


def wrapping():
    s = 1024
    red = Image.new("RGB", (s, s), (158, 14, 22))
    d = ImageDraw.Draw(red)
    for ix in range(4):
        for iy in range(4):
            x, y = (ix + 0.5) * s / 4, (iy + 0.5) * s / 4
            if (ix + iy) % 2:
                flake(d, x, y, 92, (240, 232, 224), 9)
            else:
                d.ellipse([x - 22, y - 22, x + 22, y + 22], fill=(224, 170, 70))
    red.resize((512, 512), Image.LANCZOS).save(TEXTURES / "xp_wrap_red_b.png", optimize=True)
    y, x = np.mgrid[0:512, 0:512] / 512
    t = ((x + y) * 4) % 1
    rgb = mix(np.ones((512, 512, 3)) * (0.03, 0.30, 0.12), (0.90, 0.88, 0.82), ((t > 0.55) & (t < 0.75)).astype(float))
    save("xp_wrap_green_b.png", mix(rgb, (0.80, 0.55, 0.16), ((t > 0.88) & (t < 0.94)).astype(float)))


def letters():
    """X, M, A and S next to each other, for the toy blocks"""
    s = 256
    image = Image.new("RGB", (s * 4, s), (236, 214, 170))
    d = ImageDraw.Draw(image)
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 190)
    for i, (letter, fill) in enumerate(zip("XMAS", ((184, 20, 24), (18, 110, 48), (32, 76, 160), (206, 140, 24)))):
        d.rectangle([i * s, 0, i * s + s - 1, s - 1], outline=fill, width=22)
        d.text((i * s + s / 2, s / 2 + 4), letter, font=font, anchor="mm", fill=fill)
    image.save(TEXTURES / "xp_letters_b.png", optimize=True)


def pine():
    s = 512
    needles = noise(s, 160) * 0.6 + noise(s, 60) * 0.4
    save("xp_pine_b.png", tint(0.45 + 0.9 * needles, (0.045, 0.27, 0.12)))
    save_normal("xp_pine_nm.png", needles, 5)


def rink():
    w, h = 2048, 1134  # 85.2 x 47.2 m
    px = w / 85.2
    image = Image.new("RGB", (w, h), (214, 232, 242))
    d = ImageDraw.Draw(image)
    red, blue = (188, 30, 38), (34, 78, 176)
    cx, cy = w / 2, h / 2

    def line(x, width, fill):
        d.rectangle([cx + (x - width / 2) * px, 0, cx + (x + width / 2) * px, h], fill=fill)

    def circle(x, y, r, width, fill):
        d.ellipse([cx + (x - r) * px, cy + (y - r) * px, cx + (x + r) * px, cy + (y + r) * px], outline=fill, width=int(width * px))

    line(0, 0.5, red)
    for s in (-1, 1):
        line(s * 13, 0.5, blue)
        line(s * 37, 0.2, red)
        for t in (-1, 1):
            circle(s * 26, t * 11, 6.5, 0.2, red)
            circle(s * 26, t * 11, 0.7, 0.7, red)
        d.pieslice([cx + (s * 42 - 6) * px, cy - 6 * px, cx + (s * 42 + 6) * px, cy + 6 * px], 90 if s > 0 else 270, 270 if s > 0 else 450, fill=(150, 196, 232), outline=red, width=5)
    d.ellipse([cx - 7.5 * px, cy - 7.5 * px, cx + 7.5 * px, cy + 7.5 * px], fill=(224, 238, 246), outline=blue, width=6)
    flake(d, cx, cy, 6.6 * px, blue, 12)
    for _ in range(420):  # skate marks
        x, y, r = rng.random() * w, rng.random() * h, 60 + rng.random() * 300
        a = rng.random() * 360
        d.arc([x - r, y - r, x + r, y + r], a, a + 10 + rng.random() * 25, fill=(238, 247, 252), width=2)
    cloud = np.asarray(Image.fromarray((noise(1024, 9) * 255).astype("uint8")).resize((w, h), Image.BICUBIC)) / 255.0
    save("xp_rink_b.png", np.asarray(image) / 255.0 * (0.86 + 0.16 * cloud)[..., None])


def bark():
    s = 512
    y, x = np.mgrid[0:s, 0:s] / s
    wobble = noise(s, 5) * 0.10 + noise(s, 12) * 0.03
    ridge = np.abs(np.sin((x + wobble) * np.pi * 9)) ** 0.6
    fine = 0.5 + 0.5 * np.sin((x + wobble * 1.5) * np.pi * 54)
    height = ridge * 0.8 + fine * 0.2
    sugar = np.clip((noise(s, 60) * 0.6 + noise(s, 9) * 0.6 - 0.72) * 5, 0, 1) * ridge
    save("xp_bark_b.png", mix(tint(0.45 + 0.75 * height, (0.30, 0.135, 0.06)), (0.93, 0.92, 0.90), sugar * 0.75))
    save_normal("xp_bark_nm.png", height, 4)


def swirl():
    s = 1024
    y, x = (np.mgrid[0:s, 0:s] + 0.5) / s * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x) / (2 * np.pi)
    t = (r * 4.2 - a) % 1
    cream = np.clip((np.abs(t - 0.5) - 0.32) * 14, 0, 1) * np.clip((0.95 - r) * 30, 0, 1)
    sponge = tint(0.75 + 0.35 * noise(s, 90), (0.40, 0.19, 0.08))
    save("xp_swirl_b.png", mix(mix(sponge, (0.95, 0.89, 0.78), cream), (0.20, 0.09, 0.04), np.clip((r - 0.95) * 40, 0, 1)))


def signs():
    font = lambda size: ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", size)
    image = Image.new("RGB", (1024, 256), (150, 18, 24))
    d = ImageDraw.Draw(image)
    d.rectangle([12, 12, 1011, 243], outline=(240, 234, 224), width=12)
    d.text((512, 130), "NORTH POLE", font=font(140), anchor="mm", fill=(246, 240, 230))
    image.save(TEXTURES / "xp_sign_b.png", optimize=True)
    image = Image.new("RGB", (768, 512), (14, 16, 22))
    d = ImageDraw.Draw(image)
    d.rectangle([10, 10, 757, 501], outline=(196, 148, 60), width=10)
    d.text((384, 78), "25 : 12", font=font(96), anchor="mm", fill=(255, 196, 60))
    for x, name, score, fill in ((200, "NICE", "8", (60, 220, 90)), (568, "NAUGHTY", "9", (240, 50, 44))):
        d.text((x, 190), name, font=font(62), anchor="mm", fill=(236, 236, 236))
        d.text((x, 350), score, font=font(230), anchor="mm", fill=fill)
    image.save(TEXTURES / "xp_score_b.png", optimize=True)


def material(name, factor=(1, 1, 1), texture=None, normal=None, rough=0.6, metal=0.0, glow=None, ground=None, opacity=None):
    stage = {"baseColorFactor": [*factor, 1], "roughnessFactor": rough, "metallicFactor": metal, "useAnisotropic": True}
    if texture:
        stage["baseColorMap"] = f"/art/SumoMaterials/xp_{texture}_b.png"
    if normal:
        stage["normalMap"] = f"/art/SumoMaterials/xp_{normal}_nm.png"
    if glow:
        stage["emissiveFactor"] = list(glow)
    result = {"name": name, "mapTo": name, "class": "Material", "Stages": [stage, {}, {}, {}], "translucentBlendOp": "None", "version": 1.5}
    if opacity:
        stage["baseColorFactor"][3] = opacity
        stage["opacityFactor"] = opacity
        result.update(translucent=True, translucentBlendOp="LerpAlpha", translucentZWrite=False, doubleSided=True, castShadows=False)
    if ground:
        result["groundType"] = ground
    return result


MATERIALS = [
    # what you drive on: normal grip everywhere, except on the frozen lake
    material("xp_gingerbread", texture="gingerbread", normal="gingerbread", rough=0.9, ground="ASPHALT"),
    material("xp_mint", texture="mint", rough=0.3, ground="ASPHALT"),
    material("xp_wafer", texture="wafer", normal="wafer", rough=0.8, ground="ASPHALT"),
    material("xp_snow", texture="snow", normal="snow", rough=0.85, ground="ASPHALT"),
    material("xp_ice", texture="ice", rough=0.08, ground="ICE"),
    material("xp_planks", texture="planks", normal="planks", rough=0.6, ground="ASPHALT"),
    material("xp_wrap_red", texture="wrap_red", rough=0.35, ground="ASPHALT"),
    material("xp_wrap_green", texture="wrap_green", rough=0.35, ground="ASPHALT"),
    material("xp_rink", texture="rink", rough=0.07, ground="ICE"),
    material("xp_bark", texture="bark", normal="bark", rough=0.65, ground="ASPHALT"),
    # the rest
    material("xp_swirl", texture="swirl", rough=0.8),
    material("xp_sign", texture="sign", rough=0.5),
    material("xp_score", texture="score", rough=0.4, glow=(0.10, 0.10, 0.10)),
    material("xp_glacier", (0.42, 0.72, 0.90), texture="ice", rough=0.2),
    material("xp_crystal", (0.35, 0.75, 1.0), rough=0.1, glow=(0.05, 0.28, 0.5)),
    material("xp_icing", (0.96, 0.95, 0.93), rough=0.35),
    material("xp_stripes", texture="stripes", rough=0.2),
    material("xp_gum_red", (0.75, 0.03, 0.05), rough=0.25),
    material("xp_gum_green", (0.05, 0.50, 0.10), rough=0.25),
    material("xp_gum_yellow", (0.95, 0.60, 0.05), rough=0.25),
    material("xp_gum_purple", (0.40, 0.08, 0.50), rough=0.25),
    material("xp_wood", (0.42, 0.20, 0.09), texture="paint", rough=0.45),
    material("xp_red", (0.66, 0.03, 0.03), texture="paint", rough=0.35),
    material("xp_green", (0.03, 0.32, 0.12), texture="paint", rough=0.35),
    material("xp_blue", (0.04, 0.14, 0.45), texture="paint", rough=0.35),
    material("xp_cream", (0.93, 0.80, 0.60), texture="paint", rough=0.45),
    material("xp_dark", (0.03, 0.03, 0.035), rough=0.45),
    material("xp_gold", (0.95, 0.66, 0.22), rough=0.28, metal=1.0),
    material("xp_ribbon", (0.88, 0.58, 0.12), rough=0.3, metal=0.35),
    material("xp_pine", texture="pine", normal="pine", rough=0.9, ground="ASPHALT"),
    material("xp_carrot", (0.90, 0.33, 0.04), rough=0.6),
    material("xp_letters", texture="letters", rough=0.5),
    material("xp_glass", (0.75, 0.88, 1.0), rough=0.03, opacity=0.13),
    material("xp_glow_warm", (1.0, 0.70, 0.30), rough=0.4, glow=(1.0, 0.55, 0.16)),
    material("xp_glow_red", (0.9, 0.05, 0.04), rough=0.3, glow=(0.9, 0.04, 0.02)),
    material("xp_glow_green", (0.05, 0.8, 0.12), rough=0.3, glow=(0.03, 0.7, 0.08)),
    material("xp_glow_blue", (0.08, 0.25, 0.95), rough=0.3, glow=(0.04, 0.2, 0.95)),
]


def main():
    for draw in (gingerbread, snow, ice, stripes, mint, wafer, planks, wrapping, letters, pine, rink, bark, swirl, signs):
        draw()
    text = json.dumps({m["name"]: m for m in MATERIALS}, indent=2)
    levels = sorted(p for p in (ROOT / "Client/levels").iterdir() if p.is_dir())
    for target in [ROOT / "materialsToCopy", *levels]:
        path = target / RELATIVE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"{len(MATERIALS)} materials written for {len(levels)} levels")


main()
