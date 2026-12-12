"""Read-only round 8 audit after make_manifest.py. Plain Python, no bpy."""
import json
import os
import struct
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glbjson import read_glb
import sexlib


def vectors(js, data, index, dim):
    a = js["accessors"][index]
    if a["componentType"] != 5126 or a["type"] != "VEC%d" % dim or "sparse" in a:
        raise ValueError("expected dense float position/UV data")
    view = js["bufferViews"][a["bufferView"]]
    offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    fmt = struct.Struct("<%df" % dim)
    for i in range(a["count"]):
        yield fmt.unpack_from(data, offset + i * view.get("byteStride", fmt.size))


def samples(js, data, node):
    for pr in js["meshes"][node["mesh"]]["primitives"]:
        a = pr["attributes"]
        yield from zip(vectors(js, data, a["POSITION"], 3), vectors(js, data, a["TEXCOORD_0"], 2), strict=True)


def cell(p):
    return tuple(round(v * 10000) for v in p)


def matches(ref, p, uv):
    # Keep every UV at a seam. Round-trip float error can cross a bin edge.
    key = cell(p)
    for offset in product((0, -1, 1), repeat=3):
        k = tuple(x + d for x, d in zip(key, offset))
        for q, st in ref.get(k, ()):
            if max(abs(a - b) for a, b in zip(p, q)) < 1e-5 and max(abs(a - b) for a, b in zip(uv, st)) < 2e-6:
                return True
    return False


def check_set(cls, sex, entries):
    stem = "hero_%s_%s_base" % (cls, sex)
    js, data = read_glb(Path(sexlib.GAME_CHARS) / (stem + ".glb"))
    ref = defaultdict(list)
    for node in js["nodes"]:
        if "mesh" in node and node.get("name", "").startswith("body_"):
            for p, uv in samples(js, data, node):
                ref[cell(p)].append((p, uv))
    if not ref:
        raise ValueError(stem + " missing body regions")
    count = 0
    for slot, look in product(("helm", "chest", "gloves", "pants", "boots"), ("t1", "t2", "t3", "t4")):
        pid = sexlib.piece_id(cls, slot, look, sex)
        alias = sexlib.sexed_id(cls, slot, look, sex)
        js, data = read_glb(Path(sexlib.GAME_ARMOR) / (pid + ".glb"))
        extras = js["scenes"][0]["extras"]
        hides = list(filter(None, extras["hide_body_regions"].split(",")))
        if extras["sex"] != sex or (slot == "helm" and "hair" not in hides):
            raise ValueError(pid + " wrong sex or missing hair hide")
        for key in {pid, alias}:
            e = entries[key]
            if (e["file"] != "res://assets/gear/armor/" + pid + ".glb" or e["sex"] != sex
                    or e["hides"] != hides or (key != pid and e.get("alias_of") != pid)):
                raise ValueError(key + " stale manifest entry")
        for node in js["nodes"]:
            if "mesh" not in node or not node["name"].endswith("_skin"):
                continue
            for pr in js["meshes"][node["mesh"]]["primitives"]:
                mat = js["materials"][pr["material"]]
                tex = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
                uri = js["images"][js["textures"][tex]["source"]].get("uri", "")
                if not Path(uri).name.startswith(stem + "_skin_"):
                    raise ValueError(pid + " unexpected skin atlas " + uri)
            for p, uv in samples(js, data, node):
                if not matches(ref, p, uv):
                    raise ValueError("%s unmatched carried skin at %s UV %s" % (pid, p, uv))
                count += 1
    print(stem, "20 pieces OK, carried skin samples checked", count)


if __name__ == "__main__":
    path = Path(sexlib.GAME_ARMOR).parent / "gear_manifest_armor.json"
    manifest = json.loads(path.read_text(encoding="utf8"))
    entries = {e["id"]: e for e in manifest["entries"]}
    if manifest["version"] != 2 or len(entries) != 480 or len(manifest["entries"]) != 480:
        raise ValueError("expected v2, 320 pieces and 160 aliases")
    for cls in sexlib.CUR_SEX:
        for sex in ("m", "f"):
            check_set(cls, sex, entries)
