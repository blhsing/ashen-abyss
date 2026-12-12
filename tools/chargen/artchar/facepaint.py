"""facepaint -- numpy painters of the head (offline: Blender's bundled Python + Pillow, see imgio.py).

They work on the baked maps of the head in the body skin atlas of its sex (_work/headb_<sex>_maps.npz: position,
normal, occlusion, the clean skin bake) and the landmarks of the base shape, so everything is painted in 3D and lands on
the right texels of either sex. All colours are display-encoded (sRGB) unless a name ends in _lin.

   python facepaint.py layer [f|m] -> _work/headlayer_<sex>.npz  (colour / normal / orm of the head islands + blend weight)
                                     game/assets/chars/face/tint_mask_<sex>.png
                                     _work/tex/preview_<sex>_{c,n,orm}.png (the head layer over plain skin, for look-dev)
   python facepaint.py brows      -> game/assets/chars/face/brow_<style>.png
"""
import os, sys, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgio as io
import skin_detail as skin
from imgio import sstep

WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_work")
FACE = r"Y:\game\assets\chars\face"
LUMW = np.array((0.2126, 0.7152, 0.0722), dtype=np.float32)

# the reference skin tone every skin texture (bodies and heads) is baked at; tones are multipliers relative to it
R0 = np.array((0.74, 0.56, 0.46), dtype=np.float32)
IRIS_RADIUS = 0.00595      # metres on the frontal projection, independent of the stock ball size


class Maps:
    """the baked maps of one head, FLATTENED to the texels that belong to it (head islands + bake margin);
    with eyes=True the same for the eyeball islands"""

    def __init__(self, sex, eyes=False):
        self.sex = sex
        d = np.load(os.path.join(WORK, "headb_%s_maps.npz" % sex))
        self.size = d["cov"].shape[0]
        with open(os.path.join(WORK, "head_%s_lm.json" % sex)) as f:
            lm = json.load(f)
        self.eye_islands = lm.pop("eye_islands")
        self.lm = {k: (np.array(v, dtype=np.float32) if isinstance(v, list) else float(v)) for k, v in lm.items()}
        if eyes:
            pos = d["epos"].astype(np.float32)
            self.mask = np.abs(pos).sum(-1) > 1e-6
            self.idx = np.nonzero(self.mask)
            self.pos = pos[self.idx]
            self.cov = d["ecov"][self.idx] > 0.5
        else:
            self.mask = d["valid"] > 0.5
            self.idx = np.nonzero(self.mask)
            for k in ("pos", "nrm", "bd", "srcc", "ao", "occ", "skc", "orm", "normal"):
                setattr(self, k, d[k][self.idx].astype(np.float32))
            self.cov = d["cov"][self.idx] > 0.5
        self.X, self.Y, self.Z = self.pos[:, 0], self.pos[:, 1], self.pos[:, 2]
        self.AX = np.abs(self.X)

    def unflat(self, v, fill=0.0):
        out = np.full((self.size, self.size) + v.shape[1:], fill, dtype=np.float32)
        out[self.idx] = v
        return out

    def blur(self, v, r):
        """blur of a per-texel value inside the islands (normalised, so the empty atlas round them does not leak in)"""
        num = io.blur(self.unflat(v), r)
        den = np.maximum(io.blur(self.mask.astype(np.float32), r), 1e-4)
        return (num / den[..., None] if num.ndim == 3 else num / den)[self.idx]

    def g(self, c, r):
        """gaussian weight of every texel round the 3D point c (radii r), for the x > 0 side and its mirror image"""
        c = np.asarray(c, dtype=np.float32)
        r = np.broadcast_to(np.asarray(r, dtype=np.float32), (3,))
        return np.exp(-0.5 * (((self.AX - abs(c[0])) / r[0]) ** 2 + ((self.Y - c[1]) / r[1]) ** 2 + ((self.Z - c[2]) / r[2]) ** 2))

    def g0(self, c, r):
        """same without mirroring (midline features)"""
        c = np.asarray(c, dtype=np.float32)
        r = np.broadcast_to(np.asarray(r, dtype=np.float32), (3,))
        return np.exp(-0.5 * (((self.X - c[0]) / r[0]) ** 2 + ((self.Y - c[1]) / r[1]) ** 2 + ((self.Z - c[2]) / r[2]) ** 2))

    def eye_d(self):
        """distance of every texel to the surface of the eyeball of its side (metres; < 0 inside)"""
        e = self.lm["eye"]
        return np.sqrt((self.AX - e[0]) ** 2 + (self.Y - e[1]) ** 2 + (self.Z - e[2]) ** 2) - self.lm["er"]

    def front(self, a=0.030, b=0.0):
        """1 on the front of the face, 0 behind the ear line"""
        y0 = self.lm["ear_base"][1]
        return sstep(self.Y, y0 - b, y0 - a)


