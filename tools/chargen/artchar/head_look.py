"""head_look.py <male|female> [what]: look-dev renders of the head (clay).  what: stock | marks"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headlib import *

a = args()
kind = a[0]
what = a[1] if len(a) > 1 else "stock"
h = Head(kind)
c = h.c
setup_render(560, 700, samples=32)
face_stage()
cam = make_camera()
c.skin.hide_render = True
c.ref.hide_render = True
c.brows.hide_render = True
h.obj.data.materials.clear()
h.obj.data.materials.append(clay_material())
c.eyes.data.materials.clear()
c.eyes.data.materials.append(clay_material("eye", (0.8, 0.8, 0.8), 0.2))
if what == "marks":
    red = clay_material("mark", (0.9, 0.05, 0.05), 0.5)
    for k, v in h.lm.items():
        if np.isscalar(v):
            continue
        for s in ((1, -1) if abs(v[0]) > 1e-6 else (1,)):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0016, segments=8, ring_count=6, location=(v[0] * s, v[1], v[2]))
            o = bpy.context.object
            o.data.materials.append(red)
paths = [shoot(cam, v, os.path.join(WIP, "look_%s_%s_%s.png" % (kind, what, v))) for v in ("front", "q", "side", "low")]
md = h.obj.modifiers.new("wire", 'WIREFRAME')
md.thickness = 0.0004
md.use_replace = False
md.material_offset = 1
h.obj.data.materials.append(clay_material("wire", (0.02, 0.02, 0.02), 0.8))
paths.append(shoot(cam, "q", os.path.join(WIP, "look_%s_%s_wire.png" % (kind, what))))
tile(paths, os.path.join(WIP, "look_%s_%s.jpg" % (kind, what)), 5, (560, 700))
