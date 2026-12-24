"""Builds ROKKO: sculpt -> game mesh -> painted textures -> rig -> animation clips.
Also exports the petrified elder gargoyles, which are ROKKO's rig in other poses.

blender -b --factory-startup -P rokko.py -- [--preview] [--render out_prefix]
"""
import os, sys, math, time
sys.path.insert(0, os.path.dirname(__file__))
from concurrent.futures import ThreadPoolExecutor
import bpy
import numpy as np
from mathutils import Matrix, Vector, Euler, Quaternion
import sdfkit as S
from sdfkit import V, cone, ellipsoid, chain, box, sym
import bl

ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PREVIEW = '--preview' in ARGV
SIZE = 1024 if PREVIEW else 2048
T0 = time.time()


def log(*a): print(f'[{time.time() - T0:5.1f}s]', *a, flush=True)


# =============================================================== skeleton
# name: (parent, head, tail).  Blender space: Z up, ROKKO faces -Y, .L is +X.
BONES = {
    'root': (None, (0, 0, 0), (0, 0, .2)),
    'hips': ('root', (0, .30, .43), (0, .18, .49)),
    'spine': ('hips', (0, .18, .49), (0, .02, .55)),
    'chest': ('spine', (0, .02, .55), (0, -.17, .63)),
    'neck': ('chest', (0, -.17, .63), (0, -.28, .70)),
    'head': ('neck', (0, -.28, .70), (0, -.33, 1.0)),
    'ear.L': ('head', (.21, -.30, .82), (.50, -.22, .98)),
    'upperarm.L': ('chest', (.25, -.08, .62), (.42, -.13, .40)),
    'forearm.L': ('upperarm.L', (.42, -.13, .40), (.38, -.27, .20)),
    'hand.L': ('forearm.L', (.38, -.27, .20), (.37, -.42, .08)),
    'thigh.L': ('hips', (.15, .30, .42), (.32, .19, .33)),
    'shin.L': ('thigh.L', (.32, .19, .33), (.29, .36, .11)),
    'foot.L': ('shin.L', (.29, .36, .11), (.31, .16, .04)),
    'wing1.L': ('chest', (.10, .06, .72), (.27, .19, 1.04)),
    'wing2.L': ('wing1.L', (.27, .19, 1.04), (.40, .20, 1.36)),
    'wfa.L': ('wing2.L', (.40, .20, 1.36), (1.04, .30, .80)),
    'wfb.L': ('wing2.L', (.40, .20, 1.36), (.82, .30, .72)),
    'wfc.L': ('wing2.L', (.40, .20, 1.36), (.55, .27, .70)),
}
for n in [k for k in BONES if k.endswith('.L')]:
    p, h, t = BONES[n]
    BONES[n[:-2] + '.R'] = (p[:-2] + '.R' if p.endswith('.L') else p, (-h[0], *h[1:]), (-t[0], *t[1:]))

EYE_C, EYE_R = V(.109, -.424, .796), .099       # big eyeballs set deep; the lids give the eye its shape
GAZE = V(-.10, -1, -.05) / np.linalg.norm(V(-.10, -1, -.05))
HEAD_C, HEAD_S = V(0, -.27, .72), 1.32      # the head is sculpted at 1:1, then enlarged about the neck


def hs(p):
    return HEAD_C + (np.asarray(p, np.float32) - HEAD_C) * HEAD_S


for _b in ('ear.L', 'ear.R'):
    BONES[_b] = (BONES[_b][0], tuple(map(float, hs(BONES[_b][1]))), tuple(map(float, hs(BONES[_b][2]))))


# =============================================================== sculpt
HORN, HEAD_SOLID = [], []
HORN_RINGS = 6.0


def sculpt():
    P = []
    a = P.append
    # torso
    a(ellipsoid((0, .235, .465), (.20, .165, .165), k=.05, bone='hips'))
    a(ellipsoid((0, .12, .50), (.205, .20, .185), k=.08, bone='spine'))
    a(ellipsoid((0, -.06, .57), (.245, .20, .20), k=.08, bone='chest'))
    P.extend(sym(ellipsoid((.10, -.17, .57), (.12, .08, .10), k=.05, bone='chest')))
    for i, y in enumerate((-.02, .09, .20, .31)):   # stony spine ridge, seen from the chase camera
        z = (.79, .725, .67, .60)[i]
        a(ellipsoid((0, y, z - .02), (.040, .055, .045), rot=(-25, 0, 0), k=.025, bone=('chest', 'spine', 'spine', 'hips')[i]))
    a(cone((0, -.14, .62), (0, -.28, .70), .15, .15, k=.06, bone='neck'))
    neck_end = len(P)
    # head: wide cranium, round cheeks, smooth muzzle running into a full chin
    a(ellipsoid((0, -.33, .815), (.245, .205, .190), k=.05, bone='head'))
    P.extend(sym(ellipsoid((.130, -.405, .705), (.118, .118, .098), k=.06, bone='head')))
    a(ellipsoid((0, -.455, .690), (.145, .118, .080), k=.05, bone='head'))
    a(ellipsoid((0, -.425, .632), (.150, .132, .088), k=.04, bone='head'))
    HEAD_SOLID[:] = P[neck_end:]
    # small upturned nose with flared nostrils
    a(cone((0, -.520, .800), (0, -.572, .758), .030, .030, k=.035, bone='head'))
    a(ellipsoid((0, -.596, .753), (.027, .030, .023), k=.018, bone='head'))
    P.extend(sym(ellipsoid((.030, -.572, .744), (.021, .024, .017), k=.012, bone='head')))
    P.extend(sym(ellipsoid((.036, -.590, .735), (.0085, .012, .0042), rot=(0, 28, 20), k=.004, op='sub', mat='nostril')))
    # almond eye openings
    P.extend(sym(S.Prim(almond, (.02, -.70, .70), (.22, -.41, .88), k=.006, op='sub', mat='socket')))
    # heavy brows: thick rolls that slope down to the nose and curl around the outer corner
    on = lambda x, z, lift: (x, front_y(x, z) - lift, z)
    P.extend(sym(chain([on(.036, .806, .012), on(.066, .826, .020), on(.105, .853, .023), on(.146, .880, .019), on(.184, .897, .012), on(.211, .882, .006), on(.220, .848, -.002)],
                       [.022, .032, .036, .034, .030, .024, .012], k=.009, bone='head')))
    # soft lower lids and the cheek crease at the corners of the smile
    P.extend(sym(chain([on(.050, .752, -.006), on(.085, .735, -.003), on(.130, .734, -.003), on(.180, .765, -.006)], [.008, .013, .014, .008], k=.018, bone='head')))
    P.extend(sym(chain([on(.166, .742, -.012), on(.172, .712, -.010), on(.160, .680, -.014)], [.014, .021, .014], k=.022, bone='head')))
    # the grin
    a(S.Prim(grin, (-.17, -.70, .56), (.17, -.395, .74), k=.008, op='sub', mat='mouth'))
    gx = np.linspace(-.105, .105, 9)
    P.extend(chain([(x, front_y(abs(x), max(lip_lo(x), .60)) + .026, lip_lo(x) + .006) for x in gx], [.0125] * 9, k=.004, bone='head', mat='gum'))
    a(ellipsoid((0, -.458, .607), (.092, .074, .028), rot=(-14, 0, 0), k=.004, bone='head', mat='tongue'))
    # ears
    P.extend(sym(cone((.205, -.300, .800), (.485, -.235, .985), .112, .010, flat=((.28, 1, .05), .36), k=.03, bone='ear.L')))
    P.extend(sym(cone((.268, -.352, .812), (.432, -.285, .938), .078, .010, flat=((.28, 1, .05), .60), k=.012, op='sub', mat='innerear')))
    # horns with growth rings
    pts = np.array([(.115, -.27, .95), (.185, -.25, 1.045), (.245, -.235, 1.15), (.255, -.24, 1.255), (.205, -.26, 1.335), (.145, -.28, 1.35)], np.float32)
    rad = np.array([.076, .068, .056, .042, .026, .010])
    u = np.linspace(0, 5, 43)
    pts = pts[0] + (pts - pts[0]) * V(1.0, 1, .72); rad = rad * 1.06
    C = np.stack([np.interp(u, range(6), pts[:, i]) for i in range(3)], 1)
    C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
    seg = (u * HORN_RINGS / 5) % 1.0           # each ring flares, then steps in under the next
    R = np.interp(u, range(6), rad) * (1.09 - .15 * seg ** 1.5)
    HORN[:] = [hs(C), u * HORN_RINGS / 5]
    P.extend(sym(chain(C, R, k=.006, bone='head', mat='horn')))
    P = [scaled(q) if i >= neck_end else q for i, q in enumerate(P)]
    # arms: heavy shoulders, thick forearms, oversized fists
    P.extend(sym([
        ellipsoid((.27, -.07, .61), (.145, .145, .145), k=.05, bone='upperarm.L'),
        cone((.27, -.08, .60), (.415, -.14, .41), .136, .114, k=.05, bone='upperarm.L'),
        cone((.415, -.150, .40), (.392, -.27, .23), .114, .136, k=.04, bone='forearm.L'),
        ]))
    fist = len(P)
    P.extend(sym(box((.375, -.345, .135), (.126, .092, .112), r=.070, k=.03, bone='hand.L')))
    for i, x in enumerate((.276, .344, .412, .478)):
        P.extend(sym(chain([(x, -.415, .215), (x, -.487, .150), (x, -.478, .062), (x, -.42, .045)],
                           [.0320, .0365, .034, .030], k=.002, bone='hand.L')))
    P.extend(sym(chain([(.262, -.30, .16), (.245, -.385, .110), (.262, -.44, .062)], [.045, .042, .034], k=.008, bone='hand.L')))
    for i in range(fist, len(P)):               # oversized, scaled about the ground under each wrist
        P[i] = scaled(P[i], V(.352 if P[i].bone == 'hand.L' else -.352, -.30, .008), 1.24)
    # hind legs
    P.extend(sym([
        ellipsoid((.19, .28, .40), (.150, .160, .160), rot=(0, 0, -25), k=.05, bone='thigh.L'),
        cone((.18, .28, .41), (.315, .205, .33), .145, .102, k=.05, bone='thigh.L'),
        cone((.315, .205, .33), (.29, .35, .12), .095, .075, k=.04, bone='shin.L'),
        ellipsoid((.30, .27, .075), (.092, .150, .072), k=.04, bone='foot.L')]))
    for i, (x, y) in enumerate(((.232, .135), (.298, .108), (.362, .135))):
        P.extend(sym(chain([(x, y + .08, .062), (x, y, .046)], [.044, .045], k=.010, bone='foot.L')))
    return P


