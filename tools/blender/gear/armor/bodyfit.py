"""bodyfit -- the body of either sex as a reference body, and the body-to-body fit (CONTRACT §3 of tools/chargen).

Every look (t1..t3 scripts, t4 = today's hero) was authored on ONE body per class: the hero script's body A. Bodies of the
other sex (and re-exported bodies with a new head) are published as hero_<class>_<sex>_base.glb: body B. Both are skinned
to the same skeleton in the same rest pose. This module gives

  ref_from_glb(path, arm)   reference body object of a published .glb (region meshes joined + welded, eyes dropped)
  Field(A, B)               correspondence A -> B (smoothed closest-point flow, limb by limb) = a displacement on A's
                            vertices; .warp(points) moves anything authored round A to the same place round B and keeps
                            its clearance from the skin
  fit_part(o, field)        applies it to a part: free-form for cloth / anything that bends, one similarity / affine
                            transform for rigid plates (helms, pauldrons, knee cops, ornaments) so they stay undistorted
"""
from gearlib import *
from mathutils.bvhtree import BVHTree

SUPER = [("leg_l", ("thigh_l", "calf_l", "foot_l", "ball_l", "ball_leaf_l")),
         ("leg_r", ("thigh_r", "calf_r", "foot_r", "ball_r", "ball_leaf_r")),
         ("arm_l", ("upperarm_l", "lowerarm_l", "hand_l")),
         ("arm_r", ("upperarm_r", "lowerarm_r", "hand_r")),
         ("core", ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01", "Head", "root"))]
FINGERS = ("index_", "middle_", "ring_", "pinky_", "thumb_")


def _super_weights(W, names):
    G = np.zeros((len(W), len(SUPER)), dtype=np.float64)
    for j, n in enumerate(names):
        g = None
        if n.startswith(FINGERS):
            g = 2 if n.endswith("_l") else 3
        else:
            for k, (_, bs) in enumerate(SUPER):
                if n in bs:
                    g = k
                    break
        if g is not None:
            G[:, g] += W[:, j]
    s = G.sum(1, keepdims=True)
    s[s == 0] = 1.0
    return G / s


def _tris(obj):
    me = obj.data
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get('vertices', t)
    return t.reshape(-1, 3)


def _bvh(co, tri):
    return BVHTree.FromPolygons([tuple(map(float, v)) for v in co], [tuple(map(int, f)) for f in tri], all_triangles=True)


class Surf:
    """A body surface for signed-distance queries.

    The side of the skin a point lies on must not depend on how the skin happens to be triangulated. Taking the sign from
    the NEAREST TRIANGLE's normal does: where the nearest feature is an edge or a vertex of a concave crease (neck /
    shoulder, groin, armpit) either neighbouring triangle can be 'nearest', and their normals disagree about a point
    that is clearly outside. Two triangulations of the same body (the hero script's quads, the exported .glb's
    triangles) then give opposite signs for the same point -- which moved plates by up to 30 mm on a body that had not
    changed at all (emberblade m, t4 refit, 2026-11-29). The sign is therefore taken from the angle-weighted vertex
    normals interpolated at the nearest point (the pseudonormal of that feature): independent of the triangulation."""

    def __init__(self, co, tri):
        self.co = np.asarray(co, dtype=np.float64)
        self.tri = np.asarray(tri, dtype=np.int64)
        self.bvh = _bvh(self.co, self.tri)
        a, b, c_ = self.co[self.tri[:, 0]], self.co[self.tri[:, 1]], self.co[self.tri[:, 2]]
        fn = np.cross(b - a, c_ - a)
        fn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-20)

        def ang(u, v):
            u = u / np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-20)
            v = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-20)
            return np.arccos(np.clip((u * v).sum(1), -1.0, 1.0))
        vn = np.zeros_like(self.co)
        for k, (p, q, r) in enumerate(((a, b, c_), (b, c_, a), (c_, a, b))):
            np.add.at(vn, self.tri[:, k], fn * ang(q - p, r - p)[:, None])
        self.vn = vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-20)

    def find_nearest(self, v, *a):
        return self.bvh.find_nearest(v, *a)

    def ray_cast(self, *a):
        return self.bvh.ray_cast(*a)

    def normal_at(self, idx, loc):
        """pseudonormal at the point loc of triangle idx"""
        i, j, k = self.tri[idx]
        a, b, c_ = self.co[i], self.co[j], self.co[k]
        v0, v1, v2 = b - a, c_ - a, np.asarray(loc, dtype=np.float64) - a
        d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-20:
            return self.vn[i]
        v = (d11 * d20 - d01 * d21) / den
        w = (d00 * d21 - d01 * d20) / den
        n = self.vn[i] * (1.0 - v - w) + self.vn[j] * v + self.vn[k] * w
        ln = float(np.linalg.norm(n))
        return n / ln if ln > 1e-9 else self.vn[i]


