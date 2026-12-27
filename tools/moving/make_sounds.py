"""Makes the sounds of punches and snaps (warnSound and hitSound in moving.json): Client/art/sound/movers/*.wav

Run from the repo root (needs numpy): python tools/moving/make_sounds.py
"""
import wave
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parents[2] / "Client/art/sound/movers"
RATE = 44100
rng = np.random.default_rng(9)


def time(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def tone(pitch, t, shape=np.sin):  # pitch: Hz, a number or one for every sample
    return shape(2 * np.pi * np.cumsum(np.broadcast_to(pitch, t.shape)) / RATE)


def saw(x):
    return (x / np.pi) % 2 - 1


def dull(sound, n):  # takes the high tones out
    return np.convolve(sound, np.hanning(n) / np.hanning(n).sum(), "same")


def hiss(t, n=12):
    noise = dull(rng.standard_normal(len(t)), n)
    return noise / np.abs(noise).max()


def thump(t, low=45, fade=0.12):
    return tone(low + 90 * np.exp(-t / 0.03), t) * np.exp(-t / fade)


def bell(t, pitch, fade):
    return sum(l * tone(pitch * k, t) * np.exp(-t / (fade * f)) for k, l, f in ((1, 1, 1), (2.0, 0.6, 0.7), (2.76, 0.5, 0.45), (5.4, 0.25, 0.25)))


def sounds():
    t = time(0.9)
    squeak = 320 + 260 * t + 40 * np.sin(2 * np.pi * 9 * t)
    yield "creak", dull(tone(squeak, t, saw) * (0.4 + 0.6 * (np.sin(2 * np.pi * 23 * t) > 0)), 30) * np.minimum(1, t / 0.05)
    t = time(0.6)
    yield "bite", thump(t) + 0.7 * hiss(t, 5) * np.exp(-t / 0.02) + 0.4 * hiss(t, 60) * np.exp(-t / 0.1)
    yield "boing", tone(150 + 110 * np.exp(-t / 0.15) * (1 + 0.5 * np.sin(2 * np.pi * 14 * t)), t) * np.exp(-t / 0.2)
    yield "whoosh", hiss(t, 24) * np.exp(-((t - 0.2) / 0.11) ** 2)
    yield "punch", thump(t, 60, 0.09) + 0.5 * hiss(t, 14) * np.exp(-t / 0.05)
    t = time(0.8)
    honk = tone(233, t, saw) + tone(294, t, saw)
    yield "honk", dull(honk, 16) * ((t < 0.25) | (t > 0.36)) * np.minimum(1, (0.8 - t) / 0.1)
    yield "alarm", dull(tone(np.where((t * 5).astype(int) % 2, 620, 830), t, saw), 12)
    yield "steam", hiss(t, 4) * np.minimum(1, t / 0.4) * np.minimum(1, (0.8 - t) / 0.05)
    yield "rumble", hiss(t, 500) * np.minimum(1, t / 0.2) * np.minimum(1, (0.8 - t) / 0.2)
    t = time(1.4)
    yield "bell", bell(t, 520, 0.5)
    yield "gong", bell(t, 98, 0.6)
    yield "growl", dull(tone(62 + 14 * np.sin(2 * np.pi * 3 * t), t, saw) * (0.6 + 0.4 * np.sin(2 * np.pi * 27 * t)), 60) * np.minimum(1, t / 0.2) * np.minimum(1, (1.4 - t) / 0.4)
    yield "laugh", dull(tone(np.interp((t * 6) % 1, (0, 0.3, 1), (330, 420, 240)) * (1.15 - 0.25 * t), t, saw), 24) * np.clip(np.sin(np.pi * ((t * 6) % 1)) * 1.4 - 0.2, 0, 1)
    yield "bass", (tone(55, t) + 0.4 * tone(110, t)) * ((t * 4) % 1 < 0.6) * np.exp(-((t * 4) % 1) * 3)


FOLDER.mkdir(parents=True, exist_ok=True)
for name, sound in sounds():
    sound = sound / np.abs(sound).max() * 0.85
    sound[-200:] *= np.linspace(1, 0, 200)
    with wave.open(str(FOLDER / (name + ".wav")), "wb") as file:
        file.setparams((1, 2, RATE, 0, "NONE", ""))
        file.writeframes((sound * 32767).astype("<i2").tobytes())
    print(name)
