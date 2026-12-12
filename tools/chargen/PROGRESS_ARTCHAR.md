# ART-CHAR progress (slot 95)
Started 2026-11-28. Brief: CONTRACT.md §1-§2. No commits / pushes / releases. Scripts: `tools/chargen/artchar/`
(work files in `_work/`, look-dev pictures in `shots/chargen/_wip/`).

## Log
- Studied the hero / armour pipelines (used as libraries, not modified). Note: my first two probe runs appended a few
  hundred log lines to `tools/blender/gear/armor/_build.log` and wrote 7 probe files into its `_work/` (moved out since);
  a star-import had overridden my folder variable. Fixed (`acl.py`: AHERE / AWORK).
- Stock heads: male 1288 / female 1399 vertices in the `head` region; same UAL rig. `body_bulk` (forgebody, wildsoul,
  lampknight) does not touch neck or head, so one head per sex closes against every class body.
- `bodyuv.py`: the skin atlas layout of 0.4 is reproducible (identical UVs for emberblade / astromancer), cached per sex
  in `_work/bodyuv_<kind>.npz` -> every new body gets exactly the old layout (carried skin of today's armour keeps fitting).
- `headlib.py` / `fields.py` / `faceshape.py`: head cut at the region border, Loop-subdivided (border ring kept:
  5037 / 5473 vertices), reshaped by landmark-driven displacement fields (pretty neutral = weights of the same fields +
  a lip seal), 70 shapes `fm_<key>_<pole>` as fields that can be sampled anywhere (eyeballs, beards, brows).
- `head_tex.py` + `facepaint.py` (offline numpy painters on baked position / normal / occlusion maps): clean skin at a
  reference tone, lips, lash line, eye textures, brows; look-dev rounds v1..v4 in `shots/chargen/_wip/hr_*`.
- Read CHARGEN's runtime (FaceRig.cs, FaceManifest.cs, char.gdshader): switched the delivery to what it consumes
  (head inside each body in the body atlas, tint mask, overlays in atlas space, brows as alpha-scissor mesh). See the
  CHANGE / REQUEST lines in CONTRACT.md.

## Background jobs
None left running between steps (every Blender run goes through run_blender.ps1 and is waited for).
- 2026-11-29 00:10: hair library works (`hairlib.py`, `hair_build.py`: 15 styles per sex, procedural lock volumes fitted to the skull by
  ray casts, strand textures in the grid layout), beards (`beard_build.py`: 7 shells with the head's shapes, alpha scissor),
  brows as a shell mesh with stroke pictures. emberblade m / f bodies published and imported (CONTRACT CHANGE 23:45).

## Background jobs (2026-11-29 00:12)
- `tools/chargen/artchar/build_all.sh m` and `build_all.sh f` (started from my shell): build the 16 bodies one after the
  other through run_blender.ps1 (each lane one Blender at a time). Logs `_work/build_all_m.txt`, `_work/build_all_f.txt`.
  They end by themselves (about 25 minutes). To stop: kill the two `sh build_all.sh` shells I started (not by name).
  To resume: `./rb.sh body_build.py <class> <sex>` for the bodies missing in `game/assets/chars/hero_<class>_<sex>_base.glb`.
- 00:36: all 16 bodies built twice (second pass with the final head: slider reach x1.3, ear landmarks corrected); every hero
  script ran on the other-sex body (forgebody f gets its ember scars too). Overlays (16 layers), brow assets (8 x 2), beards (7),
  presets (16 defaults + 16), manifest and FACE.md written. `face_manifest.json` is live from now on.

## Background jobs (00:36)
- `sheets_all.sh` twice (two lists of sheets), logs `_work/sheets_A.txt`, `_work/sheets_B.txt`; they end by themselves.
- `tools/import.ps1` (waits for the run lock), log `_work/import2.txt`.

## 2026-11-29 01:30: state at hand-over
- 00:45-00:48: third and last pass of all 16 bodies (brow UV clip). 00:55: CONTRACT CHANGE "all 16 bodies published", request to
  ART-ARMOR about the skin atlas layout of soulbinder_m / wildsoul_m / forgebody_m (see FACE.md section 1).
- 00:59 and 01:17: the only looks in the game: `run.ps1 -Priority -GameArgs "--win --mute --slot=95 --suite=chargen:faceshots
  --faceshots=emberblade_m,emberblade_f"` (user's game not running, checked before each run; no slot9x save was written).
  The run overwrites CHARGEN's `Y:\shots\chargen\ui\face_emberblade_*`; their 144 earlier shots are copied to
  `Y:\shots\chargen\ui\_placeholder_faces_before_art\`.
- Round 4, from what the game showed (`_work/patch_r4.py`, `patch_r4b.py`, `patch_r4c.py`; the round-3 scripts are
  `_work/*_r3.py.bak`): hair and beards rougher (about 0.8) with half the strand relief and less contrast; hair colour texture is
  now `hairtex_<id>_c.png` with alpha (frayed hair line, alpha scissor), front hair line 2 degrees lower, sideburns; beards solid
  inside with an outline of single hairs, 1024 textures. All 30 hair files and 7 beards rebuilt, bodies untouched.
  Before / after in the game: `Y:\shots\chargen\_wip\game_r4_before_m.jpg`, `game_r4_after.jpg`.
- Found but not mine to fix: the designer's rim lights cast no shadow and shine through the head (white band down the nose).
  Written as a request to CHARGEN in CONTRACT.md (01:25).
- All contact sheets, the 111 thumbnails and the manifest were made again after round 4; `tools/import.ps1` ran clean.
- Not done / not tested: no look at gameplay distance in the real game (only Blender renders with the shader's recolour
  maths), only emberblade was opened in the designer, no helm + hair check in the game, the 0.4 alias files
  `hero_<class>_base.glb` are untouched.
- Slip to know about: two early probe runs wrote into `tools/blender/gear/armor/_work` and appended a few lines to its
  `_build.log` (the files were moved out, the log lines stay).
- No background job of mine is left running.
- 01:45, round 5: with the lower hair line and sideburns the skin came through the hair at the ends of forehead / face-width
  sliders (seen in `sliders_m_a.jpg`). Hair is now moved from the stock skull to the neutral face and carries the 4 to 16 face
  shapes that move it (`_work/patch_r4d.py`); test sheet `Y:\shots\chargen\_wip\r4e_hair_shapes.jpg`, in the game
  `Y:\shots\chargen\_wip\game_r5.jpg` (third faceshots run, slot 95, user's game not running). All 30 hair files rebuilt and
  imported; sheets and thumbnails rendered again after that (two lanes, `_work/sheets_lane.sh`, logs `_work/sheets_r5a.log`,
  `_work/sheets_r5b.log`).
- 02:00: both sheet lanes finished without errors (16 sheets + 111 thumbnails), manifest rebuilt (37 sliders, 26 hair, 8 beards,
  17 brows, 31 overlays, 16 bodies, 32 presets), `tools/import.ps1` exit 0. Nothing of mine is running; no slot9x save exists.

## 2026-11-29 08:35: POLISH ROUND (round 6) PAUSED on the lead's order. Where it stands, what is left
State on disk (complete and consistent as a set, every build ended with exit 0, NOT imported and NOT seen in the game):
- Faces (`headlib.py` BASE_W, `facepaint.py`, `facepaint_colours.py`; patch `_work/patch_r6.py`): lids lower over a smaller
  iris (iris radius 28.5 -> 25 degrees, eye size boost cut, `eye_lid_heavy` in the neutral), wider dark limbal ring, smaller
  catch light, greyer sclera, eye palette 24 % less saturated and 10 % darker; skin with warm / cool mottling, redder nose /
  ears / chin, fine grain, roughness higher and uneven (oilier T-zone); women: fuller lips, finer jaw and nose, higher
  cheekbones; men: wider jaw, chin forward, more brow, leaner cheeks. Head maps re-baked, head layers / tint masks repainted.
- All 16 bodies rebuilt 02:22-02:29 with that head. Brows (16), beards (7), overlays (31) rebuilt against it.
- Hair and beards by my fork (finished, not running): strand cards over the volumes (`hairlib.py` build_cards,
  `hair_build.py`, `beard_build.py`; patches `_work/hc_patch*.py`), hat-line crease removed, beards in two layers with the
  moustache joined to the cheeks. All 30 hair files rebuilt 02:18-02:20; crop and swept (both sexes) again at 08:14 with two
  layers of longer locks instead of three short ones (`_work/patch_r6h.py`): these four were NOT looked at afterwards.
- `presets.py` DEFAULTS rewritten (`_work/patch_r6p.py`): a face shape of its own per class, eye size boosts taken back,
  astromancer f now wears `f_wavy`, wildsoul f `f_shoulder`; eye size trimmed in five extra presets. Ids unchanged.
- `face_manifest.json` regenerated 08:20 from all of the above; 111 thumbnails re-rendered 08:30; `defaults.jpg` re-shot 08:28.
- Looked at: `Y:\shots\chargen\_wip\r6a.jpg` (4 heroes, 02:20) and `Y:\shots\chargen\defaults.jpg` (all 16). Eyes no longer
  stare; hair reads as strands; faces differ more between classes.
What is left (in this order):
1. `tools/import.ps1` (I ran none since 02:00: every file under `game/assets/chars/` changed after it).
2. In the game, slot 95, user's game not running: `--suite=chargen:realshots` (all 16, or `--realshots=<class>_<m|f>,...`);
   it overwrites the lead's shots in `Y:\shots\chargen\ui\real\`, copy them to `ui\real_before_polish\` first. Helm + hair:
   `chargen:menu` (designer_*_helm.png) and `chargen:world` (world_inventory*.png). Then move slot9x saves to saves_test_backup.
3. In-game sheet: `python _work/ingame_tile.py Y:/shots/chargen/ingame.jpg 420 4 designer_<..> portrait_<..>` (4+ classes x 2 sexes).
4. Re-shoot the other 15 sheets (still round-5 pictures): `python make_specs.py`, then `_work/sheets_lane.sh defaults_game
   presets_extra sliders_m_a sliders_m_b sliders_f_a sliders_f_b hair_m hair_f beards brows skin_tones eye_colours overlays_m
   overlays_f poses`.
5. Judge and fix, known suspects: irises may now be too muted / grey at small size; crop / swept after 08:14; dark inner faces
   at the face edge of white hanging hair; ragged fringe of astromancer f; short beard still heavy, moustache a bar; the 16
   extra presets were not reworked; tails / buns / braids / mohawk crest unchanged.
6. Tell ART-ARMOR (written in CONTRACT 08:35): the neutral face changed, face-hugging helm parts may need a re-run.
To go back to round 5: `_work/{headlib,facepaint,facepaint_colours,presets,hairlib,hair_build,beard_build}_r5.py.bak`, then
`rb.sh head_tex.py male|female`, `python facepaint.py all`, `build_all.sh m|f`, brows, beards, hair, `python overlays.py`,
`python make_manifest.py`.
No job of mine is running. No game run and no import in this round.

## TODO from the user (2026-11-29)
- Many hairstyles look about the same: make each one distinctive and more stylish (silhouette, parting, volume, length, texture).
- Hair strands must look much finer (thinner, denser cards; tapered tips; mipmapped textures; see CHARGEN's CONTRACT request).
