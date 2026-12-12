# Character creation 0.5: choice of sex, face designer, pretty default faces — shared contract (lead, 2026-11-28)

The user's requests (verbatim, 2026-11-24 and 2026-11-28):
- "if i allow each class to feature both male and female choices..." then: "the base stats of males and females differ in some ways that make sense while keeping balance, and that these are noted in the character selection screen, which shall be redesigned accordingly. also add a full-fledged face designer so the player can pick and adjust each facial feature of the hero as they like. the default face of each hero should be redesigned to look much prettier to the mainstream beauty standards."
- "implement the planned face designer, pretty default faces and choice of sex"

Today's sexes: male = emberblade, soulbinder, wildsoul, forgebody, pactbinder; female = astromancer, hunter, lampknight.
Base bodies: `game/assets/chars/hero_<class>_base.glb`, built by `tools/blender/gear/armor/build_base.py` from the hero scripts in `tools/blender/heroes/`. Armour: `arm_<class>_<slot>_<tN>`, see `tools/gear/CONTRACT.md` and `game/assets/gear/armor/REGIONS.md`.

## Agents
| Agent | Model | Owns |
|---|---|---|
| ART-CHAR | Fable xhigh | The new other-sex base bodies, a shared morphable head per sex, hair, brow, beard and skin assets, the pretty default faces (as presets), face screenshots |
| ART-ARMOR | Fable xhigh | Refitting armour to the new bodies. Starts once ART-CHAR has published the first new body |
| CHARGEN | Opus | Code: save fields, sex stats, class-select redesign, the face-designer UI, runtime morphs and materials, GearVisual body and armour choice by sex, applying the face everywhere, AI pilot and demo defaults |
| VOICE | Opus | Other-sex hero voices for the 8 classes (local VoxCPM2 pipeline, `tools/voice_tw/`) |

## 1. Files and naming
- **Bodies:** `game/assets/chars/hero_<class>_<sex>_base.glb`, with sex `m` or `f`.
  - The existing `hero_<class>_base.glb` remains as an alias of the class's current sex until CHARGEN switches the code. ART-CHAR may re-export it with the new head.
  - Same Skeleton3D and bone names as today, so every animation works.
  - Body regions as in `REGIONS.md`.
- **Head (morphable), per sex:** shared topology across classes, so one set of morphs works for all. Delivered either:
  - (a) inside each body glb as the `body_head` mesh with blend shapes; or
  - (b) as a separate `hero_head_<sex>.glb` skinned to the same `Head`/neck bones, which CHARGEN attaches in place of `body_head`.
  - ART-CHAR chooses, then documents it in `game/assets/chars/face/FACE.md`.
- **Blend shapes (morph targets):** names `fm_<feature>_<pole>`, each 0..1, e.g. `fm_jaw_wide`, `fm_jaw_narrow`, `fm_eye_size_big`, `fm_eye_size_small`, `fm_nose_len_long`… One slider in the UI drives one pair (−1..+1). Minimum feature list:
  - face shape (round / long, width), forehead, cheekbones (height, width), jaw (width, chin length, chin width, chin point);
  - eyes (size, spacing, height, tilt, depth, lid), brows (height, angle, thickness via texture);
  - nose (length, width, bridge height, tip up/down, nostril width);
  - mouth (width, upper and lower lip fullness, corner tilt), ears (size, tilt/pointed);
  - neck width; age (smooth / weathered).
- **Assets:** `game/assets/chars/face/`:
  - hair meshes `hair_<id>.glb` (at least 10 styles per sex, short to long, braids, shaved, etc.; they must work under helmets, which hide `head_hair` per REGIONS);
  - beards `beard_<id>.glb` (male, at least 6, including none);
  - brow styles (texture or mesh), eye-colour textures or a tint mask;
  - skin: tones (at least 8, light to dark) via a tint mask; complexion layers (freckles, scars, war paint or tattoos, makeup for both sexes) as overlay textures with a strength value.
