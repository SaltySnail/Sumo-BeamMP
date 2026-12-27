"""Inspector Midnight, nobody leaves the scene (Vivace Ardente): midnight blue and moon yellow, a moon with a keyhole."""
import numpy as np

import emblems as e
import make_skins as ms

LOOK = dict(bg=(16, 20, 48), bg2=(30, 38, 80), ink=(5, 5, 15), accent=(245, 220, 100), power="Grapple Line", shout="GOTCHA!",
            metallic=0.35)


def background(pos, look):
    """Midnight blue that gets lighter towards the bottom, with small stars scattered over it."""
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    t = np.clip((z - 0.3) / 0.9, 0, 1)[..., None]
    out = np.array(look["bg2"], np.float32) * (1 - t) + np.array(look["bg"], np.float32) * t
    cell = np.floor(y * 9) * 31.7 + np.floor(z * 9) * 17.3 + np.floor(x * 9) * 7.1
    star = (np.sin(cell) * 43758.5 % 1 > 0.93) & (np.hypot((y * 9) % 1 - 0.5, (z * 9) % 1 - 0.5) < 0.12)
    return np.where(star[..., None], np.array(look["accent"], np.float32), out)


def design(c, look):
    ink, gold = look["ink"], look["accent"]
    if c.view in ("left", "right"):
        f = c.facing()
        e.moon_and_keyhole(c.d, c.along(0.39), c.z(0.7), 0.25 * ms.PPM, look)
        xa, xb = sorted((c.along(0.55), c.along(0.82)))
        ms.text_fit(c.img, "MIDNIGHT", (xa, c.z(0.88), xb, c.z(0.6)), gold, ink, angle=-2 * f)
        # the grapple line: a hook on a rope along the sill
        y = c.z(0.4)
        c.d.line((c.along(0.25), y, c.along(0.8), y), fill=gold, width=8)
        hx = c.along(0.25)
        c.d.arc((hx - 30, y - 30, hx + 30, y + 30), 90, 270 if f > 0 else 90 + 360, fill=gold, width=10)
    elif c.view == "top":
        e.moon_and_keyhole(c.d, c.x(0), c.y(0.52), 0.26 * ms.PPM, look)  # roof
        ms.text_fit(c.img, "CASE OPEN", c.box(0.4, 0.08, 0.2), gold, ink, angle=180)  # bonnet
    elif c.view == "back":
        ms.text_fit(c.img, "CASE CLOSED", c.box(0.5, 0.74, 0.92), gold, ink)


def theme(d, size, look):
    s = size / 2
    e.moon_and_keyhole(d, s * 0.95, s, s * 0.6, look)


def sound():
    """Grapple Line: a hook whipping out, the rope zipping tight, a metal clank."""
    n = int(0.3 * e.RATE)
    whip = e.noise(0.3)
    whip = (whip - e.smooth(whip, np.linspace(0.3, 0.9, n))) * np.sin(np.linspace(0, np.pi, n)) ** 2
    zip_ = e.tone(np.linspace(1800, 500, int(0.35 * e.RATE)), 0.35, "saw") * 0.25 * e.envelope(int(0.35 * e.RATE), 0.01, 0.1)
    t = e.t_for(0.5)
    clank = sum(e.tone(f, 0.5) * a for f, a in ((620, 0.5), (1570, 0.35), (2730, 0.2))) * np.exp(-t * 9)
    return {"grapple": e.mix((0, whip), (0.18, zip_), (0.5, clank))}
