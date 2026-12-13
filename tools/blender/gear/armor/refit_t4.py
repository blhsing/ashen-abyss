"""refit_t4.py <class> <sex> [--slots helm,chest]: the t4 signature pieces refitted to hero_<class>_<sex>_base.glb.

t4 = today's baked hero cut into five pieces (split_t4.py); those pieces fit the body the hero script was authored on
(body A). For the body of the other sex -- and for a re-exported body with a new head -- every piece is carried over
to the published body B with bodyfit: island by island (an island = one part of the hero), rigid plates get ONE
similarity / affine transform, cloth and anything that bends is moved free-form and keeps its clearance from the skin.
Islands that were skin shells (mail, hose, wraps: they had the skin's own weights) get the NEW skin's weights, all
others keep theirs (same skeleton). UVs are untouched, so the pieces keep using the hero's atlases by reference
(game/assets/chars/hero_<class>_<kind>_*.jpg): no extra texture memory. Shading normals are turned with the surface.
Hides and carried skin are recomputed against body B.

Reads  game/assets/gear/armor/arm_<class>_<slot>_t4.glb (must exist: split_t4.py / build_set.py <class> t4)
Writes arm_<class>_<sex>_<slot>_t4.glb for the new sex of a class; for its original sex (body re-exported with a new
head) the legacy file is REPLACED, after a copy of the first version went to _work/t4_authoring/ (later runs always
start from that copy, so refits never pile up).
"""
import sys, os, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gearlib import *
from gearpiece import *
from gearpiece import _face_verts3, _weld_map
from t4map import T4OPT
import sexlib
import bodyfit
import drapefix
import robeslit
import binder

KEEP = os.path.join(WORK, "t4_authoring")


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


def vnormals(co, tri):
    n = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    out = np.zeros_like(co)
    for k in range(3):
        np.add.at(out, tri[:, k], n)
    return unit(out)


def rotate_like(v, a, b):
    """rotate the vectors v by the smallest rotations that take the unit vectors a to b (row-wise)"""
    k = np.cross(a, b)
    s = np.linalg.norm(k, axis=1, keepdims=True)
    c = (a * b).sum(1, keepdims=True)
    ku = k / np.maximum(s, 1e-12)
    out = v * c + np.cross(ku, v) * s + ku * (ku * v).sum(1, keepdims=True) * (1 - c)
    return np.where(s > 1e-9, out, v)


def refit_object(o, field, refA, refB, label="", slit_robe=False):
    """carry one imported t4 mesh over to body B, in place. Returns a stats dict."""
    me = o.data
    co = get_co(o).astype(np.float64)
    fv = _face_verts3(o)
    wm = _weld_map(co, 2e-5)
    nu = int(wm.max()) + 1
    first = np.zeros(nu, dtype=np.int64)
    first[wm[::-1]] = np.arange(len(wm))[::-1]
    cu = co[first]
    tri = wm[fv]
    tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
    E = np.unique(np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1), axis=0)
    isl = bodyfit._islands(nu, tri)
    names = [b.name for b in mk.ARM.data.bones]
    W, _ = get_weights(o, names)
    W = W.astype(np.float64)
    s = W.sum(1, keepdims=True)
    s[s == 0] = 1.0
    Wu = (W / s)[first]
    N0 = vnormals(cu, tri)
    hA, _, _ = field._signed(field.bvhA, cu)
    Q = field.warp(cu, clear=True, edges=E)
    new = Q.copy()
    WA, _ = bodyfit.skin_weights_at(refA, cu)
    st = dict(islands=0, rigid=0, shell=0, free=0, eased=0.0, verts=nu)
    order = np.argsort(isl, kind="stable")
    bounds = np.nonzero(np.diff(isl[order]))[0] + 1
    emap = -np.ones(nu, dtype=np.int64)
    shell_v = np.zeros(nu, dtype=bool)
    for idx in np.split(order, bounds):
        st["islands"] += 1
        Wi = Wu[idx]
        rigid = bool((Wi.max(0) - Wi.min(0)).max() < 0.02)
        if rigid:
            emap[:] = -1
            emap[idx] = np.arange(len(idx))
            sel = (emap[E[:, 0]] >= 0) & (emap[E[:, 1]] >= 0)
            Ei = emap[E[sel]]
            p, mode, info = bodyfit.fit_points(cu[idx], Ei, field, "rigid", hA=hA[idx], Q=Q[idx])
            new[idx] = p
            st["rigid"] += 1
            st["eased"] = max(st["eased"], info.get("eased_mm", 0.0))
            continue
        # a shell of the skin: lies on it and has (nearly) its weights
        near = float(np.abs(hA[idx]).mean()) < 0.03 and float(np.abs(hA[idx]).max()) < 0.06
        diff = float(np.abs(Wi - WA[idx]).sum(1).mean())
        if near and diff < 0.12:
            shell_v[idx] = True
            st["shell"] += 1
        else:
            st["free"] += 1
    if shell_v.any():
        WB, _ = bodyfit.skin_weights_at(refB, new[shell_v])
        Wu[shell_v] = WB
    # hanging cloth follows the legs of the new body (see drapefix.py)
    fld = drapefix.field_of(refB)
    st["drapes"] = 0
    for idx in np.split(order, bounds):
        if shell_v[idx[0]]:
            continue
        Wd, ch = drapefix.reweigh(new[idx], Wu[idx], names, fld)
        if Wd is not None:
            Wu[idx] = Wd
            st["drapes"] += 1
    if shell_v.any() or st["drapes"]:
        set_weights(o, Wu[wm], names, 4)
    hB, _, _ = field._signed(field.bvhB, new)
    st["clearA_mm"] = round(float(hA.min()) * 1000, 1)
    st["clearB_mm"] = round(float(hB.min()) * 1000, 1)
    st["moved_mm"] = round(float(np.linalg.norm(new - cu, axis=1).max()) * 1000, 1)
    # shading normals follow the surface (hard edges keep their split)
    N1 = vnormals(new, tri)
    cn = corner_normals(o).astype(np.float64)
    vi = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', vi)
    lw = wm[vi]
    cn = unit(rotate_like(cn, N0[lw], N1[lw]))
    set_co(o, new[wm])
    for p in me.polygons:
        p.use_smooth = True
    me.normals_split_custom_set([tuple(map(float, v)) for v in cn])
    me.update()
    # Use welded islands only for classification. Cut the ORIGINAL loops
    # after fitting, so UV splits, material assignments and trim survive.
    if slit_robe:
        selected = np.zeros(nu, dtype=bool)
        for idx in np.split(order, bounds):
            if not shell_v[idx[0]] and robeslit.robe_island(new[idx]):
                selected[idx] = True
        if selected.any():
            lips = robeslit.cut_robe(o, refB, selected[wm[fv]].all(axis=1))
            st["slit_lips"] = sum(lips)
    return st


