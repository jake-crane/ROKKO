"""Gothic environment kit. Usage: blender -b --factory-startup -P kit.py -- [piece ...]
Objects named *-col get a trimesh collider on import into Godot."""
import os, sys, math, time
sys.path.insert(0, os.path.dirname(__file__))
import bpy
import numpy as np
import sdfkit as S
from sdfkit import V, box, cylinder, arch, cone, ellipsoid, chain, Prim
import bl

PIECES = {}
def piece(f): PIECES[f.__name__] = f; return f


def sculpt(name, prims, voxel, tris, mat='masonry', erode=.05, freq=.9, seed=1, col=True, angle=.75, floor=None):
    """Mesh the field with weathering, reduce it, and store ambient occlusion in vertex colour."""
    def disp(p):
        return erode * (.55 * S.fbm(p, freq, 3, seed) + .45 * S.noise3(p, freq * 6, seed + 9)) + erode * .35
    ob = bl.from_vdb(name, S.mesh(prims, voxel, displace=disp if erode else None, clip_floor=floor), mat)
    bl.decimate_to(ob, tris)
    me = ob.data
    P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
    N = np.empty(len(P) * 3, np.float32); me.vertices.foreach_get('normal', N); N = N.reshape(-1, 3)
    ao = S.ambient_occlusion(prims, P + N * voxel, N, (.12, .3, .7, 1.4), .85)
    paint_ao(ob, ao)
    bl.autosmooth(ob, angle)
    ob.name = name + ('-col' if col else '')
    return ob


def paint_ao(ob, ao):
    a = ob.data.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    c = np.ones((len(ao), 4), np.float32); c[:, :3] = np.asarray(ao)[:, None]
    a.data.foreach_set('color_srgb', c.ravel())
    ob.data.color_attributes.active_color = a


def cut_above(x0, x1, y0, y1, zmin, zmax, seed, course=.5, freq=.45):
    """Remove everything above a stepped, broken masonry line."""
    def fn(p):
        q = np.stack([np.round(p[..., 0] / .6) * .6, p[..., 1] * .3, np.zeros_like(p[..., 0]) + seed], -1)
        h = zmin + (zmax - zmin) * (.5 + .62 * S.fbm(q, freq, 2, seed))
        return np.round(h / course) * course - p[..., 2]
    return Prim(fn, (x0, y0, zmin - .5), (x1, y1, 99), k=.05, op='sub')


def tubes(name, paths, mat, n=8, uv_v=2.0, col=True):
    vs, fs, uvs = [], [], []
    for pts, rad in paths:
        pts = np.asarray(pts, float); base = len(vs)
        d0 = pts[1] - pts[0]; ref = np.array([1, 0, 0.]) if abs(d0[0]) < .7 * np.linalg.norm(d0) else np.array([0, 1, 0.])
        run = 0
        for i, p in enumerate(pts):
            d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; d /= np.linalg.norm(d)
            u = np.cross(d, ref); u /= np.linalg.norm(u); v = np.cross(d, u); ref = np.cross(u, d) * 1.0
            if i: run += np.linalg.norm(p - pts[i - 1])
            for j in range(n + 1):
                a = 2 * math.pi * j / n
                vs.append(p + rad[i] * (math.cos(a) * u + math.sin(a) * v)); uvs.append((j / n * max(1, round(rad[0] * 6)), run / uv_v))
        for i in range(len(pts) - 1):
            for j in range(n):
                q = base + i * (n + 1) + j
                fs.append([q, q + 1, q + n + 2, q + n + 1])
        fs.append([base + j for j in range(n)][::-1]); fs.append([base + (len(pts) - 1) * (n + 1) + j for j in range(n)])
    ob = bl.make_object(name + ('-col' if col else ''), vs, fs, mat)
    if bl.signed_volume(ob.data) < 0: ob.data.flip_normals()
    lay = ob.data.uv_layers.new(name='UVMap')
    for l in ob.data.loops: lay.data[l.index].uv = uvs[l.vertex_index]
    bl.autosmooth(ob, 1.0)
    return ob


SPIRAL = [(.92, .92), (-.92, .92), (-.92, -.92), (.92, -.92), (.92, .22), (-.18, .22), (-.18, -.30), (.34, -.30)]


