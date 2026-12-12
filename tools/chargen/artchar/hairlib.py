"""Skull-fitted hair volumes and directional strand cards. Coordinates in metres, +Y towards the nape."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *

D2R = math.pi / 180.0
CENTRE = {"male": (0.0, -0.014, 1.690), "female": (0.0, -0.004, 1.696)}
# hair line of a sex: elevation (degrees above the horizon of the head centre) at azimuths from the front (0) round
# the left side to the back (180); mirrored. The ear takes azimuth 80..110, elevation -40..-2.
HAIRLINE = {
    "male": [(0, 32), (24, 31), (38, 26.5), (50, 16), (59, 6), (66, -18), (76, -20), (80, 2), (108, 3), (114, -8), (126, -28), (160, -43), (180, -46)],
    "female": [(0, 31), (24, 30), (38, 25.5), (50, 16), (60, 7), (67, -12), (77, -14), (82, 3), (110, 4), (116, -8), (128, -28), (160, -42), (180, -45)],
}


def lerp_table(tab, x):
    xs = [p[0] for p in tab]
    ys = [p[1] for p in tab]
    return np.interp(x, xs, ys)


class Skull:
    """ray-cast access to the reference body of a sex (stock head and shoulders)"""

    def __init__(self, kind, c=None):
        self.kind = kind
        self.c = c or start(kind)
        self.ref = self.c.ref
        self.C = np.array(CENTRE[kind])
        self.arm = self.c.arm
        self._cache = {}

    def radius(self, d):
        """distance from the head centre to the OUTERMOST skin along unit direction d"""
        o = Vector(self.C)
        dv = Vector(d)
        last = 0.0
        t = 0.0
        for _ in range(8):
            ok, loc, nrm, fi = self.ref.ray_cast(o + dv * (t + 1e-4), dv, distance=0.30)
            if not ok:
                break
            t = (Vector(loc) - o).length
            last = t
        return last if last > 0 else 0.09

    def clear_r(self, az, z, y_ax, r_out=0.28):
        """horizontal distance from the vertical axis (0, y_ax) to the outermost skin towards azimuth az at height z
        (found from outside inwards)"""
        dx, dy = math.sin(az * D2R), -math.cos(az * D2R)
        o = Vector((dx * r_out, y_ax + dy * r_out, z))
        ok, loc, nrm, fi = self.ref.ray_cast(o, Vector((-dx, -dy, 0.0)), distance=r_out)
        if not ok:
            return 0.0
        return math.hypot(loc[0], loc[1] - y_ax)

    def back_clearance(self, x, z):
        """Back surface at the actual lateral position of a hanging lock."""
        ok, p, _, _ = self.ref.ray_cast(Vector((x, .34, z)), Vector((0., -1., 0.)), distance=.34)
        return float(p[1]) if ok else 0.

    def hairline(self, az):
        return lerp_table(HAIRLINE[self.kind], np.abs(((np.asarray(az) + 180.0) % 360.0) - 180.0))


def dir_of(az, el):
    """unit vector for azimuth (0 = front, 90 = the character's left) and elevation, degrees"""
    ce = np.cos(el * D2R)
    return np.stack([np.sin(az * D2R) * ce, -np.cos(az * D2R) * ce, np.sin(el * D2R)], axis=-1)


def az_el(d):
    return np.degrees(np.arctan2(d[..., 0], -d[..., 1])), np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))


def _rand_locks(nu, n_locks, rng, jitter=0.35):
    """lock index and position inside the lock (0..1) for each of nu columns"""
    edges = np.sort((np.arange(n_locks) + (rng.rand(n_locks) - 0.5) * jitter * 2) / n_locks) % 1.0
    edges = np.sort(edges)
    u = (np.arange(nu) + 0.5) / nu
    idx = np.searchsorted(edges, u, side='right') - 1
    idx[idx < 0] = n_locks - 1
    e0 = edges[idx]
    e1 = np.where(idx + 1 < n_locks, edges[(idx + 1) % n_locks], edges[0] + 1.0)
    uu = np.where(u < e0, u + 1.0, u)
    return idx, np.clip((uu - e0) / np.maximum(e1 - e0, 1e-6), 0, 1)


class Style:
    """parameters of one hair style (see STYLES in hair_build.py for the values in use)"""
    def __init__(self, **kw):
        d = dict(
            pole=(180.0, 62.0),         # (azimuth, elevation) of the whorl
            nu=96, nv=16,               # columns round the pole, rows from pole to edge
            t=0.010, t_top=0.0,         # thickness of the cap, extra on top
            t_edge=0.0008,              # thickness where the cap ends on bare skin
            line=None,                  # hair line override: list of (az, el) like HAIRLINE
            bangs=None,                 # (half width az, lowest elevation): fringe over the forehead
            hang=None,                  # (az_from, hat line elevation front, back): columns whose edge lies beyond az_from hang
            fall=None,                  # dict(len_side=z, len_back=z, t=thickness, flare=, curl=, wave=, nv=)
            drop=3.5,                   # degrees the bare hair line is let down: the texture frays it back into strands
            locks=22, lock_amp=0.0035, lock_jit=0.4,
            tousle=0.0,                 # random lift of the locks (short messy hair)
            part=None, sweep=0.0,                  # sideways comb of the top (side part), fraction
            flat_sides=None,            # (elevation below which the cap is thin, thin thickness): undercut / shaved sides
            tail=None, bun=None, knot=None, braid=None,
            cards=None,                 # 'hang' | 'loose' | 'tight' | 'none': strand cards over the volume (default by the style)
            card_sway=1.0,              # sideways wander of hanging cards
            seed=1)
        d.update(kw)
        self.__dict__.update(d)


def fade_line(st, az):
    a = np.radians(az)
    if st.sid in ("topknot", "undercut"):
        return st.flat_sides[0] - 14.*np.maximum(0., -np.cos(a))**1.6 + 1.5*np.sin(2.*a)
    return st.flat_sides[0] - 12.*np.maximum(0., -np.cos(a)) + 3.*np.sin(3.*a+.4) + 2.*np.cos(5.*a)


