"""face_sheet.py <spec.json>: renders the cells of a contact sheet from exported files (lookdev.Hero).

spec = { "name": "defaults", "cell": [w, h], "cols": n, "title": "...", "samples": 24,
         "items": [ { "cls": "emberblade", "sex": "m", "face": {FaceData-like}, "view": "face" | [target..] ,
                      "label": "text", "pose": ["Clip", 0.5] } ... ] }
Writes Y:\\shots\\chargen\\_frames\\<name>_<i>.png and <name>.json (files + labels); compose with sheet_compose.py.
A face may give "preset": id (presets.py), then its other keys override the preset."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lookdev import *

spec_path = args()[0]
with open(spec_path, "r", encoding="utf8") as f:
    spec = json.load(f)
name = spec["name"]
FR = os.path.join(SHOTS, "_frames")
os.makedirs(FR, exist_ok=True)
cw, ch = spec.get("cell", [420, 520])
reset_scene()
acts = None
if any(it.get("pose") for it in spec["items"]):
    acts = load_actions()
setup_render(cw, ch, samples=int(spec.get("samples", 24)))
face_stage()
cam = make_camera()


def resolve(face):
    f = dict(face or {})
    pid = f.pop("preset", None)
    if pid:
        import presets
        base = dict(presets.get(pid))
        m = dict(base.get("morph") or {})
        m.update(f.pop("morph", {}) or {})
        ov = dict(base.get("overlays") or {})
        ov.update(f.pop("overlays", {}) or {})
        base.update(f)
        base["morph"] = m
        base["overlays"] = ov
        return base
    return f


files, labels = [], []
hero, key = None, None
for i, it in enumerate(spec["items"]):
    face = resolve(it.get("face"))
    k = json.dumps([it["cls"], it["sex"], face], sort_keys=True)
    if k != key:
        if hero is not None:
            hero.remove()
        hero = Hero(it["cls"], it["sex"], face)
        key = k
    if it.get("pose"):
        hero.pose(acts[it["pose"][0]], float(it["pose"][1]))
    else:
        hero.pose(None)
    V = hero_views(hero)
    v = it.get("view", "face")
    p = os.path.join(FR, "%s_%03d.png" % (name, i))
    shoot(cam, V[v] if isinstance(v, str) else tuple([tuple(v[0])] + list(v[1:])), p)
    files.append(p)
    labels.append(it.get("label", ""))
with open(os.path.join(FR, name + ".json"), "w", encoding="utf8") as f:
    json.dump(dict(name=name, files=files, labels=labels, cols=spec.get("cols", 6), cell=[cw, ch], title=spec.get("title", "")), f, ensure_ascii=False, indent=1)
log("frames of sheet", name, len(files))
