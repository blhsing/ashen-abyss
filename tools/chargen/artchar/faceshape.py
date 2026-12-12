"""faceshape -- the face shape fields of character creation 0.5 (pure numpy; see fields.py).

morph_fields(lm) -> {shape name: field}; every pair of the manifest is two fields `fm_<feature>_<pole>`.
eye_xform(name, lm) tells how the eyeballs follow a shape.  PAIRS lists the sliders (feature, negative pole,
positive pole, group, zh-TW label, zh-TW pole labels).
Amounts are for a shape weight of 1.0 (the end of a slider). Coordinates: metres, x > 0 = the character's left, the
face looks along -y, z up.
"""
import math
import numpy as np
import fields as fl
from fields import G, box, both, tr, sc, rot, fsum, scaled, vec, sstep

# (key, negative pole, positive pole, group (zh-TW), zh label, zh negative, zh positive, attractive range of the random face)
# Keys and poles follow the game's FaceManifest (CHARGEN) where it already had the slider; the rest are additions.
PAIRS = [
    ("face_long", "round", "long", "臉型", "臉型長短", "圓", "長", 0.45),
    ("face_width", "narrow", "wide", "臉型", "臉寬", "窄", "寬", 0.45),
    ("forehead", "flat", "round", "臉型", "額頭", "平", "飽滿", 0.45),
    ("cheek_height", "low", "high", "臉型", "顴骨高度", "低", "高", 0.45),
    ("cheek_width", "narrow", "wide", "臉型", "顴骨寬度", "窄", "寬", 0.45),
    ("cheek", "hollow", "full", "臉型", "臉頰", "削瘦", "豐潤", 0.40),
    ("jaw_width", "narrow", "wide", "臉型", "下顎寬度", "窄", "寬", 0.45),
    ("chin_len", "short", "long", "臉型", "下巴長度", "短", "長", 0.45),
    ("chin_width", "narrow", "wide", "臉型", "下巴寬度", "窄", "寬", 0.45),
    ("chin_point", "round", "pointed", "臉型", "下巴尖圓", "圓", "尖", 0.45),
    ("chin_proj", "back", "fwd", "臉型", "下巴前後", "後縮", "前突", 0.35),
    ("eye_size", "small", "big", "眼睛", "眼睛大小", "小", "大", 0.50),
    ("eye_spacing", "close", "wide", "眼睛", "兩眼間距", "近", "遠", 0.40),
    ("eye_height", "down", "up", "眼睛", "眼睛高低", "低", "高", 0.40),
    ("eye_tilt", "down", "up", "眼睛", "眼角", "下垂", "上揚", 0.45),
    ("eye_depth", "shallow", "deep", "眼睛", "眼窩深淺", "淺", "深", 0.45),
    ("eye_lid", "open", "heavy", "眼睛", "眼瞼", "明亮", "低垂", 0.40),
    ("brow_height", "down", "up", "眉毛", "眉毛高低", "低", "高", 0.45),
    ("brow_angle", "down", "up", "眉毛", "眉形", "平緩", "上挑", 0.45),
    ("brow_thick", "thin", "thick", "眉毛", "眉毛粗細", "細", "粗", 0.60),
    ("brow_ridge", "flat", "heavy", "眉毛", "眉骨", "平緩", "突出", 0.40),
    ("nose_len", "short", "long", "鼻子", "鼻長", "短", "長", 0.45),
    ("nose_width", "narrow", "wide", "鼻子", "鼻寬", "窄", "寬", 0.45),
    ("nose_bridge", "low", "high", "鼻子", "鼻樑", "低", "高", 0.45),
    ("nose_tip", "down", "up", "鼻子", "鼻尖", "下垂", "上翹", 0.45),
    ("nose_proj", "flat", "sharp", "鼻子", "鼻尖前後", "扁", "挺", 0.40),
    ("nostril", "narrow", "wide", "鼻子", "鼻翼", "窄", "寬", 0.45),
    ("mouth_width", "narrow", "wide", "嘴巴", "嘴寬", "窄", "寬", 0.45),
    ("mouth_height", "down", "up", "嘴巴", "嘴巴高低", "低", "高", 0.40),
    ("lip_upper", "thin", "full", "嘴巴", "上唇", "薄", "豐", 0.50),
    ("lip_lower", "thin", "full", "嘴巴", "下唇", "薄", "豐", 0.50),
    ("mouth_corner", "down", "up", "嘴巴", "嘴角", "下垂", "上揚", 0.45),
    ("ear_size", "small", "big", "耳朵", "耳朵大小", "小", "大", 0.45),
    ("ear_tilt", "flat", "out", "耳朵", "耳朵角度", "貼服", "外張", 0.40),
    ("ear_point", "round", "pointed", "耳朵", "耳尖", "圓", "尖", 0.30),
    ("neck_width", "narrow", "wide", "其他", "頸部粗細", "細", "粗", 0.45),
    ("age", "smooth", "weathered", "其他", "歲月", "光潔", "風霜", 0.30),
]
GROUPS = ["臉型", "眼睛", "眉毛", "鼻子", "嘴巴", "耳朵", "其他"]
NOT_ON_HEAD = ("fm_brow_thick_thin", "fm_brow_thick_thick", "fm_neck_width_narrow", "fm_neck_width_wide")     # brow mesh / neck mesh only