def scaled(pr, c=HEAD_C, s=HEAD_S):
    fn, sc = pr.fn, lambda q: c + (np.asarray(q, np.float32) - c) * s
    return S.Prim(lambda p: fn((p - c) / s + c) * s, sc(pr.lo), sc(pr.hi), pr.k * s, pr.op, pr.bone, pr.mat)


def front_y(x, z):
    """Y of the front of the plain head (before carving) at x, z in unscaled head space."""
    y = np.linspace(-.72, -.25, 471, dtype=np.float32)
    P = np.stack([np.full_like(y, x), y, np.full_like(y, z)], -1)
    inside = np.nonzero(S.eval_points(HEAD_SOLID, P) < 0)[0]
    return float(y[inside[0]]) if len(inside) else -.40


def almond(p):
    """Left eye opening: a rounded lower lid cut off by a straight, scowling upper lid."""
    x, z = p[..., 0] - .110, p[..., 2] - .796
    c, s_ = math.cos(math.radians(14)), math.sin(math.radians(14))
    u, v = x * c + z * s_, -x * s_ + z * c
    k0 = np.hypot(u / .070, v / .056)
    low = (k0 - 1) * .056
    n = math.hypot(.140, .074)
    top = ((p[..., 2] - .783) * .140 - (p[..., 0] - .045) * .074) / n
    h = np.clip(.5 + .5 * (top - low) / .012, 0, 1)
    d = low * (1 - h) + top * h + .012 * h * (1 - h)
    return np.maximum(d, p[..., 1] + .425)


# Smile: both lips sag in the middle and meet high up under the eyes.
lip_up = lambda x: .662 + .050 * (np.abs(x) / .150) ** 2.0
lip_lo = lambda x: .590 + .122 * (np.abs(x) / .150) ** 2.3


