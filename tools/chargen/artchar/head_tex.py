"""head_tex.py <male|female> [size]: bake the geometry maps + the clean skin relief of the head, in the body skin atlas
of its sex (only the head islands and the two eyeball islands are covered).

-> _work/headb_<sex>_maps.npz : cov (head texels), ecov (eyeball texels), pos, nrm, bd (distance to the neck border),
   srcc (source painting), ao, occ, and the Cycles bake of the clean skin look (skc colour, orm, normal);
   _work/head_<sex>_lm.json : landmarks of the base shape (+ the eyeball islands).
The painters in facepaint.py turn these into the head layers that body_build.py lays into each class atlas.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headlib import *
import texlib as tx

a = args()
kind = a[0]
size = int(a[1]) if len(a) > 1 else 2048
h = make_head(kind, morphs=False)
c = h.c
sex = h.sex
fin._setup_cycles()
# occluder: the stock body without its head faces (shades the underside of the jaw like in the body bake)
bm = bmesh.new()
bm.from_mesh(c.skin.data)
bm.faces.ensure_lookup_table()
dead = [f for f in bm.faces if h.stock_face_head[f.index]]
bmesh.ops.delete(bm, geom=dead, context='FACES')
bm.to_mesh(c.skin.data)
bm.free()
c.skin.data.materials.clear()
c.skin.data.materials.append(mats.plain_material())
h.eyes.data.materials.clear()
h.eyes.data.materials.append(mats.plain_material())
c.ref.hide_render = True
c.brows.hide_render = True
c.eyes.hide_render = True
H = h.obj
lm = h.lm
me = H.data
at = me.attributes.new("bd", 'FLOAT', 'POINT')
at.data.foreach_set('value', h.bdist.astype(np.float32))
t0 = time.time()
MG = 4
cov = tx.bake_emit(H, size, 'one', margin=0)[..., 0]
pos = tx.bake_emit(H, size, 'pos', margin=MG)[..., :3]
nrm = tx.bake_emit(H, size, 'nrm', margin=MG)[..., :3]
bd = tx.bake_emit(H, size, ('attr', 'bd'), margin=MG)[..., 0]
valid = (np.abs(pos).sum(-1) > 1e-6).astype(np.float32)             # head texels + bake margin
files = bare_skin_files(kind)
srcc = tx.bake_emit(H, size, ('tex', files[0], 'uv_src'), samples=4, margin=MG)[..., :3]
ecov = tx.bake_emit(h.eyes, size, 'one', margin=0)[..., 0]
epos = tx.bake_emit(h.eyes, size, 'pos', margin=MG)[..., :3]
log("geometry maps %.0fs" % (time.time() - t0))
# clean skin look: fine pores and creases only (no grime, no scars, no stubble, little age)
lmf = dict(ex=float(lm.eye[0]), ey=float(lm.eye[1] - 0.003), ez=float(lm.eye[2]), ny=float(lm.tip[1]), nz=float(lm.tip[2]), cz=float(lm.menton[2]))
mats.skin_src("__skin", files, "uv_src", lmf, male=(kind == "male"), stubble=0.0, scars=0.0, grime=0.0, pores=0.75 if kind == "male" else 0.6, age=0.12)
sm = mats.SRCM["__skin"]
for n in sm.node_tree.nodes:
    if n.type == 'NORMAL_MAP':
        n.inputs['Strength'].default_value = 0.68 if kind == "male" else 0.62      # the sculpted planes of the source, softened
H.data.materials.clear()
H.data.materials.append(sm)
P = fin._bake_set(H, size, "skin", edge=False)
ao = np.clip(fin._bake(H, size, 'ao', 32, 0.30)[..., 0], 0, 1)
occ = 1.0 - np.clip(fin._bake(H, size, 'ao', 24, 0.024)[..., 0], 0, 1)
np.savez_compressed(os.path.join(AWORK, "headb_%s_maps.npz" % sex), cov=cov, valid=valid, ecov=ecov, pos=pos, epos=epos, nrm=nrm, bd=bd, srcc=srcc,
                    ao=ao, occ=occ, skc=P['color'], orm=P['orm'], normal=P['normal'])
d = {k: (v.tolist() if not np.isscalar(v) else float(v)) for k, v in lm.items()}
d["eye_islands"] = h.eye_islands
with open(os.path.join(AWORK, "head_%s_lm.json" % sex), "w") as f:
    json.dump(d, f, indent=1)
log("saved headb_%s_maps.npz  (%d px, %.0fs, head texels %.1f %%, eye texels %.2f %%)" % (sex, size, time.time() - t0, cov.mean() * 100, ecov.mean() * 100))
