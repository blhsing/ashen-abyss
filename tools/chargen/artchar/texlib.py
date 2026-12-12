"""texlib -- bake helpers of the head textures: geometry maps of the head atlas (position, normal, occlusion, the
source painting, the body-atlas coordinates) that the numpy painters in facepaint.py work on."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *


def bake_emit(obj, size, what, samples=1, margin=8):
    """bake one quantity of `obj` into its active render UV layer -> (size, size, 4) float array (row 0 = v 0).
    what: 'pos' object-space position | 'nrm' shading normal | ('uv', layer) coordinates of another UV layer |
    ('tex', path, layer) an image looked up through a UV layer (values as stored) | 'one'"""
    sc = bpy.context.scene
    m = bpy.data.materials.new("bk")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(em.outputs[0], out.inputs[0])
    if what == 'pos':
        g = nt.nodes.new('ShaderNodeNewGeometry')
        nt.links.new(g.outputs['Position'], em.inputs['Color'])
    elif what == 'nrm':
        g = nt.nodes.new('ShaderNodeNewGeometry')
        nt.links.new(g.outputs['Normal'], em.inputs['Color'])
    elif what == 'one':
        em.inputs['Color'].default_value = (1, 1, 1, 1)
    elif what[0] == 'attr':
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_name = what[1]
        nt.links.new(at.outputs['Fac'], em.inputs['Color'])
    elif what[0] == 'uv':
        u = nt.nodes.new('ShaderNodeUVMap')
        u.uv_map = what[1]
        nt.links.new(u.outputs['UV'], em.inputs['Color'])
    elif what[0] == 'tex':
        u = nt.nodes.new('ShaderNodeUVMap')
        u.uv_map = what[2]
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = mats.load_img(what[1], 'Non-Color')
        nt.links.new(u.outputs['UV'], t.inputs['Vector'])
        nt.links.new(t.outputs['Color'], em.inputs['Color'])
    img = bpy.data.images.new("bake_x", size, size, alpha=False, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    tg = nt.nodes.new('ShaderNodeTexImage')
    tg.image = img
    for n in nt.nodes:
        n.select = False
    tg.select = True
    nt.nodes.active = tg
    me = obj.data
    saved = list(me.materials)
    if not saved:
        me.materials.append(m)
    for i in range(len(me.materials)):
        me.materials[i] = m
    sc.cycles.samples = samples
    fin._select_only([obj], obj)
    bpy.ops.object.bake(type='EMIT', margin=margin, use_clear=True, target='IMAGE_TEXTURES')
    px = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    for i, s in enumerate(saved):
        me.materials[i] = s
    bpy.data.materials.remove(m)
    return px.reshape(size, size, 4)


def sample_bilinear(img, uv):
    """img (H, W, C) with row 0 = v 0; uv (..., 2) in 0..1 -> (..., C)"""
    h, w = img.shape[:2]
    x = np.clip(uv[..., 0] * w - 0.5, 0, w - 1.001)
    y = np.clip(uv[..., 1] * h - 0.5, 0, h - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    a = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    b = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    return a * (1 - fy) + b * fy


def save_png_rgba(arr, path):
    """arr (H, W, 4) floats 0..1 (values stored verbatim), row 0 = bottom"""
    h, w = arr.shape[:2]
    img = bpy.data.images.new("tmp_save", w, h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.alpha_mode = 'STRAIGHT'
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return path