def glyph(name, size, depth, y=0, z=0, mat='rune_glow', both=False):
    """Square spiral rune as raised strokes facing -Y."""
    P = []
    for (x0, y0), (x1, y1) in zip(SPIRAL[:-1], SPIRAL[1:]):
        P.append(box((size * (x0 + x1) / 2, y, z + size * (y0 + y1) / 2), (size * (abs(x1 - x0) / 2 + .15), depth, size * (abs(y1 - y0) / 2 + .15)), r=size * .05, k=.001))
    ob = bl.from_vdb(name, S.mesh(P, size * .055), mat)
    bl.decimate_to(ob, 500); bl.autosmooth(ob, .6)
    return ob


# ------------------------------------------------------------------ cathedral
def _wall(w=8, h=12, d=1.1, sill=2.6, ow=3.2, spring=4.4, rise=2.5):
    P = [box((0, 0, h / 2), (w / 2 + .02, d / 2, h / 2), k=.02),
         box((0, 0, .45), (w / 2 + .02, d / 2 + .22, .45), r=.08, k=.04), box((0, 0, h - .25), (w / 2 + .02, d / 2 + .25, .25), r=.06, k=.05),
         box((0, 0, 2.2), (w / 2 + .02, d / 2 + .10, .12), r=.05, k=.04)]
    fr = arch(0, sill - .35, ow + .8, spring + .35, rise + .45, -d / 2 - .18, d / 2 + .18, k=.03)
    P.append(fr)
    P.append(arch(0, sill, ow, spring, rise, -d, d, k=.05, op='sub'))
    for x in (-w / 2, w / 2):
        P += [box((x, 0, h * .44), (.55, d / 2 + .75, h * .44), r=.06, k=.05), box((x, 0, h * .5), (.48, d / 2 + .38, h * .5), r=.06, k=.05)]
    # tracery: mullion, two lancets and a ring
    P += [cylinder((0, 0, sill + spring / 2 + .2), .11, spring / 2 + .3, k=.03)]
    zr = sill + spring + .85
    a = np.linspace(0, 2 * np.pi, 13)
    P += chain([(.62 * math.cos(t), 0, zr + .62 * math.sin(t)) for t in a], [.09] * 13, k=.03)
    for s in (-1, 1):
        P += chain([(0, 0, sill + spring - .7), (s * .45, 0, sill + spring + .05), (s * .80, 0, sill + spring + .32), (s * 1.62, 0, sill + spring - .55)], [.09] * 4, k=.03)
    return P


@piece
def wall_window(): return [sculpt('wall_window', _wall(), .075, 7000, erode=.05)]


@piece
def wall_ruin(): return [sculpt('wall_ruin', _wall() + [cut_above(-5, 5, -2, 2, 3.5, 8.5, 5)], .075, 6000, erode=.07, seed=4)]


@piece
def facade():
    W, H, D = 23, 19, 1.7
    P = [box((0, 0, H / 2), (W / 2, D / 2, H / 2), k=.02), box((0, 0, .5), (W / 2 + .1, D / 2 + .3, .5), r=.1, k=.05), box((0, 0, 9.4), (W / 2 + .1, D / 2 + .25, .22), r=.08, k=.05)]
    for i, (ex, dy) in enumerate(((1.5, .45), (.8, .75))):
        P.append(arch(0, 0, 5 + ex, 4.6 + ex * .3, 3.4 + ex * .5, -D / 2 - (.9 - dy), D / 2 + .1, k=.03))
    P.append(arch(0, -.5, 5, 5.1, 3.4, -9, 9, k=.05, op='sub'))
    for s in (-1, 1):
        P.append(arch(s * 7.4, 1.2, 2.6, 4.6, 2.2, -D, -D / 2 + .55, k=.05, op='sub'))
        P += [box((s * 4.4, -.4, 7.5), (.55, D / 2 + .5, 7.5), r=.08, k=.05), box((s * (W / 2 - .4), -.3, 6.5), (.75, D / 2 + .7, 6.5), r=.08, k=.05)]
        P += [cone((s * 4.4, -.75, 15), (s * 4.4, -.75, 18), .55, .05, k=.05)]
    P.append(cylinder((0, 0, 13.2), 3.1, D / 2 + .28, axis=1, r=.1, k=.04)); P.append(cylinder((0, 0, 13.2), 2.6, 5, axis=1, k=.04, op='sub'))
    a = np.linspace(0, 2 * np.pi, 9)[:-1]
    P += [cone((.55 * math.cos(t), 0, 13.2 + .55 * math.sin(t)), (2.7 * math.cos(t), 0, 13.2 + 2.7 * math.sin(t)), .13, .13, k=.05) for t in a if not (1.0 < t < 1.8)]
    b = np.linspace(0, 2 * np.pi, 17)
    P += chain([(.6 * math.cos(t), 0, 13.2 + .6 * math.sin(t)) for t in b], [.13] * 17, k=.04) + chain([(1.75 * math.cos(t), 0, 13.2 + 1.75 * math.sin(t)) for t in b[:13]], [.10] * 13, k=.04)
    # broken gable
    def gable(p):
        x = np.round(p[..., 0] / .6) * .6
        q = np.stack([x, 0 * x, 0 * x], -1)
        return np.round((19.2 - np.abs(x - 1.2) * .62 - 1.6 * (S.fbm(q, .5, 2, 3) + .3)) / .45) * .45 - p[..., 2]
    P.append(Prim(gable, (-13, -3, 8), (13, 3, 30), k=.05, op='sub'))
    return [sculpt('facade', P, .115, 16000, erode=.07)]


