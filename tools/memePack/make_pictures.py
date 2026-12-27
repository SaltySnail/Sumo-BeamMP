"""Draws the vehicle selection pictures of the Meme Pack cars: a poster card per car with a render of the car in its
meme skin (rendered here, without the game), the car's name, its boost and a drawing of its theme.

Run from the repo root after make_skins.py: python tools/memePack/make_pictures.py
Writes Server/Sumo/Data/vehicles/<model>/<config>.jpg (2000x1124, like the other car pictures).
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
import make_skins as ms  # noqa: E402

OUT = Path("Server/Sumo/Data/vehicles")
W, H = 2000, 1124

# config stem, catchphrase, wheels: (track half width, front axle y, rear axle y, wheel centre z, radius, front wheel
# in the middle), camera (azimuth, elevation)
CARDS = {
    "autobello": dict(config="meme_sneezy_sumo", shout="ACHOO!", wheels=(0.6, -1.24, 1.03, 0.28, 0.27, False)),
    "pigeon": dict(config="meme_boing_sumo", shout="BOING!", wheels=(0.62, -1.22, 0.97, 0.25, 0.24, True)),
    "fullsize": dict(config="meme_honk_sumo", shout="HONK!", wheels=(0.82, -1.47, 1.53, 0.36, 0.35, False)),
    "van": dict(config="meme_chonk_sumo", shout="CHONK!", wheels=(0.88, -1.47, 2.03, 0.40, 0.38, False)),
}


def wheel_tris(x, y, z, r, width, segments=28):
    """Triangles and colours of a simple wheel (tyre, rim face, hub) with its axle along x."""
    tris, cols = [], []
    side = 1 if x > 0 else -1
    xo, xi = x + side * width / 2, x - side * width / 2
    ang = [2 * math.pi * k / segments for k in range(segments + 1)]
    ring = lambda xx, rr, a: (xx, y + rr * math.cos(a), z + rr * math.sin(a))
    for a0, a1 in zip(ang, ang[1:]):
        tris += [(ring(xo, r, a0), ring(xi, r, a0), ring(xi, r, a1)), (ring(xo, r, a0), ring(xi, r, a1), ring(xo, r, a1))]
        cols += [(28, 28, 32)] * 2
        tris.append(((xo, y, z), ring(xo, r, a0), ring(xo, r, a1)))
        cols.append((38, 38, 44))
        tris.append(((xo + side * 0.012, y, z), ring(xo + side * 0.012, r * 0.62, a0), ring(xo + side * 0.012, r * 0.62, a1)))
        cols.append((200, 200, 210))
        tris.append(((xo + side * 0.02, y, z), ring(xo + side * 0.02, r * 0.18, a0), ring(xo + side * 0.02, r * 0.18, a1)))
        cols.append((120, 120, 130))
    return np.array(tris, np.float64), np.array(cols, np.float32)


def render_car(model, tex, view=(-38, 16), size=1400, ss=2):
    """RGBA render: textured body, dark inside (seen through the windows), simple wheels. ss = supersampling."""
    car = ms.CARS[model]
    hide = car.get("hide", [])
    meshes = {k: v for k, v in ms.painted_meshes(model).items() if not any(h in k for h in hide)}
    P = np.concatenate([p for p, _ in meshes.values()]).astype(np.float64)
    UV = np.concatenate([u for _, u in meshes.values()])
    tx, fy, ry, wz, wr, mid = CARDS[model]["wheels"]
    extra_t, extra_c = [], []
    spots = [(tx, ry), (-tx, ry)] + ([(0.0, fy)] if mid else [(tx, fy), (-tx, fy)])
    for x, y in spots:
        t, c = wheel_tris(x, y, wz, wr, 0.22)
        extra_t.append(t)
        extra_c.append(c)
    E = np.concatenate(extra_t)
    EC = np.concatenate(extra_c)

    tex_arr = np.asarray(tex.convert("RGB")).astype(np.float32)
    th, tw = tex_arr.shape[:2]
    az, el = map(math.radians, view)
    d = np.array([-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    right = np.cross([0, 0, 1.0], d)
    right /= np.linalg.norm(right)
    up = np.cross(d, right)
    allp = np.concatenate([P.reshape(-1, 3), E.reshape(-1, 3)])
    px, py = allp @ right, allp @ up
    S = size * ss
    scale = (S * 0.94) / max(px.max() - px.min(), py.max() - py.min())
    cx, cy = (px.max() + px.min()) / 2, (py.max() + py.min()) / 2
    light = np.array([0.4, -0.6, 0.9])
    light /= np.linalg.norm(light)
    lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
    centre = (lo + hi) / 2

    img = np.zeros((S, S, 4), np.float32)
    zb = np.full((S, S), -1e9)

    def project(tri):
        return ((tri @ right - cx) * scale + S / 2, S / 2 - (tri @ up - cy) * scale, tri @ d)

    def raster(tri, colour_fn):
        xs, ys, zs = project(tri)
        x0, x1 = max(0, int(xs.min())), min(S - 1, int(math.ceil(xs.max())))
        y0, y1 = max(0, int(ys.min())), min(S - 1, int(math.ceil(ys.max())))
        if x1 < x0 or y1 < y0:
            return
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-9:
            return
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        b = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        c = 1 - a - b
        m = (a >= -0.005) & (b >= -0.005) & (c >= -0.005)
        zz = a * zs[0] + b * zs[1] + c * zs[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m &= zz > sub
        if not m.any():
            return
        col = colour_fn(a, b, c)
        sub[m] = zz[m]
        img[y0:y1 + 1, x0:x1 + 1, :3][m] = col[m]
        img[y0:y1 + 1, x0:x1 + 1, 3][m] = 255

    for i in range(len(P)):
        tri = P[i]
        n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        n /= np.linalg.norm(n) + 1e-12
        if abs(n[2]) > 0.7:  # floors, bonnets and roofs are seen from above
            outward = n if n[2] > 0 else -n
        else:
            outward = n if np.dot(n, tri.mean(0) - centre * np.array([0, 1, 1])) >= 0 else -n
        inside = np.dot(outward, d) < -0.05
        shade = 0.62 + 0.25 * max(0.0, float(outward @ light)) + 0.2 * abs(float(n @ d))
        uv = UV[i]

        def colour(a, b, c, uv=uv, shade=shade, inside=inside):
            if inside:
                return np.broadcast_to(np.array([22, 24, 32], np.float32), a.shape + (3,)).copy()
            u = (a * uv[0, 0] + b * uv[1, 0] + c * uv[2, 0]) % 1.0
            v = 1 - (a * uv[0, 1] + b * uv[1, 1] + c * uv[2, 1]) % 1.0
            return tex_arr[np.clip((v * th).astype(int), 0, th - 1), np.clip((u * tw).astype(int), 0, tw - 1)] * shade

        raster(tri, colour)
    for i in range(len(E)):
        n = np.cross(E[i][1] - E[i][0], E[i][2] - E[i][0])
        n /= np.linalg.norm(n) + 1e-12
        shade = 0.7 + 0.3 * abs(float(n @ light))
        col = EC[i] * shade
        raster(E[i], lambda a, b, c, col=col: np.broadcast_to(col, a.shape + (3,)).copy())

    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGBA")
    return out.resize((size, size), Image.LANCZOS)


def poster_background(car):
    """Comic sun rays in the car's two colours with a soft dark edge."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ang = np.arctan2(yy - H * 0.55, xx - W * 0.42)
    rays = (np.sin(ang * 14) > 0)[..., None]
    bg = np.where(rays, np.array(car["bg"], np.float32), np.array(car["bg2"], np.float32))
    r = np.hypot((xx - W * 0.42) / W, (yy - H * 0.55) / H)
    bg *= np.clip(1.15 - r * 0.6, 0.6, 1)[..., None]
    return Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert("RGBA")


