"""Small signed-distance-field sculpting kit used to generate ROKKO's art.

Shapes are lists of primitives that are smoothly unioned / subtracted in order. The field
is meshed through OpenVDB, and the same field is later sampled for skin weights,
colours and ambient occlusion, so everything stays consistent with the sculpt.
"""
import numpy as np
import openvdb

INF = 1e3


def V(*a):
    return np.array(a, dtype=np.float32)


# ---------------------------------------------------------------- noise
def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263
         + iz.astype(np.int64) * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return ((h ^ (h >> 13)) & 0xFFFFFF).astype(np.float32) / float(0xFFFFFF)


def noise3(p, freq=1.0, seed=0):
    """Value noise in [-1, 1]."""
    q = p * freq
    i = np.floor(q).astype(np.int32)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        wx = f[..., 0] if dx else 1 - f[..., 0]
        for dy in (0, 1):
            wy = f[..., 1] if dy else 1 - f[..., 1]
            for dz in (0, 1):
                wz = f[..., 2] if dz else 1 - f[..., 2]
                out = out + wx * wy * wz * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return out * 2 - 1


def fbm(p, freq=1.0, octaves=4, seed=0):
    out, amp, tot = 0, 1.0, 0
    for o in range(octaves):
        out = out + amp * noise3(p, freq * 2 ** o, seed + o * 17)
        tot += amp
        amp *= 0.5
    return out / tot


def worley3(p, freq=1.0, seed=0):
    """Returns (edge distance F2-F1, F1, cell random) in cell units."""
    q = p * freq
    i = np.floor(q).astype(np.int32)
    f1 = np.full(p.shape[:-1], 9.0, np.float32)
    f2 = f1.copy()
    cid = np.zeros_like(f1)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz
                r = _hash(cx, cy, cz, seed)
                ex = cx + r - q[..., 0]
                ey = cy + _hash(cx, cy, cz, seed + 1) - q[..., 1]
                ez = cz + _hash(cx, cy, cz, seed + 2) - q[..., 2]
                d = np.sqrt(ex * ex + ey * ey + ez * ez)
                near = d < f1
                f2 = np.where(near, f1, np.minimum(f2, d))
                cid = np.where(near, r, cid)
                f1 = np.where(near, d, f1)
    return f2 - f1, f1, cid


# ---------------------------------------------------------------- primitives
class Prim:
    def __init__(self, fn, lo, hi, k=0.02, op='add', bone=None, mat='skin'):
        self.fn, self.lo, self.hi = fn, np.array(lo, np.float32), np.array(hi, np.float32)
        self.k, self.op, self.bone, self.mat = k, op, bone, mat

    def mirrored(self):
        fn = self.fn
        flip = V(-1, 1, 1)
        lo, hi = self.lo.copy(), self.hi.copy()
        lo[0], hi[0] = -self.hi[0], -self.lo[0]
        bone = self.bone[:-2] + '.R' if self.bone and self.bone.endswith('.L') else self.bone
        return Prim(lambda p: fn(p * flip), lo, hi, self.k, self.op, bone, self.mat)


def euler(rx=0, ry=0, rz=0):
    rx, ry, rz = np.radians([rx, ry, rz])
    cx, sx, cy, sy, cz, sz = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry), np.cos(rz), np.sin(rz)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return (Z @ Y @ X).astype(np.float32)


def ellipsoid(c, r, rot=(0, 0, 0), **kw):
    c, r = V(*c), V(*r)
    R = euler(*rot)

    def fn(p):
        q = (p - c) @ R
        k0 = np.linalg.norm(q / r, axis=-1)
        k1 = np.linalg.norm(q / (r * r), axis=-1)
        return np.where(k1 < 1e-6, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-6))
    m = r.max()
    return Prim(fn, c - m, c + m, **kw)


def cone(a, b, r1, r2, flat=None, **kw):
    """Round cone from a to b. flat=(axis, scale) squashes it along an axis."""
    a, b = V(*a), V(*b)
    S = np.ones(3, np.float32)
    F = np.eye(3, dtype=np.float32)
    if flat is not None:
        ax = V(*flat[0])
        ax /= np.linalg.norm(ax)
        t = V(0, 0, 1) if abs(ax[2]) < 0.9 else V(1, 0, 0)
        u = np.cross(ax, t); u /= np.linalg.norm(u)
        F = np.stack([ax, u, np.cross(ax, u)], axis=1).astype(np.float32)
        S = V(1 / flat[1], 1, 1)
    A, B = (a @ F) * S, (b @ F) * S
    ba = B - A
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = max(l2 - rr * rr, 1e-9)
    il2 = 1 / l2
    minscale = 1.0 if flat is None else 0.5 + 0.5 * flat[1]

    def fn(p):
        q = (p @ F) * S
        pa = q - A
        y = pa @ ba
        z = y - l2
        t = pa * l2 - ba * y[..., None]
        x2 = (t * t).sum(-1)
        y2, z2 = y * y * l2, z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
        c2 = np.sign(y) * a2 * y2 < k
        d = np.where(c2, np.sqrt(x2 + y2) * il2 - r1, d)
        c1 = np.sign(z) * a2 * z2 > k
        d = np.where(c1, np.sqrt(x2 + z2) * il2 - r2, d)
        return d * minscale
    m = max(r1, r2)
    return Prim(fn, np.minimum(a, b) - m, np.maximum(a, b) + m, **kw)


def chain(pts, radii, **kw):
    return [cone(pts[i], pts[i + 1], radii[i], radii[i + 1], **kw) for i in range(len(pts) - 1)]