def _pillar(h):
    P = [cylinder((0, 0, h / 2), .52, h / 2, k=.03), cylinder((0, 0, .3), 1.0, .3, r=.08, sides=8, k=.03), cylinder((0, 0, .75), .82, .2, r=.08, k=.06)]
    for i in range(8):
        t = i * math.pi / 4 + math.pi / 8
        P.append(cylinder((.52 * math.cos(t), .52 * math.sin(t), h / 2), .16, h / 2, k=.03))
    return P


@piece
def pillar():
    h = 10
    return [sculpt('pillar', _pillar(h) + [cone((0, 0, h - .9), (0, 0, h - .25), .6, .85, k=.08), cylinder((0, 0, h - .15), 1.0, .15, r=.05, sides=8, k=.03)], .06, 3500, erode=.03)]


@piece
def pillar_broken(): return [sculpt('pillar_broken', _pillar(5) + [Prim(lambda p: 3.6 + .5 * S.noise3(p, .9, 4) + p[..., 0] * .22 - p[..., 2], (-2, -2, 2.5), (2, 2, 9), k=.04, op='sub')], .06, 2600, erode=.04)]


@piece
def pillar_fallen():
    P = [Prim(lambda p, f=q.fn: f(np.stack([p[..., 0], -p[..., 2] + 0.55, p[..., 1] + 2.4], -1)), (-1.1, -2.6, -.6), (1.1, 2.8, 1.7), k=q.k) for q in _pillar(4.8)]
    return [sculpt('pillar_fallen', P, .06, 2600, erode=.05, seed=3)]


@piece
def rib():
    # The nave vault rib: a pointed band across 13 m
    P = [arch(0, -.3, 14.2, .3, 9.6, -.42, .42, k=.02), arch(0, -.3, 14.8, .3, 9.95, -.2, .2, k=.04), arch(0, -1, 12.8, 1, 8.8, -2, 2, k=.05, op='sub')]
    return [sculpt('rib', P, .085, 3600, erode=.05)]


@piece
def tower():
    B, H = 4.5, 22
    P = [box((0, 0, H / 2 - .5), (B, B, H / 2 + .5), k=.02), box((0, 0, .6), (B + .3, B + .3, .7), r=.1, k=.05)]
    for z in (7.4, 14.8, 21.8): P.append(box((0, 0, z), (B + .22, B + .22, .2), r=.08, k=.05))
    for sx in (-1, 1):
        for sy in (-1, 1): P.append(box((sx * B, sy * B, H / 2 + .4), (.6, .6, H / 2 + .5), r=.08, k=.05))
    for z0 in (1.6, 8.6, 15.8):
        for t in (-1, 1):
            P.append(arch(0, z0, 2.0, 2.8, 1.6, t * B - .5, t * B + .5, k=.05, op='sub'))
            q = arch(0, z0, 2.0, 2.8, 1.6, t * B - .5, t * B + .5, k=.05, op='sub')
            P.append(Prim(lambda p, f=q.fn: f(p[..., [1, 0, 2]]), q.lo[[1, 0, 2]], q.hi[[1, 0, 2]], k=.05, op='sub'))
    # battlements with a gap on each side so the roof can be reached
    for s in (-1, 1):
        for o in (-3.1, -1.9, 1.9, 3.1):
            if (s, o) in ((1, 1.9), (-1, -3.1)): continue
            P += [box((o, s * (B - .15), H + .45), (.42, .25, .6), r=.05, k=.03), box((s * (B - .15), o, H + .45), (.25, .42, .6), r=.05, k=.03)]
    return [sculpt('tower', P, .125, 14000, erode=.06, floor=-.6)]