def build_cap(sk, st):
    """-> dict(P (nv+1, nu, 3), edge_az (nu,), hang (nu,) bool, lock (nu,), lockpos (nu,), th (nv+1, nu))"""
    rng = np.random.RandomState(st.seed)
    C = sk.C
    paz, pel = st.pole
    p = dir_of(np.array(paz), np.array(pel))
    up = np.array((0.0, 0.0, 1.0))
    e1 = np.cross(up, p)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(p, e1)
    nu, nv = st.nu, st.nv
    line = st.line or HAIRLINE[sk.kind]
    female = sk.kind == "female"

    def edge_el(az):
        a = np.abs(((az + 180.0) % 360.0) - 180.0)
        # the edge of the sheet lies a little below the hair line, except round the ear
        el = lerp_table(line, a) - st.drop * (1.0 - sstep(a, 64.0, 76.0) * sstep(a, 124.0, 112.0))
        x = (az + 180.) % 360. - 180.
        if st.bangs is not None:
            if st.sid == "swept":
                low = 30. - (22. if female else 18.) * sstep(x, -30., 25.)
                k = sstep(a, 54., 34.)
            else:
                # Crop the solid core well above the fine, free fringe.
                low = (29. - 5.*sstep(x, -32., 26.) if female else 24. + 2.1*np.sin(.13*x))
                k = sstep(a, 46., 26.)
            el = el * (1 - k) + low * k
        if st.sid in ("bob", "shoulder"):
            part = (-17. if female else 8.) if st.sid == "bob" else -28.
            # Open the fringe from the part, curving into the temples, without a toothed cap.
            q = sstep(abs(x-part), 0., 46. if st.sid == "bob" else 61.)
            blend = sstep(a, 45., 29.)
            # Keep the solid foundation high under the part. Let the staggered
            # locks, rather than the opaque edge, define the diagonal.
            el += (32. - (9. if st.sid=="bob" else 6.)*q - el) * blend
        if st.sid == "halfup":
            el += 3.2 * sstep(a, 63., 27.)
        if st.hang is not None:
            az0 = st.hang[0][0]
            k = sstep(a, az0 - 6.0, az0 + 6.0)
            hat = lerp_table(st.hang, a)
            el = el * (1 - k) + hat * k
        return el
    phis = (np.arange(nu) + 0.5) / nu * 2 * math.pi
    th_edge = np.zeros(nu)
    thetas = np.linspace(1.0, 179.0, 357)
    for i, ph in enumerate(phis):
        d = np.cos(thetas[:, None] * D2R) * p + np.sin(thetas[:, None] * D2R) * (math.cos(ph) * e1 + math.sin(ph) * e2)
        az, el = az_el(d)
        out = el < edge_el(az)
        j = int(np.argmax(out)) if out.any() else len(thetas) - 1
        th_edge[i] = thetas[max(j, 1)]
    # smooth the edge a little (the hair line is not a saw)
    for _ in range(2):
        th_edge = (np.roll(th_edge, 1) + 2 * th_edge + np.roll(th_edge, -1)) / 4
    lock, lpos = _rand_locks(nu, st.locks, rng, st.lock_jit)
    lock_h = 0.75 + 0.5 * rng.rand(st.locks)
    if st.bangs is not None:
        # a fringe ends lock by lock, each one a little pointed
        for i, ph in enumerate(phis):
            d = math.cos(th_edge[i] * D2R) * p + math.sin(th_edge[i] * D2R) * (math.cos(ph) * e1 + math.sin(ph) * e2)
            a = abs(float(az_el(d)[0]))
            if a < st.bangs[0]:
                th_edge[i] *= 1.0 - 0.022 * (lock_h[lock[i]] - 0.75) * 2.0 - 0.018 * abs(2 * lpos[i] - 1.0) ** 2
    P = np.zeros((nv + 1, nu, 3))
    TH = np.zeros((nv + 1, nu))
    R = np.zeros((nv + 1, nu))
    D = np.zeros((nv + 1, nu, 3))
    for i, ph in enumerate(phis):
        for j in range(nv + 1):
            v = j / nv
            thv = max(0.6, th_edge[i] * v ** 0.9)
            d = math.cos(thv * D2R) * p + math.sin(thv * D2R) * (math.cos(ph) * e1 + math.sin(ph) * e2)
            D[j, i] = d
            R[j, i] = sk.radius(d)
    # the skull under the hair: smoothed, but never below the real skin (a thin edge would vanish under a bulge)
    raw = R.copy()
    for _ in range(2):
        R[1:-1] = (R[1:-1] * 2 + R[:-2] + R[2:]) / 4
        R = (np.roll(R, 1, axis=1) + 2 * R + np.roll(R, -1, axis=1)) / 4
    R = np.maximum(R, raw)
    az_e, el_e = az_el(D[nv])
    a_abs = np.abs(((az_e + 180.0) % 360.0) - 180.0)
    hang = np.zeros(nu, dtype=bool)
    if st.hang is not None:
        hang = a_abs > st.hang[0][0]
    is_bang = np.zeros(nu, dtype=bool)
    if st.bangs is not None:
        is_bang = a_abs < st.bangs[0] * 0.8
    prof = 1.0 - np.abs(2 * lpos - 1.0) ** 2.2                      # round lock cross-section
    for j in range(nv + 1):
        v = j / nv
        az, el = az_el(D[j])
        t = st.t + st.t_top * sstep(el, 15.0, 65.0)
        if st.flat_sides is not None:
            # A high temple and lower nape. Vary the fade by azimuth, not a global latitude.
            cut = fade_line(st, az)
            spread = 34. if st.sid in ("topknot", "undercut") else 23.
            k = sstep((el - cut) / spread, .58, -.42)
            t = t * (1 - k) + st.flat_sides[1] * k
        amp = st.lock_amp * sstep(v, 0.10, 0.45) * np.minimum(1.0, t / max(st.t, 1e-6))
        t = t + amp * (prof * lock_h[lock] - 0.45) + st.tousle * (lock_h[lock] - 0.75) * sstep(v, 0.2, 0.7) * math.sin(v * 3.0)
        # Sculpt in ray space. Moving vertices sideways after fitting can sink the receding temple.
        X, Y = D[j, :, 0] * R[j], D[j, :, 1] * R[j]
        front = sstep(Y, .038, -.067)
        crown = sstep(el, 18., 52.)
        if st.sweep:
            t *= 1. + .39 * st.sweep * np.tanh(X / .036) * crown
        if st.sid == "bun":
            # A low rolled side part with a higher left temple.
            t += .010 * front * crown * sstep(X, -.055, .020)
        if st.sid == "braid":
            t += .008 * np.exp(-((np.abs(X)-.059)/.015)**2) * sstep(el, 6., 33.)
        if st.sid == "slick":
            t += .012 * front * crown * sstep(v, 1., .79)
        if st.sid == "undercut":
            t += .008 * front * crown
        if st.part is not None:
            dx = X - st.part * (1. - .30 * sstep(Y, -.07, .04))
            groove = .006 if st.sid == "slick" else .009
            k = sstep(Y, .056, -.018) * sstep(el, 13., 37.)
            t += k * (.0055 * np.exp(-((np.abs(dx) - .017) / .013)**2)
                      - .010 * np.exp(-(dx / groove)**2))
        t = np.maximum(t, .0014)
        # taper to the skin at a bare edge, keep the body where the hair goes on hanging; a fringe stands off a little
        edge_t = np.where(hang, t, np.where(is_bang, np.maximum(st.t_edge, 0.0055), st.t_edge))
        k_end = sstep(v, 0.72, 1.0)
        t = t * (1 - k_end) + edge_t * k_end
        TH[j] = t
        P[j] = C + D[j] * (R[j] + t)[:, None]
    return dict(P=P, hang=hang, bang=is_bang, lock=lock, lpos=lpos, th=TH, D=D, R=R, lock_h=lock_h, edge_az=az_e, edge_el=el_e)


