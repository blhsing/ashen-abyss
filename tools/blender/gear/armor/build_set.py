"""build_set.py <class> <look> [--sex m|f] [--preview] [--slots helm,chest] : build the armour pieces of one look of one class.

The body, proportions and source materials come from today's hero script (run up to its finalize); the look is
described by sets_<class>.py: a function t1 / t2 / t3 (and optionally t4x: extra NEW pieces for slots today's hero has
nothing for). Every slot is baked on its own (one atlas per piece, no shading from the other pieces) and exported as
game/assets/gear/armor/arm_<class>_<slot>_<look>.glb. Needs hero_<class>_base.glb.

--sex (character creation 0.5): build the look for the body game/assets/chars/hero_<class>_<sex>_base.glb instead.
The look function then runs TWICE: on the authoring body A (the hero script's) and on the published body B.
  * parts that came out different on B measured the body (shells, skirts, belts, straps, plates lofted through body
    rings): the build on B is used as it is ("native");
  * parts that came out identical were placed with absolute numbers tuned on A (helms, hoods, pauldrons, knee cops,
    ornaments, cloaks): the build on A is carried over to B by bodyfit (one similarity / affine transform for rigid
    parts, free-form for cloth), with A's weights.
A look function can overrule the choice per part with K.fit["<part name>" or "<prefix>*"] = "native" | "free" |
"rigid" | "shift", and can branch on K.sex / K.pick(m=, f=). Output: arm_<class>_<sex>_<slot>_<look>.glb for the new
sex of a class, the legacy name for its original sex (see sexlib.py).
"""
import sys, os, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gearlib import *
from gearpiece import *
from gearkit import *
import sexlib
import bodyfit
import drapefix
import binder


TRI_BUDGET = {"helm": 5200, "chest": 10500, "gloves": 5800, "pants": 5000, "boots": 5200}      # SETS_BRIEF: 1.5-5k, chest up to ~9k


def fit_choice(K, name, same):
    for k, v in K.fit.items():
        if k == name or (k.endswith("*") and name.startswith(k[:-1])):
            return v
    return None if same else "native"


def build_parts(cls, look, sex=None, quiet=False):
    """run the look function(s) -> (ctx whose body the parts fit, Kit, base-body sex or None). mk.PARTS = the parts."""
    cap = capture_hero(cls)
    c = cap["c"]
    drop_parts()
    c.hide[:] = False
    mod = importlib.import_module("sets_" + cls)
    fn = getattr(mod, "t4x" if look == "t4" else look)
    bpath = sexlib.base_path(cls, sex) if sex else None
    legacy = sex is None or (sex == sexlib.CUR_SEX[cls] and os.path.basename(bpath) == "hero_%s_base.glb" % cls)
    if legacy:
        K = Kit(c, cls, look)
        fn(K)
        return c, K, None
    # ---- build on the authoring body A
    KA = Kit(c, cls, look)
    fn(KA)
    partsA = [(o.name, o) for o in mk.PARTS]
    for nm, o in partsA:                 # out of the way: the second build must get the same part names
        o.name = "A__" + nm
    mk.PARTS.clear()
    mk._WCACHE.clear()                   # host weights are cached by object NAME: the second build reuses the names
    # ---- the published body B
    arm_b, base = load_base(cls, sex)
    refB = bodyfit.ref_from_meshes(base, c.arm, "BODY_%s" % sex, label=os.path.basename(bpath))
    c2 = Ctx()
    c2.base = base
    c2.kind = sexlib.SEX_KIND[sex]
    c2.arm, c2.ref, c2.B = c.arm, refB, mk.Body(refB)
    c2.skin = c2.eyes = c2.brows = None
    c2.hairs = [base["hair"]] if "hair" in base else []      # read-only use (a diadem lies on it); never exported from here
    c2.hide = np.zeros(len(c2.B.co), dtype=bool)
    KB = Kit(c2, cls, look, sex=sex, auth=KA)
    KB.seed = CLASSES.index(cls) * 11 + int(look[1]) * 5
    fn(KB)
    partsB = list(mk.PARTS)
    field = bodyfit.Field(c.ref, refB)
    # ---- pair the two builds
    # (a removed object's python wrapper must never be touched again: pair by queues of names, not by sets of objects)
    byA = {}
    for nm, o in partsA:
        byA.setdefault(nm, []).append(o)
    out, stats, eased = [], {}, []
    for b in partsB:
        nm = b.name
        q = byA.get(nm)
        a = q.pop(0) if q else None
        if a is None:
            out.append(b)
            stats.setdefault("native (no twin)", []).append(nm)
            continue
        same = bodyfit.same_geometry(a, b)
        ch = fit_choice(KB, nm, same)
        if ch == "native":
            # how the same part sat on its own body: the yardstick for the build on B (dbg_parts.py prints both)
            ca = get_co(a)
            if len(ca):
                hA, _, _ = bodyfit.Field._signed(field.bvhA, ca)
                b["nativeA_mm"] = round(float(hA.min()) * 1000, 1)
                b["nativeA_in"] = int((hA < -0.0005).sum())
                if "src_vid" not in b.keys() and KB.fit.get(nm) != "asbuilt":      # shells of the skin are exact already
                    e = bodyfit.ease_native(b, field, float(hA.min()))
                    if e > 0.0:
                        b["eased_mm"] = round(e * 1000, 1)
                        eased.append("%s %.0f" % (nm, e * 1000))
            out.append(b)
            bpy.data.objects.remove(a, do_unlink=True)
            stats.setdefault("native", []).append(nm)
        else:
            a["slot"] = b["slot"]
            mode = bodyfit.fit_part(a, field, ch)
            bpy.data.objects.remove(b, do_unlink=True)
            a.name = nm
            out.append(a)
            stats.setdefault(mode, []).append(nm)
    for nm, q in byA.items():
        for a in q:
            log("WARNING part only in the build on the authoring body, dropped:", nm)
            bpy.data.objects.remove(a, do_unlink=True)
    mk.PARTS[:] = out
    if not quiet:
        for k in sorted(stats):
            log("fit %-16s %3d: %s" % (k, len(stats[k]), " ".join(stats[k])))
        if eased:
            log("native parts eased out to their own-body clearance (mm): " + ", ".join(eased))
    c2.field = field
    c2.auth = c
    bust_binder(c2, KB, cls)
    return c2, KB, sex