@piece
def tower_ruin():
    P = PIECES_RAW_TOWER()
    return [sculpt('tower_ruin', P, .125, 9000, erode=.08, seed=8, floor=-.6)]


def PIECES_RAW_TOWER():
    B = 4.5
    P = [box((0, 0, 6), (B, B, 7), k=.02), box((0, 0, .6), (B + .3, B + .3, .7), r=.1, k=.05), box((0, 0, 7.4), (B + .22, B + .22, .2), r=.08, k=.05)]
    for sx in (-1, 1):
        for sy in (-1, 1): P.append(box((sx * B, sy * B, 6), (.6, .6, 7), r=.08, k=.05))
    P.append(arch(0, 1.6, 2.0, 2.8, 1.6, -B - .5, -B + .5, k=.05, op='sub'))
    P.append(cut_above(-6, 6, -6, 6, 9.0, 12.4, 12, course=.6, freq=.3))
    P.append(box((0, 0, 14), (B - .9, B - .9, 4), r=.1, k=.05, op='sub'))
    P.append(box((0, 0, 4.5), (B - .5, B - .5, 5.2), k=.05))
    return P


@piece
def ledge():
    P = [box((0, 0, -.28), (1.6, 1.35, .28), r=.07, k=.03)]
    for x in (-1, 1): P += chain([(x, 1.2, -1.5), (x, .9, -.9), (x, -.4, -.45)], [.22, .24, .18], k=.08)
    return [sculpt('ledge', P, .05, 1400, erode=.05, freq=1.4)]


@piece
def bell():
    def prof(p):
        r = np.hypot(p[..., 0], p[..., 1]); z = p[..., 2]
        R = .42 + .10 * np.clip(-z / 1.3, 0, 1) + .34 * np.clip((-z - .75) / .55, 0, 1) ** 2
        return np.maximum(np.maximum(np.abs(r - R) - .06, z), -z - 1.3) * .8
    o1 = sculpt('bell', [Prim(prof, (-1, -1, -1.35), (1, 1, .05), k=.02), ellipsoid((0, 0, 0), (.44, .44, .22), k=.05), ellipsoid((0, 0, -1.2), (.13, .13, .16), k=.02), cone((0, 0, -.1), (0, 0, -1.1), .03, .03, k=.02)], .035, 2200, mat='bronze', erode=0, col=False)
    o2 = sculpt('bell_frame', [box((s * 1.5, 0, -.6), (.20, .24, 1.9), r=.04, k=.02) for s in (-1, 1)] + [box((0, 0, 1.0), (2.0, .22, .20), r=.04, k=.02), box((0, 0, .5), (.10, .10, .55), k=.02)] +
                [cone((s * 1.5, 0, .2), (s * .8, 0, .95), .11, .11, k=.02) for s in (-1, 1)], .045, 1200, mat='wood', erode=.02)
    return [o1, o2]


@piece
def stairs():
    n, rise, run = 10, .3, .62
    P = [box((0, -(i + .5) * run, (n - i) * rise / 2 - .5), (5.6, run / 2 + .03, (n - i) * rise / 2 + .5), r=.04, k=.01) for i in range(n)]
    P += [box((s * 6.1, -n * run / 2 + .2, 1.3), (.5, n * run / 2 + .4, 2.3), r=.08, k=.03) for s in (-1, 1)] + [box((s * 6.1, -n * run - .1, 1.7), (.75, .75, 2.4), r=.1, k=.03) for s in (-1, 1)]
    return [sculpt('stairs', P, .07, 7000, erode=.035, col=False, floor=-.8)]


