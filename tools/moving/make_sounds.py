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
    # for the film arenas. New ones go at the end: the noise of the ones above stays the same then
    t = time(1.3)
    throat = tone(np.interp(t, (0, 0.25, 1.3), (70, 105, 48)) * (1 + 0.05 * np.sin(2 * np.pi * 31 * t)), t, saw)
    yield "roar", dull(np.tanh(2.5 * (throat + 0.8 * hiss(t, 40))) * (0.65 + 0.35 * np.sin(2 * np.pi * 23 * t)), 26) * np.minimum(1, t / 0.12) * np.minimum(1, (1.3 - t) / 0.6)
    t = time(1.6)
    yield "foghorn", dull(tone(82, t, saw) + tone(123.5, t, saw) * 0.7, 70) * np.minimum(1, t / 0.1) * np.minimum(1, (1.6 - t) / 0.4)
    yield "groan", dull(tone(58 + 16 * np.sin(2 * np.pi * 0.9 * t) + 5 * np.sin(2 * np.pi * 5.3 * t), t, saw) * (0.5 + 0.5 * hiss(t, 300)), 44) * np.minimum(1, t / 0.3) * np.minimum(1, (1.6 - t) / 0.4)
    t = time(0.9)
    yield "crack", hiss(t, 3) * (np.exp(-t / 0.03) + 0.6 * np.exp(-np.abs(t - 0.14) / 0.02) + 0.5 * np.exp(-np.abs(t - 0.31) / 0.03)) + 0.6 * thump(t, 40, 0.2)
    yield "stomp", thump(t, 32, 0.28) + 0.35 * hiss(t, 90) * np.exp(-t / 0.18)
    yield "zap", dull(np.sign(tone(100, t)) * (0.4 + 0.6 * (hiss(t, 200) > 0.05)) + 0.6 * hiss(t, 3) * (hiss(t, 260) > 0), 4) * np.minimum(1, (0.9 - t) / 0.3)
    yield "train", dull(tone(311, t, saw) + tone(370, t, saw) + tone(466, t, saw), 14) * np.minimum(1, t / 0.04) * np.minimum(1, (0.9 - t) / 0.2)
    t = time(1.2)
    yield "phone", (tone(1040, t) + tone(1290, t)) * (0.55 + 0.45 * np.sign(tone(24, t))) * np.minimum(1, np.minimum(t, 1.2 - t) / 0.05)
    beats = (t * 3.34) % 1 / 3.34
    yield "drums", tone(70 + 60 * np.exp(-beats / 0.03), beats, np.sin) * np.exp(-beats / 0.1) + 0.2 * hiss(t, 8) * np.exp(-beats / 0.02)
    yield "splash", hiss(t, 6) * np.minimum(1, t / 0.03) * np.exp(-t / 0.3) + 0.5 * hiss(t, 40) * np.exp(-t / 0.5)


FOLDER.mkdir(parents=True, exist_ok=True)
for name, sound in sounds():
    sound = sound / np.abs(sound).max() * 0.85
    sound[-200:] *= np.linspace(1, 0, 200)
    with wave.open(str(FOLDER / (name + ".wav")), "wb") as file:
        file.setparams((1, 2, RATE, 0, "NONE", ""))
        file.writeframes((sound * 32767).astype("<i2").tobytes())
    print(name)