def grin(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    slope = 1 / np.sqrt(1 + (1.87 * np.minimum(np.abs(x) / .15, 1.0) ** 1.3) ** 2)
    d = np.maximum((lip_lo(x) - z) * slope, z - lip_up(x))
    d = np.maximum(d, np.abs(x) - .152)
    return np.maximum(d, y + .415)


# =============================================================== wings, eyes, teeth
def bez(a, m, b, t):
    a, m, b = (np.asarray(v, float) for v in (a, m, b))
    t = np.asarray(t)[..., None]
    return a * (1 - t) ** 2 + 2 * m * t * (1 - t) + b * t * t


def tube(pts, radii, n=8):
    pts = np.asarray(pts, float)
    vs, fs = [], []
    ref = np.array([0, 1, 0.])
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        u = np.cross(d, ref); u /= np.linalg.norm(u); v = np.cross(d, u)
        for j in range(n):
            a = 2 * math.pi * j / n
            vs.append(p + radii[i] * (math.cos(a) * u + math.sin(a) * v))
    for i in range(len(pts) - 1):
        for j in range(n):
            q = [i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j]
            fs.append(q)
    fs += [list(range(n))[::-1], [(len(pts) - 1) * n + j for j in range(n)]]
    return vs, fs


WROOT, WELB, WWRIST = (.10, .06, .72), (.27, .19, 1.04), (.40, .20, 1.36)
FING = {'wfa.L': ((.90, .20, 1.34), (1.04, .30, .80)), 'wfb.L': ((.70, .24, 1.14), (.82, .30, .72)), 'wfc.L': ((.50, .24, 1.05), (.55, .27, .70))}


def wing_parts():
    """Returns [(verts, faces, part, weights)] for the left wing."""
    out = []
    t = np.linspace(0, 1, 7)
    seg = lambda a, b: np.asarray(a) * (1 - t[:, None]) + np.asarray(b) * t[:, None]
    for bone, a, b, r in (('wing1.L', WROOT, WELB, (.054, .046)), ('wing2.L', WELB, WWRIST, (.046, .042))):
        v, f = tube(seg(a, b), np.linspace(*r, 7), 10)
        out.append((v, f, 'wbone', [{bone: 1}] * len(v)))
    v, f = tube(np.array([(.40, .20, 1.33), (.398, .192, 1.385), (.375, .178, 1.425), (.340, .165, 1.430), (.310, .155, 1.405)]), [.040, .043, .036, .022, .004], 10)
    out.append((v, f, 'wbone', [{'wing2.L': 1}] * len(v)))
    tt = np.linspace(0, 1, 14)
    for bone, (m, tip) in FING.items():
        v, f = tube(bez(WWRIST, m, tip, tt), .034 * (1 - tt) ** .8 + .005, 8)
        out.append((v, f, 'wbone', [{bone: 1}] * len(v)))

    def arm(tq):
        d = np.where(tq < .5, 0, 1)[..., None]
        return np.where(d == 0, np.asarray(WWRIST) + (np.asarray(WELB) - WWRIST) * (tq[..., None] * 2),
                        np.asarray(WELB) + (np.asarray(WROOT) - WELB) * (tq[..., None] * 2 - 1))
    curves = [('wfa.L', lambda q: bez(WWRIST, *FING['wfa.L'], q)), ('wfb.L', lambda q: bez(WWRIST, *FING['wfb.L'], q)),
              ('wfc.L', lambda q: bez(WWRIST, *FING['wfc.L'], q)), ('arm', arm)]
    ns, nt = 9, 15
    for i in range(3):
        (ba, fa), (bb, fb) = curves[i], curves[i + 1]
        s, q = np.meshgrid(np.linspace(0, 1, ns), np.linspace(0.0, 1, nt), indexing='ij')
        q2 = q * (1 - .20 * np.sin(np.pi * s))
        p = fa(q2) * (1 - s[..., None]) + fb(q2) * s[..., None]
        p[..., 1] += .045 * np.sin(np.pi * s) * np.sin(np.pi * q2 * .8)
        vs, fs, ws = [], [], []
        for side in (-1, 1):
            base = len(vs)
            for a in range(ns):
                for b in range(nt):
                    vs.append(p[a, b] + (0, side * .0055, 0))
                    w = {ba: 1 - s[a, b]}
                    if bb == 'arm':
                        w2 = np.clip((q2[a, b] - .35) / .3, 0, 1)
                        w['wing2.L'] = s[a, b] * (1 - w2); w['wing1.L'] = s[a, b] * w2
                    else:
                        w[bb] = s[a, b]
                    ws.append(w)
            for a in range(ns - 1):
                for b in range(nt - 1):
                    f = [base + a * nt + b, base + (a + 1) * nt + b, base + (a + 1) * nt + b + 1, base + a * nt + b + 1]
                    fs.append(f if side < 0 else f[::-1])
        for a in range(ns - 1):       # close the trailing edge
            f0, f1 = a * nt + nt - 1, (a + 1) * nt + nt - 1
            fs.append([f0, f1, f1 + ns * nt, f0 + ns * nt])
        out.append((vs, fs, 'membrane', ws))
    return out


def eye_cap(c, r, nu=32, rings=14, sweep=1.65):
    """Front of an eyeball as a disc centred on the gaze, so the iris unwraps cleanly."""
    g = GAZE; e1 = np.cross(g, (0, 0, 1.)); e1 /= np.linalg.norm(e1); e2 = np.cross(e1, g)
    vs, fs = [np.asarray(c) + g * r], []
    for i in range(1, rings + 1):
        a = sweep * i / rings
        for j in range(nu):
            b = 2 * math.pi * j / nu
            vs.append(np.asarray(c) + r * (math.cos(a) * g + math.sin(a) * (math.cos(b) * e1 + math.sin(b) * e2)))
    for j in range(nu):
        k = (j + 1) % nu
        fs.append([0, 1 + k, 1 + j])
        for i in range(rings - 1):
            fs.append([1 + i * nu + j, 1 + i * nu + k, 1 + (i + 1) * nu + k, 1 + (i + 1) * nu + j])
    n = np.cross(vs[fs[0][1]] - vs[0], vs[fs[0][2]] - vs[0])
    return vs, fs if n @ g > 0 else [f[::-1] for f in fs]


def tooth(x, z, length, width, inset):
    """Stubby rounded fang; positive length points down from the upper lip."""
    y = front_y(x, z) + inset
    t = np.array([0, .30, .62, .86, 1.0])
    root = math.copysign(.007, length)
    pts = [(x * (1 - .05 * q), y - .004 * math.sin(q * 3), z + root - (length + root) * q) for q in t]
    v, f = tube(pts, width * np.array([1.0, .95, .68, .36, .08]), 12)
    return [(q[0], y + (q[1] - y) * .72, q[2]) for q in v], f


def head_parts():
    out = []
    v, f = eye_cap(EYE_C, EYE_R)
    out.append((v, f, 'eye', [{'head': 1}] * len(v)))
    # upper: a fang and a small neighbour each side; lower: the same, shorter and closer in
    for x, L, w in ((.072, .031, .0155), (.103, .017, .0115)):
        v, f = tooth(x, float(lip_up(x)), L, w, .020)
        out.append((v, f, 'tooth', [{'head': 1}] * len(v)))
    for x, L, w in ((.060, .032, .0170), (.092, .022, .0130)):
        v, f = tooth(x, float(lip_lo(x)), -L, w, .027)
        out.append((v, f, 'tooth', [{'head': 1}] * len(v)))
    return [([hs(q) for q in v], f, p, w) for v, f, p, w in out]


# =============================================================== mesh assembly
PARTS = ['body', 'wbone', 'horn', 'membrane', 'eye', 'tooth']


def flip_bone(n): return n[:-2] + '.R' if n.endswith('.L') else n


def add_part(verts, faces, part, weights, mirror=False):
    if mirror:
        verts = [(-v[0], v[1], v[2]) for v in verts]
        faces = [f[::-1] for f in faces]
        weights = [{flip_bone(b): w for b, w in d.items()} for d in weights]
    ob = bl.make_object(part, verts, faces, 'rokko')
    if part not in ('membrane', 'eye') and bl.signed_volume(ob.data) < 0:
        ob.data.flip_normals()
    finish_part(ob, part, weights)
    return ob


def finish_part(ob, part, weights):
    at = ob.data.attributes.new('part', 'INT', 'FACE')
    at.data.foreach_set('value', np.full(len(ob.data.polygons), PARTS.index(part), np.int32))
    groups = {}
    for i, d in enumerate(weights):
        for b, w in d.items():
            if w > .001:
                if b not in groups:
                    groups[b] = ob.vertex_groups.new(name=b)
                groups[b].add([i], float(w), 'REPLACE')


def co_array(me):
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v)
    return v.reshape(-1, 3)


def skin_weights(prims, P):
    bones = sorted({p.bone for p in prims if p.op == 'add'})
    W = np.zeros((len(P), len(bones)), np.float32)
    for pr in prims:
        if pr.op == 'add':
            W[:, bones.index(pr.bone)] = np.maximum(W[:, bones.index(pr.bone)], np.exp(-np.maximum(pr.fn(P), -.03) / .026))
    W /= W.sum(1, keepdims=True)
    W[W < .04] = 0
    top = np.sort(W, 1)[:, -4][:, None]
    W[W < top] = 0
    W /= W.sum(1, keepdims=True)
    return [{bones[j]: W[i, j] for j in np.nonzero(W[i])[0]} for i in range(len(P))]


def plates(p):
    return S.worley3(p + .03 * np.stack([S.noise3(p, 7, k) for k in (1, 2, 3)], -1), 5.6, 5)


def on_face(p):
    q = (p - hs((0, -.47, .74))) / V(.36, .22, .24)
    return 1 - sst(.75, 1.15, np.linalg.norm(q, axis=-1))


def inside_head(p):
    """True for the hidden walls of the mouth and eye sockets."""
    return S.eval_points([scaled(q) for q in HEAD_SOLID], p.astype(np.float32)) < -.012


def uv_overlaps(uv, eps=1e-4, cells=128):
    """Pairs of triangles that overlap in texture space (n, 3, 2)."""
    lo = np.clip((uv.min(1) * cells).astype(int), 0, cells - 1); hi = np.clip((uv.max(1) * cells).astype(int), 0, cells - 1)
    w = hi - lo + 1
    t = np.repeat(np.arange(len(uv)), w.prod(1))
    k = np.arange(len(t)) - np.repeat(np.cumsum(w.prod(1)) - w.prod(1), w.prod(1))
    cell = (lo[t, 0] + k % w[t, 0]) * cells + lo[t, 1] + k // w[t, 0]
    o = np.argsort(cell, kind='stable'); t, cell = t[o], cell[o]
    pairs = []
    for step_ in range(1, int(np.bincount(cell).max())):
        same = cell[step_:] == cell[:-step_]
        a, b = t[:-step_][same], t[step_:][same]
        apart = np.zeros(len(a), bool)
        for own in (a, b):
            for e in range(3):
                d = uv[own, (e + 1) % 3] - uv[own, e]
                nrm = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
                pa, pb = np.einsum('ijk,ik->ij', uv[a], nrm), np.einsum('ijk,ik->ij', uv[b], nrm)
                apart |= (pa.max(1) <= pb.min(1) + eps) | (pb.max(1) <= pa.min(1) + eps)
        pairs.append(np.stack([a, b], 1)[~apart])
    return np.unique(np.concatenate(pairs), axis=0) if pairs else np.empty((0, 2), int)


