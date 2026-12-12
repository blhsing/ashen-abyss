"""overlays.py [ids...]: the complexion layers of the face designer (offline, numpy + Pillow).

Each layer is an RGBA picture in the skin atlas layout of a sex (only the head islands are painted; alpha = coverage),
laid over the recoloured skin by the game with its strength (FaceRig.ApplyOverlays).
-> game/assets/chars/face/ov_<id>_<sex>.png
"""
import os, sys, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgio as io
from imgio import sstep
import facepaint as fp
from facepaint import V

# id: (zh-TW, sexes, kind)   kind is only a grouping hint for the designer
OVERLAYS = [
    ("freckles", "雀斑", "mf", "skin"), ("blush", "腮紅", "mf", "makeup"), ("kohl", "煙燻眼影", "mf", "makeup"),
    ("lips_rose", "薔薇唇", "mf", "makeup"), ("lips_dark", "暗紫唇", "mf", "makeup"),
    ("scar_brow", "眉疤", "mf", "scar"), ("scar_cheek", "頰疤", "mf", "scar"), ("burn", "燼痕", "mf", "scar"),
    ("paint_band", "戰紋：橫帶", "mf", "paint"), ("paint_claw", "戰紋：爪痕", "mf", "paint"), ("paint_ash", "戰紋：燼印", "mf", "paint"),
    ("tattoo_runes", "契約符紋", "mf", "tattoo"), ("tattoo_star", "星痕", "mf", "tattoo"),
    ("grime", "塵垢", "mf", "skin"), ("wrinkles", "風霜紋", "mf", "skin"), ("stubble", "鬍渣", "m", "skin"),
]


def seg_d(X, Z, pts):
    """distance in the frontal plane (x, z) from every texel to a polyline [(x, z), ...]"""
    best = np.full(X.shape, 9.0, dtype=np.float32)
    tbest = np.zeros(X.shape, dtype=np.float32)
    n = len(pts) - 1
    for i in range(n):
        ax, az = pts[i]
        bx, bz = pts[i + 1]
        dx, dz = bx - ax, bz - az
        L2 = dx * dx + dz * dz + 1e-12
        t = np.clip(((X - ax) * dx + (Z - az) * dz) / L2, 0, 1)
        d = np.hypot(X - (ax + t * dx), Z - (az + t * dz))
        m = d < best
        best = np.where(m, d, best)
        tbest = np.where(m, (i + t) / n, tbest)
    return best, tbest


def layer(M, rgb, a):
    out = np.zeros((len(a), 4), dtype=np.float32)
    out[:, :3] = np.asarray(rgb, dtype=np.float32) if np.ndim(rgb) == 1 else rgb
    out[:, 3] = np.clip(a, 0, 1) * M.cov_soft
    return out


