"""Renders assets/icon.png: ROKKO's face in front of the moon, from the exported game model.
   blender -b --factory-startup -P tools/blender/make_icon.py"""
import os
import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SIZE = 512
OUT = os.path.join(ROOT, 'assets', 'icon.png')

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'assets/models/rokko.glb'))
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        o.data.pose_position = 'REST'

mat = bpy.data.materials.new('icon'); mat.use_nodes = True
nt = mat.node_tree; bsdf = nt.nodes['Principled BSDF']


def tex(kind, data):
    n = nt.nodes.new('ShaderNodeTexImage')
    n.image = bpy.data.images.load(os.path.join(ROOT, f'assets/textures/rokko_{kind}.png'))
    if data: n.image.colorspace_settings.name = 'Non-Color'
    return n.outputs['Color']


nt.links.new(tex('albedo', False), bsdf.inputs['Base Color'])
nt.links.new(tex('emission', False), bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value = 1.2
nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex('normal', True), nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
bsdf.inputs['Roughness'].default_value = .6
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(mat)
        # no wings: they only clutter the picture at taskbar size
        wing = {g.index for g in o.vertex_groups if g.name.startswith(('wing', 'wf'))}
        hide = o.vertex_groups.new(name='hide')
        hide.add([v.index for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in wing) > .5], 1, 'REPLACE')
        m = o.modifiers.new('hide', 'MASK'); m.vertex_group = 'hide'; m.invert_vertex_group = True

sc = bpy.context.scene
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.30, .36, .55, 1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value = .7


def aim(o, at): o.rotation_euler = (Vector(at) - o.location).to_track_quat('-Z', 'Y').to_euler()


def light(at, energy, color, size):
    d = bpy.data.lights.new('l', 'AREA'); d.energy, d.color, d.size = energy, color, size
    o = bpy.data.objects.new('l', d); o.location = at; sc.collection.objects.link(o); aim(o, (0, -.35, .8))


light((-1.6, -2.8, 2.2), 130, (1, .95, .88), 1.5)
light((2.2, .8, 2.0), 170, (.45, .65, 1), .8)      # moonlit rims
light((-2.2, .8, 1.8), 120, (.45, .65, 1), .8)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (.62, -3.6, .92); aim(cam, (-.01, -.35, .985)); cam.data.lens = 112
sc.render.engine = 'CYCLES'; sc.cycles.samples = 64; sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'
sc.render.resolution_x = sc.render.resolution_y = SIZE; sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)

# Compose over a rounded night-sky tile with a moon.
img = bpy.data.images.load(OUT)
px = np.array(img.pixels[:], np.float32).reshape(SIZE, SIZE, 4)
y, x = (np.mgrid[:SIZE, :SIZE] + .5) / SIZE * 2 - 1
ramp = ((y + 1) / 2)[..., None]
bg = np.array([.05, .06, .15]) * (1 - ramp) + np.array([.13, .20, .42]) * ramp
r = np.hypot(x, y - .12)
bg = bg + np.array([.25, .33, .45]) * np.exp(-np.maximum(r - .70, 0) * 6)[..., None] * .6
moon = np.clip((.70 - r) * SIZE / 2, 0, 1)[..., None]
bg = bg * (1 - moon) + np.array([.80, .86, .93]) * moon
a = px[..., 3:]
rgb = px[..., :3] * a + bg * (1 - a)
corner = np.hypot(np.maximum(np.abs(x) - .72, 0), np.maximum(np.abs(y) - .72, 0))
out = np.concatenate([np.clip(rgb, 0, 1), np.clip((.27 - corner) * SIZE / 2, 0, 1)[..., None]], 2)
img.pixels.foreach_set(out.astype(np.float32).ravel()); img.filepath_raw = OUT; img.save()
print('wrote', OUT)
