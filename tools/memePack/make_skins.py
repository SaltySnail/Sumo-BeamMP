"""Draws the Meme Pack skins (one paint_design part per car) and writes their jbeam and materials.

Run from the repo root: python tools/memePack/make_skins.py [--preview]

How the art lands on the car: the script reads the car's 3D model (.dae) and UV template from the game's zip, bakes
for every texel of the skin texture (2nd UV channel, the one the skin layer uses) the 3D point and the face direction
it belongs to, and then projects flat drawings onto the car like a decal: one drawing for each side, one for the top,
the front and the back. So text always lands the right way up on the panels, whatever the UV islands look like.
The art covers the whole skin (no paint palette), like the vanilla police liveries.

--preview also writes renders of the skinned car and the texture with the UV template drawn over it into the temp
folder, to check the result without starting the game.

Set BEAMNG_DIR if the game isn't in I:\\SteamLibrary\\steamapps\\common\\BeamNG.drive.
All drawings are made here from circles, polygons and text: no images from elsewhere.
"""
import copy
import json
import math
import os
import pickle
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

GAME = Path(os.environ.get("BEAMNG_DIR", r"I:\SteamLibrary\steamapps\common\BeamNG.drive"))
OUT = Path("Client/vehicles")
TMP = Path(tempfile.gettempdir()) / "sumo_meme_pack"
SKIN = "sumomeme"
NS = "{http://www.collada.org/2005/11/COLLADASchema}"

FONT_FILES = ["impact.ttf", "ariblk.ttf", "arialbd.ttf"]


def font(size):
    for name in FONT_FILES:
        for path in (Path("C:/Windows/Fonts") / name, Path(name)):
            try:
                return ImageFont.truetype(str(path), int(size))
            except OSError:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------------------------------------------------
# The cars
# ---------------------------------------------------------------------------------------------------------------------
# dae: model file in the zip. size: texture size (the vanilla skins of pigeon and fullsize are 2:1).
# template: vanilla full livery material to copy (only the texture is changed). meshes: meshes painted, in this order
# (later ones win where meshes share texels), skip: name parts of meshes that are left out (longer variants).
# band: height range (m) of the main side text, below the windows.
CARS = {
    "autobello": dict(dae="autobello.dae", size=(2048, 2048), slot="paint_design", template="autobello.skin.carabinieri",
                      skip=["_cut", "hinge", "taillight"], band=(0.36, 0.86),
                      hide=["door_a", "fender_FL_b", "fender_FL_c", "fender_FL_d", "fender_FR_b", "fender_FR_c", "fender_FR_d",
                            "fender_RL_b", "fender_RL_c", "fender_RL_d", "fender_RR_b", "fender_RR_c", "fender_RR_d",
                            "bonnet_a", "bonnet_b", "bonnet_d", "bonnet_e", "bonnet_f", "tailgate_b", "tailgate_c"],
                      bg=(255, 226, 40), bg2=(255, 240, 120), ink=(30, 20, 60), accent=(70, 210, 230), accent2=(255, 120, 170)),
    "pigeon": dict(dae="pigeon.dae", size=(2048, 1024), slot="paint_design", template="pigeon.skin.streetcleaning",
                   skip=["lettering", "stab", "mirror_bracket", "bin", "case"], band=(0.34, 0.80),
                   hide=["box", "bedcover", "body_4w", "flare_F"],
                   bg=(255, 70, 160), bg2=(255, 120, 190), ink=(40, 10, 50), accent=(255, 230, 40), accent2=(80, 220, 255)),
    "fullsize": dict(dae="fullsize.dae", size=(2048, 1024), slot="skin_sedan", template="fullsize.skin_sedan.police",
                     extra_templates=["fullsize_aftermarket.skin_sedan.police"],
                     skip=["exhaust", "brakedisc", "hub", "spring", "shock", "arm", "tierod", "swaybar", "steeringbox",
                           "driveshaft", "axle", "frame", "fueltank", "radsupport", "innerfender", "antenna"],
                     band=(0.40, 0.92), hide=["hood_cowl", "hood_cut", "hood_sport", "bumper_F_", "spoiler", "airdam", "lip_F",
                                              "bumperbar"],
                     bg=(110, 40, 210), bg2=(135, 70, 230), ink=(25, 5, 45), accent=(255, 205, 30), accent2=(255, 90, 60)),
    "van": dict(dae="van.DAE", size=(2048, 2048), slot="paint_design", template="van.skin.police",
                skip=["_ext", "hood_cut", "intcarpet", "hinge", "cladding", "_kit", "_alt", "facelift", "_high", "_heavy", "step"],
                band=(0.55, 1.32), hide=["roofbox", "sides_b", "sides_d", "sides_e", "sidedoor", "slidingdoor", "van_cab",
                                         "hood_cut", "spoiler"],
                bg=(255, 140, 30), bg2=(255, 170, 70), ink=(50, 25, 10), accent=(255, 240, 210), accent2=(110, 60, 200)),
}

NAMES = {
    "autobello": ("Sneezy Bello", "Turbo Sneeze"),
    "pigeon": ("Boing Pigeon", "Giant Boing"),
    "fullsize": ("Honk Lord", "Horn of Doom"),
    "van": ("Absolute Chonk", "Belly Flop"),
}


# ---------------------------------------------------------------------------------------------------------------------
# Reading the game files
# ---------------------------------------------------------------------------------------------------------------------
def game_zip(model):
    return zipfile.ZipFile(GAME / "content" / "vehicles" / f"{model}.zip")


