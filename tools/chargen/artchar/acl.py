"""acl -- ART-CHAR shared code (character creation 0.5): paths, logging, hero/body capture for either sex.

Uses the hero pipeline (Y:\tools\blender\heroes) and the armour pipeline (Y:\tools\blender\gear\armor) as
libraries; neither is modified. Log and texture work folders are redirected into this folder.
"""
import sys, os, json, math, time
AHERE = os.path.dirname(os.path.abspath(__file__))
ARMOR = r"Y:\tools\blender\gear\armor"
for _p in (ARMOR, AHERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from gearlib import *            # charlib, mk, mats, fin, rigio helpers, region split
import gearlib
import gearfin
from gearfin import *
rigio._LOG = os.path.join(AHERE, "_build.log")

AWORK = os.path.join(AHERE, "_work")
ATEX = os.path.join(AWORK, "tex")
FACE = r"Y:\game\assets\chars\face"
SHOTS = r"Y:\shots\chargen"
WIP = os.path.join(SHOTS, "_wip")
for _d in (AWORK, ATEX, FACE, SHOTS, WIP):
    os.makedirs(_d, exist_ok=True)
fin.TEX = ATEX

SEX_KIND = {"m": "male", "f": "female"}
KIND_SEX = {"male": "m", "female": "f"}
CUR_SEX = {"emberblade": "m", "soulbinder": "m", "wildsoul": "m", "forgebody": "m", "pactbinder": "m",
           "astromancer": "f", "hunter": "f", "lampknight": "f"}


# ---------------------------------------------------------------------------------------------- preview renders
def clay_material(name="clay", color=(0.55, 0.42, 0.36), rough=0.55):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = tuple(color) + (1.0,)
        b.inputs["Roughness"].default_value = rough
    return m


def tile(paths, out, cols, cell, quality=90):
    """montage of rendered frames (row 0 at the top); cell = (w, h)"""
    rows = (len(paths) + cols - 1) // cols
    can = np.zeros((rows * cell[1], cols * cell[0], 3), dtype=np.float32)
    for i, p in enumerate(paths):
        if p is None or not os.path.isfile(p):
            continue
        a = mats.read_img(p, (cell[0], cell[1]))[..., :3]
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * cell[1]
        can[y0:y0 + cell[1], c * cell[0]:(c + 1) * cell[0]] = a
    mats.save_rgb(can, out, quality)
    log("sheet", out)
    return out


def face_stage(key=3.2, rim=2.4, fill=0.9, hdri_strength=0.45):
    """game-like portrait lighting: warm key from the upper left, cool rim, soft fill, dark backdrop"""
    sc = bpy.context.scene
    sc.world = stage_world("dusk", hdri_strength)
    made = [stage_sun("key", rake_dir(0.0, 38.0, 30.0), (1.0, 0.90, 0.80), key, 8.0),
            stage_sun("rim", (0.55, -0.60, -0.45), (0.60, 0.74, 1.0), rim, 4.0),
            stage_sun("fill", (-0.65, 0.70, -0.20), (0.75, 0.82, 1.0), fill, 30.0)]
    return made


# camera presets for a head at rest pose: (target, yaw, pitch, dist, lens)
HEAD_T = (0.0, -0.03, 1.665)
VIEWS = {
    "front": (HEAD_T, 0, 2, 0.80, 85), "q": (HEAD_T, 32, 4, 0.80, 85), "q2": (HEAD_T, -32, 4, 0.80, 85),
    "side": (HEAD_T, 90, 0, 0.85, 85), "low": (HEAD_T, 20, -18, 0.82, 85), "high": (HEAD_T, 20, 35, 0.85, 85),
    "back": (HEAD_T, 180, 4, 0.9, 85), "bust": ((0, 0, 1.60), 18, 4, 1.9, 85), "top": (HEAD_T, 0, 80, 1.3, 85),
    "body": ((0, 0, 0.93), 22, 8, 4.5, 62), "bodyback": ((0, 0, 0.93), 202, 8, 4.5, 62),
    "game": ((0, 0, 0.85), 35, 52, 20.0, 165.0),
}


def shoot(cam, name, path):
    t, yaw, pitch, dist, lens = VIEWS[name] if isinstance(name, str) else name
    aim_camera(cam, t, yaw, pitch, dist, lens=lens)
    k = bpy.data.objects.get("key")
    if k is not None:
        k.rotation_mode = 'QUATERNION'
        k.rotation_quaternion = rake_dir(yaw, 38.0, 30.0).normalized().to_track_quat('-Z', 'Y')
    render_to(path)
    return path
