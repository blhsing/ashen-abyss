"""make_specs.py: the contact-sheet and thumbnail specs for face_sheet.py -> _work/specs/<name>.json (offline)"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import faceshape as fs
import facepaint_colours as fc
import presets
import make_manifest as mm          # noqa (lists only; its main() writes the manifest again, harmless)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_work", "specs")
os.makedirs(OUT, exist_ok=True)
CLASSES = mm.CLASSES
ZH = presets.CLASS_ZH


def save(name, cell, cols, items, title="", samples=24):
    with open(os.path.join(OUT, name + ".json"), "w", encoding="utf8") as f:
        json.dump(dict(name=name, cell=list(cell), cols=cols, title=title, samples=samples, items=items), f, ensure_ascii=False, indent=1)
    print(name, len(items), "cells")


# Only one exported body and two renders. Avoid reading the full hair/beard
# metadata during the first review. Keep lighting and framing identical.
if sys.argv[1:] == ["r9_pair"]:
    view = [[0.0, -0.03, 1.605], 18, 4, 1.08, 85]
    items = [dict(cls="astromancer", sex="f", view=view, label=sid,
                  face=dict(preset="default_astromancer_f", skin=sid))
             for sid in ("sk_porcelain", "sk_ebony")]
    save("r9_pair", (900, 900), 2, items, samples=16)
    sys.exit(0)

# ---- 1. the default face of every class and sex: close-up, portrait, full body
items = []
for c in CLASSES:
    for sex in ("m", "f"):
        pid = "default_%s_%s" % (c, sex)
        for v, lab in (("face", "%s %s" % (ZH[c], "男" if sex == "m" else "女")), ("portrait", ""), ("body", "")):
            items.append(dict(cls=c, sex=sex, face=dict(preset=pid), view=v, label=lab))
save("defaults", (380, 470), 6, items, "預設容貌：每個職業的男、女（特寫／胸像／全身）", samples=32)
# the same heroes at the distance and angle of play
items = []
for c in CLASSES:
    for sex in ("m", "f"):
        items.append(dict(cls=c, sex=sex, face=dict(preset="default_%s_%s" % (c, sex)), view="game2", pose=["Idle_Loop", 0.5], label="%s %s" % (ZH[c], "男" if sex == "m" else "女")))
save("defaults_game", (300, 370), 8, items, "預設容貌：遊戲視角距離")

# ---- 2. extra presets
items = []
for pid, (zh, sex, f) in presets.EXTRA.items():
    cls = "lampknight" if sex == "f" else "pactbinder"
    for v, lab in (("face", "%s %s" % (pid, zh)), ("faceq", "")):
        items.append(dict(cls=cls, sex=sex, face=dict(preset=pid), view=v, label=lab))
save("presets_extra", (340, 420), 8, items, "額外預設容貌")

# ---- 3. the extremes of every slider
FRONT = {"face_long", "face_width", "jaw_width", "eye_spacing", "mouth_width", "chin_width", "cheek_width", "ear_tilt", "ear_size", "neck_width", "eye_size",
         "eye_tilt", "eye_height", "mouth_corner", "brow_angle", "brow_height", "brow_thick", "nostril", "nose_width", "lip_upper", "lip_lower", "mouth_height", "chin_len",
         "chin_point", "eye_lid", "cheek_height"}
SIDE = {"ear_point"}
for sex in ("m", "f"):
    base = dict(hair="%s_%s" % (sex, "buzz" if sex == "m" else "ponytail"), hairColor="hc_umber", eyeColor="ec_hazel", skin="sk_apricot" if sex == "f" else "sk_honey",
                brows="%s_%s" % (sex, "straight" if sex == "m" else "soft"), beard="none")
    half = (len(fs.PAIRS) + 1) // 2
    for part, pairs in (("a", fs.PAIRS[:half]), ("b", fs.PAIRS[half:])):
        items = []
        for (k, neg, pos, g, zh, zn, zp, pr) in pairs:
            v = "face" if k in FRONT else ("faceside" if k in SIDE else "faceq")
            for val, lab in ((-1.0, "%s -1 %s" % (zh, zn)), (1.0, "%s +1 %s" % (zh, zp))):
                f = dict(base)
                f["morph"] = {k: val}
                items.append(dict(cls="emberblade", sex=sex, face=f, view=v, label=lab))
        save("sliders_%s_%s" % (sex, part), (300, 370), 8, items, "滑桿兩端（%s，%s）：每格只推一個滑桿到 -1 或 +1" % ("男" if sex == "m" else "女", part.upper()))

# ---- 4. hair, beards, brows
for sex in ("m", "f"):
    items = []
    cols = [c[0] for c in fc.HAIR_COLOURS]
    for i, st in enumerate(mm.HAIR_SEX[sex]):
        f = dict(hair="%s_%s" % (sex, st), hairColor=cols[i % len(cols)], eyeColor="ec_hazel", skin="sk_honey", beard="none")
        zh = json.load(open(os.path.join(mm.WORK, "hair_%s_%s.json" % (sex, st)), encoding="utf8"))["zh"]
        for v, lab in (("faceq", "%s_%s %s" % (sex, st, zh)), ("backq", "")):
            items.append(dict(cls="emberblade", sex=sex, face=f, view=v, label=lab))
    save("hair_%s" % sex, (320, 400), 8, items, "髮型（%s）：每款正側與背側；顏色輪流取自髮色表" % ("男" if sex == "m" else "女"))
items = []
for st in mm.BEARD_ORDER:
    f = dict(hair="m_crop", beard=st, hairColor="hc_umber", eyeColor="ec_umber", skin="sk_wheat")
    zh = json.load(open(os.path.join(mm.WORK, "beard_%s.json" % st), encoding="utf8"))["zh"]
    for v, lab in (("face", "%s %s" % (st, zh)), ("faceq", ""), ("faceside", "")):
        items.append(dict(cls="emberblade", sex="m", face=f, view=v, label=lab))
save("beards", (320, 400), 6, items, "鬍鬚（男）")
items = []
BROW_VIEW = [[0.0, -0.03, 1.684], 0, 2, 0.46, 85]
for sex in ("m", "f"):
    for st, zh in mm.BROWS:
        f = dict(hair="%s_%s" % (sex, "crop" if sex == "m" else "ponytail"), brows="%s_%s" % (sex, st), hairColor="hc_soot", eyeColor="ec_storm", skin="sk_apricot", beard="none")
        items.append(dict(cls="emberblade", sex=sex, face=f, view=BROW_VIEW, label="%s_%s %s" % (sex, st, zh)))
save("brows", (420, 300), 4, items, "眉型（上兩列男，下兩列女）")

# ---- 5. skin tones, eye colours, hair colours, overlays
items = []
for sex in ("m", "f"):
    for sid, zh, c in fc.SKIN_TONES:
        f = dict(hair="%s_%s" % (sex, "crop" if sex == "m" else "bun"), hairColor="hc_soot", eyeColor="ec_umber", skin=sid, beard="none")
        items.append(dict(cls="hunter", sex=sex, face=f, view="portrait", label="%s %s" % (sid, zh)))
save("skin_tones", (300, 370), 6, items, "膚色（影獵手的身體；上兩列男，下兩列女）")
items = []
EYE_VIEW = [[0.0, -0.03, 1.668], 0, 2, 0.34, 85]
for sex in ("m", "f"):
    for eid, zh, c in fc.EYE_COLOURS:
        f = dict(hair="m_crop" if sex == "m" else "f_ponytail", hairColor="hc_soot", eyeColor=eid,
                 skin="sk_apricot", beard="none")
        items.append(dict(cls="lampknight", sex=sex, face=f, view=EYE_VIEW, label="%s %s %s" % (sex, eid, zh)))
save("eye_colours", (420, 240), 4, items, "眼睛顏色（上三列男，下三列女）")
import overlays as ovmod
for sex in ("m", "f"):
    items = []
    for oid, zh, sexes, kind in ovmod.OVERLAYS:
        if sex not in sexes:
            continue
        f = dict(hair="%s_%s" % (sex, "crop" if sex == "m" else "ponytail"), hairColor="hc_soot", eyeColor="ec_hazel", skin="sk_apricot", beard="none",
                 overlays={"%s_%s" % (oid, sex): 1.0})
        items.append(dict(cls="emberblade", sex=sex, face=f, view="face", label="%s_%s %s" % (oid, sex, zh)))
    save("overlays_%s" % sex, (300, 370), 8, items, "膚面圖層（%s）：每格一層，強度 1.0" % ("男" if sex == "m" else "女"))

# ---- 6. posed frames: neck and head under animation, with long hair and a beard
items = []
POSES = [("Idle_Loop", 0.5), ("Sword_Regular_A", 0.55), ("Jog_Fwd_Loop", 0.3), ("Roll", 0.45), ("Spell_Simple_Shoot", 0.45), ("Sword_Block", 0.5)]
for cls, sex in (("wildsoul", "m"), ("astromancer", "f"), ("forgebody", "f")):
    for clip, t in POSES:
        for v in ("portrait", "backq"):
            items.append(dict(cls=cls, sex=sex, face=dict(preset="default_%s_%s" % (cls, sex)), view=v, pose=[clip, t], label=("%s %s %.2f" % (ZH[cls], clip, t)) if v == "portrait" else ""))
save("poses", (300, 370), 12, items, "動作中的頸部與頭部（荒靈行者男、星術師女、鍛身者女）")

# ---- 7. thumbnails (256 px, cut to 128 by make_thumbs.py)
TH = [[0.0, -0.03, 1.672], 22, 6, 0.86, 85]
TB = [[0.0, -0.03, 1.672], 158, 8, 0.86, 85]
items = []
for sex in ("m", "f"):
    for st in mm.HAIR_SEX[sex]:
        f = dict(hair="%s_%s" % (sex, st), hairColor="hc_umber", eyeColor="ec_hazel", skin="sk_honey", beard="none")
        items.append(dict(cls="emberblade", sex=sex, face=f, view=TH, label="hair_%s_%s" % (sex, st)))
for st in mm.BEARD_ORDER:
    f = dict(hair="m_crop", beard=st, hairColor="hc_umber", eyeColor="ec_umber", skin="sk_honey")
    items.append(dict(cls="emberblade", sex="m", face=f, view=[[0.0, -0.03, 1.630], 20, 0, 0.62, 85], label="beard_%s" % st))
for sex in ("m", "f"):
    for st, zh in mm.BROWS:
        f = dict(hair="none", brows="%s_%s" % (sex, st), hairColor="hc_soot", eyeColor="ec_storm", skin="sk_apricot", beard="none")
        items.append(dict(cls="emberblade", sex=sex, face=f, view=[[0.034, -0.03, 1.682], 6, 2, 0.30, 85], label="brow_%s_%s" % (sex, st)))
for sex in ("m", "f"):
    for oid, zh, sexes, kind in ovmod.OVERLAYS:
        if sex in sexes:
            f = dict(hair="none", hairColor="hc_soot", eyeColor="ec_hazel", skin="sk_apricot", beard="none", overlays={"%s_%s" % (oid, sex): 1.0})
            items.append(dict(cls="emberblade", sex=sex, face=f, view=[[0.0, -0.03, 1.655], 0, 2, 0.62, 85], label="ov_%s_%s" % (oid, sex)))
for pid, zh, sex, f in presets.all_presets():
    cls = pid.split("_")[1] if pid.startswith("default_") else ("lampknight" if sex == "f" else "pactbinder")
    items.append(dict(cls=cls, sex=sex, face=dict(preset=pid), view=[[0.0, -0.03, 1.668], 14, 4, 0.80, 85], label="preset_%s" % pid))
save("thumbs", (256, 256), 12, items, "", samples=16)