def lum(c):
    return (c * LUMW).sum(-1)


def mix(a, b, t):
    t = np.asarray(t, dtype=np.float32)
    if t.ndim == a.ndim - 1:
        t = t[..., None]
    return a * (1 - t) + np.asarray(b, dtype=np.float32) * t


def mul(a, col, t):
    """multiply by a colour with strength t"""
    return mix(a, a * np.asarray(col, dtype=np.float32), t)


def V(*a):
    return np.array(a, dtype=np.float32)


# ---------------------------------------------------------------------------------------------- lips
def lip_mask(M):
    """(vermilion mask, inner-mouth mask) from the redness of the source painting inside the mouth zone"""
    lm = M.lm
    s = M.srcc
    red = (s[:, 0] - s[:, 1]) / np.maximum(s[:, 0] + s[:, 1], 1e-3)
    zone = sstep(M.AX, lm["mcorner"][0] + 0.007, lm["mcorner"][0] + 0.001) * sstep(M.Z, lm["li"][2] - 0.006, lm["li"][2] - 0.002) * \
        sstep(M.Z, lm["ls"][2] + 0.006, lm["ls"][2] + 0.002) * sstep(M.Y, lm["sto"][1] + 0.030, lm["sto"][1] + 0.018)
    skin_red = float(np.median(red[M.cov & (M.front() > 0.9)]))
    L = sstep(red, skin_red + 0.045, skin_red + 0.095) * zone
    L = M.blur(L, 2)
    kq = (lm["mcorner"][1] - lm["sto"][1]) / max(float(lm["mcorner"][0]) ** 2, 1e-9)        # the lips curve back towards the corners
    deep = M.Y - (lm["sto"][1] + kq * M.X ** 2)
    inner = sstep(deep, 0.0085, 0.0125) * (M.AX < lm["mcorner"][0] + 0.004) * (np.abs(M.Z - lm["sto"][2]) < 0.014) * (M.Y < lm["sto"][1] + 0.05)
    return np.clip(L, 0, 1), np.clip(M.blur(inner.astype(np.float32), 1), 0, 1)


# ---------------------------------------------------------------------------------------------- base skin
LOOK = {
    "f": dict(lip=(0.955, 0.750, 0.815), blush=0.17, lash=0.78, lash_low=0.38, lid_shade=0.12, keep=0.24),
    "m": dict(lip=(0.915, 0.805, 0.855), blush=0.11, lash=0.68, lash_low=0.32, lid_shade=0.09, keep=0.21),
}


def skin_median(M):
    """median colour of the clean baked skin on the front of the face (what the reference tone R0 stands for)"""
    ref = M.cov & (M.front() > 0.9) & (M.ao > 0.9)
    median = np.median(M.skc[ref], axis=0)
    if not np.all(np.isfinite(median) & (median > 1e-4)):
        raise ValueError("No valid reference skin in head bake for " + M.sex)
    return median


