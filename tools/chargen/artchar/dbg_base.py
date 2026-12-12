import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headlib import *
h = Head("female")
co0 = h.co.copy()
log("free stats", h.free().min(), h.free().max(), h.free().mean())
h.apply_base(BASE_W["female"])
log("moved max", np.abs(h.co - co0).max(), "obj co diff", np.abs(get_co(h.obj) - co0).max())
import faceshape as fs
M0 = fs.morph_fields(h.lm_stock)
for k in ("fm_lip_upper_full", "fm_eye_size_big", "fm_cheek_full"):
    log(k, np.abs(M0[k](co0)).max())
log("lm ls", h.lm_stock.ls, h.lm.ls, "eye", h.lm_stock.eye, h.lm.eye, "er", h.lm_stock.er, h.lm.er)