def shape_names(head_only=False):
    out = []
    for f, a, b, *_ in PAIRS:
        out += ["fm_%s_%s" % (f, a), "fm_%s_%s" % (f, b)]
    return [n for n in out if not (head_only and n in NOT_ON_HEAD)]


def _pole(lm):
    """front pole of the +x eyeball (the point the lids are scaled about)"""
    return lm.eye + vec(0, -lm.er, 0)


def _front(P, lm, a=0.012, b=-0.030):
    """1 in front of the ears, 0 from the ear base backwards"""
    y0 = lm.ear_base[1]
    return sstep(P[:, 1], y0 + a, y0 + b)


def _slide(P, D, lm, reach=0.020):
    """keep displaced lid points at their distance from the eyeball centre (they slide on the ball)"""
    out = D.copy()
    for s in (1.0, -1.0):
        e = lm.eye * vec(s, 1, 1)
        w = G(P, _pole(lm) * vec(s, 1, 1), reach)
        P2 = P + D
        r0 = np.linalg.norm(P - e, axis=1)
        r2 = np.maximum(np.linalg.norm(P2 - e, axis=1), 1e-9)
        Ps = e + (P2 - e) * (r0 / r2)[:, None]
        out += w[:, None] * (Ps - P2)
    return out


def _ear_w(P, lm):
    """weight of the +x ear (0 on the skull)"""
    x = P[:, 0]
    return sstep(x, lm.ear_base[0] - 0.006, lm.ear_base[0] + 0.004) * G(P, lm.ear, (1.0, 0.040, 0.055))