def paint_base(M):
    """the clean, pretty skin of the head at the reference tone R0 -> ((N, 3) colour, masks)"""
    lm, sex = M.lm, M.sex
    K = LOOK[sex]
    skc = M.skc
    # the baked clean skin, brought to the reference tone; its painted hue shifts are kept only in part
    med = skin_median(M)
    norm = skc / med * R0
    lu = lum(skc)
    lu = np.maximum(lu, M.blur(lu, 4) * 0.985)             # the scattered moles of the source look go: clear skin
    flat = R0 * (lu / lum(med))[:, None] ** 0.8
    norm = norm * (lu / np.maximum(lum(skc), 1e-4))[:, None]
    # (the source paints a hair shadow on the scalp and a band at the hair line: none of that is kept, the head may be bald)
    ear_zone = sstep(M.AX, lm["ear_base"][0] - 0.006, lm["ear_base"][0] + 0.002) * M.g(lm["ear"], (1.0, 0.035, 0.045))
    scalp = np.maximum(sstep(M.Z, lm["fore"][2] - 0.012, lm["fore"][2] + 0.012), (1.0 - M.front(0.045, 0.005)) * (1.0 - ear_zone))
    col = mix(flat, norm, K["keep"] * (1.0 - scalp))
    col = mix(col, R0 * (0.90 + 0.10 * M.ao[:, None]), scalp * 0.85)
    # Protect the underside of the jaw, ear folds and nape from double AO.
    # Retain the deeper cavities of the mouth, nose and eye sockets.
    join = sstep(M.bd, 0.050, 0.018)
    protect = np.maximum.reduce([join, ear_zone, scalp, sstep(M.Z, lm["pog"][2], lm["menton"][2])])
    safe = R0 * (1 + 0.115 * np.tanh((col / R0 - 1) * 4.8))
    col = mix(col, safe, protect)
    # ---- soft zones
    cheek = M.g(lm["cheek"] + V(0.004, 0.0, 0.004), (0.020, 0.030, 0.016)) * M.front()
    col = mul(col, (1.10, 0.90, 0.90), cheek * K["blush"] * 2.0)
    nose = M.g0(lm["tip"], (0.012, 0.014, 0.010))
    nose_all = np.exp(-0.5 * (M.X / 0.016) ** 2) * sstep(M.Z, lm["nasion"][2], lm["tip"][2] + 0.012) * sstep(M.Z, lm["subn"][2] - 0.006, lm["subn"][2] + 0.002) * M.front()
    col = mix(col, flat, nose_all * 0.75 * (1.0 - scalp))                               # the painted red nose of the source goes
    col = mul(col, (1.055, 0.955, 0.940), nose * 0.72)
    ears = M.g(lm["ear"], (0.020, 0.030, 0.035)) * sstep(M.AX, lm["ear_base"][0] - 0.004, lm["ear_base"][0] + 0.004)
    col = mul(col, (1.08, 0.92, 0.90), ears * 0.45)
    fore = M.g0(lm["fore"], (0.045, 0.03, 0.025))
    col = mul(col, (1.03, 1.02, 0.97), fore * 0.5)
    # ---- eyes: soft shade in the socket, lash line along the lid margins
    d = M.eye_d()
    e = lm["eye"]
    near_eye = M.g(e + V(0, -lm["er"], 0), (0.020, 0.02, 0.014)) * M.front()
    upper = sstep(M.Z, e[2] - 0.001, e[2] + 0.004)
    col = mul(col, (0.78, 0.66, 0.66), near_eye * upper * K["lid_shade"] * 2.2)
    col = mul(col, (0.93, 0.88, 0.89), near_eye * (1 - upper) * 0.12)
    margin = sstep(d, 0.0019, 0.0006) * sstep(d, -0.0016, -0.0004) * M.front()
    up = 0.60 * sstep(-M.nrm[:, 2], -0.10, 0.35) + 0.40 * upper
    xin, xout = lm["can_in"][0], lm["can_out"][0]
    along = sstep(M.AX, xin - 0.001, xin + 0.006)                                   # thin at the inner corner
    lash_u = margin * up * (0.35 + 0.65 * along)
    lash_l = margin * (1 - up) * (0.45 + 0.55 * sstep(M.AX, xin + 0.004, xout - 0.006))
    lashc = V(0.070, 0.045, 0.040)
    col = mix(col, lashc, np.clip(lash_u * K["lash"], 0, 1))
    lower = (1 - upper) * (1 - up) * near_eye
    lash_l *= sstep(d, -0.00025, 0.00065)
    col = mix(col, (0.245, 0.150, 0.122), lash_l * K["lash_low"])
    wet = lower * np.exp(-0.5 * ((d + 0.00012) / 0.00032) ** 2)
    col = mix(col, (0.84, 0.625, 0.56), wet * 0.32)
    # the wet rim / inside of the lids: flesh pink
    inside = sstep(d, -0.0004, -0.0016) * near_eye
    col = mix(col, (0.40, 0.22, 0.21), np.clip(inside, 0, 1) * 0.85)
    # ---- lips
    L, inner = lip_mask(M)
    # Reconstruct vermilion relative to adjacent skin. Suppress the source
    # lipstick, retaining its vertical relief and a softer, lighter lower lip.
    L = 0.65 * L + 0.35 * M.blur(L, 3)
    src_l = lum(M.srcc)
    det = np.clip(src_l / np.maximum(M.blur(src_l, 5), 1e-3), 0.82, 1.18)
    roll = M.g0(lm["li"] + V(0, 0, 0.003), (0.013, 0.010, 0.003))
    upper_lip = sstep(M.Z, lm["sto"][2] - 0.001, lm["sto"][2] + 0.002)
    shade = 1 - 0.075 * upper_lip - 0.12 * (1 - M.ao) + 0.045 * roll
    local = R0 * np.clip(M.blur(lum(flat), 9) / lum(R0), 0.94, 1.03)[:, None]
    lips = local * V(*K["lip"]) * (shade * (1 + 0.46 * (det - 1)))[:, None]
    col = mix(col, lips, L)
    col = mix(col, (0.185, 0.075, 0.065), inner)
    grain, rough = skin.microstructure(M.pos)
    col *= grain
    col = mul(col, (1.02, 0.975, 0.965), M.g0(lm["pog"], (0.016, 0.016, 0.014)))
    # ---- shadowed folds read warm, not grey
    occl = np.clip(1.0 - M.ao, 0, 1)
    col = mul(col, (0.80, 0.62, 0.60), occl * (0.23 - 0.15 * protect))
    return np.clip(col, 0, 1).astype(np.float32), dict(lips=L, roll=roll, wet=wet, protect=protect, rough=rough)


