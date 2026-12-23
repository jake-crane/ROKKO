"""Blender helpers shared by the asset scripts."""
import os, sys
import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
MODELS = os.path.join(ROOT, 'assets', 'models')
TEX = os.environ.get('ROKKO_TEX') or os.path.join(ROOT, 'assets', 'textures')   # override for throwaway previews


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color=(0.5, 0.5, 0.5)):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*color, 1)
    return m


def make_object(name, pts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in pts], [], [tuple(map(int, f)) for f in faces])
    me.validate()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if mat:
        me.materials.append(material(mat))
    return ob


def from_vdb(name, res, mat=None, flip=True):
    pts, tris, quads = res
    faces = [tuple(f[::-1]) if flip else tuple(f) for f in list(quads) + list(tris)]
    ob = make_object(name, pts, faces, mat)
    # make sure the surface faces outwards
    if signed_volume(ob.data) < 0:
        ob.data.flip_normals()
    return ob


def signed_volume(me):
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); t = t.reshape(-1, 3)
    return float(np.einsum('ij,ij->i', v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum())


def activate(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def apply_modifier(ob, kind, **kw):
    activate(ob)
    m = ob.modifiers.new(kind, kind)
    for k, v in kw.items():
        setattr(m, k, v)
    bpy.ops.object.modifier_apply(modifier=m.name)


def decimate_to(ob, tris):
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n > tris:
        apply_modifier(ob, 'DECIMATE', ratio=tris / n)
    return ob


def join(obs, name):
    activate(obs[0])
    for o in obs:
        o.select_set(True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    return ob


def autosmooth(ob, angle=0.7):
    activate(ob)
    bpy.ops.object.shade_smooth_by_angle(angle=angle)


def export(path, objects, animations=False):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objects)
    bpy.context.view_layer.objects.active = objects[0]
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_apply=not animations,
              export_animations=animations, export_tangents=False, export_vertex_color='ACTIVE')
    if animations:
        kw.update(export_animation_mode='ACTIONS', export_force_sampling=True, export_optimize_animation_size=False)
    bpy.ops.export_scene.gltf(**kw)


def save_png(path, arr):
    """arr: HxWx3 float 0..1, row 0 = top. Written verbatim as 8-bit PNG."""
    import struct, zlib
    a = (np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w = a.shape[:2]
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1).tobytes()

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
