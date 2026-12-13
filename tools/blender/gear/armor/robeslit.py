"""Lapped riding slits for robes, open coats and aprons. Coordinates in Blender rest metres.

Cut before Solidify on a loft, after fitting on an already baked signature
piece. Keep panel ownership from BEFORE the underlap crosses x=0.
"""
import numpy as np

import drapefix

TOP = 0.72
LAP = 0.026
DEPTH = 0.012
EPS = 1e-5


def robe_island(P):
    """A full-width long layer, or a separate circumferential border.
    Exclude hose on individual legs, belts, books, stoles and boots.
    """
    x, y, z = P.T
    low = z < 0.42
    if not low.any() or z.min() > 0.33 or x[low].min() > -0.115 or x[low].max() < 0.115:
        return False
    border = z.max() < 0.38 and np.ptp(y) > 0.18
    return (z.max() > 0.80 or border) and np.ptp(y[low]) > 0.12


def lap_points(P, owner, *, openings=("front", "rear")):
    """Return physical positions and points at which to sample DrapeField.
    owner is the original panel sign (+X left), zero off the cut garment.
    The visible edge stays put. The hidden edge crosses under it, with the
    handedness reversed at the back. Both meet at the uncut yoke.
    """
    x, y, z = P.T
    back = np.where(y > drapefix.VENT_Y, 1, -1)
    t = drapefix.sstep(TOP - z, 0.0, 0.115) * (owner != 0)
    # An open coat already has two finished front edges. Do not pull
    # either edge across its authored gap when adding the rear pleat.
    t *= np.where(back < 0, "front" in openings, "rear" in openings)
    edge = 1.0 - drapefix.sstep(np.abs(x), 0.0, 0.075)
    tuck = edge * t * (owner == back)
    physical = P.copy()
    physical[:, 0] -= owner * LAP * tuck
    physical[:, 1] -= back * DEPTH * np.sqrt(tuck)
    sample = P.copy()
    # Never sample the opposite thigh just because the lip overlaps it.
    # Use the normal rear averaging and shin timing at the same height.
    sample[:, 0] += owner * t * np.maximum(0.034 - np.abs(x), 0.0)
    return physical, sample


def _bisect(bm, faces, point, normal):
    import bmesh
    if not faces:
        return
    edges = {e for f in faces for e in f.edges}
    verts = {v for e in edges for v in e.verts}
    bmesh.ops.bisect_plane(bm, geom=list(verts) + list(edges) + faces,
                           plane_co=point, plane_no=normal, dist=EPS)


def _split(bm, selected):
    """Use face membership, including at pre-existing glTF UV splits.
    A cut ending on the common z ring leaves its top vertex shared.
    """
    import bmesh
    bm.faces.index_update()
    layer = bm.faces.layers.int.new("robe_cut")
    for f in bm.faces:
        f[layer] = int(selected is None or selected[f.index])
    # Bisect only the centre strip. New faces inherit the face flag and
    # interpolated loop data (including atlas UVs and stored split normals).
    def across(f):
        return min(v.co.x for v in f.verts) <= EPS and max(v.co.x for v in f.verts) >= -EPS

    waist = [f for f in bm.faces if f[layer] and across(f) and
             min(v.co.z for v in f.verts) < TOP < max(v.co.z for v in f.verts)]
    _bisect(bm, waist, (0, 0, TOP), (0, 0, 1))
    strip = [f for f in bm.faces if f[layer] and across(f) and
             min(v.co.z for v in f.verts) < TOP - EPS]
    _bisect(bm, strip, (0, 0, 0), (1, 0, 0))
    cut = [e for e in bm.edges if e.is_manifold and all(f[layer] for f in e.link_faces)
           and all(abs(v.co.x) <= EPS and v.co.z <= TOP + EPS for v in e.verts)]
    if cut:
        bmesh.ops.split_edges(bm, edges=cut)

    bm.verts.index_update()
    owner = np.zeros(len(bm.verts), dtype=np.int8)
    for f in bm.faces:
        if not f[layer] or min(v.co.z for v in f.verts) >= TOP - EPS:
            continue
        side = 1 if f.calc_center_median().x > 0 else -1
        for v in f.verts:
            if v.co.z >= TOP - EPS:
                continue
            if side * v.co.x < -EPS or owner[v.index] == -side:
                raise RuntimeError("Robe slit still bridged below the yoke")
            owner[v.index] = side
    bm.faces.layers.int.remove(layer)
    return owner


def cut_robe(o, ref, selected=None, strength=1.0, *, openings=("front", "rear")):
    """selected is a face mask for a fitted atlas, None for a fresh loft.
    On fresh cloth, openings lists the centre crossings in the input sheet.
    A wrap coat crosses only at the rear and a flat apron only at the front.
    """
    import bmesh
    from gearlib import log, set_weights
    from gearfin import store_corner_normals, restore_corner_normals

    baked = selected is not None
    me = o.data
    if baked:
        store_corner_normals(o)
    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        owner = _split(bm, selected)
        P = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
        physical, sample = lap_points(P, owner, openings=openings)
        for v in bm.verts:
            if owner[v.index]:
                v.co = physical[v.index]
        field = drapefix.field_of(ref)
        if baked:
            # Write only the robe vertices. Leave every unrelated vertex
            # group (including non-drape joints) in the joined mesh intact.
            ids = np.flatnonzero(owner)
            W, names = field.weights(sample[ids], roll_fold=strength)
            groups = {}
            for j in np.flatnonzero(W.any(axis=0)):
                group = o.vertex_groups.get(names[j])
                if group is None:
                    group = o.vertex_groups.new(name=names[j])
                groups[j] = group.index
            deform = bm.verts.layers.deform.verify()
            bm.verts.ensure_lookup_table()
            for i, row in zip(ids, W):
                weights = bm.verts[int(i)][deform]
                weights.clear()
                for j in np.flatnonzero(row):
                    weights[groups[j]] = float(row[j])
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        bm.normal_update()
        bm.to_mesh(me)
    finally:
        bm.free()
    me.update()
    if baked:
        restore_corner_normals(o)
    else:
        W, names = field.weights(sample, roll_fold=strength)
        set_weights(o, W, names, 4)
    o["robe_slits"] = True
    lips = (owner != 0) & (np.abs(P[:, 0]) <= EPS)
    front = P[:, 1] < drapefix.VENT_Y
    counts = [int((lips & face & (owner == side)).sum())
              for face in (front, ~front) for side in (-1, 1)]
    if not baked:
        for where, pair in (("front", counts[:2]), ("rear", counts[2:])):
            if (where in openings and not all(pair)) or (where not in openings and any(pair)):
                raise RuntimeError("%s: unexpected %s slit lip counts %s" % (o.name, where, pair))
    log("   robe slits: %s front R/L %d/%d rear R/L %d/%d, %d panel verts" %
        (o.name, *counts, int(np.count_nonzero(owner))))
    return counts