def paint(M, oid):
    lm = M.lm
    X, Y, Z, AX = M.X, M.Y, M.Z, M.AX
    front = M.front()
    e = lm["eye"]
    er = lm["er"]
    mc, tip, nas, pog, ck, sto, ls, li = lm["mcorner"], lm["tip"], lm["nasion"], lm["pog"], lm["cheek"], lm["sto"], lm["ls"], lm["li"]
    if oid == "freckles":
        d, val = io.cell_noise(M.pos, 620.0, 4)
        d2, val2 = io.cell_noise(M.pos, 380.0, 9)
        zone = np.clip(M.g(ck + V(0.0, 0, 0.012), (0.026, 0.03, 0.016)) * 1.3 + M.g0(nas * 0.5 + tip * 0.5, (0.014, 0.02, 0.016)), 0, 1) * front
        dots = sstep(d, 0.30, 0.12) * (val > 0.45) * (0.5 + 0.5 * val) + 0.8 * sstep(d2, 0.26, 0.10) * (val2 > 0.62)
        return layer(M, (0.43, 0.26, 0.17), np.clip(dots, 0, 1) * zone * 0.85)
    if oid == "blush":
        g = M.g(ck + V(0.006, 0, 0.010), (0.022, 0.03, 0.014)) * front
        return layer(M, (0.80, 0.34, 0.36), g * 0.55)
    if oid == "kohl":
        d = M.eye_d()
        near = M.g(e + V(0, -er, 0), (0.026, 0.02, 0.013)) * front
        lidz = sstep(Z, e[2] - 0.010, e[2] - 0.002)                      # mostly the upper lid, a line under the eye
        ring = sstep(d, 0.0075, 0.0005) * sstep(d, -0.002, 0.0)
        wing = M.g(lm["can_out"] + V(0.006, 0, 0.003), (0.008, 0.02, 0.004))
        a = np.clip(ring * (0.35 + 0.65 * lidz) * near * 1.4 + wing * 0.6, 0, 1)
        return layer(M, (0.055, 0.045, 0.055), a * 0.85)
    if oid in ("lips_rose", "lips_dark"):
        L, inner = fp.lip_mask(M)
        col = V(0.66, 0.12, 0.17) if oid == "lips_rose" else V(0.23, 0.05, 0.11)
        src_l = fp.lum(M.srcc)
        det = np.clip(src_l / np.maximum(M.blur(src_l, 6), 1e-3), 0.8, 1.2)
        return layer(M, col[None, :] * det[:, None], L * 0.85)
    if oid in ("scar_brow", "scar_cheek"):
        if oid == "scar_brow":
            bm = lm["brow_mid"]
            pts = [(bm[0] + 0.006, bm[2] + 0.016), (bm[0] + 0.002, bm[2] + 0.002), (e[0] + 0.004, e[2] - 0.016), (e[0] + 0.010, e[2] - 0.034)]
        else:
            pts = [(ck[0] + 0.016, ck[2] + 0.022), (ck[0] + 0.004, ck[2] + 0.004), (mc[0] + 0.012, mc[2] - 0.004), (mc[0] + 0.004, mc[2] - 0.022)]
        d, t = seg_d(X, Z, pts)
        wob = (io.vnoise(M.pos, 300.0, 5, 2) - 0.5) * 0.0010
        w = 0.0016 * (0.5 + 0.9 * np.maximum(np.sin(np.clip(t, 0, 1) * math.pi), 0.0) ** 0.7)
        core = sstep(d + wob, w, w * 0.35)
        rim = sstep(d + wob, w * 2.6, w) * (1 - core)
        side = (X > 0) * front
        a = (core * 0.85 + rim * 0.35) * side
        skip = sstep(M.eye_d(), 0.0015, 0.004) if oid == "scar_brow" else 1.0       # the cut jumps the eye opening
        rgb = np.where(core[:, None] > 0.4, V(0.80, 0.60, 0.57)[None, :], V(0.50, 0.26, 0.24)[None, :])
        return layer(M, rgb, a * skip)
    if oid == "burn":
        n = io.vnoise(M.pos, 70.0, 12, 3)
        n2 = io.vnoise(M.pos, 300.0, 13, 2)
        zone = M.g0(V(float(lm["gonion"][0]) * 0.80, float(lm["gonion"][1]) - 0.03, float(lm["gonion"][2]) + 0.018), (0.024, 0.04, 0.026)) * (X > 0)
        a = sstep(zone * (0.55 + 0.9 * n), 0.34, 0.60)
        rgb = V(0.62, 0.30, 0.25)[None, :] * (0.75 + 0.5 * n2)[:, None]
        edge = sstep(zone * (0.55 + 0.9 * n), 0.30, 0.40) * (1 - a)
        return layer(M, rgb, np.clip(a * 0.75 + edge * 0.25, 0, 1) * front)
    if oid == "paint_band":
        rag = (io.vnoise(M.pos, 160.0, 21, 3) - 0.5) * 0.004
        band = sstep(np.abs(Z - (e[2] + 0.001)) + rag, 0.0105, 0.0075) * sstep(AX, lm["can_out"][0] + 0.022, lm["can_out"][0] + 0.012) * front
        band = band * sstep(M.eye_d(), -0.0005, 0.0012)                            # not on the eyeball rim
        worn = 0.72 + 0.28 * io.vnoise(M.pos, 520.0, 22, 2)
        return layer(M, (0.085, 0.055, 0.050), band * worn * 0.9)
    if oid == "paint_claw":
        a = np.zeros_like(X)
        for k in range(3):
            x0 = ck[0] - 0.010 + 0.011 * k
            pts = [(x0 + 0.010, ck[2] + 0.030 - 0.002 * k), (x0 + 0.002, ck[2] + 0.006), (x0 - 0.004, ck[2] - 0.020 + 0.003 * k)]
            d, t = seg_d(AX, Z, pts)
            w = 0.0030 * np.sin(np.clip(t, 0.02, 0.98) * math.pi) ** 0.6
            a = np.maximum(a, sstep(d + (io.vnoise(M.pos, 240.0, 30 + k, 2) - 0.5) * 0.0015, w, w * 0.5))
        worn = 0.70 + 0.30 * io.vnoise(M.pos, 520.0, 33, 2)
        return layer(M, (0.42, 0.06, 0.045), a * worn * 0.92 * front * (X > 0) + 0.0)
    if oid == "paint_ash":
        d, t = seg_d(X, Z, [(0.0, lm["fore"][2] + 0.016), (0.0, nas[2] + 0.004)])
        w = 0.0042 * (1.0 - 0.55 * t)
        a = sstep(d + (io.vnoise(M.pos, 200.0, 41, 2) - 0.5) * 0.002, w, w * 0.45)
        for sx in (-1, 1):
            for k in range(3):
                cx, cz = sx * (0.012 + 0.009 * k), lm["fore"][2] + 0.006 - 0.004 * k
                a = np.maximum(a, sstep(np.hypot(X - cx, Z - cz), 0.0026, 0.0014))
        worn = 0.65 + 0.35 * io.vnoise(M.pos, 520.0, 44, 2)
        return layer(M, (0.16, 0.15, 0.145), a * worn * 0.9 * front)
    if oid == "tattoo_runes":
        a = np.zeros_like(X)
        rng = np.random.RandomState(7)
        # a column of small angular marks from the lower lip down the chin, and one under each eye
        cols = [(0.0, li[2] - 0.006, 5, 0.0052, False)] + [(sx * (e[0] + 0.004), e[2] - 0.022, 3, 0.0046, False) for sx in (-1, 1)]
        for cx, cz, n, step, _ in cols:
            for k in range(n):
                z0 = cz - k * step * 1.25
                segs = []
                for s_ in range(2 + rng.randint(2)):
                    p0 = (cx + (rng.rand() - 0.5) * step * 1.3, z0 + (rng.rand() - 0.5) * step * 0.8)
                    p1 = (cx + (rng.rand() - 0.5) * step * 1.3, z0 + (rng.rand() - 0.5) * step * 0.8)
                    segs.append((p0, p1))
                for p0, p1 in segs:
                    d, t = seg_d(X, Z, [p0, p1])
                    a = np.maximum(a, sstep(d, 0.00085, 0.00035))
        return layer(M, (0.10, 0.07, 0.16), a * 0.9 * front)
    if oid == "tattoo_star":
        a = np.zeros_like(X)
        for sx in (-1, 1):
            for k, (dx, dz, r) in enumerate(((0.008, -0.020, 0.0044), (0.0165, -0.0165, 0.0030), (0.0005, -0.0265, 0.0026))):
                cx, cz = sx * (e[0] + dx), e[2] + dz
                ux, uz = np.abs(X - cx), np.abs(Z - cz)
                star = sstep(ux * uz * 4.0 / (r * r) + (ux + uz) / r * 0.55, 1.0, 0.55) * (np.maximum(ux, uz) < r * 1.6)
                a = np.maximum(a, star)
        d, t = seg_d(X, Z, [(0.0, lm["fore"][2] + 0.010), (0.0, lm["fore"][2] - 0.004)])
        a = np.maximum(a, sstep(np.abs(X) * np.abs(Z - (lm["fore"][2] + 0.003)) * 4.0 / (0.006 ** 2) + (np.abs(X) + np.abs(Z - (lm["fore"][2] + 0.003))) / 0.006 * 0.55, 1.0, 0.55))
        return layer(M, (0.62, 0.72, 0.86), a * 0.85 * front)
    if oid == "grime":
        n = io.vnoise(M.pos, 38.0, 51, 4)
        n2 = io.vnoise(M.pos, 210.0, 52, 2)
        a = sstep(n, 0.50, 0.72) * (0.55 + 0.45 * n2)
        zone = np.clip(M.g(ck, (0.03, 0.04, 0.03)) + M.g0(lm["fore"] + V(0.018, 0, 0.0), (0.03, 0.03, 0.02)) + M.g0(pog + V(-0.012, 0, 0.004), (0.02, 0.03, 0.016)) + 0.25, 0, 1)
        return layer(M, (0.105, 0.085, 0.07), a * zone * 0.62)
    if oid == "wrinkles":
        a = np.zeros_like(X)
        for k in range(3):                                   # forehead
            z0 = lm["fore"][2] + 0.010 - 0.0075 * k
            wav = 0.0012 * np.sin(X * 150.0 + k * 2.0)
            a = np.maximum(a, sstep(np.abs(Z - z0 - wav), 0.0009, 0.00035) * sstep(AX, 0.040 - 0.004 * k, 0.026) * (0.8 - 0.15 * k))
        for k in range(3):                                   # crow's feet
            co_ = lm["can_out"]
            ang = math.radians(-25 + 25 * k)
            pts = [(co_[0] + 0.004, co_[2] + 0.001 * (1 - k)), (co_[0] + 0.004 + 0.010 * math.cos(ang), co_[2] + 0.010 * math.sin(ang))]
            d, t = seg_d(AX, Z, pts)
            a = np.maximum(a, sstep(d, 0.0008, 0.0003) * (1 - 0.6 * t) * 0.8)
        d, t = seg_d(AX, Z, [(lm["alar"][0] + 0.004, lm["alar"][2]), (mc[0] + 0.008, mc[2] + 0.004), (mc[0] + 0.009, mc[2] - 0.010)])   # nasolabial
        a = np.maximum(a, sstep(d, 0.0011, 0.0004) * 0.75)
        d, t = seg_d(AX, Z, [(lm["can_in"][0] + 0.002, e[2] - 0.011), (e[0], e[2] - 0.0145), (lm["can_out"][0] - 0.004, e[2] - 0.010)])    # under the eye
        a = np.maximum(a, sstep(d, 0.0010, 0.0004) * 0.6)
        return layer(M, (0.36, 0.22, 0.19), a * 0.75 * front)
    if oid == "stubble":
        d, val = io.cell_noise(M.pos, 1500.0, 61)
        zone_z = sstep(Z, mc[2] + 0.022, mc[2] + 0.006)
        jaw = zone_z * sstep(Y, lm["ear_base"][1] + 0.006, lm["ear_base"][1] - 0.012)
        lipz = (Z < ls[2] + 0.0006) & (Z > li[2] - 0.0035) & (AX < mc[0] + 0.003)
        must = sstep(Z, lm["subn"][2] + 0.001, lm["subn"][2] - 0.002) * sstep(Z, ls[2], ls[2] + 0.002) * sstep(AX, mc[0] + 0.012, mc[0] + 0.004)
        zone = np.clip(np.maximum(jaw * sstep(AX, mc[0] - 0.004, mc[0] + 0.008), np.maximum(jaw * sstep(Z, li[2] - 0.002, li[2] - 0.008), must)), 0, 1)
        zone = zone * (~lipz) * sstep(M.bd, 0.010, 0.030)
        dots = sstep(d, 0.36, 0.14) * (0.5 + 0.5 * val)
        return layer(M, (0.115, 0.10, 0.095), np.clip(dots * 0.62 + 0.20, 0, 1) * zone)
    raise KeyError(oid)


if __name__ == "__main__":
    want = [a for a in sys.argv[1:]]
    for sex in ("f", "m"):
        M = fp.Maps(sex)
        soft = M.blur(M.cov.astype(np.float32), 1)
        M.cov_soft = np.clip(soft * 1.5, 0, 1)
        for oid, zh, sexes, kind in OVERLAYS:
            if sex not in sexes or (want and oid not in want):
                continue
            rgba = paint(M, oid)
            out = np.zeros((M.size, M.size, 4), dtype=np.float32)
            out[M.idx] = rgba
            io.save(out, os.path.join(fp.FACE, "ov_%s_%s.png" % (oid, sex)))
        print("overlays", sex, "done")