@piece
def platform(): return [sculpt('platform', [box((0, 0, -.45), (2.2, 2.2, .45), r=.1, k=.02), cone((0, 0, -1.75), (.2, .1, -3.1), 1.35, .4, k=.25)], .075, 1800, erode=.14, freq=.8)]


@piece
def pedestal(): return [sculpt('pedestal', [box((0, 0, .55), (1.25, 1.45, .75), k=.02), box((0, 0, .05), (1.5, 1.7, .28), r=.06, k=.03), box((0, 0, 1.3), (1.48, 1.68, .16), r=.06, k=.04)], .055, 1600, erode=.04, freq=1.3, floor=-.4)]


# ------------------------------------------------------------------ graveyard
@piece
def grave_a(): return [sculpt('grave_a', [arch(0, -.3, .95, 1.15, .42, -.11, .11, k=.01), box((0, 0, -.02), (.68, .26, .14), r=.04, k=.02), arch(0, .35, .66, .52, .28, -.2, -.085, k=.02, op='sub')], .026, 900, mat='rock', erode=.022, freq=2.2)]


@piece
def grave_b():
    P = [box((0, 0, .75), (.11, .10, .95), r=.02, k=.01), box((0, 0, 1.18), (.46, .095, .11), r=.02, k=.01), box((0, 0, .02), (.38, .30, .20), r=.04, k=.02)]
    a = np.linspace(0, 2 * np.pi, 13)
    P += chain([(.29 * math.cos(t), 0, 1.18 + .29 * math.sin(t)) for t in a], [.055] * 13, k=.01)
    return [sculpt('grave_b', P, .026, 1100, mat='rock', erode=.02, freq=2.2, seed=3)]


@piece
def grave_c(): return [sculpt('grave_c', [box((0, 0, .45), (.52, .12, .75), r=.03, k=.01), box((0, 0, 0), (.70, .28, .14), r=.04, k=.02), Prim(lambda p: .78 + .5 * p[..., 0] + .12 * S.noise3(p, 4, 2) - p[..., 2], (-1, -1, .2), (1, 1, 2), k=.02, op='sub')], .026, 800, mat='rock', erode=.028, freq=2.2, seed=6)]


@piece
def obelisk():
    def fn(p):
        w = .42 - .055 * p[..., 2]
        return np.maximum(np.maximum(np.abs(p[..., 0]), np.abs(p[..., 1])) - np.minimum(w, (4.0 - p[..., 2]) * .55), -p[..., 2]) * .9
    return [sculpt('obelisk', [Prim(fn, (-.5, -.5, 0), (.5, .5, 4.1), k=.02), box((0, 0, .2), (.8, .8, .35), r=.05, k=.03), box((0, 0, .65), (.6, .6, .2), r=.05, k=.03)], .042, 1300, mat='rock', erode=.03, freq=1.6)]


@piece
def sarcophagus(): return [sculpt('sarcophagus', [box((0, 0, .5), (.80, 1.45, .55), r=.04, k=.02), box((0, 0, .02), (.98, 1.62, .16), r=.05, k=.03), box((.06, .05, 1.12), (.95, 1.58, .13), r=.05, k=.01, rot=(0, 0, 4)), ellipsoid((.06, 0, 1.2), (.42, 1.2, .16), k=.08)], .045, 2000, mat='rock', erode=.035, freq=1.6)]


@piece
def mausoleum():
    P = [box((0, 0, 1.8), (2.4, 2.8, 2.3), k=.02), box((0, 0, .1), (3.0, 3.4, .30), r=.08, k=.03), box((0, 0, 4.15), (2.85, 3.25, .22), r=.07, k=.04), box((0, 0, 4.5), (2.2, 2.6, .24), r=.07, k=.04)]
    P.append(arch(0, .3, 1.7, 1.7, .9, -4, -1.2, k=.04, op='sub'))
    for x in (-2.1, -1.25, 1.25, 2.1): P += [cylinder((x, -2.95, 2.1), .19, 1.9, k=.03), box((x, -2.95, .5), (.28, .28, .14), r=.04, k=.03), box((x, -2.95, 3.85), (.28, .28, .14), r=.04, k=.03)]
    return [sculpt('mausoleum', P, .07, 6000, erode=.045, freq=1.1, floor=-.5)]