def theme_drawing(model, car, size=520):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 2
    ink = car["ink"]
    if model == "autobello":
        ms.sneeze_spray(d, s * 0.95, s * 1.05, s * 0.95, 1, car["accent"] + (255,), ink, seed=5, spread=0.55, count=22)
        ms.nose(d, s * 0.75, s * 0.95, s * 0.62, facing=1, ink=ink)
    elif model == "pigeon":
        for x, h in ((0.5, 1.0), (1.0, 1.35), (1.5, 0.85)):
            ms.spring(d, s * x, s * (1.9 - h * 1.25), s * 1.85, s * 0.3, 5, car["accent2"], ink)
    elif model == "fullsize":
        ms.crown(d, s * 0.62, s * 0.42, s * 0.42)
        ms.horn(d, s * 0.95, s * 1.25, s * 0.62, 1, ink=ink)
        ms.sound_waves(d, s * 1.45, s * 1.25, s * 0.3, 1, (255, 255, 255))
    else:
        ms.chonk(d, s, s * 1.12, s * 0.72, ink=ink, facing=1)
    return img


def make_card(model, tex):
    car = ms.CARS[model]
    card = CARDS[model]
    name, boost = ms.NAMES[model]
    img = poster_background(car)
    # the car, with a shadow under it
    shot = render_car(model, tex)
    bbox = shot.getbbox()
    shot = shot.crop(bbox)
    k = min(1300 / shot.width, 760 / shot.height)
    shot = shot.resize((int(shot.width * k), int(shot.height * k)), Image.LANCZOS)
    sx, sy = 70, H - shot.height - 50
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((sx + 40, sy + shot.height - 120, sx + shot.width - 40, sy + shot.height + 40),
                                   fill=(0, 0, 0, 120))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(30)))
    img.alpha_composite(shot, (sx, sy))
    # theme drawing and the shout in a burst
    art = theme_drawing(model, car)
    img.alpha_composite(art, (W - art.width - 40, 250))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ms.burst(d, W - 330, H - 200, 150, 230, 14, car["accent"] + (255,), car["ink"], width=10, turn=0.1)
    img.alpha_composite(layer)
    ms.text_fit(img, card["shout"], (W - 520, H - 300, W - 140, H - 100), (255, 255, 255), car["ink"], angle=8)
    # names
    ms.text_fit(img, name.upper(), (50, 30, W - 560, 230), (255, 255, 255), car["ink"], stroke_frac=0.06)
    ms.text_fit(img, "MEME PACK", (W - 520, 40, W - 60, 140), car["accent"], car["ink"])
    tag = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tag)
    td.rounded_rectangle((50, 240, 820, 330), radius=24, fill=car["ink"] + (230,))
    img.alpha_composite(tag)
    ms.text_fit(img, "BOOST: " + boost.upper(), (70, 248, 800, 322), car["accent"], car["ink"], stroke_frac=0.02)
    return img.convert("RGB")


def main():
    models = [a for a in sys.argv[1:] if not a.startswith("-")] or list(CARDS)
    for model in models:
        tex = Image.open(Path("Client/vehicles") / model / f"sumo_meme_{model}_b.color.png")
        path = OUT / model / f"{CARDS[model]['config']}.jpg"
        path.parent.mkdir(parents=True, exist_ok=True)
        card = make_card(model, tex)
        quality = 88
        while True:
            card.save(path, quality=quality, optimize=True, progressive=True)
            if path.stat().st_size < 380_000 or quality <= 60:
                break
            quality -= 6
        print(f"{path} {path.stat().st_size // 1024} KB (quality {quality})")


if __name__ == "__main__":
    main()
