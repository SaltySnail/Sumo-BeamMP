"""Makes the art of the Superhero Pack: liveries, vehicle selection pictures and boost sounds.

Run from the repo root, after make_configs.py:
    python tools/superheroPack/make_art.py skins [hero ...] [--preview]
    python tools/superheroPack/make_art.py pictures [hero ...]
    python tools/superheroPack/make_art.py sounds [hero ...]

Every hero has a file here, hero_<key>.py, with its colours (LOOK), what is drawn on each side of the car (design), the
drawing on its picture (theme) and the sound of its boost (sound). This script puts them on the car with the method of
tools/memePack/make_skins.py: flat drawings projected onto the car's 3D model, onto the parts its config really has.
All drawings are made from circles, polygons and text, all sounds are synthesized: nothing comes from elsewhere.
"""
import copy
import importlib
import json
import math
import os
import sys
import wave
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent.parent
for folder in ("tools", "tools/memePack", "tools/superheroPack"):
    sys.path.insert(0, str(ROOT / folder))
import car_balance  # noqa: E402

os.environ.setdefault("BEAMNG_DIR", str(car_balance.game_folder()))
import make_pictures as mp  # noqa: E402
import make_skins as ms  # noqa: E402

CLIENT = ROOT / "Client"
CARDS = ROOT / "Server/Sumo/Data/vehicles"
SOUNDS = CLIENT / "art/sound/hero"
SIZE = (2048, 2048)
# model: folder and zip. dae, material: the 3D model and the material that carries the livery. extra: materials of extra
# bumpers that carry it too. template: the game's livery whose material is copied. slot: which slot the livery goes in.
BODIES = {
    "hurry": dict(model="etkc", dae="etkc.dae", material="etkc", template="polizei", extra=["etkc_extra"], slot="paint_design"),
    "boulder": dict(model="etk800", dae="etk800.dae", material="etk800", template="polizei", extra=["etk800_extra"], slot="paint_design"),
    "rivet": dict(model="etk800", dae="etk800.dae", material="etk800", template="polizei", extra=["etk800_extra"], slot="paint_design"),
    "midnight": dict(model="vivace", dae="ardente/ardente.dae", material="ardente_main", template="carabinieri", slot="skin_ardente",
                     materials="ardente/skin.materials.json"),
    "gale": dict(model="vivace", dae="vivace.dae", material="vivace", template="gendarmerie", slot="skin_vivace"),
}


def hero(key):
    return importlib.import_module(f"hero_{key}")


def config(key):
    return json.loads((CARDS / BODIES[key]["model"] / f"hero_{key}_sumo.pc").read_text(encoding="utf-8"))


GAME = None


def meshes_of(key):
    """The painted meshes this car spawns with, and its wheels: [(centre, radius, width)]."""
    global GAME
    GAME = GAME or car_balance.Game()
    body = BODIES[key]
    car, _ = car_balance.assemble(config(key), GAME.parts(body["model"]))
    names = {row.get("mesh") for row in car_balance.table(car.get("flexbodies"))}
    found = {}
    for material in [body["material"], *body.get("extra", [])]:
        for name, (points, uv) in ms.load_mesh(body["model"], body["dae"], material).items():
            if name in names:
                have = found.get(name)
                found[name] = (np.concatenate([have[0], points]), np.concatenate([have[1], uv])) if have else (points, uv)
    nodes = {row["id"]: car_balance.moved(row) for row in car_balance.table(car["nodes"]) if isinstance(row.get("posX"), (int, float))}
    wheels = []
    for row in car_balance.table(car["pressureWheels"]):
        if row.get("node1:") in nodes:
            a, b = np.array(nodes[row["node1:"]]), np.array(nodes[row["node2:"]])
            wheels.append(((a + b) / 2, row.get("radius") or 0.33, row.get("tireWidth") or 0.22))
    return found, wheels


def baked(key, meshes):
    """ms.bake, kept in the temp folder: it takes most of a minute and only changes with the car's parts."""
    cache = ms.TMP / f"hero_{key}_bake.npz"
    names = " ".join(sorted(meshes))
    if cache.exists():
        with np.load(cache) as kept:
            if str(kept["names"]) == names:
                return kept["pos"].astype(np.float32) / 8000, kept["nrm"].astype(np.float32) / 127, kept["mask"]
    pos, nrm, mask = ms.bake(meshes, SIZE)
    np.savez_compressed(cache, names=names, pos=np.round(pos * 8000).astype(np.int16), nrm=np.round(nrm * 127).astype(np.int8), mask=mask)
    return pos, nrm, mask