def _seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0.0, 1.0)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def morph_fields(lm):
    M = {}
    F = _pole(lm)
    zc, ze = lm.menton[2], lm.eye[2]

    # ------------------------------------------------------------------ face
    def face_long(P):
        k = 1.0 - sstep(P[:, 2], lm.pog[2], ze - 0.010)          # 0 above the eyes -> 1 at the chin
        f = _front(P, lm)
        D = np.zeros_like(P)
        D[:, 2] = -0.0060 * k * f
        D[:, 0] = -0.040 * P[:, 0] * f * G(P, vec(0, lm.sto[1], lm.sto[2]), (1.0, 1.0, 0.030))
        return D

    def face_round(P):
        k = 1.0 - sstep(P[:, 2], lm.pog[2], ze - 0.010)
        f = _front(P, lm)
        D = np.zeros_like(P)
        D[:, 2] = 0.0045 * k * f
        D += both(lambda Q: tr(Q, lm.cheek + vec(0.006, 0.010, -0.012), (0.026, 0.032, 0.026), vec(0.0036, -0.0010, 0)))(P)
        return D
    M["fm_face_long_long"], M["fm_face_long_round"] = face_long, face_round

    def face_w(k):
        def f(P):
            w = _front(P, lm, 0.004, -0.034) * box(P[:, 2], zc + 0.01, lm.fore[2] - 0.005, 0.03)
            D = np.zeros_like(P)
            D[:, 0] = k * P[:, 0] * w
            return D
        return f
    M["fm_face_width_wide"], M["fm_face_width_narrow"] = face_w(0.060), face_w(-0.055)

    M["fm_forehead_round"] = lambda P: tr(P, lm.fore + vec(0, 0, 0.004), (0.050, 0.030, 0.024), vec(0, -0.0032, 0))
    M["fm_forehead_flat"] = lambda P: tr(P, lm.fore + vec(0, 0, 0.004), (0.050, 0.030, 0.024), vec(0, 0.0026, 0))

    nz = np.array((0.55, -0.83, 0.0))                       # outward normal of the cheek
    nz = nz / np.linalg.norm(nz)

    def cb_height(sgn):
        return both(lambda P: tr(P, lm.zyg + vec(-0.006, -0.006, 0.008 * sgn), (0.020, 0.026, 0.011), nz * 0.0026)
                    + tr(P, lm.zyg + vec(-0.006, -0.006, -0.010 * sgn), (0.020, 0.026, 0.011), nz * -0.0018))
    M["fm_cheek_height_high"], M["fm_cheek_height_low"] = cb_height(1.0), cb_height(-1.0)
    M["fm_cheek_width_wide"] = both(lambda P: tr(P, lm.zyg, (0.024, 0.030, 0.017), vec(0.0036, -0.0008, 0)))
    M["fm_cheek_width_narrow"] = both(lambda P: tr(P, lm.zyg, (0.024, 0.030, 0.017), vec(-0.0030, 0.0006, 0)))
    ckc = lm.cheek + vec(0.004, 0.006, -0.010)
    M["fm_cheek_full"] = both(lambda P: tr(P, ckc, (0.019, 0.026, 0.019), nz * 0.0034))
    M["fm_cheek_hollow"] = both(lambda P: tr(P, ckc, (0.018, 0.026, 0.018), nz * -0.0034))

    # ------------------------------------------------------------------ jaw / chin
    def jaw_w(k):
        return both(lambda P: tr(P, lm.gonion, (0.026, 0.034, 0.022), vec(k, 0, 0))
                    + tr(P, (lm.gonion + lm.pog * vec(0, 1, 1) + vec(0.030, 0, 0)) / 2.0, (0.020, 0.030, 0.016), vec(k * 0.45, 0, 0)))
    M["fm_jaw_width_wide"], M["fm_jaw_width_narrow"] = jaw_w(0.0052), jaw_w(-0.0048)

    def chin_len(k):
        def f(P):
            w = G(P, vec(0, lm.pog[1], lm.pog[2]), (0.034, 0.045, 1.0)) * (1.0 - sstep(P[:, 2], lm.pog[2] + 0.004, lm.li[2] - 0.001))
            D = np.zeros_like(P)
            D[:, 2] = k * w
            return D
        return f
    M["fm_chin_len_long"], M["fm_chin_len_short"] = chin_len(-0.0052), chin_len(0.0042)

    def chin_w(k):
        def f(P):
            D = np.zeros_like(P)
            D[:, 0] = k * P[:, 0] * G(P, lm.pog + vec(0, 0.008, -0.004), (0.036, 0.030, 0.018))
            return D
        return f
    M["fm_chin_width_wide"], M["fm_chin_width_narrow"] = chin_w(0.24), chin_w(-0.22)

    def chin_pt(kx, dz, dy):
        def f(P):
            g = G(P, lm.pog + vec(0, 0.004, -0.007), (0.022, 0.024, 0.013))
            D = np.zeros_like(P)
            D[:, 0] = kx * P[:, 0] * g
            g2 = G(P, lm.pog + vec(0, 0.004, -0.010), (0.011, 0.020, 0.010))
            D[:, 2] = dz * g2
            D[:, 1] = dy * g2
            return D
        return f
    M["fm_chin_point_pointed"], M["fm_chin_point_round"] = chin_pt(-0.32, -0.0020, -0.0012), chin_pt(0.20, 0.0014, 0.0008)
    M["fm_chin_proj_fwd"] = lambda P: tr(P, lm.pog, (0.026, 0.026, 0.017), vec(0, -0.0036, 0))
    M["fm_chin_proj_back"] = lambda P: tr(P, lm.pog, (0.026, 0.026, 0.017), vec(0, 0.0032, 0))

    # ------------------------------------------------------------------ eyes
    er = (0.020, 0.022, 0.016)
    M["fm_eye_size_big"] = both(lambda P: sc(P, F, er, (1.15, 1.15, 1.15), pivot=F))
    M["fm_eye_size_small"] = both(lambda P: sc(P, F, er, (0.87, 0.87, 0.87), pivot=F))
    M["fm_eye_spacing_wide"] = both(lambda P: tr(P, F, (0.019, 0.026, 0.018), vec(0.0023, 0, 0)))
    M["fm_eye_spacing_close"] = both(lambda P: tr(P, F, (0.019, 0.026, 0.018), vec(-0.0021, 0, 0)))
    M["fm_eye_height_up"] = both(lambda P: tr(P, F, (0.023, 0.026, 0.016), vec(0, 0, 0.0021)))
    M["fm_eye_height_down"] = both(lambda P: tr(P, F, (0.023, 0.026, 0.016), vec(0, 0, -0.0021)))

    def tilt(deg):
        f = both(lambda P: rot(P, F, (0.018, 0.020, 0.011), (0, 1, 0), deg, pivot=F))
        return lambda P: _slide(P, f(P), lm)
    M["fm_eye_tilt_up"], M["fm_eye_tilt_down"] = tilt(-7.0), tilt(6.0)
    M["fm_eye_depth_deep"] = both(lambda P: tr(P, F, (0.019, 0.020, 0.014), vec(0, 0.0021, 0)))
    M["fm_eye_depth_shallow"] = both(lambda P: tr(P, F, (0.019, 0.020, 0.014), vec(0, -0.0019, 0)))

    def lid(dz):
        f = both(lambda P: tr(P, lm.lid_top, (0.012, 0.012, 0.0052), vec(0, 0, dz)))
        return lambda P: _slide(P, f(P), lm)
    M["fm_eye_lid_open"], M["fm_eye_lid_heavy"] = lid(0.0017), lid(-0.0024)

    # ------------------------------------------------------------------ brows
    br = (0.030, 0.020, 0.0095)
    M["fm_brow_height_up"] = both(lambda P: tr(P, lm.brow_mid, br, vec(0, 0, 0.0030)))
    M["fm_brow_height_down"] = both(lambda P: tr(P, lm.brow_mid, br, vec(0, 0, -0.0026)))

    def brow_ang(k):
        def side(P):
            D = np.zeros_like(P)
            D[:, 2] = k * (P[:, 0] - lm.brow_mid[0]) * G(P, lm.brow_mid, br)
            return D
        return both(side)
    M["fm_brow_angle_up"], M["fm_brow_angle_down"] = brow_ang(0.17), brow_ang(-0.15)

    def brow_ridge(k):
        return fsum(both(lambda P: tr(P, lm.brow_mid + vec(-0.006, 0, -0.003), (0.028, 0.018, 0.0095), vec(0, k, 0))),
                    lambda P: tr(P, lm.glab, (0.015, 0.018, 0.011), vec(0, k * 0.8, 0)))
    M["fm_brow_ridge_heavy"], M["fm_brow_ridge_flat"] = brow_ridge(-0.0024), brow_ridge(0.0020)

    # ------------------------------------------------------------------ nose
    def nose_mask(P, sx=0.019):
        return np.exp(-0.5 * (P[:, 0] / sx) ** 2) * sstep(P[:, 1], lm.tip[1] + 0.036, lm.tip[1] + 0.018)

    def nose_len(k):
        def f(P):
            z = P[:, 2]
            up = sstep(z, lm.nasion[2], lm.tip[2])                       # 0 at the root -> 1 at the tip
            dn = 1.0 - sstep(z, lm.subn[2] - 0.001, lm.ls[2] + 0.002)    # 1 at the base -> 0 at the lip
            D = np.zeros_like(P)
            D[:, 2] = k * nose_mask(P, 0.021) * np.where(z >= lm.tip[2], up, dn)
            return D
        return f
    M["fm_nose_len_long"], M["fm_nose_len_short"] = nose_len(-0.0032), nose_len(0.0028)

    def nose_w(k):
        def f(P):
            D = np.zeros_like(P)
            D[:, 0] = k * P[:, 0] * nose_mask(P, 0.020) * box(P[:, 2], lm.subn[2] - 0.001, lm.nasion[2] - 0.004, 0.008)
            return D
        return f
    M["fm_nose_width_wide"], M["fm_nose_width_narrow"] = nose_w(0.21), nose_w(-0.19)
    mid = lm.nasion * 0.45 + lm.tip * 0.55
    M["fm_nose_bridge_high"] = lambda P: tr(P, mid, (0.010, 0.020, 0.015), vec(0, -0.0026, 0))
    M["fm_nose_bridge_low"] = lambda P: tr(P, mid, (0.011, 0.020, 0.015), vec(0, 0.0024, 0))
    M["fm_nose_tip_up"] = lambda P: tr(P, lm.tip, (0.013, 0.014, 0.0095), vec(0, 0.0006, 0.0024))
    M["fm_nose_tip_down"] = lambda P: tr(P, lm.tip, (0.013, 0.014, 0.0095), vec(0, -0.0004, -0.0022))
    M["fm_nose_proj_sharp"] = lambda P: tr(P, lm.tip, (0.013, 0.016, 0.012), vec(0, -0.0028, 0))
    M["fm_nose_proj_flat"] = lambda P: tr(P, lm.tip, (0.014, 0.016, 0.012), vec(0, 0.0026, 0))
    M["fm_nostril_wide"] = both(lambda P: tr(P, lm.alar, (0.0085, 0.012, 0.0075), vec(0.0021, 0, 0)))
    M["fm_nostril_narrow"] = both(lambda P: tr(P, lm.alar, (0.0085, 0.012, 0.0075), vec(-0.0018, 0, 0)))

    # ------------------------------------------------------------------ mouth
    def mouth_w(k):
        def f(P):
            D = np.zeros_like(P)
            D[:, 0] = k * P[:, 0] * G(P, lm.sto, (0.040, 0.024, 0.012))
            return D
        return f
    M["fm_mouth_width_wide"], M["fm_mouth_width_narrow"] = mouth_w(0.145), mouth_w(-0.135)
    M["fm_mouth_height_up"] = lambda P: tr(P, lm.sto, (0.034, 0.022, 0.014), vec(0, 0, 0.0024))
    M["fm_mouth_height_down"] = lambda P: tr(P, lm.sto, (0.034, 0.022, 0.014), vec(0, 0, -0.0024))
    M["fm_lip_upper_full"] = lambda P: tr(P, lm.ls, (0.019, 0.014, 0.0042), vec(0, -0.0013, 0.0019))
    M["fm_lip_upper_thin"] = lambda P: tr(P, lm.ls, (0.019, 0.014, 0.0042), vec(0, 0.0008, -0.0016))
    lic = lm.li + vec(0, 0, 0.0012)
    M["fm_lip_lower_full"] = lambda P: tr(P, lic, (0.018, 0.014, 0.0046), vec(0, -0.0015, -0.0021))
    M["fm_lip_lower_thin"] = lambda P: tr(P, lic, (0.018, 0.014, 0.0046), vec(0, 0.0008, 0.0018))
    M["fm_mouth_corner_up"] = both(lambda P: tr(P, lm.mcorner, (0.0085, 0.012, 0.0065), vec(0, 0, 0.0021)))
    M["fm_mouth_corner_down"] = both(lambda P: tr(P, lm.mcorner, (0.0085, 0.012, 0.0065), vec(0, 0, -0.0020)))

    # ------------------------------------------------------------------ ears
    def ear_size(k):
        return both(lambda P: _ear_w(P, lm)[:, None] * (P - lm.ear_base) * (k - 1.0))
    M["fm_ear_size_big"], M["fm_ear_size_small"] = ear_size(1.20), ear_size(0.84)

    def ear_tilt(deg):
        return both(lambda P: rot(P, lm.ear, 1.0, (0, 0, 1), deg, pivot=lm.ear_base, w=_ear_w(P, lm)))
    M["fm_ear_tilt_out"], M["fm_ear_tilt_flat"] = ear_tilt(-14.0), ear_tilt(9.0)
    M["fm_ear_point_pointed"] = both(lambda P: (_ear_w(P, lm) * G(P, lm.ear_top, (0.02, 0.016, 0.014)))[:, None] * vec(0.0015, 0.0065, 0.0150))
    M["fm_ear_point_round"] = both(lambda P: (_ear_w(P, lm) * G(P, lm.ear_top, (0.02, 0.016, 0.012)))[:, None] * vec(0, -0.0010, -0.0040))

    # ------------------------------------------------------------------ age
    def fold(k):          # nasolabial fold: a groove from the wing of the nose past the corner of the mouth
        a = lm.alar + vec(0.004, 0.001, -0.001)
        b = lm.mcorner + vec(0.007, 0.002, -0.007)
        nin = np.array((-0.25, 1.0, 0.0)) / math.hypot(0.25, 1.0)

        def side(P):
            d = _seg_dist(P, a, b)
            return (np.exp(-0.5 * (d / 0.0036) ** 2) * k)[:, None] * nin - (np.exp(-0.5 * ((d - 0.008) / 0.005) ** 2) * k * 0.35)[:, None] * nin * (P[:, 0] > a[0] - 0.004)[:, None]
        return both(side)
    weathered = fsum(
        scaled(M["fm_cheek_hollow"], 0.55), fold(0.0013),
        both(lambda P: tr(P, lm.lid_bot + vec(0.001, 0, -0.0075), (0.011, 0.012, 0.0042), vec(0, -0.0008, -0.0006))),      # eye bags
        both(lambda P: tr(P, vec(0.034, lm.pog[1] + 0.022, lm.pog[2] + 0.006), (0.013, 0.020, 0.011), vec(0.0008, 0, -0.0018))),  # jowls
        both(lambda P: tr(P, lm.temple + vec(0, 0, -0.012), (0.014, 0.022, 0.018), vec(-0.0014, 0, 0))),                      # hollow temples
        both(lambda P: tr(P, lm.brow_out, (0.014, 0.016, 0.008), vec(0, 0, -0.0011))),                                         # drooping brow end
        scaled(M["fm_lip_upper_thin"], 0.45), scaled(M["fm_lip_lower_thin"], 0.35), scaled(M["fm_mouth_corner_down"], 0.35),
        scaled(M["fm_brow_ridge_heavy"], 0.25))
    smooth = fsum(scaled(M["fm_cheek_full"], 0.55), scaled(M["fm_lip_upper_full"], 0.25), scaled(M["fm_lip_lower_full"], 0.25),
                  scaled(M["fm_jaw_width_narrow"], 0.25), scaled(M["fm_chin_len_short"], 0.2), scaled(M["fm_eye_size_big"], 0.2),
                  scaled(M["fm_brow_ridge_flat"], 0.3), fold(-0.0005))
    M["fm_age_weathered"], M["fm_age_smooth"] = weathered, smooth
    return M