_SURFS = {}


def surf_of(ref):
    """the Surf of a reference body object (cached by object name)"""
    k = ref.name
    if k not in _SURFS:
        _SURFS[k] = Surf(get_co(ref), _tris(ref))
    return _SURFS[k]


def signed_distance(surf, P):
    """(signed distance: + outside, unit direction away from the surface, closest point) of the points P"""
    return Field._signed(surf, P)


def _islands(nv, tri):
    par = np.arange(nv)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c_ in tri:
        ra, rb, rc = find(a), find(b), find(c_)
        if rb != ra:
            par[rb] = ra
        if rc != ra:
            par[rc] = ra
    return np.array([find(i) for i in range(nv)])


def ref_from_glb(path, arm, name="BODY_NEW", min_area=0.02):
    """-> (reference body object bound to `arm`, armature of the file, {mesh name: object} of the file)"""
    from gearpiece import load_base
    arm_b, meshes = load_base(None, None, path)
    return ref_from_meshes(meshes, arm, name, min_area, os.path.basename(path)), arm_b, meshes


def ref_from_meshes(meshes, arm, name="BODY_NEW", min_area=0.02, label=""):
    """reference body object (bound to `arm`) of an imported base-body file ({mesh name: object}, see
    gearpiece.load_base). The body_* region meshes are joined and welded back into one skin; loose small islands inside
    the head (eyeballs, teeth ...) are dropped so shells, rings and closest-point queries only ever see the skin."""
    cps = []
    for n, o in sorted(meshes.items()):
        o.hide_render = True
        if not n.startswith("body_"):
            continue
        o2 = o.copy()
        o2.data = o.data.copy()
        bpy.context.scene.collection.objects.link(o2)
        if o2.data.shape_keys is not None:
            o2.shape_key_clear()
        o2.data.materials.clear()
        cps.append(o2)
    assert cps, "no body_* meshes in " + label
    J = fin.join(cps, name)
    bm = bmesh.new()
    bm.from_mesh(J.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bm.to_mesh(J.data)
    bm.free()
    J.data.update()
    co = get_co(J)
    tri = _tris(J)
    isl = _islands(len(co), tri)
    ar = 0.5 * np.linalg.norm(np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]]), axis=1)
    tot = {}
    for r, a in zip(isl[tri[:, 0]], ar):
        tot[r] = tot.get(r, 0.0) + float(a)
    small = {r for r, a in tot.items() if a < min_area}
    if small:
        dead = np.isin(isl, list(small))
        bm = bmesh.new()
        bm.from_mesh(J.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(dead)[0]], context='VERTS')
        bm.to_mesh(J.data)
        bm.free()
        J.data.update()
        log("ref body: dropped %d loose islands (%d verts, %.4f m2)" % (len(small), int(dead.sum()), sum(tot[r] for r in small)))
    for a in list(J.data.attributes):
        if a.name.startswith(("TANGENT", "_")) or (a.domain == 'CORNER' and a.data_type == 'FLOAT_VECTOR'):
            try:
                J.data.attributes.remove(a)
            except Exception:
                pass
    clear_custom_normals(J)
    for p in J.data.polygons:
        p.use_smooth = True
    rebind(J, arm)
    J.hide_render = True
    J.data.update()
    log("ref body %s: %d verts, %d faces, bbox %s .. %s" % (label, len(J.data.vertices), len(J.data.polygons),
                                                          np.round(get_co(J).min(0), 3), np.round(get_co(J).max(0), 3)))
    return J


