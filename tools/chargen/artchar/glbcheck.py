"""glbcheck.py <file.glb> [old.glb]: summary of a .glb (meshes, shapes, images, sizes); with a second file: are the
`body_*` meshes other than the head vertex-for-vertex the same? (offline, no Blender)"""
import sys, json, struct
import numpy as np

_CT = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read(path):
    data = open(path, "rb").read()
    magic, ver, length = struct.unpack_from("<4sII", data, 0)
    off, js, binc = 12, None, b""
    while off < length:
        clen, ctype = struct.unpack_from("<I4s", data, off)
        body = data[off + 8:off + 8 + clen]
        if ctype == b"JSON":
            js = json.loads(body.decode("utf8"))
        elif ctype == b"BIN\x00":
            binc = body
        off += 8 + clen
    return js, binc


def acc(js, binc, ai):
    a = js["accessors"][ai]
    n, nc = a["count"], _NC[a["type"]]
    fmt, sz = _CT[a["componentType"]]
    if "bufferView" in a:
        bv = js["bufferViews"][a["bufferView"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = bv.get("byteStride", 0) or sz * nc
        if stride == sz * nc:
            out = np.frombuffer(binc, dtype=np.dtype(fmt).newbyteorder('<'), count=n * nc, offset=start).reshape(n, nc).astype(np.float64)
        else:
            out = np.array([np.frombuffer(binc, dtype=np.dtype(fmt).newbyteorder('<'), count=nc, offset=start + i * stride) for i in range(n)], dtype=np.float64)
    else:
        out = np.zeros((n, nc))
    sp = a.get("sparse")
    if sp:
        ib = js["bufferViews"][sp["indices"]["bufferView"]]
        fi, si = _CT[sp["indices"]["componentType"]]
        idx = np.frombuffer(binc, dtype=np.dtype(fi).newbyteorder('<'), count=sp["count"], offset=ib.get("byteOffset", 0) + sp["indices"].get("byteOffset", 0))
        vb = js["bufferViews"][sp["values"]["bufferView"]]
        val = np.frombuffer(binc, dtype=np.dtype(fmt).newbyteorder('<'), count=sp["count"] * nc, offset=vb.get("byteOffset", 0) + sp["values"].get("byteOffset", 0)).reshape(-1, nc)
        out[idx.astype(np.int64)] = val
    return out


def meshes(js, binc):
    out = {}
    for n in js["nodes"]:
        if "mesh" not in n:
            continue
        m = js["meshes"][n["mesh"]]
        P, T = [], 0
        for pr in m["primitives"]:
            P.append(acc(js, binc, pr["attributes"]["POSITION"]))
            T += js["accessors"][pr["indices"]]["count"] // 3
        out[n["name"]] = dict(pos=np.concatenate(P), tris=T, targets=(m.get("extras") or {}).get("targetNames") or [], prims=m["primitives"],
                              mats=[js["materials"][p["material"]]["name"] for p in m["primitives"] if "material" in p])
    return out


if __name__ == "__main__":
    js, binc = read(sys.argv[1])
    M = meshes(js, binc)
    print(sys.argv[1], "bin %.2f MB" % (len(binc) / 1e6), "nodes", len(js["nodes"]), "skins", len(js.get("skins", [])), "joints", len(js["skins"][0]["joints"]) if js.get("skins") else 0)
    for n, m in sorted(M.items()):
        sparse = sum(1 for pr in m["prims"] for t in (pr.get("targets") or []) if "sparse" in js["accessors"][t["POSITION"]])
        nt = sum(len(pr.get("targets") or []) for pr in m["prims"])
        print("  %-16s verts %5d tris %5d  targets %3d (sparse %3d)  mats %s  bbox y %.3f..%.3f" % (n, len(m["pos"]), m["tris"], nt, sparse, m["mats"], m["pos"][:, 1].min(), m["pos"][:, 1].max()))
    for im in js.get("images", []):
        print("  image", im.get("name"), im.get("uri") or ("embedded %s" % im.get("mimeType")))
    for mt in js.get("materials", []):
        print("  material", mt.get("name"), mt.get("alphaMode", "OPAQUE"), "doubleSided" if mt.get("doubleSided") else "")
    print("  scene extras", js["scenes"][0].get("extras"))
    h = M.get("body_head")
    if h and h["targets"]:
        print("  head shapes:", len(h["targets"]), h["targets"][:4], "...")
    if len(sys.argv) > 2:
        js2, b2 = read(sys.argv[2])
        M2 = meshes(js2, b2)
        for n, m in sorted(M.items()):
            if not n.startswith("body_") or n == "body_head" or n not in M2:
                continue
            a, b = m["pos"], M2[n]["pos"]
            if a.shape != b.shape:
                print("  %-16s DIFFERENT vertex count %d vs %d" % (n, len(a), len(b)))
                continue
            print("  %-16s same count, max position difference %.2e" % (n, np.abs(a - b).max()))