# ---------------------------------------------------------------------------------------------- eyes
def paint_eyes(E, sclera=(0.595, 0.558, 0.527), pupil=0.41, ring=0.56, seed=5):
    """the eyeballs in their islands -> (colour (N, 3), iris mask (N,)).
    The warm grey iris has a lit midtone around 0.43 linear. The game recolours it as
    luminance x eye colour (char.gdshader `iris`, tint mask G); the catch lights are left out of the mask."""
    lm = E.lm
    rng = np.random.RandomState(seed)
    e = lm["eye"]
    d = np.stack([E.AX - e[0], E.Y - e[1], E.Z - e[2]], axis=1)                 # both eyes folded onto the x > 0 one ...
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    sx = np.sign(E.X)
    th = np.degrees(np.arccos(np.clip(-d[:, 1], -1, 1)))
    ux = d[:, 0] * sx                                                             # ... but not mirrored: world left / right
    uz = d[:, 2]
    lat = np.maximum(np.hypot(ux, uz), 1e-9)
    t = th / math.degrees(math.asin(IRIS_RADIUS / lm["er"]))  # 1 at the rim of the iris
    cu, cv = ux / lat * t, uz / lat * t                                           # iris-plane coordinates (1 = rim)
    phi = np.arctan2(uz, ux)
    # Shadow across the whole ball follows the curve of the upper lid and
    # deepens at the canthi. Model in millimetres so changing the iris has
    # no effect on lid placement. Keep some warm reflected light below.
    x, z = d[:, 0] * lm["er"] * 1000, uz * lm["er"] * 1000
    edge = sstep(th, 24.0, 65.0)
    corner = sstep(np.abs(x), 6, 14)
    arch = 3.7 - 0.022 * x ** 2 + 0.045 * x
    upper = sstep(z - arch, -5.5, 1.8)
    lower = sstep(-z + 0.021 * x ** 2, 3.0, 9.5)
    shadow = (1 - 0.34 * upper) * (1 - 0.19 * lower) * (1 - 0.12 * corner)
    pink = np.clip(0.5 * edge + 0.6 * sstep(-x, 5, 13) + 0.18 * lower, 0, 1)
    scl = V(*sclera) * (1 - 0.15 * edge[:, None])
    scl = mul(scl, (1.06, 0.895, 0.865), pink)
    scl *= 1 + 0.028 * (io.vnoise(E.pos, 340, seed) - 0.5)[:, None]

    # Broken radial fibres and a scalloped collarette. Periodic in angle,
    # with independent crypts in each eye. Avoid a black outline at the rim.
    phi += np.where(sx < 0, 1.31, 0.0).astype(np.float32)

    def fibres(count, angle):
        values = rng.rand(count).astype(np.float32) - 0.5
        a = angle * (count / (2 * np.pi))
        i = np.floor(a).astype(int)
        return values[i % count] * (1 - (a - np.floor(a))) + values[(i + 1) % count] * (a - np.floor(a))

    coarse = fibres(37, phi)
    fine = fibres(103, phi + 0.08 * coarse * t)
    crypts = io.vnoise(np.stack([np.cos(phi) * 5, np.sin(phi) * 5, t * 4], -1), 1, seed, 2) - 0.5
    L = 0.686 + 0.125 * coarse + 0.095 * fine + 0.165 * crypts
    L += 0.077 * np.exp(-0.5 * ((t - ring - 0.07 * coarse) / 0.065) ** 2)
    L *= 1 - 0.45 * sstep(t + 0.025 * coarse, 0.78, 1.025)
    iris = L[:, None] * V(1.025, 1.0, 0.963)
    pupil_mask = sstep(t, pupil + 0.051, pupil - 0.04)
    iris = mix(iris, (0.055, 0.043, 0.039), pupil_mask)
    a_iris = sstep(t, 1.095, 0.93)
    col = mix(scl, iris, a_iris) * shadow[:, None]

    # One narrow, slightly tilted reflection, consistent across both eyes.
    dx = cu + 0.31
    dy = cv - 0.34 - 0.16 * dx
    glint = np.exp(-0.5 * ((dx / 0.125) ** 2 + (dy / 0.050) ** 2))
    col = mix(col, (0.87, 0.835, 0.795), 0.63 * glint)
    # Keep the pupil transition tinted until it is nearly black. Otherwise
    # a pale halo appears on dark colours where both masks feather.
    g = a_iris * (0.99 - 0.028 * sstep(t, 0.7, 0.40)) * sstep(t, pupil - 0.043, pupil - 0.012)
    g *= 1 - sstep(glint, 0.03, 0.42)
    return np.clip(col, 0, 1).astype(np.float32), g.astype(np.float32)


