"""make_manifest.py: game/assets/chars/face/face_manifest.json from the library as built (offline).
Schema: game/src/FaceManifest.cs (CHARGEN); extra keys of this file (version, underHelm, kind, triangles, notes) are
ignored by the reader and documented in FACE.md."""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import faceshape as fs
import facepaint_colours as fc
import presets

WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_work")
FACE = r"Y:\game\assets\chars\face"
RES = "res://assets/chars/face/"
CLASSES = ["emberblade", "astromancer", "hunter", "soulbinder", "wildsoul", "forgebody", "lampknight", "pactbinder"]
HAIR_ORDER = ["buzz", "crop", "swept", "undercut", "slick", "mohawk", "topknot", "bob", "shoulder", "long", "wavy", "ponytail", "braid", "bun", "halfup"]
# which sex lists a style (every style is built for both; the lists keep to what flatters)
HAIR_SEX = {"m": ["buzz", "crop", "swept", "undercut", "slick", "mohawk", "topknot", "shoulder", "long", "ponytail", "braid", "halfup"],
            "f": ["buzz", "crop", "swept", "undercut", "topknot", "bob", "shoulder", "long", "wavy", "ponytail", "braid", "bun", "halfup"]}
BEARD_ORDER = ["short", "full", "long", "goatee", "circle", "moustache", "chops"]
BROWS = [("soft", "柔弧眉"), ("thin", "細彎眉"), ("straight", "平直眉"), ("thick", "濃眉"), ("sword", "劍眉"), ("bushy", "粗獷眉"), ("slit", "斷眉"), ("faint", "淡眉")]
SEX_ZH = {"m": "男", "f": "女"}


def thumb(kind, aid):
    p = os.path.join(FACE, "thumb", "%s_%s.png" % (kind, aid))
    return RES + "thumb/%s_%s.png" % (kind, aid) if os.path.isfile(p) else None


def clean(d):
    return {k: v for k, v in d.items() if v is not None}


def main():
    import overlays as ovmod
    man = dict(version=1, notes="ART-CHAR 0.5; see FACE.md next to this file")
    man["morphs"] = [dict(key=k, group=g, label=zh, neg=neg, pos=pos, negLabel=zn, posLabel=zp, default=0.0, pretty=[-pr, pr])
                     for (k, neg, pos, g, zh, zn, zp, pr) in fs.PAIRS]
    hair = [dict(id="none", name="光頭", sex="mf")]
    for sex in ("m", "f"):
        for st in HAIR_ORDER:
            if st not in HAIR_SEX[sex]:
                continue
            p = os.path.join(WORK, "hair_%s_%s.json" % (sex, st))
            if not os.path.isfile(p) or not os.path.isfile(os.path.join(FACE, "hair_%s_%s.glb" % (sex, st))):
                continue
            j = json.load(open(p, encoding="utf8"))
            aid = "%s_%s" % (sex, st)
            hair.append(clean(dict(id=aid, name=j["zh"], sex=sex, file=RES + "hair_%s.glb" % aid, node="hair", thumb=thumb("hair", aid),
                                   underHelm=j["under_helm"], triangles=j["triangles"])))
    man["hair"] = hair
    beards = [dict(id="none", name="無鬍鬚", sex="mf")]
    for st in BEARD_ORDER:
        p = os.path.join(WORK, "beard_%s.json" % st)
        if not os.path.isfile(p) or not os.path.isfile(os.path.join(FACE, "beard_%s.glb" % st)):
            continue
        j = json.load(open(p, encoding="utf8"))
        beards.append(clean(dict(id=st, name=j["zh"], sex="m", file=RES + "beard_%s.glb" % st, node="beard", thumb=thumb("beard", st), triangles=j["triangles"])))
    man["beards"] = beards
    brows = []
    for sex in ("m", "f"):
        for st, zh in BROWS:
            aid = "%s_%s" % (sex, st)
            if os.path.isfile(os.path.join(FACE, "brow_%s.glb" % aid)):
                brows.append(clean(dict(id=aid, name=zh, sex=sex, file=RES + "brow_%s.glb" % aid, node="brows", thumb=thumb("brow", aid))))
    brows.append(dict(id="none", name="無眉", sex="mf"))
    man["brows"] = brows
    ovs = []
    for oid, zh, sexes, kind in ovmod.OVERLAYS:
        for sex in sexes:
            aid = "%s_%s" % (oid, sex)
            if os.path.isfile(os.path.join(FACE, "ov_%s.png" % aid)):
                ovs.append(clean(dict(id=aid, name=zh, sex=sex, tex=RES + "ov_%s.png" % aid, kind=kind, thumb=thumb("ov", aid))))
    man["overlays"] = ovs
    man["palettes"] = dict(hair=[dict(id=i, name=n, color=fc.hexc(c)) for i, n, c in fc.HAIR_COLOURS],
                           eye=[dict(id=i, name=n, color=fc.hexc(c)) for i, n, c in fc.EYE_COLOURS],
                           skin=[dict(id=i, name=n, color=fc.hexc(c)) for i, n, c in fc.SKIN_TONES])
    bodies = []
    for c in CLASSES:
        for sex in ("m", "f"):
            if os.path.isfile(r"Y:\game\assets\chars\hero_%s_%s_base.glb" % (c, sex)):
                bodies.append(dict(file="hero_%s_%s_base" % (c, sex), skinMean=fc.hexc(fc.R0), hairMean=fc.hexc(fc.HAIR_MEAN), tintMask=RES + "tint_mask_%s.png" % sex))
    man["bodies"] = bodies
    ps = []
    known_hair = {h["id"] for h in hair}
    known_ov = {o["id"] for o in ovs}
    known_brow = {b["id"] for b in brows}
    known_beard = {b["id"] for b in beards}
    for pid, zh, sex, f in presets.all_presets():
        f = dict(f)
        if f.get("hair") not in known_hair:
            print("  preset", pid, "hair", f.get("hair"), "not in the library: left to the body's own")
            f["hair"] = None
        if f.get("brows") not in known_brow:
            f["brows"] = None
        if f.get("beard") not in known_beard:
            f["beard"] = "none"
        ov = {k: v for k, v in (f.get("overlays") or {}).items() if k in known_ov}
        miss = [k for k in (f.get("overlays") or {}) if k not in known_ov]
        if miss:
            print("  preset", pid, "overlays not in the library:", miss)
        ps.append(clean(dict(id=pid, name=zh, sex=sex, morph={k: round(float(v), 3) for k, v in f["morph"].items()}, hair=f.get("hair"), beard=f.get("beard"),
                             brows=f.get("brows"), hairColor=f.get("hairColor"), eyeColor=f.get("eyeColor"), skin=f.get("skin"), overlays=ov,
                             thumb=thumb("preset", pid))))
    man["presets"] = ps
    out = os.path.join(FACE, "face_manifest.json")
    with open(out, "w", encoding="utf8") as fo:
        json.dump(man, fo, ensure_ascii=False, indent=1)
    print("manifest: %d sliders, %d hair, %d beards, %d brows, %d overlays, %d/%d/%d colours, %d bodies, %d presets -> %s" % (
        len(man["morphs"]), len(hair), len(beards), len(brows), len(ovs), len(fc.HAIR_COLOURS), len(fc.EYE_COLOURS), len(fc.SKIN_TONES), len(bodies), len(ps), out))


if __name__ == "__main__":
    main()