def box(c, half, r=0.02, rot=(0, 0, 0), **kw):
    c, h = V(*c), V(*half)
    R = euler(*rot)

    def fn(p):
        q = np.abs((p - c) @ R) - (h - r)
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
    e = np.abs(R) @ h
    return Prim(fn, c - e, c + e, **kw)


def cylinder(c, radius, half_h, r=0.02, sides=0, axis=2, **kw):
    """Upright cylinder, or regular prism if sides > 0."""
    c = V(*c)
    o = [i for i in range(3) if i != axis]

    def fn(p):
        q = p - c
        x, y = q[..., o[0]], q[..., o[1]]
        if sides:
            an = np.pi / sides
            ang = np.mod(np.arctan2(y, x), 2 * an) - an
            rad = np.hypot(x, y) * np.cos(ang)
        else:
            rad = np.hypot(x, y)
        dx = rad - radius + r
        dy = np.abs(q[..., axis]) - half_h + r
        return np.minimum(np.maximum(dx, dy), 0) + np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - r
    e = np.full(3, radius * (1.0 / np.cos(np.pi / sides) if sides else 1.0), np.float32)
    e[axis] = half_h
    return Prim(fn, c - e, c + e, **kw)


def arch(cx, z0, width, spring, rise, y0, y1, **kw):
    """Pointed gothic arch opening, extruded along Y between y0 and y1."""
    w = width / 2
    R = (w * w + rise * rise) / (2 * w)

    def fn(p):
        x = np.abs(p[..., 0] - cx)
        z = p[..., 2] - z0
        body = np.maximum(np.maximum(x - w, -z), z - spring)
        circ = np.hypot(x + (R - w), z - spring) - R
        top = np.maximum(circ, spring - z)
        d2 = np.minimum(body, top)
        dy = np.abs(p[..., 1] - (y0 + y1) / 2) - (y1 - y0) / 2
        return np.maximum(d2, dy)
    return Prim(fn, (cx - w, y0, z0), (cx + w, y1, z0 + spring + rise), **kw)


def sym(prims):
    out = []
    for p in prims if isinstance(prims, (list, tuple)) else [prims]:
        out += [p, p.mirrored()]
    return out


# ---------------------------------------------------------------- evaluation
def _combine(D, d, k, op):
    if op == 'add':
        h = np.clip(0.5 + 0.5 * (D - d) / k, 0, 1)
        return D * (1 - h) + d * h - k * h * (1 - h)
    h = np.clip(0.5 - 0.5 * (D + d) / k, 0, 1)
    return D * (1 - h) - d * h + k * h * (1 - h)


def eval_points(prims, P):
    D = np.full(P.shape[:-1], INF, np.float32)
    for pr in prims:
        m = 0.12 + pr.k * 2
        near = np.all((P > pr.lo - m) & (P < pr.hi + m), axis=-1)
        if pr.op == 'add':
            d = pr.fn(P)
            D = np.where(D >= INF, d, _combine(D, d, pr.k, 'add')).astype(np.float32)
        elif near.any():
            D[near] = _combine(D[near], pr.fn(P[near]), pr.k, 'sub')
    return D


def mesh(prims, voxel, displace=None, clip_floor=None):
    """Mesh the field. displace(P) -> offset added to the distance (positive erodes)."""
    adds = [p for p in prims if p.op == 'add']
    pad = voxel * 5 + 0.04
    lo = np.min([p.lo for p in adds], 0) - pad
    hi = np.max([p.hi for p in adds], 0) + pad
    n = np.ceil((hi - lo) / voxel).astype(int) + 1
    ax = [lo[i] + np.arange(n[i], dtype=np.float32) * voxel for i in range(3)]
    D = np.full(n, INF, np.float32)
    band = voxel * 4
    for pr in prims:
        m = band + pr.k * 1.5
        i0 = np.clip(np.floor((pr.lo - m - lo) / voxel).astype(int), 0, n)
        i1 = np.clip(np.ceil((pr.hi + m - lo) / voxel).astype(int) + 1, 0, n)
        if (i1 <= i0).any():
            continue
        sl = tuple(slice(i0[i], i1[i]) for i in range(3))
        P = np.stack(np.meshgrid(ax[0][sl[0]], ax[1][sl[1]], ax[2][sl[2]], indexing='ij'), -1)
        D[sl] = _combine(D[sl], pr.fn(P), pr.k, pr.op)
    if displace is not None:
        near = np.abs(D) < band * 2.0
        idx = np.argwhere(near)
        P = lo + idx.astype(np.float32) * voxel
        for s in range(0, len(P), 2_000_000):
            j = idx[s:s + 2_000_000]
            D[j[:, 0], j[:, 1], j[:, 2]] += displace(P[s:s + 2_000_000])
    if clip_floor is not None:
        z = ax[2][None, None, :]
        D = np.maximum(D, clip_floor - z)
    D = np.clip(D, -band, band).astype(np.float32)
    g = openvdb.FloatGrid(band)
    g.copyFromArray(D)
    pts, tris, quads = g.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    return pts * voxel + lo, tris, quads


def gradient(prims, P, e=0.004):
    g = np.stack([eval_points(prims, P + V(*(e * np.eye(3)[i]))) - eval_points(prims, P - V(*(e * np.eye(3)[i])))
                  for i in range(3)], -1)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-6)


def ambient_occlusion(prims, P, N, dists=(0.02, 0.05, 0.1, 0.18), strength=1.0):
    occ, w = 0, 1.0
    for d in dists:
        occ = occ + w * np.clip(d - eval_points(prims, P + N * d), 0, d) / d
        w *= 0.75
    return np.clip(1 - strength * occ / 2.0, 0, 1)