@piece
def crypt():
    P = [box((0, 0, 2.3), (3.6, .8, 2.9), k=.02), box((0, .0, 5.2), (3.9, 1.05, .25), r=.07, k=.04), arch(0, -.4, 3.5, 2.8, 1.75, -1.1, 0, k=.03), arch(0, -.6, 2.7, 3.0, 1.5, -3, 3, k=.04, op='sub')]
    P += [box((s * 3.4, -1.0, 1.6), (.45, 2.0, 2.2), r=.08, k=.04) for s in (-1, 1)] + [box((s * 1.95, 3.2, 1.8), (.5, 3.0, 2.4), k=.03) for s in (-1, 1)]
    P += [box((0, 6.2, 1.8), (2.4, .5, 2.4), k=.03), box((0, 3.2, 4.4), (2.4, 3.2, .4), k=.03)]
    return [sculpt('crypt', P, .075, 6500, erode=.05, freq=1.1, floor=-.6)]


@piece
def slab():
    P = [box((0, 0, 1.75), (1.42, .16, 2.15), r=.03, k=.01)]
    P.append(Prim(lambda p: (S.worley3(p * V(1, .2, 1), 1.1, 4)[0] - .05) * .5 + np.maximum(.07 - np.abs(p[..., 1]), 0), (-1.5, -.3, -.5), (1.5, .3, 4), k=.02, op='sub'))
    return [sculpt('slab', P, .04, 2600, mat='rock', erode=.02, freq=2, col=False)]


@piece
def debris():
    out = []
    for i in range(5):
        r = np.random.default_rng(i)
        out.append(sculpt(f'chunk{i}', [box((0, 0, 0), r.uniform(.14, .30, 3), r=.03, k=.01, rot=r.uniform(-20, 20, 3)), box(r.uniform(-.15, .15, 3), r.uniform(.10, .2, 3), r=.03, k=.02, rot=r.uniform(-40, 40, 3))], .035, 160, mat='rock', erode=.03, freq=3, seed=i, col=False))
    return out


@piece
def urn():
    def prof(p):
        r = np.hypot(p[..., 0], p[..., 1]); z = p[..., 2]
        R = np.interp(z, [0, .08, .16, .30, .62, .86, .98, 1.08, 1.12], [.26, .26, .13, .22, .40, .34, .20, .28, .28]).astype(np.float32)
        return np.maximum(np.maximum(r - R, z - 1.12), -z) * .7
    return [sculpt('urn', [Prim(prof, (-.42, -.42, 0), (.42, .42, 1.14), k=.01), cylinder((0, 0, 1.1), .19, .14, k=.02, op='sub')], .025, 1500, mat='rock', erode=.01, freq=3, col=False)]


@piece
def altar():
    P = [cylinder((0, 0, z / 2 - .3), r, z / 2 + .3, r=.06, sides=16, k=.02) for r, z in ((5.4, .32), (4.3, .64), (3.2, .96))]
    P += [cylinder((0, 0, 1.4), .85, .55, r=.06, sides=8, k=.05), cylinder((0, 0, 2.02), 1.25, .20, r=.07, sides=8, k=.05), cylinder((0, 0, 1.1), 1.2, .2, r=.07, sides=8, k=.05), ellipsoid((0, 0, 2.35), (.95, .95, .34), k=.04, op='sub')]
    return [sculpt('altar', P, .065, 6500, erode=.03, freq=1.2, floor=-.5)]


@piece
def monolith():
    def fn(p):
        w = .55 - .05 * p[..., 2]
        return np.maximum(np.maximum(np.maximum(np.abs(p[..., 0]) - w, np.abs(p[..., 1]) - w * .55), p[..., 2] - 2.9 - .25 * p[..., 0]), -.4 - p[..., 2]) * .95
    a = sculpt('monolith', [Prim(fn, (-.6, -.4, -.4), (.6, .4, 3.1), k=.02)], .042, 1200, mat='rock', erode=.05, freq=1.5)
    return [a, glyph('monolith_glyph', .24, .05, y=-.235, z=1.75)]


