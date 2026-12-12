"""probe_lm.py: landmark analysis of the stock heads (midline profile, eye lids, lips from the painted texture, widths)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *

for kind in ("male", "female"):
    c = start(kind)
    B = c.B
    head = B.w("Head") > 0.5
    me = c.skin.data
    co = B.co
    nrm = B.nrm
    # ---- uv per vertex (first loop) + source texture colour
    uvl = me.uv_layers[0]
    uv = np.empty(len(me.loops) * 2, dtype=np.float32)
    uvl.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    vi = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', vi)
    vuv = np.zeros((len(co), 2))
    vuv[vi] = uv
    tex = mats.read_img(os.path.join(SRC, "base", fin.SKIN_FILES[kind][0]))[..., :3]
    H, W = tex.shape[:2]
    px = np.clip((vuv[:, 0] * W).astype(int), 0, W - 1)
    py = np.clip((vuv[:, 1] * H).astype(int), 0, H - 1)
    vcol = tex[py, px]
    # ---- uv islands of head faces
    # union-find over loops by (vertex, rounded uv)
    key = {}
    isl_of_face = []
    parent = {}
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for p in me.polygons:
        ks = []
        for li in p.loop_indices:
            k = (int(vi[li]), int(round(uv[li, 0] * 4096)), int(round(uv[li, 1] * 4096)))
            parent.setdefault(k, k)
            ks.append(k)
        for a in ks[1:]:
            ra, rb = find(ks[0]), find(a)
            if ra != rb:
                parent[ra] = rb
        isl_of_face.append(ks[0])
    roots = {}
    for fi, p in enumerate(me.polygons):
        if all(head[v] for v in p.vertices):
            r = find(isl_of_face[fi])
            roots.setdefault(r, []).append(fi)
    log(kind, "head uv islands:", len(roots))
    for r, fl in sorted(roots.items(), key=lambda t: -len(t[1])):
        vs = sorted({v for fi in fl for v in me.polygons[fi].vertices})
        lis = [li for fi in fl for li in me.polygons[fi].loop_indices]
        log("   island faces %4d verts %4d  uv %s..%s  xyz %s..%s" % (len(fl), len(vs), np.round(uv[lis].min(0), 3), np.round(uv[lis].max(0), 3),
            np.round(co[vs].min(0), 3), np.round(co[vs].max(0), 3)))
    # ---- midline profile
    mid = head & (np.abs(co[:, 0]) < 0.0015) & (nrm[:, 1] < 0.2)
    idx = np.nonzero(mid)[0]
    idx = idx[np.argsort(-co[idx, 2])]
    log(kind, "midline front profile (z, y, lipness):")
    for i in idx:
        r, g, b = vcol[i]
        log("    z %.4f  y %.4f   col %.2f %.2f %.2f  n %s" % (co[i, 2], co[i, 1], r, g, b, np.round(nrm[i], 2)))
    # ---- eye lid margin
    e = get_co(c.eyes)
    for s in (1,):
        m = e[:, 0] * s > 0
        ec = e[m].mean(0)
        er = float(np.linalg.norm(e[m] - ec, axis=1).max())
        d = np.linalg.norm(co - ec, axis=1)
        near = head & (d < er + 0.004) & (co[:, 1] < ec[1])
        log(kind, "eye centre", np.round(ec, 4), "radius", round(er, 4), "lid verts", int(near.sum()))
        ii = np.nonzero(near)[0]
        log("   lid x range", np.round(co[ii, 0].min(), 4), np.round(co[ii, 0].max(), 4), "z range", np.round(co[ii, 2].min(), 4), np.round(co[ii, 2].max(), 4))
        # opening: boundary of eyeball visibility -> verts whose distance to the sphere is smallest per angle
        dd = d[ii] - er
        for a in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            dirv = np.array((np.cos(a), 0, np.sin(a)))
            proj = (co[ii] - ec) @ dirv
            perp = np.linalg.norm((co[ii] - ec) - proj[:, None] * dirv - np.array((0, 1, 0)) * (co[ii, 1] - ec[1])[:, None], axis=1)
            cand = ii[(perp < 0.003) & (proj > 0)]
            if len(cand):
                j = cand[np.argmin(np.abs(d[cand] - er))]
                log("   ang %3.0f  nearest-sphere vert %s  d-er %.4f  proj %.4f" % (np.degrees(a), np.round(co[j], 4), d[j] - er, (co[j] - ec) @ dirv))
    # ---- lips by colour
    r, g, b = vcol[:, 0], vcol[:, 1], vcol[:, 2]
    sat = (vcol.max(1) - vcol.min(1)) / np.maximum(vcol.max(1), 1e-4)
    front = head & (co[:, 1] < -0.06) & (co[:, 2] < 1.64) & (co[:, 2] > 1.57) & (np.abs(co[:, 0]) < 0.04)
    log(kind, "front lower-face verts", int(front.sum()), "sat percentiles", np.round(np.percentile(sat[front], [10, 50, 80, 90, 95]), 3),
        "r/g percentiles", np.round(np.percentile((r / np.maximum(g, 1e-3))[front], [10, 50, 80, 90, 95]), 3))
    np.savez(os.path.join(AWORK, "probe_%s.npz" % kind), co=co, nrm=nrm, head=head, vcol=vcol, vuv=vuv, eyes=e, brows=get_co(c.brows))
    # width profile
    log(kind, "width profile (z: max|x| front y<ey+0.05, y at max):")
    lm = face_landmarks(c)
    for z in np.arange(1.55, 1.79, 0.01):
        m = head & (np.abs(co[:, 2] - z) < 0.006) & (co[:, 1] < lm["ey"] + 0.07)
        if m.any():
            j = np.nonzero(m)[0][np.argmax(np.abs(co[m, 0]))]
            log("    z %.2f  w %.4f  y %.4f   front y(min) %.4f" % (z, abs(co[j, 0]), co[j, 1], co[m, 1].min()))