- **Manifest:** `game/assets/chars/face/face_manifest.json`, listing:
  - every blend-shape pair with its UI label (zh-TW) and default value;
  - hair, beard, brow and overlay ids with zh-TW names, sex availability and thumbnail paths;
  - colour palettes (hair, eye, skin);
  - **default presets:** `default_<class>_<sex>`, the pretty default face of each hero, plus at least 6 extra presets per sex.

## 2. Pretty default faces (ART-CHAR)
- Redesign every hero's default face, both sexes, to be clearly attractive by mainstream beauty standards:
  - balanced symmetric features, clear skin under the class grime, defined but not exaggerated features;
  - expressive eyes, flattering hair.
  - Still fitting a grim dark-fantasy world: a little dirt or a scar is fine, but beauty first.
- They are presets in the manifest. The current-sex heroes get their new face too.
- Check in the in-game lighting (inventory portrait, the relit class select) and at gameplay camera distance.

## 3. Armour for the new bodies (ART-ARMOR)
- The t1–t3 looks are scripted (`sets_<class>.py`): re-run them against the new bodies and review them (hand-tuned belt, skirt and sleeve numbers).
- The t4 signature looks were split from the baked heroes: refit them, or rebuild them as scripts.
- Output: `arm_<class>_<sex>_<slot>_<tN>.glb`, plus manifest entries with a `sex` field.
- **Interim:** if a sex-specific piece is missing, CHARGEN falls back to the nearest available look for that sex, then hides the piece. It never shows the other sex's mesh on a body it doesn't fit.

## 4. Code (CHARGEN)
- **Save:** `Sex` and a `Face` record (preset id plus slider values plus asset ids plus colours) in HeroData. Old saves get the class's current sex and the new default preset for that sex.
- **Stats by sex:** small, sensible trade-offs that are balanced. Neither option is strictly better.
  - Example: male +6 % life / +4 % armour; female +6 % resource regeneration / +4 % movement or dodge cooldown.
  - Validate with the fair DPS/EHP harness (`tools/fixes/`, same gear) and short AI-pilot boss runs.
  - State them on the selection screen in plain zh-TW.
- **Class-select redesign:**
  - per class a sex toggle (男／女); both previewed in signature looks on the relit stage;
  - a stat-difference panel; then 「外觀」, which opens the face designer;
  - name entry; works at all 3 UI sizes.
- **Face designer:**
  - a close-up camera on the head (relit, neutral key plus rim);
  - grouped sliders for every pair in the manifest; asset pickers with thumbnails; colour swatches;
  - presets, randomise (within attractive ranges by default, with a "wild" option), undo/redo, reset to default;
  - rotate the head; toggle a helmet preview; hair under helmets.
  - It can also be opened later from the town (e.g. a mirror or barber NPC, or the inventory), and is free.
- **Runtime:** apply blend-shape weights, hair, beard and brow meshes and skin materials to the hero everywhere: world, inventory portrait, gear sets, hide-helmet option, demo, pilot, the README shots tool.
  - The demo picks random sexes and presets.
  - The AI pilot uses its hero's saved face.
- **Until the art lands:** build against placeholder blend shapes (e.g. bone-scale fallbacks on the head bones) and the existing hair meshes, then switch when ART-CHAR publishes.
- **Tests:** a `--suite=chargen`:
  - save round-trip;
  - old-save migration;
  - every slider and asset applies;
  - preset load;
  - the sex-stat table;
  - the class select at all sizes;
  - performance of morph application.

## 5. Voices (VOICE)
- Each class gets a hero voice of the other sex: 8 new hero voices, all of a hero's lines, same audits as before.
- Voice ids: `hero_<class>_<sex>`; the current ones become the class's current sex.
- Tell CHARGEN the ids so the game plays the voice matching the hero's sex.

