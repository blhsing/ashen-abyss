# Face system of character creation 0.5 (ART-CHAR)

Machine-readable twin: `face_manifest.json` in this folder (schema of `game/src/FaceManifest.cs`).
Built by the scripts in `tools/chargen/artchar/` (section 8). Nothing here is edited by hand.

## 1. Where the head lives: choice (a) of the contract

The morphable head is INSIDE every base body: `game/assets/chars/hero_<class>_<m|f>_base.glb`, node `body_head`.
There is no separate head file to attach.

* One head per sex. `body_head` has the same vertices, UVs and blend shapes in all eight bodies of a sex; only its
  material (the class's skin atlas) differs. It was cut from the stock body at the border of the `head` region of
  `gear/armor/REGIONS.md`, subdivided once (male 5 544, female 5 763 vertices as exported; 10.5k / 11.4k triangles) and
  reshaped into the neutral face. The ring of vertices on the border to `body_neck` did not move and keeps the stock
  normals, so head and neck close without a crack or a shading seam under every slider.
* `body_head` is ONE surface with the body's skin material `skin_hero_<class>_<sex>_base`. The eyeballs are part of
  the mesh (front caps only) and sit in the same atlas.
* The skull above the hair line does not morph, so helms keep fitting. The hair line itself, temples and sideburns lie
  where the face does morph: hair files carry the few face shapes that move them (section 4).
* Everything below the neck is the class body as before: same 65-bone skeleton, same bone names, same region meshes.
  For the ORIGINAL sex of a class every `body_*` mesh except the head is vertex-for-vertex the 0.4 mesh (checked for all
  eight with `glbcheck.py`: largest position difference 0), so 0.4 armour fits unchanged.
* Skin atlas layout: ONE layout per sex for all eight bodies (it has to be: tint mask and overlays are per sex). It is
  the 0.4 layout of emberblade / pactbinder (male) and of astromancer / hunter / lampknight (female): for these five
  the UVs of every `body_*` mesh equal 0.4's, carried skin of 0.4 armour can simply use the new atlas.
  NOT so for soulbinder, wildsoul and forgebody (male): their 0.4 atlases had layouts of their own, so the carried skin
  inside their 0.4 armour pieces has UVs that do not fit the new atlas; until those pieces are rebuilt against the new
  body it must keep its 0.4 texture (`hero_<class>_base_skin_*`), which has the old tone and the old hair shadow.

### Nodes of a base body

| node | shapes | material | notes |
|---|---|---|---|
| `body_head` | 70 `fm_*` | skin | face, ears, scalp, eyeballs |
| `body_neck` | `fm_neck_width_narrow`, `fm_neck_width_wide` | skin | zero on both borders of the region (head and torso) |
| `body_torso` … `body_feet` | none | skin | as 0.4 |
| `brows` | the head's shapes for its vertices + `fm_brow_thick_thin`, `fm_brow_thick_thick` | `hair_brow` (alpha scissor) | default brow style of the sex (m: straight, f: soft) |
| `wrap_loin`, `wrap_chest` (f) | none | cloth | as 0.4 |

There is no `hair` and no `beard` node in a base body: a hero without a face applied is bald and beardless; the
default look of a class is its preset `default_<class>_<sex>` (hair, beard, brows, colours, sliders, overlays).

## 2. Blend shapes

Names `fm_<key>_<pole>`, weights 0..1, one slider (−1..+1) drives the pair: −v on the negative pole, +v on the positive.
Apply every weight to every face mesh that has a shape of that name (`body_head`, `body_neck`, `brows`, a beard).
Displacements are for weight 1; they add up linearly. The manifest's `morphs` list has key, poles, zh-TW labels, group
and the attractive range of the random face (`pretty`).

| group | keys (negative / positive pole) |
|---|---|
| 臉型 | `face_long` round/long · `face_width` narrow/wide · `forehead` flat/round · `cheek_height` low/high · `cheek_width` narrow/wide · `cheek` hollow/full · `jaw_width` narrow/wide · `chin_len` short/long · `chin_width` narrow/wide · `chin_point` round/pointed · `chin_proj` back/fwd |
| 眼睛 | `eye_size` small/big · `eye_spacing` close/wide · `eye_height` down/up · `eye_tilt` down/up · `eye_depth` shallow/deep · `eye_lid` open/heavy |
| 眉毛 | `brow_height` down/up · `brow_angle` down/up · `brow_thick` thin/thick (brow mesh only) · `brow_ridge` flat/heavy |
| 鼻子 | `nose_len` short/long · `nose_width` narrow/wide · `nose_bridge` low/high · `nose_tip` down/up · `nose_proj` flat/sharp · `nostril` narrow/wide |
| 嘴巴 | `mouth_width` narrow/wide · `mouth_height` down/up · `lip_upper` thin/full · `lip_lower` thin/full · `mouth_corner` down/up |
| 耳朵 | `ear_size` small/big · `ear_tilt` flat/out · `ear_point` round/pointed |
| 其他 | `neck_width` narrow/wide (neck mesh only) · `age` smooth/weathered |

Keys and poles are those of `FaceManifest.BuiltIn()` where the slider existed; `cheek`, `chin_proj`, `brow_ridge`,
`nose_proj`, `mouth_height`, `ear_tilt` are additions, and `forehead` has the poles flat/round (the hair line cannot move).
Every shape is a smooth displacement field round face landmarks (`tools/chargen/artchar/faceshape.py`); the eyeballs
follow as rigid balls (they grow with `eye_size`), lids slide on the ball.
Shape normals are stored; vertices a shape does not move keep their normal.

## 3. Skin, eyes and colours

* Every body's skin atlas (`hero_<class>_<sex>_base_skin_{c,n,orm}.jpg`, 2048, extracted by the importer) is baked at ONE
  reference tone: `skinMean` = `#bd8f75` for all 16 bodies. The class shows in the weathering of the body (grime, scars,
  age), not in the tone; the tone of a class's default hero is the `skin` of its preset.
  No hair shadow is baked into the skin any more (0.4 had the class's hair as a dark stain on scalp, neck and shoulders).
* The head islands of the atlas hold the painted face: clean skin, lips, a lash line along the lid margins, the eyeballs.
  It is blended into the class bake over the last 2 cm before the neck border, so face and neck match in every class.
* `tint_mask_<sex>.png` (2048, the atlas layout of the sex): R = 1 on skin, 0 on the eyeballs; G = the iris (soft edge,
  catch lights left out). The iris is painted in warm grey for the shader's `luminance × eye colour × 2.2`.
* Skin tone: the shader's `recolor` = tone / skinMean per channel in linear light (as `HeroLook.Recolor` does), on
  every `body_*` mesh and on carried skin of armour. Lips and lash line darken with the tone, as they should.
* Hair, beards and brows are neutral grey strands with one mean, `hairMean` = `#9e9e9e`; `recolor` with
  desaturation turns them into the chosen hair colour.
* Palettes (manifest `palettes`): 12 skin tones (10 from porcelain to ebony + 死灰 ashen + 赤紅 ruddy), 12 hair
  colours, 12 eye colours.

## 4. Hair, beards, brows (mesh assets)

All are modelled on the head of their sex in the rest pose and weighted by bone name; they must NOT be fitted
(`Fit` = false). Files carry the full 65-bone armature like armour pieces.

* `hair_<m|f>_<style>.glb`, node `hair`, material `hair_<id>` (alpha scissor), textures `hairtex_<id>_c.png` (RGBA)
  `_n.jpg` `_orm.jpg` by reference. The alpha frays the bare end of the hair (forehead, temples, sideburns, nape) into
  single strands of uneven length, so the hair line is not a cut edge; everything else is opaque.
  15 styles are built for each sex; the manifest lists 12 for men and 13 for women.
  Shapes: 4 to 16 of the head's `fm_*` shapes (face length and width, forehead, cheeks, jaw, brow ridge: those that
  move the hair by 0.4 mm or more), taken from the same fields as the skin, so the skin does not come through the
  hair line at the ends of the sliders and hanging hair moves out with a wider face. Every hair file has at least one.
  Long styles are shared with `neck_01` / `spine_03` below the nape so they follow the back.
  Manifest key `underHelm`: `keep` = hugs the scalp (the buzz cut: fits under any helm that fitted the bare head),
  `hide` = must be hidden whenever a helm covers the scalp. A helm whose `hides` has `hair` hides any hair.
* `beard_<style>.glb` (male), node `beard`, material `hair_beard_<id>` (alpha scissor), textures `beardtex_<id>_c.png`
  (RGBA, 1024) `_n.jpg` `_orm.jpg`. A shell of the head's own faces: it carries the head's shapes for its vertices, so it
  stays on the skin under every slider. Solid inside, the outline ends in single hairs. 7 styles + none. Stubble is an
  overlay, not a mesh.
* `brow_<m|f>_<style>.glb`, node `brows`, material `hair_brow_<style>` (alpha scissor), picture `brow_<style>.png`
  (shared by both sexes: the brow mesh maps u from the head of the brow to its tail and v across a 24 mm band round
  the neutral brow line). 8 styles. Shapes: the head's + `fm_brow_thick_*`.

IMPORTANT for the runtime: these assets come WITH their `fm_*` shapes. They must be kept as delivered (only bones
remapped); regenerating placeholder shapes from fields would lift beards and brows off the skin.

## 5. Overlays (complexion layers)

`ov_<id>_<m|f>.png`: RGBA, 2048, in the skin atlas layout of the sex; only the head islands are painted, alpha =
coverage, colour is final (not tinted by the skin tone). The game composes the chosen layers with their strengths
into one texture for the head material (`overlay_tex`). 16 layers: 雀斑 freckles, 腮紅 blush, 煙燻眼影 kohl, 薔薇唇 /
暗紫唇 lips, 眉疤 / 頰疤 scars, 燼痕 burn, 戰紋 (橫帶 band, 爪痕 claw, 燼印 ash mark), 契約符紋 runes, 星痕 stars, 塵垢
grime, 風霜紋 wrinkles, 鬍渣 stubble (male). Manifest key `kind` (skin / makeup / scar / paint / tattoo) is a grouping
hint for the designer.

## 6. Presets

`default_<class>_<sex>` (16): the pretty default face of each hero, and 16 more (8 per sex; the ids of the built-in
placeholder presets are reused where the idea was the same). Values are small on purpose: the neutral head of each
sex already is the attractive face, a preset only gives it the character of its class.

## 7. What to look at

Contact sheets in `Y:\shots\chargen\`: `defaults.jpg`, `defaults_game.jpg`, `presets_extra.jpg`,
`sliders_<m|f>_<a|b>.jpg` (both ends of every slider), `hair_<m|f>.jpg`, `beards.jpg`, `brows.jpg`, `skin_tones.jpg`,
`eye_colours.jpg`, `overlays_<m|f>.jpg`, `poses.jpg`. They are rendered in Blender from the exported files with the
shader's recolour maths (`tools/chargen/artchar/lookdev.py`), not in the game.

In the game only the face designer was looked at (CHARGEN's `--suite=chargen:faceshots`, emberblade man and woman:
`Y:\shots\chargen\ui\face_emberblade_*.png`; before / after the fixes that look led to:
`Y:\shots\chargen\_wip\game_r4_before_m.jpg`, `game_r4_after.jpg`). What it showed: hair and beards were too glossy and
too contrasty for the game's lights (now roughness about 0.8, half the strand relief), bars of alpha read as a comb
(beards are solid now), the hair line was a cut edge (frayed now). Still there: a white band down the far side of the
nose and white edges on hair; they come from the designer's two rim lights, which cast no shadow and so shine through
the head (CHARGEN's stage, `FaceDesigner.cs`).

## 8. Rebuilding

All in `tools/chargen/artchar/` (Blender through `./rb.sh <script> <args>`, offline scripts with Blender's bundled
Python):

| step | command | output |
|---|---|---|
| atlas layout of a sex | `rb.sh bodyuv.py male emberblade` / `female astromancer` | `_work/bodyuv_<kind>.npz` |
| head maps | `rb.sh head_tex.py male` / `female` | `_work/headb_<sex>_maps.npz`, landmarks |
| paint | `python facepaint.py all` | `_work/headlayer_<sex>.npz`, `tint_mask_<sex>.png`, `brow_<style>.png` |
| bodies | `rb.sh body_build.py <class> <m|f>` (`build_all.sh m`, `f`) | `hero_<class>_<sex>_base.glb` (skin bake cached in `_work/bodybake_*.npz`; `--rebake` to redo) |
| hair | `rb.sh hair_build.py male all` / `female all` | `hair_<id>.glb` + textures |
| beards, brows | `rb.sh beard_build.py all`, `rb.sh brow_build.py male` / `female` | `beard_<id>.glb`, `brow_<id>.glb` |
| overlays | `python overlays.py` | `ov_<id>_<sex>.png` |
| manifest | `python make_manifest.py` | `face_manifest.json` |
| sheets | `python make_specs.py`, `rb.sh face_sheet.py _work/specs/<name>.json`, `python sheet_compose.py <name>` | `Y:\shots\chargen\<name>.jpg` |

The face shape itself: `headlib.py` (stock landmarks `LM0`, the neutral face `BASE_W`), `faceshape.py` (the fields),
`presets.py` (defaults). Change, rebuild heads maps + paint + bodies (bakes are reused), re-render the sheets.

## 9. Round 6 (2026-11-29, polish round, paused before the import and the in-game check)

* Neutral faces: lids come down over the top of a smaller iris (no stare), wider dark limbal ring, small catch light; eye
  palette less saturated. Skin: warm / cool mottling, redder nose / ears / chin, fine grain, higher and uneven roughness.
  Women: fuller lips, finer jaw and nose, higher cheekbones. Men: wider jaw, chin forward, more brow, leaner cheeks.
* Hair: an opaque volume (cap, hanging part) with layers of alpha-scissor strand cards over it. One atlas per style
  (1024 RGBA; 512 for buzz and mohawk): the volume in the left 66 %, five card pictures side by side on the right; cards
  have darker roots and lighter tips. Hanging styles: two card layers from the scalp into the fall, tips 1 to 3 cm past
  the lower edge; short cuts: layers of loose locks; tied styles: tight strips to the tie; buzz and mohawk: none.
  Cards are single-sided. 1.8k to 13k triangles. `_work/hair_<id>.json` has a new key `cards` (hang / loose / tight / null).
* Beards: two layers, the felt shell and a strand-only shell 1 to 3 mm above it that reaches past the outline; short, full
  and long join the moustache to the cheeks round the corners of the mouth. 1.3k to 4k triangles, textures 1024 (felt in
  the left half, strands in the right).
* Default presets: one face shape per class; astromancer f wears `f_wavy`, wildsoul f `f_shoulder`.
* Of the sheets in section 7 only `defaults.jpg` shows round 6; the others are round-5 pictures until they are re-shot.
