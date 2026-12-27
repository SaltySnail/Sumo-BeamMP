"""Makes the Meme Pack boost sounds (Client/art/sound/meme/*.wav), synthesized from scratch, no samples.

Run from the repo root: python tools/memePack/make_sounds.py
Played by Client/lua/ge/extensions/SumoMemeBoost.lua on the car that boosted.
"""
import wave
from pathlib import Path

import numpy as np

OUT = Path("Client/art/sound/meme")
RATE = 22050
rng = np.random.default_rng(7)


def t_for(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def tone(freq, seconds, shape="sine"):
    """freq: a number or an array (Hz over time)."""
    t = t_for(seconds)
    freq = np.broadcast_to(np.asarray(freq, dtype=float), t.shape)
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    if shape == "square":
        return np.tanh(4 * np.sin(phase))
    if shape == "saw":
        return 2 * ((phase / (2 * np.pi)) % 1) - 1
    return np.sin(phase)


def envelope(n, attack, release):
    env = np.ones(n)
    a, r = int(attack * RATE), int(release * RATE)
    if a:
        env[:a] = np.linspace(0, 1, a)
    if r:
        env[-r:] *= np.linspace(1, 0, r)
    return env


def lowpass(x, amount):
    """One pole low pass, amount 0..1 (higher = darker)."""
    y = np.zeros_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = acc * amount + v * (1 - amount)
        y[i] = acc
    return y


def sneeze():
    ah_t = t_for(0.42)
    ah = tone(np.linspace(260, 520, ah_t.size), 0.42, "saw") * 0.35
    ah += tone(np.linspace(780, 1300, ah_t.size), 0.42) * 0.15  # a formant-ish second voice
    ah *= envelope(ah.size, 0.05, 0.03) * np.linspace(0.3, 1, ah.size)
    gap = np.zeros(int(0.05 * RATE))
    choo_t = t_for(0.38)
    noise = rng.standard_normal(choo_t.size)
    choo = (noise - lowpass(noise, 0.6)) * np.exp(-choo_t * 9) * 0.9  # a bright burst
    choo += tone(np.linspace(420, 180, choo_t.size), 0.38, "saw") * np.exp(-choo_t * 7) * 0.4  # "oo"
    return np.concatenate([ah, gap, choo])


def boing():
    t = t_for(0.9)
    freq = 180 + 260 * t + 90 * np.sin(2 * np.pi * 11 * t) * np.exp(-3 * t)
    return tone(freq, 0.9) * np.exp(-3.2 * t) * envelope(t.size, 0.005, 0.05)


def honk():
    parts = []
    for length, drop in ((0.16, 0), (0.12, 0), (0.6, 60)):
        t = t_for(length)
        bend = np.linspace(0, -drop, t.size)
        vibrato = 4 * np.sin(2 * np.pi * 7 * t)
        blast = sum(tone(f + bend + vibrato, length, "square") for f in (311, 392, 466)) / 3
        parts += [blast * envelope(t.size, 0.01, 0.04), np.zeros(int(0.05 * RATE))]
    return np.concatenate(parts) * 0.8


def hup():
    t = t_for(0.35)
    noise = rng.standard_normal(t.size)
    sweep = lowpass(noise, 0.97) * 6 * np.linspace(0.2, 1, t.size)
    whistle = tone(np.linspace(300, 900, t.size), 0.35) * 0.25
    return (sweep + whistle) * envelope(t.size, 0.02, 0.08)


def chonk():
    t = t_for(0.75)
    thud = tone(np.linspace(85, 32, t.size), 0.75) * np.exp(-t * 5)
    noise = rng.standard_normal(t.size)
    crunch = lowpass(noise, 0.85) * 3 * np.exp(-t * 22)
    wobble = tone(140, 0.75, "square") * np.exp(-t * 12) * 0.15
    return (thud + crunch + wobble) * envelope(t.size, 0.002, 0.1)


def save(name, samples):
    samples = samples / max(np.max(np.abs(samples)), 1e-9) * 0.9
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((samples * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    for name, make in (("sneeze", sneeze), ("boing", boing), ("honk", honk), ("hup", hup), ("chonk", chonk)):
        save(name, make())
        print("made", OUT / f"{name}.wav")
