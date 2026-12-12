"""fields -- smooth displacement fields over space (pure numpy): the building blocks of the face shapes.
A field is a callable f(P (N,3)) -> D (N,3). x > 0 = the character's left, the face looks along -y, z up."""
import math
import numpy as np

MIRROR = np.array((-1.0, 1.0, 1.0))


def sstep(x, a, b):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def G(P, c, r):
    """gaussian weight (N,) of points P round centre c with radii r (scalar or 3)"""
    d = (P - np.asarray(c)) / np.asarray(r, dtype=np.float64)
    return np.exp(-0.5 * (d * d).sum(1))


def box(v, a, b, soft):
    """smooth box 0..1 that is 1 inside [a, b] and fades over `soft` outside"""
    return sstep(v, a - soft, a) * (1.0 - sstep(v, b, b + soft))


def both(fn):
    """field given for the x > 0 side -> both sides"""
    def f(P):
        return fn(P) + fn(P * MIRROR) * MIRROR
    return f


def tr(P, c, r, t):
    return G(P, c, r)[:, None] * np.asarray(t, dtype=np.float64)


def sc(P, c, r, s, pivot=None):
    """scale by factors s (3) about pivot (default c), weighted by a gaussian round c"""
    pv = np.asarray(c if pivot is None else pivot)
    return G(P, c, r)[:, None] * (P - pv) * (np.asarray(s, dtype=np.float64) - 1.0)


def rot(P, c, r, axis, deg, pivot=None, w=None):
    """rotation about `axis` through pivot (default c), weighted by a gaussian round c (or the given weights)"""
    pv = np.asarray(c if pivot is None else pivot)
    a = np.asarray(axis, dtype=np.float64)
    a = a / np.linalg.norm(a)
    th = math.radians(deg)
    v = P - pv
    vr = v * math.cos(th) + np.cross(a, v) * math.sin(th) + a * (v @ a)[:, None] * (1 - math.cos(th))
    ww = G(P, c, r) if w is None else w
    return ww[:, None] * (vr - v)


def fsum(*fs):
    def f(P):
        out = np.zeros_like(P)
        for g in fs:
            out += g(P)
        return out
    return f


def scaled(fn, k):
    return lambda P: fn(P) * k


def vec(x=0.0, y=0.0, z=0.0):
    return np.array((x, y, z), dtype=np.float64)
