"""The emblems and sound pieces of the Superhero Pack, shared by the hero_<key>.py files.

Every emblem is drawn from circles, polygons and lines at (cx, cy) with size s (about the radius, in pixels) on a
PIL ImageDraw, every sound is synthesized. All of it is made up for this pack: no existing hero's sign or costume.
"""
import math

import numpy as np

RATE = 22050
rng = np.random.default_rng(11)


def rgba(colour, alpha=255):
    return tuple(colour[:3]) + (alpha,)


def ring_points(cx, cy, r, n, start=0.0):
    return [(cx + r * math.cos(start + 2 * math.pi * k / n), cy + r * math.sin(start + 2 * math.pi * k / n)) for k in range(n)]


# Emblems -------------------------------------------------------------------------------------------------------------
def wing(d, cx, cy, s, side, fill, ink):
    """A wing of three feathers, pointing away from the centre to side (-1 left, +1 right)."""
    w = max(3, int(s * 0.06))
    for k, (length, rise) in enumerate(((1.0, -0.35), (0.85, 0.0), (0.65, 0.3))):
        y = cy + rise * s
        tip = cx + side * length * s
        d.polygon([(cx, y - 0.16 * s), (tip, y - 0.28 * s + k * 0.05 * s), (tip - side * 0.18 * s, y + 0.1 * s), (cx, y + 0.12 * s)],
                  fill=fill, outline=ink, width=w)


def stopwatch(d, cx, cy, s, face, rim, ink, hand=None, wings=True, wing_fill=(255, 255, 255)):
    """Captain Hurry: a stopwatch with wings, the hand almost at twelve."""
    w = max(3, int(s * 0.07))
    if wings:
        wing(d, cx - 0.75 * s, cy, s * 0.9, -1, wing_fill, ink)
        wing(d, cx + 0.75 * s, cy, s * 0.9, 1, wing_fill, ink)
    d.rectangle((cx - 0.14 * s, cy - 1.12 * s, cx + 0.14 * s, cy - 0.85 * s), fill=rim, outline=ink, width=w)  # crown
    d.rectangle((cx - 0.26 * s, cy - 1.25 * s, cx + 0.26 * s, cy - 1.08 * s), fill=rim, outline=ink, width=w)
    d.ellipse((cx - 0.9 * s, cy - 0.9 * s, cx + 0.9 * s, cy + 0.9 * s), fill=rim, outline=ink, width=w)
    d.ellipse((cx - 0.72 * s, cy - 0.72 * s, cx + 0.72 * s, cy + 0.72 * s), fill=face, outline=ink, width=w)
    for k in range(12):
        a = 2 * math.pi * k / 12
        r0 = 0.52 if k % 3 else 0.42
        d.line((cx + r0 * s * math.sin(a), cy - r0 * s * math.cos(a), cx + 0.64 * s * math.sin(a), cy - 0.64 * s * math.cos(a)),
               fill=ink, width=w)
    a = math.radians(-25)
    d.line((cx, cy, cx + 0.55 * s * math.sin(a), cy - 0.55 * s * math.cos(a)), fill=hand or ink, width=int(w * 1.4))
    d.ellipse((cx - 0.1 * s, cy - 0.1 * s, cx + 0.1 * s, cy + 0.1 * s), fill=ink)



def boulder(d, cx, cy, s, stone, dark, ink, seed=2):
    """A lumpy boulder with cracks."""
    r = np.random.default_rng(seed)
    pts = [(cx + s * (0.85 + 0.15 * r.random()) * math.cos(a), cy + s * (0.75 + 0.15 * r.random()) * math.sin(a))
           for a in np.linspace(0, 2 * math.pi, 11, endpoint=False)]
    d.polygon(pts, fill=stone, outline=ink, width=max(3, int(s * 0.07)))
    d.polygon([(cx - 0.5 * s, cy + 0.15 * s), (cx + 0.6 * s, cy + 0.25 * s), (cx + 0.5 * s, cy + 0.6 * s), (cx - 0.4 * s, cy + 0.6 * s)], fill=dark)
    w = max(2, int(s * 0.05))
    d.line((cx - 0.1 * s, cy - 0.7 * s, cx + 0.05 * s, cy - 0.3 * s, cx - 0.15 * s, cy, cx + 0.1 * s, cy + 0.3 * s), fill=ink, width=w)
    d.line((cx + 0.05 * s, cy - 0.3 * s, cx + 0.45 * s, cy - 0.2 * s), fill=ink, width=w)


