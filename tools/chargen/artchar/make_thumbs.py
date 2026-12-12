"""make_thumbs.py: the thumbnails of the face designer from the frames of the `thumbs` sheet (face_sheet.py)
-> game/assets/chars/face/thumb/<kind>_<id>.png (128 x 128)   (offline, Pillow)"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgio as io
from PIL import Image

FR = r"Y:\shots\chargen\_frames"
OUT = r"Y:\game\assets\chars\face\thumb"
os.makedirs(OUT, exist_ok=True)
d = json.load(open(os.path.join(FR, "thumbs.json"), encoding="utf8"))
n = 0
for f, lab in zip(d["files"], d["labels"]):
    if not lab or not os.path.isfile(f):
        continue
    im = Image.open(f).convert("RGB").resize((128, 128), Image.LANCZOS)
    im.save(os.path.join(OUT, lab + ".png"), optimize=True)
    n += 1
print("thumbnails:", n, "->", OUT)
