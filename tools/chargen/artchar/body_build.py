"""body_build.py <class> <m|f> [--preview] [--rebake] [--brow style] [--hair id] [--beard id]

Base body of a class and sex: game/assets/chars/hero_<class>_<sex>_base.glb

  * body, build (body_bulk) and skin weathering of the class: its hero script is run up to finalize() on the stock body
    of the asked sex (the script's own start() is redirected), clothing dropped, linen loincloth (+ chest wrap on the
    female body) as in gear/armor/build_base.py;
  * the skin is baked in the 0.4 atlas layout of that sex (bodyuv.py), WITHOUT hair shadows, and brought to the
    reference skin tone; the head islands are replaced by the painted head layer (facepaint.py), blended into the class
    bake towards the neck border;
  * `body_head` is the morphable head of the sex (headlib.final_head: head + eyeballs, 70 shapes), `body_neck` gets the
    two neck shapes, `brows` is the brow mesh; `hair` / `beard` come from the face library when asked.
The Cycles bake of a body is cached in _work/bodybake_<class>_<sex>.npz (use --rebake to redo it).
"""
import sys, os, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headlib import *
from exportlib import *
import faceshape as fs
import skin_detail as skin
import texlib as tx
from mathutils import kdtree as _kdt

A = args()
CLS, SEX = A[0], A[1]
KIND = SEX_KIND[SEX]
if "--preview" in A:
    fin.PREVIEW = True
    fin.SMP = dict(ao=12, cav=8, mask=4, color=3, orm=2, normal=4)


def opt(name, default=None):
    if name in A:
        i = A.index(name)
        return A[i + 1] if i + 1 < len(A) and not A[i + 1].startswith("--") else True
    return default


# skin weathering and linen of each class (gear/armor/build_base.py BASE + the hero scripts); gain / sat / tint of 0.4 are
# gone: the tone of a hero is a palette entry now
BASE = {
    "emberblade": dict(skin=dict(scars=0.8, grime=1.5, stubble=0.0, age=0.75), linen=(0.27, 0.235, 0.18)),
    "astromancer": dict(skin=dict(scars=0.12, grime=0.9), linen=(0.33, 0.31, 0.28)),
    "hunter": dict(skin=dict(scars=0.45, grime=1.4), linen=(0.20, 0.185, 0.16)),
    "soulbinder": dict(skin=dict(scars=0.35, grime=1.3, age=0.9), linen=(0.25, 0.235, 0.23)),
    "wildsoul": dict(skin=dict(scars=0.7, grime=1.7), linen=(0.25, 0.20, 0.14)),
    "forgebody": dict(skin=dict(scars=0.5, grime=1.2), linen=(0.30, 0.25, 0.19)),
    "lampknight": dict(skin=dict(scars=0.3, grime=1.1), linen=(0.36, 0.325, 0.26)),
    "pactbinder": dict(skin=dict(scars=0.4, grime=1.2), linen=(0.24, 0.215, 0.19)),
}
FEMALE_SOFTER = dict(scars=0.6, grime=0.85, age=0.6)       # the weathering of a class reads a little lighter on the female skin


def capture(cls, kind):
    """gearlib.capture_hero on the stock body of `kind` whatever the hero script asks for"""
    mods = (charlib, kit_cst, kit_mel, kit_twn)
    saved = [m.start for m in mods]
    real = charlib.start

    def forced(_kind="male"):
        return real(kind)
    for m in mods:
        m.start = forced
    try:
        try:
            cap = capture_hero(cls)
        except AssertionError:
            raise
        except Exception as ex:
            # a hero script written for one sex may trip over the other body after the body itself is set up: the body is
            # all that is needed here
            log("hero script of %s stopped on the %s body (%s: %s): using the body as far as it got" % (cls, kind, type(ex).__name__, str(ex)[:120]))
            cap = None
    finally:
        for m, f in zip(mods, saved):
            m.start = f
    return cap