def fist(d, cx, cy, s, skin, ink):
    """A fist seen from the front, knuckles up: four fingers and a thumb."""
    w = max(3, int(s * 0.07))
    d.rounded_rectangle((cx - 0.62 * s, cy - 0.25 * s, cx + 0.62 * s, cy + 0.9 * s), radius=0.25 * s, fill=skin, outline=ink, width=w)
    for k in range(4):
        x = cx - 0.62 * s + k * 0.31 * s
        d.rounded_rectangle((x, cy - 0.55 * s, x + 0.31 * s, cy + 0.15 * s), radius=0.14 * s, fill=skin, outline=ink, width=w)
    d.rounded_rectangle((cx - 0.75 * s, cy + 0.1 * s, cx + 0.2 * s, cy + 0.42 * s), radius=0.15 * s, fill=skin, outline=ink, width=w)
    d.rectangle((cx - 0.4 * s, cy + 0.9 * s, cx + 0.4 * s, cy + 1.25 * s), fill=skin, outline=ink, width=w)  # wrist


def fist_on_boulder(d, cx, cy, s, look):
    """Boulder Dad: a fist coming down on a boulder, with impact marks."""
    boulder(d, cx, cy + 0.45 * s, 0.85 * s, look["stone"], look["stone_dark"], look["ink"])
    for a in (-150, -110, -70, -30):
        x, y = cx + 1.05 * s * math.cos(math.radians(a)), cy + 0.2 * s + 0.75 * s * math.sin(math.radians(a))
        d.line((x, y, x + 0.25 * s * math.cos(math.radians(a)), y + 0.25 * s * math.sin(math.radians(a))), fill=look["accent"], width=max(4, int(s * 0.09)))
    fist(d, cx, cy - 0.55 * s, 0.55 * s, look["accent"], look["ink"])


def gear(d, cx, cy, s, fill, ink, teeth=10, hole=None):
    """A gear wheel with square teeth."""
    pts = []
    for k in range(teeth * 4):
        a = 2 * math.pi * k / (teeth * 4) - math.pi / (teeth * 4)
        r = s if k % 4 in (1, 2) else 0.8 * s
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    w = max(3, int(s * 0.06))
    d.polygon(pts, fill=fill, outline=ink, width=w)
    d.ellipse((cx - 0.38 * s, cy - 0.38 * s, cx + 0.38 * s, cy + 0.38 * s), fill=hole or ink, outline=ink, width=w)


def coil(d, x0, y0, x1, y1, turns, width, colour, ink):
    """A coil spring from (x0, y0) to (x1, y1), as a zigzag of loops."""
    length = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    px, py = -uy, ux
    pts = []
    for k in range(turns * 12 + 1):
        t = k / (turns * 12)
        side = math.sin(t * turns * 2 * math.pi) * width / 2
        pts.append((x0 + ux * t * length + px * side, y0 + uy * t * length + py * side))
    lw = max(4, int(width * 0.18))
    d.line(pts, fill=ink, width=lw + 6, joint="curve")
    d.line(pts, fill=colour, width=lw, joint="curve")


def zap(d, cx, cy, s, fill, ink, angle=0.0):
    """A zigzag lightning bolt, pointing down when angle is 0."""
    shape = [(-0.15, -1), (0.35, -1), (0.05, -0.15), (0.4, -0.15), (-0.3, 1), (-0.05, 0.15), (-0.4, 0.15)]
    c, si = math.cos(angle), math.sin(angle)
    pts = [(cx + s * (x * c - y * si), cy + s * (x * si + y * c)) for x, y in shape]
    d.polygon(pts, fill=fill, outline=ink, width=max(3, int(s * 0.07)))


def gear_and_coil(d, cx, cy, s, look):
    """Professor Rivet: a gear with a coil through its middle and sparks at both ends."""
    gear(d, cx, cy, s * 0.8, look["accent"], look["ink"], hole=look["bg2"])
    coil(d, cx - 1.1 * s, cy + 0.05 * s, cx + 1.1 * s, cy - 0.05 * s, 5, 0.55 * s, look["coil"], look["ink"])
    zap(d, cx - 1.2 * s, cy - 0.45 * s, 0.32 * s, look["spark"], look["ink"], angle=0.5)
    zap(d, cx + 1.2 * s, cy + 0.45 * s, 0.32 * s, look["spark"], look["ink"], angle=0.5)


