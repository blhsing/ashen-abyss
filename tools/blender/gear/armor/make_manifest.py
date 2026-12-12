"""make_manifest.py -- collect the per-piece fragments (_work/pieces/*.json) and the body files into
game/assets/gear/gear_manifest_armor.json (read by the game) and write game/assets/gear/armor/REGIONS.md.

Plain python (no bpy):  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" -I make_manifest.py

Two sexes per class (character creation 0.5, tools/chargen/CONTRACT.md §3):
  * every entry has "sex": "m" | "f" = the body the piece was made for;
  * pieces of the class's ORIGINAL sex keep the 0.4 id and file (arm_<class>_<slot>_<tN>); the manifest also lists them
    under the sexed id arm_<class>_<origsex>_<slot>_<tN> ("alias_of" = the 0.4 id, same "file"), so a lookup by sex
    finds them without a second copy of the file;
  * pieces of the NEW sex have id and file arm_<class>_<sex>_<slot>_<tN>.
"""
import json, os, glob, time, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexlib import CUR_SEX, other

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "_work")
GEAR = r"Y:\game\assets\gear"
CHARS = r"Y:\game\assets\chars"
CLASSES = ["emberblade", "astromancer", "hunter", "soulbinder", "wildsoul", "forgebody", "lampknight", "pactbinder"]
SLOTS = ["helm", "chest", "gloves", "pants", "boots"]
LOOKS = ["t1", "t2", "t3", "t4"]
SKIN_REGIONS = ["head", "neck", "torso", "upper_arms", "forearms", "hands", "hips", "thighs", "shins", "feet"]
OTHER = ["hair", "beard", "brows", "wrap_loin", "wrap_chest"]
REGION_MESH = {r: "body_" + r for r in SKIN_REGIONS}
REGION_MESH.update({r: r for r in OTHER})
SLOT_OWNS = {"helm": ["hair", "beard", "brows", "head"], "chest": ["torso", "upper_arms", "neck", "wrap_chest"],
             "gloves": ["hands", "forearms"], "pants": ["hips", "thighs", "shins", "wrap_loin"], "boots": ["feet", "shins"]}
KEEP = ("id", "kind", "class", "class_key", "sex", "slot", "look", "file", "hides", "meshes", "triangles", "materials", "shared_textures", "bbox")


def glb_json(path):
    with open(path, "rb") as f:
        data = f.read(20)
        clen = struct.unpack_from("<I", data, 12)[0]
        return json.loads(f.read(clen).decode("utf8"))


def glb_hides(path):
    for sc in glb_json(path).get("scenes", []):
        v = (sc.get("extras") or {}).get("hide_body_regions")
        if v is not None:
            return [s for s in str(v).split(",") if s]
    return None


# ---------------------------------------------------------------------------------------------- pieces
entries = []
for p in sorted(glob.glob(os.path.join(WORK, "pieces", "arm_*.json"))):
    with open(p, encoding="utf8") as f:
        e = json.load(f)
    path = os.path.join(GEAR, "armor", e["id"] + ".glb")
    if not os.path.isfile(path):
        continue
    e.setdefault("sex", CUR_SEX[e["class_key"]])
    h = glb_hides(path)                       # the file is the truth (fix passes patch it in place)
    if h is not None:
        e["hides"] = h
    entries.append({k: e[k] for k in KEEP if k in e})
order = {}
for c in CLASSES:
    for sx in (CUR_SEX[c], other(CUR_SEX[c])):
        for s in SLOTS:
            for l in LOOKS:
                order[(c, sx, s, l)] = len(order)
entries.sort(key=lambda e: order.get((e["class_key"], e["sex"], e["slot"], e["look"]), 9999))
aliases = []
for e in entries:
    if e["sex"] == CUR_SEX[e["class_key"]] and e["id"] == "arm_%s_%s_%s" % (e["class_key"], e["slot"], e["look"]):
        a = dict(e)
        a["id"] = "arm_%s_%s_%s_%s" % (e["class_key"], e["sex"], e["slot"], e["look"])
        a["alias_of"] = e["id"]
        aliases.append(a)

