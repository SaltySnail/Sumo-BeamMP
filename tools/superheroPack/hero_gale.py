"""Gale Warning, bad weather on four wheels (Vivace hatch): storm purple and sky cyan, a wind swirl with a bolt."""
import numpy as np

import emblems as e
import make_skins as ms

LOOK = dict(bg=(80, 35, 140), bg2=(105, 55, 170), ink=(20, 5, 35), accent=(60, 210, 240), power="Updraft", shout="WHOOSH!",
            bolt=(255, 240, 90), metallic=0.25)
WHITE = (255, 255, 255)


def background(pos, look):
    """Purple, with cyan bands of wind that wave along the car."""
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    t = np.clip((z - 0.3) / 1.0, 0, 1)[..., None]
    out = np.array(look["bg2"], np.float32) * (1 - t) + np.array(look["bg"], np.float32) * t
    wave = z - 0.08 * np.sin(y * 3.2 + x * 0.5)
    band = (np.abs(((wave - 0.38) / 0.17) % 1 - 0.5) < 0.09) & (wave < 0.75)
    return np.where(band[..., None], np.array(look["accent"], np.float32), out)


def design(c, look):
    ink, cyan = look["ink"], look["accent"]
    if c.view in ("left", "right"):
        f = c.facing()
        e.swirl_and_bolt(c.d, c.along(0.41), c.z(0.72), 0.26 * ms.PPM, look)
        xa, xb = sorted((c.along(0.56), c.along(0.8)))
        ms.text_fit(c.img, "GALE", (xa, c.z(0.95), xb, c.z(0.6)), WHITE, ink, angle=-4 * f)
    elif c.view == "top":
        e.swirl(c.d, c.x(0), c.y(0.14), 0.18 * ms.PPM, cyan, ink)  # bonnet
        e.swirl_and_bolt(c.d, c.x(0), c.y(0.52), 0.26 * ms.PPM, look)  # roof
    elif c.view == "back":
        ms.text_fit(c.img, "STORM AHEAD", c.box(0.42, 0.62, 0.8), cyan, ink)


def theme(d, size, look):
    s = size / 2
    e.swirl_and_bolt(d, s, s, s * 0.7, look)


def sound():
    """Updraft: a gust of wind that swells and rises, with a thunder crack at the start."""
    n = int(0.9 * e.RATE)
    wind = e.noise(0.9)
    wind = e.smooth(wind, np.linspace(0.985, 0.8, n)) * np.sin(np.linspace(0, np.pi, n)) ** 1.2 * 5
    howl = e.tone(np.linspace(220, 660, n) + 15 * np.sin(np.linspace(0, 40, n)), 0.9) * 0.12 * np.sin(np.linspace(0, np.pi, n))
    t = e.t_for(0.25)
    crack = (e.noise(0.25) - e.smooth(e.noise(0.25), 0.4)) * np.exp(-t * 25) * 0.8
    return {"updraft": e.mix((0, crack), (0.03, wind), (0.03, howl))}
