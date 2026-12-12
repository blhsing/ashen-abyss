"""drapefix -- hanging cloth must follow the leg it hangs in front of (the thigh-through-tabard bug, deferred 2026-11-22).

Tabards, aprons, loin flaps, stoles and sash ends used to be weighted with a fixed ramp (pelvis above, at most 86 % thigh
below, split left / right by x); skirts and coat tails took the skin's weights smoothed over their own mesh. The skin
under them follows the thigh fully from the hip crease down, so in a stride the thigh travelled up to 4 cm further than
the cloth in front of it and came through -- and two layers of cloth a few mm apart (a tabard over a mail skirt) drifted
through each other because each had its own smoothing.

One weight field for everything that hangs round the legs. Start from the skin weights
of the body near that point (torso and leg bones), blurred a little more the further the cloth stands off the skin. Cloth
in front of a leg goes with that leg, cloth between the legs with both, layers that lie on each other get the same
weights. Below the hip crease blend to a pelvis-supported back and a leg-driven front.
A baked signature piece gets the continuous version without re-cutting its atlas.

  DrapeField(ref)                    the field of a reference body
  .weights(P)                        -> (dense W, bone names) at the points P
  drape_follow(o, ref)               give a whole part the field weights (Kit.panel)
  reweigh(co, W, names, fld)         blend an existing flexible part / island into the field where it hangs near the
                                     legs (extra reach for loose hems). Above the waist it keeps its own weights
"""
from gearlib import *
import bodyfit

DRAPE_BONES = ("spine_03", "spine_02", "spine_01", "pelvis", "thigh_l", "thigh_r", "calf_l", "calf_r")
LEGS = ("thigh_l", "thigh_r", "calf_l", "calf_r")
_FIELDS = {}


# Kit.roll_fold = 0 keeps the old leg field and uncut topology. The
# intermediate values blend the fold, without any clip or runtime switches.
ROLL_FOLD = 1.0
VENT_TOP = 0.855
VENT_Y = 0.012


def fold_weights(P, W, col, strength, side=None):
    """One field for layered panels. side = +1 rear / -1 front on a vented
    loft, 0 at the shared yoke. A refitted atlas has no physical split, so
    carry the transition gradually around its sides instead.
    """
    if not strength:
        return W
    x, y, z = P.T
    a = np.abs(x)
    back = sstep(y - VENT_Y, -0.095, 0.095)
    if side is not None:
        split = sstep(0.775 - z, 0.0, 0.14) * np.abs(side)
        back += split * ((side > 0).astype(float) - back)

    # A narrow front has to travel the full stride with the quadriceps.
    # Let the back hang from the pelvis, especially down the centre and on
    # loose tails. Use a smooth leg envelope instead of a noisy closest face
    # so inner and outer layers change direction together.
    centre = 1.0 - sstep(a, 0.0, 0.115)
    flank = sstep(a, 0.143, 0.234)
    radius = np.hypot(a - 0.092, y - VENT_Y)
    loose = sstep(radius, 0.135, 0.245)
    drop = 0.86 + 0.14 * sstep(0.830 - z, 0.0, 0.295)
    train = sstep(0.565 - z, 0.0, 0.325)
    rear = 0.158 + 0.160 * centre + 0.42 * flank + 0.14 * loose
    front = flank * (0.12 + 0.095 * loose)
    hold = drop * ((1.0 - back) * front + back * rear)
    # Keep long tails from catching a trailing calf in the run.
    hold *= 1.0 - (0.82 - 0.50 * flank) * train

    # Delay the shin on the front until below the knee. At the rear,
    # blend earlier to clear the trailing calf, over a longer interval.
    left = sstep(x, -0.056, 0.056)
    shin = sstep(0.475 - z, 0.0, 0.310) * (1.0 - back) + back * sstep(0.620 - z, 0.0, 0.365)
    calf = shin * (0.81 + 0.145 * back)
    # At the centre the two thighs, two shins and pelvis would use five
    # bones. Triangulate the (left share, shin share) square where the
    # pelvis is needed. Preserve BOTH totals across the transition instead
    # of dropping a different bone at each vertex during glTF export.
    lcalf = np.where(hold > 0.0, np.minimum(left, calf), left * calf)
    rcalf = calf - lcalf
    target = np.zeros_like(W)
    target[:, col["pelvis"]] = hold
    for name, v in (("thigh_l", left - lcalf), ("calf_l", lcalf),
                    ("thigh_r", 1.0 - left - rcalf), ("calf_r", rcalf)):
        target[:, col[name]] = (1.0 - hold) * v
    mix = np.clip(strength, 0.0, 1.0) * sstep(0.866 - z, 0.0, 0.126)
    return W + mix[:, None] * (target - W)


class DrapeField:
    def __init__(self, ref):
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
        P = np.asarray(P, dtype=np.float64)
        out = np.zeros((len(P), len(self.names)))
        cl, cr, tl, tr = (self.col[n] for n in ("calf_l", "calf_r", "thigh_l", "thigh_r"))
        for i in range(len(P)):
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
    h, _, _ = bodyfit.Field._signed(fld.bvh, co)
    dist = np.abs(h)
    low = z < 0.98
    if low.sum() < 6 or float(dist[low].mean()) * 1000 < shell_mm:
        return None, 0.0
    # A plumb hem can hang well beyond 16 cm from the ankle. Do not switch
    # back to the old weights halfway down a robe or across a wide pleat.
    reach = np.clip(roll_fold, 0.0, 1.0) * sstep(0.96 - z, 0.0, 0.22)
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
    Wn = Wn / np.maximum(Wn.sum(1, keepdims=True), 1e-9)
    change = float((np.abs(Wn - W).sum(1) * 0.5)[low].mean())
    if change < 0.01 and side is None:
        return None, change
    return Wn, change


def fix_part(o, ref, roll_fold=ROLL_FOLD):
    """build-time pass over one finished part (modifiers applied). Shells of the skin (made by shell(): 'src_vid')
    and rigid parts are left alone. Returns the mean weight change or 0."""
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