def load_mesh(model, dae=None, material=None):
    """{mesh name: (triangle points (n,3,3), triangle skin UVs (n,3,2))} of the car's main material.
    dae and material: for cars that are not in CARS (tools/superheroPack)."""
    TMP.mkdir(parents=True, exist_ok=True)
    cache = TMP / f"{material or model}_mesh.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    root = ET.fromstring(game_zip(model).read(f"vehicles/{model}/{dae or CARS[model]['dae']}"))
    materials = {m.get("id"): m.get("name") for m in root.iter(NS + "material")}
    geometries = {}
    for g in root.iter(NS + "geometry"):
        mesh = g.find(NS + "mesh")
        if mesh is None:
            continue
        sources = {}
        for s in mesh.findall(NS + "source"):
            arr = s.find(NS + "float_array")
            acc = s.find(f"{NS}technique_common/{NS}accessor")
            data = np.array(arr.text.split(), np.float32) if arr is not None and arr.text else np.zeros(0, np.float32)
            sources[s.get("id")] = data.reshape(-1, int(acc.get("stride")))
        vertices = {v.get("id"): i.get("source")[1:] for v in mesh.findall(NS + "vertices")
                    for i in v.findall(NS + "input") if i.get("semantic") == "POSITION"}
        prims = []
        for tag in ("triangles", "polylist"):
            for t in mesh.findall(NS + tag):
                p = t.find(NS + "p")
                if p is None or not p.text:
                    continue
                inputs = t.findall(NS + "input")
                idx = np.array(p.text.split(), np.int64).reshape(-1, max(int(i.get("offset")) for i in inputs) + 1)
                if tag == "polylist":
                    counts = np.array(t.find(NS + "vcount").text.split(), np.int64)
                    if not (counts == 3).all():
                        rows, at = [], 0
                        for c in counts:
                            for k in range(1, c - 1):
                                rows += [idx[at], idx[at + k], idx[at + k + 1]]
                            at += c
                        idx = np.array(rows)
                pos, uvs = None, []
                for i in inputs:
                    if i.get("semantic") == "VERTEX":
                        pos = (sources[vertices[i.get("source")[1:]]], int(i.get("offset")))
                    elif i.get("semantic") == "TEXCOORD":
                        uvs.append((int(i.get("set") or 0), sources[i.get("source")[1:]], int(i.get("offset"))))
                if pos is None or len(uvs) < 2:
                    continue  # no skin UV channel
                uvs.sort(key=lambda u: u[0])
                points = pos[0][idx[:, pos[1]]][:, :3].reshape(-1, 3, 3)
                uv = uvs[1][1][idx[:, uvs[1][2]]][:, :2].reshape(-1, 3, 2)
                prims.append((t.get("material"), points, uv))
        geometries[g.get("id")] = prims
    found = {}

    def walk(node, matrix):
        m = node.find(NS + "matrix")
        if m is not None:
            matrix = matrix @ np.array(m.text.split(), np.float64).reshape(4, 4)
        for ig in node.findall(NS + "instance_geometry"):
            binds = {im.get("symbol"): materials.get(im.get("target")[1:], im.get("target")[1:])
                     for im in ig.iter(NS + "instance_material")}
            for symbol, points, uv in geometries.get(ig.get("url")[1:], []):
                if binds.get(symbol, symbol) == (material or model):
                    flat = np.c_[points.reshape(-1, 3), np.ones(len(points) * 3)] @ matrix.T
                    found.setdefault(node.get("name"), []).append((flat[:, :3].reshape(-1, 3, 3), uv))
        for child in node.findall(NS + "node"):
            walk(child, matrix)

    for scene in root.iter(NS + "visual_scene"):
        for node in scene.findall(NS + "node"):
            walk(node, np.eye(4))
    result = {k: (np.concatenate([a for a, _ in v]), np.concatenate([b for _, b in v])) for k, v in found.items()}
    cache.write_bytes(pickle.dumps(result))
    return result


def painted_meshes(model):
    meshes = load_mesh(model)
    skip = CARS[model]["skip"]
    return {k: v for k, v in sorted(meshes.items()) if not any(s in k for s in skip)}


# ---------------------------------------------------------------------------------------------------------------------
# Baking: which 3D point is behind each texel
# ---------------------------------------------------------------------------------------------------------------------
def bake(meshes, size):
    w, h = size
    pos = np.zeros((h, w, 3), np.float32)
    nrm = np.zeros((h, w, 3), np.float32)
    mask = np.zeros((h, w), bool)
    for points, uv in meshes.values():
        normals = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
        normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
        xs_all = uv[:, :, 0] * w
        ys_all = (1 - uv[:, :, 1]) * h
        for i in range(len(points)):
            xs, ys = xs_all[i], ys_all[i]
            if xs.min() < -2 or xs.max() > w + 2 or ys.min() < -2 or ys.max() > h + 2:
                continue  # outside the skin texture (tiled UVs)
            x0, x1 = max(0, int(xs.min())), min(w - 1, int(math.ceil(xs.max())))
            y0, y1 = max(0, int(ys.min())), min(h - 1, int(math.ceil(ys.max())))
            if x1 < x0 or y1 < y0:
                continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            a = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            b = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
            c = 1 - a - b
            inside = (a >= -0.02) & (b >= -0.02) & (c >= -0.02)
            if not inside.any():
                continue
            p = a[..., None] * points[i, 0] + b[..., None] * points[i, 1] + c[..., None] * points[i, 2]
            pos[y0:y1 + 1, x0:x1 + 1][inside] = p[inside]
            nrm[y0:y1 + 1, x0:x1 + 1][inside] = normals[i]
            mask[y0:y1 + 1, x0:x1 + 1][inside] = True
    return pos, nrm, mask