def rivets(d, x0, x1, y, n, r, fill, ink):
    for k in range(n):
        x = x0 + (x1 - x0) * (k + 0.5) / n
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill, outline=ink, width=max(2, int(r * 0.3)))
        d.ellipse((x - r * 0.45 - r * 0.2, y - r * 0.45 - r * 0.2, x - r * 0.45 + r * 0.2, y - r * 0.45 + r * 0.2), fill=(255, 255, 255))


def crescent(d, cx, cy, s, fill, ink, behind):
    """A crescent moon opening to the right: a disc with a disc of `behind` over it."""
    w = max(3, int(s * 0.06))
    d.ellipse((cx - s, cy - s, cx + s, cy + s), fill=fill, outline=ink, width=w)
    d.ellipse((cx - 0.35 * s, cy - 0.95 * s, cx + 1.25 * s, cy + 0.75 * s), fill=behind, outline=ink, width=w)


def keyhole(d, cx, cy, s, fill, ink=None):
    d.ellipse((cx - 0.35 * s, cy - 0.75 * s, cx + 0.35 * s, cy - 0.05 * s), fill=fill)
    d.polygon([(cx - 0.18 * s, cy - 0.3 * s), (cx + 0.18 * s, cy - 0.3 * s), (cx + 0.32 * s, cy + 0.75 * s), (cx - 0.32 * s, cy + 0.75 * s)], fill=fill)


def moon_and_keyhole(d, cx, cy, s, look):
    """Inspector Midnight: a crescent moon round a round badge with a keyhole cut in it."""
    crescent(d, cx - 0.25 * s, cy, s, look["accent"], look["ink"], behind=rgba(look["bg"], 0))
    d.ellipse((cx - 0.15 * s, cy - 0.55 * s, cx + 0.95 * s, cy + 0.55 * s), fill=look["accent"], outline=look["ink"], width=max(3, int(s * 0.06)))
    keyhole(d, cx + 0.4 * s, cy, 0.5 * s, look["bg"])
    for x, y, r in ((-0.95, -0.95, 0.09), (1.05, -0.8, 0.07), (1.1, 0.85, 0.06)):
        star(d, cx + x * s, cy + y * s, r * s * 1.6, look["accent"])


def star(d, cx, cy, r, fill):
    pts = []
    for k in range(8):
        rr = r if k % 2 == 0 else r * 0.35
        a = math.pi * k / 4 - math.pi / 2
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def swirl(d, cx, cy, s, colour, ink, turns=2.2, width=None):
    """A spiral of wind from the centre out."""
    pts = []
    for k in range(int(turns * 40) + 1):
        t = k / 40
        r = s * (0.12 + 0.88 * t / turns)
        a = t * 2 * math.pi
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    lw = width or max(5, int(s * 0.13))
    d.line(pts, fill=ink, width=lw + 8, joint="curve")
    d.line(pts, fill=colour, width=lw, joint="curve")


def swirl_and_bolt(d, cx, cy, s, look):
    """Gale Warning: a wind swirl with a bolt through it."""
    swirl(d, cx, cy, s, look["accent"], look["ink"])
    zap(d, cx + 0.1 * s, cy, 0.75 * s, look["bolt"], look["ink"], angle=0.25)



# Sound pieces ----------------------------------------------------------------------------------------------------------
def t_for(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def tone(freq, seconds, shape="sine"):
    t = t_for(seconds)
    freq = np.broadcast_to(np.asarray(freq, dtype=float), t.shape)
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    if shape == "square":
        return np.tanh(4 * np.sin(phase))
    if shape == "saw":
        return 2 * ((phase / (2 * np.pi)) % 1) - 1
    return np.sin(phase)


def noise(seconds):
    return rng.standard_normal(int(seconds * RATE))


def envelope(n, attack, release):
    env = np.ones(n)
    a, r = int(attack * RATE), int(release * RATE)
    if a:
        env[:a] = np.linspace(0, 1, a)
    if r:
        env[-r:] *= np.linspace(1, 0, r)
    return env


def smooth(x, amount):
    """One pole low pass, amount 0..1 (higher = darker); amount may change over time (an array)."""
    amount = np.broadcast_to(np.asarray(amount, dtype=float), x.shape)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = acc * amount[i] + x[i] * (1 - amount[i])
        y[i] = acc
    return y


def silence(seconds):
    return np.zeros(int(seconds * RATE))


def mix(*parts):
    """Adds parts of different lengths, each (start seconds, samples)."""
    end = max(int(start * RATE) + len(samples) for start, samples in parts)
    out = np.zeros(end)
    for start, samples in parts:
        i = int(start * RATE)
        out[i:i + len(samples)] += samples
    return out
