"""sheet_compose.py <name> [out.jpg] [--scale 0.5]: contact sheet with zh-TW labels from the frames face_sheet.py
rendered (Y:\\shots\\chargen\\_frames\\<name>.json) -> Y:\\shots\\chargen\\<name>.jpg  (offline, Pillow)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgio as io

a = sys.argv[1:]
name = a[0]
FR = r"Y:\shots\chargen\_frames"
d = json.load(open(os.path.join(FR, name + ".json"), encoding="utf8"))
scale = float(a[a.index("--scale") + 1]) if "--scale" in a else 1.0
out = a[1] if len(a) > 1 and not a[1].startswith("--") else os.path.join(r"Y:\shots\chargen", name + ".jpg")
cell = (int(d["cell"][0] * scale), int(d["cell"][1] * scale))
im = io.sheet(d["files"], d["cols"], cell, labels=d["labels"] if any(d["labels"]) else None, title=d.get("title") or None,
              font_size=max(14, int(20 * max(scale, 0.75))))
im.save(out, quality=90)
print("sheet", out, im.size)
