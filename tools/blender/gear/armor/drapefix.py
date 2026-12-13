"""Shared rest-space leg drape for generated cloth, refits and GLB patches.

Blender metres: +X left, +Y rear, +Z up. Only the reference-body and
object adapters require Blender. See check_drapes.py for the NumPy probe.
"""
import math
import numpy as np

DRAPE_BONES = ("spine_03", "spine_02", "spine_01", "pelvis", "thigh_l", "thigh_r", "calf_l", "calf_r")
LEGS = ("thigh_l", "thigh_r", "calf_l", "calf_r")
_FIELDS = {}


# Kit.roll_fold = 0 keeps the old leg field and uncut topology. The
# intermediate values blend the fold, without any clip or runtime switches.
ROLL_FOLD = 1.0
VENT_TOP = 0.855
VENT_Y = 0.012


def sstep(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fold_mix(z, strength):
    return np.clip(strength, 0.0, 1.0) * sstep(0.970 - z, 0.0, 0.115)


def four_weights(W):
    """Limit the skin/yoke crossfade and any partial-strength blends too."""
    W = np.maximum(W, 0.0)
    rows = np.flatnonzero(np.count_nonzero(W, axis=1) > 4)
    if len(rows):
        drop = np.argsort(-W[rows], axis=1, kind="stable")[:, 4:]
        W[rows[:, None], drop] = 0.0
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


def fold_weights(P, W, col, strength, side=None):
    """Use the same continuous field on vented and closed cloth. A panel
    tag is useful for diagnostics only: a turned edge must not change legs.
    """
    if not strength:
        return W
    x, y, z = P.T
    # Project along horizontal normals onto a common stadium around the
    # two thigh axes. This removes layer depth, including on flat tabards.
    axis = np.clip(x, -0.092, 0.092)
    dx, dy = x - axis, y - VENT_Y
    r = np.maximum(np.hypot(dx, dy), 1e-8)
    u, v = dx / r, dy / r
    meridian = np.arctan2(axis + 0.140 * u, 0.140 * np.abs(v))
    rear = sstep(v, 0.0, 0.95)
    centre = rear * (1.0 - sstep(np.abs(meridian), 0.0, 0.46))

    # Keep full quadriceps travel beyond a small centre blend. Open
    # the fan of averaged motion down the back, leaving the sides free.
    train = sstep(0.50 - z, 0.0, 0.36)
    width = 0.15 + rear * 0.07 * train
    left = sstep(meridian, -width, width)
    average = rear * train * (0.16 + 0.34 * centre)
    left += (0.5 - left) * average

    # Anchor only the upper rear and a thin centre strip. Retire pelvis
    # before the first calf weight so both legs can bend symmetrically.
    hold = rear * 0.78 * sstep(z, 0.755, 0.96)
    knee_start = 0.690 - 0.115 * centre
    hold += centre * 0.14 * sstep(z, knee_start, knee_start + 0.12)
    front_shin = 0.92 * sstep(0.505 - z, 0.0, 0.31)
    back_shin = 0.98 * sstep(knee_start - z, 0.0, 0.402)
    shin = front_shin + rear * (back_shin - front_shin)

    target = np.zeros_like(W)
    target[:, col["pelvis"]] = hold
    for suffix, share in (("l", left), ("r", 1.0 - left)):
        leg = (1.0 - hold) * share
        target[:, col["thigh_" + suffix]] = leg * (1.0 - shin)
        target[:, col["calf_" + suffix]] = leg * shin
    mix = fold_mix(z, strength)
    return four_weights((1.0 - mix[:, None]) * W + mix[:, None] * target)


class DrapeField:
    def __init__(self, ref):
        import bodyfit
        from gearlib import Vector, apply_mods, get_co, kdtree, mk

        if any(m.type != 'ARMATURE' for m in ref.modifiers):
            apply_mods(ref)
        W, names = mk.src_weights(ref)
        self.names = list(names)
        self.col = {n: i for i, n in enumerate(self.names)}
        keep = np.zeros(len(names), dtype=bool)
        for n in DRAPE_BONES:
            keep[self.col[n]] = True
        W = np.asarray(W, dtype=np.float64) * keep[None, :]
        self.ok = W.sum(1) > 0.5                       # skin that belongs to the torso / legs at all
        self.W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
        self.co = get_co(ref).astype(np.float64)
        me = ref.data
        n = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get('normal', n)
        self.back = sstep(n.reshape(-1, 3)[:, 1].astype(np.float64), -0.3, 0.5)
        idx = np.nonzero(self.ok)[0]
        self.idx = idx
        self.kd = kdtree.KDTree(len(idx))
        for j, i in enumerate(idx):
            self.kd.insert(Vector(self.co[i]), j)
        self.kd.balance()
        self.bvh = bodyfit._bvh(self.co, bodyfit._tris(ref))

    def weights(self, P, k=24, roll_fold=ROLL_FOLD, side=None):
        from gearlib import Vector

        P = np.asarray(P, dtype=np.float64)
        out = np.zeros((len(P), len(self.names)))
        cl, cr, tl, tr = (self.col[n] for n in ("calf_l", "calf_r", "thigh_l", "thigh_r"))
        # Below the yoke the analytic field completely replaces the body.
        for i in np.flatnonzero(fold_mix(P[:, 2], roll_fold) < 1.0):
            nb = self.kd.find_n(Vector(P[i]), k)
            d0 = nb[0][2]
            sg = min(max(0.9 * d0, 0.02), 0.05)
            g = np.array([math.exp(-0.5 * ((q[2] - d0) / sg) ** 2) for q in nb])
            ids = self.idx[[q[1] for q in nb]]
            g = g / g.sum()
            w = (self.W[ids] * g[:, None]).sum(0)
            keep = 0.30 + 0.55 * float((self.back[ids] * g).sum())
            for c_, t_ in ((cl, tl), (cr, tr)):
                mv = w[c_] * (1.0 - keep)
                w[c_] -= mv
                w[t_] += mv
            out[i] = w
        out /= np.maximum(out.sum(1, keepdims=True), 1e-9)
        return fold_weights(P, out, self.col, roll_fold, side), self.names


def field_of(ref):
    k = ref.name
    if k not in _FIELDS:
        _FIELDS[k] = DrapeField(ref)
    return _FIELDS[k]


def drape_follow(o, ref, front=True, roll_fold=ROLL_FOLD):
    """weights of a hanging panel: the field (front is implied by where the panel hangs; kept for callers)"""
    from gearlib import get_co, set_weights

    f = field_of(ref)
    W, names = f.weights(get_co(o), roll_fold=roll_fold)
    set_weights(o, W, names, 4)
    return o


def reweigh(co, W, names, fld, z_hi=1.10, z_lo=1.00, d_in=0.08, d_out=0.16, shell_mm=12.0,
            roll_fold=ROLL_FOLD, side=None):
    """co (N, 3), W (N, bones) of one flexible part / island, names = bone names of W's columns. Returns (W_new or None,
    mean change of the weights in the zone): None when it is rigid, a tight shell of the skin, fitted to arms / feet /
    head, or does not hang from the hips or higher down over the legs."""
    col = {n: i for i, n in enumerate(names)}
    if len(co) < 6 or not all(n in col for n in DRAPE_BONES):
        return None, 0.0
    if (W.max(0) - W.min(0)).max() < 0.02:
        return None, 0.0
    z = co[:, 2]
    if z.min() > 0.90 or z.max() < 0.88:
        return None, 0.0
    other = 1.0 - sum(W[:, col[n]] for n in DRAPE_BONES)
    if float(other.mean()) > 0.10:
        return None, 0.0
    import bodyfit
    h, _, _ = bodyfit.Field._signed(fld.bvh, co)
    dist = np.abs(h)
    low = z < 0.98
    if low.sum() < 6 or float(dist[low].mean()) * 1000 < shell_mm:
        return None, 0.0
    # A plumb hem can hang well beyond 16 cm from the ankle. Do not switch
    # back to the old weights halfway down a robe or across a wide pleat.
    reach = fold_mix(z, roll_fold)
    reach *= 1.0 - sstep(dist, 0.255, 0.385)  # leave distant cloak tips alone
    s = sstep(z_hi - z, 0.0, z_hi - z_lo) * (1.0 - (1.0 - reach) * sstep(dist, d_in, d_out))
    if float(s.max()) < 0.05:
        return None, 0.0
    Wf, bn = fld.weights(co, roll_fold=roll_fold, side=side)
    cf = {n: i for i, n in enumerate(bn)}
    Wn = W * (1.0 - s)[:, None]
    F = np.zeros_like(W)
    for n in bn:
        if n in col:
            F[:, col[n]] = Wf[:, cf[n]]
    Wn = Wn + F * s[:, None]
    Wn = four_weights(Wn)
    change = float((np.abs(Wn - W).sum(1) * 0.5)[low].mean())
    if change < 0.01 and side is None:
        return None, change
    return Wn, change


def fix_part(o, ref, roll_fold=ROLL_FOLD):
    """build-time pass over one finished part (modifiers applied). Shells of the skin (made by shell(): 'src_vid')
    and rigid parts are left alone. Returns the mean weight change or 0."""
    from gearlib import get_co, get_weights, log, mk, set_weights

    if "src_vid" in o.keys():
        return 0.0
    names = [b.name for b in mk.ARM.data.bones]
    W, _ = get_weights(o, names)
    W = W.astype(np.float64)
    s = W.sum(1, keepdims=True)
    if not len(W) or (s < 1e-6).any():
        return 0.0
    co = get_co(o).astype(np.float64)
    side = None
    if o.get("vented"):
        tag = o.data.attributes.get("drape_panel")
        if tag is not None:
            side = np.empty(len(co), dtype=np.float32)
            tag.data.foreach_get("value", side)
            o.data.attributes.remove(tag)
        else:
            # Fallback if a modifier discarded the point attribute.
            side = np.sign(mk.laplacian(co[:, 1:2] - VENT_Y, mk.mesh_edges(o), 2, 0.55)[:, 0])
    Wn, ch = reweigh(co, W / s, names, field_of(ref), roll_fold=roll_fold, side=side)
    if Wn is None:
        return 0.0
    set_weights(o, Wn, names, 4)
    if side is not None:
        hem = co[:, 2] < co[:, 2].min() + 0.105
        pelvis = Wn[:, names.index("pelvis")]
        log("   drapes: %s lower hem pelvis %% front/back %s" % (o.name, "/".join(
            "%.0f" % (100 * pelvis[mask].mean()) if mask.any() else "-"
            for mask in (hem & (side < 0), hem & (side > 0)))))
    return ch