# Liveries --------------------------------------------------------------------------------------------------------------
def make_skin(key, preview=False):
    look, design = hero(key).LOOK, hero(key).design
    meshes, _ = meshes_of(key)
    lo, hi = ms.bounds(meshes)
    pos, nrm, mask = baked(key, meshes)
    regions = ms.classify(pos, nrm, mask, lo, hi)
    background = getattr(hero(key), "background", ms.background)
    rgb = background(pos, look).astype(np.float32)
    for view in ("left", "right", "top", "front", "back"):
        canvas = ms.Canvas(view, lo, hi)
        design(canvas, look)
        chosen = regions[view]
        pixels = ms.sample(canvas.img, *canvas.uv(pos[chosen]))
        alpha = pixels[:, 3:4] / 255
        rgb[chosen] = rgb[chosen] * (1 - alpha) + pixels[:, :3] * alpha
    rgb, filled = ms.dilate(rgb, mask)
    rgb[~filled] = look["bg"]
    texture = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    texture = texture.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    path = texture_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    texture.save(path, optimize=True)
    write_material(key)
    print(f"{path.relative_to(ROOT)} {path.stat().st_size // 1024} KB")
    if preview:
        views = [(-90, 12), (90, 12), (0, 88), (35, 25), (-145, 25), (0, 8)]  # left, right, top, front right, rear left, front
        sheet = Image.new("RGB", (1800, 1200), "white")
        painted = np.asarray(texture).astype(np.float32)
        for i, view in enumerate(views):
            sheet.paste(splat(pos[mask], nrm[mask], painted[mask], view), ((i % 3) * 600, (i // 3) * 600))
        sheet.save(ms.TMP / f"preview_{key}.png")
        print("  preview:", ms.TMP / f"preview_{key}.png")


def splat(points, normals, colours, view, size=600):
    """A quick picture of the livery: every texel of the texture drawn as a dot, the nearest one on top."""
    az, el = map(math.radians, view)
    towards = np.array([-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    seen = normals @ towards > 0  # not the inside of the far door through a window
    points, normals, colours = points[seen], normals[seen], colours[seen]
    right = np.cross([0, 0, 1.0], towards)
    right /= np.linalg.norm(right)
    x, y, depth = points @ right, points @ np.cross(towards, right), points @ towards
    scale = (size - 30) / max(np.ptp(x), np.ptp(y))
    column = ((x - (x.max() + x.min()) / 2) * scale + size / 2).astype(int)
    row = (size / 2 - (y - (y.max() + y.min()) / 2) * scale).astype(int)
    order = np.argsort(depth)  # far to near: the last one written stays
    image = np.full((size, size, 3), 240, np.float32)
    shade = (0.6 + 0.4 * np.abs(normals @ towards))[:, None]
    image[row[order], column[order]] = (colours * shade)[order]
    return Image.fromarray(image.astype(np.uint8))


def texture_path(key):
    return CLIENT / "vehicles" / BODIES[key]["model"] / f"sumo_hero_{key}_b.color.png"


def write_material(key):
    body, skin = BODIES[key], f"sumohero_{key}"
    model, folder = body["model"], CLIENT / "vehicles" / body["model"]
    part = {f"{model}_skin_{skin}": {
        "information": {"authors": "Sumo", "name": f"Superhero Pack Livery: {config(key)['Configuration']}", "value": 1000},
        "slotType": body["slot"], "skinType": "paint_design", "globalSkin": skin}}
    (folder / f"sumo_hero_{key}_skin.jbeam").write_text(json.dumps(part, indent=4) + "\n", encoding="utf-8", newline="\n")
    with zipfile.ZipFile(GAME.vehicles / f"{model}.zip") as archive:
        vanilla = json.loads(archive.read(f"vehicles/{model}/{body.get('materials', 'skin.materials.json')}"))
    out = {}
    for material in [body["material"], *body.get("extra", [])]:
        made = copy.deepcopy(vanilla[f"{material}.skin.{body['template']}"])
        name = made["name"] = made["mapTo"] = f"{material}.skin.{skin}"
        for stage in made["Stages"]:
            for field in [field for field, value in stage.items() if value is None]:
                del stage[field]
            if stage.get("diffuseMapUseUV") == 1:  # the paint layer: a full livery, no palette
                stage["baseColorMap"] = f"/vehicles/{model}/{texture_path(key).name}"
                stage["metallicFactor"] = hero(key).LOOK.get("metallic", 0.2)
                for field in ("colorPaletteMap", "colorPaletteMapUseUV", "instanceDiffuse", "metallicMap", "metallicMapUseUV"):
                    stage.pop(field, None)
        out[name] = made
    (folder / f"sumo_hero_{key}_skin.materials.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")


# Pictures --------------------------------------------------------------------------------------------------------------
def render_car(key, view=(-38, 16), size=1300, ss=2):
    """RGBA render of the car in its livery on plain wheels, drawn with make_pictures.py."""
    meshes, wheels = meshes_of(key)
    texture = Image.open(texture_path(key))
    mid = [w for w in wheels]
    front = sorted(mid, key=lambda w: w[0][1])[:2]
    rear = sorted(mid, key=lambda w: w[0][1])[-2:]
    track = max(abs(w[0][0]) for w in mid)
    ms.CARS[key] = dict(skip=[], hide=[])
    mp.CARDS[key] = dict(wheels=(track, front[0][0][1], rear[0][0][1], front[0][0][2], front[0][1], False))
    keep = ms.painted_meshes
    ms.painted_meshes = lambda name: meshes
    try:
        return mp.render_car(key, texture, view, size, ss)
    finally:
        ms.painted_meshes = keep


def make_picture(key):
    look, W, H = hero(key).LOOK, mp.W, mp.H
    name, power, shout = config(key)["Configuration"], look["power"], look["shout"]
    image = mp.poster_background(look)
    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))  # comic print dots, larger towards the bottom right
    draw = ImageDraw.Draw(dots)
    for row in range(0, H // 28 + 1):
        for column in range(0, W // 28 + 1):
            x, y = column * 28 + (row % 2) * 14, row * 28
            r = 11 * max(0, (x / W + y / H) / 2 - 0.35)
            if r > 1:
                draw.ellipse((x - r, y - r, x + r, y + r), fill=(*look["ink"], 60))
    image.alpha_composite(dots)
    shot = render_car(key)
    shot = shot.crop(shot.getbbox())
    k = min(1300 / shot.width, 740 / shot.height)
    shot = shot.resize((int(shot.width * k), int(shot.height * k)), Image.LANCZOS)
    x, y = 70, H - shot.height - 50
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((x + 40, y + shot.height - 120, x + shot.width - 40, y + shot.height + 40), fill=(0, 0, 0, 130))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(30)))
    image.alpha_composite(shot, (x, y))
    art = Image.new("RGBA", (560, 560), (0, 0, 0, 0))
    hero(key).theme(ImageDraw.Draw(art), 560, look)
    image.alpha_composite(art, (W - 600, 210))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ms.burst(ImageDraw.Draw(layer), W - 330, H - 190, 150, 235, 14, (*look["accent"], 255), look["ink"], width=10, turn=0.1)
    image.alpha_composite(layer)
    ms.text_fit(image, shout, (W - 530, H - 290, W - 130, H - 90), (255, 255, 255), look["ink"], angle=8)
    ms.text_fit(image, name.upper(), (50, 30, W - 640, 230), (255, 255, 255), look["ink"], stroke_frac=0.06)
    ms.text_fit(image, "SUPERHERO PACK", (W - 600, 40, W - 50, 150), look["accent"], look["ink"])
    tag = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(tag).rounded_rectangle((50, 240, 900, 330), radius=24, fill=(*look["ink"], 235))
    image.alpha_composite(tag)
    ms.text_fit(image, "POWER: " + power.upper(), (70, 248, 880, 322), look["accent"], look["ink"], stroke_frac=0.02)
    path = CARDS / BODIES[key]["model"] / f"hero_{key}_sumo.jpg"
    for quality in range(88, 55, -6):
        image.convert("RGB").save(path, quality=quality, optimize=True, progressive=True)
        if path.stat().st_size < 380_000:
            break
    print(f"{path.relative_to(ROOT)} {path.stat().st_size // 1024} KB")


# Sounds ----------------------------------------------------------------------------------------------------------------
def make_sound(key):
    SOUNDS.mkdir(parents=True, exist_ok=True)
    for name, samples in hero(key).sound().items():
        samples = samples / max(np.max(np.abs(samples)), 1e-9) * 0.9
        path = SOUNDS / f"{name}.wav"
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(22050)
            out.writeframes((samples * 32767).astype("<i2").tobytes())
        rms = math.sqrt(float(np.mean(samples ** 2)))
        print(f"{path.relative_to(ROOT)} {path.stat().st_size // 1024} KB, {len(samples) / 22050:.2f} s, loudness {rms:.2f}")


def main():
    words = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not words or words[0] not in ("skins", "pictures", "sounds"):
        sys.exit(__doc__)
    for key in words[1:] or BODIES:
        if words[0] == "skins":
            make_skin(key, "--preview" in sys.argv)
        elif words[0] == "pictures":
            make_picture(key)
        else:
            make_sound(key)


if __name__ == "__main__":
    main()