_KEEP = {}


def purge():
    """drop what the piece just written leaves behind, so the next piece's materials and images keep their names.
    ONLY what was created after the hero capture: the hero toolkit keeps its source materials and scan images in python
    caches with no user, and removing those broke the next mats.cloth() call (the binder of a t4 chest, 2026-11-29)."""
    for key, coll in (("meshes", bpy.data.meshes), ("materials", bpy.data.materials), ("images", bpy.data.images)):
        keep = _KEEP.get(key, set())
        for d in list(coll):
            if d.users == 0 and d.name not in keep and not d.name.startswith(binder.SRC):
                coll.remove(d)


def main():
    a = args()
    cls, sex = a[0], a[1]
    only = a[a.index("--slots") + 1].split(",") if "--slots" in a else None
    cur = sex == sexlib.CUR_SEX[cls]
    bpath = sexlib.base_path(cls, sex)
    assert os.path.isfile(bpath), "no body " + bpath
    if cur and os.path.basename(bpath) == "hero_%s_base.glb" % cls:
        # Even an unchanged authoring body needs the new robe topology.
        robe_slots = ("chest", "pants") if cls == "astromancer" else ()
        only = [s for s in robe_slots if only is None or s in only]
        if not only:
            log("refit_t4 %s %s: the original sex still has the body the pieces were made on: nothing to do" % (cls, sex))
            return
    t0 = time.time()
    cap = capture_hero(cls)
    c = cap["c"]
    drop_parts()
    for key, coll in (("meshes", bpy.data.meshes), ("materials", bpy.data.materials), ("images", bpy.data.images)):
        _KEEP[key] = {d.name for d in coll}          # everything the hero toolkit made: never purged (see purge)
    arm_b, base = load_base(cls, sex)
    refB = bodyfit.ref_from_meshes(base, c.arm, "BODY_%s" % sex, label=os.path.basename(bpath))
    field = bodyfit.Field(c.ref, refB)
    os.makedirs(KEEP, exist_ok=True)
    summary = {}
    for slot in SLOTS:
        if only and slot not in only:
            continue
        legacy = "arm_%s_%s_t4" % (cls, slot)
        src = os.path.join(KEEP, legacy + ".glb")
        if not os.path.isfile(src):
            src = os.path.join(sexlib.GAME_ARMOR, legacy + ".glb")
        if not os.path.isfile(src):
            log("t4 %s %s: no authoring piece (%s.glb): skipped" % (cls, slot, legacy))
            continue
        if cur and not is_test_out() and not os.path.isfile(os.path.join(KEEP, legacy + ".glb")):
            shutil.copy2(src, os.path.join(KEEP, legacy + ".glb"))
            src = os.path.join(KEEP, legacy + ".glb")
            # the piece refers to the hero atlases by relative uri: importing the copy from _work needs them there
        arm_p, ms = import_glb_from(src)
        gear = []
        for n, o in sorted(ms.items()):
            if n.endswith("_skin"):
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            rebind(o, c.arm)
            gear.append(o)
        bpy.data.objects.remove(arm_p, do_unlink=True)
        tot = {}
        slit_robe = cls == "astromancer" and slot in ("chest", "pants")
        for o in gear:
            st = refit_object(o, field, c.ref, refB, slit_robe=slit_robe)
            for k, v in st.items():
                tot[k] = max(tot.get(k, v), v) if k in ("eased", "moved_mm") else (min(tot.get(k, v), v) if k.startswith("clear") else tot.get(k, 0) + v)
        if slit_robe and not tot.get("slit_lips"):
            log("WARNING %s: no closed ankle robe crossing the centre, inspect the source islands" % legacy)
        opt = dict(T4OPT.get((cls, slot), {}))
        opt.pop("cinch", None)
        for i, o in enumerate(gear):
            o.name = legacy if i == 0 else "%s_%d" % (legacy, i)
        if slot == "chest" and sex == "f":
            nd = binder.need(base, gear, opt)
            if nd is not None:
                # the signature look leaves the chest bare: on the female body it gets a linen binder (binder.py),
                # baked into a small atlas of its own (the rest of the piece keeps using the hero's atlases)
                b = binder.make(mk.Body(refB), cls, nd[1], nd[2])
                mk.apply_mods(b)
                fin._setup_cycles()
                refB.hide_render = False
                others = [o for o in bpy.data.objects if o.type == 'MESH' and o is not b and o is not refB]
                J, at, fm = bake_parts(sexlib.piece_id(cls, slot, "t4", sex) + "_binder", [b], "gear", size_cap=512, isolate=others)
                refB.hide_render = True
                if b in mk.PARTS:
                    mk.PARTS.remove(b)
                J.name = legacy + "_binder"
                gear.append(J)
                tot["binder"] = 1
                log("   female body: %s leaves %.0f %% of the bust bare -> linen binder added" % (legacy, nd[0] * 100))
        hides, sk, rep = hides_and_carry(slot, gear, base, c.arm, **opt)
        objs = list(gear)
        if sk is not None:
            sk.name = legacy + "_skin"
            objs.append(sk)
        ent = write_piece(cls, slot, "t4", objs, c.arm, hides, sex=sex,
                          extra=dict(coverage=rep, source="refit of %s.glb to %s" % (legacy, os.path.basename(bpath)), refit=tot))
        log("   refit %s: %d islands (%d rigid, %d skin shells re-weighted, %d free, %d drapes on the leg field), moved up to %.0f mm, clearance %.1f -> %.1f mm, eased %.1f mm" % (
            ent["id"], tot.get("islands", 0), tot.get("rigid", 0), tot.get("shell", 0), tot.get("free", 0), tot.get("drapes", 0), tot.get("moved_mm", 0),
            tot.get("clearA_mm", 0), tot.get("clearB_mm", 0), tot.get("eased", 0)))
        summary[slot] = ent
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        purge()
    log("t4 refit of %s [%s] done in %.0fs: %s" % (cls, sex, time.time() - t0, {s: e["triangles"] for s, e in summary.items()}))


