"""head_render.py <male|female> <tag> [--stock] [--w key=0.5,key2=-1] [--views front,q,side,low] [--cell 560x700] [--clay]
[--brow style] [--haircol hc_id]: look-dev renders of the head alone (final mesh with shape keys, the head layer over
plain skin) -> Y:\\shots\\chargen\\_wip\\hr_<kind>_<tag>.jpg.   --w takes slider values (-1..1) by key."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headlib import *
import faceshape as fs


def opt(a, name, default=None):
    if name in a:
        i = a.index(name)
        return a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith("--") else True
    return default


def tinted(mat, colour):
    """preview only: multiply the base colour of a material by a colour (what the game's recolour does to grey hair)"""
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    lk = bs.inputs['Base Color'].links
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.blend_type = 'MULTIPLY'
    mx.inputs[0].default_value = 1.0
    k = 1.0 / 0.33                       # linear luminance of the grey hair textures (HAIR_MEAN 0.62 sRGB)
    lin = [((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in colour]
    mx.inputs[7].default_value = (lin[0] * k, lin[1] * k, lin[2] * k, 1.0)
    if lk:
        nt.links.new(lk[0].from_socket, mx.inputs[6])
    nt.links.new(mx.outputs[2], bs.inputs['Base Color'])
    return mat


def slider_weights(sl):
    """{key: -1..1} -> {shape name: 0..1}"""
    w = {}
    for key, neg, pos, *_ in fs.PAIRS:
        v = float(sl.get(key, 0.0))
        if v > 0:
            w["fm_%s_%s" % (key, pos)] = v
        elif v < 0:
            w["fm_%s_%s" % (key, neg)] = -v
    return w


def set_keys(obj, w):
    kb = obj.data.shape_keys.key_blocks if obj.data.shape_keys else []
    for b in kb:
        if b.name != "Basis":
            b.value = float(w.get(b.name, 0.0))


def build_preview(kind, stock=False, clay=False, brow="soft", haircol=(0.15, 0.11, 0.085)):
    h = make_head(kind, base=not stock)
    c = h.c
    for o in (c.skin, c.ref, c.brows, c.eyes):
        o.hide_render = True
    T = os.path.join(AWORK, "tex")
    J = final_head(h)
    if clay:
        J.data.materials.append(clay_material())
    else:
        J.data.materials.append(mats.final_material("skin_preview", os.path.join(T, "preview_%s_c.png" % h.sex), os.path.join(T, "preview_%s_orm.png" % h.sex),
                                                    os.path.join(T, "preview_%s_n.png" % h.sex)))
    B = None
    if brow and not clay:
        B = make_brows(h)
        B.data.materials.append(tinted(brow_material(brow), haircol))
    return h, J, B


if __name__ == "__main__":
    a = args()
    kind, tag = a[0], a[1]
    import facepaint_colours as fc
    hc = fc.colour(str(opt(a, "--haircol", "hc_soot")))
    h, J, B = build_preview(kind, stock="--stock" in a, clay="--clay" in a, brow=str(opt(a, "--brow", "soft" if kind == "female" else "straight")), haircol=hc)
    sl = {}
    for kv in str(opt(a, "--w", "")).split(","):
        if "=" in kv:
            k, v = kv.split("=")
            sl[k] = float(v)
    w = slider_weights(sl)
    set_keys(J, w)
    if B is not None:
        set_keys(B, w)
    cw, ch = (int(q) for q in str(opt(a, "--cell", "560x700")).split("x"))
    setup_render(cw, ch, samples=32)
    face_stage()
    cam = make_camera()
    views = str(opt(a, "--views", "front,q,side,low")).split(",")
    paths = [shoot(cam, v, os.path.join(WIP, "hr_%s_%s_%s.png" % (kind, tag, v))) for v in views]
    tile(paths, os.path.join(WIP, "hr_%s_%s.jpg" % (kind, tag)), len(views), (cw, ch))
