"""an_free.py: the largest free square of the body skin atlas of each sex (where the shared eyeball island goes)."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgio as io

out = {}
for sex, cls in (("m", "emberblade"), ("f", "astromancer")):
    a = io.load(r"Y:\game\assets\chars\hero_%s_base_skin_c.jpg" % cls)[..., :3]
    n = 512
    occ = io.resize(a.max(2), (n, n)) > 0.03
    # grow by a margin of 3 cells (12 px at 2048)
    g = occ.copy()
    for _ in range(3):
        g2 = g.copy()
        g2[1:] |= g[:-1]; g2[:-1] |= g[1:]; g2[:, 1:] |= g[:, :-1]; g2[:, :-1] |= g[:, 1:]
        g = g2
    free = ~g
    dp = np.zeros((n, n), dtype=np.int32)
    for y in range(n):
        for x in range(n):
            if free[y, x]:
                dp[y, x] = 1 + (min(dp[y - 1, x], dp[y, x - 1], dp[y - 1, x - 1]) if y and x else 0)
    y, x = np.unravel_index(np.argmax(dp), dp.shape)
    s = int(dp[y, x])
    u0, v0, u1, v1 = (x - s + 1) / n, (y - s + 1) / n, (x + 1) / n, (y + 1) / n
    print(sex, "largest free square: %d cells = %d px at 2048; uv (%.4f, %.4f) .. (%.4f, %.4f)" % (s, s * 4, u0, v0, u1, v1), "occupied %.0f %%" % (occ.mean() * 100))
    out[sex] = dict(u0=u0, v0=v0, u1=u1, v1=v1, px=s * 4)
    dbg = np.stack([occ.astype(np.float32), g.astype(np.float32) * 0.5, np.zeros((n, n), np.float32)], 2)
    dbg[y - s + 1:y + 1, x - s + 1:x + 1, 2] = 1.0
    io.save(dbg, r"Y:\shots\chargen\_wip\free_%s.png" % sex)
with open(r"Y:\tools\chargen\artchar\_work\eye_island.json", "w") as f:
    json.dump(out, f, indent=1)
