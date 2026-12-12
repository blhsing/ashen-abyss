"""poke_test.py <class> <outfit> [<outfit> ...] [--clips Clip:t,t,t;Clip2:t] [--tabard] [--compare] -- numeric deformation check.

For every pose it counts the vertices that are covered at rest (by another worn piece) but come out in the pose:
  body skin through armour, the inner piece of two overlapping slots through the outer one (pants through boots / chest
  hem, sleeves through gloves ...). "Covered" = at least 4 of 5 rays in a cone round the vertex normal hit the other
  mesh within 6 cm; "out" = at most 1 of them does AND the cover is found within 3 cm behind the vertex. Result: one line per outfit and pose with the worst pairs, and
  _work/poke_<class>.json.  outfit syntax as render_gear.py (t1..t4, base, helm=t1,chest=t3,...).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gearlib import *
import gearfin as gf
from drapefix import VENT_Y
import sexlib
from mathutils.bvhtree import BVHTree

DEFAULT = {
    "melee": "Sword_Regular_A:0.3,0.45,0.55,0.7;Jog_Fwd_Loop:0.0,0.25,0.5,0.75;Sprint_Loop:0.3;Roll:0.45;Sword_Idle:0.5",
    "caster": "Spell_Simple_Shoot:0.3,0.45,0.6;Jog_Fwd_Loop:0.0,0.25,0.5,0.75;Sprint_Loop:0.3;Roll:0.45;Spell_Simple_Idle_Loop:0.5",
    "fist": "Punch_Cross:0.3,0.45,0.6;Punch_Jab:0.45;Jog_Fwd_Loop:0.0,0.25,0.5,0.75;Sprint_Loop:0.3;Roll:0.45;Idle_Loop:0.5",
    "ranged": "Pistol_Shoot:0.3,0.5;Sword_Regular_A:0.45,0.55;Jog_Fwd_Loop:0.0,0.25,0.5,0.75;Sprint_Loop:0.3;Roll:0.45;Pistol_Idle_Loop:0.5",
}
KIND = {"emberblade": "melee", "astromancer": "caster", "hunter": "ranged", "soulbinder": "caster", "wildsoul": "melee",
        "forgebody": "fist", "lampknight": "melee", "pactbinder": "caster"}


def load_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in objs if o.type == 'ARMATURE')
    meshes = [o for o in objs if o.type == 'MESH' and o.parent is arm]
    for o in objs:
        if o is not arm and o not in meshes:
            bpy.data.objects.remove(o, do_unlink=True)
    return arm, meshes


def hides_of(path):
    js, _ = gf.glb_read(path)
    for sc in js.get("scenes", []):
        v = (sc.get("extras") or {}).get("hide_body_regions")
        if v is not None:
            return [s for s in str(v).split(",") if s]
    return []


def parse_outfit(s):
    label = None
    if ":" in s:
        label, s = s.split(":", 1)
    if s == "base":
        return label or "base", {}
    if s in ("t1", "t2", "t3", "t4"):
        return label or s, {sl: s for sl in SLOTS}
    d = {}
    for kv in s.split(","):
        k, v = kv.split("=")
        d[k] = v
    return label or s, d


def posed(o, dg):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get('co', co)
    nr = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get('normal', nr)
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get('vertices', t)
    ev.to_mesh_clear()
    return co.reshape(-1, 3).astype(np.float64), nr.reshape(-1, 3).astype(np.float64), t.reshape(-1, 3)


def hits(co, nr, bvh, dist=0.06):
    out = np.zeros(len(co), dtype=np.int8)
    for i in range(len(co)):
        nn = Vector(nr[i])
        if nn.length < 0.5:
            continue
        p = Vector(co[i]) + nn * 0.0015
        t1 = nn.orthogonal().normalized()
        t2 = nn.cross(t1)
        h = 0
        for d in (nn, nn + t1 * 0.6, nn - t1 * 0.6, nn + t2 * 0.6, nn - t2 * 0.6):
            if bvh.ray_cast(p, d.normalized(), dist)[0] is not None:
                h += 1
        out[i] = h
    return out


def tabard_layers(co, tri):
    """Find the three cloth islands *after* bake and glTF splitting, using
    position welds for connectivity only. Keep original indices for posing."""
    from bodyfit import _islands
    from gearpiece import _weld_map
    wm = _weld_map(co, 2e-5)
    islands = _islands(int(wm.max()) + 1, wm[tri])[wm]
    parts = {}
    for i in np.unique(islands):
        p = co[islands == i]
        lo, hi = p.min(0), p.max(0)
        if lo[2] < 0.65 and hi[2] > 1.35:
            name = "front" if p[:, 1].mean() < 0 else "back"
        elif 0.65 < lo[2] < 0.76 and 1.0 < hi[2] < 1.11 and hi[0] - lo[0] > 0.25:
            name = "mail"
        else:
            continue
        if name in parts:
            raise RuntimeError("ambiguous tabard island: " + name)
        parts[name] = tri[islands[tri[:, 0]] == i]
    if set(parts) != {"front", "back", "mail"}:
        raise RuntimeError("missing tabard island, found " + str(list(parts)))
    return parts


def check_tabard(key, rest_co, posed_co, parts):
    """Triangle intersections inside the chest slot, separate from vertex POKE totals."""
    verts = posed_co.tolist()
    trees = {k: BVHTree.FromPolygons(verts, faces.tolist(), all_triangles=True)
             for k, faces in parts.items()}
    for panel in ("front", "back"):
        pairs = trees["mail"].overlap(trees[panel])
        where = ""
        if pairs:
            p = rest_co[parts["mail"][[i for i, j in pairs]]].mean(1)
            where = " mail rest x %.3f..%.3f z %.3f..%.3f" % (
                p[:, 0].min(), p[:, 0].max(), p[:, 2].min(), p[:, 2].max())
        log("TABARD %s mail/%s intersecting triangle pairs=%d%s" % (key, panel, len(pairs), where))


def pelvis_frame(arm, co):
    """Undo the posed pelvis transform first. World XY is meaningless
    when the character is upside down. Measure about the rest hip axis."""
    bone = arm.pose.bones["pelvis"]
    inv = np.asarray(bone.bone.matrix_local @ bone.matrix.inverted(), dtype=float)
    hips = np.mean([tuple(arm.data.bones[n].head_local) for n in ("thigh_l", "thigh_r")], axis=0)
    return co @ inv[:3, :3].T + inv[:3, 3] - hips


def bowl_stats(rest_co, neutral, posed_co):
    """Track the same vertices in the bottom 12 cm of the chest drape.
    Remove UV duplicates. Keep separate readings for the leg-driven front
    and body-supported rear, since one extreme front corner can mask a fold.
    """
    bottom = rest_co[:, 2].min()
    if bottom >= 0.70:
        return ""
    rim = np.flatnonzero(rest_co[:, 2] <= bottom + 0.120)
    _, ids = np.unique(rest_co[rim].round(5), axis=0, return_index=True)
    rim = rim[ids]
    result = []
    for panel, pick in (("rear", rest_co[rim, 1] > VENT_Y), ("front", rest_co[rim, 1] <= VENT_Y)):
        idx = rim[pick]
        if not len(idx):
            continue
        r0, r1 = (np.linalg.norm(q[idx, :2], axis=1) for q in (neutral, posed_co))
        q0, q1 = np.percentile(r0, 90), np.percentile(r1, 90)
        result.append("%s max=%.0f->%.0fmm p90=%.0f->%.0fmm (%.2fx)" % (
            panel, 1000 * r0.max(), 1000 * r1.max(), 1000 * q0, 1000 * q1, q1 / max(q0, 1e-6)))
    return "  ".join(result)


def published_chest(cls, sex, look, arm):
    """Read-only control for a preview. Never include it in collisions."""
    path = os.path.join(sexlib.GAME_ARMOR, sexlib.piece_id(cls, "chest", look, sex) + ".glb")
    if not os.path.isfile(path):
        log("BOWL published chest unavailable", path)
        return []
    a2, ms = load_glb(path)
    for o in ms:
        rebind(o, arm)
    bpy.data.objects.remove(a2, do_unlink=True)
    return [o for o in ms if not o.name.split(".")[0].endswith("_skin")]


def main():
    sex, a = sexlib.take_sex(args())
    cls = a[0]
    clips = DEFAULT[KIND[cls]]
    global BEHIND, WHERE
    BEHIND = 0.03
    WHERE = "--where" in a           # also print where (rest-pose coordinates) the vertices that came through are
    if WHERE:
        a.remove("--where")
    if "--behind" in a:           # how far behind a vertex its cover may lie to count as "came through" (m): 0.12 finds whole thighs through a tabard
        BEHIND = float(a[a.index("--behind") + 1])
        del a[a.index("--behind"):a.index("--behind") + 2]
    tabard = "--tabard" in a
    if tabard:
        a.remove("--tabard")
    compare = "--compare" in a
    if compare:
        a.remove("--compare")
    outfits = []
    i = 1
    while i < len(a):
        if a[i] == "--clips":
            clips = a[i + 1]
            i += 2
        else:
            outfits.append(parse_outfit(a[i]))
            i += 1
    reset_scene()
    acts = load_actions()
    poses = [(None, 0.0)]
    for part in clips.split(";"):
        nm, ts = part.split(":")
        if nm not in acts:
            log("no clip", nm)
            continue
        poses += [(nm, float(t)) for t in ts.split(",")]
    report = {}
    for label, outfit in outfits:
        if tabard and (cls != "lampknight" or outfit.get("chest") != "t2"):
            raise ValueError("--tabard requires lampknight t2 chest")
        arm, body = load_glb(sexlib.base_path(cls, sex))
        for o in body:
            if o.data.shape_keys is not None:
                o.shape_key_clear()
        layers = []                       # (name, slot or 'body', [objects])
        hidden = set()
        for slot, look in outfit.items():
            path = sexlib.piece_path(cls, slot, look, sex)
            if path is None:
                continue
            a2, ms = load_glb(path)
            skin, gear = [], []
            for o in ms:
                rebind(o, arm)
                (skin if o.name.split(".")[0].endswith("_skin") else gear).append(o)
            bpy.data.objects.remove(a2, do_unlink=True)
            layers.append((slot, gear, skin))
            hidden.update(hides_of(path))
        vis_body = []
        for o in body:
            n = o.name.split(".")[0]
            n = n[5:] if n.startswith("body_") else n
            if any(n.startswith(h) for h in hidden) or n in ("hair", "beard", "brows"):
                continue
            vis_body.append(o)
        inner = [("body", vis_body + [o for _, _, sk in layers for o in sk])] + [(s, g) for s, g, _ in layers]
        outer = [(s, g) for s, g, _ in layers]
        control = []
        if compare and "chest" in outfit:
            control = [("published", published_chest(cls, sex, outfit["chest"], arm))]
        rest = {}
        res = {}
        for (act, t) in poses:
            set_pose(arm, acts[act] if act else None, t)
            dg = bpy.context.evaluated_depsgraph_get()
            data = {}
            for nm, objs in inner + control:
                if (nm, "d") in data or not objs:
                    continue
                cs, ns, ts_, off = [], [], [], 0
                for o in objs:
                    co, nr, tr = posed(o, dg)
                    cs.append(co)
                    ns.append(nr)
                    ts_.append(tr + off)
                    off += len(co)
                data[(nm, "d")] = (np.concatenate(cs), np.concatenate(ns), np.concatenate(ts_))
            bv = {}
            for nm, objs in outer:
                if not objs:
                    continue
                co, nr, tr = data[(nm, "d")]
                bv[nm] = BVHTree.FromPolygons([tuple(map(float, v)) for v in co], [tuple(map(int, f)) for f in tr], all_triangles=True)
            key = "%s@%.2f" % (act or "rest", t)
            if act is None and "boots" in outfit:
                skin = data[("body", "d")][0] if ("body", "d") in data else np.empty((0, 3))
                log("SOLES %s feet_hidden=%s visible_skin_verts_below_50mm=%d" % (
                    label, "feet" in hidden, int((skin[:, 2] < 0.050).sum())))
            if WHERE or compare:
                for name in ("published", "chest"):
                    if (name, "d") not in data:
                        continue
                    co = data[(name, "d")][0]
                    frame = pelvis_frame(arm, co)
                    if act is None:
                        rest[(name, "rim")] = (co.copy(), frame)
                    else:
                        msg = bowl_stats(*rest[(name, "rim")], frame)
                        if msg:
                            log("BOWL %s %s %s %s" % (label, name, key, msg))
            if tabard:
                chest, _, tri = data[("chest", "d")]
                if act is None:
                    chest_rest = chest.copy()
                    cloth = tabard_layers(chest, tri)
                check_tabard(key, chest_rest, chest, cloth)
            worst = []
            for inm, iobjs in inner:
                if not iobjs:
                    continue
                co, nr, _ = data[(inm, "d")]
                for onm in bv:
                    if onm == inm:
                        continue
                    if act is None:
                        rest[(inm, onm)] = hits(co, nr, bv[onm]) >= 4
                        rest[(inm, "co")] = co.copy()
                        continue
                    cov = rest.get((inm, onm))
                    if cov is None or not cov.any():
                        continue
                    idx = np.nonzero(cov)[0]
                    h = hits(co[idx], nr[idx], bv[onm])
                    cand = idx[h <= 1]
                    out = 0
                    if len(cand):
                        # really through: the cover now lies BEHIND the vertex (rays back along the normal hit it close by)
                        thr = hits(co[cand], -nr[cand], bv[onm], BEHIND) >= 3
                        out = int(thr.sum())
                        if out >= 6 and WHERE:
                            rc = rest[(inm, "co")][cand[thr]]
                            log("      where %s>%s %s: rest z %.2f..%.2f (median %.2f)  |x| %.2f..%.2f  y %.2f..%.2f  front %d back %d" % (
                                inm, onm, key, rc[:, 2].min(), rc[:, 2].max(), float(np.median(rc[:, 2])), np.abs(rc[:, 0]).min(),
                                np.abs(rc[:, 0]).max(), rc[:, 1].min(), rc[:, 1].max(), int((rc[:, 1] < 0.02).sum()), int((rc[:, 1] >= 0.02).sum())))
                    if out:
                        worst.append((out, "%s>%s" % (inm, onm), round(100.0 * out / len(idx), 1)))
            if act is not None:
                worst.sort(reverse=True)
                res[key] = worst
                tot = sum(w[0] for w in worst)
                log("%-6s %-26s out=%-5d %s" % (label, key, tot, "  ".join("%s:%d(%.1f%%)" % (w[1], w[0], w[2]) for w in worst[:5])))
        report[label] = {k: [list(w) for w in v] for k, v in res.items()}
        tot = sum(w[0] for v in res.values() for w in v)
        mx = max([sum(w[0] for w in v) for v in res.values()] or [0])
        log("POKE %s%s %s: total %d vertex-poses out, worst pose %d" % (cls, ("_" + sex) if sex else "", label, tot, mx))
        for o in list(bpy.data.objects):
            if o.type in ('MESH', 'ARMATURE'):
                bpy.data.objects.remove(o, do_unlink=True)
    p = os.path.join(WORK, "poke_%s%s.json" % (cls, ("_" + sex) if sex else ""))
    old = {}
    if os.path.isfile(p):
        with open(p) as f:
            old = json.load(f)
    old.update(report)
    with open(p, "w") as f:
        json.dump(old, f, indent=1)


main()