def head_layer(sex):
    """everything of the head that goes into a class atlas -> dict of full-atlas arrays:
    col, nrm, orm (H, W, 3), w (H, W) = how much of the layer replaces the class bake (0 at the neck border -> 1),
    tint (H, W, 3) = the tint mask (R skin, G iris)"""
    M = Maps(sex)
    E = Maps(sex, eyes=True)
    col, masks = paint_base(M)
    ecol, eg = paint_eyes(E)
    S = M.size
    out = dict(col=np.zeros((S, S, 3), np.float32), nrm=np.zeros((S, S, 3), np.float32), orm=np.zeros((S, S, 3), np.float32), w=np.zeros((S, S), np.float32))
    out["col"][M.idx] = col
    protect = masks["protect"]
    out["nrm"][M.idx] = skin.soften_normal(M.normal, 0.81 - 0.44 * protect)
    orm = M.orm.copy()
    lmk = M.lm
    tz = np.clip(M.g0(lmk["tip"], (0.020, 0.03, 0.026)) + M.g0(lmk["glab"] + V(0, 0, 0.022), (0.032, 0.04, 0.022)) * 0.8 + M.g0(lmk["pog"], (0.018, 0.02, 0.014)) * 0.5, 0, 1)
    orm[:, 0] = 1 - (1 - np.clip(orm[:, 0], 0, 1)) * (0.41 - 0.31 * protect)
    rough = 0.65 + 0.42 * (orm[:, 1] - 0.56) + masks["rough"] - 0.074 * tz
    rough = np.clip(rough, 0.50, 0.82)
    rough += masks["lips"] * (0.54 - 0.085 * masks["roll"] - rough)
    orm[:, 1] = rough + masks["wet"] * (0.34 - rough)
    orm[:, 2] = 0
    out["orm"][M.idx] = orm
    out["w"][M.idx] = sstep(M.bd, 0.003, 0.022)
    out["col"][E.idx] = ecol
    out["nrm"][E.idx] = V(0.5, 0.5, 1.0)
    # Reduce the broad stage reflection on the sclera, keep a corneal sheen.
    radius = np.hypot(E.AX - E.lm["eye"][0], E.Z - E.lm["eye"][2])
    eye_rough = 0.365 + 0.115 * sstep(radius, IRIS_RADIUS * 0.80, IRIS_RADIUS * 1.55)
    out["orm"][E.idx] = np.stack([np.ones_like(eg), eye_rough, np.zeros_like(eg)], axis=1)
    out["w"][E.idx] = 1.0
    tint = np.zeros((S, S, 3), np.float32)
    tint[..., 0] = 1.0
    tint[E.idx] = np.stack([np.zeros_like(eg), eg, np.zeros_like(eg)], axis=1)
    out["tint"] = tint
    out["med"] = skin_median(M)
    return out


