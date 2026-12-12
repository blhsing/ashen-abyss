import sys, numpy as np
sys.path.insert(0, r"Y:\tools\chargen\artchar")
import imgio as io
from PIL import Image
for sex in ("f", "m"):
    d = np.load(r"Y:\tools\chargen\artchar\_work\head_%s_maps.npz" % sex)
    print(sex, {k: d[k].shape for k in d.files})
    skc, ao, occ, nrm, orm = d["skc"], d["ao"], d["occ"], d["normal"], d["orm"]
    a = io.to_img(skc).resize((512, 512)); b = io.to_img(np.stack([ao] * 3, 2)).resize((512, 512))
    c = io.to_img(nrm).resize((512, 512)); e = io.to_img(orm).resize((512, 512))
    io.sheet([a, b, c, e], 4, (512, 512), ["skc", "ao", "normal", "orm"]).save(r"Y:\shots\chargen\_wip\maps_%s.jpg" % sex, quality=88)
    cov = d["cov"] > 0.5
    print("  skc mean on face island:", skc[cov].mean(0), "srcc mean", d["srcc"][cov].mean(0))