@piece
def portal():
    P = [arch(0, -.4, 5.2, 3.2, 3.0, -.55, .55, k=.02), arch(0, -.4, 4.5, 3.2, 2.6, -.75, .75, k=.05), arch(0, 0, 3.6, 2.8, 2.1, -3, 3, k=.05, op='sub')]
    for s in (-1, 1):
        P += [box((s * 2.55, 0, 1.8), (.45, .80, 2.3), r=.07, k=.04), box((s * 2.55, 0, .1), (.62, 1.0, .5), r=.08, k=.04), box((s * 2.55, 0, 4.1), (.58, .92, .16), r=.06, k=.04), cone((s * 2.55, 0, 4.2), (s * 2.55, 0, 5.9), .46, .04, k=.05)]
    P += [box((0, 0, -.12), (3.6, 1.7, .22), r=.05, k=.03), cone((0, 0, 5.5), (0, 0, 7.0), .30, .04, k=.10)]
    fr = sculpt('portal', P, .062, 7000, erode=.035, freq=1.3, floor=-.5)
    w, sp, ri = 1.85, 2.85, 2.15
    R = (w * w + ri * ri) / (2 * w); c = R - w
    t = np.linspace(0, math.acos(c / R), 14)
    right = [(R * math.cos(q) - c, sp + R * math.sin(q)) for q in t]
    ring = [(-w, 0), (w, 0)] + right + [(-x, z) for x, z in right[::-1][1:]]
    ob = bl.make_object('portal_surface', [(x, 0, z) for x, z in ring], [list(range(len(ring)))], 'portal', smooth=False)
    uv = ob.data.uv_layers.new(name='UVMap')
    for l in ob.data.loops:
        x, z = ring[l.vertex_index]; uv.data[l.index].uv = ((x + 2.5) / 5, z / 5)
    g = glyph('portal_glyph', .26, .06, y=-.80, z=5.30)
    return [fr, ob, g]


@piece
def rune():
    g = glyph('rune_glyph', .22, .12)
    t = bl.from_vdb('rune_tablet', S.mesh([cylinder((0, 0, 0), .40, .075, r=.03, sides=6, axis=1, k=.01)], .02, displace=lambda p: .012 * S.noise3(p, 9, 2)), 'rune_stone')
    bl.decimate_to(t, 900); bl.autosmooth(t, .6)
    return [t, g]


@piece
def fence():
    n = 9; L = 4.0
    ps = [([(-L / 2, 0, z), (L / 2, 0, z)], [.028, .028]) for z in (.32, 1.42)]
    for i in range(n):
        x = -L / 2 + L * (i + .5) / n; b = .06 * math.sin(i * 7.3); h = 1.72 + .05 * math.sin(i * 3.1)
        ps.append(([(x, 0, 0), (x + b * .4, b, .9), (x + b, 0, h)], [.018] * 3)); ps.append(([(x + b, 0, h - .02), (x + b, 0, h + .06), (x + b, 0, h + .24)], [.012, .042, .002]))
    ps.append(([(-L / 2, 0, -.2), (-L / 2, 0, 1.95)], [.05, .05])); ps.append(([(-L / 2, 0, 1.93), (-L / 2, 0, 2.02), (-L / 2, 0, 2.2)], [.03, .085, .003]))
    ob = tubes('fence', ps, 'iron', 6, col=False)
    return [ob]


@piece
def lantern():
    post = [([(0, 0, -.2), (0, 0, 2.6), (0, 0, 3.0)], [.07, .05, .045])]
    a = np.linspace(0, math.pi, 9)
    post.append(([(0, -.33 + .33 * math.cos(t), 3.0 + .33 * math.sin(t)) for t in a], [.035] * 9))
    post.append(([(0, -.66, 3.0), (0, -.66, 2.86)], [.015] * 2)); post.append(([(0, 0, 0), (0, 0, .25), (0, 0, .45)], [.17, .13, .06]))
    for z, r0, r1 in ((2.82, .20, .04), (2.36, .16, .19)): post.append(([(0, -.66, z - .06), (0, -.66, z + .04)], [r0, r1]))
    for i in range(6): post.append(([(.15 * math.cos(i * 1.047), -.66 + .15 * math.sin(i * 1.047), z) for z in (2.36, 2.80)], [.013] * 2))
    p = tubes('lantern', post, 'iron', 8, col=False)
    f = bl.from_vdb('lantern_flame', S.mesh([cone((0, -.66, 2.50), (0, -.66, 2.66), .075, .02, k=.03), cylinder((0, -.66, 2.43), .06, .05, k=.02)], .015), 'flame'); bl.decimate_to(f, 300)
    return [p, f]