def unwrap(ob, P):
    """Unwrap in zones: inside of the head, outer skin, then anything that still folds over itself."""
    bpy.ops.object.mode_set(mode='OBJECT')
    me = ob.data
    n = len(me.polygons)
    tv = np.empty(n * 3, np.int32); me.polygons.foreach_get('vertices', tv)
    part = np.empty(n, np.int32); me.attributes['part'].data.foreach_get('value', part)
    todo = [inside_head(P[tv.reshape(-1, 3)].mean(1)) & (part == 0)]
    todo.append(~todo[0])
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    for attempt in range(8):
        for zone in todo:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='DESELECT')
            bpy.ops.object.mode_set(mode='OBJECT')
            me.polygons.foreach_set('select', zone)
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.002, area_weight=.2)
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True, margin=.002)
        bpy.ops.object.mode_set(mode='OBJECT')
        uv = np.empty(n * 6, np.float32); me.uv_layers.active.data.foreach_get('uv', uv)
        pairs = uv_overlaps(uv.reshape(n, 3, 2))
        log('unwrap', attempt, 'overlapping pairs', len(pairs))
        if not len(pairs):
            return
        move = np.zeros(n, bool)
        while len(pairs):          # lift out the triangle that clashes most, until nothing clashes
            t = np.bincount(pairs.ravel()).argmax()
            move[t] = True; pairs = pairs[(pairs != t).all(1)]
        todo = [move]
    raise RuntimeError('the unwrap still overlaps itself')


def build_mesh(prims):
    crack_disp = lambda p: .0030 * (1 - sst(0, .10, plates(p)[0])) * (1 - .8 * on_face(p)) - .0025 * S.noise3(p, 7, 3) * (1 - .7 * on_face(p))
    body = bl.from_vdb('body', S.mesh(prims, .010 if PREVIEW else .0068, displace=crack_disp))
    bl.apply_modifier(body, 'SMOOTH', factor=.4, iterations=1)
    grp = body.vertex_groups.new(name='reduce')
    co = co_array(body.data)
    for i, w in enumerate(np.where(inside_head(co), 1, 1 - .6 * on_face(co))):
        grp.add([i], float(w), 'REPLACE')
    n = sum(len(q.vertices) - 2 for q in body.data.polygons)
    bl.apply_modifier(body, 'DECIMATE', ratio=(16000 if PREVIEW else 32000) / n, vertex_group='reduce', vertex_group_factor=.6)
    body.vertex_groups.clear()
    log('face verts', int((on_face(co_array(body.data)) > .5).sum()), 'of', len(body.data.vertices))
    body.data.materials.append(bl.material('rokko'))
    finish_part(body, 'body', skin_weights(prims, co_array(body.data)))
    log('body', len(body.data.vertices))
    obs = [body]
    for part in wing_parts() + head_parts():
        obs += [add_part(*part), add_part(*part, mirror=True)]
    ob = bl.join(obs, 'Rokko')
    ob.data.shade_smooth()
    bl.activate(ob)
    keep = co_array(ob.data).copy(); big = keep.copy()
    ids = lambda k: np.unique([v for q in ob.data.polygons if ob.data.attributes['part'].data[q.index].value == PARTS.index(k) for v in q.vertices])
    big += (big - hs((0, -.30, .74))) * .55 * on_face(big)[:, None]
    for k_, gain in (('eye', 2.4), ('tooth', 1.5)):
        i = ids(k_)
        for sgn in (-1, 1):
            j = i[np.sign(keep[i, 0]) == sgn]; big[j] = keep[j].mean(0) + (keep[j] - keep[j].mean(0)) * gain
    ob.data.vertices.foreach_set('co', big.ravel()); ob.data.update()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.quads_convert_to_tris()
    unwrap(ob, keep)
    ob.data.vertices.foreach_set('co', keep.ravel()); ob.data.update()
    log('mesh', len(ob.data.vertices), 'verts', len(ob.data.polygons), 'tris')
    return ob


# =============================================================== painting
def srgb(*c): return np.array(c, np.float32) / 255


def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t): return a * (1 - t[..., None]) + b * t[..., None]


def threaded(fn, *arrs, chunk=120_000):
    n = len(arrs[0])
    with ThreadPoolExecutor(6) as ex:
        r = list(ex.map(lambda s: fn(*[a[s:s + chunk] for a in arrs]), range(0, n, chunk)))
    if isinstance(r[0], tuple):
        return tuple(np.concatenate([x[i] for x in r]) for i in range(len(r[0])))
    return np.concatenate(r)


SPIRAL = [(.92, .92), (-.92, .92), (-.92, -.92), (.92, -.92), (.92, .22), (-.18, .22), (-.18, -.30), (.34, -.30)]
CHEVRON = [(-1.25, .75), (-.95, .10), (0, -.62), (.95, .10), (1.25, .75), (.62, .28), (0, -.12), (-.62, .28), (-1.25, .75)]
# (glyph, centre, facing normal, up, half size, roll degrees, line half-width)
GLYPHS = [
    (SPIRAL, tuple(hs((0, -.488, .952))), (0, -.66, .75), (0, .75, .66), .064, 0, .15),
    (SPIRAL, (.372, -.17, .52), (.62, -.70, .35), (0, 0, 1), .085, 14, .14),
    (SPIRAL, (-.372, -.17, .52), (-.62, -.70, .35), (0, 0, 1), .085, -14, .14),
    (CHEVRON, (0, -.24, .52), (0, -.90, -.2), (0, 0, 1), .10, 0, .12),
    (SPIRAL, (0, .15, .69), (0, .35, .94), (0, -.94, .35), .100, 0, .13),
]


def glyph_is_wide(pts): return pts is CHEVRON