def bounds(meshes):
    allp = np.concatenate([p.reshape(-1, 3) for p, _ in meshes.values()])
    return allp.min(0), allp.max(0)


# ---------------------------------------------------------------------------------------------------------------------
# Drawing helpers (canvas pixels)
# ---------------------------------------------------------------------------------------------------------------------
def text_fit(img, text, box, fill, stroke=(0, 0, 0), stroke_frac=0.07, angle=0, max_size=2000):
    """Big outlined text, as large as fits in box (x0, y0, x1, y1), centred, optionally tilted."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    probe = ImageDraw.Draw(Image.new("L", (8, 8)))
    lo, hi = 8, max_size
    while hi - lo > 2:
        mid = (lo + hi) // 2
        sw = max(2, int(mid * stroke_frac))
        l, t, r, b = probe.textbbox((0, 0), text, font=font(mid), stroke_width=sw)
        cos, sin = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
        tw, th = (r - l) * cos + (b - t) * sin, (r - l) * sin + (b - t) * cos
        if tw <= bw and th <= bh:
            lo = mid
        else:
            hi = mid
    size = lo
    sw = max(2, int(size * stroke_frac))
    f = font(size)
    l, t, r, b = probe.textbbox((0, 0), text, font=f, stroke_width=sw)
    layer = Image.new("RGBA", (r - l + 4, b - t + 4), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((2 - l, 2 - t), text, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(layer, (int((x0 + x1 - layer.width) / 2), int((y0 + y1 - layer.height) / 2)))


def googly_eye(d, cx, cy, r, look=(0.3, 0.2), outline=(0, 0, 0)):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255), outline=outline, width=max(3, int(r * 0.12)))
    pr = r * 0.48
    px, py = cx + look[0] * (r - pr) * 1.1, cy + look[1] * (r - pr) * 1.1
    d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(10, 10, 10))
    hr = pr * 0.3
    d.ellipse((px - pr * 0.45 - hr, py - pr * 0.45 - hr, px - pr * 0.45 + hr, py - pr * 0.45 + hr), fill=(255, 255, 255))


def burst(d, cx, cy, r_in, r_out, points, fill, outline=(0, 0, 0), width=8, turn=0.0):
    pts = []
    for k in range(points * 2):
        r = r_out if k % 2 == 0 else r_in
        a = math.pi * k / points + turn
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon(pts, fill=fill, outline=outline, width=width)


def speed_lines(d, x_from, x_to, y0, y1, n, color, width, seed=1):
    rnd = np.random.default_rng(seed)
    for k in range(n):
        y = y0 + (y1 - y0) * (k + 0.5) / n
        a = x_from + (x_to - x_from) * rnd.uniform(0, 0.35)
        b = x_to - (x_to - x_from) * rnd.uniform(0, 0.3)
        d.line((a, y, b, y), fill=color, width=width)
        d.ellipse((a - width / 2, y - width / 2, a + width / 2, y + width / 2), fill=color)
        d.ellipse((b - width / 2, y - width / 2, b + width / 2, y + width / 2), fill=color)


def nose(d, cx, cy, s, facing=-1, skin=(255, 170, 150), ink=(40, 20, 30)):
    """A big cartoon nose seen from the side, pointing towards facing (-1 left, 1 right), nostril at the bottom."""
    w = max(4, int(s * 0.06))
    f = facing
    # bridge and tip
    pts = [(cx - f * 0.35 * s, cy - 0.85 * s), (cx + f * 0.25 * s, cy - 0.2 * s), (cx + f * 0.62 * s, cy + 0.25 * s),
           (cx + f * 0.55 * s, cy + 0.55 * s), (cx - f * 0.1 * s, cy + 0.6 * s), (cx - f * 0.45 * s, cy + 0.45 * s)]
    d.polygon(pts, fill=skin, outline=ink, width=w)
    d.ellipse((cx + f * 0.25 * s - 0.42 * s, cy + 0.05 * s, cx + f * 0.25 * s + 0.42 * s, cy + 0.65 * s),
              fill=skin, outline=ink, width=w)
    d.ellipse((cx - f * 0.6 * s - 0.28 * s, cy + 0.18 * s, cx - f * 0.6 * s + 0.28 * s, cy + 0.62 * s),
              fill=skin, outline=ink, width=w)
    # nostril and shine
    d.ellipse((cx + f * 0.05 * s - 0.17 * s, cy + 0.38 * s, cx + f * 0.05 * s + 0.17 * s, cy + 0.55 * s), fill=ink)
    d.ellipse((cx + f * 0.32 * s - 0.1 * s, cy + 0.12 * s, cx + f * 0.32 * s + 0.1 * s, cy + 0.24 * s),
              fill=(255, 235, 230))


def sneeze_spray(d, x, y, length, facing, color, outline, seed=3, spread=0.5, count=26):
    rnd = np.random.default_rng(seed)
    for k in range(count):
        t = rnd.uniform(0.1, 1)
        ang = rnd.uniform(-spread, spread)
        px = x + facing * length * t * math.cos(ang)
        py = y + length * t * math.sin(ang) + length * 0.15 * t * t
        r = length * (0.02 + 0.05 * rnd.uniform() * (1.2 - t))
        d.ellipse((px - r, py - r, px + r, py + r), fill=color, outline=outline, width=max(2, int(r * 0.2)))


def spring(d, x, y_top, y_bot, width, coils, color, ink):
    """A coil spring standing up between y_top and y_bot."""
    pts = [(x, y_bot)]
    for k in range(coils * 2 + 1):
        t = (k + 0.5) / (coils * 2 + 1)
        pts.append((x + (width / 2 if k % 2 == 0 else -width / 2), y_bot + (y_top - y_bot) * t))
    pts.append((x, y_top))
    lw = max(6, int(width * 0.16))
    d.line(pts, fill=ink, width=lw + 10, joint="curve")
    d.line(pts, fill=color, width=lw, joint="curve")
    pad = width * 0.7
    d.rounded_rectangle((x - pad, y_top - lw * 1.3, x + pad, y_top + lw * 0.3), radius=lw // 2, fill=color, outline=ink, width=5)
    d.rounded_rectangle((x - pad, y_bot - lw * 0.3, x + pad, y_bot + lw * 1.3), radius=lw // 2, fill=color, outline=ink, width=5)


def horn(d, cx, cy, s, facing, bulb=(230, 40, 40), brass=(255, 200, 40), ink=(30, 10, 10)):
    """A squeeze horn: rubber bulb, brass tube, flared bell opening towards facing."""
    f = facing
    w = max(4, int(s * 0.05))
    bx = cx - f * 0.75 * s
    d.ellipse((bx - 0.38 * s, cy - 0.38 * s, bx + 0.38 * s, cy + 0.38 * s), fill=bulb, outline=ink, width=w)
    d.ellipse((bx - 0.2 * s - 0.08 * s, cy - 0.22 * s, bx - 0.2 * s + 0.08 * s, cy - 0.08 * s), fill=(255, 150, 150))
    d.rectangle((min(bx, cx + f * 0.3 * s), cy - 0.09 * s, max(bx, cx + f * 0.3 * s), cy + 0.09 * s),
                fill=brass, outline=ink, width=w)
    bell = [(cx + f * 0.25 * s, cy - 0.1 * s), (cx + f * 0.95 * s, cy - 0.55 * s),
            (cx + f * 0.95 * s, cy + 0.55 * s), (cx + f * 0.25 * s, cy + 0.1 * s)]
    d.polygon(bell, fill=brass, outline=ink, width=w)
    d.ellipse((cx + f * 0.95 * s - 0.14 * s, cy - 0.55 * s, cx + f * 0.95 * s + 0.14 * s, cy + 0.55 * s),
              fill=(200, 140, 20), outline=ink, width=w)


def sound_waves(d, cx, cy, s, facing, color, n=3, width=None):
    width = width or max(6, int(s * 0.08))
    for k in range(n):
        r = s * (0.5 + 0.45 * k)
        box = (cx - r, cy - r, cx + r, cy + r)
        start, end = (-40, 40) if facing > 0 else (140, 220)
        d.arc(box, start, end, fill=(0, 0, 0), width=width + 8)
        d.arc(box, start, end, fill=color, width=width)


def crown(d, cx, cy, s, gold=(255, 205, 30), ink=(40, 20, 0), gems=((230, 40, 60), (40, 160, 255), (60, 200, 90))):
    w = max(4, int(s * 0.05))
    pts = [(cx - s, cy + 0.5 * s), (cx - s, cy - 0.35 * s), (cx - 0.55 * s, cy + 0.05 * s), (cx, cy - 0.65 * s),
           (cx + 0.55 * s, cy + 0.05 * s), (cx + s, cy - 0.35 * s), (cx + s, cy + 0.5 * s)]
    d.polygon(pts, fill=gold, outline=ink, width=w)
    for k, gx in enumerate((-0.55, 0, 0.55)):
        r = 0.13 * s
        d.ellipse((cx + gx * s - r, cy + 0.22 * s - r, cx + gx * s + r, cy + 0.22 * s + r), fill=gems[k], outline=ink, width=3)
    for px, py in ((-1, -0.35), (0, -0.65), (1, -0.35)):
        r = 0.1 * s
        d.ellipse((cx + px * s - r, cy + py * s - r, cx + px * s + r, cy + py * s + r), fill=gold, outline=ink, width=3)


def chonk(d, cx, cy, r, fur=(255, 160, 50), belly=(255, 235, 200), ink=(50, 25, 10), stripe=(220, 110, 20), facing=-1):
    """A very round cartoon cat blob (own drawing): body, ears, face, tiny paws, tail."""
    w = max(5, int(r * 0.05))
    f = facing
    # tail: a thick curl behind the body
    tx = cx - f * 0.9 * r
    box = (tx - 0.4 * r, cy - 0.55 * r, tx + 0.4 * r, cy + 0.45 * r)
    start, end = (90, 250) if f > 0 else (-70, 90)
    d.arc(box, start, end, fill=ink, width=int(r * 0.2) + 2 * w)
    d.arc(box, start, end, fill=fur, width=int(r * 0.2))
    # ears
    for ex in (-0.5, 0.45):
        ear = [(cx + ex * r - 0.28 * r, cy - 0.72 * r), (cx + ex * r + 0.05 * r, cy - 1.22 * r), (cx + ex * r + 0.3 * r, cy - 0.68 * r)]
        d.polygon(ear, fill=fur, outline=ink, width=w)
        inner = [(cx + ex * r - 0.15 * r, cy - 0.76 * r), (cx + ex * r + 0.05 * r, cy - 1.05 * r), (cx + ex * r + 0.18 * r, cy - 0.74 * r)]
        d.polygon(inner, fill=(255, 150, 170))
    # body
    d.ellipse((cx - r * 1.05, cy - r * 0.9, cx + r * 1.05, cy + r * 0.92), fill=fur, outline=ink, width=w)
    d.ellipse((cx - r * 0.62, cy - r * 0.05, cx + r * 0.62, cy + r * 0.88), fill=belly)
    for k, sx in enumerate((-0.25, 0, 0.25)):
        d.line([(cx + sx * r - 0.05 * r, cy - 0.88 * r), (cx + sx * r, cy - 0.66 * r)], fill=stripe, width=int(r * 0.07))
    # face
    for ex in (-0.33, 0.33):
        er = 0.17 * r
        d.ellipse((cx + ex * r - er, cy - 0.45 * r - er, cx + ex * r + er, cy - 0.45 * r + er), fill=(255, 255, 255), outline=ink, width=w)
        pr = 0.09 * r
        d.ellipse((cx + ex * r - pr + f * 0.04 * r, cy - 0.43 * r - pr, cx + ex * r + pr + f * 0.04 * r, cy - 0.43 * r + pr), fill=ink)
    d.polygon([(cx - 0.07 * r, cy - 0.28 * r), (cx + 0.07 * r, cy - 0.28 * r), (cx, cy - 0.2 * r)], fill=(240, 100, 130))
    d.arc((cx - 0.16 * r, cy - 0.3 * r, cx, cy - 0.12 * r), 20, 160, fill=ink, width=w)
    d.arc((cx, cy - 0.3 * r, cx + 0.16 * r, cy - 0.12 * r), 20, 160, fill=ink, width=w)
    for side in (-1, 1):
        for k in range(3):
            y = cy - 0.27 * r + k * 0.06 * r
            d.line([(cx + side * 0.2 * r, y), (cx + side * 0.58 * r, y - 0.06 * r + k * 0.06 * r)], fill=ink, width=max(2, w // 2))
    # blush and paws
    for ex in (-0.55, 0.55):
        d.ellipse((cx + ex * r - 0.1 * r, cy - 0.25 * r, cx + ex * r + 0.1 * r, cy - 0.15 * r), fill=(255, 130, 130))
    for px in (-0.45, 0.45):
        d.ellipse((cx + px * r - 0.2 * r, cy + 0.72 * r, cx + px * r + 0.2 * r, cy + 0.98 * r), fill=fur, outline=ink, width=w)


# ---------------------------------------------------------------------------------------------------------------------
# Canvases: one flat drawing per direction, in metres
# ---------------------------------------------------------------------------------------------------------------------
PPM = 600  # canvas pixels per metre


class Canvas:
    """A drawing that is projected onto one side of the car.

    u runs across the drawing from the viewer's left to right, v from top to bottom, both in metres from the corner.
    along(a) gives the canvas x of a point at fraction a of the car length from the front (sides only), z(h) the
    canvas y of a height in metres (sides, front, back)."""

    def __init__(self, view, lo, hi):
        self.view, self.lo, self.hi = view, lo, hi
        if view in ("left", "right"):
            self.w_m, self.h_m = hi[1] - lo[1], hi[2] - lo[2]
        elif view == "top":
            self.w_m, self.h_m = hi[0] - lo[0], hi[1] - lo[1]
        else:
            self.w_m, self.h_m = hi[0] - lo[0], hi[2] - lo[2]
        self.img = Image.new("RGBA", (int(self.w_m * PPM) + 1, int(self.h_m * PPM) + 1), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    @property
    def W(self):
        return self.img.width

    @property
    def H(self):
        return self.img.height

    def along(self, a):  # sides: front of the car is on the left of the left side's drawing, right of the right side's
        return (a if self.view == "left" else 1 - a) * self.W

    def facing(self):  # direction (-1/+1 in canvas x) the car drives to
        return -1 if self.view == "left" else 1

    def z(self, h):
        return (self.hi[2] - h) * PPM

    def y(self, a):  # top: canvas y of fraction a of the car length from the front
        return a * self.H

    def x(self, m):  # top, front, back: canvas x of a point m metres right of the centre line, as the viewer sees it
        centre = -self.lo[0] * PPM if self.view == "front" else self.hi[0] * PPM
        return centre + m * PPM

    def box(self, half_width, v0, v1):
        """top: a box half_width (m) to each side of the centre line from fraction v0 to v1 of the length;
        front/back: from height v1 down to v0 (m)."""
        if self.view == "top":
            return self.x(-half_width), self.y(v0), self.x(half_width), self.y(v1)
        return self.x(-half_width), self.z(v1), self.x(half_width), self.z(v0)

    def uv(self, pos):
        """Canvas pixel coordinates of 3D points."""
        lo, hi = self.lo, self.hi
        x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
        if self.view == "left":  # seen from +x: front (-y) on the left
            return (y - lo[1]) * PPM, (hi[2] - z) * PPM
        if self.view == "right":  # seen from -x: front on the right
            return (hi[1] - y) * PPM, (hi[2] - z) * PPM
        if self.view == "top":  # seen from above, front at the top, the car's left (+x) on the left
            return (hi[0] - x) * PPM, (y - lo[1]) * PPM
        if self.view == "front":  # seen from the front: the car's right (-x) on the left
            return (x - lo[0]) * PPM, (hi[2] - z) * PPM
        return (hi[0] - x) * PPM, (hi[2] - z) * PPM  # back


def sample(img, cu, cv):
    """Bilinear RGBA sample of a canvas at float pixel coordinates."""
    arr = np.asarray(img).astype(np.float32)
    h, w = arr.shape[:2]
    cu = np.clip(cu - 0.5, 0, w - 1.001)
    cv = np.clip(cv - 0.5, 0, h - 1.001)
    x0, y0 = cu.astype(int), cv.astype(int)
    fx, fy = (cu - x0)[..., None], (cv - y0)[..., None]
    return (arr[y0, x0] * (1 - fx) * (1 - fy) + arr[y0, x0 + 1] * fx * (1 - fy)
            + arr[y0 + 1, x0] * (1 - fx) * fy + arr[y0 + 1, x0 + 1] * fx * fy)


def classify(pos, nrm, mask, lo, hi):
    n = np.abs(nrm)
    mid = (lo + hi) / 2
    top = mask & (n[..., 2] > 0.6) & (pos[..., 2] > lo[2] + (hi[2] - lo[2]) * 0.4)
    side = mask & ~top & (n[..., 0] >= n[..., 1] * 0.8)
    return {
        "top": top,
        "left": side & (pos[..., 0] > 0),
        "right": side & (pos[..., 0] <= 0),
        "front": mask & ~top & ~side & (pos[..., 1] < mid[1]),
        "back": mask & ~top & ~side & (pos[..., 1] >= mid[1]),
    }


def background(pos, car, period=0.42):
    """Diagonal stripes in 3D, so they run on across panels and seams."""
    s = (pos[..., 1] * 0.8 + pos[..., 2] * 0.6 + pos[..., 0] * 0.15) / period
    frac = s - np.floor(s)
    t = np.clip((np.abs(frac - 0.5) - 0.2) * 25, 0, 1)[..., None]  # soft edged stripes
    return np.array(car["bg"], np.float32) * t + np.array(car["bg2"], np.float32) * (1 - t)


# ---------------------------------------------------------------------------------------------------------------------
# The four designs
# ---------------------------------------------------------------------------------------------------------------------
def band_box(c, car, a0, a1, z0=None, z1=None):
    """Side drawings: box from fraction a0 to a1 of the car length (from the front), heights z0 to z1 (m)."""
    z0 = car["band"][0] if z0 is None else z0
    z1 = car["band"][1] if z1 is None else z1
    xa, xb = sorted((c.along(a0), c.along(a1)))
    return xa, c.z(z1), xb, c.z(z0)


WHITE = (255, 255, 255)


def design_autobello(c, car):
    """Sneezy Bello: a sneezing face on the front, ACHOO with spray and speed lines on the sides."""
    ink, acc, acc2 = car["ink"], car["accent"], car["accent2"]
    if c.view in ("left", "right"):
        f = c.facing()
        speed_lines(c.d, c.along(0.6), c.along(0.98), c.z(0.8), c.z(0.42), 4, (255, 255, 255, 210), 20)
        sneeze_spray(c.d, c.along(0.2), c.z(0.62), 0.3 * PPM, -f, acc + (255,), ink, seed=4 if f < 0 else 7, count=16)
        text_fit(c.img, "ACHOO!", band_box(c, car, 0.25, 0.76), WHITE, ink, angle=4 * -f)
        text_fit(c.img, "MUCH PUSH", band_box(c, car, 0.32, 0.6, 0.22, 0.36), acc2, ink)
    elif c.view == "top":
        googly_eye(c.d, c.x(-0.24), c.y(0.12), 0.13 * PPM, look=(0.2, -0.5))  # on the bonnet
        googly_eye(c.d, c.x(0.24), c.y(0.12), 0.13 * PPM, look=(-0.4, -0.4))
        text_fit(c.img, "ACHOO", c.box(0.42, 0.19, 0.31), WHITE, ink, angle=180)  # reads from the front
        text_fit(c.img, "VERY ZONE", c.box(0.5, 0.40, 0.53), WHITE, ink)  # roof
        text_fit(c.img, "WOW", c.box(0.4, 0.56, 0.7), acc2, ink)
    elif c.view == "front":
        nose(c.d, c.x(0), c.z(0.6), 0.13 * PPM, facing=1, ink=ink)
        sneeze_spray(c.d, c.x(0.06), c.z(0.45), 0.35 * PPM, 1, acc + (255,), ink, seed=11, count=10)
        sneeze_spray(c.d, c.x(-0.06), c.z(0.45), 0.35 * PPM, -1, acc + (255,), ink, seed=12, count=10)
    else:
        text_fit(c.img, "NO BRAKES", c.box(0.5, 0.74, 0.98), WHITE, ink)
        text_fit(c.img, "BLESS YOU", c.box(0.45, 0.36, 0.56), acc2, ink)


def design_pigeon(c, car):
    """Boing Pigeon: BOING in a comic burst, coil springs, googly eyes on the bonnet."""
    ink, acc, acc2 = car["ink"], car["accent"], car["accent2"]
    if c.view in ("left", "right"):
        f = c.facing()
        # cab: door and front fender
        burst(c.d, c.along(0.38), c.z(0.6), 0.3 * PPM, 0.46 * PPM, 14, acc + (255,), ink, width=10)
        text_fit(c.img, "BOING!", band_box(c, car, 0.18, 0.56, 0.36, 0.86), WHITE, ink, angle=-6 * f)
        # pickup bed side, and the box above it when one is fitted
        text_fit(c.img, "SUCH JUMP", band_box(c, car, 0.60, 0.97, 0.56, 0.76), acc, ink)
        for a in (0.62, 0.95):
            spring(c.d, c.along(a), c.z(0.52), c.z(0.27), 0.08 * PPM, 3, acc2, ink)
        for a in (0.64, 0.92):
            spring(c.d, c.along(a), c.z(1.42), c.z(0.86), 0.12 * PPM, 4, acc2, ink)
        text_fit(c.img, "BOING", band_box(c, car, 0.68, 0.88, 0.92, 1.2), WHITE, ink)
        text_fit(c.img, "BOING", band_box(c, car, 0.68, 0.88, 1.18, 1.46), acc, ink)
    elif c.view == "top":
        googly_eye(c.d, c.x(-0.24), c.y(0.15), 0.13 * PPM, look=(0.3, -0.5))  # on the bonnet
        googly_eye(c.d, c.x(0.24), c.y(0.15), 0.13 * PPM, look=(-0.3, -0.5))
        text_fit(c.img, "BOING", c.box(0.45, 0.395, 0.54), WHITE, ink)  # cab roof
        burst(c.d, c.x(0), c.y(0.78), 0.33 * PPM, 0.55 * PPM, 12, acc + (255,), ink, width=10)  # box roof
        text_fit(c.img, "WOW", c.box(0.3, 0.71, 0.85), WHITE, ink)
    elif c.view == "back":
        text_fit(c.img, "I BOUNCE", c.box(0.5, 0.45, 0.75), WHITE, ink)  # tailgate
        text_fit(c.img, "I BOUNCE", c.box(0.48, 0.95, 1.4), WHITE, ink)  # cab back / box door


def design_fullsize(c, car):
    """Honk Lord: a squeeze horn blasting sound waves, HONK, a crown on the roof."""
    ink, acc, acc2 = car["ink"], car["accent"], car["accent2"]
    if c.view in ("left", "right"):
        f = c.facing()
        horn(c.d, c.along(0.32), c.z(0.6), 0.19 * PPM, f, ink=ink)
        sound_waves(c.d, c.along(0.32) + f * 0.22 * PPM, c.z(0.6), 0.16 * PPM, f, WHITE)
        text_fit(c.img, "HONK!", band_box(c, car, 0.38, 0.69, 0.28, 0.9), acc, ink, angle=3 * -f)
        crown(c.d, c.along(0.87), c.z(0.8), 0.13 * PPM)
        text_fit(c.img, "LORD", band_box(c, car, 0.79, 0.97, 0.42, 0.66), WHITE, ink)
    elif c.view == "top":
        googly_eye(c.d, c.x(-0.4), c.y(0.08), 0.16 * PPM, look=(0.5, -0.3))  # on the bonnet
        googly_eye(c.d, c.x(0.4), c.y(0.08), 0.16 * PPM, look=(0.1, -0.5))
        text_fit(c.img, "HONK", c.box(0.6, 0.13, 0.28), acc, ink, angle=180)  # reads from the front
        crown(c.d, c.x(0), c.y(0.565), 0.4 * PPM)  # roof
        text_fit(c.img, "MUCH LOUD", c.box(0.6, 0.81, 0.92), WHITE, ink)  # boot lid
    elif c.view == "back":
        text_fit(c.img, "HONK IF U DARE", c.box(0.55, 0.78, 0.98), acc, ink)


def design_van(c, car):
    """Absolute Chonk: a very round cat on the sides and the roof, CHONK and THICC."""
    ink, acc, acc2 = car["ink"], car["accent"], car["accent2"]
    if c.view in ("left", "right"):
        f = c.facing()
        text_fit(c.img, "CHONK", band_box(c, car, 0.18, 0.56), WHITE, ink, angle=-3 * f)
        chonk(c.d, c.along(0.67), c.z(1.02), 0.36 * PPM, facing=f, ink=ink)
        text_fit(c.img, "THICC", band_box(c, car, 0.8, 0.97, 1.0, 1.32), acc2, WHITE)
    elif c.view == "top":
        googly_eye(c.d, c.x(-0.32), c.y(0.1), 0.15 * PPM, look=(0.3, -0.5))  # on the bonnet
        googly_eye(c.d, c.x(0.32), c.y(0.1), 0.15 * PPM, look=(-0.3, -0.5))
        text_fit(c.img, "ABSOLUTE", c.box(0.62, 0.34, 0.45), WHITE, ink)  # roof
        text_fit(c.img, "UNIT", c.box(0.55, 0.47, 0.62), WHITE, ink)
        chonk(c.d, c.x(0), c.y(0.8), 0.45 * PPM, ink=ink)
    elif c.view == "back":
        text_fit(c.img, "OH LAWD", c.box(0.62, 1.0, 1.22), WHITE, ink)  # rear doors, under the windows
        text_fit(c.img, "HE COMIN", c.box(0.62, 0.72, 0.97), WHITE, ink)


DESIGNS = {"autobello": design_autobello, "pigeon": design_pigeon, "fullsize": design_fullsize, "van": design_van}


# ---------------------------------------------------------------------------------------------------------------------
# Putting it together
# ---------------------------------------------------------------------------------------------------------------------
def dilate(rgb, mask, steps=8):
    """Spread the painted texels a few pixels into the empty space, so mipmaps don't bleed in other colours."""
    rgb, mask = rgb.copy(), mask.copy()
    for _ in range(steps):
        grown = mask.copy()
        acc = np.zeros_like(rgb)
        cnt = np.zeros(mask.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            m = np.roll(mask, (dy, dx), (0, 1))
            c = np.roll(rgb, (dy, dx), (0, 1))
            acc += c * m[..., None]
            cnt += m
        new = ~mask & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][:, None]
        grown |= new
        mask = grown
    return rgb, mask


