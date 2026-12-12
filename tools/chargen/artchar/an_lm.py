import numpy as np, sys
for kind in ("male", "female"):
    d = np.load(r"Y:\tools\chargen\artchar\_work\probe_%s.npz" % kind)
    co, nrm, head, vcol = d["co"], d["nrm"], d["head"], d["vcol"]
    r, g, b = vcol[:, 0], vcol[:, 1], vcol[:, 2]
    rg = r / np.maximum(g, 1e-3)
    print("=====", kind)
    # lips: front lower face, reddish
    zlo, zhi = (1.578, 1.602) if kind == "male" else (1.586, 1.612)
    front = head & (co[:, 1] < -0.07) & (co[:, 2] > zlo - 0.01) & (co[:, 2] < zhi + 0.01) & (np.abs(co[:, 0]) < 0.04)
    for th in (1.7, 1.8, 1.9):
        lip = front & (rg > th)
        if lip.any():
            print(" rg>%.1f: n %d  x max %.4f  z %.4f..%.4f  y %.4f..%.4f" % (th, lip.sum(), np.abs(co[lip, 0]).max(), co[lip, 2].min(), co[lip, 2].max(), co[lip, 1].min(), co[lip, 1].max()))
    lip = front & (rg > 1.75)
    # print lip verts by |x| bins
    for x0 in np.arange(0, 0.036, 0.004):
        m = lip & (np.abs(co[:, 0]) >= x0) & (np.abs(co[:, 0]) < x0 + 0.004)
        if m.any():
            print("   x %.3f: n %2d z %.4f..%.4f  y %.4f..%.4f" % (x0, m.sum(), co[m, 2].min(), co[m, 2].max(), co[m, 1].min(), co[m, 1].max()))
    # nose: alar width
    zt = 1.6257 if kind == "male" else 1.6353
    for z in np.arange(zt - 0.02, zt + 0.045, 0.005):
        m = head & (np.abs(co[:, 2] - z) < 0.003) & (np.abs(co[:, 0]) < 0.035) & (co[:, 1] < -0.085)
        if m.any():
            # nose half-width: the largest |x| with y < (min y + 0.012)
            ymin = co[m, 1].min()
            mm = m & (co[:, 1] < ymin + 0.014)
            print("   nose z %.3f  ymin %.4f  halfwidth(y<ymin+14mm) %.4f   cheek y at |x|~0.03: %.4f" % (z, ymin, np.abs(co[mm, 0]).max(),
                  co[m & (np.abs(np.abs(co[:, 0]) - 0.03) < 0.004), 1].mean() if (m & (np.abs(np.abs(co[:, 0]) - 0.03) < 0.004)).any() else np.nan))
    # ears
    side = head & (np.abs(co[:, 0]) > 0.072)
    print(" ear verts (|x|>0.072): n", side.sum(), "y", co[side, 1].min().round(4), co[side, 1].max().round(4), "z", co[side, 2].min().round(4), co[side, 2].max().round(4), "xmax", np.abs(co[side, 0]).max().round(4))
    # brows mesh
    br = d["brows"]
    m = br[:, 0] > 0
    print(" brow +x: x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f" % (br[m, 0].min(), br[m, 0].max(), br[m, 1].min(), br[m, 1].max(), br[m, 2].min(), br[m, 2].max()))
    for x0 in np.arange(0.005, 0.065, 0.01):
        mm = m & (br[:, 0] >= x0) & (br[:, 0] < x0 + 0.01)
        if mm.any():
            print("    brow x %.3f: z %.4f..%.4f  y %.4f" % (x0, br[mm, 2].min(), br[mm, 2].max(), br[mm, 1].min()))
    # face outline (front view silhouette): for z levels the max |x| over whole head and where
    for z in np.arange(1.55, 1.70, 0.01):
        m = head & (np.abs(co[:, 2] - z) < 0.005) & (co[:, 1] < -0.01)
        j = np.nonzero(m)[0][np.argmax(np.abs(co[m, 0]))]
        print("   outline z %.2f: |x| %.4f at y %.4f" % (z, abs(co[j, 0]), co[j, 1]))
    # cheek front surface y at several x for z = eye-0.035
    e = d["eyes"]; ez = e[:, 2].mean()
    for dz in (-0.02, -0.035, -0.05, -0.065):
        row = []
        for x0 in (0.0, 0.015, 0.03, 0.045, 0.06):
            m = head & (np.abs(co[:, 2] - (ez + dz)) < 0.004) & (np.abs(np.abs(co[:, 0]) - x0) < 0.004) & (nrm[:, 1] < 0)
            row.append(co[m, 1].min() if m.any() else np.nan)
        print("   front y at z=ez%+.3f: %s" % (dz, np.round(row, 4)))
