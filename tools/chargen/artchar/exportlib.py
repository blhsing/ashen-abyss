"""exportlib -- export helpers of the 0.5 character files: glb with blend shapes, glb post-processing, shared pieces."""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *


def load_build_base():
    """the functions of gear/armor/build_base.py (loincloth, chest_wrap ...) without running its main()"""
    path = os.path.join(ARMOR, "build_base.py")
    with open(path, "r", encoding="utf8") as f:
        src = f.read()
    i = src.rindex("\nmain()")
    ns = {"__name__": "build_base_lib", "__file__": path}
    saved = list(sys.argv)
    exec(compile(src[:i], path, "exec"), ns)
    sys.argv[:] = saved

    class NS:
        pass
    m = NS()
    m.__dict__.update(ns)
    return m


def export_glb_morph(path, finals, arm):
    """gearfin.export_glb + blend shapes (positions and normals, sparse where that is smaller)"""
    sc = bpy.context.scene
    for k in list(sc.keys()):
        del sc[k]
    fin._select_only(finals + [arm], arm)
    kw = dict(
        filepath=path, export_format='GLB', use_selection=True,
        export_animations=False, export_skins=True, export_yup=True, export_apply=False,
        export_materials='EXPORT', export_image_format='AUTO', export_jpeg_quality=92, export_image_quality=92,
        export_tangents=True, export_normals=True, export_texcoords=True, export_vertex_color='NONE',
        export_all_influences=False, export_influence_nb=4, export_def_bones=False,
        export_rest_position_armature=True, export_attributes=False, export_extras=True,
        export_morph=True, export_morph_normal=True, export_morph_tangent=False,
        export_cameras=False, export_lights=False)
    for extra in (dict(export_try_sparse_sk=True, export_try_omit_sparse_sk=False), dict(export_try_sparse_sk=True), dict()):
        try:
            bpy.ops.export_scene.gltf(**kw, **extra)
            break
        except TypeError as ex:
            log("gltf export option retry:", str(ex)[:100])
    return os.path.getsize(path)


# ---------------------------------------------------------------------------------------------- glb accessors
_CT = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _view(js, binc, bv_index, offset, comp, count, ncomp):
    bv = js["bufferViews"][bv_index]
    fmt, sz = _CT[comp]
    start = bv.get("byteOffset", 0) + offset
    stride = bv.get("byteStride", 0) or sz * ncomp
    if stride == sz * ncomp:
        a = np.frombuffer(binc, dtype=np.dtype(fmt).newbyteorder('<'), count=count * ncomp, offset=start).reshape(count, ncomp)
        return a, start
    raise RuntimeError("interleaved accessor")


def acc_read(js, binc, ai):
    a = js["accessors"][ai]
    n, nc = a["count"], _NC[a["type"]]
    if "bufferView" in a:
        out = np.array(_view(js, binc, a["bufferView"], a.get("byteOffset", 0), a["componentType"], n, nc)[0], dtype=np.float64)
    else:
        out = np.zeros((n, nc))
    sp = a.get("sparse")
    if sp:
        idx = _view(js, binc, sp["indices"]["bufferView"], sp["indices"].get("byteOffset", 0), sp["indices"]["componentType"], sp["count"], 1)[0][:, 0]
        val = _view(js, binc, sp["values"]["bufferView"], sp["values"].get("byteOffset", 0), a["componentType"], sp["count"], nc)[0]
        out[idx.astype(np.int64)] = val
    return out


def acc_zero_rows(js, binc, ai, rows):
    """zero the given vertex rows of a float accessor in place (binc: bytearray); works for dense and sparse ones"""
    a = js["accessors"][ai]
    n, nc = a["count"], _NC[a["type"]]
    assert a["componentType"] == 5126
    mask = np.zeros(n, dtype=bool)
    mask[rows] = True
    done = 0
    if "bufferView" in a:
        _, start = _view(js, binc, a["bufferView"], a.get("byteOffset", 0), 5126, n, nc)
        arr = np.frombuffer(binc, dtype='<f4', count=n * nc, offset=start).reshape(n, nc)
        arr[mask] = 0.0
        done += int(mask.sum())
    sp = a.get("sparse")
    if sp:
        idx = _view(js, binc, sp["indices"]["bufferView"], sp["indices"].get("byteOffset", 0), sp["indices"]["componentType"], sp["count"], 1)[0][:, 0].astype(np.int64)
        _, start = _view(js, binc, sp["values"]["bufferView"], sp["values"].get("byteOffset", 0), 5126, sp["count"], nc)
        arr = np.frombuffer(binc, dtype='<f4', count=sp["count"] * nc, offset=start).reshape(sp["count"], nc)
        hit = mask[idx]
        arr[hit] = 0.0
        done += int(hit.sum())
    return done


def fix_glb(path, extras=None, uri_for=None, mask_materials=("hair_brow", "hair_beard")):
    """post-process an exported file:
    * scene extras;
    * blend-shape NORMAL deltas are zeroed wherever the shape does not move the vertex (the exporter compares the
      automatic normal of a shape with the stored custom normal of the basis, which differs on region borders: a border
      vertex would turn its normal with every slider and open a shading seam against the neighbouring region);
    * materials whose name starts with one of mask_materials become alpha-scissor (alphaMode MASK);
    * images for which uri_for(name) gives a path are referenced there instead of embedded."""
    js, binc = glb_read(path)
    binc = bytearray(binc)
    nz = 0
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            for tg in prim.get("targets", []) or []:
                if "POSITION" not in tg or "NORMAL" not in tg:
                    continue
                dp = acc_read(js, binc, tg["POSITION"])
                still = np.nonzero(np.abs(dp).max(1) < 1e-7)[0]
                nz += acc_zero_rows(js, binc, tg["NORMAL"], still)
    for m in js.get("materials", []):
        if any(m.get("name", "").startswith(p) for p in mask_materials):
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = 0.5
            m["doubleSided"] = False
    if extras:
        for sc in js.get("scenes", []):
            sc.setdefault("extras", {}).update(extras)
    glb_write(path, js, bytes(binc))
    done = []
    if uri_for is not None:
        done = glb_externalize(path, lambda name, mime: uri_for(name))
    js, _ = glb_read(path)
    nt = sum(len(p.get("targets", []) or []) for m in js.get("meshes", []) for p in m.get("primitives", []))
    log("fixed %s: %d shape targets, %d still normals zeroed, %d images referenced outside %s" % (os.path.basename(path), nt, nz, len(done), [d[1] for d in done]))
    return js


def face_uri(name):
    """images of the face library are shared files in chars/face/ (the base bodies sit one folder up)"""
    n = name.split(".")[0]
    if n.startswith("brow_"):
        return "face/%s.png" % n
    if n.startswith("beardtex_") and n.endswith("_c"):
        return "face/%s.png" % n
    if n.startswith(("hairtex_", "beardtex_")):
        return "face/%s.jpg" % n
    return None


def append_face_asset(kind, aid, arm):
    """the mesh of a hair / beard file of the face library, bound to this armature"""
    path = os.path.join(FACE, "%s_%s.glb" % (kind, aid))
    if not os.path.isfile(path):
        log("face asset missing:", path)
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    mesh = [o for o in new if o.type == 'MESH']
    out = None
    for o in new:
        if o.type == 'MESH' and out is None:
            out = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    if out is not None:
        rebind(out, arm)
    return out