def import_glb_from(src):
    """import a piece -> (armature, {mesh name: object}).
    * When it lies in _work (the kept authoring copy) its texture uris, which are relative to the armour folder, are made
      absolute in a temporary copy NEXT TO IT. Nothing temporary is ever put into game/assets: another agent's
      import.ps1 may be reading that folder at any moment.
    * Blender names an image that comes from an external file after the FILE, not after the glTF image name. The shared
      hero atlases are recognised by their names (EXTH_...) when the piece is written again: without the names put back
      every refitted t4 piece embedded its own copy of the hero's atlases (4-8 MB a piece instead of 0.1-1 MB)."""
    js, binc = glb_read(src)
    want = {}
    for im in js.get("images", []):
        u, nm = im.get("uri"), im.get("name", "")
        if u and nm.startswith((EXT_HERO, EXT_BASE)):
            want[os.path.basename(u).lower()] = nm
    stems = {os.path.splitext(k)[0]: v for k, v in want.items()}
    before = set(bpy.data.images)
    if os.path.normcase(os.path.dirname(src)) == os.path.normcase(sexlib.GAME_ARMOR):
        res = import_glb(src)
    else:
        for im in js.get("images", []):
            u = im.get("uri")
            if u and not os.path.isabs(u) and "://" not in u:
                im["uri"] = os.path.normpath(os.path.join(sexlib.GAME_ARMOR, u)).replace(os.sep, "/")
        tmp = os.path.join(os.path.dirname(src), "_tmp_refit_%d.glb" % os.getpid())
        glb_write(tmp, js, binc)
        try:
            res = import_glb(tmp)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
    for bi in bpy.data.images:
        if bi in before or bi.name.startswith((EXT_HERO, EXT_BASE)):
            continue
        # by file name, or (the importer may pack the picture and drop its path) by the name it gave it: the file stem
        nm = want.get(os.path.basename(bpy.path.abspath(bi.filepath)).lower()) or stems.get(bi.name.split(".")[0].lower())
        if nm:
            bi.name = nm
    return res


main()