def eye_field(name, fn, lm):
    """the field an eyeball follows for shape `name`: the skin field sampled at the pole of its eye (so the ball moves
    as one piece), plus the uniform scale of the eye-size shapes"""
    F = _pole(lm)
    k = {"fm_eye_size_big": 1.15, "fm_eye_size_small": 0.87}.get(name, 1.0)

    def f(P):
        D = np.zeros_like(P)
        for s in (1.0, -1.0):
            Fs = F * vec(s, 1, 1)
            m = P[:, 0] * s > 0
            t = fn(Fs[None, :])[0] if k == 1.0 else np.zeros(3)
            D[m] = t + (P[m] - Fs) * (k - 1.0)
        return D
    return f


def neck_fields(axis_a, axis_b, z_lo, z_hi):
    """neck width shapes for the `body_neck` region: radial scale round the neck axis (a -> b), zero at both ends of
    the region so the borders to the head and to the torso stay closed"""
    a, b = np.asarray(axis_a, float), np.asarray(axis_b, float)
    d = (b - a) / np.linalg.norm(b - a)

    def mk(k):
        def f(P, w_border):
            rel = P - a
            radial = rel - (rel @ d)[:, None] * d
            return radial * (k * w_border)[:, None]
        return f
    return {"fm_neck_width_wide": mk(0.105), "fm_neck_width_narrow": mk(-0.085)}