# ---------------------------------------------------------------------------------------------- brows
# The brow mesh of a head maps u = 0..1 from the head of the brow (nose side) to its tail, v = 0..1 over a band of
# BROW_BAND metres centred on the neutral brow line through the three brow landmarks: one picture fits both sexes.
BROW_BAND = 0.024
BROW_PX = (512, 224)
BROWS = [
    # id, zh-TW, thickness mm at the head, arch mm, tail mm (+ up), head mm (+ up), length 0..1, ragged, peak position
    ("soft", "柔弧眉", dict(t=5.8, arch=1.4, tail=-0.8, head=0.0, length=0.95, rag=0.30, peak=0.58)),
    ("thin", "細彎眉", dict(t=4.0, arch=2.2, tail=-0.6, head=0.4, length=0.97, rag=0.18, peak=0.60)),
    ("straight", "平直眉", dict(t=6.8, arch=0.2, tail=0.5, head=0.0, length=0.93, rag=0.30, peak=0.55)),
    ("thick", "濃眉", dict(t=8.8, arch=0.6, tail=0.0, head=0.0, length=0.97, rag=0.40, peak=0.55)),
    ("sword", "劍眉", dict(t=7.4, arch=1.6, tail=2.4, head=-1.4, length=0.95, rag=0.28, peak=0.74)),
    ("bushy", "粗獷眉", dict(t=10.5, arch=0.4, tail=-0.6, head=0.5, length=1.00, rag=0.85, peak=0.50)),
    ("slit", "斷眉", dict(t=7.6, arch=1.0, tail=0.8, head=-0.4, length=0.95, rag=0.32, peak=0.60, gap=0.68)),
    ("faint", "淡眉", dict(t=5.0, arch=0.9, tail=-0.4, head=0.0, length=0.90, rag=0.22, peak=0.56, sparse=0.55)),
]


