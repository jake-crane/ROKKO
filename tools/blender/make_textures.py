"""Tileable PBR texture sets (albedo / normal / ORM), generated from scratch."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from bl import save_png, TEX

N = 1024
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
rng = np.random.default_rng(7)


def spec_noise(beta, seed, lo=1, hi=512, stretch=(1, 1)):
    """Tileable noise with a 1/f^beta spectrum, normalised to 0..1."""
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.normal(size=(N, N)))
    fy = np.fft.fftfreq(N)[:, None] * N * stretch[1]
    fx = np.fft.fftfreq(N)[None] * N * stretch[0]
    k = np.hypot(fx, fy)
    a = np.where((k >= lo) & (k <= hi), 1 / np.maximum(k, 1) ** beta, 0)
    n = np.fft.ifft2(f * a).real
    lo_, hi_ = np.percentile(n, [1, 99])
    return np.clip((n - lo_) / (hi_ - lo_), 0, 1).astype(np.float32)


def worley(n, seed, warp=0.0, wn=None):
    r = np.random.default_rng(seed)
    pts = r.random((n, n, 3)).astype(np.float32)
    u, v = xx * n, yy * n
    if warp:
        u = u + (wn[0] - .5) * warp
        v = v + (wn[1] - .5) * warp
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    f1 = np.full((N, N), 9., np.float32); f2 = f1.copy(); cid = np.zeros_like(f1)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            p = pts[(iv + dy) % n, (iu + dx) % n]
            d = np.hypot(iu + dx + p[..., 0] - u, iv + dy + p[..., 1] - v)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d)); cid = np.where(near, p[..., 2], cid)
            f1 = np.where(near, d, f1)
    return f2 - f1, f1, cid


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(h, sigma):
    f = np.fft.fft2(h)
    fy = np.fft.fftfreq(N)[:, None]; fx = np.fft.fftfreq(N)[None]
    return np.fft.ifft2(f * np.exp(-2 * np.pi ** 2 * sigma ** 2 * (fx ** 2 + fy ** 2))).real.astype(np.float32)


def lerp(a, b, t):
    return np.asarray(a, np.float32) * (1 - t[..., None]) + np.asarray(b, np.float32) * t[..., None]


def write(name, albedo, height, rough, strength, ao_strength=1.6):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength * N / 1024
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength * N / 1024
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)      # +Y up (OpenGL) with image rows going down
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    ao = np.clip(1 - np.maximum(blur(height, 10) - height, 0) * ao_strength * 2.2, 0.15, 1)
    save_png(f'{TEX}/{name}_albedo.png', albedo * (0.55 + 0.45 * ao[..., None]))
    save_png(f'{TEX}/{name}_normal.png', n * .5 + .5)
    save_png(f'{TEX}/{name}_orm.png', np.stack([ao, np.clip(rough, 0.05, 1), np.zeros_like(ao)], -1))
    print('texture', name)


big, mid, fine = spec_noise(1.6, 1), spec_noise(1.2, 2, 6), spec_noise(.7, 3, 40)
warp = (spec_noise(1.8, 4), spec_noise(1.8, 5))

# Weathered cracked rock
e1, _, c1 = worley(5, 11, 1.2, warp)
e2, _, c2 = worley(13, 12, 1.6, warp)
crack = sstep(0, .07, e1) * .7 + sstep(0, .10, e2) * .3
h = crack * .45 + c1 * .18 + c2 * .1 + mid * .22 + fine * .10
col = lerp((.27, .29, .35), (.50, .52, .58), np.clip(big * .5 + c1 * .3 + mid * .3, 0, 1))
col = lerp(col, (.33, .36, .31), sstep(.62, .9, warp[0]) * .5)
write('rock', col * (.72 + .28 * crack[..., None]), h, .82 + .14 * fine - .1 * big, 9)

# Gothic ashlar masonry: 6 courses, offset blocks of uneven width
rows = 6
cols = 3
wx_, wy_ = xx + (warp[0] - .5) * .012, yy + (warp[1] - .5) * .012
ry = wy_ * rows; ri = np.floor(ry).astype(int) % rows; fy = ry - np.floor(ry)
off = np.array([0, .5, .15, .62, .3, .8])[ri]
jit = rng.uniform(-.13, .13, (rows, cols))
cxu = wx_ * cols + off
best = np.full((N, N), 9., np.float32); block = np.zeros((N, N), np.float32)
ci = np.floor(cxu).astype(int)
for k in (-1, 0, 1, 2):
    edge = ci + k + jit[ri, (ci + k) % cols]
    d = np.abs(cxu - edge)
    best = np.minimum(best, d)
left = np.zeros((N, N), int)
for k in (-1, 0, 1):
    edge = ci + k + jit[ri, (ci + k) % cols]
    left = np.where(cxu >= edge, ci + k, left)
block = rng.random((rows, cols))[ri, left % cols].astype(np.float32)
tilt = rng.uniform(-1, 1, (rows, cols))[ri, left % cols].astype(np.float32)
dist = np.minimum(best / cols, np.minimum(fy, 1 - fy) / rows) + (mid - .5) * .012
face = sstep(.004, .022, dist)
chips = sstep(.0, .16, worley(17, 21, 1.5, warp)[0])
h = face * .62 + block * .10 + tilt * (fy - .5) * .06 + mid * .16 * face + fine * .07 + (chips - 1) * .08
col = lerp((.31, .32, .37), (.52, .51, .54), np.clip(block * .55 + big * .35 + mid * .2, 0, 1))
col = lerp((.13, .14, .15), col, face)
streak = spec_noise(1.3, 31, 1, 512, (.6, 5))
col = lerp(col, (.20, .23, .22), sstep(.55, 1, streak) * .45)
write('masonry', col, h, .80 + .15 * fine - .12 * block, 10)

# Rounded cobbles
e, f1, cid = worley(9, 41, .5, warp)
dome = sstep(.02, .42, e)
h = dome * .75 + cid * .12 + mid * .10 + fine * .05
col = lerp((.24, .26, .31), (.47, .48, .53), np.clip(cid * .7 + mid * .35, 0, 1))
col = lerp((.10, .105, .09), col, sstep(.03, .16, e))
write('cobble', col, h, .92 - .38 * dome + .12 * fine, 11)

# Dead ground: soil, pebbles, scraps of grass
e, f1, cid = worley(26, 51, .8, warp)
peb = np.where(cid > .72, sstep(.42, .12, f1), 0)
strands = np.zeros((N, N), np.float32)
r = np.random.default_rng(9)
for _ in range(2600):
    x, y, a, L = r.random() * N, r.random() * N, r.random() * 6.28, r.uniform(14, 46)
    t = np.arange(0, L, .5); cu = r.uniform(-.02, .02)
    px = (x + np.cos(a + cu * t) * t).astype(int) % N; py = (y + np.sin(a + cu * t) * t).astype(int) % N
    v = r.uniform(.4, 1)
    strands[py, px] = v; strands[(py + 1) % N, px] = v
soft = blur(strands, .8)
h = big * .3 + mid * .38 + fine * .12 + peb * .28 + soft * .22
col = lerp((.115, .11, .105), (.24, .225, .20), np.clip(mid * .7 + big * .4, 0, 1))
col = lerp(col, (.18, .22, .15), sstep(.45, .85, warp[1]) * .75)
col = lerp(col, (.36, .36, .38), peb * .8)
col = lerp(col, (.33, .31, .22), np.clip(soft, 0, 1) * .55)
write('ground', col, h, .95 - .18 * peb, 7)

# Bark: vertical ridges (V runs up the trunk)
ridge = spec_noise(1.1, 61, 3, 512, (.45, 4.5))
ridge2 = np.abs(spec_noise(1.2, 62, 3, 512, (.5, 4)) - .5) * 2
h = ridge * .5 + ridge2 * .4 + fine * .08
col = lerp((.09, .085, .09), (.29, .27, .28), np.clip(ridge * .6 + ridge2 * .4, 0, 1))
write('bark', col, h, .9 + .1 * fine, 9)

# General purpose noise for shaders (R: soft clouds, G: mid, B: fine)
save_png(f'{TEX}/noise.png', np.stack([big, mid, fine], -1))
