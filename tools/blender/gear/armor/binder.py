"""binder -- the linen chest binder of looks that leave the chest bare, on female bodies.

A look authored on the male body may leave the chest bare (open robes, one-shoulder wraps, harness looks). On the female
body such a chest piece takes the torso over -- and with it goes the body's own linen chest wrap (it would poke through
whatever covers part of it). The piece then gets a wound linen binder of its own: a shell of the skin under the body
wrap's band, 6 mm off the skin (under every other shell of the piece), in the body wrap's cloth. The look stays decent
and still reads as the same look. Nothing is added when the bust is covered anyway, or when the torso stays the body's
(then the body's own wrap stays visible).
"""
from gearlib import *
from gearpiece import coverage, bvh_of, RAY_DIST, HIDE_MIN, _face_verts3, _face_areas

# linen of the base bodies' wraps (build_base.BASE)
LINEN = {"emberblade": (0.27, 0.235, 0.18), "astromancer": (0.33, 0.31, 0.28), "hunter": (0.20, 0.185, 0.16), "soulbinder": (0.25, 0.235, 0.23),
         "wildsoul": (0.25, 0.20, 0.14), "forgebody": (0.30, 0.25, 0.19), "lampknight": (0.36, 0.325, 0.26), "pactbinder": (0.24, 0.215, 0.19)}
SRC = "ak_binder"


def need(base, garments, opt=None, min_bare=0.06):
    """base: {mesh name: object} of the body file; garments: the chest piece's mesh objects (rest pose).
    -> (bare share of the bust front, z_lo, z_hi of the band) when a binder is needed, else None"""
    opt = opt or {}
    wrap = base.get("wrap_chest")
    torso = base.get("body_torso")
    if wrap is None or torso is None or not garments or "torso" in opt.get("never_hide", ()):
        return None
    cov = coverage(torso, bvh_of(garments), opt.get("ray") or RAY_DIST["chest"])
    co = get_co(torso)
    fv = _face_verts3(torso)
    ar = _face_areas(torso)
    fcov = cov[fv].all(1)
    frac = float(ar[fcov].sum()) / max(float(ar.sum()), 1e-9)
    if frac < (opt.get("hide_min") or HIDE_MIN) and "torso" not in opt.get("force_hide", ()):
        return None                                     # the torso stays the body's: so does its wrap
    wz = get_co(wrap)[:, 2]
    zb, zt = float(np.percentile(wz, 4)), float(np.percentile(wz, 96))
    n = np.empty(len(torso.data.vertices) * 3, dtype=np.float32)
    torso.data.vertices.foreach_get('normal', n)
    n = n.reshape(-1, 3)
    zone = (co[:, 2] > zb + 0.02) & (co[:, 2] < zt - 0.02) & (n[:, 1] < -0.25) & (np.abs(co[:, 0]) < 0.16)
    fz = zone[fv].all(1)
    if not fz.any():
        return None
    bare = float(ar[fz & ~fcov].sum()) / float(ar[fz].sum())
    if bare < min_bare:
        return None
    return bare, zb, zt


def make(B, cls, zb, zt, name="bust_binder"):
    """the binder part (mk.PARTS, class cloth) on the reference body B (mk.Body)"""
    m = (B.w("upperarm", "lowerarm", *BONES_HAND) < 0.35) & (B.z > zb) & (B.z < zt) & (np.abs(B.x) < 0.215) & (B.w("Head", "neck_01") < 0.2)
    lin = LINEN[cls]
    mats.cloth(SRC, base=tuple(v * 0.72 for v in lin), var=0.45, ash=0.55, ash_h=0.6, folds=0.55, weave=1.6, worn=0.8, tight=True)
    b = shell(B, m, 0.0062, name, "cloth", SRC, smooth=2, sharp=180)
    wrinkle_shell(b, 0.0020, 52.0, "z", 7, mask=lambda q: 0.55 + 0.45 * np.sin(q[:, 0] * 9.0) ** 2)
    return b