# ---------------------------------------------------------------------------------------------- bodies
bodies = []
for c in CLASSES:
    for stem, sx in (("hero_%s_base" % c, CUR_SEX[c]), ("hero_%s_m_base" % c, "m"), ("hero_%s_f_base" % c, "f")):
        path = os.path.join(CHARS, stem + ".glb")
        if not os.path.isfile(path):
            continue
        js = glb_json(path)
        names = [n.get("name", "") for n in js.get("nodes", []) if "mesh" in n]
        regions = {}
        for tok, node in REGION_MESH.items():
            hit = [n for n in names if n.split(".")[0] == node]
            if hit:
                regions[tok] = hit[0]
        tris = 0
        for m in js.get("meshes", []):
            for pr in m["primitives"]:
                if "indices" in pr:
                    tris += js["accessors"][pr["indices"]]["count"] // 3
        morphs = sorted({t for m in js.get("meshes", []) for t in (m.get("extras") or {}).get("targetNames", [])})
        b = dict(id=stem, kind="body", class_key=c, sex=sx, file="res://assets/chars/%s.glb" % stem, triangles=tris, regions=regions,
                 legacy=(stem == "hero_%s_base" % c))
        if morphs:
            b["morphs"] = len(morphs)
        old = os.path.join(WORK, "base_%s.json" % c)
        if b["legacy"] and os.path.isfile(old):
            with open(old, encoding="utf8") as f:
                b["textures"] = json.load(f).get("textures")
        bodies.append(b)

doc = dict(version=2, generated=time.strftime("%Y-%m-%d %H:%M"), author="ART-A / ART-ARMOR",
           note="hides = body region tokens (see armor/REGIONS.md); token T hides the base-body mesh body_T, or T for hair / beard / brows / "
                "wrap_loin / wrap_chest (hair, beard and brows: whichever such mesh the hero wears, face-designer assets included). "
                "sex = the body a piece fits (m | f). Entries with alias_of are the same file under the sexed id.",
           original_sex=CUR_SEX, regions=REGION_MESH, slot_owns=SLOT_OWNS, bodies=bodies, entries=entries + aliases)
os.makedirs(GEAR, exist_ok=True)
with open(os.path.join(GEAR, "gear_manifest_armor.json"), "w", encoding="utf8") as f:
    json.dump(doc, f, indent=1)

# ---------------------------------------------------------------------------------------------- REGIONS.md
have = {(e["class_key"], e["sex"], e["slot"], e["look"]) for e in entries}
body_have = {(b["class_key"], b["sex"], b["legacy"]) for b in bodies}
lines = []
for c in CLASSES:
    for sx in (CUR_SEX[c], other(CUR_SEX[c])):
        row = []
        for l in LOOKS:
            row.append("%s %d/5" % (l, sum((c, sx, s, l) in have for s in SLOTS)))
        bd = []
        if (c, sx, False) in body_have:
            bd.append("`hero_%s_%s_base`" % (c, sx))
        if sx == CUR_SEX[c] and (c, sx, True) in body_have:
            bd.append("`hero_%s_base`" % c)
        lines.append("| %s | %s%s | %s | %s |" % (c, sx, " (original)" if sx == CUR_SEX[c] else "", ", ".join(bd) or "-", " | ".join(row)))


def hides_table():
    out = []
    for e in entries:
        out.append("| `%s` | %s | %s | %d |" % (e["id"], e["sex"], ", ".join(e["hides"]) or "-", e["triangles"]))
    return "\n".join(out)