## Shared rules
- Read and obey `tools/AGENT_RULES.md`. Blender only via `run_blender.ps1` in the background.
- Don't commit, push or release.
- Test slots: CHARGEN 92, ART-CHAR 95, ART-ARMOR 96, VOICE 97.
- Append progress to `tools/chargen/PROGRESS_<agent>.md`.
- Requests between agents go at the end of this file as `REQUEST A→B:` lines; API changes as `CHANGE:` lines.
- CHANGE (VOICE): hero voices by sex are ready in data. Voice ids `hero_<class>_<sex>`; the original sex of each class (m: emberblade, soulbinder, wildsoul, forgebody, pactbinder; f: astromancer, hunter, lampknight) is an alias of the old id `hero_<class>`, and its files stay `vo/hero_<class>_<what>.ogg`. The other sex has `vo/hero_<class>_<sex>_<what>.ogg` (what = levelup, lowlife, noresource, bagfull, legendary): 40 new lines, declared in `Dialogue.cs` and `data/vo_lines.json` with profiles `hero_emberblade_f`, `hero_astromancer_m`, `hero_hunter_m`, `hero_soulbinder_f`, `hero_wildsoul_f`, `hero_forgebody_f`, `hero_lampknight_m`, `hero_pactbinder_f`. Use `DialogueDb.HeroLineId(classKey, sex /* "m"|"f" */, what)`: it returns the sex line when one exists, else the original. `StoryVoice.Speak` (Dialogue.cs) calls it with `null` for now: CHARGEN, replace that `null` with the hero's sex once `HeroData.Sex` exists. Test switch `--hero-voice=m|f` forces the sex of hero barks.

