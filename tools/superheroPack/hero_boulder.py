"""Boulder Dad, strongest dad on the school run (ETK 800 wagon): stone grey and orange, a fist on a boulder."""
import numpy as np

import emblems as e
import make_skins as ms

LOOK = dict(bg=(110, 118, 128), bg2=(140, 148, 158), ink=(30, 25, 25), accent=(245, 120, 25), power="Ground Pound", shout="KA-THOOM!",
            stone=(165, 160, 150), stone_dark=(120, 115, 108), metallic=0.15)
WHITE = (255, 255, 255)


def background(pos, look):
    """Grey stone with darker blotches, an orange band across the middle of the sides with dark cracks running out of it."""
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    blotch = np.sin(y * 7.1 + z * 3.3) * np.sin(z * 9.7 - x * 2.1 + y * 1.7) * np.sin(y * 2.3 - z * 5.9)
    t = np.clip(blotch * 3 + 0.5, 0, 1)[..., None]
    out = np.array(look["bg"], np.float32) * t + np.array(look["bg2"], np.float32) * (1 - t)
    band = np.clip(0.5 - np.abs(z - 0.5) * 6, 0, 1)[..., None] * (np.abs(x) > 0.7)[..., None]
    return out * (1 - band) + np.array(look["accent"], np.float32) * band


def design(c, look):
    ink, orange = look["ink"], look["accent"]
    if c.view in ("left", "right"):
        f = c.facing()
        e.fist_on_boulder(c.d, c.along(0.39), c.z(0.7), 0.3 * ms.PPM, look)
        xa, xb = sorted((c.along(0.56), c.along(0.8)))
        ms.text_fit(c.img, "DAD", (xa, c.z(0.95), xb, c.z(0.6)), WHITE, ink, angle=-3 * f)
    elif c.view == "top":
        ms.text_fit(c.img, "POUND", c.box(0.42, 0.08, 0.22), orange, ink, angle=180)  # bonnet, reads from the front
        e.fist_on_boulder(c.d, c.x(0), c.y(0.55), 0.3 * ms.PPM, look)  # roof
    elif c.view == "back":
        ms.text_fit(c.img, "WORLD'S STRONGEST DAD", c.box(0.55, 0.62, 0.82), orange, ink)


def theme(d, size, look):
    s = size / 2
    e.fist_on_boulder(d, s, s * 1.08, s * 0.62, look)


def sound():
    """Ground Pound: a heave going up, and a deep boom with rumble and gravel when it lands."""
    n = int(0.45 * e.RATE)
    heave = e.tone(np.linspace(110, 190, n), 0.45, "saw") * 0.5 + e.tone(np.linspace(330, 520, n), 0.45) * 0.15
    heave = e.smooth(heave, 0.7) * e.envelope(n, 0.04, 0.12) * 2
    t = e.t_for(1.1)
    boom = e.tone(55 * np.exp(-t * 2.5) + 30, 1.1) * np.exp(-t * 3.5)
    rumble = e.smooth(e.noise(1.1), 0.985) * np.exp(-t * 2.5) * 6
    gravel = (e.noise(0.5) - e.smooth(e.noise(0.5), 0.5)) * np.exp(-e.t_for(0.5) * 9) * 0.25
    pound = e.mix((0, boom), (0, rumble), (0.02, gravel))
    return {"leap": heave, "pound": pound}
