"""Synthesised sound effects and ambience, written as 16-bit mono WAVs."""
import os, sys, wave
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from bl import ROOT
OUT = os.path.join(ROOT, 'assets', 'audio')
SR = 44100
rng = np.random.default_rng(3)


def T(d): return np.arange(int(SR * d)) / SR
def noise(d): return rng.normal(size=int(SR * d))


def band(x, lo, hi):
    f = np.fft.rfft(x); k = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(f * (1 / (1 + (lo / np.maximum(k, 1e-3)) ** 4)) / (1 + (k / hi) ** 4), len(x))


def norm(x): return x / (np.abs(x).max() + 1e-9)


def save(name, x, peak=.8):
    x = (norm(x) * peak * 32767).astype('<i2')
    with wave.open(f'{OUT}/{name}.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(x.tobytes())
    print('audio', name)


def reverb(x, d=1.6, mix=.35):
    ir = noise(d) * np.exp(-T(d) * 5 / d)
    ir = band(ir, 200, 5000)
    n = len(x) + len(ir)
    wet = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)
    y = np.zeros(n); y[:len(x)] = norm(x)
    return y * (1 - mix) + norm(wet) * mix


def tone(f, d, dec, harm=((1, 1),)):
    t = T(d)
    return sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * dec * (1 + .4 * (h - 1))) for h, a in harm)


def at(parts, total):
    y = np.zeros(int(SR * total))
    for s, x in parts:
        i = int(s * SR); n = min(len(x), len(y) - i); y[i:i + n] += x[:n]
    return y


# Ambience is built in the frequency domain so it loops without a seam.
d = 24; n = SR * d; t = np.arange(n) / SR
def loopnoise(lo, hi):
    k = np.fft.rfftfreq(n, 1 / SR)
    s = np.exp(2j * np.pi * rng.random(len(k))) / (1 + (lo / np.maximum(k, 1e-3)) ** 4) / (1 + (k / hi) ** 4)
    return norm(np.fft.irfft(s, n))
def lfo(c, p): return .5 + .5 * np.sin(2 * np.pi * c * t / d + p)
wind = loopnoise(90, 260) * (.35 + .65 * lfo(3, 0) * lfo(2, 1)) + .4 * loopnoise(420, 640) * lfo(5, 2) ** 3 + .12 * loopnoise(900, 1500) * lfo(4, .4) ** 4
drone = sum(a * np.sin(2 * np.pi * round(f * d) / d * t + p) * (.6 + .4 * lfo(c, p)) for f, a, c, p in
            [(55, 1, 2, 0), (55.25, .8, 3, 1), (82.4, .45, 1, 2), (110, .3, 2, 3), (130.8, .16, 3, 4), (164.8, .10, 1, 5)])
save('ambience', wind * .55 + norm(drone) * .32, .7)

n = SR * 4; d = 4; t = np.arange(n) / SR
save('portal_loop', sum(a * np.sin(2 * np.pi * f * t + 2 * np.sin(2 * np.pi * m * t)) for f, a, m in [(110, 1, .5), (165, .5, .75), (220.25, .35, 1), (330, .15, 1.25)]) * (.75 + .25 * lfo(2, 0)) + .5 * loopnoise(500, 900) * lfo(3, 1), .6)
n = SR * 2; d = 2; t = np.arange(n) / SR
save('glide_loop', loopnoise(250, 900) * (.8 + .2 * lfo(2, 0)), .55)

t = T(.22); save('jump', band(noise(.22), 300, 1800) * np.sin(np.pi * t / .22) ** 2 * .6 + np.sin(2 * np.pi * (170 * t + 420 * t * t)) * np.exp(-t * 12) * .5, .5)
t = T(.35); save('wing', band(noise(.35), 120, 900) * np.sin(np.pi * np.minimum(t / .35, 1)) ** 1.5, .6)
for i in range(4):
    t = T(.13); save(f'step{i + 1}', band(noise(.13), 250, 2600) * np.exp(-t * 55) * .7 + np.sin(2 * np.pi * (95 + 12 * i) * t) * np.exp(-t * 42), .5)
t = T(.3); save('land', band(noise(.3), 80, 1100) * np.exp(-t * 22) + np.sin(2 * np.pi * 70 * t) * np.exp(-t * 18) * 1.2, .7)
t = T(.9); save('pound', norm(reverb(band(noise(.5), 40, 900) * np.exp(-T(.5) * 11) + 1.6 * np.sin(2 * np.pi * (62 * T(.5) - 22 * T(.5) ** 2)) * np.exp(-T(.5) * 7), 1.0, .3)), .95)
t = T(.5); save('charge', band(noise(.5), 200, 1500) * np.minimum(t * 12, 1) * np.exp(-t * 4), .6)
x = at([(rng.random() * .28, band(noise(.09), 300 + 900 * rng.random(), 4200) * np.exp(-T(.09) * 50) * rng.uniform(.3, 1)) for _ in range(26)] + [(0, band(noise(.3), 100, 2500) * np.exp(-T(.3) * 16) * 2)], .7)
save('smash', reverb(x, .7, .2), .85)
bell = ((1, 1), (2, .5), (2.76, .35), (5.4, .15))
save('rune', reverb(at([(i * .075, tone(f, 1.3, 4.5, bell)) for i, f in enumerate([523.25, 659.25, 783.99, 1046.5])], 1.8), 2, .35), .7)
save('altar', reverb(at([(i * .16, tone(f, 3, 1.6, bell)) for i, f in enumerate([130.8, 196, 261.6, 311.1, 392, 523.25])] + [(0, tone(65.4, 3.5, 1, ((1, 1), (2, .5))) * 1.5)], 4), 3, .45), .85)
save('portal_enter', reverb(norm(np.sin(2 * np.pi * np.cumsum(180 + 700 * (T(1.2) / 1.2) ** 2) / SR) * np.sin(np.pi * T(1.2) / 1.2)) + .5 * norm(band(noise(1.2), 600, 3000)) * (T(1.2) / 1.2) ** 2, 2, .5), .7)
save('hurt', reverb(np.sin(2 * np.pi * np.cumsum(330 - 380 * T(.45)) / SR) * np.exp(-T(.45) * 5), .8, .25), .6)
