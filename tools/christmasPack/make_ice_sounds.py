"""Makes the sounds of tires on ice, played by Client/lua/vehicle/extensions/auto/SumoIce.lua.

Run from the repo root (needs numpy): python tools/christmasPack/make_ice_sounds.py
The game's own ice sound is close to white noise. These have no noise in them: only things that ring, like ice does.
Everything that runs past the end continues at the start, so they loop without a click.
"""
import wave
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parents[2] / "Client/art/sound/ice"
RATE = 44100


def add(track, sound, at):
    np.add.at(track, (np.arange(len(sound)) + int(at * RATE)) % len(track), sound)


def ring(tones, seconds):
    """Something that is hit once: [(pitch in Hz, loudness, time to fade in s)]"""
    t = np.arange(int(seconds * RATE)) / RATE
    sound = sum(loud * np.sin(2 * np.pi * pitch * t) * np.exp(-t / fade) for pitch, loud, fade in tones)
    return sound * np.minimum(1, t / 0.0006) * np.minimum(1, (seconds - t) / 0.004)


def crack(high, low, seconds):
    """The falling "pyew" of a crack running through a sheet of ice: high tones travel faster, so they arrive first"""
    t = np.arange(int(seconds * RATE)) / RATE
    pitch = low + (high - low) * np.exp(-t / (seconds * 0.13))
    sound = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) + 0.35 * np.sin(2 * np.pi * np.cumsum(pitch * 1.52) / RATE)
    return sound * np.minimum(1, t / 0.002) * np.exp(-t / (seconds * 0.3)) * np.minimum(1, (seconds - t) / 0.02)


def wave_around(length, rng, turns):
    """Slow movement between 0 and 1 that fits the loop"""
    t = np.arange(length) / length
    move = sum(np.sin(2 * np.pi * (n * t + rng.random())) / n ** 0.5 for n in turns)
    return (move - move.min()) / (move.max() - move.min())


def glide():
    """Rolling over a frozen lake: a hollow hum, small ticks and now and then a crack in the distance"""
    rng = np.random.default_rng(25)
    seconds = 9.0
    track = np.zeros(int(seconds * RATE))
    t = np.arange(len(track)) / RATE
    for pitch, loud in ((62, 0.5), (93, 0.42), (124, 0.3), (171, 0.24), (233, 0.16), (311, 0.09)):
        for shift in (-1, 0, 1):  # three that drift apart and together
            cycles = round(pitch * seconds) + shift * 3
            track += loud / 4 * np.sin(2 * np.pi * (cycles * t / seconds + rng.random())) * (0.35 + 0.65 * wave_around(len(track), rng, (1, 2, 3, 5)))
    at = 0.0
    while at < seconds:
        base = rng.uniform(420, 980)
        tones = [(base * k, loud, fade) for k, loud, fade in ((1, 1, 0.03), (1.58, 0.55, 0.02), (2.41, 0.3, 0.012))]
        add(track, ring(tones, 0.16) * 0.32 * rng.uniform(0.15, 1) ** 1.5, at)
        at += rng.exponential(0.085) + 0.02
    for at, high, low, long, loud in ((0.9, 2600, 330, 0.5, 0.3), (3.4, 1900, 260, 0.6, 0.22), (4.15, 3000, 420, 0.35, 0.16), (6.9, 2300, 290, 0.55, 0.28)):
        add(track, crack(high, low, long) * loud, at)
        add(track, crack(high * 0.9, low * 0.95, long) * loud * 0.35, at + 0.13)  # its echo
    return track


def scrape():
    """Sliding: the tires carve over the ice in short strokes, a crisp grinding with a glassy ring"""
    rng = np.random.default_rng(12)
    seconds = 5.0
    track = np.zeros(int(seconds * RATE))
    strokes = 0.25 + 0.75 * wave_around(len(track), rng, (3, 4, 7, 11)) ** 1.4
    speed = 0.75 + 0.5 * wave_around(len(track), rng, (2, 5, 6))
    at = 0.0
    while at < seconds:
        i = min(int(at * RATE), len(track) - 1)
        shift = rng.uniform(0.97, 1.03) * (0.9 + 0.2 * speed[i])
        tones = [(pitch * shift, loud, fade) for pitch, loud, fade in ((640, 0.8, 0.006), (1130, 1, 0.007), (1870, 0.6, 0.005), (2950, 0.28, 0.003))]
        add(track, ring(tones, 0.035) * strokes[i] * rng.uniform(0.5, 1), at)
        at += rng.uniform(0.8, 1.2) / (95 * speed[i])  # sticks and lets go this many times a second
    at = 0.1
    while at < seconds:  # splinters
        base = rng.uniform(1500, 2600)
        add(track, ring([(base, 1, 0.045), (base * 1.47, 0.5, 0.03), (base * 2.09, 0.25, 0.02)], 0.25) * rng.uniform(0.15, 0.5), at)
        at += rng.exponential(0.22) + 0.05
    return track


def save(name, track, loudness):
    track = track - track.mean()
    track = np.tanh(track / np.sqrt(np.mean(track ** 2)) * loudness)  # rounds off the few loudest peaks
    FOLDER.mkdir(parents=True, exist_ok=True)
    with wave.open(str(FOLDER / name), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((track * 0.9 * 32767).astype("<i2").tobytes())
    print(f"{name}: {len(track) / RATE:.1f} s")


save("ice_glide.wav", glide(), 0.2)
save("ice_scrape.wav", scrape(), 0.2)
