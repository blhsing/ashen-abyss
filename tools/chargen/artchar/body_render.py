"""body_render.py <class> <m|f> <tag> [--views body,bodyback,bust,face,faceq,game] [--pose Clip:0.5] [--cell 560x700]
[--skin id] [--hairColor id] [--eyeColor id] [--hair id] [--beard id] [--brows id] [--w key=v,key=v] [--preset id]
Renders an exported base body the way the game shows it -> Y:\\shots\\chargen\\_wip\\br_<class>_<sex>_<tag>.jpg"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lookdev import *

a = args()


def opt(name, default=None):
    if name in a:
        i = a.index(name)
        return a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith("--") else True
    return default


cls, sex, tag = a[0], a[1], a[2]
face = {}
pid = opt("--preset")
if pid:
    import presets
    face = dict(presets.get(str(pid)))
for k in ("skin", "hairColor", "eyeColor", "hair", "beard", "brows"):
    v = opt("--" + k)
    if v:
        face[k] = str(v)
m = dict(face.get("morph") or {})
for kv in str(opt("--w", "")).split(","):
    if "=" in kv:
        k, v = kv.split("=")
        m[k] = float(v)
face["morph"] = m
reset_scene()
acts = None
pose = opt("--pose")
if pose:
    acts = load_actions()
hero = Hero(cls, sex, face)
if pose:
    clip, t = (str(pose).split(":") + ["0.5"])[:2]
    hero.pose(acts[clip], float(t))
cw, ch = (int(q) for q in str(opt("--cell", "560x700")).split("x"))
setup_render(cw, ch, samples=32)
face_stage()
_stage_floor = None
cam = make_camera()
V = hero_views(hero)
views = str(opt("--views", "body,bodyback,bust,face,faceq,game")).split(",")
paths = [shoot(cam, V[v], os.path.join(WIP, "br_%s_%s_%s_%s.png" % (cls, sex, tag, v))) for v in views]
tile(paths, os.path.join(WIP, "br_%s_%s_%s.jpg" % (cls, sex, tag)), len(views), (cw, ch))
