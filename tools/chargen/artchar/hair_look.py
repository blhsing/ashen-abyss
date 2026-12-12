"""hair_look.py <m|f> <tag> <hair ids (without sex prefix) ...> [--views faceq,faceside,backq] [--col hc_id] [--class emberblade]
[--beard id]: the hair styles on the base body of a class -> Y:\\shots\\chargen\\_wip\\hair_<sex>_<tag>.jpg (one row per style)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lookdev import *

a = args()


def opt(name, default=None):
    if name in a:
        i = a.index(name)
        return a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith("--") else True
    return default


sex, tag = a[0], a[1]
ids = []
for x in a[2:]:
    if x.startswith("--"):
        break
    ids.append(x)
views = str(opt("--views", "portrait,faceq,faceside,backq")).split(",")
cls = str(opt("--class", "emberblade"))
cols = str(opt("--col", "hc_umber")).split(",")
reset_scene()
setup_render(420, 520, samples=24)
face_stage()
cam = make_camera()
paths = []
for k, hid in enumerate(ids):
    face = dict(hair="%s_%s" % (sex, hid), hairColor=cols[k % len(cols)], skin="sk_honey" if sex == "f" else "sk_wheat", eyeColor="ec_hazel")
    b = opt("--beard")
    if b:
        face["beard"] = str(b)
    hero = Hero(cls, sex, face)
    V = hero_views(hero)
    for v in views:
        paths.append(shoot(cam, V[v], os.path.join(WIP, "hair_%s_%s_%s_%s.png" % (sex, tag, hid, v))))
    hero.remove()
tile(paths, os.path.join(WIP, "hair_%s_%s.jpg" % (sex, tag)), len(views), (420, 520))