def glyph_mask(P, N):
    out = np.zeros(len(P), np.float32)
    for pts, c, n, up, size, roll, lw in GLYPHS:
        c, n, up = V(*c), V(*n), V(*up)
        n = n / np.linalg.norm(n)
        r = np.cross(up, n); r /= np.linalg.norm(r); up = np.cross(n, r)
        q = P - c
        near = (np.linalg.norm(q, axis=1) < size * (2.2 if glyph_is_wide(pts) else 1.55)) & (N @ n > .15)
        if not near.any():
            continue
        q = q[near]
        a = math.radians(roll)
        x, y = q @ r / size, q @ up / size
        x, y = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        d = np.full(len(x), 9., np.float32)
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = np.clip(((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy), 0, 1)
            d = np.minimum(d, np.maximum(np.abs(x - x0 - t * dx), np.abs(y - y0 - t * dy)))   # square caps
        rough = .03 * S.noise3(P[near], 60, 8)
        out[near] = np.maximum(out[near], 1 - sst(lw - .03, lw + .03, d + rough))
    return out


def rasterise(ob, fields):
    """Interpolate per-corner fields into texture space. Edges are extrapolated for padding."""
    me = ob.data
    nt = len(me.polygons)
    uv = np.empty(nt * 6, np.float32); me.uv_layers.active.data.foreach_get('uv', uv)
    uv = uv.reshape(nt, 3, 2) * SIZE - .5
    C = fields.shape[-1]
    img = np.zeros((SIZE, SIZE, C), np.float32)
    tri = np.full((SIZE, SIZE), -1, np.int32)
    lo = np.floor(uv.min(1)).astype(int); hi = np.ceil(uv.max(1)).astype(int)
    e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    done = np.zeros((SIZE, SIZE), bool); clash = np.zeros((SIZE, SIZE), bool)
    for pad in (3, 0):
        for i in np.nonzero(np.abs(det) > 1e-9)[0]:
            x0, y0 = max(lo[i, 0] - pad, 0), max(lo[i, 1] - pad, 0)
            x1, y1 = min(hi[i, 0] + pad + 1, SIZE), min(hi[i, 1] + pad + 1, SIZE)
            X = np.arange(x0, x1) - uv[i, 0, 0]
            Y = (np.arange(y0, y1) - uv[i, 0, 1])[:, None]
            b = (X * e2[i, 1] - Y * e2[i, 0]) / det[i]
            c = (Y * e1[i, 0] - X * e1[i, 1]) / det[i]
            if pad:
                # distance outside the triangle, in pixels, roughly
                eps_b = pad * np.hypot(*e2[i]) / abs(det[i]); eps_c = pad * np.hypot(*e1[i]) / abs(det[i])
                eps_a = pad * np.hypot(*(e1[i] - e2[i])) / abs(det[i])
                m = (b >= -eps_b) & (c >= -eps_c) & (1 - b - c >= -eps_a) & (tri[y0:y1, x0:x1] < 0)
            else:
                m = (b >= -1e-4) & (c >= -1e-4) & (b + c <= 1 + 1e-4)
                inner = (b > .02) & (c > .02) & (b + c < .98)
                clash[y0:y1, x0:x1] |= inner & done[y0:y1, x0:x1]; done[y0:y1, x0:x1] |= inner
            if m.any():
                bb, cc = b[m][:, None], c[m][:, None]
                f = fields[i]
                img[y0:y1, x0:x1][m] = f[0] * (1 - bb - cc) + f[1] * bb + f[2] * cc
                tri[y0:y1, x0:x1][m] = i
    log('texels claimed twice', int(clash.sum()))
    if clash.sum() > 50:
        raise RuntimeError('UV islands overlap, so parts of ROKKO would be painted with the wrong surface')
    return img, tri


def paint(ob, prims):
    me = ob.data
    P = co_array(me)
    N = np.empty(len(P) * 3, np.float32); me.vertices.foreach_get('normal', N); N = N.reshape(-1, 3)
    part = np.empty(len(me.polygons), np.int32); me.attributes['part'].data.foreach_get('value', part)
    tv = np.empty(len(me.polygons) * 3, np.int32); me.polygons.foreach_get('vertices', tv); tv = tv.reshape(-1, 3)
    ao = S.ambient_occlusion(prims, P + N * .004, N, strength=.95)
    for k in ('membrane', 'wbone'):
        ids = np.unique(tv[part == PARTS.index(k)])
        ao[ids] = np.maximum(ao[ids], .8)
    F = np.concatenate([P, N, ao[:, None]], 1)[tv]
    img, tri = rasterise(ob, F)
    log('rasterised', (tri >= 0).mean())
    mask = tri >= 0
    p, n, ao = img[mask][:, :3], img[mask][:, 3:6], img[mask][:, 6]
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    pt = part[tri[mask]]

    def surface(p):
        e1, _, c1 = plates(p)
        e2, _, c2 = S.worley3(p, 19, 6)
        f = S.fbm(p, 14, 3, 9)
        g = S.noise3(p, 150, 4)
        return e1, c1, e2, c2, f, g
    e1, c1, e2, c2, f, g = threaded(surface, p)
    log('surface noise')

    # which sculpt material owns each texel
    solid = [scaled(q) for q in HEAD_SOLID]
    def owner(p, pt):
        best = np.full(len(p), 9., np.float32); m = np.zeros(len(p), np.int32)
        names = ['skin', 'horn', 'tongue', 'mouth', 'innerear', 'nostril', 'socket', 'gum']
        body = np.nonzero(pt == 0)[0]
        for pr in prims:
            near = body[np.all((p[body] > pr.lo - .03) & (p[body] < pr.hi + .03), 1)]
            if not len(near):
                continue
            d = pr.fn(p[near])
            if pr.mat in ('tongue', 'gum'):
                s = near[np.abs(d) < .010]; s = s[S.eval_points(solid, p[s]) < -.010]
                best[s] = -2; m[s] = names.index(pr.mat)
            elif pr.op == 'sub':
                s = near[(np.abs(d) < (.004 if pr.mat == 'nostril' else .008)) & (best[near] > -2)]
                if pr.mat in ('mouth', 'socket') and len(s):
                    s = s[S.eval_points(solid, p[s]) < (-.006 if pr.mat == 'mouth' else -.002)]
                best[s] = -1; m[s] = names.index(pr.mat)
            else:
                q = d < best[near]; s = near[q]; best[s] = d[q]; m[s] = names.index(pr.mat)
        return m
    m = threaded(owner, p, pt)
    k = dict(skin=0, horn=1, tongue=2, mouth=3, innerear=4, nostril=5, socket=6, gum=7)
    is_ = lambda name: (m == k[name]) & (pt == 0)
    horn = is_('horn') | (pt == PARTS.index('horn'))
    memb = pt == PARTS.index('membrane')
    soft = memb | is_('innerear')

    face = on_face(p)
    crack = 1 - (1 - sst(0, .040, e1)) * (.80 - .62 * face) - (1 - sst(0, .045, e2)) * .16 * (1 - face)
    h = crack * .8 + (c1 * .22 + c2 * .06) * (1 - face) + f * .24 + g * .10
    tone = np.clip(.5 + .22 * (c1 - .5) * (1 - face) + .06 * (c2 - .5) * (1 - face) + .30 * f + .16 * g, 0, 1)
    col = mix(srgb(86, 88, 114), srgb(140, 143, 172), tone)
    col *= (.66 + .34 * crack + .08 * (1 - face) * (sst(.05, .09, e1) - sst(.09, .20, e1)))[:, None]
    rough = .74 + .10 * g - .10 * tone
    if memb.any():
        vein = sst(.0, .16, e1)
        cm = mix(srgb(50, 52, 74), srgb(84, 87, 114), np.clip(.5 + .5 * f, 0, 1)) * (.78 + .22 * vein)[:, None]
        col[memb] = cm[memb]
    e = is_('innerear'); col[e] = mix(srgb(66, 61, 80), srgb(98, 91, 112), np.clip(.5 + f, 0, 1))[e]
    h[soft] = (f * .35 + sst(0, .16, e1) * .25)[soft]
    ch = mix(srgb(92, 76, 74), srgb(158, 136, 126), np.clip(.45 + .5 * f + .2 * g, 0, 1))
    q = p[horn] * V(1, 1, 1); q[:, 0] = np.abs(q[:, 0])
    cu = np.stack([np.interp(np.linspace(0, 42, 169), range(43), HORN[0][:, i]) for i in range(3)], 1)
    seg = np.concatenate([np.linalg.norm(q[i:i + 50000, None] - cu[None], axis=2).argmin(1) for i in range(0, len(q), 50000)]) / 168 * HORN_RINGS + f[horn] * .10
    ring = np.abs(seg - np.round(seg))
    groove = sst(.02, .10, ring); ch[horn] *= (.52 + .48 * groove)[:, None]
    col[horn] = ch[horn]; h[horn] = 1.3 * groove + (.30 * f + .12 * g + .25 * sst(0, .07, e2))[horn]; rough[horn] = .62
    for nm, c, r in (('mouth', srgb(98, 24, 30), .5), ('tongue', srgb(190, 76, 76), .45), ('gum', srgb(206, 138, 126), .45), ('nostril', srgb(44, 42, 58), .9), ('socket', srgb(34, 33, 46), .9)):
        e = is_(nm); col[e] = c * (.85 + .3 * (f[e, None] * .5 + .5)); rough[e] = r; h[e] = f[e] * .2
    e = pt == PARTS.index('tooth'); col[e] = srgb(242, 234, 208) * (.96 + .06 * f[e, None]); rough[e] = .35; h[e] = 0

    q = (p - HEAD_C) / HEAD_S + HEAD_C; q[:, 0] = np.abs(q[:, 0])
    near = (m == 0) & (pt == 0) & (q[:, 1] < -.42) & (q[:, 2] > .55) & (q[:, 2] < .92)
    rim = np.zeros(len(p), np.float32)
    rim[near] = np.maximum(1 - sst(.001, .008, almond(q[near])), .7 * (1 - sst(.001, .006, grin(q[near]))))
    col = mix(col, srgb(40, 38, 54), .85 * rim)

    # glowing runes, slightly engraved
    gl = glyph_mask(p, n) * ((m == 0) & (pt == 0))
    col = mix(col, srgb(66, 226, 140) * (.90 + .10 * crack)[:, None], gl)
    emis = gl * (.80 + .20 * crack)
    h -= gl * .35

    # eyes: cream sclera, layered green iris, glint
    e = pt == PARTS.index('eye')
    if e.any():
        q = p[e].copy(); side = np.sign(q[:, 0]); q[:, 0] = np.abs(q[:, 0])
        d = q - hs(EYE_C); d /= np.linalg.norm(d, axis=1, keepdims=True)
        ang = np.arccos(np.clip(d @ GAZE, -1, 1))
        up_, rt = d[:, 2] - GAZE[2], (d[:, 0] - GAZE[0]) * side
        c = mix(srgb(236, 248, 212), srgb(178, 210, 150), sst(-.10, .55, up_ + .25 * np.abs(d[:, 0] - GAZE[0])))
        # iris: deep teal under the lid, bright emerald at the bottom, dark rim
        ir = mix(srgb(112, 232, 146), srgb(12, 98, 78), sst(-.34, .24, up_))
        ir = mix(ir, srgb(172, 246, 176), .55 * sst(.30, .335, ang) * (1 - sst(.34, .38, ang)) * sst(.10, -.25, up_))
        ir = mix(ir, srgb(8, 74, 54), sst(.385, .435, ang))
        c = mix(c, ir, 1 - sst(.440, .462, ang))
        c = mix(c, srgb(8, 20, 20), 1 - sst(.262, .290, ang))
        c = mix(c, srgb(222, 255, 246), 1 - sst(.060, .082, np.hypot(rt + .165, up_ - .115)))
        c = mix(c, srgb(120, 236, 190), .55 * (1 - sst(.030, .055, np.hypot(rt - .17, up_ + .20))))
        col[e] = c; rough[e] = .12; h[e] = 0; ao[e] = .35 + .65 * ao[e]
        emis[e] = 0; eye_light = (e, c)

    def full(v, fill):
        o = np.full((SIZE, SIZE) + v.shape[1:], fill, np.float32); o[mask] = v
        return o
    # normal map: slope of the painted height along the texture axes, in real units
    Pm, Hm = full(p, np.nan), full(h * .0065, np.nan)
    def slope(axis):
        dp = np.linalg.norm(np.roll(Pm, -1, axis) - np.roll(Pm, 1, axis), axis=-1)
        dh = np.roll(Hm, -1, axis) - np.roll(Hm, 1, axis)
        s = np.where(np.isfinite(dh) & (dp > 1e-6) & (dp < .02), dh / np.maximum(dp, 1e-6), 0)
        return np.clip(s, -1.5, 1.5)
    nx, ny = -slope(1), -slope(0)
    nm = np.stack([nx, ny, np.ones_like(nx)], -1); nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
    A = full(col * (.45 + .55 * ao)[:, None], .35)
    O = np.stack([full(ao, 1.), full(np.clip(rough, .05, 1), .8), np.zeros((SIZE, SIZE), np.float32)], -1)
    glow = emis[:, None] * srgb(66, 255, 150)
    glow[eye_light[0]] = eye_light[1] * .16           # faintly self-lit so his eyes read in the dark
    E = full(glow, 0.)
    up = lambda x: x[::-1]        # UV origin is bottom-left, PNG is top-left
    for nm_, im in (('albedo', A), ('normal', nm * .5 + .5), ('orm', O), ('emission', E)):
        bl.save_png(f'{bl.TEX}/rokko_{nm_}.png', up(im))
    log('textures written')


# =============================================================== rig + posing
def build_rig(ob):
    arm = bpy.data.armatures.new('RokkoRig')
    rig = bpy.data.objects.new('RokkoRig', arm)
    bpy.context.collection.objects.link(rig)
    bl.activate(rig)
    bpy.ops.object.mode_set(mode='EDIT')
    for n, (p, h, t) in BONES.items():
        b = arm.edit_bones.new(n); b.head, b.tail = h, t
        b.use_deform = True
    for n, (p, h, t) in BONES.items():
        if p:
            arm.edit_bones[n].parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.parent = rig
    ob.modifiers.new('Armature', 'ARMATURE').object = rig
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    return rig


ORDER = []
def _order(n):
    if n not in ORDER:
        if BONES[n][0]: _order(BONES[n][0])
        ORDER.append(n)
for _n in BONES: _order(_n)
LIMBS = {'arm.L': ('upperarm.L', 'forearm.L', 'hand.L', (.55, .9, .1)), 'leg.L': ('thigh.L', 'shin.L', 'foot.L', (.35, -1, .25))}
for _k in list(LIMBS):
    a_, b_, c_, pole_ = LIMBS[_k]
    LIMBS[_k[:-2] + '.R'] = (flip_bone(a_), flip_bone(b_), flip_bone(c_), (-pole_[0], *pole_[1:]))


def rot(xyz):
    return Euler([math.radians(a) for a in xyz[:3]], xyz[3] if len(xyz) > 3 else 'XYZ').to_matrix().to_4x4()


def about(R, h):
    h = Vector(h)
    return Matrix.Translation(h) @ R @ Matrix.Translation(-h)


def solve(rig, pose):
    """pose: rot{bone:(x,y,z) degrees about world axes}, loc{bone:offset}, scale{bone:s},
    ik{limb:(wrist position, hand rotation)}. Un-suffixed keys apply to both sides (mirrored)."""
    def both(d, mirror):
        out = {}
        for k, v in d.items():
            if k in BONES or k in LIMBS:
                out[k] = v
            else:
                out[k + '.L'] = v; out[k + '.R'] = mirror(v)
        return out
    rots = both(pose.get('rot', {}), lambda v: (v[0], -v[1], -v[2], *v[3:]))
    locs = both(pose.get('loc', {}), lambda v: (-v[0], v[1], v[2]))
    scl = both(pose.get('scale', {}), lambda v: v)
    ik = both(pose.get('ik', {}), lambda v: ((-v[0][0], v[0][1], v[0][2]), (v[1][0], -v[1][1], -v[1][2])))
    ikb = {}
    for limb, (tgt, hr) in ik.items():
        a, b, c, pole = LIMBS[limb]
        ikb[a] = (limb, 0); ikb[b] = (limb, 1); ikb[c] = (limb, 2)
    D, out, cache = {}, {}, {}
    for n in ORDER:
        par, h, t = BONES[n]
        Dp = D[par] if par else Matrix.Identity(4)
        if n in ikb:
            limb, seg = ikb[n]
            a, b, c, pole = LIMBS[limb]
            tgt, hr = ik[limb]
            if seg == 0:
                s = Dp @ Vector(h); e0 = Vector(BONES[b][1]); w0 = Vector(BONES[c][1])
                l1, l2 = (e0 - Vector(h)).length, (w0 - e0).length
                w = Vector(tgt); d = w - s
                L = min(max(d.length, abs(l1 - l2) + .02), (l1 + l2) * .995)
                d.normalize(); w = s + d * L
                x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
                pv = Vector(pole); pv = (pv - d * pv.dot(d)).normalized()
                e = s + d * x + pv * math.sqrt(max(l1 * l1 - x * x, 0))
                cache[limb] = (s, e, w)
            s, e, w = cache[limb]
            if seg < 2:
                p0, p1 = (s, e) if seg == 0 else (e, w)
                r0 = (Vector(BONES[c if seg else b][1]) - Vector(h)).normalized()
                base = Dp.to_3x3().normalized()
                q = (base @ r0).rotation_difference((p1 - p0).normalized()).to_matrix() @ base
                D[n] = Matrix.Translation(p0) @ q.to_4x4() @ Matrix.Translation(-Vector(h))
            else:
                D[n] = Matrix.Translation(w) @ rot(hr) @ Matrix.Translation(-Vector(h))
        else:
            R = rot(rots.get(n, (0, 0, 0)))
            if n in scl:
                R = R @ Matrix.Scale(scl[n], 4)
            D[n] = Dp @ Matrix.Translation(Vector(locs.get(n, (0, 0, 0)))) @ about(R, h)
        rest = rig.data.bones[n].matrix_local
        out[n] = (Dp @ rest).inverted() @ (D[n] @ rest)
    return out


def apply_pose(rig, pose):
    for n, m in solve(rig, pose).items():
        rig.pose.bones[n].matrix_basis = m


def make_clip(rig, name, frames, fn, loop):
    act = bpy.data.actions.new(name)
    rig.animation_data_create()
    rig.animation_data.action = act
    prev = {}
    for f in range(frames + 1):
        u = f / frames
        for n, m in solve(rig, fn(u % 1.0 if loop else u)).items():
            pb = rig.pose.bones[n]
            l, q, s = m.decompose()
            if n in prev and prev[n].dot(q) < 0:
                q.negate()
            prev[n] = q.copy()
            pb.location, pb.rotation_quaternion, pb.scale = l, q, s
            pb.keyframe_insert('location', frame=f); pb.keyframe_insert('rotation_quaternion', frame=f)
            pb.keyframe_insert('scale', frame=f)
    act.use_fake_user = True
    return act


sn = lambda u, o=0.: math.sin(2 * math.pi * (u + o))
WR, AK = Vector(BONES['hand.L'][1]), Vector(BONES['foot.L'][1])


def key(u, *ks):
    """Smooth keyed scalar/tuple: (time, value) pairs."""
    for (t0, a), (t1, b) in zip(ks[:-1], ks[1:]):
        if u <= t1:
            t = max(0, min(1, (u - t0) / (t1 - t0))); t = t * t * (3 - 2 * t)
            return a + (b - a) * t if not isinstance(a, tuple) else tuple(x + (y - x) * t for x, y in zip(a, b))
    return ks[-1][1]


def step(ph, stride, lift, duty):
    ph %= 1
    if ph < duty:
        return -stride / 2 + stride * ph / duty, 0, 0
    u = (ph - duty) / (1 - duty)
    s = u * u * (3 - 2 * u)
    return stride / 2 - stride * s, lift * math.sin(math.pi * u), math.sin(2 * math.pi * u)


def gait(u, stride, lift, duty, bob, pitch, off, head=0, wing=(0, 0, 0), spread=0.):
    def limb(base, ph, side, k=1., dy=0.):
        y, z, r = step(ph, stride * k, lift * k, duty)
        return (side * base.x, base.y + y + dy, base.z + z), (r * 28, 0, 0)
    w = sn(u, .15)
    return {
        'loc': {'hips': (0, 0, bob * sn(u, off[4]))},
        'rot': {'hips': (pitch * sn(u, .55), 0, 0), 'spine': (-pitch * .55 * sn(u, .5), 0, 0), 'chest': (-pitch * .7 * sn(u, .45), 0, 0),
                'neck': (head * .5, 0, 0), 'head': (head * .5 + pitch * .55 * sn(u, .6), 0, 0), 'ear': (0, 9 * w, -14 - 8 * w),
                'wing1': (wing[0] + 5 * w, wing[1] + 7 * w, wing[2]), 'wfa': (0, -spread + 5 * sn(u, .3), 0), 'wfb': (0, -spread * .5 + 3 * sn(u, .3), 0)},
        'ik': {'arm.L': limb(WR, u + off[0], 1, 1, .04), 'arm.R': limb(WR, u + off[1], -1, 1, .04),
               'leg.L': limb(AK, u + off[2], 1, .85, -.06), 'leg.R': limb(AK, u + off[3], -1, .85, -.06)}}


PLANT = {'arm': (tuple(WR), (0, 0, 0)), 'leg': (tuple(AK), (0, 0, 0))}


def idle(u):
    b = sn(u); look = key(u, (0, 0.), (.30, 0.), (.40, 12.), (.55, 12.), (.68, -8.), (.82, -8.), (.95, 0.), (1, 0.))
    tw = max(0, sn(u * 3, .1)) ** 6
    return {'loc': {'hips': (0, 0, .010 * b)}, 'rot': {'chest': (-1.6 * b, 0, 0), 'spine': (-.8 * b, 0, 0), 'head': (1.5 * sn(u, .1), look * .15, look),
            'ear.L': (0, -4 * b - 16 * tw, -6 * tw), 'ear.R': (0, 4 * b, 0), 'wing1': (1.5 * b, 4 * sn(u, .2), 0), 'wing2': (0, 3 * sn(u, .12), 0), 'wfa': (0, 4 * sn(u, .05), 0)}, 'ik': PLANT}


def walk(u): return gait(u, .36, .10, .62, .012, 3, (0, .5, .75, .25, 0), wing=(4, 4, 0))
def run(u): return gait(u, .56, .17, .42, .045, 11, (0, .10, .52, .60, .30), head=-3, wing=(16, 14, 0), spread=8)
def charge(u):
    p = gait(u, .60, .14, .40, .035, 9, (0, .08, .50, .58, .30), head=38, wing=(38, 26, -10), spread=-24)
    p['rot']['chest'] = (p['rot']['chest'][0] + 9, 0, 0); p['rot']['ear'] = (0, 26, -34)
    return p


def jump(u):
    k = key(u, (0, 0.), (.25, 1.), (1, .7))
    a = tuple(WR + Vector((.02, -.10 * k, .30 * k))); l = tuple(AK + Vector((0, .20 * k, -.02 * k + .02)))
    return {'rot': {'hips': (-14 * k, 0, 0), 'chest': (-10 * k, 0, 0), 'head': (6 * k, 0, 0), 'ear': (0, 22 * k, 0),
                    'wing1': (0, key(u, (0, -6.), (.3, -52.), (.75, 26.), (1, 6.)), 0), 'wing2': (0, key(u, (0, 0.), (.3, -18.), (1, 6.)), 0)},
            'ik': {'arm': (a, (-30 * k, 0, 0)), 'leg': (l, (48 * k, 0, 0))}}


def fall(u):
    w = sn(u)
    return {'rot': {'hips': (6, 0, 0), 'head': (-4, 0, 0), 'ear': (0, -34 - 8 * w, 0), 'wing1': (0, -18 + 12 * w, 0), 'wfa': (0, 8 * sn(u, .2), 0)},
            'ik': {'arm': (tuple(WR + Vector((.05, -.02 + .03 * w, .16))), (-12, 0, 0)), 'leg': (tuple(AK + Vector((.02, .02, .02 - .03 * w))), (22, 0, 0))}}


def glide(u):
    w = sn(u)
    return {'loc': {'hips': (0, 0, .015 * w)},
            'rot': {'hips': (6, 0, 0), 'chest': (-4, 0, 0), 'head': (-10, 0, 0), 'ear': (0, 10 + 6 * sn(u * 2), -30),
                    # wings opened out in their own plane, then tipped flat so the membranes trail behind
                    'wing1': (64 + 4 * w, 36 + 3 * w, 0, 'ZYX'), 'wing2': (4 * sn(u, .1), 14, 0), 'wfa': (-5 * sn(u, .15), -78, 0), 'wfb': (-4 * sn(u, .2), -58, 0), 'wfc': (0, -42, 0)},
            'ik': {'arm': (tuple(WR + Vector((-.06, .20, .22))), (55, 0, 0)), 'leg': (tuple(AK + Vector((-.06, .24, .12))), (70, 0, 0))}}


def dive(u):
    """Nose dive: horns first, wings swept back, limbs tucked. The game tips the whole body down."""
    w = sn(u)
    return {'rot': {'hips': (4, 0, 0), 'chest': (6, 0, 0), 'head': (12, 0, 0), 'ear': (0, 34 + 5 * sn(u * 2), -30),
                    'wing1': (76 + 2 * w, 4, 0, 'ZYX'), 'wing2': (0, 10, 0), 'wfa': (-3 * sn(u, .15), -22, 0), 'wfb': (-3 * sn(u, .2), -12, 0), 'wfc': (0, -6, 0)},
            'ik': {'arm': (tuple(WR + Vector((-.04, .34, .26))), (75, 0, 0)), 'leg': (tuple(AK + Vector((-.06, .30, .16))), (80, 0, 0))}}


def pound(u):
    k = key(u, (0, 0.), (.45, 1.), (1, 1.)); s = key(u, (0, 0.), (.55, 0.), (.75, 1.), (1, 1.))
    a = tuple(WR + Vector((-.06, (-.16 - .04 * s) * k, (.62 - .60 * s) * k)))
    return {'rot': {'hips': (-26 * k + 40 * s, 0, 0), 'chest': (-20 * k + 26 * s, 0, 0), 'head': (12 * k - 22 * s, 0, 0), 'ear': (0, 26 * k - 60 * s, 0),
                    'wing1': (0, -20 * k + 8 * s, 0), 'wfa': (0, 14 * k, 0)},
            'ik': {'arm': (a, (-70 * k + 70 * s, 0, 0)), 'leg': (tuple(AK + Vector((0, -.02 * k + .10 * s, .10 * k))), (26 * k, 0, 0))}}


def cheer(u):
    k = key(u, (0, 0.), (.22, 1.), (.80, 1.), (1, 0.)); w = sn(u * 3)
    return {'loc': {'hips': (0, .06 * k, -.03 * k)}, 'rot': {'hips': (-40 * k, 0, 0), 'chest': (-14 * k, 0, 0), 'head': (26 * k, 0, 7 * w * k), 'ear': (0, -12 * k * w, 0), 'wing1': (0, (22 + 16 * w) * k, 0), 'wfa': (0, -20 * k, 0)},
            'ik': {'arm': (tuple(WR + Vector((.12 * k, (.12 - .02 * w) * k, (.78 + .06 * w) * k))), (-150 * k, 0, 0)), 'leg': PLANT['leg']}}


CLIPS = [('idle', 96, idle, 1), ('walk', 26, walk, 1), ('run', 15, run, 1), ('charge', 11, charge, 1), ('jump', 14, jump, 0),
         ('fall', 20, fall, 1), ('glide', 40, glide, 1), ('dive', 16, dive, 1), ('pound', 14, pound, 0), ('cheer', 48, cheer, 0)]

# =============================================================== petrified elders
STATUES = {
    'sentinel': {'loc': {'hips': (0, .06, -.10)}, 'scale': {'head': .58},
                 'rot': {'hips': (-34, 0, 0), 'chest': (-14, 0, 0), 'neck': (18, 0, 0), 'head': (34, 0, 0), 'wing1': (14, -16, 0), 'wfa': (0, 26, 0), 'wfb': (0, 14, 0)},
                 'ik': {'arm': ((.27, -.20, .20), (0, 0, 8)), 'leg': (tuple(AK + Vector((.03, -.02, 0))), (0, 0, 18))}},
    'roar': {'loc': {'hips': (0, .04, .06)}, 'scale': {'head': .58},
             'rot': {'hips': (-52, 0, 0), 'spine': (-8, 0, 0), 'chest': (-8, 0, 12), 'neck': (22, 0, 0), 'head': (22, 0, 14), 'wing1': (6, 26, 0), 'wing2': (0, 14, 0), 'wfa': (0, -34, 0), 'wfb': (0, -16, 0)},
             'ik': {'arm.L': ((.74, -.12, 1.20), (-120, 18, 0)), 'arm.R': ((-.52, -.22, .62), (-40, 20, 0)), 'leg': (tuple(AK + Vector((.04, 0, 0))), (0, 0, 14))}},
    'shield': {'loc': {'hips': (0, .04, -.10)}, 'scale': {'head': .58},
               'rot': {'hips': (-6, 0, 0), 'chest': (10, 0, -8), 'neck': (14, 0, 0), 'head': (20, 0, -18), 'wing1': (34, 20, -26), 'wing2': (16, 8, 0), 'wfa': (12, 10, 0)},
               'ik': {'arm.L': ((.20, -.52, .86), (-95, 0, -30)), 'arm.R': ((-.38, -.25, .20), (0, 0, 0)), 'leg': PLANT['leg']}},
}


def export_statues(rig, ob):
    dg = bpy.context.evaluated_depsgraph_get
    if rig.animation_data:
        rig.animation_data.action = None
    for name, pose in STATUES.items():
        apply_pose(rig, pose)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg()))
        so = bpy.data.objects.new('statue_' + name + '-col', me)
        bpy.context.collection.objects.link(so)
        me.materials.clear(); me.materials.append(bl.material('statue'))
        c = co_array(me)
        me.transform(Matrix.Translation((0, 0, -float(np.percentile(c[:, 2], .3)))) )
        me.transform(Matrix.Scale(2.1, 4))
        bl.decimate_to(so, 14000)
        for a in [a.name for a in me.attributes if a.name == 'part']:
            me.attributes.remove(me.attributes[a])
        bl.export(f'{bl.MODELS}/statue_{name}.glb', [so])
        so.hide_render = True
    apply_pose(rig, {})
    log('statues exported')