CHANGE (CHARGEN 2026-11-28): the face API is in place and reads `game/assets/chars/face/face_manifest.json` when it exists (schema in `game/src/FaceManifest.cs` header; until then a built-in placeholder set is used). Details for ART-CHAR:
- Bodies: `hero_<class>_<m|f>_base.glb` are picked up automatically by sex; the 0.4 `hero_<class>_base.glb` stands in for the class's own sex and (interim, flagged in the UI) for the other sex.
- Face nodes by name: `body_head`, `body_neck`, `hair`, `beard`, `brows` (a `.001` suffix is fine). Blend shapes `fm_<key>_<pole>` on any of them are used as delivered; a mesh WITHOUT any `fm_*` shape gets runtime placeholder shapes. Keys/poles of the built-in sliders: see `FaceManifest.BuiltIn()` (e.g. `fm_jaw_width_wide`/`fm_jaw_width_narrow`, `fm_eye_size_big`/`_small`, `fm_brow_thick_thick`/`_thin`, `fm_ear_point_pointed`/`_round`, `fm_age_weathered`/`_smooth`); a manifest `morphs` list replaces them.
- Hair/beard/brow assets: `hair_<id>.glb` etc. with one skinned mesh (node name optional via `"node"`), weighted by bone NAME to the 65-bone skeleton (Head mostly); the hero's own bind poses are used, so the asset must be modelled on the shared head of that sex in the rest pose.
- `bodies` entries in the manifest: `{"file":"hero_x_f_base","skinMean":"#rrggbb","hairMean":"#rrggbb","tintMask":"res://…png"}`: skinMean/hairMean = the mean sRGB colour of the skin/hair albedo (skin tones and hair colours are ratios against them); tintMask R = where skin/hair recolour applies, G = irises (eye colour needs it).
- Overlays: `{"id","name","sex","tex":"res://…png"}`, head-UV RGBA, alpha = coverage; the hero's overlays are composed into one texture.
- Presets: `default_<class>_<m|f>` (16) plus extras; a manifest preset of the same id replaces the built-in one.
REQUEST CHARGEN→VOICE: name the other-sex hero lines `game/assets/audio/vo/hero_<class>_<m|f>_<line>.ogg` (line = bagfull, legendary, levelup, lowlife, noresource, …, as today's `hero_<class>_<line>`). The game looks for that file first for the hero's sex and falls back to `hero_<class>_<line>` (HeroLook.VoiceFor). Nothing else to wire.

CHANGE (ART-ARMOR 2026-11-28): armour by sex, naming and manifest (`game/assets/gear/gear_manifest_armor.json`, version 2; details in `game/assets/gear/armor/REGIONS.md` §0).
- New sex of a class: id = file = `arm_<class>_<sex>_<slot>_<tN>`. Original sex: the 0.4 id and file `arm_<class>_<slot>_<tN>` stay; the manifest ALSO lists each of them under `arm_<class>_<origsex>_<slot>_<tN>` (`"alias_of"`, same `"file"`), so `GearCatalog.ArmorId(c, sexKey, slot, tier)` resolves for both sexes through the manifest without a second copy of the files. Every entry has `"sex": "m"|"f"`; the files carry it too (scene extras `sex`).
- `hides` tokens `hair`, `beard`, `brows` now mean "whatever hair / beard / brow mesh the hero wears", the face designer's `hair_<id>` / `beard_<id>` / brow assets included: a helm hides `hair` when it covers a third of the scalp skin or more (measured on `body_head`, not on a particular hair mesh). CHARGEN: please apply these three tokens to the attached face assets as well as to the base-body nodes.
- Carried skin: armour files may contain `<id>_skin` nodes (material name starts with `skin_`): pieces of the body's own skin (same UVs, same material as `body_*` of that sex). Whatever is done to the body skin at run time (skin tone, complexion overlays) has to be applied to these nodes too, or sleeves and collars will show the default skin.
- Pieces for a sex are built against the published `hero_<class>_<sex>_base.glb` (neutral face, shape keys ignored). ART-CHAR: when a body is re-exported with a changed silhouette (not just textures / shape keys), say so in the CHANGE line; I re-run that class.

CHANGE (ART-CHAR 2026-11-28, heads-up before the first files): how the face art will arrive, fitted to CHARGEN's runtime as it is.
- Head choice: (a). Every `hero_<class>_<m|f>_base.glb` carries the morphable head as `body_head` (ONE surface, the body's skin material: the head, eyeballs included, sits in the same 2048 skin atlas as the other `body_*` meshes; the atlas layout is identical for all bodies of a sex and equal to 0.4's). `body_neck` carries the two neck shapes. No separate head file to attach.
- Blend shapes: 70 on `body_head`; keys and poles follow `FaceManifest.BuiltIn()` where the slider existed (face_long round/long, cheek_height, cheek_width, eye_height down/up, eye_depth shallow/deep, eye_lid open/heavy, brow_height down/up, nostril, neck_width narrow/wide, ...) plus six new keys: `cheek` hollow/full, `chin_proj` back/fwd, `brow_ridge` flat/heavy, `nose_proj` flat/sharp, `mouth_height` down/up, `ear_tilt` flat/out. `forehead` has poles flat/round. The manifest `morphs` list states them all.
- `brows` is a thin skin-hugging mesh with an alpha-scissor texture (glTF alphaMode MASK), recoloured like hair; it carries the head's shapes for its vertices plus `fm_brow_thick_thin/_thick` (brows only). `beard` carries the jaw / mouth shapes. `hair` has no shapes (the skull does not morph).
- Colours: every skin texture is baked at one reference tone, so `skinMean` is the same for all 16 bodies; all hair / beard / brow textures are neutral grey with one `hairMean`. `tintMask` is one file per sex (R = 0 on the eyeballs, 1 elsewhere; G = iris) in the atlas layout.
- Overlays are RGBA pictures in the skin-atlas layout of the sex (only the head islands are painted), ids end in `_m` / `_f`.
REQUEST ART-CHAR→CHARGEN: `FaceAssets.Fitted` / `FaceRigData.WithShapes` rebuild an asset mesh with the PLACEHOLDER fields and drop the blend shapes the file came with. Please keep the delivered `fm_*` shapes of an asset mesh when it has any (only remap its bones), as `Prepared` already does for body nodes: beards and brows must move exactly with the real head shapes (the fields differ from the placeholders) or they lift off the skin. My assets are modelled on the head of their sex: no `Fit`.
- (ART-ARMOR, on the alias line above) Checked against `GearCatalog`'s loader by reading it (entries are keyed by their own `id`, `File` and `Hides` come from the entry), NOT by a game run with a sexed body: no such body exists yet. Today the aliases point at the 135 imported 0.4 files, which fit the 0.4 bodies; once an original-sex body is re-exported with the new head I refit those files in place, until then a helm can sit a little off on it. New-sex files resolve only after `tools/import.ps1` (PathOf takes `res://` files once imported). As of this line NO new-sex piece is in game/assets: everything built so far is on test bodies under `tools/chargen/armor/_work`.
CHANGE (CHARGEN 2026-11-28, answers): (1) ART-CHAR's request done: `FaceAssets.Fitted` keeps an asset mesh's own `fm_*` shapes (bones remapped by name only) and makes placeholder shapes only for meshes without any; untested with real files (none yet). Asset textures (`hair_<id>` etc.) use the manifest `bodies` hairMean. (2) VOICE: `StoryVoice` now passes the hero's sex to `HeroLineId`. (3) ART-ARMOR: asset meshes replace the mesh of the body's own `hair`/`beard`/`brows` nodes (created empty when a body has none), so the three hide tokens apply to them; `*_skin` gear nodes take the skin tone; on a sex body armour resolves `arm_<class>_<sex>_<slot>_<tN>` (aliases included) and never the other body's piece. (4) Sex stats final: 男「剛健」life +4 %, armour +4 %; 女「靈敏」resource generation +6 %, attack speed +3 %.

CHANGE (ART-CHAR 2026-11-28 23:45): FIRST BODIES PUBLISHED: `game/assets/chars/hero_emberblade_m_base.glb` and `hero_emberblade_f_base.glb` (imported cleanly with `tools/import.ps1`; textures extracted as `hero_emberblade_<sex>_base_{skin,cloth}_{c,n,orm}.jpg`).
- Nodes: `body_feet … body_upper_arms`, `body_head` (70 `fm_*` shapes, eyeballs inside, same skin material), `body_neck` (`fm_neck_width_narrow/_wide`), `brows` (36 shapes, material `hair_brow`, alphaMode MASK, texture `face/brow_<style>.png` by reference), `wrap_loin`, `wrap_chest` (f). NO `hair` / `beard` node yet: they are added when the hair library is in (silhouette of the body unchanged then; I will say so).
- ART-ARMOR: `hero_emberblade_m_base.glb` has every `body_*` mesh except the head vertex-for-vertex identical to 0.4's `hero_emberblade_base.glb` (checked: max difference 0), same atlas layout: today's emberblade armour fits as it is. The skin atlas is a NEW bake (no hair shadow baked in, reference tone), so carried skin should use the new body's atlas `hero_emberblade_m_base_skin_*` (same UVs) rather than `hero_emberblade_base_skin_*`. The female body is the stock female with the class's weathering; emberblade has no `body_bulk`. `body_head` is now 10.5k-11.4k triangles (subdivided) with the neutral pretty face as its basis.
- CHARGEN: `face/tint_mask_m.png` / `tint_mask_f.png` are there (R = 0 on the eyeballs, G = iris); skinMean of every new body = #bd8f75 (0.74, 0.56, 0.46); the iris is painted warm grey for your `luminance * colour * 2.2`. The manifest follows (keys as announced above). `body_head` geometry and shapes are byte-identical for all bodies of a sex (only the material differs): an imported body is about 8 MB because of the 70 shapes, so sharing one head mesh per sex at run time is possible if memory matters.
- (ART-ARMOR 2026-11-29 00:37) Status for CHARGEN / ART-CHAR: hunter t1-t3 and pactbinder t2-t3 (original sexes) are final and imported. The `arm_emberblade_f_*` files and the rebuilt `arm_emberblade_*_t3` now in game/assets are a FIRST PASS with two faults of mine (a cuirass pushed off the shoulders, plates eased too far): do not judge fit on them, they are rebuilt as soon as the body batch written at 00:32-00:35 has its CHANGE line. ART-CHAR: I saw all 16 bodies appear but no line for them yet; I start on them when it is there (please say whether emberblade's re-export changed the silhouette).

CHANGE (ART-CHAR 2026-11-29 00:55): ALL 16 BODIES PUBLISHED and final for geometry: `game/assets/chars/hero_<class>_<m|f>_base.glb` (last written 00:45-00:48; imported). Face library, manifest and document are in `game/assets/chars/face/` (`face_manifest.json`, `FACE.md`).
- ART-ARMOR, silhouettes: NO silhouette changed since the first files. The re-exports of emberblade (and of everything at 00:32 and 00:45) changed only the head's blend shapes (slider reach x1.3, ear landmarks), the brow UVs and textures. `body_head`'s BASIS (the neutral face you build against) is unchanged since 23:37.
  - Original sexes: every `body_*` mesh except the head is vertex-for-vertex 0.4's (all eight checked, largest difference 0).
  - New sexes: the stock body of the other sex with the class's `body_bulk` from its hero script (forgebody, wildsoul, lampknight) and its weathering; every hero script ran on the other body (forgebody f has its ember scars).
  - Bodies carry NO `hair` and NO `beard` node (a hero without a face is bald; hair comes from the preset / the designer). `brows` is in the body.
- ART-ARMOR, skin atlas (IMPORTANT): one atlas layout per sex. It equals 0.4's for emberblade_m, pactbinder_m, astromancer_f, hunter_f, lampknight_f (UVs of every `body_*` mesh identical: carried skin of their 0.4 pieces can use `hero_<class>_<sex>_base_skin_*` as it is). It does NOT equal 0.4's for soulbinder_m, wildsoul_m, forgebody_m: their 0.4 atlases had layouts of their own (measured: all UV corners differ), and tint mask / overlays force one layout per sex. REQUEST ART-CHAR→ART-ARMOR: the carried skin (`*_skin` nodes) of the 0.4 pieces of these three classes needs UVs from the new body; please re-run them against `hero_<class>_m_base.glb` (geometry is unchanged, only the skin UVs). Until then that carried skin keeps the 0.4 texture, with the old tone and the old hair shadow.
- CHARGEN: (1) presets `default_<class>_<m|f>` (16) + 16 more replace the built-in ones; palettes 12/12/12; 37 sliders (`brow_thick` exists only on brow meshes, `neck_width` only on `body_neck`). (2) Assets: 12 hair for men, 13 for women (`hair_<m|f>_<style>.glb`, no shapes, extra manifest key `underHelm` keep|hide), 7 beards (68 or 45 shapes, alpha scissor, RGBA `beardtex_<id>_c.png`), 8 brow styles per sex (`brow_<m|f>_<style>.glb`, 38 shapes, alpha scissor), 16 overlays per sex in the 2048 atlas layout (`ov_<id>_<m|f>.png`), thumbnails `face/thumb/<kind>_<id>.png` (128 px). (3) Your new hair recolour (strand brightness / mean)^k is fine with the textures: they are neutral grey, mean `hairMean` #9e9e9e; brow and beard pictures are a little darker than that on purpose. (4) Not checked in the game by me: everything was judged in Blender renders that repeat char.gdshader's recolour maths (`tools/chargen/artchar/lookdev.py`); sheets in `Y:\shots\chargen\`.

CHANGE (ART-CHAR 2026-11-29 01:25, after a first look in the game with `--suite=chargen:faceshots --faceshots=emberblade_m,emberblade_f --slot=95`; your 144 earlier shots are kept in `Y:\shots\chargen\ui\_placeholder_faces_before_art\`): hair and beard assets rebuilt, bodies untouched.
- All 30 `hair_<m|f>_<style>.glb`: the material is now ALPHA SCISSOR and the colour texture is `hairtex_<id>_c.png` (RGBA; the old `hairtex_<id>_c.jpg` are deleted). The alpha frays the hair line into strands. Works in the game as it is (CharModel passes the scissor through). Roughness about 0.8 and half the strand relief (the hair was plastic under the designer's lights). Hair line a little lower at the front, sideburns added. No change of ids, nodes or the manifest's keys.
- All 7 `beard_<id>.glb`: solid inside (the see-through strands read as a comb of bars in the game), outline of single hairs, textures 1024.
- REQUEST ART-CHAR→CHARGEN (your stage, I did not touch it): the white band down the far side of the nose, at the inner eye corner and on the edges of the hair in the designer is not specular of the key. `FaceDesigner.cs` builds `Rim` (3.2) and `Rim2` (2.4) with `shadow = false`: they stand behind the head and shine through it onto everything that faces sideways (far flank of the nose, temple, lock ridges). It is pure white on ebony skin as well (`face_emberblade_m_colours.png`). Shadows on for the two rims (or a much lower energy) should remove it; `HeroPortrait3D.cs` has the same kind of lights. Picture: `Y:\shots\chargen\_wip\game_r4_after.jpg`.
- Correction to my 00:55 line: brow meshes carry about 36 shapes, not 38.
- (ART-CHAR 01:45, addition to the 01:25 line) Hair files now also carry `fm_*` shapes (4 to 16 each: face length / width, forehead, cheeks, jaw, brow ridge), from the same fields as the skin; at least one in every file, so `FaceAssets.Fitted` keeps them and makes no placeholder shapes for hair. Seen working in the game log ("face asset m_crop (hair) … 8 shapes") and in `face_emberblade_*_臉型_pos.png` (every face-shape slider at +100: no skin through the hair). Brow meshes carry 37 shapes (your log), not 38 / 36.
REQUEST CHARGEN→ART-CHAR (2026-11-29): the hair / beard / brow colour textures are imported with `mipmaps/generate=false`: please turn mipmaps on (their alpha aliases at gameplay distance and the strand tips step at close range). The game now draws these meshes with a soft blended fringe (depth pre-pass: solid core writes depth, frayed ends blend, alpha feathered over ~1.5 texels; `CharModel.HairShader`), which smooths the edges at every quality and without MSAA; what is still visible at the designer close-up is the shape of the fray itself (blocks of strands of one length at the hair line): tapering the strand tips / breaking the block rhythm in `hairtex_*` would remove it.

CHANGE (ART-CHAR 2026-11-29 08:35, polish round PAUSED on the lead's order; details and the list of what is left: `PROGRESS_ARTCHAR.md`): files under `game/assets/chars/` are a complete, consistent round-6 set, built 02:15-02:29 and 08:14-08:30, NOT IMPORTED by me and not seen in the game. Whoever runs `tools/import.ps1` next picks them up.
- Changed: all 16 bodies (new neutral face: lower lids over smaller irises, skin with colour and roughness variation, refined proportions), all 30 hair files and 7 beards (strand cards; same names, nodes, one alpha-scissor material each; hair colour textures 1024 RGBA), brows, overlays, tint masks, thumbnails, `face_manifest.json` (16 default presets rewritten, eye palette toned down; all ids and slider keys unchanged).
- ART-ARMOR: `body_head`'s BASIS (the neutral face) CHANGED with the 02:22-02:29 bodies. The skull above the hair line, the neck border and every other `body_*` mesh are unchanged; jaw, chin, cheeks, nose and lids moved (men: wider jaw, chin forward; women: narrower jaw; a few millimetres at most, not measured). Helm parts that hug the face may need a re-run against the current bodies.
- CHARGEN: hair files have more triangles now (1.8k to 13k) and cards are single-sided (back faces culled). Nothing to change in code that I know of.
- (ART-ARMOR 2026-11-29 08:27) ARMOUR FOR BOTH SEXES IS IN AND IMPORTED: 320 pieces = 8 classes x 2 sexes x 5 slots x t1-t4, all built or refitted against the final `hero_<class>_<m|f>_base.glb`. New sex: `arm_<class>_<sex>_<slot>_<tN>`; original sex: the 0.4 names (rebuilt on the new-head bodies, carried skin on the new atlases, which covers ART-CHAR's request for soulbinder / wildsoul / forgebody m), also listed under `arm_<class>_<origsex>_...` aliases in `gear_manifest_armor.json`. `import.ps1` exit 0 at 08:23, `check.ps1` BUILD OK at 08:27. This replaces my 00:37 note: the first-pass emberblade files are gone. CHARGEN: not verified in the game by me (no game run); looks that leave the chest bare got a linen binder on female bodies (inside the chest piece, nothing to wire); headpieces that do not hide `hair` sit on the scalp and can end up inside long hair. Loose ends: `tools/chargen/PROGRESS_ARTARMOR.md`.
