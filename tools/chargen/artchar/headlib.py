"""headlib -- the morphable head of character creation 0.5 (ART-CHAR).

One head per sex, cut from the stock Quaternius body at the same border as the `head` body region, Loop-subdivided
(border ring untouched, so it still closes against `body_neck` of every body of that sex), reshaped into the pretty
neutral face and given the `fm_<feature>_<pole>` blend shapes. All shape changes are smooth displacement FIELDS over
space, driven by a small set of face landmarks; they can be evaluated at any point, so beards and eyeballs follow the
skin exactly.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *
from mathutils import kdtree as _kd

# ---------------------------------------------------------------------------------------------- stock landmarks
# rest space of the UAL rig, metres; x > 0 = the character's left; the face looks along -y; z up.
# Side landmarks are given for x > 0 and mirrored. Measured on the stock meshes (probe_lm.py / an_lm.py).
LM0 = {
    "male": dict(
        eye=(0.0338, -0.0884, 1.6675), er=0.0150,
        can_in=(0.0195, -0.1010, 1.6687), can_out=(0.0495, -0.0977, 1.6700), lid_top=(0.0325, -0.1069, 1.6745), lid_bot=(0.0318, -0.1030, 1.6545),
        brow_in=(0.012, -0.1165, 1.6755), brow_mid=(0.035, -0.1110, 1.6795), brow_out=(0.058, -0.0990, 1.6775),
        glab=(0.0, -0.1172, 1.683), nasion=(0.0, -0.1144, 1.6657), tip=(0.0, -0.1383, 1.6257), subn=(0.0, -0.1165, 1.6095),
        alar=(0.0175, -0.1090, 1.6150),
        ls=(0.0, -0.1189, 1.5992), sto=(0.0, -0.1150, 1.5930), li=(0.0, -0.1139, 1.5818), mcorner=(0.0260, -0.0980, 1.5925),
        pog=(0.0, -0.1110, 1.5620), menton=(0.0, -0.0950, 1.5450),
        gonion=(0.0640, -0.0450, 1.5950), zyg=(0.0660, -0.0700, 1.6480), cheek=(0.0480, -0.0900, 1.6200),
        ear=(0.0820, -0.0100, 1.6560), ear_base=(0.0740, -0.0280, 1.6560), ear_top=(0.0835, -0.0060, 1.6850),
        fore=(0.0, -0.1125, 1.7156), temple=(0.0660, -0.0600, 1.7000)),
    "female": dict(
        eye=(0.0345, -0.0751, 1.6751), er=0.0163,
        can_in=(0.0194, -0.0877, 1.6766), can_out=(0.0520, -0.0790, 1.6770), lid_top=(0.0337, -0.0946, 1.6850), lid_bot=(0.0330, -0.0912, 1.6620),
        brow_in=(0.014, -0.1066, 1.6835), brow_mid=(0.036, -0.1000, 1.6895), brow_out=(0.058, -0.0830, 1.6865),
        glab=(0.0, -0.1068, 1.6872), nasion=(0.0, -0.1049, 1.6731), tip=(0.0, -0.1286, 1.6353), subn=(0.0, -0.1095, 1.6200),
        alar=(0.0160, -0.1000, 1.6240),
        ls=(0.0, -0.1136, 1.6101), sto=(0.0, -0.1090, 1.6005), li=(0.0, -0.1067, 1.5890), mcorner=(0.0254, -0.0914, 1.6018),
        pog=(0.0, -0.1020, 1.5710), menton=(0.0, -0.0850, 1.5530),
        gonion=(0.0590, -0.0350, 1.6000), zyg=(0.0640, -0.0600, 1.6520), cheek=(0.0460, -0.0800, 1.6280),
        ear=(0.0800, 0.0080, 1.6660), ear_base=(0.0720, -0.0110, 1.6660), ear_top=(0.0825, 0.0110, 1.6900),
        fore=(0.0, -0.1053, 1.7120), temple=(0.0650, -0.0450, 1.7050)),
}


class LMK(dict):
    """landmarks as numpy vectors with attribute access"""
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)


def landmarks(kind):
    return LMK({k: (np.array(v, dtype=np.float64) if not np.isscalar(v) else float(v)) for k, v in LM0[kind].items()})


import fields as fl


# ---------------------------------------------------------------------------------------------- head mesh
def _loop_positions(co, tris, fixed):
    """Loop-subdivision positions for a triangle mesh: (new positions of the old vertices, {edge (a, b) a < b: position
    of its new vertex}). `fixed` (bool per vertex) are kept; edges between two faces use the 3/8 3/8 1/8 1/8 rule,
    boundary edges their midpoint."""
    n = len(co)
    nb = [set() for _ in range(n)]
    opp = {}
    for a, b, c in tris:
        for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
            nb[u].add(v)
            nb[v].add(u)
            opp.setdefault((min(u, v), max(u, v)), []).append(w)
    bedge = [e for e, o in opp.items() if len(o) == 1]
    bvert = np.zeros(n, dtype=bool)
    bnb = {}
    for a, b in bedge:
        bvert[a] = bvert[b] = True
        bnb.setdefault(a, []).append(b)
        bnb.setdefault(b, []).append(a)
    newv = co.copy()
    for i in range(n):
        if fixed[i] or not nb[i]:
            continue
        if bvert[i]:
            bn = bnb.get(i, [])
            if len(bn) == 2:
                newv[i] = 0.75 * co[i] + 0.125 * (co[bn[0]] + co[bn[1]])
            continue
        k = len(nb[i])
        beta = (5.0 / 8.0 - (3.0 / 8.0 + 0.25 * math.cos(2 * math.pi / k)) ** 2) / k
        newv[i] = (1 - k * beta) * co[i] + beta * co[list(nb[i])].sum(0)
    edge_pos = {}
    for (a, b), o in opp.items():
        if len(o) == 2:
            edge_pos[(a, b)] = 0.375 * (co[a] + co[b]) + 0.125 * (co[o[0]] + co[o[1]])
        else:
            edge_pos[(a, b)] = 0.5 * (co[a] + co[b])
    return newv, edge_pos


class Head:
    """The head of one sex: stock body context `c`, the head mesh object `obj` (subdivided, bound to the rig), the
    eyeball object `eyes`, landmarks, border data."""

    def __init__(self, kind, subdiv=True, c=None):
        self.kind = kind
        self.sex = KIND_SEX[kind]
        if c is None:
            c = start(kind)
        assert c.kind == kind
        self.c = c
        B = c.B
        fr, vr = face_regions(B, c.skin)
        hid = SKIN_REGIONS.index("head")
        self.stock_face_head = fr == hid
        me0 = c.skin.data
        # border vertices of the head region in the stock mesh (shared with faces of another region)
        in_head = np.zeros(len(B.co), dtype=bool)
        in_other = np.zeros(len(B.co), dtype=bool)
        for p in me0.polygons:
            if fr[p.index] == hid:
                in_head[list(p.vertices)] = True
            else:
                in_other[list(p.vertices)] = True
        border0 = in_head & in_other
        # UV layers: 'uv_src' (the painted Quaternius layout) + 'uv_body' (the body skin atlas of this sex, bodyuv.py)
        fin._name_src_uv(c.skin)
        fin._name_src_uv(c.eyes)
        bu = np.load(os.path.join(AWORK, "bodyuv_%s.npz" % kind))
        nl = len(me0.loops)
        lv = np.empty(nl, dtype=np.int32)
        me0.loops.foreach_get('vertex_index', lv)
        assert int(bu["nskin_loops"]) == nl and (bu["loop_vert"][:nl] == lv).all(), "bodyuv cache does not fit the stock mesh"
        lay = me0.uv_layers.new(name="uv_body")
        lay.data.foreach_set('uv', bu["uv"][:nl].astype(np.float32).ravel())
        self.eye_uv_body = bu["uv"][nl:]
        # head object = the head faces of the skin
        H = c.skin.copy()
        H.data = c.skin.data.copy()
        H.name = "body_head"
        bpy.context.scene.collection.objects.link(H)
        me = H.data
        a = me.attributes.new("stock_vid", 'INT', 'POINT')
        a.data.foreach_set('value', np.arange(len(me.vertices), dtype=np.int32))
        a = me.attributes.new("border", 'INT', 'POINT')
        a.data.foreach_set('value', border0.astype(np.int32))
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        dead = [f for f in bm.faces if fr[f.index] != hid]
        bmesh.ops.delete(bm, geom=dead, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bm.to_mesh(me)
        bm.free()
        me.update()
        rebind(H, c.arm)
        clear_custom_normals(H)
        self.obj = H
        self.n_stock = len(me.vertices)
        if subdiv:
            self._subdivide()
        self.refresh()
        # the head's own eyeballs (the stock pair of the context stays as it is: the body bake needs it for the layout)
        E = c.eyes.copy()
        E.data = c.eyes.data.copy()
        E.name = "head_eyes"
        bpy.context.scene.collection.objects.link(E)
        rebind(E, c.arm)
        self.eyes = E
        self.eco = get_co(E)
        self.lm = landmarks(kind)
        log("head %s: %d verts, %d tris, %d border verts, eyes %d verts" % (kind, len(self.co), len(self.tris), int(self.border.sum()), len(self.eco)))

    def refresh(self):
        me = self.obj.data
        self.co = get_co(self.obj)
        n = len(me.vertices)
        v = np.zeros(n, dtype=np.int32)
        me.attributes["border"].data.foreach_get('value', v)
        self.border = v.astype(bool)
        sv = np.zeros(n, dtype=np.int32)
        me.attributes["stock_vid"].data.foreach_get('value', sv)
        self.stock_vid = sv            # valid for the vertices that existed in the stock mesh (the first n_stock)
        t = np.empty(len(me.polygons) * 3, dtype=np.int32)
        assert all(len(p.vertices) == 3 for p in me.polygons)
        me.polygons.foreach_get('vertices', t)
        self.tris = t.reshape(-1, 3)
        # distance of every vertex to the border ring
        bi = np.nonzero(self.border)[0]
        kd = _kd.KDTree(len(bi))
        for j, i in enumerate(bi):
            kd.insert(Vector(self.co[i]), j)
        kd.balance()
        self.bdist = np.array([kd.find(Vector(p))[2] for p in self.co])
        self._kd = None

    def _subdivide(self):
        H = self.obj
        me = H.data
        co = get_co(H)
        n0 = len(co)
        t = np.empty(len(me.polygons) * 3, dtype=np.int32)
        me.polygons.foreach_get('vertices', t)
        tris = t.reshape(-1, 3)
        bflag = np.zeros(n0, dtype=np.int32)
        me.attributes["border"].data.foreach_get('value', bflag)
        fixed = bflag.astype(bool)
        newv, edge_pos = _loop_positions(co, [tuple(int(q) for q in r) for r in tris], fixed)
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        # region border edges (boundary edges whose two ends are border vertices) are not split
        split = [e for e in bm.edges if not (e.is_boundary and fixed[e.verts[0].index] and fixed[e.verts[1].index])]
        keep_n = len(bm.edges) - len(split)
        bmesh.ops.subdivide_edges(bm, edges=split, cuts=1, use_grid_fill=True, smooth=0.0)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        bm.verts.index_update()
        bm.to_mesh(me)
        bm.free()
        me.update()
        co2 = get_co(H)
        assert len(co2) >= n0 and np.abs(co2[:n0] - co).max() < 1e-6, "subdivide reordered the old vertices"
        # new vertices sit on old edge midpoints -> look their Loop position up
        keys = list(edge_pos.keys())
        mids = np.array([0.5 * (co[a] + co[b]) for a, b in keys])
        kd = _kd.KDTree(len(mids))
        for j, p in enumerate(mids):
            kd.insert(Vector(p), j)
        kd.balance()
        out = co2.copy()
        out[:n0] = newv
        bad = 0
        nb = np.zeros(len(co2), dtype=np.int32)
        nb[:n0] = bflag
        for i in range(n0, len(co2)):
            _, j, d = kd.find(Vector(co2[i]))
            if d > 1e-5:
                bad += 1
                continue
            out[i] = edge_pos[keys[j]]
        set_co(H, out)
        me.attributes["border"].data.foreach_set('value', nb)
        clear_custom_normals(H)
        log("subdivided head: %d -> %d verts, %d tris, %d border edges kept, %d unmatched new verts" % (n0, len(co2), len(me.polygons), keep_n, bad))

    # -------------------------------------------------------------------------- masks
    def free(self, P=None, near=0.004, far=0.022):
        """0 on the border ring -> 1 inside the head (smooth); for arbitrary points the nearest head vertex decides"""
        if P is None:
            return fl.sstep(self.bdist, near, far)
        if self._kd is None:
            self._kd = _kd.KDTree(len(self.co))
            for i, p in enumerate(self.co):
                self._kd.insert(Vector(p), i)
            self._kd.balance()
        idx = np.array([self._kd.find(Vector(p))[1] for p in P])
        return fl.sstep(self.bdist[idx], near, far)

    # -------------------------------------------------------------------------- atlas
    def _loops(self, layer):
        me = self.obj.data
        uv = np.empty(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers[layer].data.foreach_get('uv', uv)
        return uv.reshape(-1, 2).astype(np.float64)

    def use_body_uv(self):
        """the head is textured through the body skin atlas of its sex: layer 'uv_body' becomes the render layer"""
        for o in (self.obj, self.eyes):
            me = o.data
            me.uv_layers.active = me.uv_layers["uv_body"]
            me.uv_layers["uv_body"].active_render = True

    def eye_uv(self, theta_max=68.0):
        """eyeballs: each keeps its island of the body atlas, laid out afresh inside it: the pole of the eye (looking
        straight ahead, -y) is the centre of the island, the radius is the angle from the pole (theta_max at the rim,
        clamped beyond: only the front of the ball is ever seen). Both eyes the same way round (not mirrored)."""
        me = self.eyes.data
        if "uv_body" in me.uv_layers:
            me.uv_layers.remove(me.uv_layers["uv_body"])
        lay = me.uv_layers.new(name="uv_body")
        vi = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get('vertex_index', vi)
        old = np.asarray(self.eye_uv_body, dtype=np.float64)
        assert len(old) == len(vi), "eye loops differ from the cached body atlas"
        co = self.eco
        uv = np.zeros((len(vi), 2))
        theta = np.zeros(len(co))
        self.eye_islands = {}
        # islands of the old layout (each ball has a front and a back island): union-find over (vertex, uv)
        parent = {}

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        lkey = []
        for li in range(len(vi)):
            k = (int(vi[li]), int(round(old[li, 0] * 16384)), int(round(old[li, 1] * 16384)))
            parent.setdefault(k, k)
            lkey.append(k)
        for p_ in me.polygons:
            ls_ = list(p_.loop_indices)
            for a_ in ls_[1:]:
                ra, rb = find(lkey[ls_[0]]), find(lkey[a_])
                if ra != rb:
                    parent[ra] = rb
        root = np.array([hash(find(k)) for k in lkey])
        for s in (1.0, -1.0):
            m = co[:, 0] * s > 0
            lm_ = m[vi]
            # the island that holds the pole of this eye (the most forward vertex)
            pole = int(np.nonzero(m)[0][np.argmin(co[m, 1])])
            pr = root[np.nonzero(vi == pole)[0][0]]
            isl = lm_ & (root == pr)
            c0 = (old[isl].max(0) + old[isl].min(0)) / 2
            rad = float((old[isl].max(0) - old[isl].min(0)).min() / 2) * 0.985
            cen = (co[m].max(0) + co[m].min(0)) / 2
            d = co - cen
            d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
            th = np.degrees(np.arccos(np.clip(-d[:, 1], -1, 1)))
            rho = np.where(th <= theta_max, th / theta_max, 1.0 + 0.03 * np.clip((th - theta_max) / (100.0 - theta_max), 0, 1)) / 1.03
            lat = np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-9)
            uu = c0[0] + rad * rho * d[:, 0] / lat
            vv = c0[1] + rad * rho * d[:, 2] / lat
            theta[m] = th[m]
            uv[lm_, 0] = uu[vi[lm_]]
            uv[lm_, 1] = vv[vi[lm_]]
            self.eye_islands["l" if s > 0 else "r"] = dict(c=[float(c0[0]), float(c0[1])], r=rad / 1.03, theta_max=theta_max)
        lay.data.foreach_set('uv', uv.astype(np.float32).ravel())
        me.uv_layers.active = lay
        lay.active_render = True
        # the back of the ball is never seen (and would fold over the front in this layout): only the front cap stays
        bm = bmesh.new()
        bm.from_mesh(me)
        dead = [f for f in bm.faces if all(theta[v.index] > 96.0 for v in f.verts)]
        bmesh.ops.delete(bm, geom=dead, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bm.to_mesh(me)
        bm.free()
        me.update()
        self.eco = get_co(self.eyes)

    # -------------------------------------------------------------------------- shape
    def apply_base(self, weights, extra=None):
        """stock -> the pretty neutral: stock + sum(weight * field(stock)) (+ extra field); landmarks follow"""
        import faceshape as fs
        lm = self.lm
        M0 = fs.morph_fields(lm)

        def base(P):
            D = np.zeros_like(P)
            for k, w in weights.items():
                D += M0[k](P) * w
            if extra is not None:
                D += extra(P, lm)
            return D
        self.co_stock = self.co.copy()
        D = base(self.co) * self.free()[:, None]
        set_co(self.obj, self.co + D)
        # eyeballs
        De = np.zeros_like(self.eco)
        for k, w in weights.items():
            De += fs.eye_field(k, M0[k], lm)(self.eco) * w
        if extra is not None:
            for s in (1.0, -1.0):
                Fs = fs._pole(lm) * fl.vec(s, 1, 1)
                De[self.eco[:, 0] * s > 0] += extra(Fs[None, :], lm)[0]
        self.eco = self.eco + De
        set_co(self.eyes, self.eco)
        # landmarks
        new = LMK()
        ksz = 1.0 + weights.get("fm_eye_size_big", 0.0) * 0.15 - weights.get("fm_eye_size_small", 0.0) * 0.13
        for k, v in lm.items():
            if np.isscalar(v):
                new[k] = v * ksz if k == "er" else v
            elif k == "eye":
                F = fs._pole(lm)
                Fn = F + base(F[None, :])[0]
                new[k] = Fn + fl.vec(0, lm.er * ksz, 0)
            else:
                new[k] = v + base(v[None, :])[0]
        self.lm_stock = lm
        self.lm = new
        self.obj.data.update()
        self.refresh()

    def build_morphs(self):
        """{shape name: (N,3) displacement of the head vertices}, same for the eyeballs"""
        import faceshape as fs
        M0 = fs.morph_fields(self.lm)
        # reach of the sliders: the fields are tuned as gentle changes; the ends of most sliders go a little further
        calm = ("eye_size", "eye_tilt", "eye_lid", "ear_", "age", "brow_thick", "neck")
        M = {}
        for k, f in M0.items():
            g = 1.0 if any(k.startswith("fm_" + c) for c in calm) else 1.3
            M[k] = fl.scaled(f, g) if g != 1.0 else f
        fr = self.free()[:, None]
        self.fields = M
        self.morph = {k: f(self.co) * fr for k, f in M.items()}
        self.eye_morph = {k: fs.eye_field(k, f, self.lm)(self.eco) for k, f in M.items()}
        return self.morph

    def field_at(self, name, P):
        """displacement of shape `name` at arbitrary points (beards ...): the skin field, faded like the skin towards
        the neck border"""
        return self.fields[name](P) * self.free(P)[:, None]

    def set_weights(self, w):
        """show the head with shape weights w {name: 0..1} (preview: moves the vertices, no shape keys)"""
        co = self.co.copy()
        eco = self.eco.copy()
        for k, v in (w or {}).items():
            if v:
                co += self.morph[k] * v
                eco += self.eye_morph[k] * v
        set_co(self.obj, co)
        set_co(self.eyes, eco)


def _vnormals(obj):
    me = obj.data
    n = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('normal', n)
    return n.reshape(-1, 3).astype(np.float64)


def _single_uv(obj, keep):
    me = obj.data
    for l in [l.name for l in me.uv_layers if l.name != keep]:
        me.uv_layers.remove(me.uv_layers[l])
    me.uv_layers[keep].name = "UVMap"


def add_shapes(obj, shapes, eps=5e-5):
    """shape keys from displacement arrays {name: (N, 3)}; shapes that move nothing by `eps` metres are left out"""
    base = get_co(obj)
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    made = []
    for k, d in shapes.items():
        if float(np.abs(d).max()) < eps:
            continue
        kb = obj.shape_key_add(name=k, from_mix=False)
        kb.data.foreach_set('co', (base + d).astype(np.float32).ravel())
        kb.value = 0.0
        made.append(k)
    return made


def final_head(h, name="body_head"):
    """the head as it is exported: head + eyeballs in one mesh and one surface, textured through the body skin atlas,
    the neck-border normals taken from the stock body (so the shading closes against `body_neck`), all shapes as keys."""
    import faceshape as fs
    H, E = h.obj, h.eyes
    n_head = len(h.co)
    # normals: smooth everywhere; on the border ring the stock body's own vertex normals
    stock_n = h.c.B.nrm
    bidx = np.nonzero(h.border)[0]
    border_n = {int(i): stock_n[int(h.stock_vid[i])] for i in bidx}
    for o in (H, E):
        _single_uv(o, "uv_body")
        o.data.materials.clear()
        for nm in ("stock_vid", "border", "bd", "region", "own"):
            a = o.data.attributes.get(nm)
            if a is not None:
                o.data.attributes.remove(a)
    J = fin.join([H, E], name)
    clear_custom_normals(J)
    me = J.data
    cn = np.zeros((len(me.vertices), 3), dtype=np.float32)          # zero = keep the automatic normal
    for i, nn in border_n.items():
        cn[i] = nn
    me.normals_split_custom_set_from_vertices([tuple(map(float, v)) for v in cn])
    me.update()
    names = fs.shape_names(head_only=True)
    shapes = {k: np.concatenate([h.morph[k], h.eye_morph[k]], axis=0) for k in names}
    made = add_shapes(J, shapes)
    J["n_head"] = n_head
    h.final = J
    log("final head %s: %d verts, %d tris, %d shapes, %d border normals" % (h.sex, len(me.vertices), len(me.polygons), len(made), len(border_n)))
    return J


BROW_BAND = 0.024


def brow_line(lm, ax):
    """(u along the brow 0..1, height of the neutral brow line) for |x| values: the frame of the brow pictures"""
    bi, bm_, bo = lm.brow_in, lm.brow_mid, lm.brow_out
    x0, x1 = bi[0] - 0.0035, bo[0] + 0.0045
    u = (ax - x0) / (x1 - x0)
    ui, um, uo = (bi[0] - x0) / (x1 - x0), (bm_[0] - x0) / (x1 - x0), (bo[0] - x0) / (x1 - x0)
    # parabola through the three landmarks
    A = np.array([[ui * ui, ui, 1.0], [um * um, um, 1.0], [uo * uo, uo, 1.0]])
    a, b, c = np.linalg.solve(A, np.array([bi[2], bm_[2], bo[2]]))
    uc = np.clip(u, -0.1, 1.1)
    return u, a * uc * uc + b * uc + c


def make_brows(h, offset=0.0006):
    """`brows`: a thin shell over the brow zone of the head (both sides), UVs in the frame of the brow pictures
    (alpha scissor), with the head's shapes for its vertices and the two brow-thickness shapes of its own."""
    import faceshape as fs
    lm = h.lm
    co = h.co
    me = h.obj.data
    nrm = _vnormals(h.obj)[:len(co)]
    ax = np.abs(co[:, 0])
    u, zc = brow_line(lm, ax)
    v = (co[:, 2] - zc) / BROW_BAND + 0.5
    sel = (u > -0.05) & (u < 1.05) & (v > -0.04) & (v < 1.04) & (co[:, 1] < lm.eye[1] + 0.014) & (nrm[:, 1] < 0.25)
    faces = [tuple(int(q) for q in t) for t in h.tris if sel[t[0]] and sel[t[1]] and sel[t[2]] and (co[t[0], 0] * co[t[1], 0] > 0) and (co[t[0], 0] * co[t[2], 0] > 0)]
    used = sorted({q for f in faces for q in f})
    remap = {q: i for i, q in enumerate(used)}
    vid = np.array(used, dtype=np.int64)
    V = co[vid] + nrm[vid] * offset
    m2 = bpy.data.meshes.new("brows")
    m2.from_pydata([tuple(p) for p in V], [], [tuple(remap[q] for q in f) for f in faces])
    m2.update()
    o = bpy.data.objects.new("brows", m2)
    bpy.context.scene.collection.objects.link(o)
    for p in m2.polygons:
        p.use_smooth = True
    lay = m2.uv_layers.new(name="UVMap")
    li = np.empty(len(m2.loops), dtype=np.int32)
    m2.loops.foreach_get('vertex_index', li)
    uvv = np.stack([np.clip(u[vid], 0.012, 0.988), np.clip(v[vid], 0.02, 0.98)], axis=1)
    lay.data.foreach_set('uv', uvv[li].astype(np.float32).ravel())
    vg = o.vertex_groups.new(name="Head")
    vg.add(list(range(len(vid))), 1.0, 'REPLACE')
    rebind(o, h.c.arm)
    # shading normals of the skin underneath
    m2.normals_split_custom_set_from_vertices([tuple(map(float, q)) for q in nrm[vid]])
    shapes = {k: h.morph[k][vid] for k in fs.shape_names(head_only=True)}
    # thickness: the brow slides apart / together over the skin, about its own line
    dz = (co[vid, 2] - zc[vid])
    win = fl.sstep(u[vid], -0.04, 0.10) * fl.sstep(u[vid], 1.04, 0.80)
    for nm, k in (("fm_brow_thick_thick", 0.34), ("fm_brow_thick_thin", -0.30)):
        d = np.zeros((len(vid), 3))
        d[:, 2] = k * dz * win
        d -= nrm[vid] * (d * nrm[vid]).sum(1)[:, None]                 # stay on the skin
        shapes[nm] = d
    made = add_shapes(o, shapes)
    o["src_vid"] = [int(q) for q in vid]
    log("brows %s: %d verts, %d tris, %d shapes" % (h.sex, len(vid), len(faces), len(made)))
    return o


