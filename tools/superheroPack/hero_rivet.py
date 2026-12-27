"""Professor Rivet, who built the armour in the shed (ETK 800 sedan): copper and teal, a gear with a coil."""
import numpy as np

import emblems as e
import make_skins as ms

LOOK = dict(bg=(190, 105, 50), bg2=(215, 135, 75), ink=(35, 20, 15), accent=(25, 130, 130), power="Coil Blast", shout="ZZZAP!",
            coil=(240, 215, 120), spark=(150, 255, 245), metallic=0.6)
WHITE = (255, 255, 255)


def background(pos, look):
    """Copper plates: brushed bands with teal seams, the lower part of the sides teal."""
    y, z = pos[..., 1], pos[..., 2]
    brushed = (np.sin(z * 90 + np.sin(y * 3) * 2) * 0.5 + 0.5)[..., None] * 0.25
    out = np.array(look["bg"], np.float32) * (1 - brushed) + np.array(look["bg2"], np.float32) * brushed
    seam = (np.abs(((y + 2.3) / 0.9) % 1 - 0.5) > 0.485)[..., None]
    low = np.clip((0.42 - z) * 30, 0, 1)[..., None]
    out = np.where(seam, np.array(look["accent"], np.float32), out)
    return out * (1 - low) + np.array(look["accent"], np.float32) * low


def design(c, look):
    ink, teal = look["ink"], look["accent"]
    if c.view in ("left", "right"):
        f = c.facing()
        e.gear_and_coil(c.d, c.along(0.4), c.z(0.72), 0.25 * ms.PPM, look)
        e.rivets(c.d, c.along(0.25) if f < 0 else c.along(0.95), c.along(0.95) if f < 0 else c.along(0.25), c.z(0.47), 22, 0.025 * ms.PPM, look["coil"], ink)
        xa, xb = sorted((c.along(0.56), c.along(0.82)))
        ms.text_fit(c.img, "RIVET", (xa, c.z(0.92), xb, c.z(0.58)), WHITE, ink, angle=-3 * f)
    elif c.view == "top":
        e.gear(c.d, c.x(0), c.y(0.12), 0.17 * ms.PPM, look["coil"], ink, hole=teal)  # bonnet
        e.gear_and_coil(c.d, c.x(0), c.y(0.55), 0.24 * ms.PPM, look)  # roof
        ms.text_fit(c.img, "PROF.", c.box(0.42, 0.84, 0.95), teal, ink)  # boot lid
    elif c.view == "back":
        ms.text_fit(c.img, "MIND THE COIL", c.box(0.42, 0.82, 1.0), teal, ink)


def theme(d, size, look):
    s = size / 2
    e.gear_and_coil(d, s, s, s * 0.62, look)


def sound():
    """Coil Blast: a short charge-up whine, then a crackling zap."""
    n = int(0.35 * e.RATE)
    whine = e.tone(np.linspace(400, 2200, n), 0.35, "square") * np.linspace(0.05, 0.35, n)
    t = e.t_for(0.55)
    buzz = e.tone(120 + 30 * np.sin(t * 50), 0.55, "saw") * 0.6
    crackle = np.clip(e.noise(0.55), -1.5, 1.5) * (e.noise(0.55) > 1.6) * 0.5
    zap = np.tanh((buzz + crackle) * 2) * np.exp(-t * 4)
    return {"coil": e.mix((0, whine), (0.33, zap))}