def build_fall(sk, st, cap):
    """the hanging hair below the cap edge -> dict(P (nvf+1, n, 3), cols (n,) column indices in the cap, th (nvf+1, n))"""
    f = dict(len_side=1.50, len_back=1.36, t=0.016, flare=0.012, curl=0.0, wave=0.0, nv=14, y_ax=0.012, in_pull=0.10, tips=0.035, back_from=125.0)
    f.update(st.fall or {})
    female = sk.kind == "female"
    cols = np.nonzero(cap["hang"])[0]
    # the run of hanging columns is contiguous round the back: order it from one side to the other
    az = cap["edge_az"][cols]
    order = np.argsort((az + 360.0) % 360.0)
    cols = cols[order]
    az = (az[order] + 360.0) % 360.0                  # 0..360, back = 180
    n = len(cols)
    nvf = f["nv"]
    top = cap["P"][-1, cols]                           # (n, 3)
    a_abs = np.abs(az - 180.0)                         # 0 at the back
    angle = az * D2R
    # Spread the drop over the back quarter. A rapid transition pulls whole
    # triangles diagonally across the shoulders when the back is much longer.
    backness = sstep(180. - a_abs, f["back_from"] - 24., f["back_from"] + 24.)
    z_end = f["len_side"] + (f["len_back"] - f["len_side"]) * backness
    if st.sid == "long":
        z_end += (.070 if female else .095) * (a_abs / 67.).clip(0., 1.)**1.55 * backness
    elif st.sid == "shoulder":
        z_end += (.023 if female else .015)*np.sin(angle) + .014*np.cos(angle*6.+.6)
    elif st.sid == "bob":
        # Rise from the jaw behind the ear, dipping into a shallow U at the nape.
        z_end = f["len_side"] + (f["len_back"]-f["len_side"])*sstep(180.-a_abs, 54., 146.)
        z_end += .009*np.exp(-((a_abs-45.)/22.)**2) - .009*np.exp(-(a_abs/24.)**2)
        z_end += (.009 if female else -.006)*np.sin(angle) + .004*np.cos(9.*angle+.4)
    elif st.sid == "wavy":
        z_end += .025*np.cos(6.*angle+.3) * backness + .008*np.sin(3.*angle)
    elif st.sid == "halfup":
        z_end += .038*np.sin(angle)**2 * backness
    lock = cap["lock"][cols]
    lpos = cap["lpos"][cols]
    lh = cap["lock_h"][lock]
    z_end = z_end + f["tips"] * (lh - 1.0) * 1.6 + f["tips"] * 0.5 * (np.abs(2 * lpos - 1.0) ** 2)      # locks end at different heights, pointed
    for _ in range(2):
        z_end[1:-1] = .25 * (z_end[:-2] + 2.*z_end[1:-1] + z_end[2:])
    P = np.zeros((nvf + 1, n, 3))
    TH = np.zeros((nvf + 1, n))
    r0 = np.hypot(top[:, 0], top[:, 1] - f["y_ax"])
    ux, uy = top[:, 0] / np.maximum(r0, 1e-6), (top[:, 1] - f["y_ax"]) / np.maximum(r0, 1e-6)
    prof = 1.0 - np.abs(2 * lpos - 1.0) ** 2.2
    ends = np.minimum(np.arange(n), n - 1 - np.arange(n))            # columns from the open (face) edges
    edge_k = 0.22 + 0.78 * sstep(ends, 0.0, 6.0)
    Rr = np.zeros((nvf + 1, n))
    Z = np.zeros((nvf + 1, n))
    Cc = sk.C
    rho = np.linalg.norm(top - Cc, axis=1)                             # the cap's edge on a ball round the head centre ...
    h_top = np.maximum(np.hypot(top[:, 0] - Cc[0], top[:, 1] - Cc[1]), 1e-6)
    for j in range(nvf + 1):
        s = j / nvf
        z = top[:, 2] + (z_end - top[:, 2]) * s
        r = r0 * (1.0 - f["in_pull"] * sstep(s, 0.0, 0.45)) + f["flare"] * s
        # ... on which the hair goes on down to the widest part of the head before it hangs (released over 7 cm below it)
        dz = np.clip(z - Cc[2], 0.0, None)
        g = np.sqrt(np.maximum(rho * rho - dz * dz, h_top * h_top)) / h_top
        r = np.maximum(r, r + (r0 * g - r) * sstep(Cc[2] - z, 0.07, 0.0))
        if st.sid == "shoulder":
            r += .006 * np.sin(s*6. + .7*np.sin(angle*4.)) * sstep(s, .08, .36)
            r += (.017 + .010*np.cos(8.*angle+.5)) * sstep(s, .66, 1.)
        if st.sid == "bob":
            r += (.006 if female else .008) * np.sin(s * math.pi)**1.5
        if f["curl"]:
            r -= f["curl"] * sstep(s, .48, 1.) * (.78 + .22*backness)
        t = f["t"] * (1.0 - 0.80 * sstep(s, 0.55, 1.0)) * (0.8 + 0.3 * lh) * edge_k
        off = 0.0025 + t * sstep(s, 0.0, 0.30)
        for i in range(n):
            rc = sk.clear_r(az[i], float(z[i]), f["y_ax"])
            rc = min(rc, r[i] + 0.011)                               # lie close over the ears; never follow an arm or a shoulder outwards
            if rc + off[i] > r[i]:
                r[i] = rc + off[i]
        TH[j] = t
        Rr[j] = r
        Z[j] = z
    # smooth the drape, outwards only (over the ears, down the nape), and start exactly on the cap's edge
    for _ in range(4):
        sm = Rr.copy()
        sm[1:-1] = (Rr[:-2] + 2 * Rr[1:-1] + Rr[2:]) / 4
        sm[:, 1:-1] = (sm[:, :-2] + 2 * sm[:, 1:-1] + sm[:, 2:]) / 4
        Rr = np.maximum(Rr, sm)
    for j in range(nvf + 1):
        s = j / nvf
        r = r0 + (Rr[j] - r0) * sstep(s, 0.0, 0.5 / nvf)
        r = r + st.lock_amp * 1.2 * (prof * lh - 0.45) * sstep(s, 0.0, 0.2) * edge_k
        P[j, :, 0] = ux * r
        P[j, :, 1] = f["y_ax"] + uy * r
        if st.sid == "wavy":
            # Displace in camera-independent lateral X after smoothing. Both side
            # contours and the texture across the back must turn with the wave.
            depth = (top[:, 2] - Z[j])
            phase = depth * (38. if female else 36.) - .10 + .52*np.sin(3.*angle)
            amp = f["wave"] * sstep(depth, .012, .092)
            wave = np.sin(phase)
            side = np.tanh(ux * 2.2)
            P[j, :, 0] += amp * (.86*side*wave + .67*np.cos(phase+.6))
            P[j, :, 1] += amp * (.58*np.sin(phase + 4.*angle) + .32*uy)
        elif st.sid == "bob":
            # Tuck the rear corners under and swing the front towards the jaw.
            tuck = sstep(s, .43, 1.)
            P[j, :, 0] *= 1. - (.08+.09*backness)*tuck
            P[j, :, 1] -= (.012 if female else .009)*sstep(a_abs, 66., 123.)*tuck
        elif st.sid == "halfup":
            P[j, :, 0] *= 1. - .23*sstep(s, .16, .72) + .10*sstep(s, .77, 1.)
            P[j, :, 0] += (.014 if female else -.008)*np.sin(6.5*s)*s*s
        elif st.sid == "long":
            P[j, :, 0] *= 1. - (.17 if female else .11)*sstep(s, .50, 1.)
        elif st.sid == "shoulder":
            P[j, :, 0] += .011*np.cos(5.*angle+.4)*sstep(s, .64, 1.)
        P[j, :, 2] = Z[j]
    # Recheck the moving edge at its displaced azimuth. Don't sample the arms.
    clearance_z = 1.54 if st.sid=="bob" else 1.565
    for j, i in zip(*np.nonzero((Z > clearance_z) & (Z < 1.722))):
        if j == 0:
            continue
        x, y, z = P[j, i]
        dy = y - f["y_ax"]
        length = math.hypot(x, dy)
        rc = sk.clear_r(math.degrees(math.atan2(x, -dy)), float(z), f["y_ax"])
        inset = TH[j, i] * .70 + .002
        if rc and length < rc + inset:
            k = (rc + inset) / max(length, .001)
            P[j, i, :2] = (x*k, dy*k + f["y_ax"])
    # The radial clearance is capped over the ears to avoid tracing the arms. Below
    # the nape, sweep from behind after the wave displacement to clear the shoulder blades.
    push = np.zeros_like(Z)
    for j, i in zip(*np.nonzero((Z < 1.582) & (uy[None, :] > .08))):
        x, y, z = P[j, i]
        surface = sk.back_clearance(float(x), float(z))
        k = sstep(z, 1.582, 1.532) * sstep(uy[i], .08, .42)
        push[j, i] = k * max(0., surface + TH[j, i] + .006 - y)
    for _ in range(3):
        sm = push.copy()
        sm[1:-1] = (push[:-2] + 2*push[1:-1] + push[2:]) * .25
        sm[:, 1:-1] = (sm[:, :-2] + 2*sm[:, 1:-1] + sm[:, 2:]) * .25
        push = np.maximum(push, sm)
    P[1:, :, 1] += push[1:]
    # Round the actual guide grid before the shell AND its cards sample it.
    # Respect the different row spacing above and below the weld.
    for _ in range(2):
        P[1:-1, 1:-1] += .12*(P[1:-1, :-2]+P[1:-1, 2:]-2.*P[1:-1, 1:-1])
    crown = cap["P"]
    for _ in range(3):
        strand = np.concatenate([crown[-3:-1, cols], P[:3]], axis=0)
        step = np.linalg.norm(np.diff(strand, axis=0), axis=2)[..., None]
        avg = (strand[:-2]*step[1:] + strand[2:]*step[:-1]) / np.maximum(step[:-1]+step[1:], 1e-7)
        middle = .46*strand[1:-1] + .54*avg
        crown[-2, cols], crown[-1, cols] = middle[:2]
        P[:2] = middle[1:]
    return dict(P=P, cols=cols, th=TH, az=az, s_rows=nvf)


