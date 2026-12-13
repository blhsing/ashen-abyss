"""fix_drapes.py <class>|all [--sex m|f] [--looks t1,t2,t3,t4] [--slots chest,pants] [--dry]: thigh-through-tabard fix
for EXISTING pieces, without rebuilding or re-baking them.

For every piece of the class (and sex) the skin weights of its hanging cloth (tabards, aprons, loin flaps, stoles,
sash ends, cloak hems: islands that hang near the legs and follow them clearly less than the skin there, see
drapefix.py) are rewritten in place inside the .glb: only the JOINTS_0 / WEIGHTS_0 data of those vertices changes,
geometry, UVs, normals and the embedded textures stay byte-identical (no JPEG generation loss, same file size).
A copy of each file that gets changed goes to _work/predrape/ first (only once: the first, unpatched version).
New pieces need none of this: Kit.panel and refit_t4.py weight their cloth this way from the start.
"""
import sys, os, shutil, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gearlib import *
from gearfin import glb_read, glb_write
from gearpiece import load_base, is_test_out
import sexlib
import bodyfit
import drapefix
import robeslit

CT = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
KEEP = os.path.join(WORK, "predrape")


def acc_view(js, ai):
    a = js["accessors"][ai]
    bv = js["bufferViews"][a["bufferView"]]
    fmt, sz = CT[a["componentType"]]
    n = NC[a["type"]]
    stride = bv.get("byteStride") or sz * n
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    return a, off, stride, np.dtype("<" + fmt), n


def acc_read(js, binc, ai):
    a, off, stride, dt, n = acc_view(js, ai)
    cnt = a["count"]
    if stride == dt.itemsize * n:
        arr = np.frombuffer(binc, dtype=dt, count=cnt * n, offset=off).reshape(cnt, n).copy()
    else:
        arr = np.stack([np.frombuffer(binc, dtype=dt, count=n, offset=off + i * stride) for i in range(cnt)])
    if a.get("normalized"):
        arr = arr.astype(np.float64) / float(np.iinfo(dt).max)
    return arr


def acc_write(js, binc, ai, arr):
    """binc: bytearray. arr in the accessor's logical values (normalised accessors take floats 0..1)."""
    a, off, stride, dt, n = acc_view(js, ai)
    if a.get("normalized"):
        arr = np.rint(np.clip(arr, 0, 1) * float(np.iinfo(dt).max))
    arr = np.asarray(arr).astype(dt)
    assert arr.shape == (a["count"], n)
    if stride == dt.itemsize * n:
        binc[off:off + arr.nbytes] = arr.tobytes()
    else:
        for i in range(len(arr)):
            binc[off + i * stride:off + i * stride + dt.itemsize * n] = arr[i].tobytes()


