"""dbg_parts.py <class> <look> [--sex m|f]: build a look without baking and list its parts (slot, class, src, tris, bbox).
With --sex the parts are those fitted to hero_<class>_<sex>_base.glb, and each part's clearance from that body is
listed too (min signed distance in mm: negative = sunk into the skin)."""
import sys, os, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gearlib import *
from gearkit import *
import sexlib
from build_set import build_parts

sex, rest = sexlib.take_sex(args())
cls, look = rest[0], rest[1]
c, K, bsex = build_parts(cls, look, sex)
bvh = None
if bsex:
    import bodyfit
    bvh = c.field.bvhB
tot = {}
for o in mk.PARTS:
    mk.apply_mods(o)
    co = get_co(o)
    if not len(co):
        log("EMPTY PART", o["slot"], o.name)
        continue
    t = mk.tri_count(o)
    tot[o["slot"]] = tot.get(o["slot"], 0) + t
    extra = ""
    if bvh is not None:
        h, _, _ = bodyfit.Field._signed(bvh, co)
        nin = int((h < -0.0005).sum())
        if "clearA_mm" in o.keys():
            tag = "  [fitted: on A %.1f mm%s]" % (o["clearA_mm"], ", eased %.1f" % o["eased_mm"] if "eased_mm" in o.keys() else "")
        elif "nativeA_mm" in o.keys():
            # WORSE = clearly deeper in this body than the same part was in its own
            worse = (h.min() * 1000 < o["nativeA_mm"] - 6.0 and h.min() < -0.004) or nin > 2 * o["nativeA_in"] + 12
            tag = "  [native: on A %.1f mm, %d inside%s]%s" % (o["nativeA_mm"], o["nativeA_in"],
                                                               ", eased %.1f" % o["eased_mm"] if "eased_mm" in o.keys() else "", "  WORSE" if worse else "")
        else:
            tag = ""
        extra = "  clear %5.1f mm (%d verts inside)%s" % (h.min() * 1000, nin, tag)
    log("%-6s %-22s %-7s %-14s tris %5d  x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f%s" % (o["slot"], o.name, o["cls"], o["src"], t,
        co[:, 0].min(), co[:, 0].max(), co[:, 1].min(), co[:, 1].max(), co[:, 2].min(), co[:, 2].max(), extra))
log("tris per slot", tot, "total", sum(tot.values()))