def brow_texture(t=6.0, arch=1.0, tail=0.0, head=0.0, length=0.95, rag=0.3, peak=0.56, gap=None, sparse=1.0, seed=3):
    """one brow as hair strokes -> PIL RGBA (BROW_PX): RGB = neutral light grey strands, A = coverage (alpha scissor)"""
    from PIL import Image, ImageDraw, ImageFilter
    SS = 4
    W, H = BROW_PX[0] * SS, BROW_PX[1] * SS
    mm = H / (BROW_BAND * 1000.0)                      # pixels per millimetre (vertical)
    wide_mm = 54.0                                     # the u range is about this long on the face
    mmx = W / wide_mm
    rng = np.random.RandomState(seed)

    def centre(u):                                     # mm above the neutral line
        a = np.clip(u / peak, 0, 1)
        b = np.clip((u - peak) / max(1e-6, length - peak), 0, 1)
        return np.where(u < peak, head + (arch - head) * (1 - (1 - a) ** 1.7), arch + (tail - arch) * b ** 1.6)

    def thick(u):
        return t * (0.80 + 0.20 * np.clip(u / 0.16, 0, 1)) * (1.0 - 0.82 * np.clip((u - 0.28) / max(1e-6, length - 0.28), 0, 1) ** 1.3)

    img = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(img)
    grey = Image.new("L", (W, H), 112)
    dg = ImageDraw.Draw(grey)
    # Underpaint stays below the 0.5 scissor. Only actual hairs clear it.
    us = np.linspace(0.02, length - 0.02, 80)
    top = [(u * W, H / 2 - (float(centre(u)) + float(thick(u)) * 0.36) * mm) for u in us]
    bot = [(u * W, H / 2 - (float(centre(u)) - float(thick(u)) * 0.36) * mm) for u in us[::-1]]
    dr.polygon(top + bot, fill=int(87 * sparse))
    img = img.filter(ImageFilter.GaussianBlur(1.6 * SS))
    dr = ImageDraw.Draw(img)
    # strokes: hairs grow up and outwards at the head of the brow and lie down along the tail
    n = int(780 * sparse * (t / 6.0) ** 0.7)
    for i in range(n):
        u = rng.rand() ** 0.85 * length
        if u < 0.012 or rng.rand() > 0.6 + 0.4 * min(u / 0.085, (length - u) / 0.10, 1.0):
            continue
        if gap is not None and abs(u - gap) < 0.022 + 0.01 * rng.rand():
            continue
        th_ = float(thick(u))
        off = (rng.rand() - 0.5) * th_ * (1.0 + rag * 0.5 * rng.randn())
        x0 = u * W
        y0 = H / 2 - (float(centre(u)) + off) * mm
        ang = math.radians(62.0 - 54.0 * min(1.0, u / max(1e-6, length * 0.75)) + (8.0 + 18.0 * rag) * rng.randn())
        if off < 0:                                    # the lower hairs sweep up into the brow
            ang += math.radians(10.0)
        ln = (2.4 + 2.2 * rng.rand()) * (0.7 + 0.5 * rag) * (1.0 - 0.45 * u)
        pts = []
        for k in range(5):
            s_ = k / 4.0
            a2 = ang - math.radians(22.0) * s_ * s_
            pts.append((x0 + math.cos(a2) * ln * s_ * mmx, y0 - math.sin(a2) * ln * s_ * mm))
        # Narrow tips and a range of strand values break up pale brows.
        width = SS * (0.85 + 0.47 * rng.rand())
        value = 94 + 60 * rng.rand()
        for k in range(4):
            w = max(1, round(width * (1.0, 0.94, 0.74, 0.48)[k]))
            dr.line(pts[k:k + 2], fill=250, width=w)
            dg.line(pts[k:k + 2], fill=int(value + 4 * k), width=w)
    a = np.asarray(img.resize(BROW_PX, Image.LANCZOS), dtype=np.float32) / 255.0
    g = np.asarray(grey.filter(ImageFilter.GaussianBlur(0.26 * SS)).resize(BROW_PX, Image.LANCZOS), dtype=np.float32) / 255.0
    # nothing may touch the border of the picture: the sampler repeats, a brow would show again at the far end of the mesh
    wx = np.clip(np.minimum(np.arange(BROW_PX[0]), BROW_PX[0] - 1 - np.arange(BROW_PX[0])) / (0.03 * BROW_PX[0]) - 0.4, 0, 1)
    wy = np.clip(np.minimum(np.arange(BROW_PX[1]), BROW_PX[1] - 1 - np.arange(BROW_PX[1])) / (0.05 * BROW_PX[1]) - 0.4, 0, 1)
    a = a * wy[:, None] * wx[None, :]
    if gap is not None:
        a *= sstep(np.abs(np.linspace(0, 1, BROW_PX[0]) - gap), 0.009, 0.018)[None, :]
    rgba = np.stack([g, g, g, np.clip(a, 0, 1)], axis=2)
    return Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA")