class Field:
    """correspondence of body A (authoring) with body B (target), both in the rest pose of the same skeleton"""

    def __init__(self, A, B, iters=28, quiet=False):
        t0 = time.time()
        names = [b.name for b in mk.ARM.data.bones]
        self.coA = get_co(A).astype(np.float64)
        coB = get_co(B).astype(np.float64)
        triA, triB = _tris(A), _tris(B)
        WA, _ = get_weights(A, names)
        WB, _ = get_weights(B, names)
        gA, gB = _super_weights(WA, names), _super_weights(WB, names)
        self.bvhA = Surf(self.coA, triA)        # (named bvh*: they answer find_nearest like a BVH tree)
        self.bvhB = Surf(coB, triB)
        gb = []
        for k in range(len(SUPER)):
            sel = (gB[triB] > 0.12).any(axis=1)[:, k]
            gb.append(_bvh(coB, triB[sel]) if sel.any() else None)
        allowed = [[k for k in range(len(SUPER)) if gA[i, k] > 0.18 and gb[k] is not None] or [int(np.argmax(gA[i]))] for i in range(len(gA))]
        E = mk.mesh_edges(A)
        X = self.coA.copy()

        def closest(X):
            out = X.copy()
            for i in range(len(X)):
                best, bd = None, 1e9
                v = Vector(X[i])
                for k in allowed[i]:
                    loc, nrm, idx, dist = gb[k].find_nearest(v)
                    if loc is not None and dist < bd:
                        best, bd = loc, dist
                if best is None:
                    loc, nrm, idx, dist = self.bvhB.find_nearest(v)
                    best = loc
                out[i] = best
            return out
        for it in range(iters):
            D = closest(X) - X
            sm = max(1, int(round(10 * (1 - it / max(iters - 1, 1)) ** 1.5)))
            D = mk.laplacian(D, E, sm, 0.5)
            X = X + D * (0.5 if it < iters - 4 else 1.0)
        X = closest(X)
        self.d = X - self.coA
        self.kd = kdtree.KDTree(len(self.coA))
        for i, p in enumerate(self.coA):
            self.kd.insert(Vector(p), i)
        self.kd.balance()
        # coarse samples for points far from the skin (cloaks, hems): one averaged sample per 4 cm cell
        key = np.floor(self.coA / 0.04).astype(np.int64)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        n = int(inv.max()) + 1
        cnt = np.bincount(inv, minlength=n).astype(np.float64)
        self.cco = np.stack([np.bincount(inv, weights=self.coA[:, k], minlength=n) / cnt for k in range(3)], axis=1)
        self.cd = np.stack([np.bincount(inv, weights=self.d[:, k], minlength=n) / cnt for k in range(3)], axis=1)
        self.ckd = kdtree.KDTree(n)
        for i, p in enumerate(self.cco):
            self.ckd.insert(Vector(p), i)
        self.ckd.balance()
        mag = np.linalg.norm(self.d, axis=1)
        self.max = float(mag.max())
        if not quiet:
            log("body fit A->B: %d verts, displacement mean %.1f mm, 95%% %.1f mm, max %.1f mm (%.1fs)" % (
                len(mag), mag.mean() * 1000, np.percentile(mag, 95) * 1000, mag.max() * 1000, time.time() - t0))

    # ---------------------------------------------------------------- evaluation
    def _disp1(self, P):
        out = np.zeros((len(P), 3))
        for i in range(len(P)):
            v = Vector(P[i])
            nb = self.kd.find_n(v, 14)
            d0 = nb[0][2]
            sg = max(0.016, 0.85 * d0)
            w = np.array([math.exp(-0.5 * ((q[2] - d0) / sg) ** 2 - 0.5 * (q[2] / (sg * 2.2)) ** 2) for q in nb])
            f = (self.d[[q[1] for q in nb]] * w[:, None]).sum(0) / w.sum()
            a = float(sstep(d0, 0.035, 0.11))
            if a > 0.0:
                nc = self.ckd.find_n(v, 28)
                c0 = nc[0][2]
                sc = max(0.05, 1.1 * c0)
                wc = np.array([math.exp(-0.5 * ((q[2] - c0) / sc) ** 2) for q in nc])
                g = (self.cd[[q[1] for q in nc]] * wc[:, None]).sum(0) / wc.sum()
                f = f * (1 - a) + g * a
            out[i] = f
        return out

    def disp(self, P, sym=True):
        """displacement of arbitrary rest-space points (N, 3); sym: averaged with the mirror image (bodies are symmetric)"""
        P = np.asarray(P, dtype=np.float64)
        d = self._disp1(P)
        if sym:
            M = np.array((-1.0, 1.0, 1.0))
            d = 0.5 * (d + self._disp1(P * M) * M)
        return d

    @staticmethod
    def _signed(bvh, P):
        """(signed distance: + outside, unit direction away from the surface, closest point)"""
        h = np.zeros(len(P))
        n = np.zeros((len(P), 3))
        q = np.zeros((len(P), 3))
        for i in range(len(P)):
            loc, nrm, idx, dist = bvh.find_nearest(Vector(P[i]))
            if loc is None:
                continue
            v = P[i] - np.array(loc)
            if isinstance(bvh, Surf):
                nrm = bvh.normal_at(idx, loc)             # see Surf: not the nearest triangle's own normal
            s = 1.0 if float(np.dot(v, nrm)) >= 0 else -1.0
            h[i] = s * dist
            n[i] = (v / dist * s) if dist > 1e-6 else np.array(nrm)
            q[i] = loc
        return h, n, q

    def warp(self, P, clear=True, sym=True, edges=None):
        """targets of the points P (authored round A) round B. clear: points close to A's skin keep their exact
        clearance from B's skin (the smooth field alone is a few mm off where the two bodies differ quickly).
        edges: (E, 2) mesh edges of P for a light smoothing of the clearance correction."""
        P = np.asarray(P, dtype=np.float64)
        Q = P + self.disp(P, sym)
        if clear and len(P):
            hA, _, _ = self._signed(self.bvhA, P)
            hB, nB, _ = self._signed(self.bvhB, Q)
            w = np.where(hA > 0, 1.0 - sstep(hA, 0.030, 0.075), 1.0)
            corr = (hA - hB) * w
            if edges is not None and len(edges):
                corr = 0.5 * corr + 0.5 * mk.laplacian(corr[:, None], edges, 2, 0.5)[:, 0]
            Q = Q + nB * corr[:, None]
        return Q