# =============================================================== preview renders
def textured_material():
    m = bl.material('rokko'); m.use_nodes = True
    nt = m.node_tree; bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    def tex(k, nc):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{bl.TEX}/rokko_{k}.png', check_existing=False)
        if nc: t.image.colorspace_settings.name = 'Non-Color'
        return t
    nt.links.new(tex('albedo', 0).outputs[0], bs.inputs['Base Color'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex('normal', 1).outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], bs.inputs['Normal'])
    sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex('orm', 1).outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], bs.inputs['Roughness'])
    nt.links.new(tex('emission', 0).outputs[0], bs.inputs['Emission Color']); bs.inputs['Emission Strength'].default_value = .7
    return m


def setup_render(res=(560, 480)):
    sc = bpy.context.scene
    ids = [e.identifier for e in sc.render.bl_rna.properties['engine'].enum_items]
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in ids else 'BLENDER_EEVEE_NEXT'
    try: sc.eevee.taa_render_samples = 16
    except Exception: pass
    sc.render.resolution_x, sc.render.resolution_y = res
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.75, .68, .62, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .6
    for loc, e, s in (((-2, -3, 3.5), 130, 1.5), ((3, -1.5, 1.5), 45, 2), ((0, 3, 3), 110, 2)):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = s
        o = bpy.data.objects.new('l', l); o.location = loc
        o.rotation_euler = (Vector((0, 0, .6)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(o)
    c = bpy.data.cameras.new('c'); c.lens = 50; co = bpy.data.objects.new('c', c); bpy.context.collection.objects.link(co); sc.camera = co
    return co


def shot(cam, path, frm, to=(0, 0, .68)):
    cam.location = frm
    cam.rotation_euler = (Vector(to) - Vector(frm)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    bl.reset()
    prims = sculpt()
    ob = build_mesh(prims)
    paint(ob, prims)
    rig = build_rig(ob)
    out = ARGV[ARGV.index('--render') + 1] if '--render' in ARGV else None
    if out:
        textured_material()
        cam = setup_render()
        if '--poses' not in ARGV: shot(cam, out + '_front.png', (-.5, -3.6, 1.0))
        if '--poses' not in ARGV: shot(cam, out + '_back.png', (.7, 3.6, 1.7))
        if '--face' in ARGV:        # close-ups for comparing with docs/rokko_reference.png
            bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1000, 800
            cam.data.lens = 60
            shot(cam, out + '_ref.png', (.95, -3.55, .95), (.02, 0, .70))
            cam.data.lens = 85
            shot(cam, out + '_face.png', (.55, -2.6, .98), (0, -.35, .80))
            shot(cam, out + '_side.png', (2.3, -1.2, 1.0), (0, -.35, .80))
        if '--poses' in ARGV:
            for name, u in (('run', .1), ('run', .6), ('charge', .3), ('jump', .3), ('glide', .2), ('pound', .45), ('pound', .9), ('cheer', .5)):
                apply_pose(rig, dict((c[0], c[2]) for c in CLIPS)[name](u))
                shot(cam, f'{out}_{name}{int(u * 100)}.png', (2.6, -2.7, 1.3), (0, 0, .7))
            for name in STATUES:
                apply_pose(rig, STATUES[name]); shot(cam, f'{out}_st_{name}.png', (1.6, -3.6, 1.3), (0, 0, .75))
            apply_pose(rig, {})
        log('rendered')
    if '--no-export' not in ARGV:
        export_statues(rig, ob)
        for name, fr, fn, loop in CLIPS:
            make_clip(rig, name, fr, fn, loop)
        bpy.context.scene.render.fps = 30
        rig.animation_data.action = None
        ob.data.materials.clear()                       # Godot supplies the real material
        ob.data.materials.append(bpy.data.materials.new("rokko_skin"))
        bl.export(f'{bl.MODELS}/rokko.glb', [rig, ob], animations=True)
        log('exported rokko.glb')


main()