def patch_file(path, fld, dry=False):
    """-> (islands fixed, vertices changed, [notes])"""
    js, binc = glb_read(path)
    binc = bytearray(binc)
    if not js.get("skins"):
        return 0, 0, []
    soul_chest = any(meta.get("class") == "soulbinder" and meta.get("slot") == "chest"
                     and meta.get("look") in ("t2", "t3")
                     for meta in (scene.get("extras", {}) for scene in js.get("scenes", [])))
    jn = [js["nodes"][j]["name"] for j in js["skins"][0]["joints"]]
    jcol = {n: i for i, n in enumerate(jn)}
    fixed = changed = 0
    notes = []
    for node in js["nodes"]:
        if "mesh" not in node or node.get("name", "").endswith("_skin"):
            continue
        prims = js["meshes"][node["mesh"]]["primitives"]
        P, J, Wt, T, spans = [], [], [], [], []
        base = 0
        for pr in prims:
            at = pr["attributes"]
            if "JOINTS_0" not in at:
                continue
            p = acc_read(js, binc, at["POSITION"]).astype(np.float64)
            p = np.stack([p[:, 0], -p[:, 2], p[:, 1]], axis=1)          # glTF Y-up -> Blender Z-up
            j = acc_read(js, binc, at["JOINTS_0"]).astype(np.int64)
            w = acc_read(js, binc, at["WEIGHTS_0"]).astype(np.float64)
            idx = acc_read(js, binc, pr["indices"]).reshape(-1, 3).astype(np.int64) if "indices" in pr else np.arange(len(p)).reshape(-1, 3)
            spans.append((pr, base, len(p)))
            P.append(p)
            J.append(j)
            Wt.append(w)
            T.append(idx + base)
            base += len(p)
        if not P:
            continue
        P, J, Wt, T = np.concatenate(P), np.concatenate(J), np.concatenate(Wt), np.concatenate(T)
        W = np.zeros((len(P), len(jn)))
        for k in range(4):
            np.add.at(W, (np.arange(len(P)), J[:, k]), Wt[:, k])
        W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
        key = np.round(P / 2e-5).astype(np.int64)
        _, first, wm = np.unique(key, axis=0, return_index=True, return_inverse=True)
        wm = wm.reshape(-1)
        nu = len(first)
        cu, Wu = P[first], W[first]
        tri = wm[T]
        tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
        E = np.unique(np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1), axis=0)
        isl = bodyfit._islands(nu, tri)
        order = np.argsort(isl, kind="stable")
        bounds = np.nonzero(np.diff(isl[order]))[0] + 1
        Wn = Wu.copy()
        touched = np.zeros(nu, dtype=bool)
        for idx in np.split(order, bounds):
            # Crossing the centreline is intentional on a lapped slit. A
            # position-only resample would pin its lip to the opposite leg.
            if node.get("extras", {}).get("robe_slits"):
                # The Soulbinder vest, apron and stoles end above the ankle
                # classifier. Preserve their shared weights on marked builds.
                z = cu[idx, 2]
                if robeslit.robe_island(cu[idx]) or (soul_chest and z.min() < 0.63 and z.max() > 0.90):
                    continue
            new, deficit = drapefix.reweigh(cu[idx], Wu[idx], jn, fld)
            if new is None:
                continue
            Wn[idx] = new
            touched[idx] = True
            fixed += 1
            c = cu[idx]
            notes.append("%s island %d verts z %.2f..%.2f y %.2f..%.2f change %.2f" % (node.get("name"), len(idx), c[:, 2].min(), c[:, 2].max(),
                                                                                  c[:, 1].min(), c[:, 1].max(), deficit))
        if not touched.any():
            continue
        # back to 4 influences per vertex
        Wv = Wn[wm]
        tv = touched[wm]
        top = np.argsort(-Wv, axis=1)[:, :4]
        tw = np.take_along_axis(Wv, top, axis=1)
        tw = tw / np.maximum(tw.sum(1, keepdims=True), 1e-9)
        top = np.where(tw > 0, top, 0)
        changed += int(tv.sum())
        if dry:
            continue
        for pr, b0, n in spans:
            sl = slice(b0, b0 + n)
            if not tv[sl].any():
                continue
            j_old = acc_read(js, binc, pr["attributes"]["JOINTS_0"]).astype(np.int64)
            w_old = acc_read(js, binc, pr["attributes"]["WEIGHTS_0"]).astype(np.float64)
            m = tv[sl]
            j_old[m] = top[sl][m]
            weights = tw[sl][m]
            acc = js["accessors"][pr["attributes"]["WEIGHTS_0"]]
            if acc.get("normalized"):
                # Allocate integer units by largest remainder. Independent
                # rounding can leave byte/ushort rows one unit short or over.
                limit = np.iinfo(np.dtype(CT[acc["componentType"]][0])).max
                scaled = weights * limit
                units = np.floor(scaled)
                missing = limit - units.sum(axis=1)
                rank = np.argsort(np.argsort(units - scaled, axis=1, kind="stable"), axis=1)
                weights = (units + (rank < missing[:, None])) / limit
            w_old[m] = weights
            acc_write(js, binc, pr["attributes"]["JOINTS_0"], j_old)
            acc_write(js, binc, pr["attributes"]["WEIGHTS_0"], w_old)
    if fixed and not dry:
        if not is_test_out():
            os.makedirs(KEEP, exist_ok=True)
            bk = os.path.join(KEEP, os.path.basename(path))
            if not os.path.isfile(bk):
                shutil.copy2(path, bk)
        js.setdefault("asset", {}).setdefault("extras", {})["drapefix"] = 1
        glb_write(path, js, bytes(binc))
    return fixed, changed, notes


def main():
    sex, a = sexlib.take_sex(args())
    looks = a[a.index("--looks") + 1].split(",") if "--looks" in a else ["t1", "t2", "t3", "t4"]
    slots = a[a.index("--slots") + 1].split(",") if "--slots" in a else list(SLOTS)
    dry = "--dry" in a
    classes = CLASSES if a[0] == "all" else [a[0]]
    reset_scene()
    arm = import_rig()
    mk.begin(arm)
    for cls in classes:
        bpath = sexlib.base_path(cls, sex)
        if not os.path.isfile(bpath):
            log("fix_drapes %s: no body %s" % (cls, bpath))
            continue
        arm_b, base = load_base(cls, sex)
        ref = bodyfit.ref_from_meshes(base, arm, "BODY_%s_%s" % (cls, sex or "x"), label=os.path.basename(bpath))
        fld = drapefix.DrapeField(ref)
        tot = [0, 0, 0]
        for look in looks:
            for slot in slots:
                src = sexlib.piece_path(cls, slot, look, sex)
                if src is None:
                    continue
                path = src
                if is_test_out() and os.path.normcase(os.path.dirname(src)) != os.path.normcase(sexlib.armor_dir()):
                    path = os.path.join(sexlib.armor_dir(), os.path.basename(src))      # test: work on a copy
                    os.makedirs(sexlib.armor_dir(), exist_ok=True)
                    shutil.copy2(src, path)
                    relink_test_copy(path, src)
                f, ch, notes = patch_file(path, fld, dry)
                tot[0] += 1
                tot[1] += f
                tot[2] += ch
                for n in notes:
                    log("   %s %s" % (os.path.basename(path), n))
        log("DRAPES %s%s: %d pieces looked at, %d islands re-weighted, %d vertices%s" % (cls, (" [%s]" % sex) if sex else "", tot[0], tot[1], tot[2],
                                                                                  " (dry run)" if dry else ""))
        for o in list(base.values()) + [ref, arm_b]:
            bpy.data.objects.remove(o, do_unlink=True)


def relink_test_copy(path, src):
    """a test copy lives in another folder: point its relative texture uris back at the original folder"""
    js, binc = glb_read(path)
    hit = False
    for im in js.get("images", []):
        u = im.get("uri")
        if u and not os.path.isabs(u) and "://" not in u:
            im["uri"] = os.path.normpath(os.path.join(os.path.dirname(src), u)).replace(os.sep, "/")
            hit = True
    if hit:
        glb_write(path, js, binc)


main()