def bust_binder(c, K, cls):
    """female body: a chest piece that takes the torso over but leaves the bust bare gets a linen binder (binder.py).
    A look function can switch it off with K.fit["bust_binder"] = "none"."""
    if c.kind != "female" or K.fit.get("bust_binder") == "none":
        return None
    parts = [o for o in mk.PARTS if o["slot"] == "chest" and o["cls"] in fin.BAKED]
    nd = binder.need(c.base, parts, K.opts.get("chest", {}))
    if nd is None:
        return None
    b = binder.make(c.B, cls, nd[1], nd[2])
    b["slot"] = "chest"
    log("female body: the chest piece leaves %.0f %% of the bust uncovered -> linen binder added (z %.2f..%.2f, %d verts)" % (
        nd[0] * 100, nd[1], nd[2], len(b.data.vertices)))
    return b


def heal_unweighted():
    """Vertices that ended up without any weight (a strap ring round one leg whose inner side lies nearer to the OTHER
    leg on a body with closer thighs: the transfer keeps only that leg's bones and nothing is left) take the weights of
    the weighted vertices they are connected to. Whatever is still loose afterwards is reported and bound to spine_03."""
    names = [b.name for b in mk.ARM.data.bones]
    for o in mk.PARTS:
        W, _ = get_weights(o, names)
        s = W.sum(1)
        bad = s <= 1e-6
        if not bad.any() or bad.all():
            continue
        W = W.astype(np.float64)
        E = mk.mesh_edges(o)
        n0 = int(bad.sum())
        for _ in range(24):
            if not bad.any() or not len(E):
                break
            sm = mk.laplacian(W, E, 1, 1.0)
            got = bad & (sm.sum(1) > 1e-6)
            if not got.any():
                break
            W[got] = sm[got] / sm[got].sum(1, keepdims=True)
            bad = bad & ~got
        if int(bad.sum()) < n0:
            set_weights(o, W, names, 4)
            log("   %s: %d unweighted vertices took their neighbours' weights" % (o.name, n0 - int(bad.sum())))
    report_unweighted("spine_03")