def _tree(seed, h, lean):
    r = np.random.default_rng(seed); paths = []
    def grow(p, d, L, rad, depth):
        n = 7; pts, rs = [p], [rad]
        for i in range(n):
            d = d + r.normal(0, .20 + .05 * depth, 3) + V(0, 0, .05 if depth else .08); d = d / np.linalg.norm(d)
            pts.append(pts[-1] + d * L / n); rs.append(rad * (1 - .62 * (i + 1) / n))
        if depth >= 3: rs[-1] = .004
        paths.append((pts, rs))
        if depth < 3:
            for k in range([6, 4, 3][depth]):
                i = int(r.integers(3 if depth == 0 else 2, n + 1)); a = r.uniform(0, 6.28)
                s = V(math.cos(a), math.sin(a), r.uniform(-.1, .65)); nd = d * .35 + s; nd /= np.linalg.norm(nd)
                grow(pts[i], nd, L * r.uniform(.48, .72), rs[i] * .72, depth + 1)
    grow(np.array([0, 0, -.4]), np.array([lean, 0, 1.]), h, .42, 0)
    for k in range(6):
        a = k * 1.047 + r.uniform(-.3, .3)
        paths.append(([(.15 * math.cos(a), .15 * math.sin(a), .75), (.45 * math.cos(a), .45 * math.sin(a), .22), (1.15 * math.cos(a), 1.15 * math.sin(a), -.18)], [.26, .18, .04]))
    return paths


def _treeobj(name, seed, h, lean):
    ps = _tree(seed, h, lean)
    big, small = [q for q in ps if q[1][0] > .10], [q for q in ps if q[1][0] <= .10]
    o = [tubes(name, big, 'bark', 9, col=False), tubes(name + '_twigs', small, 'bark', 4, col=False)]
    return [bl.join(o, name)]


@piece
def tree_a(): return _treeobj('tree_a', 4, 6.2, .15)
@piece
def tree_b(): return _treeobj('tree_b', 11, 7.4, -.25)
@piece
def tree_c(): return _treeobj('tree_c', 23, 4.8, .4)


# ------------------------------------------------------------------ rock
def _rock(name, seed, r, voxel, tris):
    g = np.random.default_rng(seed)
    P = [box(g.uniform(-.35, .35, 3) * r, g.uniform(.45, .8, 3) * r, r=.08 * r, rot=g.uniform(-35, 35, 3), k=.1 * r) for _ in range(4)]
    return sculpt(name, P, voxel, tris, mat='rock', erode=.16 * r, freq=1.3 / r, seed=seed)


@piece
def rock_a(): return [_rock('rock_a', 2, 1.2, .08, 1000)]
@piece
def rock_b(): return [_rock('rock_b', 5, 2.6, .17, 1500)]


@piece
def stack():
    def fn(p):
        z = p[..., 2]; r = np.hypot(p[..., 0], p[..., 1])
        R = 3.6 + .045 * -z + .9 * S.noise3(p, .22, 3) + .45 * S.noise3(p * V(1, 1, .4), .8, 7)
        return np.maximum(np.maximum(r - R, z), -34 - z) * .75
    return [sculpt('stack', [Prim(fn, (-7, -7, -34), (7, 7, 0), k=.05)], .33, 6000, mat='rock', erode=.12, freq=.7)]


@piece
def isle():
    def fn(p):
        z = p[..., 2]; r = np.hypot(p[..., 0], p[..., 1])
        R = 11 - .16 * -z + 1.8 * S.noise3(p, .12, 5) + .8 * S.noise3(p * V(1, 1, .5), .4, 9)
        return np.maximum(np.maximum(r - R, z), -36 - z) * .7
    return [sculpt('isle', [Prim(fn, (-15, -15, -36), (15, 15, 0), k=.05)], .55, 7000, mat='rock', erode=.16, freq=.5)]


if __name__ == '__main__':
    names = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else list(PIECES)
    for n in names:
        t = time.time(); bl.reset()
        obs = PIECES[n]()
        bl.export(f'{bl.MODELS}/{n}.glb', obs)
        print(f'PIECE {n}: {sum(len(o.data.polygons) for o in obs)} tris, {time.time() - t:.1f}s', flush=True)