# ---------------------------------------------------------------------------------------------- palettes
from facepaint_colours import SKIN_TONES, HAIR_COLOURS, EYE_COLOURS, HAIR_MEAN, hexc


def colour_of(table, cid):
    for row in table:
        if row[0] == cid:
            return np.array(row[2], np.float32)
    raise KeyError(cid)


def recolor_skin(col, tone):
    """what the game does to the skin for a tone: per-channel ratio in linear light against the reference tone"""
    k = io.srgb2lin(np.asarray(tone, np.float32)) / io.srgb2lin(R0)
    return io.lin2srgb(io.srgb2lin(col) * k).astype(np.float32)


def recolor_hair(col, colour):
    """what the game does to hair, beard and brows: desaturate, then x colour / mean luminance (linear light)"""
    lin = io.srgb2lin(col)
    l = (lin * np.array((0.299, 0.587, 0.114), np.float32)).sum(-1, keepdims=True)
    ml = float((io.srgb2lin(np.asarray(HAIR_MEAN, np.float32)) * np.array((0.299, 0.587, 0.114))).sum())
    return io.lin2srgb(l * io.srgb2lin(np.asarray(colour, np.float32)) / ml).astype(np.float32)


def recolor_iris(col, g, colour):
    """what the game does to the iris: mix(base, luminance x colour x 2.2, mask G) in linear light"""
    lin = io.srgb2lin(col)
    l = (lin * np.array((0.299, 0.587, 0.114), np.float32)).sum(-1, keepdims=True)
    tgt = l * io.srgb2lin(np.asarray(colour, np.float32)) * 2.2
    return io.lin2srgb(lin * (1 - g[..., None]) + tgt * g[..., None]).astype(np.float32)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "layer"
    out = os.path.join(WORK, "tex")
    os.makedirs(out, exist_ok=True)
    os.makedirs(FACE, exist_ok=True)
    if what in ("layer", "all"):
        sexes = sys.argv[2:] or ["f", "m"]
        if any(sex not in ("f", "m") for sex in sexes):
            raise SystemExit("facepaint.py layer|all [f|m]")
        for sex in sexes:
            L = head_layer(sex)
            np.savez_compressed(os.path.join(WORK, "headlayer_%s.npz" % sex), **L)
            io.save(L["tint"], os.path.join(FACE, "tint_mask_%s.png" % sex))
            # look-dev preview: the head layer over plain skin, with brown eyes as the game would recolour them
            has = (L["col"].sum(-1) > 0)[..., None]
            c = np.where(has, L["col"], R0[None, None, :])
            c = recolor_iris(c, L["tint"][..., 1], colour_of(EYE_COLOURS, "ec_umber" if sex == "m" else "ec_hazel"))
            io.save(c, os.path.join(out, "preview_%s_c.png" % sex))
            io.save(np.where(has, L["nrm"], V(0.5, 0.5, 1.0)[None, None, :]), os.path.join(out, "preview_%s_n.png" % sex))
            io.save(np.where(has, L["orm"], V(1.0, 0.6, 0.0)[None, None, :]), os.path.join(out, "preview_%s_orm.png" % sex))
            print("head layer", sex, "median of the clean bake", np.round(L["med"], 3))
    if what in ("brows", "all"):
        for bid, zh, kw in BROWS:
            brow_texture(**kw).save(os.path.join(FACE, "brow_%s.png" % bid))
        print("brows done")
