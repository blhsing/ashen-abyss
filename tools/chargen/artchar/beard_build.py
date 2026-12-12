"""beard_build.py [style ids ... | all]: beards of the face library (male head).

A beard is a shell of the head's own faces over the jaw, chin and upper lip, pushed out by the thickness of the style,
with the head's blend shapes for its vertices (so it stays on the skin under every slider), an alpha-scissor strand
texture (the coverage frays the outline into hairs) and neutral grey colour.
-> game/assets/chars/face/beard_<id>.glb (node `beard`, material `hair_beard_<id>`, alphaMode MASK)
   game/assets/chars/face/beardtex_<id>_c.png (RGBA) / _n.jpg / _orm.jpg
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headlib import *
from headlib import _vnormals
from exportlib import *
import texlib as tx
import faceshape as fs
import facepaint_colours as fc

A = args()
SIZE = 1024
# id: (zh-TW, cheeks mm, chin mm, moustache mm, under-jaw mm, cheek line drop mm, chin half width mm (None = whole jaw), long mm, horseshoe)
STYLES = {
    "short": ("短鬚", 1.8, 2.6, 1.8, 1.8, 4.0, None, 0, False),
    "full": ("絡腮鬍", 5.0, 8.5, 3.6, 6.0, 0.0, None, 0, False),
    "long": ("長鬚", 6.0, 11.0, 4.0, 8.0, 0.0, None, 60.0, False),
    "goatee": ("山羊鬍", 0.0, 9.0, 3.4, 5.0, 0.0, 17.0, 14.0, False),
    "circle": ("圈鬍", 0.0, 5.0, 3.2, 3.0, 0.0, 21.0, 0, True),
    "moustache": ("八字鬍", 0.0, 0.0, 4.4, 0.0, 0.0, None, 0, True),
    "chops": ("鬢角鬍", 7.0, 0.0, 3.6, 4.0, 2.0, None, 0, True),
}


def strands(w, h, seed, n=120):
    rng = np.random.RandomState(seed)

    def row(nn):
        a = rng.rand(nn + 1).astype(np.float32)
        x = np.linspace(0, nn, w, endpoint=False)
        i = np.floor(x).astype(int)
        f = x - i
        f = f * f * (3 - 2 * f)
        return a[i] * (1 - f) + a[i + 1] * f
    keys = [0.5 * row(n) + 0.35 * row(n * 3) + 0.15 * row(n // 4 + 2) for _ in range(5)]
    out = np.zeros((h, w), dtype=np.float32)
    for y in range(h):
        s = y / max(1, h - 1) * 4
        i = min(3, int(s))
        f = s - i
        out[y] = keys[i] * (1 - f) + keys[i + 1] * f
    return out


def build(h, sid):
    zh, t_cheek, t_chin, t_must, t_under, drop, chin_w, long_mm, horseshoe = STYLES[sid]
    lm = h.lm
    co = h.co
    nrm = _vnormals(h.obj)[:len(co)]
    x, y, z = np.abs(co[:, 0]), co[:, 1], co[:, 2]
    mc, ls, li, sto, subn, pog, men, gon, ear, eb = lm.mcorner, lm.ls, lm.li, lm.sto, lm.subn, lm.pog, lm.menton, lm.gonion, lm.ear, lm.ear_base
    front = fl.sstep(y, eb[1] + 0.010, eb[1] - 0.008)
    free = fl.sstep(h.bdist, 0.006, 0.016)
    # the cheek line: from above the corner of the mouth up to the side burn in front of the ear
    k = np.clip((x - (mc[0] + 0.006)) / max(1e-6, gon[0] * 0.96 - (mc[0] + 0.006)), 0, 1)
    zc = (mc[2] + 0.009) + ((ear[2] - 0.004) - (mc[2] + 0.009)) * k ** 2.4 - drop * 0.001 * (1 - k)
    # the jaw line: from the bottom of the chin up to the angle of the jaw
    zj = men[2] + (gon[2] - 0.010 - men[2]) * np.clip(x / gon[0], 0, 1) ** 1.6
    below_cheek = fl.sstep(zc - z, -0.002, 0.006)
    m_cheek = below_cheek * fl.sstep(x, mc[0] + 0.003, mc[0] + 0.012) * front * fl.sstep(z, zj - 0.012, zj - 0.002)
    # chin and the front of the jaw under the lower lip
    m_chin = fl.sstep((li[2] - 0.0045) - z, 0.0, 0.006) * front
    if chin_w is not None:
        m_chin = m_chin * fl.sstep(x, chin_w * 0.001 + 0.004, chin_w * 0.001 - 0.004)
    else:
        m_chin = m_chin * fl.sstep(x, mc[0] + 0.016, mc[0] + 0.004)
    # under the jaw (not down the neck)
    under = fl.sstep(nrm[:, 2], 0.25, -0.2) * fl.sstep(y, gon[1] + 0.012, gon[1] - 0.008) * fl.sstep(z, men[2] - 0.030, men[2] - 0.012) *         fl.sstep(z, zj + 0.010, zj + 0.002)
    if chin_w is not None:
        under = under * fl.sstep(x, chin_w * 0.001 + 0.006, chin_w * 0.001 - 0.004)
    # moustache
    m_must = fl.sstep(z, ls[2] + 0.0002, ls[2] + 0.0028) * fl.sstep(z, subn[2] + 0.0015, subn[2] - 0.0015) * fl.sstep(x, mc[0] + 0.011, mc[0] + 0.003) * \
        fl.sstep(y, sto[1] + 0.030, sto[1] + 0.018)
    if horseshoe:        # the ends come down past the corners of the mouth
        m_must = np.maximum(m_must, fl.sstep(x, mc[0] + 0.0005, mc[0] + 0.004) * fl.sstep(x, mc[0] + 0.013, mc[0] + 0.007) *
                            fl.sstep(z, mc[2] - 0.016, mc[2] - 0.008) * fl.sstep(z, ls[2] + 0.004, ls[2] + 0.0005) * front)
    lips = (z < ls[2] + 0.0006) & (z > li[2] - 0.0035) & (x < mc[0] + 0.0025) & (y < sto[1] + 0.03)
    # where moustache, cheek and chin beard meet: beside the corner of the mouth, from the moustache down to the chin
    m_join = np.zeros(len(co))
    if t_cheek > 0 and t_must > 0 and not horseshoe:
        m_join = fl.sstep(x, mc[0] - 0.0015, mc[0] + 0.0035) * fl.sstep(x, mc[0] + 0.024, mc[0] + 0.012) * \
            fl.sstep(z, mc[2] - 0.020, mc[2] - 0.010) * fl.sstep(z, ls[2] + 0.007, ls[2] + 0.002) * front
    T = np.zeros(len(co))
    M = np.zeros(len(co))
    for m_, t_ in ((m_cheek, t_cheek), (m_chin, t_chin), (under, t_under), (m_must, t_must), (m_join, min(t_cheek, t_must))):
        if t_ <= 0:
            continue
        T = np.maximum(T, m_ * t_ * 0.001)
        M = np.maximum(M, m_)
    M = M * free
    M[lips] = 0.0
    T = T * free
    T[lips] = 0.0
    # a little smoothing of mask and thickness over the mesh
    e = mk.mesh_edges(h.obj)
    e = e[(e[:, 0] < len(co)) & (e[:, 1] < len(co))]
    for _ in range(2):
        acc = np.zeros(len(co))
        cnt = np.zeros(len(co))
        for a_, b_ in ((0, 1), (1, 0)):
            np.add.at(acc, e[:, a_], M[e[:, b_]])
            np.add.at(cnt, e[:, a_], 1.0)
        M = 0.5 * M + 0.5 * acc / np.maximum(cnt, 1)
        acc = np.zeros(len(co))
        for a_, b_ in ((0, 1), (1, 0)):
            np.add.at(acc, e[:, a_], T[e[:, b_]])
        T = 0.5 * T + 0.5 * acc / np.maximum(cnt, 1)
    M[lips] = 0.0
    sel = M > 0.02
    faces = [tuple(int(q) for q in t) for t in h.tris if t.max() < len(co) and (sel[t[0]] or sel[t[1]] or sel[t[2]])]
    used = sorted({q for f in faces for q in f})
    remap = {q: i for i, q in enumerate(used)}
    vid = np.array(used, dtype=np.int64)
    off = 0.0005 + T[vid]
    # two layers: the felt shell, and over it a shell that is only strands (its picture is the right half of the atlas);
    # the strands reach past the outline of the felt and stand a little off it
    off2 = off + 0.0010 + 0.30 * T[vid]
    nv1 = len(vid)
    V = np.concatenate([co[vid] + nrm[vid] * off[:, None], co[vid] + nrm[vid] * off2[:, None]], axis=0)
    if long_mm:
        # the long beard hangs from the chin: the under-chin part is drawn down and a little forward (the strands a little further)
        w = fl.sstep(co[vid, 2], pog[2] + 0.010, men[2] - 0.004) * fl.sstep(np.abs(co[vid, 0]), 0.034, 0.012) * fl.sstep(co[vid, 1], pog[1] + 0.045, pog[1] + 0.012) * M[vid]
        for k_, g_ in ((0, 1.0), (1, 1.10)):
            sl = slice(k_ * nv1, (k_ + 1) * nv1)
            V[sl, 2] -= long_mm * 0.001 * w * g_
            V[sl, 1] -= long_mm * 0.00012 * w * g_
            V[sl, 0] *= 1.0 - 0.35 * w
    f1 = [tuple(remap[q] for q in f) for f in faces]
    f2 = [tuple(q + nv1 for q in f) for f in f1]
    m2 = bpy.data.meshes.new("beard")
    m2.from_pydata([tuple(p) for p in V], [], f1 + f2)
    m2.update()
    o = bpy.data.objects.new("beard", m2)
    bpy.context.scene.collection.objects.link(o)
    for p in m2.polygons:
        p.use_smooth = True
    # UV: round the chin (u) and down the face (v): strands hang along v; felt in the left half, strands in the right
    y0 = eb[1] + 0.02
    az = np.arctan2(co[vid, 0], -(co[vid, 1] - y0))
    az_max = max(0.6, float(np.abs(az).max()) * 1.04)
    zmin, zmax = float(V[:, 2].min()) - 0.002, float(co[vid, 2].max()) + 0.002
    u1 = 0.5 + az / az_max * 0.47
    uvv = np.concatenate([np.stack([u1 * 0.5, 0.03 + 0.94 * (V[:nv1, 2] - zmin) / (zmax - zmin)], axis=1),
                          np.stack([0.5 + u1 * 0.5, 0.03 + 0.94 * (V[nv1:, 2] - zmin) / (zmax - zmin)], axis=1)], axis=0)
    lay = m2.uv_layers.new(name="UVMap")
    li_ = np.empty(len(m2.loops), dtype=np.int32)
    m2.loops.foreach_get('vertex_index', li_)
    lay.data.foreach_set('uv', uvv[li_].astype(np.float32).ravel())
    at = m2.attributes.new("bm", 'FLOAT', 'POINT')
    at.data.foreach_set('value', np.concatenate([M[vid], M[vid]]).astype(np.float32))
    W, names = get_weights(h.obj)
    set_weights(o, np.concatenate([W[vid], W[vid]], axis=0), names, 4)
    rebind(o, h.c.arm)
    shapes = {k_: np.concatenate([h.morph[k_][vid], h.morph[k_][vid]], axis=0) for k_ in fs.shape_names(head_only=True)}
    made = add_shapes(o, shapes)
    return o, zh, len(f1) + len(f2), made


def textures(o, sid):
    fin._setup_cycles()
    o.data.materials.clear()
    o.data.materials.append(mats.plain_material())
    mask = np.clip(tx.bake_emit(o, SIZE, ('attr', 'bm'), margin=6)[..., 0], 0, 1)
    ao = np.clip(fin._bake(o, SIZE, 'ao', 16, 0.06)[..., 0], 0, 1)
    H = strands(SIZE, SIZE, 7 + sum(ord(q) for q in sid) % 40, n=260)
    aof = np.where(ao > 0, ao, 1.0)
    grey = (0.44 + 0.42 * H) * (0.58 + 0.42 * mats.blur(aof, 2))
    lin = np.where(grey <= 0.04045, grey / 12.92, ((grey + 0.055) / 1.055) ** 2.4)
    target = ((fc.HAIR_MEAN[0] + 0.055) / 1.055) ** 2.4 * 0.85              # beards read a touch darker than the hair
    vis = mask > 0.5
    lin = np.clip(lin * target / max(float(lin[vis].mean()) if vis.any() else 0.2, 1e-4), 0, 1)
    grey = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    # coverage: solid inside, frayed into strands at the outline
    fray = strands(SIZE, SIZE, 31, n=200)
    sparse = {"short": 0.95, "circle": 0.45, "goatee": 0.30, "moustache": 0.30, "chops": 0.55, "full": 0.18, "long": 0.10}.get(sid, 0.2)
    fine = strands(SIZE, SIZE, 37, n=330)
    # solid inside (bars of skin between bars of beard read as a comb in the game), frayed only along the outline
    # the outline: the coverage is smeared along the strands and cut at a level that changes from strand to strand, so the
    # beard ends in single hairs of uneven length
    mb = mask.copy()
    rv = max(4, SIZE // 46)
    for _ in range(3):
        cs = np.cumsum(np.pad(mb, ((rv + 1, rv), (0, 0)), mode='edge'), axis=0)
        mb = (cs[2 * rv + 1:] - cs[:-(2 * rv + 1)]) / (2 * rv + 1)
    mb = np.minimum(mb, mats.blur(mask, 3) * 1.6)
    one = np.random.RandomState(41).rand(SIZE).astype(np.float32)
    lockr = fray[SIZE // 2]
    lvl = 0.46 + 0.52 * (0.75 * one + 0.25 * lockr - 0.5)
    alpha = np.clip((mb - lvl[None, :]) / 0.03 + 0.5, 0, 1)
    # right half = the strand shell: thin locks with gaps between them, each ending at its own length well outside the felt
    hw = SIZE // 2
    rs = np.random.RandomState(43 + sum(ord(q) for q in sid) % 40)
    # a beard that hangs from the chin is stretched there: finer locks with smaller gaps, or they read as slats
    hangs = sid in ("long", "goatee")
    clump = strands(SIZE, 2, 47, n=430 if hangs else 210)[0]
    clump = (clump - clump.min()) / max(1e-6, float(clump.max() - clump.min()))
    lvl2 = 0.07 + 0.40 * rs.rand(SIZE).astype(np.float32) ** 1.3
    a2 = np.clip((mb - lvl2[None, :]) / 0.03 + 0.5, 0, 1) * (clump > (0.24 if hangs else 0.40))[None, :]
    alpha[:, hw:] = a2[:, hw:]
    lin2 = np.where(grey <= 0.04045, grey / 12.92, ((grey + 0.055) / 1.055) ** 2.4)
    lin2[:, :hw] *= 0.96 if hangs else 0.90                                                    # the felt under the strands a little darker
    lin2[:, hw:] *= 1.0 / max(float(lin2[:, hw:][alpha[:, hw:] > 0.5].mean()) if (alpha[:, hw:] > 0.5).any() else 1.0, 1e-4) * target * 1.06
    lin2 = np.clip(lin2, 0, 1)
    grey = np.where(lin2 <= 0.0031308, lin2 * 12.92, 1.055 * np.power(lin2, 1 / 2.4) - 0.055)
    rgba = np.concatenate([np.stack([grey] * 3, axis=2), alpha[..., None]], axis=2)
    base = os.path.join(FACE, "beardtex_%s" % sid)
    tx.save_png_rgba(rgba, base + "_c.png")
    dh = np.zeros_like(H)
    dh[:, 1:-1] = (H[:, 2:] - H[:, :-2]) * 0.5
    nx = -dh * 2.6
    ln = np.sqrt(nx * nx + 1.0)
    nrm = np.stack([nx / ln * 0.5 + 0.5, np.full_like(nx, 0.5), 1.0 / ln * 0.5 + 0.5], axis=2)
    mats.save_rgb(nrm, base + "_n.jpg", 92)
    mats.save_rgb(np.stack([np.clip(mats.blur(aof, 2), 0, 1), np.clip(0.90 - 0.10 * H, 0.2, 1), np.zeros_like(H)], axis=2), base + "_orm.jpg", 88)
    m = mats.final_material("hair_beard_%s" % sid, None, base + "_orm.jpg", base + "_n.jpg")
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = mats.load_img(base + "_c.png", 'sRGB')
    t.extension = 'EXTEND'
    nt.links.new(t.outputs['Color'], bs.inputs['Base Color'])
    gt = nt.nodes.new('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = 0.5
    nt.links.new(t.outputs['Alpha'], gt.inputs[0])
    nt.links.new(gt.outputs[0], bs.inputs['Alpha'])
    try:
        m.blend_method = 'CLIP'
        m.alpha_threshold = 0.5
    except Exception:
        pass
    o.data.materials.clear()
    o.data.materials.append(m)
    a = o.data.attributes.get("bm")
    if a is not None:
        o.data.attributes.remove(a)


def asset_uri(name):
    n = name.split(".")[0]
    if n.startswith("beardtex_"):
        return "%s.%s" % (n, "png" if n.endswith("_c") else "jpg")
    return None


def main():
    ids = [a for a in A if not a.startswith("--")]
    if not ids or ids == ["all"]:
        ids = list(STYLES.keys())
    h = make_head("male")
    c = h.c
    for o in (c.skin, c.eyes, c.brows, c.ref):
        o.hide_render = True
    h.obj.data.materials.clear()
    h.obj.data.materials.append(mats.plain_material())           # the head occludes the beard in the AO bake
    for sid in ids:
        o, zh, nf, made = build(h, sid)
        textures(o, sid)
        path = os.path.join(FACE, "beard_%s.glb" % sid)
        export_glb_morph(path, [o], c.arm)
        fix_glb(path, extras={"face_asset": "beard", "id": sid, "sex": "m"}, uri_for=asset_uri, mask_materials=("hair_beard",))
        with open(os.path.join(AWORK, "beard_%s.json" % sid), "w", encoding="utf8") as f:
            json.dump(dict(id=sid, zh=zh, triangles=nf, shapes=len(made)), f, ensure_ascii=False, indent=1)
        log("BEARD %s: %d tris, %d shapes" % (sid, nf, len(made)))
        bpy.data.objects.remove(o, do_unlink=True)


main()
