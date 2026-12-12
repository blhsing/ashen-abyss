import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lookdev import *
reset_scene()
hero = Hero("emberblade", "m", dict(hair="m_buzz", hairColor="hc_umber"))
setup_render(420, 520, samples=16)
face_stage()
cam = make_camera()
V = hero_views(hero)
h = hero.by["hair"]
paths = [shoot(cam, V["faceside"], os.path.join(WIP, "dbg_h_all.png"))]
for o in hero.meshes:
    if o is not h:
        o.hide_render = True
paths.append(shoot(cam, V["faceside"], os.path.join(WIP, "dbg_h_only.png")))
for o in hero.meshes:
    o.hide_render = False
for m in h.data.materials:
    m.use_backface_culling = False
paths.append(shoot(cam, V["faceside"], os.path.join(WIP, "dbg_h_nocull.png")))
head = hero.by["body_head"]
log("head modifiers", [(m.type, m.show_render) for m in head.modifiers], "keys", len(head.data.shape_keys.key_blocks) if head.data.shape_keys else 0,
    "nonzero", [(b.name, b.value) for b in head.data.shape_keys.key_blocks if abs(b.value) > 1e-6][:5])
log("hair modifiers", [(m.type, m.show_render) for m in h.modifiers], "parent", h.parent.name, "mw", [round(v, 4) for v in h.matrix_world.translation])
log("head mw", [round(v, 4) for v in head.matrix_world.translation], [round(v, 4) for v in head.matrix_world.to_scale()], "hair scale", [round(v, 4) for v in h.matrix_world.to_scale()])
tile(paths, os.path.join(WIP, "dbg_h.jpg"), 3, (420, 520))