def main():
    sex, rest = sexlib.take_sex(args())
    a = [x for x in rest if not x.startswith("--")]
    cls, look = a[0], a[1]
    only = None
    if "--slots" in rest:
        only = rest[rest.index("--slots") + 1].split(",")
        a = [x for x in a if x != rest[rest.index("--slots") + 1]]
    if "--preview" in rest:
        fin.PREVIEW = True
        fin.SMP = dict(ao=12, cav=8, mask=4, color=3, orm=2, normal=4)
    t0 = time.time()
    c, K, bsex = build_parts(cls, look, sex)
    heal_unweighted()
    for o in list(mk.PARTS):
        assert "slot" in o.keys(), "part outside a K.slot block: " + o.name
        mk.apply_mods(o)
        co = get_co(o)
        if len(co) == 0 or len(o.data.polygons) == 0:
            log("EMPTY PART dropped:", o["slot"], o.name)
            remove_part(o)
        elif np.abs(co).max() > 2.6 or co[:, 2].min() < -0.2:
            log("WARNING part with far-off vertices:", o.name, np.round(co.min(0), 2), np.round(co.max(0), 2))
    # everything that hangs round the legs gets the same weight field (thighs must not come through, layers keep order)
    # Lapped seams already sampled the field on their own side before Solidify.
    dr = [(o.name, drapefix.fix_part(o, c.ref, roll_fold=K.roll_fold))
          for o in mk.PARTS if not o.get("robe_slits")]
    dr = ["%s %.2f" % (n, ch) for n, ch in dr if ch > 0]
    if dr:
        log("drapes follow the legs: " + ", ".join(dr))
    fin._setup_cycles()
    auth = getattr(c, "auth", c)
    for o in list(auth.hairs) + ([auth.brows] if auth.brows is not None else []):
        o.hide_render = True
    # the body under the clothes shades the bakes (contact shadow, AO): the authoring skin, or the published body
    if bsex is None:
        body_occl = (c.skin, c.eyes)
    else:
        for o in (auth.skin, auth.eyes, auth.ref):
            if o is not None:
                o.hide_render = True
        c.ref.hide_render = False
        body_occl = (c.ref,)
    base = c.base if bsex else load_base(cls, None)[1]
    done = {}
    by_slot = {s: [o for o in mk.PARTS if o["slot"] == s] for s in SLOTS}
    for slot in SLOTS:
        if only and slot not in only:
            continue
        parts = by_slot[slot]
        if not parts:
            continue
        pid = sexlib.piece_id(cls, slot, look, bsex)
        baked = [o for o in parts if o["cls"] in fin.BAKED]
        emis = [o for o in parts if o["cls"] == "emis"]
        others = [o for o in bpy.data.objects if o.type == 'MESH' and o not in parts and o not in body_occl]
        objs = []
        if baked:
            fur = any(mats.SRCINFO.get(o["src"], {}).get("fur") for o in baked)
            dec = K.decimate.get(slot)
            # a body with a denser mesh (the subdivided 0.5 heads) makes denser shells: keep the piece in budget, also
            # when the look asks for a ratio of its own (that one was tuned on the old head)
            nt = sum(mk.tri_count(o) for o in baked)
            if nt * (dec or 1.0) > TRI_BUDGET[slot] * 1.12:
                dec = TRI_BUDGET[slot] / float(nt)
                log("   %s: %d triangles, budget %d -> decimated to %.0f %%" % (pid, nt, TRI_BUDGET[slot], dec * 100))
            has_slits = any(o.get("robe_slits") for o in baked)
            J, at, fm = bake_parts(pid, baked, "gear", size_cap=SIZE_CAP[slot], isolate=others, decimate=dec,
                                   fur_budget=2500 if fur else 0)
            J.name = pid
            if has_slits:
                J["robe_slits"] = True
            objs.append(J)
        if emis:
            E = emis_parts(pid, emis)
            E.name = pid + "_emis"
            objs.append(E)
        hides, sk, rep = hides_and_carry(slot, objs, base, c.arm, **K.opts.get(slot, {}))
        if sk is not None:
            sk.name = pid + "_skin"
            objs.append(sk)
        ent = write_piece(cls, slot, look, objs, c.arm, hides, extra=dict(coverage=rep, atlas=at.size if baked else 0), sex=bsex)
        done[slot] = ent
        for o in objs:
            o.hide_render = True
    log("SET %s %s%s done in %.0fs: %s" % (cls, look, (" [%s]" % bsex) if bsex else "", time.time() - t0,
                                          {s: (e["triangles"], e.get("atlas")) for s, e in done.items()}))


if __name__ == "__main__":
    main()
