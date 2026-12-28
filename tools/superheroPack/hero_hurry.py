"""Captain Hurry, the speedster who is always late (ETK K-Series coupe): yellow and red, a winged stopwatch."""
import numpy as np

import emblems as e
import make_skins as ms

LOOK = dict(bg=(255, 196, 20), bg2=(255, 222, 90), ink=(60, 10, 10), accent=(225, 35, 30), power="Hurry Up", shout="ZOOM!", metallic=0.3)
WHITE = (255, 255, 255)


def background(pos, look):
    """Yellow, with a red stripe low on the sides that sweeps up towards the back, like it is still catching up."""
    y, z = pos[..., 1], pos[..., 2]
    edge = 0.48 + (y + 2.2) * 0.05  # front low, back higher
    red = np.clip((edge - z) * 30, 0, 1)[..., None]
    stripe = np.clip(0.5 - np.abs(z - edge - 0.06) * 60, 0, 1)[..., None]  # a thin white line on top of the red
    out = np.array(look["bg"], np.float32) * (1 - red) + np.array(look["accent"], np.float32) * red
    return out * (1 - stripe) + np.array(WHITE, np.float32) * stripe


def design(c, look):
    ink, red = look["ink"], look["accent"]
    if c.view in ("left", "right"):
        f = c.facing()
        ms.speed_lines(c.d, c.along(0.62), c.along(0.95), c.z(0.92), c.z(0.66), 4, e.rgba(WHITE, 230), 16, seed=3 if f < 0 else 5)
        e.stopwatch(c.d, c.along(0.42), c.z(0.72), 0.2 * ms.PPM, WHITE, red, ink, hand=red)
        xa, xb = sorted((c.along(0.56), c.along(0.8)))
        ms.text_fit(c.img, "HURRY!", (xa, c.z(0.92), xb, c.z(0.6)), WHITE, ink, angle=4 * -f)
    elif c.view == "top":
        for k, v in enumerate((0.07, 0.14, 0.21)):  # arrows on the bonnet, pointing forward
            x0, x1, y = c.x(-0.4), c.x(0.4), c.y(v)
            c.d.polygon([(x0, y + 0.12 * ms.PPM), ((x0 + x1) / 2, y), (x1, y + 0.12 * ms.PPM), (x1, y + 0.2 * ms.PPM),
                         ((x0 + x1) / 2, y + 0.08 * ms.PPM), (x0, y + 0.2 * ms.PPM)], fill=red, outline=ink, width=6)
        e.stopwatch(c.d, c.x(0), c.y(0.56), 0.22 * ms.PPM, WHITE, red, ink, hand=red)  # roof
        ms.text_fit(c.img, "LATE AGAIN", c.box(0.5, 0.8, 0.9), red, ink)  # boot lid
    elif c.view == "back":
        ms.text_fit(c.img, "SORRY I'M LATE", c.box(0.45, 0.8, 0.98), red, ink)


def theme(d, size, look):
    s = size / 2
    ms.speed_lines(d, s * 0.05, s * 0.9, s * 0.55, s * 1.45, 5, e.rgba(WHITE, 220), int(s * 0.06), seed=2)
    e.stopwatch(d, s * 1.05, s * 1.0, s * 0.55, WHITE, look["accent"], look["ink"], hand=look["accent"])


def sound():
    """Hurry Up: a quick tick-tock, then a rising whoosh."""
    ticks = []
    for k, f in enumerate((2400, 1800)):
        t = e.t_for(0.05)
        ticks.append((k * 0.09, e.tone(f, 0.05, "square") * np.exp(-t * 90) * 0.5))
    whoosh = e.noise(0.6)
    whoosh = e.smooth(whoosh, np.linspace(0.97, 0.6, whoosh.size)) * np.sin(np.linspace(0, np.pi, whoosh.size)) ** 1.5 * 3
    rise = e.tone(np.linspace(300, 1400, int(0.6 * e.RATE)), 0.6, "saw") * 0.18 * np.linspace(0, 1, int(0.6 * e.RATE)) ** 2
    rise *= e.envelope(rise.size, 0.01, 0.12)
    return {"dash": e.mix(*ticks, (0.18, whoosh), (0.18, rise))}