def make_texture(model):
    car = CARS[model]
    meshes = painted_meshes(model)
    lo, hi = bounds(meshes)
    pos, nrm, mask = bake(meshes, car["size"])
    regions = classify(pos, nrm, mask, lo, hi)
    rgb = background(pos, car)
    canvases = {}
    for view in ("left", "right", "top", "front", "back"):
        c = Canvas(view, lo, hi)
        DESIGNS[model](c, car)
        canvases[view] = c
        sel = regions[view]
        cu, cv = c.uv(pos[sel])
        px = sample(c.img, cu, cv)
        a = px[:, 3:4] / 255
        rgb[sel] = rgb[sel] * (1 - a) + px[:, :3] * a
    rgb, filled = dilate(rgb, mask)
    rgb[~filled] = car["bg"]
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)), canvases


def write_parts(model):
    car = CARS[model]
    folder = OUT / model
    folder.mkdir(parents=True, exist_ok=True)
    tex_path = f"/vehicles/{model}/sumo_meme_{model}_b.color.png"
    part = {f"{model}_skin_{SKIN}": {
        "information": {"authors": "Sumo", "name": "Meme Pack Livery", "value": 1000},
        "slotType": car["slot"],
        "globalSkin": SKIN,
    }}
    (folder / "sumo_meme_skin.jbeam").write_text(json.dumps(part, indent=4) + "\n", encoding="utf-8")

    vanilla = json.loads(game_zip(model).read(f"vehicles/{model}/skin.materials.json"))
    out = {}
    for template in [car["template"]] + car.get("extra_templates", []):
        mat = copy.deepcopy(vanilla[template])
        name = template.rsplit(".", 1)[0] + "." + SKIN
        mat["name"] = mat["mapTo"] = name
        paint = mat["Stages"][1]
        paint["baseColorMap"] = tex_path
        paint["diffuseMapUseUV"] = 1
        # A full livery: no paint palette, the texture is the colour everywhere the paint layer shows.
        for key in ("colorPaletteMap", "colorPaletteMapUseUV", "instanceDiffuse", "metallicMap", "metallicMapUseUV"):
            paint.pop(key, None)
        if "metallicFactor" in paint and template.startswith("pigeon"):
            paint["metallicFactor"] = 0.4
        for stage in mat["Stages"]:
            for k in [k for k, v in stage.items() if v is None]:
                del stage[k]
        out[name] = mat
    (folder / "sumo_meme_skin.materials.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# Preview (renders without the game)
# ---------------------------------------------------------------------------------------------------------------------
def render(meshes, tex, view, size=600, bg=(235, 235, 240)):
    """Flat shaded orthographic render of the textured meshes. view = (azimuth, elevation) in degrees,
    azimuth 0 looks at the front, 90 at the car's right side."""
    tex_arr = np.asarray(tex.convert("RGB")).astype(np.float32)
    th, tw = tex_arr.shape[:2]
    P = np.concatenate([p for p, _ in meshes.values()])
    UV = np.concatenate([u for _, u in meshes.values()])
    az, el = map(math.radians, view)
    d = np.array([-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.99 else np.array([0, -1.0, 0])
    right = np.cross(up, d)
    right /= np.linalg.norm(right)
    up2 = np.cross(d, right)
    V = P.reshape(-1, 3)
    x, y, z = V @ right, V @ up2, V @ d
    scale = (size - 30) / max(x.max() - x.min(), y.max() - y.min())
    X = ((x - (x.max() + x.min()) / 2) * scale + size / 2).reshape(-1, 3)
    Y = (size / 2 - (y - (y.max() + y.min()) / 2) * scale).reshape(-1, 3)
    Z = z.reshape(-1, 3)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    light = np.array([0.3, -0.5, 0.8])
    light /= np.linalg.norm(light)
    shade = 0.55 + 0.3 * np.abs(n @ d) + 0.15 * np.abs(n @ light)
    img = np.empty((size, size, 3), np.float32)
    img[:] = bg
    zb = np.full((size, size), -1e9)
    for i in range(len(P)):
        xs, ys = X[i], Y[i]
        x0, x1 = max(0, int(xs.min())), min(size - 1, int(math.ceil(xs.max())))
        y0, y1 = max(0, int(ys.min())), min(size - 1, int(math.ceil(ys.max())))
        if x1 < x0 or y1 < y0:
            continue
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        b = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        c = 1 - a - b
        m = (a >= -0.01) & (b >= -0.01) & (c >= -0.01)
        zz = a * Z[i, 0] + b * Z[i, 1] + c * Z[i, 2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m &= zz > sub
        if not m.any():
            continue
        u = (a * UV[i, 0, 0] + b * UV[i, 1, 0] + c * UV[i, 2, 0]) % 1.0
        v = 1 - (a * UV[i, 0, 1] + b * UV[i, 1, 1] + c * UV[i, 2, 1]) % 1.0
        col = tex_arr[np.clip((v * th).astype(int), 0, th - 1), np.clip((u * tw).astype(int), 0, tw - 1)] * shade[i]
        sub[m] = zz[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = col[m]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def preview(model, tex):
    hide = CARS[model].get("hide", [])
    meshes = {k: v for k, v in painted_meshes(model).items() if not any(h in k for h in hide)}
    views = [(-90, 12), (90, 12), (0, 88), (35, 25), (-145, 25), (0, 8)]  # left, right, top, front-right, rear-left, front
    tiles = [render(meshes, tex, v, 500) for v in views]
    sheet = Image.new("RGB", (1500, 1000), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 3) * 500, (i // 3) * 500))
    sheet.save(TMP / f"preview_{model}.png")
    uv = Image.open(game_zip(model).open(f"vehicles/{model}/{model}_skin_UVs.png")).convert("L").resize(tex.size)
    lum = np.asarray(uv).astype(np.float32)
    lines = lum < 90 if lum.mean() > 128 else lum > 110
    over = np.asarray(tex.convert("RGB")).copy()
    over[lines] = (0, 255, 0)
    Image.fromarray(over).save(TMP / f"uv_{model}.png")
    print("  preview:", TMP / f"preview_{model}.png", "and", TMP / f"uv_{model}.png")


def main():
    models = [a for a in sys.argv[1:] if not a.startswith("-")] or list(CARS)
    for model in models:
        print(model)
        tex, _ = make_texture(model)
        path = OUT / model / f"sumo_meme_{model}_b.color.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        tex.save(path, optimize=True)
        print(f"  {path} {path.stat().st_size // 1024} KB")
        write_parts(model)
        if "--preview" in sys.argv:
            preview(model, tex)


if __name__ == "__main__":
    main()