def brow_material(style, name=None):
    """hair-like material of a brow picture, alpha scissor"""
    path = os.path.join(FACE, "brow_%s.png" % style)
    m = bpy.data.materials.new(name or ("hair_brow_%s" % style))
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = mats.load_img(path, 'sRGB')
    t.extension = 'EXTEND'
    nt.links.new(t.outputs['Color'], bs.inputs['Base Color'])
    gt = nt.nodes.new('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = 0.5
    nt.links.new(t.outputs['Alpha'], gt.inputs[0])
    nt.links.new(gt.outputs[0], bs.inputs['Alpha'])
    bs.inputs['Roughness'].default_value = 0.72
    m.use_backface_culling = True
    try:
        m.blend_method = 'CLIP'
        m.alpha_threshold = 0.5
    except Exception:
        pass
    return m


# the pretty neutral of each sex, as weights of the shape fields applied to the stock head
BASE_W = {
    # round 6: lids come down over the top of the iris and the eyes are a size smaller (no stare); women: fuller lips, a finer
    # jaw and nose, higher cheekbones; men: a stronger jaw and brow, leaner cheeks
    "female": {"fm_eye_size_big": 0.14, "fm_eye_lid_heavy": 0.42, "fm_eye_tilt_up": 0.20, "fm_cheek_full": 0.42, "fm_cheek_height_high": 0.45,
               "fm_jaw_width_narrow": 0.62, "fm_chin_len_short": 0.30, "fm_chin_point_round": 0.22, "fm_nose_width_narrow": 0.62,
               "fm_nose_len_short": 0.30, "fm_nose_tip_up": 0.26, "fm_nose_proj_flat": 0.20, "fm_nose_bridge_high": 0.10,
               "fm_lip_upper_full": 0.95, "fm_lip_lower_full": 0.90, "fm_mouth_width_narrow": 0.28, "fm_brow_ridge_flat": 0.60,
               "fm_age_smooth": 0.55, "fm_forehead_round": 0.40},
    "male": {"fm_eye_size_big": 0.04, "fm_eye_lid_heavy": 0.45, "fm_eye_depth_deep": 0.15, "fm_brow_ridge_flat": 0.15,
             "fm_nose_width_narrow": 0.45, "fm_nose_len_short": 0.25, "fm_nose_proj_flat": 0.15, "fm_nose_bridge_high": 0.15,
             "fm_lip_upper_full": 0.70, "fm_lip_lower_full": 0.60, "fm_cheek_full": 0.22, "fm_cheek_height_high": 0.25,
             "fm_jaw_width_wide": 0.30, "fm_chin_proj_fwd": 0.20, "fm_chin_width_narrow": 0.08, "fm_age_smooth": 0.40},
}


def base_extra(kind):
    """shape corrections of the pretty neutral that are not sliders"""
    amt = {"female": 0.0044, "male": 0.0024}[kind]

    def f(P, lm):
        # lip seal: the source models the mouth line as a deep groove between the lips, which reads as a dark, slightly
        # open mouth. The floor of the groove is brought forward so the lips close on a fine line.
        kq = (lm.mcorner[1] - lm.sto[1]) / max(float(lm.mcorner[0]) ** 2, 1e-9)
        d = P[:, 1] - (lm.sto[1] - 0.0017 + kq * P[:, 0] ** 2)                 # depth behind the front of the lips
        w = np.exp(-0.5 * ((P[:, 2] - lm.sto[2]) / 0.0036) ** 2) * fl.sstep(np.abs(P[:, 0]), lm.mcorner[0] + 0.001, lm.mcorner[0] - 0.008)
        w = w * fl.sstep(d, 0.0005, 0.0045) * (1.0 - fl.sstep(d, 0.0105, 0.0165))
        D = np.zeros_like(P)
        D[:, 1] = -amt * w
        return D
    return f


def make_head(kind, base=True, uv=True, morphs=True, c=None):
    h = Head(kind, c=c)
    if base:
        h.apply_base(BASE_W[kind], base_extra(kind))
    if uv:
        h.eye_uv()
        h.use_body_uv()
    if morphs:
        h.build_morphs()
    return h
