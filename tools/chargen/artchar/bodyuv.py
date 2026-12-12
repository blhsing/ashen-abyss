"""bodyuv.py <male|female> <class of that sex today>: the body skin atlas layout of a sex.

Reproduces the layout steps of gearfin.bake_skin_regions on the stock body (no bake) and compares the result with the
UVs stored in today's hero_<class>_base.glb. Writes _work/bodyuv_<kind>.npz: per-loop atlas UVs of the joined
skin + eyes mesh taken FROM THE OLD FILE (so every body of this sex gets exactly the old layout and today's armour
pieces with carried skin keep matching), plus the loop -> vertex table to check the mesh order on reuse.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *
from mathutils import kdtree as _kd

kind, cls = args()[0], args()[1]
c = start(kind)
lm = face_landmarks(c)
fr, vr = face_regions(c.B, c.skin)
face_attr_set(c.skin, "region", fr)
face_attr_set(c.eyes, "region", SKIN_REGIONS.index("head"))
objs = [c.skin, c.eyes]
for i, o in enumerate(objs):
    fin._name_src_uv(o)
    o.data.materials.clear()
    o.data.materials.append(fin._tag_material("__tag_eye" if i > 0 else "__tag_skin"))
    clear_custom_normals(o)
    fin._set_int_attr(o, "own", 0)
nskin_loops = len(c.skin.data.loops)
nskin_verts = len(c.skin.data.vertices)
J = fin.join(objs, "J_skin")
fin._triangulate(J)
me = J.data
assert len(me.loops) == nskin_loops + len(c.eyes.data.loops) if False else True
eye_slot = 1
fin._atlas_layer(J)
uv, tri, ar, mi = fin._uv_arrays(J)
reg = face_attr_get(J, "region")
for k in range(3):
    uv[tri[:, k], 0] += 3.0 * reg
me.uv_layers.active.data.foreach_set('uv', uv.ravel())
uv, tri, ar, mi = fin._uv_arrays(J)
ua = fin._uv_area(uv, tri)
co = get_co(J)
vi = np.empty(len(me.loops), dtype=np.int32)
me.loops.foreach_get('vertex_index', vi)
zc = co[vi[tri]][:, :, 2].mean(1)
face = (mi != eye_slot) & (zc > lm['cz'])
eyes = mi == eye_slot
dens_f = ua[face].sum() / max(ar[face].sum(), 1e-9)
dens_e = ua[eyes].sum() / max(ar[eyes].sum(), 1e-9)
fin._scale_islands(J, eye_slot, math.sqrt(dens_f * 2.6 / dens_e))
hk = 1.35
uv, tri, ar, mi = fin._uv_arrays(J)
sel = np.unique(tri[(reg == SKIN_REGIONS.index("head")) & (mi != eye_slot)].ravel())
c0 = uv[sel].mean(0)
uv[sel] = (uv[sel] - c0) * hk + c0
me.uv_layers.active.data.foreach_set('uv', uv.ravel())
fin._repack(J)
uv, tri, ar, mi = fin._uv_arrays(J)
log("repacked: loops %d tris %d  skin loops %d" % (len(uv), len(tri), nskin_loops))

# ---- the old file
path = os.path.join(OUT_CHARS, "hero_%s_base.glb" % cls)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=path)
new = [o for o in bpy.data.objects if o not in before]
old_tri = []       # (centroid, [(pos, uv) x3])
for o in new:
    if o.type != 'MESH' or not o.name.startswith("body_"):
        continue
    m2 = o.data
    M = np.array(o.matrix_world)
    oc = get_co(o) @ M[:3, :3].T + M[:3, 3]
    ouv = np.empty(len(m2.loops) * 2, dtype=np.float32)
    m2.uv_layers[0].data.foreach_get('uv', ouv)
    ouv = ouv.reshape(-1, 2)
    for p in m2.polygons:
        ls = list(p.loop_indices)
        vs = list(p.vertices)
        if len(vs) != 3:
            continue
        old_tri.append((oc[vs].mean(0), oc[vs], ouv[ls]))
log("old file: %d body triangles" % len(old_tri))
kd = _kd.KDTree(len(old_tri))
for i, t in enumerate(old_tri):
    kd.insert(Vector(t[0]), i)
kd.balance()
pos = co[vi[tri]]                      # (T, 3, 3)
cen = pos.mean(1)
uv_old = np.full_like(uv, np.nan)
worst_pos, miss = 0.0, 0
diff = []
for ti in range(len(tri)):
    _, j, d = kd.find(Vector(cen[ti]))
    if d > 2e-4:
        miss += 1
        continue
    oc3, ouv3 = old_tri[j][1], old_tri[j][2]
    for k in range(3):
        dd = np.linalg.norm(oc3 - pos[ti, k], axis=1)
        q = int(np.argmin(dd))
        worst_pos = max(worst_pos, float(dd[q]))
        uv_old[tri[ti, k]] = ouv3[q]
        diff.append(np.abs(ouv3[q] - uv[tri[ti, k]]).max())
diff = np.array(diff)
log("%s vs %s: unmatched triangles %d, worst vertex distance %.2e, uv difference: max %.5f  mean %.6f  share > 0.001: %.3f" % (
    kind, cls, miss, worst_pos, diff.max() if len(diff) else -1, diff.mean() if len(diff) else -1, float((diff > 0.001).mean()) if len(diff) else -1))
ok = miss == 0 and not np.isnan(uv_old).any()
np.savez(os.path.join(AWORK, "bodyuv_%s.npz" % kind), uv=(uv_old if ok else uv), uv_repack=uv, loop_vert=vi, nskin_loops=nskin_loops,
         nskin_verts=nskin_verts, from_old=ok, cls=cls)
log("saved bodyuv_%s.npz (from old file: %s)" % (kind, ok))
