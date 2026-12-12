"""sexlib -- two sexes per class (character creation 0.5, tools/chargen/CONTRACT.md §1 / §3): names and files.

Plain python (no bpy), shared by the Blender scripts and make_manifest.py.

  body    game/assets/chars/hero_<class>_<sex>_base.glb     (sex = m | f)
          hero_<class>_base.glb stays as the body of the class's ORIGINAL sex (CUR_SEX) until the code switches
  armour  game/assets/gear/armor/arm_<class>_<sex>_<slot>_<tN>.glb    for the NEW sex of a class
          arm_<class>_<slot>_<tN>.glb                                 for the original sex (legacy name = alias of
                                                                      arm_<class>_<origsex>_<slot>_<tN>)
Test runs can redirect both folders with the environment variables ASHEN_BASE_DIR / ASHEN_ARMOR_DIR (scratch bodies and
pieces never go into game/assets).
"""
import os

CUR_SEX = {"emberblade": "m", "soulbinder": "m", "wildsoul": "m", "forgebody": "m", "pactbinder": "m",
           "astromancer": "f", "hunter": "f", "lampknight": "f"}
SEX_KIND = {"m": "male", "f": "female"}
KIND_SEX = {"male": "m", "female": "f"}
GAME_CHARS = r"Y:\game\assets\chars"
GAME_ARMOR = r"Y:\game\assets\gear\armor"


def base_dir():
    return os.environ.get("ASHEN_BASE_DIR") or GAME_CHARS


def armor_dir():
    return os.environ.get("ASHEN_ARMOR_DIR") or GAME_ARMOR


def other(sex):
    return "f" if sex == "m" else "m"


def base_name(cls, sex=None):
    """file stem of the body: the sexed file when it exists (or when the sex is not the class's original one),
    else the legacy hero_<class>_base"""
    if sex:
        n = "hero_%s_%s_base" % (cls, sex)
        if sex != CUR_SEX[cls] or os.path.isfile(os.path.join(base_dir(), n + ".glb")):
            return n
    return "hero_%s_base" % cls


def base_path(cls, sex=None):
    n = base_name(cls, sex)
    for d in (base_dir(), GAME_CHARS):
        p = os.path.join(d, n + ".glb")
        if os.path.isfile(p):
            return p
    return os.path.join(base_dir(), n + ".glb")


def piece_id(cls, slot, look, sex=None):
    """id / file stem of a piece. The original sex keeps the legacy id (no sex in the name)."""
    if sex and sex != CUR_SEX[cls]:
        return "arm_%s_%s_%s_%s" % (cls, sex, slot, look)
    return "arm_%s_%s_%s" % (cls, slot, look)


def sexed_id(cls, slot, look, sex):
    """the id with the sex spelled out (the alias of the legacy id for the original sex)"""
    return "arm_%s_%s_%s_%s" % (cls, sex, slot, look)


def piece_path(cls, slot, look, sex=None):
    """existing file of a piece for that sex: the test folder first, then the game folder; None when missing"""
    names = [piece_id(cls, slot, look, sex)]
    if sex:
        names.insert(0, sexed_id(cls, slot, look, sex))
    for d in (armor_dir(), GAME_ARMOR):
        for n in names:
            p = os.path.join(d, n + ".glb")
            if os.path.isfile(p):
                return p
    return None


def take_sex(argv):
    """pop '--sex m|f' from an argument list -> (sex or None, remaining args)"""
    a = list(argv)
    sex = None
    if "--sex" in a:
        i = a.index("--sex")
        sex = a[i + 1]
        assert sex in ("m", "f"), sex
        del a[i:i + 2]
    return sex, a
