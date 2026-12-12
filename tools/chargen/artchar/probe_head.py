"""probe_head.py: statistics + clay renders of the stock Quaternius heads (male / female)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *

out = {}
for kind in ("male", "female"):
    c = start(kind)
    B = c.B
    head = B.w("Head") > 0.5
    neck = (B.w("neck_01") + B.w("Head") > 0.5) & ~head
    me = c.skin.data
    nf = sum(1 for p in me.polygons if all(head[v] for v in p.vertices))
    log(kind, "verts", len(B.co), "head verts", int(head.sum()), "head faces", nf, "neck verts", int(neck.sum()), "polys", len(me.polygons),
        "tris", mk.tri_count(c.skin))
    log(kind, "head bbox", np.round(B.co[head].min(0), 4), np.round(B.co[head].max(0), 4))
    log(kind, "neck bbox", np.round(B.co[neck].min(0), 4), np.round(B.co[neck].max(0), 4))
    lm = face_landmarks(c)
    e = get_co(c.eyes)
    log(kind, "eyes verts", len(e), "bbox", np.round(e.min(0), 4), np.round(e.max(0), 4))
    for s in (1, -1):
        m = e[:, 0] * s > 0
        log(kind, "  eye", s, "centre", np.round(e[m].mean(0), 4), "radius", np.round((e[m].max(0) - e[m].min(0)) / 2, 4))
    b = get_co(c.brows)
    log(kind, "brows verts", len(b), "bbox", np.round(b.min(0), 4), np.round(b.max(0), 4), "tris", mk.tri_count(c.brows))
    log(kind, "uv layers skin", [l.name for l in me.uv_layers], "eyes", [l.name for l in c.eyes.data.uv_layers], "brows", [l.name for l in c.brows.data.uv_layers])
    uv = np.empty(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers[0].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    vi = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', vi)
    hm = head[vi]
    log(kind, "head uv bbox", np.round(uv[hm].min(0), 4), np.round(uv[hm].max(0), 4))
    fm = hm & (B.y[vi] < lm["ey"] + 0.06)
    log(kind, "face-front uv bbox", np.round(uv[fm].min(0), 4), np.round(uv[fm].max(0), 4))
    # bone positions
    for bn in ("neck_01", "Head"):
        bb = c.arm.data.bones[bn]
        log(kind, "bone", bn, np.round(np.array(bb.head_local), 4), np.round(np.array(bb.tail_local), 4))
    # profile: silhouette of the mid-line (x ~ 0) front
    mid = head & (np.abs(B.x) < 0.004)
    order = np.argsort(B.z[mid])
    prof = np.stack([B.z[mid][order], B.y[mid][order]], 1)
    log(kind, "midline pts", len(prof))
    out[kind] = dict(lm=lm, nhead=int(head.sum()))
    np.save(os.path.join(AWORK, "stock_%s_co.npy" % kind), B.co)
    np.save(os.path.join(AWORK, "stock_%s_head.npy" % kind), head)
    # clay render
    setup_render(560, 700, samples=32)
    face_stage()
    cam = make_camera()
    for o in (c.skin, c.eyes, c.brows):
        o.data.materials.clear()
    c.skin.data.materials.append(clay_material())
    c.eyes.data.materials.append(clay_material("eye", (0.8, 0.8, 0.8), 0.2))
    c.brows.data.materials.append(clay_material("brow", (0.05, 0.04, 0.03), 0.6))
    c.ref.hide_render = True
    paths = []
    for v in ("front", "q", "side", "low", "bust", "back"):
        paths.append(shoot(cam, v, os.path.join(WIP, "stock_%s_%s.png" % (kind, v))))
    # wireframe
    md = c.skin.modifiers.new("wire", 'WIREFRAME')
    md.thickness = 0.0006
    md.use_replace = False
    md.material_offset = 1
    c.skin.data.materials.append(clay_material("wire", (0.02, 0.02, 0.02), 0.8))
    for v in ("front", "q", "side"):
        paths.append(shoot(cam, v, os.path.join(WIP, "stock_%s_wire_%s.png" % (kind, v))))
    tile(paths, os.path.join(WIP, "stock_%s.jpg" % kind), 5, (560, 700))
with open(os.path.join(AWORK, "probe_head.json"), "w") as f:
    json.dump(out, f, indent=1)