md = """# Body regions and what each armour piece hides (ART-A, ART-ARMOR)

Generated by `tools/blender/gear/armor/make_manifest.py` -- do not edit by hand. Machine-readable twin:
`game/assets/gear/gear_manifest_armor.json` (`entries[].hides`, `entries[].sex`, `bodies[].regions`, `regions`, `slot_owns`).

## 0. Two sexes per class (character creation 0.5)

* Bodies: `game/assets/chars/hero_<class>_<sex>_base.glb` (sex `m` / `f`); `hero_<class>_base.glb` is the 0.4 body of the
  class's original sex (m: emberblade, soulbinder, wildsoul, forgebody, pactbinder; f: astromancer, hunter, lampknight).
* Armour is made per body. A piece is NEVER shown on the body of the other sex.
  * original sex: id and file `arm_<class>_<slot>_<tN>` as in 0.4; the manifest lists the same file again under the id
    `arm_<class>_<origsex>_<slot>_<tN>` (`alias_of`), so `arm_<class>_<sex>_<slot>_<tN>` resolves for both sexes;
  * new sex: id and file `arm_<class>_<sex>_<slot>_<tN>`.
  * every entry has `sex`; the file has it too (scene extras `sex`).
* Carried skin (`..._skin` nodes, material name `skin_...`) is cut from the body of that sex and uses that body's skin
  material and UVs: whatever is done to the body's skin at run time (skin tone, overlays) must be done to these nodes too.
* `hides` tokens `hair`, `beard`, `brows` mean whichever hair / beard / brow mesh the hero wears (the face designer's
  assets included). A helm hides `hair` at a third of scalp coverage or by explicit override for bands, circlets,
  the diadem and the horned brow mask. This hides the entire hairstyle. It hides `beard` when it covers the jaw,
  `brows` when it covers the brow line -- measured on the skin, not on a particular hair mesh.
* Pipeline: `build_set.py <class> <look> --sex m|f` (t1-t3 scripted looks, built on the published body),
  `refit_t4.py <class> <sex>` (t4 signature looks carried over to the published body), `fix_drapes.py` (hanging cloth
  follows the legs), `render_gear.py` / `poke_test.py` with `--sex`. See `tools/chargen/PROGRESS_ARTARMOR.md`.

## 1. The base body `game/assets/chars/hero_<class>[_<sex>]_base.glb`

Same skeleton (65 UAL bones, same names, same rest pose) as `hero_<class>.glb`; no weapon, no animation.
One skinned mesh node per region; a piece's `hides` lists region TOKENS:

| token | mesh node | what it is | border (rest pose, metres; Blender Z up = Godot Y up) |
|---|---|---|---|
| `head` | `body_head` | face, ears, scalp skin, eyeballs | above the jaw line (skin weighted to the Head bone) |
| `neck` | `body_neck` | neck | between head and the collar line (height about 1.50) |
| `torso` | `body_torso` | chest, belly, back, shoulders up to the armhole | height 1.005 (waist) .. collar; |x| < 0.205 at the shoulders |
| `upper_arms` | `body_upper_arms` | shoulder cap to elbow | |x| 0.205 .. 0.466 |
| `forearms` | `body_forearms` | elbow to wrist | |x| 0.466 .. wrist |
| `hands` | `body_hands` | hands | skin weighted to hand / finger bones |
| `hips` | `body_hips` | pelvis, buttocks, groin | height 0.80 .. 1.005 |
| `thighs` | `body_thighs` | thigh and knee | height 0.44 .. 0.80 |
| `shins` | `body_shins` | below the kneecap to above the ankle | height 0.125 .. 0.44 |
| `feet` | `body_feet` | feet with ankles (bare) | below 0.125 |
| `hair` | `hair` | scalp hair (plus a bound topknot where the class has one). Absent on a bald class | |
| `beard` | `beard` | facial hair (only where the class has one) | |
| `brows` | `brows` | eyebrows | |
| `wrap_loin` | `wrap_loin` | the linen loincloth (band, cloth between the legs, flaps, cord) | |
| `wrap_chest` | `wrap_chest` | the linen chest wrap (female bodies only) | |

Matching rule that works for every token: strip a leading `body_` from both the token and the node name and compare
(`GearVisual.HideRegion` already does this with a prefix test; no token is a prefix of another node's name).

Materials of the 0.4 bodies: `skin_hero_<class>_base` (all `body_*` meshes: ONE 2048 atlas), `hair_hero_<class>_base` (hair,
beard, brows), `cloth_hero_<class>_base` (wraps; the forgebody topknot is a second surface of `hair`). The regions were cut
out of one baked mesh: normals, UVs and tangents are identical on both sides of every border, so there is no shading seam
between neighbouring regions (do not let an importer regenerate normals or tangents; LOD generation per region mesh can
open hairline cracks at the borders at coarse LODs -- heroes should stay on LOD 0).

## 2. Armour pieces `game/assets/gear/armor/arm_<class>[_<sex>]_<slot>_<t1..t4>.glb`

* Skinned to the same 65-bone skeleton (the file contains the full armature, rest pose identical to the hero's).
* Mesh nodes: `arm_<class>[_<sex>]_<slot>_<look>` (one mesh; t4 has one surface per material of today's hero, t1-t3 a
  single surface with one atlas), optionally `..._emis` (emissive, material name starts with `emis`) and `..._skin`.
* **Carried skin (`..._skin`)**: when a piece takes over a region but leaves part of it visible (an open collar, short
  sleeves, a bare midriff, torn cloth), the visible remainder of that region's skin -- cut from the base body, same
  vertices, normals, UVs, material and texture files -- travels inside the piece. So `hides` is always safe to apply
  as a whole-mesh switch: nothing visible is lost and no skin is left under the armour to poke through.
* `hides` is also stored in the file: scene extras and node extras `hide_body_regions` ("torso,upper_arms").
* Regions a piece does NOT hide stay visible under / next to it; what lies over them is either an offset shell with
  the skin's own weights or stands clear of the skin.

### Which slot may hide what (ownership)

| slot | may hide | notes |
|---|---|---|
| helm | `hair`, `beard`, `brows`, `head` | `hair` whenever the piece covers the scalp (hoods, caps, helms); `head` only for fully closed helms |
| chest | `torso`, `upper_arms`, `neck`, `wrap_chest` | sleeves that reach past the elbow lie over `forearms` without hiding them |
| gloves | `hands`, `forearms` | |
| pants | `hips`, `thighs`, `shins`, `wrap_loin` | every pants piece hides `wrap_loin` + `hips` (exception: thigh-high hose such as the lampknight t4, see table) |
| boots | `feet`, `shins` | `shins` is shared: both pieces may hide it, both may carry its remainder (identical skin, no artefact) |

### Layering, so that looks can be mixed

Offsets from the skin in the zones where two slots overlap:

| zone | under | over |
|---|---|---|
| waist (height 0.98-1.06) | pants: fitted, at most 11 mm, top edge at or below 1.03 | chest hem: 15 mm or more; belts, sashes and everything hung from them belong to the chest piece |
| wrist | tight sleeves (chest): at most 7 mm | glove cuffs / bracers: 9-18 mm; wide sleeves (chest): 25 mm or more, outside everything |
| shin | pants legs: at most 11 mm | boot shafts: 13-18 mm (boots are worn over the pants) |
| neck | chest collar / gorget | helm, coif and hood skirts are the outermost layer |

Skirts, coat tails and hanging panels stand at least 17 mm off the real skin everywhere (not only at the measuring
rings), panels hang at least 10 mm outside the skirt under them, and all cloth that hangs round the legs shares one
weight field (`drapefix.py`). Long scripted skirts open into centre vents below the hip. Baked t4 cloth bends
with the same leg field across its existing topology.

t4 pieces are today's hero cut apart, so their offsets are whatever the hero had; on the body of the other sex they are
the same pieces carried over (`refit_t4.py`), keeping their clearance from the skin.

### Textures (VRAM)

* t4 pieces carry NO textures of their own: they reference today's hero atlases
  `res://assets/chars/hero_<class>_{cloth,leather,metal,bone}_{c,n,orm}.jpg` and `..._emis_g.png` by relative URI
  (`../../chars/...`). A full t4 set therefore costs exactly what the baked hero costs, and the baked hero and the
  pieces of BOTH sexes share the same GPU textures.
* Carried skin references the skin atlas of its body (`hero_<class>[_<sex>]_base_skin_{c,n,orm}.jpg`, or whatever
  files that body's .glb itself refers to) the same way.
* t1-t3 pieces embed ONE atlas each (`gear_c / gear_n / gear_orm`, extracted by the importer next to the file):
  wearing a mixed set loads the textures of the worn pieces only.
* Import order: the hero / base `.glb` files must have been imported once (their textures extracted) before the
  armour files; `tools/import.ps1` run twice after a clean checkout does it.

## 3. Status

| class | sex | body | t1 | t2 | t3 | t4 |
|---|---|---|---|---|---|---|
%s

## 4. Hides per piece

| piece | sex | hides | triangles |
|---|---|---|---|
%s
""" % ("\n".join(lines), hides_table())
with open(os.path.join(GEAR, "armor", "REGIONS.md"), "w", encoding="utf8") as f:
    f.write(md)
print("manifest: %d armour entries (+%d aliases by sex), %d bodies" % (len(entries), len(aliases), len(bodies)))