def bake_skin_cached_layout(cid, J, kind, lm, size, look, scar_pts, bu):
    """gearfin.bake_skin_regions with the atlas layout taken from the per-sex cache instead of a fresh pack"""
    base = os.path.join(SRC, "base")
    files = bare_skin_files(kind)
    kw = {k: look[k] for k in ("stubble", "scars", "grime", "pores", "age", "rough_add") if k in look}
    mats.skin_src("__skin", files, "uv_src", lm, male=(kind == "male"), **kw)
    mats.eye_src("__eye", os.path.join(base, "T_Eye_Brown.png"), os.path.join(base, "T_Eye_Normal.png"), "uv_src")
    me = J.data
    for i, m in enumerate(list(me.materials)):
        me.materials[i] = mats.SRCM["__eye"] if (m is not None and m.name.startswith("__tag_eye")) else mats.SRCM["__skin"]
    nscar = fin._heat_attr(J, scar_pts)
    lay = fin._atlas_layer(J)
    vi = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', vi)
    assert len(vi) == len(bu["loop_vert"]) and (vi == bu["loop_vert"]).all(), "skin mesh differs from the cached atlas layout"
    lay.data.foreach_set('uv', bu["uv"].astype(np.float32).ravel())
    # Capture rest positions with the same UVs as the raw bake. No repack.
    cycles = bpy.context.scene.cycles
    samples = cycles.samples
    try:
        pos = tx.bake_emit(J, size, 'pos', margin=4)[..., :3].copy()
    finally:
        cycles.samples = samples
    P = fin._bake_set(J, size, "skin", edge=False)
    log("skin: %d welt points, atlas %d" % (nscar, size))
    return P, pos