def grid_mesh(name, P, closed_u, uv_rect, close_top=False, close_end=False):
    """mesh object from a (rows, cols, 3) grid; UV = grid coordinates inside uv_rect (u0, v0, u1, v1): u along the
    columns, v from the first row (top of the rect) to the last. closed_u welds the last column to the first (the UV
    seam stays open). close_top fills the small hole of row 0 with a fan."""
    nr, nc = P.shape[:2]
    verts = [tuple(p) for p in P.reshape(-1, 3)]
    faces, fuv = [], []
    cols = nc if closed_u else nc - 1
    nden = float(nc if closed_u else nc - 1)
    u0, v0, u1, v1 = uv_rect

    def uvof(iu, j):
        return (u0 + (u1 - u0) * iu / nden, v1 - (v1 - v0) * j / (nr - 1))
    for j in range(nr - 1):
        for i in range(cols):
            i2 = (i + 1) % nc
            faces.append((j * nc + i, (j + 1) * nc + i, (j + 1) * nc + i2, j * nc + i2))
            fuv.append((uvof(i, j), uvof(i, j + 1), uvof(i + 1, j + 1), uvof(i + 1, j)))
    if close_top:
        verts.append(tuple(P[0].mean(0)))
        cv = len(verts) - 1
        for i in range(cols):
            i2 = (i + 1) % nc
            faces.append((cv, i, i2))
            fuv.append((uvof(i + 0.5, 0), uvof(i, 0), uvof(i + 1, 0)))
    if close_end:
        verts.append(tuple(P[-1].mean(0)))
        cv = len(verts) - 1
        base = (nr - 1) * nc
        for i in range(cols):
            faces.append((cv, base + (i + 1) % nc, base + i))
            fuv.append((uvof(i + .5, nr-1), uvof(i + 1, nr-1), uvof(i, nr-1)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    lay = me.uv_layers.new(name="UVMap")
    uv = np.zeros((len(me.loops), 2), dtype=np.float32)
    for poly, fu in zip(me.polygons, fuv):
        for li, q in zip(poly.loop_indices, fu):
            uv[li] = q
    lay.data.foreach_set('uv', uv.ravel())
    for p_ in me.polygons:
        p_.use_smooth = True
    return o


def line_fall(o, fa, outer_uv, inner_uv):
    """Inward-facing hair with the same roots, strand spacing and feathering as the outer layer.

    An offset along the vertex normal can point down across a scalloped hem or through the
    next wave. Use horizontal sections and fade to a fraction of a millimetre at the rim.
    """
    P = fa["P"]
    rows, cols = P.shape[:2]
    u = np.arange(cols)
    edge = sstep(np.minimum(u, cols-1-u), 0., 4.)
    depth = .00032 + .70*fa["th"] * edge[None, :] * sstep(np.linspace(0., 1., rows)[:, None], 1., .73)
    inward = unit(np.array([0., .012]) - P[:, :, :2])
    inside = P.copy()
    inside[:, :, :2] += depth[:, :, None] * inward

    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    uv = bm.loops.layers.uv.verify()
    src = list(bm.verts)
    dst = {v: bm.verts.new(tuple(q)) for v, q in zip(src, inside.reshape(-1, 3))}
    shell = list(bm.faces)
    boundary = [e for e in bm.edges if len(e.link_faces) == 1]
    coords = {loop.vert: loop[uv].uv.copy() for face in shell for loop in face.loops}
    for face in shell:
        inner = bm.faces.new([dst[v] for v in reversed(face.verts)])
        for loop, v in zip(inner.loops, reversed(face.verts)):
            u, h = coords[v]
            t = (h-outer_uv[1]) / (outer_uv[3]-outer_uv[1])
            loop[uv].uv = (u, inner_uv[1]+t*(inner_uv[3]-inner_uv[1]))
    for e in boundary:
        loop0 = next(iter(e.link_loops))
        a, b = loop0.vert, loop0.link_loop_next.vert
        if a.index < cols and b.index < cols:
            continue
        rim = bm.faces.new((b, a, dst[a], dst[b]))
        for loop, v in zip(rim.loops, (b, a, a, b)):
            loop[uv].uv = coords[v]
    bm.normal_update()
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def tube(name, path, radius, uv_rect, n=10, twist=0.0, bumps=None, squash=1.0):
    """closed tube along a path (list of points) with radii per point; UV u round, v along. bumps(u, s) -> radius factor"""
    path = np.asarray(path, dtype=np.float64)
    m = len(path)
    rad = np.broadcast_to(np.asarray(radius, dtype=np.float64), (m,))
    tang = np.gradient(path, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
    ref = np.array((1.0, 0.0, 0.0))
    P = np.zeros((m, n, 3))
    for j in range(m):
        t = tang[j]
        a = np.cross(t, ref)
        if np.linalg.norm(a) < 1e-4:
            a = np.cross(t, np.array((0.0, 1.0, 0.0)))
        a /= np.linalg.norm(a)
        b = np.cross(t, a)
        s = j / max(1, m - 1)
        for i in range(n):
            ang = 2 * math.pi * i / n + twist * s
            k = bumps(i / n, s) if bumps else 1.0
            P[j, i] = path[j] + (a * math.cos(ang) + b * math.sin(ang) * squash) * rad[j] * k
    o = grid_mesh(name, P, True, uv_rect)
    # caps
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.verify()
    rings = {row: [bm.verts[row * n + i] for i in range(n)] for row in (0, m - 1)}
    for row, pt in ((0, path[0]), (m - 1, path[-1])):
        ring = rings[row]
        cv = bm.verts.new(tuple(pt))
        for i in range(n):
            a_, b_ = ring[i], ring[(i + 1) % n]
            tri = (cv, b_, a_) if row == 0 else (cv, a_, b_)
            try:
                f = bm.faces.new(tri)
                f.smooth = True
                for l in f.loops:
                    l[uvl].uv = ((uv_rect[0] + uv_rect[2]) / 2, uv_rect[3] if row == 0 else uv_rect[1])
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return o


def ball(name, centre, radii, uv_rect, nu=18, nv=10, swirl=0.0, lumps=0.0, seed=1):
    """lumpy ball (bun / knot): UV u round, v pole to pole"""
    rng = np.random.RandomState(seed)
    ph = rng.rand(6) * 6.28
    P = np.zeros((nv + 1, nu, 3))
    c = np.asarray(centre, dtype=np.float64)
    r = np.asarray(radii, dtype=np.float64)
    for j in range(nv + 1):
        th = math.pi * (0.04 + 0.92 * j / nv)
        for i in range(nu):
            a = 2 * math.pi * i / nu + swirl * (j / nv)
            k = 1.0 + lumps * (math.sin(5 * a + ph[0]) * 0.5 + math.sin(3 * th * 2 + ph[1]) * 0.5)
            P[j, i] = c + r * k * np.array((math.sin(th) * math.cos(a), math.sin(th) * math.sin(a), math.cos(th)))
    o = grid_mesh(name, P, True, uv_rect)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.verify()
    rings = {row: [bm.verts[row * nu + i] for i in range(nu)] for row in (0, nv)}
    for row, sgn in ((0, 1.0), (nv, -1.0)):
        ring = rings[row]
        cv = bm.verts.new(tuple(c + np.array((0, 0, r[2] * sgn))))
        for i in range(nu):
            a_, b_ = ring[i], ring[(i + 1) % nu]
            tri = (cv, b_, a_) if row == 0 else (cv, a_, b_)
            try:
                f = bm.faces.new(tri)
                f.smooth = True
                for l in f.loops:
                    l[uvl].uv = ((uv_rect[0] + uv_rect[2]) / 2, uv_rect[3] if row == 0 else uv_rect[1])
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return o



# ------------------------------------------------------------------------------------------------ strand cards
def _grid_fn(G, closed):
    """bilinear position on a (rows, cols, 3) grid at fractional (row, column); columns wrap when closed, else they
    extrapolate a little past the first / last column (cards overhang the face edge of hanging hair)"""
    R, N = G.shape[:2]

    def pos(r, x):
        r = min(max(r, 0.0), R - 1.0)
        r0 = min(int(math.floor(r)), R - 2)
        fr = r - r0
        if closed:
            x = x % N
            x0 = int(math.floor(x)) % N
            x1 = (x0 + 1) % N
            fx = x - math.floor(x)
        else:
            x = min(max(x, -1.2), N - 1 + 1.2)
            x0 = min(max(int(math.floor(x)), 0), N - 2)
            x1 = x0 + 1
            fx = x - x0
        a = G[r0, x0] * (1 - fx) + G[r0, x1] * fx
        b = G[r0 + 1, x0] * (1 - fx) + G[r0 + 1, x1] * fx
        return a * (1 - fr) + b * fr
    return pos


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-10)


def add_extras(sk, st, rect, objects, cap, fall):
    """Closed opaque accessories. Return guide curves for the fine overlay."""
    guides = {}
    female = sk.kind == "female"
    # Reserved neutral shadow strip below the cap. Still recoloured with the rest of the hair.
    band_uv = (.009, .007, .041, .018)
    if st.crest:
        # A narrow planted ridge with separate swept blades. The two halves of each
        # ring climb from scalp to ridge and back, so V follows the standing hair.
        height, width = st.crest

        def blade(a, span, length, w, tilt, n):
            rows = []
            for s in np.linspace(0., 1., 8):
                ring = []
                for u in np.arange(n) * (2 * math.pi / n):
                    el = a + span * math.cos(u) * (1. - .978 * s**1.72)
                    d = dir_of(0., el)
                    back = np.array([0., d[2], -d[1]])
                    x = w * math.sin(u) * (1. - .988 * s**1.4)
                    p = sk.C + d * (sk.radius(d) + .001 + s * length)
                    sweep = (.74 if female else .53) * length * s**1.7
                    ring.append(p + back * sweep + (x + tilt * s**2, 0., 0.))
                rows.append(ring)
            return grid_mesh("blade", np.array(rows), True, rect, close_top=True, close_end=True)

        # Overlapping roots close the ridge. A longitudinal tube showed through the blades.
        rng = np.random.RandomState(st.seed)
        for i, el in enumerate(np.linspace(36., 191., 51)):
            el += rng.uniform(-.8, .8)
            k = math.sin((el - 32.) * math.pi / 166.)**.80
            length = height * k * (1. + .09*math.sin(i*.53) + rng.uniform(-.08, .08))
            objects.append(blade(el, rng.uniform(5., 8.), length, width * (.44 + .56*k),
                                 rng.uniform(-.006, .006), 8))
    b = st.bun or st.knot
    if b:
        d = dir_of(*b["at"])
        R = np.array(b["r"])
        small = st.sid == "halfup"
        seat = sk.C + d * (sk.radius(d) + st.t)
        centre = seat + d * (.014 if small else (.030 if st.knot else .018))
        objects.append(ball("knot", centre, R, rect, nu=18 if small else 22, nv=9 if small else 12, swirl=4.1, lumps=.045, seed=st.seed))
        # Wrap hair around the axis of the gathering, winding in to close the exposed centre.
        side = np.array([1., 0., 0.])
        up = np.cross(side, d)
        guides["coil"] = []
        for i in range(3):
            t = np.linspace(0., 1., 22 if small else 31)
            a = t * 5.7 + i * (2. * math.pi / 3.)
            ph = 2.08 - 1.96 * t
            N = (np.outer(np.cos(a), side) + np.outer(np.sin(a), up)) * np.sin(ph[:, None]) + np.outer(np.cos(ph), d)
            path = centre + N * R * .96
            rad = (.005 if st.sid == "halfup" else .007) * (.34 + .66 * np.sin(math.pi * t)**.5)
            objects.append(tube("coil", path, rad, rect, n=6 if small else 7))
            guides["coil"].append((path, N, rad))
        if st.knot or small:
            objects.append(tube("wrap", [seat + v*d for v in (-.004, .006, .014, .020)],
                                [.014, .018, .018, .013], band_uv, n=16, twist=.55))
        if small:
            # Let the bound section follow the sagittal profile. A fixed outward
            # arc left daylight between the knot and the underlayer in profile.
            t = np.linspace(0., 1., 17)
            drop = .157 if female else .126
            z = centre[2] - .008 - drop*t
            mid = np.argmin(np.abs(fall["az"]-180.))
            col = fall["cols"][mid]
            bed = np.concatenate([cap["P"][:, col], fall["P"][1:, mid]])
            order = np.argsort(bed[:, 2])
            back = np.interp(z, bed[order, 2], bed[order, 1])
            radius = (.011 + .006*np.sin(math.pi*t)) * (1.-.94*sstep(t,.48,1.))
            y = np.maximum(back + radius*.62, centre[1]+.012-.018*t)
            y[0] = centre[1] + .010
            for _ in range(3):
                y[1:-1] += .22*(y[2:]+y[:-2]-2*y[1:-1])
            curve = np.stack([.009*np.sin(5.*t)*t, y, z], axis=1)
            objects.append(tube("cascade", curve, radius, rect, n=11, twist=.6))
            objects.append(tube("binding", curve[1:4], radius[1:4]+[.001,.002,.001], band_uv, n=14))
            guides["cascade"] = curve, radius
    tb = st.braid or st.tail
    if tb:
        d = dir_of(*tb["root"])
        root = sk.C + d * (sk.radius(d) + .002)
        L, r = tb["length"], tb["r"]
        if st.tail and not female:
            # A cubic carries the root tangent through the turn. The gathering
            # and tie use that same tangent, so the neck of the tail has no elbow.
            def centreline(t):
                a = 1.-t
                y = 3*a*a*t*.112 + 3*a*t*t*.067 + t**3*.083
                z = 3*a*a*t*.034 - 3*a*t*t*.146 - t**3*L
                x = .014*np.sin(6.7*t)*t
                return root + np.stack([x, y, z], axis=1)

            gather = centreline(np.array([-.024, .0, .023, .045, .066, .089]))
            objects.append(tube("gather", gather, [.022,.021,.018,.014,.012,.011], rect, n=16))
            objects.append(tube("wrap", centreline(np.array([.047,.057,.079,.092])),
                                [.014,.015,.014,.0125], band_uv, n=18, twist=.3))
            guides["lobes"] = []
            for i, stop in enumerate((1., .913, .967, .872)):
                t = np.linspace(.070, stop, 29)
                s = (t-.07)/(stop-.07)
                path = centreline(t)
                back = unit(np.cross([1.,0.,0.], np.gradient(path, axis=0)))
                ph = i*math.pi*.5 + .53 + .79*s
                spread = .004 + .008*sstep(s, .02, .29) - .006*sstep(s, .53, .90)
                spread += .004*sstep(s, .86, 1.)
                path += np.outer(spread*np.sin(ph), [1.,0.,0.]) + back*(spread*np.cos(ph))[:,None]
                rad = (.006 + .006*sstep(s,.02,.34))*(1.-.95*sstep(s,.53,1.))
                for j in range(6, len(path)):
                    x, y, z = path[j]
                    path[j,1] = max(y, sk.back_clearance(float(x),float(z))+rad[j]+.005)
                objects.append(tube("lock", path, rad, rect, n=10, twist=.42))
                guides["lobes"].append((path,rad))
            return guides
        t = np.linspace(0., 1., 85 if st.braid else 39)
        if st.braid:
            out = .045 * (1. - np.exp(-14. * t))
            z = -.99 * L * t**1.15
            x = .011 * np.sin(t * 5.) * t
            radius = r * (.92 - .37 * t)
        else:
            # A continuous arch from the tie into the hanging length.
            out = .105*(1.-np.exp(-5.7*t)) + .012*np.sin(7.5*t)
            z = .046*(1.-np.exp(-9.*t)) - L*t**1.50
            x = (.031 if female else .017)*np.sin(5.8*t)*t
            radius = r*(.54 + .64*sstep(t, .07, .36))*(1.-.95*sstep(t, .46, 1.))
        path = root + np.stack([x, out, z], axis=1)
        for i in range(1, len(t)):
            clear = sk.back_clearance(float(path[i, 0]), float(path[i, 2])) + radius[i] + .006
            path[i, 1] = max(path[i, 1], root[1] + (clear - root[1]) * sstep(t[i], 0., .09))
        for _ in range(3):
            path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
        if st.braid:
            # Three interlaced figure-eights. At horizontal crossings the second harmonic
            # puts alternating bundles in front. Use the local back axis through the bend.
            back = unit(np.cross([1., 0., 0.], np.gradient(path, axis=0)))
            guides["weave"] = []
            for i in range(3):
                ph = 2 * math.pi * (3.5 * t + i / 3.)
                width = radius * (.60 + .40 * sstep(t, 0., .10)) * (1. - .52 * sstep(t, .93, 1.))
                rope = path + np.outer(width * .76 * np.sin(ph), [1., 0., 0.]) + back * (width * .37 * np.sin(2 * ph))[:, None]
                rad = radius * .49
                objects.append(tube("plait", rope, rad, rect, n=9, squash=1.10))
                guides["weave"].append((rope, back, rad))
            end = path[-1]
            objects.append(tube("binding", [end + (0., 0., v) for v in (.009, .004, -.005, -.010)],
                                [.012, .014, .013, .010], rect, n=16, twist=.6))
            tuft = np.array([end + (.009 * s**2, .009 * s, -.048 * s) for s in np.linspace(0., 1., 9)])
            rad = np.array([.008, .010, .011, .013, .012, .009, .007, .004, .0008])
            for i in range(1, len(tuft)):
                tuft[i, 1] = max(tuft[i, 1], sk.back_clearance(float(tuft[i, 0]), float(tuft[i, 2])) + rad[i] + .004)
            objects.append(tube("tassel", tuft, rad, rect, n=12))
            guides["tail"] = tuft, rad
        else:
            objects.append(tube("tail", path, radius, rect, n=20, twist=.55,
                                bumps=lambda u, s: 1. + .07 * math.cos(31.416 * u + 3. * s)))
            guides["tail"] = path, radius
            objects.append(tube("binding", path[1:4], radius[1:4] + [.001, .003, .001], band_uv, n=18, twist=.45))
    return guides


def build_cards(sk, st, cap, fa, mode, rect, nvar, guides, budget):
    """Single-sided, one quad across. Prioritise silhouette, hairline, then infill.
    Resolve the budget after welding because the real fall width depends on the skull."""
    rng = np.random.RandomState(st.seed + 31)
    uniform = rng.uniform
    sid, C = st.sid, sk.C
    female = sk.kind == "female"
    u0, v0, u1, v1 = rect
    cw = (u1 - u0) / nvar
    queue = []
    P, nv, nu = cap["P"], st.nv, st.nu

    def ribbon(path, normal, width, priority, closed=False, fly=False):
        path = np.array(path)
        tangent = unit(np.gradient(path, axis=0))
        across = unit(np.cross(normal, tangent))
        # Skip collapsed or folded strips at a pole before the single-sided surface is triangulated.
        if np.min(np.linalg.norm(across, axis=1)) < .9 or np.min((across[:-1]*across[1:]).sum(1)) < 0.:
            return
        s = np.linspace(0., 1., len(path))
        # A small roll catches the light without a third edge loop. Tips converge off axis.
        angle = uniform(-.15, .15) * np.sin(math.pi * s)
        side = unit(across + normal * angle[:, None])
        if closed:
            # Sink both ends of a laid strand into its bed. Wide, blunt endpoints
            # used to stand up on the slick, undercut and crown.
            shape = (.22 + .78*sstep(s, 0., .18)) * (1. - .91*sstep(s, .71, 1.))
        else:
            shape = (.43 + .57*sstep(s, 0., .23)) * (1. - .974*sstep(s, uniform(.69,.83), 1.))
            path += side * (uniform(-.25, .25) * width * s**3)[:, None]
        delta = side * (.5 * np.asarray(width) * shape)[:, None]
        # Limit ribbon width at tight bends. If the inner edge travels backwards
        # along a segment, either diagonal of its quad can make a triangular spur.
        seg = np.diff(path, axis=0)
        travel = np.linalg.norm(seg, axis=1)
        forward = unit(seg)
        for _ in range(3):
            change = np.abs((np.diff(delta, axis=0)*forward).sum(1))
            bad = change > .78*travel
            if not bad.any():
                break
            delta[np.r_[bad, False] | np.r_[False, bad]] *= .5
        pts = np.stack([path - delta, path + delta], axis=1)
        arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        if arc[-1] < .006 or np.min(np.diff(arc)) < 1e-5:
            return
        arc /= arc[-1]
        var = rng.randint(nvar)
        inset = .35 if fly else .025
        u = [u0 + cw * (var + x) for x in (inset, 1. - inset)]
        if rng.rand() < .5:
            u.reverse()
        v = v1 - (v1 - v0) * (.006 + (.94 if closed else .988) * arc)
        queue.append((priority, rng.rand(), pts, u, v))

    def on_grid(pos, x, start, end, count, width, lift, ext, priority, drift=0., fly=False, closed=False):
        s = np.linspace(0., 1., count + 1)
        r = start + (end - start) * s
        col = x + uniform(-.42, .42) * np.sin(math.pi * s) + drift * s**2
        p = np.array([pos(a, b) for a, b in zip(r, col)])
        du = np.array([pos(a, b + .35) - pos(a, b - .35) for a, b in zip(r, col)])
        n = unit(np.cross(np.gradient(p, axis=0), du))
        outward = p - C
        outward[:, 2] = np.maximum(0., outward[:, 2])
        n[(n * outward).sum(1) < 0] *= -1
        off = .0003 + lift * sstep(s, 0., .24)
        if sid in ("undercut", "topknot"):
            # Settle the roots cleanly into the fade and the gathered crown.
            off *= sstep(s, .01, .27)*sstep(s, 1., .73)
        if closed:
            off *= 1. - .92 * sstep(s, .74, 1.)
        if fly:
            off += uniform(.003, .007) * np.sin(math.pi * s)
        p += n * off[:, None]
        if count >= 7:
            p[1:-1] += .115 * (p[:-2] - 2*p[1:-1] + p[2:])
        if ext:
            tip = unit(p[-1] - p[-3])
            bend = unit(du[-1]) * uniform(-.28, .28) + n[-1] * uniform(.02, .30)
            if sid == "bob":
                bend -= .32*n[-1]
            elif sid == "shoulder":
                bend += uniform(.16,.40)*n[-1]
            p = np.vstack([p, p[-1] + ext * (.5 * tip + .25 * bend), p[-1] + ext * (tip + bend)])
            n = np.vstack([n, n[-1], n[-1]])
        ribbon(p, n, width, priority, closed, fly)

    # Art-directed locks. Interpolate a comb path on the fitted scalp and continue onto
    # bare skin where needed. A local radial envelope lets each tuft leave the volume.
    D = cap["D"].reshape(-1, 3)
    radii = np.linalg.norm(P.reshape(-1, 3) - C, axis=1)

    def lock(keys, width, height, count, priority=0, feather=False):
        a = np.asarray(keys, dtype=float)
        s = np.linspace(0., 1., 15)
        # Cubic Bezier in azimuth/elevation. Paths may cross the front meridian.
        weights = np.stack([(1-s)**3, 3*s*(1-s)**2, 3*s*s*(1-s), s**3], axis=1)
        az, el = (weights @ a).T
        N = dir_of(az, el)
        side = unit(np.cross(N, np.gradient(N, axis=0)))
        for j in range(count):
            u = (j + uniform(.25, .75)) / count - .5
            fly = j == 0
            n = unit(N + side * ((u * width / .100) * (.65 + .35 * np.sin(s * math.pi)))[:, None])
            if feather:
                # Split the tips of a single sweep without moving its common root.
                n = unit(n + side*(uniform(-.042,.042)*s**2)[:,None])
            p = []
            for d in n:
                dist = np.maximum(0., 2. - 2. * (D @ d))
                nearest = np.argpartition(dist, 3)[:4]
                rad = np.average(radii[nearest], weights=1. / (.0003 + dist[nearest]))
                # Don't inherit cap thickness beyond the hair line.
                bare = sk.radius(d)
                p.append(max(bare + .001, bare + (rad - bare) * float(sstep(dist[nearest].min(), .014, .002))))
            smooth = np.array(p)
            smooth[1:-1] = (smooth[:-2] + smooth[2:] + 2 * smooth[1:-1]) / 4
            r = np.maximum(p, smooth)
            r += .0004 + (height * (1. - 2.6 * u*u) + uniform(.0003, .002)) * np.sin(s * 2.64)
            path = C + n * r[:, None]
            path += unit(np.gradient(path, axis=0)) * (uniform(-.006, .010) * s**3)[:, None]
            for _ in range(2):
                path[1:-1] += .21*(path[:-2]+path[2:]-2*path[1:-1])
            if feather:
                path += unit(np.gradient(path,axis=0))*(uniform(-.011,.005)*s**2)[:,None]
                ribbon(path, n, .00076 if fly else width*uniform(.90,1.32)/count, priority, fly=fly)
            else:
                ribbon(path, n, .00085 if fly else width * uniform(1.45, 1.83) / count, priority, fly=fly)

    def tendril(sign, length, fullness, bend, priority=0):
        """Curled temple strands, leaving the head just above the sideburn.
        Use horizontal skin queries below the temple so long strands don't trace the jaw."""
        steps = 19
        t = np.linspace(0., 1., steps)
        top = C[2] + .048
        h = top - length*t
        az = sign*(49. + 12.*sstep(t, 0., .36) + 3.*np.sin(t*5.6))
        n = dir_of(az, np.zeros_like(az))
        base = []
        for j, z in enumerate(h):
            rc = min(.103, sk.clear_r(float(az[j]), float(z), float(C[1])))
            # Carry the ends clear of the cheek as the skin recedes.
            r = max(rc + .004, .079 + .007*sstep(t[j], .06, .32))
            r += bend * math.sin(7.2*t[j]+.4*sign)*sstep(t[j], .06, .55)
            r = max(rc+.003, r)
            base.append(C + n[j]*r + (0., 0., z-C[2]))
        base = np.array(base)
        # Root follows the actual cap. No detached wisp when viewed from the side.
        q = unit(base[0]-C)
        anchor = P.reshape(-1, 3)[np.argmax(D @ q)]
        base += (anchor-base[0]) * sstep(t, .27, 0.)[:, None]
        for _ in range(3):
            base[1:-1] += .23 * (base[2:]+base[:-2]-2*base[1:-1])
        for i in range(fullness):
            side = i/(fullness-1) - .5
            offset = side*(.013 if female else .009)*(.9+.45*np.sin(math.pi*t))
            path = base + np.outer(offset, (sign*.59, .81, 0.))
            path[:, 2] += uniform(-.011, .017)*t**2
            path[:, 0] += sign*uniform(-.006, .005)*t**2
            path[:, 1] += uniform(-.005, .003)*np.sin(math.pi*t)
            normal = unit(n + (sign*uniform(-.22, .32), -.31, 0.))
            ribbon(path, normal, .0008 if i == 0 else uniform(.003, .0054), priority, fly=i==0)

    if sid == "swept":
        for i in range(4):
            lock([(-57, 50 + i*4), (-18, 46 + i*5), (8 + 5*i, 10 + i*5), (36 + i*6, (1 if female else 6) + i*3)], .021, .007 + .001*i, 8)
        lock([(-38, 37), (-56, 35), (-65, 24), (-69, -4)], .014, .004, 6)
        if female:
            tendril(1, .108, 6, .009)
    elif sid == "crop":
        # Broad, overlapping sweeps with a few fine split ends. No matching row of spikes.
        if female:
            tips = [(-48, 13), (-31, 20), (-14, 16), (2, 20), (13, 12), (23, 15),
                    (33, 8), (41, 11), (50, 4), (57, 2)]
            for i, (a, h) in enumerate(tips):
                lock([(-54+i*5, 54+i), (a-32, 45), (a-16, h+4), (a, h)],
                     .013, .004 + .0015*(i%3), 6, feather=True)
            tendril(1, .083, 5, .004)
        else:
            for a, h, slant in [(-43,15,13), (-29,21,11), (-18,14,17), (-5,18,25), (10,12,24), (24,16,12), (37,10,-8), (48,9,-14)]:
                lock([(a-slant, 61), (a-slant*.86, 43), (a+4, 28), (a, h)], .020, .005, 7)
    elif sid in ("slick", "undercut"):
        # Comb in shallow fans. Start inside the forelock and settle at different depths.
        hard = sid == "slick"
        for x in np.linspace(-.059, .059, 21):
            if hard and abs(x - st.part) < .005:
                continue
            for k in range(3):
                s = np.linspace(0., 1., 21)
                el = 29. - 8.*(x/.06)**2 + uniform(-2., 4.) + s*uniform(94., 116.)
                n = dir_of(np.zeros_like(s), el)
                roll = (-.115 if hard else (-.43 if female else -.265))
                n[:, 0] = (x + uniform(-.0028, .0028))/.094 * (1. - .36*s)
                n[:, 0] += (roll + uniform(-.047,.047))*np.sin(s*math.pi)
                n = unit(n)
                query = 2. - 2.*(n @ D.T)
                idx = np.argpartition(query, 4, axis=1)[:, :4]
                w = 1./(.00045 + np.maximum(0., np.take_along_axis(query, idx, axis=1)))
                r = (radii[idx]*w).sum(1) / w.sum(1)
                for _ in range(2):
                    r[1:-1] = (r[:-2] + 2*r[1:-1] + r[2:]) / 4
                lift = (.004 if hard else .008) * uniform(.76,1.25) * np.sin(s*math.pi)**1.3
                path = C + n * (r + lift - .001 + .0008*k)[:, None]
                ribbon(path, n, uniform(.005, .009), 0, closed=True)
        # Continue in a family of curved, near-parallel tracks over the rear.
        # Do not fan all tracks to the UV pole or run them over the clipped sides.
        for i, x in enumerate(np.linspace(-.79, .79, 62 if hard else 46)):
            s = np.linspace(0., 1., 17)
            start = uniform(68., 86.)
            end = (-34.+38.*x*x if hard else 22.+22.*x*x) + uniform(-3., 4.)
            el = (start + (end-start)*s)*D2R
            a = x + .09*np.sin(4.1*s+.8*x) - .105*np.sin(5.*s)*math.exp(-((x+.12)/.39)**2)
            a *= 1. - .18*s**3
            span = np.sqrt(1.-np.minimum(.96, a*a))
            n = np.stack([a, span*np.cos(el), span*np.sin(el)],axis=1)
            query = 2. - 2.*(n @ D.T)
            idx = np.argpartition(query, 4, axis=1)[:, :4]
            w = 1./(.0004 + np.maximum(0., np.take_along_axis(query,idx,axis=1)))
            r = (radii[idx]*w).sum(1)/w.sum(1)
            q = C + n*(r + .0026*np.sin(math.pi*s) - .00055)[:,None]
            q[1:-1] += .14*(q[:-2]+q[2:]-2.*q[1:-1])
            ribbon(q, n, uniform(.005,.008), 1, closed=True)
        if female and not hard:
            for i in range(2):
                lock([(12, 58), (-13, 46+i*4), (-42, 29+i*5), (-56, 13+i*5)], .011, .004, 5, feather=True)
        if female and hard:
            tendril(-1, .090, 4, .005)
    elif sid in ("long", "wavy"):
        part = 0 if sid=="long" else (23 if female else 12)
        for sign in (-1, 1):
            for j in range(2):
                h = 14 if sign*part < 0 else 22
                end = 49 + j*7
                lock([(part + sign*4, 43 + j*9), (part + sign*17, 37 + j*9),
                      (sign*(end-7), h+j*6), (sign*end, -10 - j*6)], .020, .008 if sid=="wavy" else .005, 7)
            length = .192 if sid=="long" else .176
            tendril(sign, length - (.019 if sign < 0 else 0.), 6 if female else 4, .014 if sid=="wavy" else .004)
    elif sid in ("bob", "shoulder"):
        bob = sid == "bob"
        part = (-17 if female else 8) if bob else -29
        for sign in (-1,1):
            # Slice the temples into graduated locks. None spans the full forehead.
            for j in range(3):
                end = sign*(43+7*j)
                a = part + (end-part)*(.25+.075*j)
                lock([(a, 42+j*5), (a+sign*12, 34+j*5), (end-sign*6, 19+j*5),
                      (end, -5-7*j)], .012 if female else .015, .004+.001*j, 5, feather=True)
        if bob:
            tips = [(4,19),(17,15),(28,14),(38,8),(48,3)] if female else [(-42,7),(-31,13),(-20,15),(-9,19),(27,16),(40,9)]
            for i,(a,h) in enumerate(tips):
                lock([(part,47+i*2), (.70*part+.30*a,33+i*2), (a*.68,h+4), (a,h)],
                     .012 if female else .016, .0045+.001*(i%2), 5, feather=True)
        else:
            for i,(a,h) in enumerate(((2,20),(17,17),(30,13),(41,10))):
                lock([(part+i*4,46+i*4), (-11+i*4,35+i*3), (a-16,h+5), (a,h)],
                     .011, .004+.001*i, 5, feather=True)
        if female:
            tendril(1, .139 if bob else .15, 6, .004)
    elif sid in ("bun", "braid", "ponytail", "topknot", "halfup"):
        if female:
            length = {"bun": .14, "braid": .154, "ponytail": .135, "topknot": .107, "halfup": .172}[sid]
            for sign in (-1, 1):
                tendril(sign, length*(.80 if sign < 0 else 1.), 6, .009 if sid=="ponytail" else .012)
                lock([(sign*11, 39), (sign*35, 28), (sign*57, 16), (sign*61, -6)], .012, .004, 5)
        elif sid in ("braid", "bun", "halfup"):
            lock([(-35, 34), (-47, 27), (-64, 6), (-65, -14)], .011, .003, 5)
        if sid == "bun" and female:
            for j in range(3):
                lock([(-34, 38+6*j), (4, 23+6*j), (47, 26+5*j), (79, 6+3*j)], .015, .005, 6)
        if sid == "braid":
            for sign in (-1, 1):
                for j in range(3):
                    lock([(sign*28, 31+j*5), (sign*58, 43+j*6), (sign*92, 13+j*7), (sign*146, 5+j*5)], .016, .005, 5)
        if sid == "halfup":
            # Fine overlapping sweeps rise along each side of the tied section.
            for sign in (-1, 1):
                for j in range(4):
                    lock([(sign*(49+3*j), 20+j*5), (sign*85, 22+j*6), (sign*126, 28+j*5),
                          (sign*177, st.pole[1]-3+j*2)], .014, .0045+.0007*j, 5, feather=True)

    # Trace the closed accessories, including the plait's alternating overpasses.
    for path, n, rad in guides.get("coil", []):
        for j in (-1, 0, 1):
            side = unit(np.cross(n, np.gradient(path, axis=0)))
            ribbon(path + n * (rad + .0006)[:, None] + side * (.003 * j), n, .005, 1)
    for path, n, rad in guides.get("weave", []):
        for j in range(0, len(path) - 10, 10):
            sl = slice(j, j + 14)
            ribbon(path[sl] + n[sl] * (rad[sl] + .0004)[:, None], n[sl], .006, 1)
    if "cascade" in guides:
        path, rad = guides["cascade"]
        for a in np.linspace(-1.8, 1.8, 12):
            s = np.linspace(0., 1., len(path))
            twist = a + .53*s
            n = np.stack([np.sin(twist), np.cos(twist), np.zeros_like(s)], axis=1)
            q = path + n*(rad + .002*s)[:, None]
            q[:, 2] -= s**3*uniform(.005, .024)
            ribbon(q, n, .008, 0)
    for path, rad in guides.get("lobes", []):
        s = np.linspace(0., 1., len(path))
        back = unit(np.cross([1.,0.,0.], np.gradient(path, axis=0)))
        for i in range(10):
            a = i*.6283 + .42*s
            normal = np.outer(np.sin(a), [1.,0.,0.]) + np.cos(a[:,None])*back
            q = path + normal*(rad + uniform(.001,.004)*s)[:,None]
            q[:,2] -= uniform(.003,.022)*s**3
            ribbon(q, normal, .001 if i%5==0 else .006, 1, fly=i%5==0)
    if "tail" in guides:
        path, rad = guides["tail"]
        for i in range(24 if st.braid else 40):
            s = np.linspace(0., 1., len(path))
            a = i * 2.39996 + s * uniform(-.42, .72)
            back = unit(np.cross([1., 0., 0.], np.gradient(path, axis=0)))
            n = np.outer(np.sin(a), [1., 0., 0.]) + np.cos(a[:, None]) * back
            q = path + n * (rad + uniform(.001, .006) * s**.8)[:, None]
            q += np.outer(s**3, unit(path[-1] - path[-2]) * uniform(-.011, .024))
            ribbon(q, n, .0011 if i%7 == 0 else uniform(.005, .010), 1, fly=i%7 == 0)

    pc = _grid_fn(P, True)
    if fa is not None:
        cols = fa["cols"]
        G = np.concatenate([P[:, cols], fa["P"][1:]], axis=0)
        pos = _grid_fn(G, False)
        m, n = len(G) - 1, len(cols)
        # Inner veil bridges the entire weld. Feather the hem with a second,
        # staggered set of shorter overlapping cards, including the face edges.
        for i in range(n + 1):
            x = (n - 1.) * i / n
            start = uniform(.32, .57) * nv
            on_grid(pos, x, start, m, int((m-start)*(.94 if sid=="wavy" else .83))+1, uniform(.011, .015), uniform(.0017, .0030),
                    uniform(.009, .021) if sid != "bob" else uniform(.005, .012), 0)
        for i in range(n + 6):
            x = (i - 8 + uniform(.1, .9)) * (n - 1) / (n - 2)
            edge = i < 8
            if edge:
                x = (.1 if i % 2 else n-1.1) + uniform(-.16, .16)
            start = uniform(.60, 1.06) * nv
            accent = sid == "wavy" and not edge and (i-8) % 5 == 2
            end = m - uniform(.05, .46 if sid=="shoulder" else .29) * (m - nv)
            if sid == "bob":
                end = m - uniform(.04,.30 if female else .43)*(m-nv)
                accent = (i % 3 == 0)
            elif sid == "shoulder":
                accent = (i % 3 == 1)
            on_grid(pos, x, start, end, int((end-start)*.82)+1, uniform(.006, .011), uniform(.003, .007),
                    uniform(.006, .013 if sid == "bob" else .023), 0 if edge or accent else 1, uniform(-.55, .55) * st.card_sway)
        for i in range(18):
            x = (n - 1.) * i / 17
            on_grid(pos, x, nv - 2., m, m-nv+2, uniform(.0008, .0016), uniform(.003, .008),
                    uniform(.006, .016), 0 if i % 3 == 0 else 1, uniform(-.8, .8), fly=True)
    for i in range(nu):
        if fa is not None and cap["hang"][i]:
            # Stagger the crown coverage across the weld. Shorter overlapping locks
            # on half-up follow the gathering rather than forming a second level rim.
            if i % 3 == 0 and sid != "halfup":
                on_grid(pc, i, uniform(.71,.99)*nv, .09*nv, nv, .009, .002, 0., 2, closed=True)
            continue
        azimuth = abs(cap["edge_az"][i])
        if sid in ("slick", "undercut") and azimuth >= 113.:
            continue
        bang = cap["bang"][i]
        end = nv if bang else nv * uniform(.90, .963)
        if st.flat_sides:
            margin = uniform(1., 6.) if sid in ("topknot","undercut") else uniform(-8., 5.)
            while end > 1.:
                az, el = az_el(unit(pc(end, i) - C))
                if el >= fade_line(st, az) + margin:
                    break
                end -= .25
        if end < 3.7:
            continue
        if sid in ("topknot", "undercut"):
            # Graded, close-lying strands only above the guard line. Eliminate
            # the secondary row of dangling, randomly extended guard tips.
            on_grid(pc, i, end, uniform(.075,.16)*nv, int(end)+1, uniform(.004,.008),
                    uniform(.00065,.00145), 0., 1, uniform(-.33,.33), closed=True)
            continue
        if sid=="crop" and female and bang:
            on_grid(pc, i, .25*end, uniform(.74,.92)*end, 11, uniform(.003,.006),
                    uniform(.001,.0025), .004, 1, uniform(.5,1.4))
            continue
        loose = mode == "loose" or bang
        if bang and sid == "crop":
            end *= uniform(.88, .973)
        start = uniform(.10, .25) * nv
        if not loose:
            start, end = end, start
        on_grid(pc, i, start, end, int(abs(end-start))+2, uniform(.006, .011),
                uniform(.0012, .0028), uniform(.002, .007) if loose else 0., 1,
                drift=uniform(-1.8, 1.8) if sid=="slick" else uniform(-.6,.6), closed=not loose)
        if loose:
            on_grid(pc, i + .5, .23*end, uniform(.68,.86)*end, 10, uniform(.005, .009), uniform(.002, .004),
                    uniform(.003, .009), 2, uniform(-1.6, 1.6))
        if st.flat_sides and i % 2 == 0:
            # Soft transition across the guard line, interleaved fine lengths.
            boundary = max(start, end)
            on_grid(pc, i+.35, max(1., boundary-3.5), min(.97*nv, boundary+uniform(1.3, 3.1)),
                    8, uniform(.003,.007), .0011, .002, 1, uniform(-.75,.75))
        if i % 3 == 1:
            on_grid(pc, i + .25, start, end, 10, uniform(.0007, .0014), .002, .004 if loose else 0.,
                    1, uniform(-1.4, 1.4), fly=True, closed=not loose)

    verts, faces, fuv = [], [], []
    for priority, _, pts, u, v in sorted(queue, key=lambda item: item[:2]):
        cost = 2 * (len(pts) - 1)
        if cost > budget:
            continue
        budget -= cost
        base = len(verts)
        verts.extend(map(tuple, pts.reshape(-1, 3)))
        for j in range(len(pts)-1):
            a = base + 2*j
            faces.append((a, a+2, a+3, a+1))
            fuv.append(((u[0], v[j]), (u[0], v[j+1]), (u[1], v[j+1]), (u[1], v[j])))
    log("hair", sid, len(faces)*2, "card triangles,", budget, "unused")
    if not faces:
        return None
    me = bpy.data.meshes.new("cards")
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new("cards", me)
    bpy.context.scene.collection.objects.link(o)
    lay = me.uv_layers.new(name="UVMap")
    uv = np.zeros((len(me.loops), 2), dtype=np.float32)
    for poly, fu in zip(me.polygons, fuv):
        for li, q_ in zip(poly.loop_indices, fu):
            uv[li] = q_
    lay.data.foreach_set('uv', uv.ravel())
    for p_ in me.polygons:
        p_.use_smooth = True
    return o


def weight_hair(o, arm, fall_from=1.585, fall_to=1.47):
    """rigid to the head above the nape; a hanging length is shared with the neck and the upper back"""
    co = get_co(o)
    z = co[:, 2]
    wh = sstep(z, fall_to + 0.03, fall_from)
    wn = (1 - wh) * sstep(z, fall_to - 0.08, fall_to + 0.03) * 0.6
    ws = 1 - wh - wn
    o.vertex_groups.clear()
    for name, w in (("Head", wh), ("neck_01", wn), ("spine_03", ws)):
        idx = np.nonzero(w > 0.004)[0]
        if len(idx) == 0:
            continue
        vg = o.vertex_groups.new(name=name)
        for i in idx:
            vg.add([int(i)], float(w[i]), 'REPLACE')
    rebind(o, arm)
