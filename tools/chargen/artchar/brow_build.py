"""brow_build.py <male|female>: the brow styles of the face library as mesh assets of one sex.
-> game/assets/chars/face/brow_<sex>_<style>.glb (node `brows`, material `hair_brow_<style>`, alphaMode MASK, picture
   face/brow_<style>.png by reference; the head's shapes for its vertices + fm_brow_thick_thin / _thick)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headlib import *
from exportlib import *

kind = args()[0]
STYLES = ["soft", "thin", "straight", "thick", "sword", "bushy", "slit", "faint"]
h = make_head(kind)
for st in STYLES:
    B = make_brows(h)
    B.data.materials.append(brow_material(st, "hair_brow_%s" % st))
    for k in list(B.keys()):
        del B[k]
    path = os.path.join(FACE, "brow_%s_%s.glb" % (h.sex, st))
    export_glb_morph(path, [B], h.c.arm)
    fix_glb(path, extras={"face_asset": "brows", "id": "%s_%s" % (h.sex, st), "sex": h.sex}, uri_for=lambda n: ("%s.png" % n.split(".")[0]) if n.startswith("brow_") else None)
    bpy.data.objects.remove(B, do_unlink=True)
log("brows of", kind, "done")