# ---------------------------------------------------------------------------------------------- parts
def rigid_weights(o, tol=0.02):
    """True when every vertex of the part has the same weights (one bone, or a fixed blend like a knee cop)"""
    W, names = get_weights(o)
    if not len(W):
        return True
    s = W.sum(1, keepdims=True)
    s[s == 0] = 1
    W = W / s
    return bool((W.max(0) - W.min(0)).max() < tol)


def _similarity(P, Q, smin=0.80, smax=1.25, rot=True, w=None):
    w = np.ones(len(P)) if w is None else np.asarray(w, float)
    w = w / w.sum()
    cp, cq = (P * w[:, None]).sum(0), (Q * w[:, None]).sum(0)
    X, Y = P - cp, Q - cq
    var = ((X ** 2).sum(1) * w).sum()
    if var < 1e-12:
        return np.eye(3), cq - cp
    if rot and len(P) >= 4:
        H = (X * w[:, None]).T @ Y
        U, S, Vt = np.linalg.svd(H)
        dsg = np.sign(np.linalg.det(Vt.T @ U.T))
        Dm = np.diag([1.0, 1.0, dsg])
        Rm = Vt.T @ Dm @ U.T
        s = float((S * np.diag(Dm)).sum() / var)
    else:
        Rm = np.eye(3)
        s = float(((X * Y).sum(1) * w).sum() / var)
    s = min(max(s, smin), smax)
    A = Rm * s
    return A, cq - A @ cp


def _affine(P, Q, lam=0.15, w=None):
    """least-squares affine P -> Q, pulled towards the similarity solution where the points do not pin it down"""
    A0, b0 = _similarity(P, Q, w=w)
    w = np.ones(len(P)) if w is None else np.asarray(w, float)
    w = w / w.sum()
    cp, cq = (P * w[:, None]).sum(0), (Q * w[:, None]).sum(0)
    X, Y = P - cp, Q - cq
    XtX = (X * w[:, None]).T @ X
    reg = lam * np.trace(XtX) / 3.0 * np.eye(3)
    A = np.linalg.solve(XtX + reg, (X * w[:, None]).T @ Y + reg @ A0.T).T
    sv = np.linalg.svd(A, compute_uv=False)
    if sv.min() < 0.72 or sv.max() > 1.35 or np.linalg.det(A) <= 0:
        return A0, b0
    return A, cq - A @ cp


def fit_points(co, E, field, mode, hA=None, Q=None):
    """targets of one part / island: co (N, 3) authored round A, E its edges (M, 2), mode 'free' | 'rigid' | 'shift'.
    hA / Q: signed distances to A and free-form targets when the caller has them already.
    -> (new positions, mode used, dict(clearA_mm, clearB_mm[, eased_mm]))"""
    info = {}
    co = np.asarray(co, dtype=np.float64)
    if hA is None:
        hA, _, _ = field._signed(field.bvhA, co)
    if Q is None:
        Q = field.warp(co, clear=True, edges=E if mode == "free" else None)
    if mode == "free":
        new = Q
    else:
        # what lies close to the skin decides where a plate sits
        w = 1.0 / (0.012 + np.abs(hA))
        ext = np.sort(co.max(0) - co.min(0))
        if mode == "shift" or len(co) < 4:
            new = co + ((Q - co) * w[:, None]).sum(0) / w.sum()
            mode = "shift"
        elif len(co) >= 16 and ext[2] > 0.10 and ext[0] > 0.30 * ext[2]:
            A, b = _affine(co, Q, w=w)
            new = co @ A.T + b
            mode = "affine"
        else:
            A, b = _similarity(co, Q, rot=ext[2] > 0.05, w=w)
            new = co @ A.T + b
            mode = "simil"
        # one transform cannot follow every bump of the other body: where the plate now comes clearly closer to the
        # skin than it was authored, ease those vertices out (a few mm, smoothed over the plate)
        hB, nB, _ = field._signed(field.bvhB, new)
        want = np.where(hA > 0, hA * 0.80, hA - 0.003)
        lack = np.clip(want - hB, 0.0, 0.03) * (hA < 0.05)
        if lack.max() > 0.002:
            sm = mk.laplacian(lack[:, None], E, 3, 0.5)[:, 0] if len(E) else lack
            lack = np.maximum(lack, sm)
            new = new + nB * lack[:, None]
            info["eased_mm"] = round(float(lack.max()) * 1000, 1)
    hB, _, _ = field._signed(field.bvhB, new)
    info["clearA_mm"] = round(float(hA.min()) * 1000, 1)
    info["clearB_mm"] = round(float(hB.min()) * 1000, 1)
    return new, mode, info