def main():
    t0 = time.time()
    cid = "hero_%s_%s_base" % (CLS, SEX)
    spec = BASE[CLS]
    cap = capture(CLS, KIND)
    if cap is None:
        raise SystemExit("could not set the body up")
    c = cap["c"]
    kw = cap["kw"]
    assert c.kind == KIND
    look = dict(spec["skin"])
    if KIND == "female":
        for k, f in FEMALE_SOFTER.items():
            if k in look:
                look[k] = look[k] * f
        look["stubble"] = 0.0
    look.setdefault("stubble", 0.0)                    # stubble is an overlay of the face designer now
    # The class bake keeps age, pores and scars. Leave dirt to the designer
    # overlays, with just a trace of the old class variation in the base.
    look["grime"] *= 0.055
    # ember brands of the forgebody: old burn scars on the naked body (see build_base.py)
    scar_pts = None
    ghosts = []
    if CLS == "forgebody":
        em = [o for o in mk.PARTS if o["cls"] == "emis" and o["owner"] == "body" and o.name.startswith(("scar_", "brand_"))]
        scar_pts = fin._emis_points(em)
        ghosts = em
        for o in ghosts:
            mk.PARTS.remove(o)
    drop_parts()
    c.hide[:] = False
    for o in list(c.hairs):
        bpy.data.objects.remove(o, do_unlink=True)
    c.hairs = []
    # ---- the head of this sex, on this very body (before the skin object is touched)
    h = make_head(KIND, c=c)
    J_head = final_head(h)
    brows = make_brows(h)
    brow_style = str(opt("--brow", "soft" if KIND == "female" else "straight"))
    brows.data.materials.append(brow_material(brow_style, "hair_brow"))
    for o in (J_head, brows):
        o.hide_render = True                            # they take no part in the body bake
    # ---- linen wraps
    lin = spec["linen"]
    mats.cloth("linen", base=tuple(v * 0.78 for v in lin), var=0.45, ash=0.55, ash_h=0.6, folds=0.55, weave=1.6, worn=0.8, tight=True)
    mats.cloth("linen_roll", base=tuple(v * 0.62 for v in lin), var=0.4, ash=0.5, folds=0.2, weave=1.8, worn=0.8, tight=True)
    bb = load_build_base()
    bb.loincloth(c, female=(KIND == "female"))
    if KIND == "female":
        bb.chest_wrap(c)
    report_unweighted()
    # ---- bake
    fin._setup_cycles()
    lm = face_landmarks(c)
    fr, vr = face_regions(c.B, c.skin)
    if c.ref is not None:
        bpy.data.objects.remove(c.ref, do_unlink=True)
        c.ref = None
    if c.brows is not None:
        bpy.data.objects.remove(c.brows, do_unlink=True)
        c.brows = None
    finals = []
    arm = c.arm
    parts = [o for o in mk.PARTS if o["cls"] in fin.BAKED]
    gnames = sorted({o["grp"] for o in parts})
    for o in parts:
        mk.apply_mods(o)
        face_attr_set(o, "grp", gnames.index(o["grp"]))
    Jc, at, fm = bake_parts(cid, parts, "cloth", size_cap=1024)
    res = split_faces(Jc, face_attr_get(Jc, "grp"), {i: n for i, n in enumerate(gnames)}, arm)
    finals += list(res.values())
    # skin: the stock skin (+ its stock eyeballs, which only keep their islands of the layout occupied), 0.4 layout
    face_attr_set(c.skin, "region", fr)
    face_attr_set(c.eyes, "region", SKIN_REGIONS.index("head"))
    objs = [c.skin, c.eyes]
    for i, o in enumerate(objs):
        fin._name_src_uv(o)
        o.data.materials.clear()
        o.data.materials.append(fin._tag_material("__tag_eye" if i > 0 else "__tag_skin"))
        clear_custom_normals(o)
        fin._set_int_attr(o, "own", 0)
    J = fin.join(objs, "J_skin")
    fin._triangulate(J)
    bu = np.load(os.path.join(AWORK, "bodyuv_%s.npz" % KIND))
    size = 1024 if fin.PREVIEW else 2048
    cache = os.path.join(AWORK, "bodybake_%s_%s%s.npz" % (CLS, SEX, "_pv" if fin.PREVIEW else ""))
    P = None
    if os.path.isfile(cache) and "--rebake" not in A:
        with np.load(cache) as data:
            if "skin_revision" in data and int(data["skin_revision"]) == 9:
                P = {k: data[k] for k in ("color", "orm", "normal")}
                pos = data["pos"]
                lay = fin._atlas_layer(J)
                lay.data.foreach_set('uv', bu["uv"].astype(np.float32).ravel())
                log("skin bake reused from", cache)
    if P is None:
        P, pos = bake_skin_cached_layout(cid, J, KIND, lm, size, look, scar_pts, bu)
        np.savez_compressed(cache, color=P["color"], orm=P["orm"], normal=P["normal"], pos=pos, skin_revision=9)
    for o in ghosts:
        bpy.data.objects.remove(o, do_unlink=True)
    # ---- reference tone + the head layer
    L = np.load(os.path.join(AWORK, "headlayer_%s.npz" % SEX))
    med = L["med"].astype(np.float32)
    # Finger roots and middle joints are the warmest areas of the hands.
    joints = np.asarray([tuple(b.head_local) for b in arm.data.bones
                         if any(k in b.name.lower() for k in ("index", "middle", "ring", "pinky", "thumb", "finger"))
                         and abs(b.head_local.x) > 0.5], np.float32)
    if not len(joints):
        log("no finger landmarks for knuckle tint")
    P = {k: np.ascontiguousarray(P[k], dtype=np.float32) for k in ("color", "orm", "normal")}
    chin_z = float(h.lm.menton[2])
    # Log the dark tail before and after processing. This isolates the atlas
    # from stage lighting when reviewing a designer screenshot.
    collar = (np.abs(pos[..., 0]) < 0.22) & (pos[..., 2] > chin_z - 0.13) & (pos[..., 2] < chin_z - 0.012)
    if not collar.any():
        raise ValueError("Empty collar in rest-position bake. Check skin UVs and rest coordinates.")
    raw = np.percentile((P["color"][collar] / med).mean(axis=1), 1)
    raw_ao = np.percentile(P["orm"][collar, 0], 1)
    col = skin.finish_body(P, pos, med, chin_z, joints)
    clean = np.percentile((col[collar] / np.asarray(skin.R0)).mean(axis=1), 1)
    log("R9 collar p01: relative RGB %.3f -> %.3f, AO %.3f -> %.3f, finger joints %d" %
        (raw, clean, raw_ao, np.percentile(P["orm"][collar, 0], 1), len(joints)))
    del pos, collar

    def fit(a):
        if a.shape[0] == size:
            return a
        k = a.shape[0] // size
        return a.reshape(size, k, size, k, -1).mean(axis=(1, 3)).reshape((size, size) + a.shape[2:])
    w = fit(L["w"])[..., None] if L["w"].ndim == 2 else fit(L["w"])
    w = w.reshape(size, size, 1)
    col = col * (1 - w) + fit(L["col"]) * w
    nrm = P["normal"] * (1 - w) + fit(L["nrm"]) * w
    n3 = nrm * 2.0 - 1.0
    n3 /= np.maximum(np.linalg.norm(n3, axis=2, keepdims=True), 1e-6)
    nrm = n3 * 0.5 + 0.5
    orm = P["orm"] * (1 - w) + fit(L["orm"]) * w
    at = fin.Atlas(cid, "skin", dict(color=col.astype(np.float32), orm=orm.astype(np.float32), normal=nrm.astype(np.float32)), 1.0)
    at.save(fin.QUAL[1])
    fm = at.material("skin_" + cid)
    J.data.materials.clear()
    J.data.materials.append(fm)
    res = split_faces(J, face_attr_get(J, "region"), {i: "body_" + n for i, n in enumerate(SKIN_REGIONS)}, arm)
    old_head = res.pop("body_head")
    old_co = get_co(old_head)
    bpy.data.objects.remove(old_head, do_unlink=True)
    finals += list(res.values())
    # ---- neck shapes: radial scale round the neck axis, zero on both borders of the region
    neck = res["body_neck"]
    nco = get_co(neck)
    others = np.concatenate([get_co(o) for n, o in res.items() if n != "body_neck"] + [h.co[h.border]], axis=0)
    kd = _kdt.KDTree(len(others))
    for i, p_ in enumerate(others):
        kd.insert(Vector(p_), i)
    kd.balance()
    on_border = np.array([kd.find(Vector(p_))[2] < 1e-5 for p_ in nco])
    bpts = nco[on_border]
    kd2 = _kdt.KDTree(len(bpts))
    for i, p_ in enumerate(bpts):
        kd2.insert(Vector(p_), i)
    kd2.balance()
    bdist = np.array([kd2.find(Vector(p_))[2] for p_ in nco])
    wb = fl.sstep(bdist, 0.001, 0.016)
    a0 = np.array(arm.data.bones["neck_01"].head_local)
    a1 = np.array(arm.data.bones["Head"].head_local)
    nf = fs.neck_fields(a0, a1, 0, 0)
    made = add_shapes(neck, {k: f(nco, wb) for k, f in nf.items()})
    log("neck: %d verts, %d on its borders, shapes %s, widest change %.1f mm" % (len(nco), int(on_border.sum()), made,
        1000 * max(float(np.abs(f(nco, wb)).max()) for f in nf.values())))
    # ---- head, brows (+ hair, beard from the library)
    J_head.data.materials.clear()
    J_head.data.materials.append(fm)
    J_head.hide_render = False
    brows.hide_render = False
    finals += [J_head, brows]
    for kind_, oid in (("hair", opt("--hair")), ("beard", opt("--beard"))):
        if oid and oid is not True and oid != "none":
            o = append_face_asset(kind_, str(oid), arm)
            if o is not None:
                o.name = kind_
                finals.append(o)
    # ---- export
    tris = 0
    info = dict(id=cid, cls=CLS, sex=SEX, kind=KIND, meshes={}, brow=brow_style)
    for o in finals:
        tok = o.name[5:] if o.name.startswith("body_") else o.name
        keys = o.data.shape_keys
        fin._strip_layers(o)
        me = o.data
        for nm in ("region", "hgrp", "grp", "__grp", "ln", "ovid", "slotf", "stock_vid", "border", "bd", "own", "heat_d"):
            a_ = me.attributes.get(nm)
            if a_ is not None:
                me.attributes.remove(a_)
        fin._prune_groups(o)
        for k in list(o.keys()):
            del o[k]
        o["region"] = tok
        rebind(o, arm)
        o.data.name = o.name
        tc = mk.tri_count(o)
        tris += tc
        co = get_co(o)
        info["meshes"][o.name] = dict(region=tok, triangles=tc, verts=len(co), shapes=(len(keys.key_blocks) - 1 if keys else 0),
                                      materials=[m.name for m in o.data.materials],
                                      bbox=[[round(float(v), 3) for v in co.min(0)], [round(float(v), 3) for v in co.max(0)]])
    for o in list(bpy.data.objects):
        if o is not arm and o not in finals:
            o.hide_render = True
    path = os.path.join(OUT_CHARS, cid + ".glb")
    export_glb_morph(path, finals, arm)
    fix_glb(path, extras={"body_regions": ",".join(sorted(info["meshes"].keys())), "class": CLS, "sex": SEX}, uri_for=face_uri)
    info["triangles"] = tris
    info["size_bytes"] = os.path.getsize(path)
    with open(os.path.join(AWORK, "body_%s_%s.json" % (CLS, SEX)), "w", encoding="utf8") as f:
        json.dump(info, f, indent=1)
    log("EXPORTED %s  tris=%d  size=%.2f MB  time=%.0fs" % (path, tris, info["size_bytes"] / 1e6, time.time() - t0))
    for n, m in sorted(info["meshes"].items()):
        log("   mesh %-16s tris=%-6d verts=%-5d shapes=%-3d mats=%s" % (n, m["triangles"], m["verts"], m["shapes"], m["materials"]))


main()
