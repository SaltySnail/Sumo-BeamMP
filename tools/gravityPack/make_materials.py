"""Draws the gravity pack textures and writes their materials for every level.

Run from the repo root (needs numpy and Pillow): python tools/gravityPack/make_materials.py
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import skull

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "Client/art/SumoMaterials"
RELATIVE = Path("main/MissionGroup/gravityPack/main.materials.json")
rng = np.random.default_rng(1969)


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


def craters(s, count, low, high):
    """Seamless height map of bowls with raised rims"""
    y, x = np.mgrid[0:s, 0:s]
    height = np.zeros((s, s))
    for _ in range(count):
        cx, cy, r = rng.random() * s, rng.random() * s, low + (high - low) * rng.random() ** 3
        dx, dy = np.abs(x - cx), np.abs(y - cy)
        d = np.hypot(np.minimum(dx, s - dx), np.minimum(dy, s - dy)) / r
        height += np.where(d < 1, d ** 2 - 0.75, 0.25 * np.exp(-((d - 1) / 0.28) ** 2)) * (d < 2) * (0.4 + r / high)
    return height


def ground(name, base, dark, bowls, strength):
    s = 512
    height = craters(s, bowls, 7, 60) + noise(s, 9) * 0.7 + noise(s, 60) * 0.25
    tone = 0.72 + 0.2 * height + 0.12 * noise(s, 170)
    save(f"ga_{name}_b.png", mix(tint(tone, base), dark, np.clip(-height * 0.5, 0, 0.6)))
    save_normal(f"ga_{name}_nm.png", height, strength)


def rock(name, base, vein, strength):
    s = 512
    ridges = 1 - np.abs(noise(s, 6) * 2 - 1) * 0.6 - np.abs(noise(s, 17) * 2 - 1) * 0.4
    height = ridges + noise(s, 48) * 0.3 + noise(s, 130) * 0.12
    save(f"ga_{name}_b.png", mix(tint(0.35 + 0.6 * height, base), vein, np.clip((ridges - 0.86) * 5, 0, 0.5)))
    save_normal(f"ga_{name}_nm.png", height, strength)


def panel():
    s, n = 512, 4
    y, x = np.mgrid[0:s, 0:s]
    c = s // n
    wide = (y // c) % 2 == 0
    px = np.where(wide, x % (2 * c), x % c)
    w = np.where(wide, 2 * c, c)
    edge = np.minimum.reduce([px, w - 1 - px, y % c, c - 1 - y % c])
    seam = np.clip(edge / 3.0, 0, 1)
    bolt = np.minimum.reduce([np.hypot(px - bx, y % c - by) for bx in (12,) for by in (12, c - 13)]) < 3.5
    tone = rng.random((n, n))[y // c, np.where(wide, x // (2 * c), x // c)]
    save("ga_panel_b.png", tint((0.74 + 0.16 * tone + 0.08 * noise(s, 90) - 0.12 * noise(s, 5)) * (0.4 + 0.6 * seam) * (1 - 0.35 * bolt), (0.86, 0.88, 0.92)))
    save_normal("ga_panel_nm.png", seam + bolt * 0.8, 2)


def hazard():
    s = 256
    y, x = np.mgrid[0:s, 0:s]
    stripe = ((x + y) // 64) % 2
    worn = 0.8 + 0.25 * noise(s, 30)
    save("ga_hazard_b.png", np.where(stripe[..., None], (0.95, 0.66, 0.05), (0.05, 0.05, 0.06)) * worn[..., None])


def solar():
    s = 256
    y, x = np.mgrid[0:s, 0:s]
    line = (x % 32 < 2) | (y % 64 < 3)
    save("ga_solar_b.png", mix(tint(0.7 + 0.5 * noise(s, 8), (0.03, 0.07, 0.30)), (0.6, 0.65, 0.75), line * 0.8))


def earth():
    w, h = 1024, 512
    lon, lat = np.meshgrid(np.linspace(0, 2 * np.pi, w, endpoint=False), np.linspace(np.pi / 2, -np.pi / 2, h))
    p = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)

    def cloud(scale, octaves):  # waves in 3D, so there is no seam and no pinching at the poles
        total = np.zeros((h, w))
        for o in range(octaves):
            for _ in range(7):
                d = rng.normal(size=3)
                d /= np.linalg.norm(d)
                total += np.sin(p @ d * scale * 2 ** o + rng.random() * 6.3) / 1.7 ** o
        return total / 7

    land = cloud(2.6, 6) - 0.05
    green = mix(np.broadcast_to((0.10, 0.27, 0.08), (h, w, 3)), (0.52, 0.42, 0.22), np.clip(cloud(4, 4) + 0.3, 0, 1))
    image = mix(np.broadcast_to((0.02, 0.10, 0.34), (h, w, 3)), (0.05, 0.28, 0.5), np.clip(land * 3 + 1, 0, 1))
    image = np.where((land > 0)[..., None], green, image)
    image = mix(image, (0.95, 0.97, 1), np.clip((np.abs(lat) - 1.18 + cloud(8, 3) * 0.12) * 14, 0, 1))
    save("ga_earth_b.png", mix(image, (1, 1, 1), np.clip(cloud(5, 6) * 2.2 - 0.35, 0, 0.92)))


def asphalt():
    s = 512
    wet = np.clip(noise(s, 5) * 1.6 - 0.6, 0, 1)
    save("ga_asphalt_b.png", tint(0.75 + 0.35 * noise(s, 190) - 0.3 * wet, (0.085, 0.085, 0.115)))
    save_normal("ga_asphalt_nm.png", noise(s, 190), 0.8)


def windows(name, colors, lit):
    s, nx, ny = 512, 8, 16
    image, glow = Image.new("RGB", (s, s), (20, 21, 32)), Image.new("RGB", (s, s))
    a, b = ImageDraw.Draw(image), ImageDraw.Draw(glow)
    for i in range(nx):
        for j in range(ny):
            box = [i * 64 + 9, j * 32 + 7, i * 64 + 54, j * 32 + 24]
            if rng.random() < lit:
                k = (0.45 + 0.55 * rng.random())
                fill = tuple(int(v * k) for v in colors[rng.integers(len(colors))])
                a.rectangle(box, fill=fill)
                b.rectangle(box, fill=fill)
            else:
                a.rectangle(box, fill=(9, 11, 20))
    image.save(TEXTURES / f"ga_{name}_b.png", optimize=True)
    glow.save(TEXTURES / f"ga_{name}_e.png", optimize=True)


def planks(name, base, count, gap):
    s = 512
    y, x = np.mgrid[0:s, 0:s]
    c = s // count
    row = y // c
    joint = (x + rng.integers(0, s, count)[row]) % s
    edge = np.minimum.reduce([y % c, c - 1 - y % c, joint, s - 1 - joint])
    seam = np.clip(edge / gap, 0, 1)
    grain = np.take_along_axis(np.repeat(noise(s, 128)[:, :1], s, 1), y, 0) * 0.5 + noise(s, 6) * 0.3 + noise(s, 24) * 0.2
    tone = 0.75 + 0.35 * rng.random(count)[row]
    save(f"ga_{name}_b.png", tint(tone * (0.65 + 0.6 * grain) * (0.25 + 0.75 * seam), base))
    save_normal(f"ga_{name}_nm.png", seam + grain * 0.4, 2)


def sail():
    s = 1024
    image = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(image)
    for ax, ay, bx, by in ((230, 640, 794, 900), (794, 640, 230, 900)):  # crossed bones
        d.line([ax, ay, bx, by], fill=255, width=58)
        for ex, ey in ((ax, ay), (bx, by)):
            for o in (-30, 30):
                d.ellipse([ex - 44, ey + o - 44, ex + 44, ey + o + 44], fill=255)
    d.ellipse([292, 150, 732, 570], fill=255)
    d.rounded_rectangle([382, 480, 642, 690], 46, fill=255)
    for cx in (412, 612):
        d.ellipse([cx - 68, 330, cx + 68, 470], fill=0)
    d.polygon([(512, 470), (478, 545), (546, 545)], fill=0)
    for cx in (447, 512, 577):
        d.line([cx, 600, cx, 690], fill=0, width=12)
    mark = np.asarray(image.filter(ImageFilter.GaussianBlur(2))) / 255.0
    cloth = 0.8 + 0.2 * noise(s, 7) + 0.08 * noise(s, 250)
    save("ga_sail_b.png", mix(tint(cloth, (0.055, 0.05, 0.06)), (0.9, 0.86, 0.76), mark * cloth))


def lava():
    s = 512
    wx = noise(s, 5)
    cracks = np.minimum(np.abs(noise(s, 7) - 0.5), np.abs(noise(s, 11) * 0.6 + wx * 0.4 - 0.5)) * 2
    heat = np.clip(1 - cracks * 4.2, 0, 1) + 0.25 * wx
    rgb = np.stack([np.clip(heat * 1.5, 0, 1), np.clip(heat * 1.1 - 0.28, 0, 1) ** 1.3, np.clip(heat - 0.85, 0, 1)], -1)
    save("ga_lava_e.png", rgb)
    save("ga_lava_b.png", rgb * 0.6 + tint(0.5 + 0.5 * noise(s, 60), (0.10, 0.05, 0.04)))


def blocks():
    s, n = 512, 4
    y, x = np.mgrid[0:s, 0:s]
    c = s // n
    row = y // c
    sx = (x + (row % 2) * c) % s
    edge = np.minimum.reduce([sx % (2 * c), 2 * c - 1 - sx % (2 * c), y % c, c - 1 - y % c])
    joint = np.clip(edge / 7.0, 0, 1)
    grit = noise(s, 110) * 0.5 + noise(s, 20) * 0.5
    save("ga_blocks_b.png", tint((0.62 + 0.2 * rng.random((n, n))[row, sx // (2 * c)] + 0.25 * grit) * (0.45 + 0.55 * joint), (0.60, 0.55, 0.47)))
    save_normal("ga_blocks_nm.png", joint + 0.2 * grit, 2)


def walnut():
    s = 1024
    y, x = (np.mgrid[0:s, 0:s] + 0.5) / s * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    grain = np.sin((r * 26 + noise(s, 6) * 1.6) * np.pi * 2) * 0.5 + 0.5
    image = tint(0.7 + 0.25 * grain + 0.2 * noise(s, 160), (0.36, 0.17, 0.075))
    inlay = (np.abs(r - 0.93) < 0.012) | (np.abs(r - 0.36) < 0.01)
    tick = np.abs((a / (2 * np.pi) * 60 + 0.5) % 1 - 0.5) / 60 * 2 * np.pi * r < np.where(np.abs((a / (2 * np.pi) * 12 + 0.5) % 1 - 0.5) < 0.11, 0.011, 0.004)
    inlay |= tick & (r > 0.83) & (r < 0.9)
    points = np.abs(((a / (2 * np.pi) * 12) % 1) - 0.5) * 2  # a star of twelve rays around the glass
    star = (r > 0.38) & (r < 0.40 + 0.22 * points ** 2)
    save("ga_walnut_b.png", mix(mix(image, (0.62, 0.36, 0.14), star * 0.8), (0.88, 0.64, 0.25), inlay * 1.0))


def skull_bone():
    color, glow = skull.paint(2048)
    save("ga_skull_b.png", color)
    save("ga_skull_e.png", glow)


def material(name, factor=(1, 1, 1), texture=None, normal=None, rough=0.6, metal=0.0, glow=None, glowmap=None, ground=None, opacity=None, double=False):
    stage = {"baseColorFactor": [*factor, 1], "roughnessFactor": rough, "metallicFactor": metal, "useAnisotropic": True}
    if texture:
        stage["baseColorMap"] = f"/art/SumoMaterials/ga_{texture}_b.png"
    if normal:
        stage["normalMap"] = f"/art/SumoMaterials/ga_{normal}_nm.png"
    if glowmap:
        stage["emissiveMap"] = f"/art/SumoMaterials/ga_{glowmap}_e.png"
    if glow or glowmap:
        stage["emissiveFactor"] = list(glow or (1, 1, 1))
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
MATERIALS = [
    # MoonBase and AsteroidBelt
    material("ga_regolith", texture="regolith", normal="regolith", rough=0.95, ground=ROAD),
    material("ga_asteroid", texture="asteroid", normal="asteroid", rough=0.9, ground=ROAD),
    material("ga_panel", texture="panel", normal="panel", rough=0.45, metal=0.3, ground=ROAD),
    material("ga_panel_dark", (0.28, 0.31, 0.38), texture="panel", normal="panel", rough=0.4, metal=0.6, ground=ROAD),
    material("ga_hazard", texture="hazard", rough=0.55, ground=ROAD),
    material("ga_solar", texture="solar", rough=0.2, metal=0.3),
    material("ga_foil", (0.95, 0.62, 0.20), rough=0.25, metal=1.0, ground=ROAD),
    material("ga_earth", texture="earth", rough=0.6, glow=(0.05, 0.09, 0.16)),
    material("ga_glass", (0.55, 0.80, 1.0), rough=0.05, opacity=0.22),
    material("ga_crystal", (0.45, 0.20, 1.0), rough=0.15, glow=(0.28, 0.08, 0.9)),
    # MirrorCity
    material("ga_asphalt", texture="asphalt", normal="asphalt", rough=0.35, ground=ROAD),
    material("ga_windows_cool", texture="windows_cool", glowmap="windows_cool", rough=0.3, ground=ROAD),
    material("ga_windows_warm", texture="windows_warm", glowmap="windows_warm", rough=0.3, ground=ROAD),
    material("ga_concrete", (0.16, 0.16, 0.22), rough=0.8, ground=ROAD),
    material("ga_neon_pink", (1.0, 0.10, 0.55), rough=0.4, glow=(1.0, 0.04, 0.42)),
    material("ga_neon_cyan", (0.10, 0.90, 1.0), rough=0.4, glow=(0.02, 0.75, 1.0)),
    material("ga_neon_yellow", (1.0, 0.75, 0.15), rough=0.4, glow=(1.0, 0.55, 0.04)),
    # Hourglass
    material("ga_walnut", texture="walnut", rough=0.4, ground=ROAD),
    material("ga_wood", (0.62, 0.42, 0.34), texture="planks", normal="planks", rough=0.4, ground=ROAD),
    material("ga_brass", (0.90, 0.62, 0.25), rough=0.28, metal=1.0, ground=ROAD),
    material("ga_brass_plate", (0.72, 0.47, 0.20), texture="panel", normal="panel", rough=0.4, metal=0.8, ground=ROAD),
    material("ga_sand", texture="sand", normal="sand", rough=0.95, ground=ROAD),
    # VolcanoClimb
    material("ga_basalt", texture="basalt", normal="basalt", rough=0.9, ground=ROAD),
    material("ga_ash", texture="ash", normal="ash", rough=0.95, ground=ROAD),
    material("ga_lava", texture="lava", glowmap="lava", rough=0.7, ground=ROAD),
    material("ga_smoke", (0.22, 0.20, 0.21), rough=1.0),
    # PirateCove
    material("ga_planks", texture="planks", normal="planks", rough=0.75, ground=ROAD),
    material("ga_hull", (0.55, 0.42, 0.36), texture="planks", normal="planks", rough=0.7, ground=ROAD),
    material("ga_sail", texture="sail", rough=0.9, double=True),
    material("ga_blocks", texture="blocks", normal="blocks", rough=0.9, ground=ROAD),
    material("ga_bone", (0.80, 0.74, 0.60), normal="ash", rough=0.8, ground=ROAD),
    material("ga_skull", texture="skull", glowmap="skull", rough=0.8, ground=ROAD),
    material("ga_dark", (0.03, 0.03, 0.035), rough=0.5, ground=ROAD),
    material("ga_palm", (0.08, 0.34, 0.07), rough=0.7, double=True),
    material("ga_rope", (0.55, 0.42, 0.24), rough=0.9),
    material("ga_water", (0.02, 0.30, 0.42), rough=0.08, opacity=0.72),
]


def main():
    ground("regolith", (0.62, 0.62, 0.64), (0.24, 0.24, 0.26), 90, 3)
    ground("asteroid", (0.40, 0.34, 0.32), (0.12, 0.10, 0.11), 55, 5)
    ground("sand", (0.95, 0.80, 0.52), (0.72, 0.56, 0.32), 0, 1.5)
    ground("ash", (0.60, 0.57, 0.56), (0.34, 0.32, 0.32), 0, 2.5)
    rock("basalt", (0.27, 0.23, 0.24), (0.42, 0.20, 0.12), 6)
    for draw in (panel, hazard, solar, earth, asphalt, sail, lava, blocks, walnut, skull_bone):
        draw()
    windows("windows_cool", ((90, 220, 255), (150, 170, 255), (255, 90, 200)), 0.55)
    windows("windows_warm", ((255, 190, 90), (255, 225, 160), (255, 110, 60)), 0.5)
    planks("planks", (0.52, 0.33, 0.17), 8, 4.0)
    text = json.dumps({m["name"]: m for m in MATERIALS}, indent=2)
    levels = sorted(p for p in (ROOT / "Client/levels").iterdir() if p.is_dir())
    for target in [ROOT / "materialsToCopy", *levels]:
        path = target / RELATIVE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"{len(MATERIALS)} materials written for {len(levels)} levels")


if __name__ == "__main__":
    main()
