"""Plain Python audit of published dimensions. Use --glb after the full base rebuilds."""
import argparse
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = Path(r"Y:\game\assets\gear\weapons")
# Baselines from the original per-base manifests, in variant order.
CONTRACT = {
    "bow": ("hand_l", "both", 2, [-0.16,0,0], [1.364,1.668,1.784]),
    "lantern": ("hand_l", "l", 1, None, [0.283,0.359,0.504]),
    "flail": ("hand_r", "r", 1, None, [0.469,0.522,0.555]),
    "mace1": ("hand_r", "r", 1, None, [0.654,0.707,0.732]),
    "mace2": ("hand_r", "both", 2, [0,0,-0.34], [1.344,1.464,1.53]),
    "fist": ("hand_r", "r", 1, None, [0.147,0.477,0.424]),
    "polearm": ("hand_r", "both", 2, [0,0,-0.45], [2.03,2.26,2.35]),
    "scythe2": ("hand_r", "both", 2, [0,0,-0.42], [1.79,1.887,2.022]),
    "crossbow": ("hand_r", "both", 2, [0.27,0,0.04], [0.698,0.841,0.871]),
    "shield": ("forearm_l", "l", 1, None, [0.559,0.671,0.966]),
    "grimoire": ("hand_l", "l", 1, None, [0.319,0.256,0.398]),
    "dagger": ("hand_r", "r", 1, None, [0.356,0.388,0.446]),
    "scythe1": ("hand_r", "r", 1, None, [0.49,0.663,0.81]),
    "sword1": ("hand_r", "r", 1, None, [0.773,0.873,1.091]),
    "sword2": ("hand_r", "both", 2, [0,0,-0.185], [1.55,1.77,1.798]),
    "axe1": ("hand_r", "r", 1, None, [0.55,0.67,0.79]),
    "axe2": ("hand_r", "both", 2, [0,0,-0.36], [1.468,1.489,1.61]),
}


def check_glb(path, entry):
    with path.open("rb") as f:
        magic, version, size, n, kind = struct.unpack("<4sIII4s", f.read(20))
        if (magic, version, size, kind) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError("bad GLB header")
        data = json.loads(f.read(n))
    model, = [node for node in data["nodes"] if "mesh" in node]
    extras = model["extras"]
    if any(extras[k] != entry[k] for k in ("id", "base", "mount", "grip")):
        raise ValueError("GLB identity or grip mismatch")
    if extras.get("grip2_offset") != entry["grip2"] or abs(extras["length_m"]-entry["length"]) > .00051:
        raise ValueError("GLB Grip2 or extent mismatch")
    if any(model.get("translation", [0, 0, 0])) or model.get("scale", [1, 1, 1]) != [1, 1, 1]:
        raise ValueError("unexpected transform on model")
    for image in data["images"]:
        if "uri" in image and not (path.parent/image["uri"]).is_file():
            raise ValueError("missing " + image["uri"])
    if entry["base"] == "lantern":
        mats = {m["name"]: m for m in data["materials"]}
        glass = mats["wpn_lantern_glass"]
        veil = mats["emis_lantern_flame_mantle"]
        if glass["alphaMode"] != "BLEND" or veil["alphaMode"] != "BLEND":
            raise ValueError("opacity flag lost")
        if not glass["doubleSided"] or "baseColorTexture" not in glass["pbrMetallicRoughness"]:
            raise ValueError("glass texture or back face lost")
        if "baseColorTexture" not in veil["pbrMetallicRoughness"]:
            raise ValueError("mantle opacity gradient missing")
        for mat in (veil, mats["emis_lantern_flame"]):
            if "emissiveTexture" not in mat:
                raise ValueError("missing flame ramp")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--glb", action="store_true")
    parser.add_argument("bases", nargs="*")
    args = parser.parse_args()
    failures = 0
    for base in args.bases or CONTRACT:
        try:
            mount, grip, hands, grip2, lengths = CONTRACT[base]
            data = json.loads((HERE/"_manifest"/("wpn_"+base+".json")).read_text(encoding="utf8"))
            by_v = {m["variant"]: m for m in data["entries"]}
            for v, length in enumerate(lengths, 1):
                e = by_v[v]
                mid = "wpn_%s_v%d" % (base, v)
                actual = tuple(e[k] for k in ("id", "base", "mount", "grip", "hands", "grip2", "length"))
                expected = (mid, base, mount, grip, hands, grip2, length)
                if actual != expected:
                    raise ValueError("expected %s, got %s" % (expected, actual))
                if args.glb:
                    check_glb(OUTPUT/(mid+".glb"), e)
                if e["tris"] > 6000:
                    print("WARN", mid, e["tris"], "tris")
            print("OK", base, lengths)
        except (KeyError, ValueError, OSError, struct.error) as exc:
            print("FAIL", base, exc)
            failures += 1
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