def skin_weights_at(ref, P):
    """skin weights of a reference body at the surface points nearest to P -> (dense (N, bones), bone names)"""
    W, names = mk.src_weights(ref)
    sco = get_co(ref)
    me = ref.data
    out = np.zeros((len(P), len(names)))
    from mathutils import interpolate as mu_interp
    for i in range(len(P)):
        ok, loc, nrm, fi = ref.closest_point_on_mesh(Vector(P[i]))
        if not ok:
            continue
        vids = list(me.polygons[fi].vertices)
        ws = mu_interp.poly_3d_calc([Vector(sco[v]) for v in vids], loc)
        for v, w in zip(vids, ws):
            out[i] += W[v] * w
    s = out.sum(1, keepdims=True)
    s[s == 0] = 1.0
    return out / s, names


def fit_part(o, field, mode=None):
    """move a part authored round body A onto body B (in place; apply BEFORE the part's modifiers are applied so
    thicknesses and bevels stay exact). mode: None = by its weights | 'free' | 'rigid' | 'shift'. Returns the mode used."""
    co = get_co(o).astype(np.float64)
    if not len(co):
        return "empty"
    if mode is None:
        mode = "rigid" if rigid_weights(o) else "free"
    new, mode, info = fit_points(co, mk.mesh_edges(o), field, mode)
    for k, v in info.items():
        o[k] = v
    set_co(o, new)
    o.data.update()
    return mode


def ease_native(o, field, a_min, cap=0.012, most=0.035):
    """safety net for a part built natively on body B: no vertex may sit deeper in B than the deepest vertex of the same
    part sat in its own body A (a_min, metres; capped at `cap` so nothing is inflated). Only the excess is taken out:
    small things (knots, tags, pouches) are shifted as a whole and keep their shape, larger ones are eased vertex by
    vertex, smoothed over the mesh. The gap between the thighs is left alone ('inside' there means 'in the other leg':
    there is no room to move to). Returns the largest correction in metres."""
    co = get_co(o).astype(np.float64)
    if not len(co):
        return 0.0
    target = min(a_min, cap)
    free = ~((np.abs(co[:, 0]) < 0.05) & (co[:, 2] > 0.55) & (co[:, 2] < 0.95))
    worst = 0.0
    small = float(np.linalg.norm(co.max(0) - co.min(0))) < 0.10
    for _ in range(4 if small else 1):
        h, n, _q = Field._signed(field.bvhB, co)
        lack = np.clip(target - h, 0.0, most) * free
        mx = float(lack.max())
        if mx < 0.002:
            break
        worst = max(worst, mx)
        if small:
            sel = lack > 0.0005
            d = (n[sel] * lack[sel, None]).sum(0)
            ln = float(np.linalg.norm(d))
            if ln < 1e-9:
                break
            co = co + d / ln * mx
        else:
            E = mk.mesh_edges(o)
            if len(E):
                lack = np.maximum(lack, mk.laplacian(lack[:, None], E, 2, 0.5)[:, 0])
            co = co + n * lack[:, None]
    if worst > 0.0:
        set_co(o, co)
        o.data.update()
    return worst


def same_geometry(a, b, tol=3e-5):
    """were the two builds of a part (on body A and on body B) the same, i.e. did it NOT adapt to the body?"""
    if len(a.data.vertices) != len(b.data.vertices) or len(a.data.polygons) != len(b.data.polygons):
        return False
    if len(a.data.vertices) == 0:
        return True
    return bool(np.abs(get_co(a) - get_co(b)).max() < tol)
