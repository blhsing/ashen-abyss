# ART-ARMOR progress (CONTRACT §3; test slot 96)

Started 2026-11-28 22:10. No commits / pushes / releases. Blender only through `run_blender.ps1` (`rb.sh` in the armour folder).
Scripts: `Y:\tools\blender\gear\armor\` (the ART-A pipeline, extended in place; everything stays backward compatible
without `--sex`). Scratch: `Y:\tools\chargen\armor\_work\`. Sheets: `Y:\shots\chargen\armor\`.

## Resume notes
- No detached processes are left running between steps unless listed here.
- State of each class is in the log at the end of this file.

## Log
- 22:10 read AGENT_RULES, CONTRACT, SETS_BRIEF, the pipeline scripts, PROGRESS_ARTA. No new body published yet.
- 22:15 measured the two stock bodies (`_work/measure_bases.txt`): male vs female differ by up to 4 cm in ring radii
  (chest 0.198 vs 0.161, waist 0.135 vs 0.110, hips 0.155 vs 0.175), the chest centre moves 3.6 cm forward on the female,
  upper arm radius 0.075 vs 0.047, neck 0.077 vs 0.068, and the head hull differs by about 1 cm front and back.
- 22:40 pipeline is sex-aware (all in `tools/blender/gear/armor/`, originals of the edited files in `_work/*_orig_1128.py`):
  - new `sexlib.py` (names / files / `--sex`), `bodyfit.py` (reference body from a published .glb, body-to-body `Field`,
    `fit_part`), `refit_t4.py`; edited `gearkit.py` (Kit(sex=, auth=), `K.sex`, `K.pick(m=, f=)`, `K.fit{}`,
    `clear_of_body` in skirt / panel / cuirass / band_plate), `gearpiece.py` (sexed base + names, head zones for
    hair / beard / brows, texture uris), `build_set.py` (two-body build), `dbg_parts.py`, `render_gear.py`, `poke_test.py`.
  - `build_set.py <class> <look> --sex m|f`: the look function runs on the authoring body A (hero script) and on the
    published body B (`hero_<class>_<sex>_base.glb`); parts that measured the body are taken from B, parts placed with
    absolute numbers are carried over from A by `bodyfit` (rigid: one similarity / affine transform; cloth: free-form).
  - `refit_t4.py <class> <sex>`: the existing t4 pieces carried to body B island by island, skin shells re-weighted
    from the new skin, shading normals turned with the surface, hero atlases still shared by reference.
  - Tested end to end on two TEST bodies (stock other-sex body, `tools/chargen/armor/mk_testbody.py`, files only in
    `tools/chargen/armor/_work/testbody|testarmor`, selected with env `ASHEN_BASE_DIR` / `ASHEN_ARMOR_DIR`):
    emberblade t2 and t4 on a female body. Sheets `Y:\shots\chargen\armor\emberblade_f_wip.jpg`, `..._wip4.jpg`.
    Nothing of this is in game/assets.
- 23:10 (clock corrected: the entries above were written 22:15-22:45)

## Task 1: the hand-tuned numbers that assume one body, and what happens to them now
Every look was authored on ONE body per class (A = the hero script's body; emberblade / forgebody are bulked: upper arm
r 0.102 against 0.054 on the stock female). Audit of `gearkit.py` and the eight `sets_<class>.py` (about 120 direct `add()`
calls with absolute coordinates, 35 private helpers):

| family | examples | what it assumed | now |
|---|---|---|---|
| rigid Kit parts at absolute places | `pauldron` SH (0.212, 0.066, 1.474), `couter` x 0.470, `kneecop` (0.085, -0.021, 0.536), `helm` g_barbute rx/ryf/ryb 0.108/0.127/0.124, `kettle` z 1.742, `nasal` y -0.138, `hood` stations HOOD_ROUND / HOOD_POINT, `fur_collar` z 1.545 wide 0.19, `head_ornament` | one head, one shoulder height, one knee | built on A, carried to B by `bodyfit` as ONE similarity / affine transform (weighted to what lies near the skin), then eased out where it would sit closer to the skin than authored |
| Kit parts sized from limb radii | `pauldron` k, `arm_lames`, `couter`, `cuff`, `arm_rings`, `bell_sleeves`, `fur_cuffs` (forearm_r / upperarm_r) | the build body's radius, but a fixed axis (ARM_Y 0.068, ARM_Z 1.438) | second build sees A's radii (`Kit(auth=)`), so the part comes out identical and is carried over; `arm_rings` now measures the arm section per ring |
| class-file geometry | hats, feathers, plumes, crests, skull frontlets, antlers, clasps, gems, chains, seals, `_skullcap`, `_conical`, `_cone_hat`, `_stag_skull` ... | A | carried over (rigid or free-form by their weights) |
| lofts through body rings | `skirt`, `panel`, `cuirass`, `band_plate`, `belt`, `rope`, `sash`, `pouch`, class `_skirt` / `_band` / `_front_plate` | measured, but only at rings 12-14 cm apart and as bounding ellipses: buttocks, bust and the wider hips of the other sex came through between rings (lampknight mail skirt: 12 mm inside its gap on its OWN body, 22-26 mm on the other) | built natively on B; new `Kit.clear_of_body` pushes skirt / panel / cuirass / band plate out to the asked gap from the REAL skin (skirts at least 17 mm); panels hang 10 mm outside the skirt under them (`clear_of_skirts`) |
| shells | `shell`, `tunic`, `sleeves`, `gloves`, `pants`, `boots`, `leg_band`, `capelet`, `vambrace`, `leg_plate`, `cap`, `coif`, `face_mask` | masks in rig coordinates (z, abs x) and by weights: valid for any body on this skeleton. Head masks (`z_brow` 1.715-1.728, face window y < -0.040, ears abs x > 0.058) assume the head | built natively on B (same vertices and weights as B's skin). Head masks: to be checked against the new heads when they are published |
| hanging weights | `hang_w`, the hero scripts' `tab_w`, class `_hung` / `_ride` | pelvis ramp, at most 86 % thigh | one leg weight field for all hanging cloth (`drapefix.py`) |
| which hair a helm hides | coverage of the base file's own hair mesh (bald classes: never) | one hair mesh per class | scalp / jaw / brow zones on `body_head` |
| neck lines | `vneck`, `one_shoulder`, `back_lo`, harness looks with a bare chest (forgebody, wildsoul, soulbinder t1, pactbinder t1) | a male chest | female body: a chest piece that takes the torso over but leaves 6 % or more of the bust uncovered gets a linen binder of its own (`build_set.bust_binder`); per-sex numbers with `K.pick(m=, f=)` |

## Log (continued)
- 23:05 thigh-through-tabard (deferred 11-22) fixed at the source: `drapefix.py` (one leg weight field for all hanging
  cloth), used by `Kit.panel`, by a pass over every finished part in `build_set.py`, by `refit_t4.py`, and by
  `fix_drapes.py` (patches JOINTS/WEIGHTS of existing .glb files in place, nothing else changes; first unpatched version
  kept in `_work/predrape/`). Checked on lampknight t2 / t4 (`Y:\shots\gear\armor\lampknight_thigh0.jpg` before,
  `lampknight_thigh4.jpg` after): the tabard now lies over the lifted thigh; the mail skirt no longer lets the hose through.
  `poke_test.py` got `--behind <m>` and `--where` (its default only counts covers within 3 cm behind a vertex: a whole
  thigh through a tabard was invisible to it).
- 23:10 shell borders: `Kit.edge_ring` + `zclip` put trouser tops and tunic hems exactly at the asked height on every
  body (they used to end at the body's last edge loop: 7 cm of bare back on the hunter t1).
- 23:10 Hunter t1-t3 and Pactbinder t2-t3 build cleanly (preview, test folder; sheets `Y:\shots\gear\armor\hunter_wip.jpg`,
  `hunter_wip3.jpg`, `pactbinder_wip.jpg`). Hunter fixes: t1 waist no longer chewed, t3 coat hem down to 1.0, bracer bands
  measured per ring.
- 22:55 manifest regenerated (version 2: `sex` on every entry, alias entries `arm_<class>_<origsex>_<slot>_<tN>` ->
  the 0.4 files); CHANGE line for CHARGEN appended to CONTRACT.md. Previous manifest: `_work/gear_manifest_armor_before_1128.json`.
- Driver: `./do_class.sh <class> <sex> [--preview]` = builds t1-t3, refits t4, sheets, poke. Log `_work/do_<class>_<sex>.log`.
- 23:14-23:19 (finished) `do_class.sh emberblade f --preview` with the TEST folders (env ASHEN_BASE_DIR /
  ASHEN_ARMOR_DIR). It only writes under `tools/chargen/armor/_work` and `Y:\shots\chargen\armor`. Stop: nothing to
  stop by hand, it ends by itself (about 10 min); each Blender job goes through run_blender.ps1.
- 23:19 the whole flow ran for emberblade on the female TEST body (preview): t1-t3 built, t4 refitted, both sheets,
  poke. Sheets `Y:\shots\chargen\armor\emberblade_f_looks.jpg`, `emberblade_f_poses.jpg` (TEST body, not ART-CHAR's).
  POKE totals t1 200 / t2 333 / t3 564 / t4 1587 / mix 462. Found and fixed from that sheet: a knee strap whose guide ring
  crossed the midline on the closer-set female knees was laid onto the other leg and left unweighted vertices (stretched
  strip in poses) -> `Kit.leg_ring_path` stays on its own side (re-checked with dbg_parts: both straps 12.1 mm clear,
  nothing across x = 0) and `build_set.heal_unweighted`. NOT yet re-checked in a baked build.
- also since 23:10: `binder.py` (linen binder for looks that leave the chest bare, female bodies; t1-t3 and t4 refits),
  automatic decimation to the triangle budget (the 0.5 heads are subdivided), astromancer diadem works without a hair mesh.
  None of these three has run on a real case yet.
- RUNNING since 23:21 (background, my shell): `tools/chargen/armor/dbg_all.sh` = t1-t3 of all 8 classes, no bake, on the
  other-sex TEST bodies; result in `tools/chargen/armor/_work/dbg_all.txt`. Ends by itself (about 8 min).
- Still nothing published by ART-CHAR (no `hero_<class>_<m|f>_base.glb`, no PROGRESS_ARTCHAR.md) as of 23:22.

## To check on the FIRST real body ART-CHAR publishes (none of this has been seen on a real body)
1. `ref_from_meshes`: does the file have `body_*` region meshes with the head inside (`body_head`, ART-CHAR's headlib names
   it so), and do the loose-island drop (eyeballs) and the weld give ONE skin? Log line `ref body ...: N verts`.
2. Carried-skin texture uris (`gearpiece.base_uris`): they assume the importer extracts `<body stem>_<image name>.<ext>`
   next to the body, as for the 0.4 bodies. Open one built piece with `glbjson.py` and compare with the files really
   present in `game/assets/chars` after `import.ps1`. A shared head atlas or external textures would change this.
3. Head masks of `cap` / `coif` / `face_mask` (z_brow 1.715-1.728, face window) and `gearpiece.head_zones` (scalp / jaw /
   brow bands measured from the top of the head): tuned on the stock heads only. Look at every helm close-up.
4. Triangle counts of helm pieces (subdivided head -> auto-decimation in build_set: watch the `decimated to` lines).
5. The binder (`binder.py`): never triggered so far (the emberblade looks cover the chest). First real cases will be
   forgebody / wildsoul / soulbinder t1 / pactbinder t1 on the female bodies, t1-t3 and t4.
6. `refit_t4.py` for an ORIGINAL sex (re-exported body): replaces the 0.4 t4 files after copying them to
   `_work/t4_authoring/`, and imports that copy through a temporary file in game/assets/gear/armor. Not run yet.

## Log (continued)
- 23:29 sweep 1 (`tools/chargen/armor/dbg_all.sh`: t1-t3 of all 8 classes, no bake, other-sex TEST bodies): 17 of 24 builds
  ran, 7 failed. Three causes, all fixed, none re-run yet when this line was written:
  1. MY REGRESSION, also in the plain 0.4 build: `Kit.clear_of_body` got an array where `Kit.panel` is called with one
     gap per station (soulbinder t2, t3; wildsoul t1, t3 crashed in the FIRST build, on their own body). I had only
     tried the edited kit on lampknight, hunter and pactbinder. Fixed (`float(np.min(gap))`).
  2. second build only: `mk._WCACHE` caches host weights by object NAME and the second build reuses the names
     (astromancer t3, a decal on a host: IndexError). Fixed: cache cleared between the two builds.
  3. forgebody t2: the vest's edge lines are absolute x; on the narrower body the ray along Y misses near the neck and
     the guide path got a None. Fixed in `sets_forgebody._front(near=True)` for those two paths (same result on A).
- The binder triggered for the first time: soulbinder f t1 (14 % of the bust bare), forgebody f t3 (27 %). Seen in
  the log only, not rendered yet.
- Sweep 1 also listed native parts sunk into the test bodies (pouches 39-51 mm, emberblade t1 half plate 49 mm,
  wildsoul fur collar 25 mm with 177 verts, thigh straps 15-20 mm). It did not say how the same parts sat on their OWN
  body, so I could not tell a misfit from a part that is embedded by design. `build_set` now records that
  (`nativeA_mm`) and `dbg_parts.py` flags a part WORSE when it sits clearly deeper than on its own body.
- RUNNING since 23:29 (background, my shell): sweep 2, same script. Ends by itself; result `_work/dbg_all.txt`.
- 23:36 sweep 2: all 24 builds run (0 tracebacks), so every look function runs on its own body AND on the test body of
  the other sex with the edited kit (script level, no bake). With the own-body yardstick, 27 parts sat clearly deeper
  in the test body than in their own (`_work/dbg_all_sweep2.txt`). What sweep 1 had made look bad was NOT in that
  list: pouches, the emberblade t1 half plate, the wildsoul fur collar and the couters sit just as deep on their own
  bodies (embedded by design). Real ones:
  - `rope_belt_knot` on EVERY female build (5 classes, 8-37 mm sunk; 7-20 mm clear on their own bodies): the knot's
    ends dropped straight down from the waist rope, through the female lower belly. `Kit.rope` / `Kit.sash` now lay
    the ends along the body (`Kit.off_body`).
  - small things placed from a ring measurement (forgebody bead tag and belt tail, pactbinder pouch, astromancer
    capelet trims and shawl on the male shoulders, hunter cape, lampknight cuisses): 4-15 verts, 5-15 mm. New safety
    net `bodyfit.ease_native`: a natively built part never sits deeper in B than it sat in its own body (small parts
    are shifted whole, larger ones eased). Not applied between the thighs (no room there).
  - boots / shoes on the male test body: 26-36 verts 4 mm "inside" against 4-6: the sole. Under the foot, feet hidden
    by the boots. Left as it is.
- Binder so far (log only, not rendered): soulbinder f t1 14 %, wildsoul f t1 94 %, forgebody f t3 27 % of the bust bare.
- RUNNING since 23:36 (background, my shell): sweep 3, to verify the two changes. Result `_work/dbg_all.txt`.
- 23:37 LEAD INSTRUCTION (follow on resume): sweep 3 is the LAST run on stock test bodies (they differ from ART-CHAR's
  real ones). Then: final-quality hunter t1-t3 and pactbinder t2-t3 for the CURRENT sexes (they ship regardless). Then
  wait for ART-CHAR's first body CHANGE line in CONTRACT.md with a cheap wait (Monitor / until loop), no Blender work
  meanwhile. On the real bodies render the wildsoul t1 linen-binder case once before accepting it.
- 23:43 sweep 3 (the LAST on stock test bodies, per the lead): 24 builds, 0 tracebacks, parts sitting worse than on their
  own body 27 -> 14. The 14: 9 boot soles on the male test body (under the foot, hidden: accepted); wildsoul f t2 thigh
  tie and lampknight m t3 cuisses (between the thighs: left alone on purpose); astromancer m t1 `shawl_drape` (5 verts,
  4.7 mm) and hunter m t3 `cape` (5 verts, 15.7 mm): both shells with a thickness, NOT handled by the safety net.
  Not tuned further on test bodies; re-check these two on the real male bodies.
  The safety net moved 40 parts by 2-27 mm (largest: astromancer capelet trims 27, forgebody bead tag 27, pactbinder
  pouch 16, wildsoul boot top 13, lampknight cuirass 11). Script level only: none of it has been rendered.
  NOT verified by this sweep: that `Kit.rope`'s new knot ends leave the authoring-body builds unchanged (the sweep
  file only keeps flagged lines). Hunter t1 is the only look in the next builds that uses it; it never shipped.
- RUNNING since 23:44 (background, my shell): FINAL-quality `build_set.py` for hunter t1, t2, t3 and pactbinder t2, t3
  (current sexes, plain 0.4 build, writes `game/assets/gear/armor/arm_hunter_<slot>_t1..3.glb` and
  `arm_pactbinder_<slot>_t2..3.glb`: 25 files that did not exist before). Log
  `tools/blender/gear/armor/_work/final_hunter_pactbinder.log`. Ends by itself (about 10 min); each job goes through
  run_blender.ps1. AFTER it: sheets (`do_class.sh hunter f --nobuild --not4`, `do_class.sh pactbinder m --nobuild --not4`),
  `make_manifest.py`, `tools/import.ps1`. Pactbinder t1 and every shipped t4 piece are NOT touched.
- 23:53 FINAL builds done, 25 new files in game/assets/gear/armor: hunter t1-t3 and pactbinder t2-t3 (current sexes).
  No warning, no empty part, no unweighted vertex in the log (`_work/final_hunter_pactbinder.log`). Triangles per full
  look: hunter t1 12077, t2 19078, t3 25283 (over the ~24k guide by 5 %; its chest is 9899, guide ~9k); pactbinder t2
  17198, t3 23075. Manifest regenerated at 23:55: 160 pieces (+160 aliases), 10 bodies. NOT imported yet, sheets not
  looked at yet.
- 23:56 ART-CHAR's first bodies are there (CONTRACT.md, CHANGE 23:45): `hero_emberblade_m_base.glb` and
  `hero_emberblade_f_base.glb`. Read from the files (no Blender): region meshes as expected, `body_head` 10.5k / 11.4k
  triangles with 70 shapes and the eyeballs inside, `brows`, wraps, NO hair / beard node yet; skin images embedded and
  extracted as `hero_emberblade_<sex>_base_skin_{c,n,orm}.jpg`, which is what `gearpiece.base_uris` assumes (check 2 of
  the list above: holds for these two files). ART-CHAR states the m body is vertex-identical to 0.4 except the head and
  that its skin atlas is a new bake, so carried skin must point at the new atlas.
- PLAN for a class's ORIGINAL sex once its sexed body exists: `do_class.sh <class> <origsex>` = the same two-body build,
  written to the 0.4 names (the manifest aliases stay valid). It REPLACES shipped files, so the 0.4 versions are copied
  to `_work/legacy_0.4/` first (binary assets are not in git: that copy is the only way back).
- RUNNING since 23:54 (background, my shell): sheets + poke for hunter f and pactbinder m
  (`do_class.sh ... --nobuild --not4`). Ends by itself.
- 23:59 `tools/import.ps1`: exit 0 in 25 s, no error lines; all 25 new pieces have their `.glb.import`. Hunter t1-t3
  and pactbinder t2-t3 (current sexes) are DONE: built, in the manifest, imported, sheets looked at:
  `Y:\shots\chargen\armor\hunter_f_looks.jpg`, `hunter_f_poses.jpg`, `pactbinder_m_looks.jpg`, `pactbinder_m_poses.jpg`.
  POKE (vertex-poses out): hunter t1 116, t2 254, t3 332 (t4 1096, mix 204); pactbinder t2 202, t3 429 (t1 820,
  t4 150, mix 227). Seen on the sheets: every look fits in rest / attack / run / sprint; long coats turn into a stiff
  bowl in the roll (as the t4 coats do); hunter t3's brass bands still read as loose bangles (weakest piece).
  NOT done: no game run with these pieces (slot 96 unused so far).
- 00:00 first build (no bake) on ART-CHAR's REAL female emberblade body: reference body = one skin, 10482 verts, the two
  eyeballs dropped (check 1 holds); the coif shell on the subdivided head is 5758 triangles (1632 on the stock head),
  helm slot 6790 -> the automatic decimation will act (check 4); fits as on the test body.
- `refit_t4.py` no longer puts a temporary file into game/assets (it made the kept copy's texture uris absolute in a
  temp file under `_work` instead); `do_class.sh` keeps the untouched 0.4 pieces of a class in `_work/legacy_0.4/`
  before an original-sex rebuild replaces them.
- RUNNING since 00:01 (background, my shell): `do_class.sh emberblade f` then `do_class.sh emberblade m`, FINAL quality,
  on ART-CHAR's real bodies. f writes 20 new files `arm_emberblade_f_<slot>_t1..4.glb`. m is the original sex on the
  re-exported body: it first copies the 20 shipped emberblade pieces to `tools/blender/gear/armor/_work/legacy_0.4/`,
  then REPLACES them (t1-t3 rebuilt, t4 refitted from `_work/t4_authoring/`). Logs `_work/do_emberblade_f.log`,
  `_work/do_emberblade_m.log`. Ends by itself (about 20 min). AFTER it: look at the four sheets
  (`Y:\shots\chargen\armor\emberblade_{f,m}_{looks,poses}.jpg`), `make_manifest.py`, `tools/import.ps1`.
  To undo the m rebuild: copy `_work/legacy_0.4/arm_emberblade_*.glb` back over game/assets/gear/armor and import.

## Emberblade on the real bodies: first pass, two faults of mine found, partly repaired (00:36)
- 00:01-00:28 `do_class.sh emberblade f` and `emberblade m` ran to the end (final quality). 20 new f files; the 20
  shipped m files replaced (untouched 0.4 versions: `_work/legacy_0.4/arm_emberblade_*.glb`, 20 files; t4 sources also
  in `_work/t4_authoring/`). Sheets `Y:\shots\chargen\armor\emberblade_{f,m}_{looks,poses}.jpg` exist from this pass.
- The m body is the same as the authoring body except the head (body fit: mean 0.2 mm, max 3.0 mm). That made two
  faults visible that the test bodies could not show:
  1. INSIDE / OUTSIDE TEST. The t4 refit moved chest and pants islands by up to 30 mm on a body that had not changed.
     Cause: the side of the skin was taken from the nearest triangle's normal, which depends on the triangulation at
     concave creases (hero-script quads vs the .glb's triangles gave opposite signs). Fixed: `bodyfit.Surf` takes it
     from interpolated angle-weighted vertex normals; used by the fit, the safety net and the Kit's clearance pass.
     VERIFIED on the m body: refit again -> gloves, pants, boots moved 0 mm, helm 1 mm, chest 3 mm, eased 0.0 mm
     everywhere (was 29.7 / 27.9). The m t4 files in the game folder are these repaired ones.
  2. CLEARANCE PASS ON PLATES. `Kit.clear_of_body` pushed the emberblade t3 cuirass by up to 71 mm (106 verts) on its
     OWN body: its neck rim is tucked centimetres deep under the shoulders on purpose, and I pushed everything that was
     "inside" out by its depth. Fixed: only what lies within 10 mm under the skin is eased, by at most 30 mm (now 19 mm,
     100 verts, on the same cuirass). I had accepted the first-pass sheets without seeing this: the frames do not show
     the cuirass top under the pauldrons.
  3. (smaller) a look's own decimation ratio switched my budget rule off: emberblade t3 helm came out at 8182 (f) /
     7638 (m) triangles against 4368 in 0.4. Fixed in `build_set`, not rebuilt yet.
- STATE OF THE EMBERBLADE FILES IN game/assets/gear/armor RIGHT NOW (not imported by me):
  - m t4 (5): repaired, correct.   - m t1, t2 (10): rebuilt 00:09-00:16; a re-check with dbg shows no part moved by
    fault 1 or 2 on them.           - m t3 (5): chest has the 71 mm cuirass push, helm is over budget: TO REBUILD.
  - f t1, t2, t3 (15) and f t4 (5): built before the fixes: TO REBUILD / REFIT (f t4 has the fault-1 easing).
- Do the hunter / pactbinder pieces shipped at 23:53 have fault 1 or 2? They use no cuirass. Re-check of hunter t2 / t3
  with the fixed kit gives the same clearance lines as their build log (peplum 9 mm / 34 verts, coat_tails 17 mm /
  62 verts), so the pass did the same thing before and after. Pactbinder t2 / t3 logged no easing at all. Not rebuilt.
- 00:32-00:35 ART-CHAR wrote ALL 16 bodies (emberblade's two re-written), with NO CHANGE line yet for that batch. I do
  not build against files that are being published: waiting (cheap wait on CONTRACT.md) for the line, then per class:
  `do_class.sh <class> <sex>` for both sexes, emberblade first (rebuild as listed above).

## All 16 bodies are published and final for geometry (ART-CHAR, CHANGE 00:55)
- No silhouette changed since the first emberblade files; original-sex bodies = 0.4 except the head; new-sex bodies =
  stock other-sex body with the class's bulk (forgebody, wildsoul, lampknight). No hair / beard node in any body.
- ART-CHAR's request: soulbinder_m, wildsoul_m, forgebody_m have a NEW skin-atlas layout, so the carried skin of their
  0.4 pieces needs the new body's UVs. The planned original-sex run does exactly that (carried skin is cut from the
  new body's region meshes). The other five original sexes only need the texture reference, which the same run sets.
- WORK LIST (one `do_class.sh <class> <sex>` each, final quality, sheets + poke; tick here when the sheets were looked at):
  emberblade f [running] m [t3 + sheets running; t1, t2, t4 done] | wildsoul f, m | forgebody f, m | soulbinder f, m |
  pactbinder f, m | astromancer m, f | hunter m, f | lampknight m, f
  then once: `make_manifest.py`, `tools/import.ps1`.
- RUNNING since 00:58 (background, my shell): `do_class.sh emberblade f`; then `build_set.py emberblade t3 --sex m` and
  `do_class.sh emberblade m --nobuild --not4`. Ends by itself (about 20 min). Logs `_work/do_emberblade_{f,m}.log`.
- 01:10 EMBERBLADE DONE on the final bodies, both sexes, with the fixed kit; all four sheets looked at
  (`Y:\shots\chargen\armor\emberblade_{f,m}_{looks,poses}.jpg`): every look fits in rest / attack / run / sprint /
  roll, helms sit on the new heads, no stray strip left (the knee-strap fault is gone in the baked build too), the t3
  helm is back in budget (8460 -> 5224 triangles, both sexes). POKE f: t1 206, t2 327, t3 579, t4 1579, mix 455;
  m: t1 242, t2 297, t3 625, t4 1970, mix 463. Not imported yet. f t4 chest and pants still log "eased 30 mm" (the cap):
  with the fixed side test that is real fitting work on the female torso and hips (0 on the m body), and it looks right
  on the sheet, but verts that needed more than 30 mm stay where the cap left them.
- RUNNING since 01:13 (background, my shell): the QUEUE = `do_class.sh` for wildsoul f, m; forgebody f, m; soulbinder f, m;
  pactbinder f, m; astromancer m, f; hunter m, f; lampknight m, f (in that order, about 3 hours). Progress:
  `tools/blender/gear/armor/_work/queue.log` (one "QUEUE done <class> <sex>" line each); per run `_work/do_<class>_<sex>.log`.
  Original-sex runs first copy that class's shipped pieces to `_work/legacy_0.4/`, then replace them.
  IF THE QUEUE STOPS (shell killed): look at queue.log, re-run `./do_class.sh <class> <sex>` from the first one without
  a "done" line. Then: look at every sheet, `make_manifest.py`, `tools/import.ps1`.

## Two more faults of mine in refit_t4.py, found on the first queue run (wildsoul f), fixed and repaired (01:29)
1. CRASH with the t4 binder. `purge()` removed every image / material without a user after each slot, including the
   hero toolkit's cached scan images; the next `mats.cloth()` (the binder of the t4 chest) hit a removed image. The
   wildsoul f refit stopped after the helm: chest, gloves, pants, boots t4 were MISSING on the first sheets. Fixed:
   only what was created after the hero capture is purged. Re-run: all five written, binder added to the chest
   (49 % of the bust bare), baked into a 256 atlas of its own.
2. EVERY REFITTED t4 PIECE EMBEDDED THE HERO ATLASES (4-8 MB a piece instead of 0.1-1 MB): the exporter names an
   image that came from an external file after the FILE, so my EXTH_ names were gone and nothing was referenced.
   I had written "hero atlases still shared by reference" at 22:40 WITHOUT opening a produced file; the test folder
   embeds on purpose, so the tests could not show it. This had replaced the shipped emberblade and wildsoul t4 files
   (male) with fat ones for about an hour. Fixed in `gearpiece.uri_rule` (an image named like an existing
   `chars/hero_<class>_*.{jpg,png}` is referenced again; two earlier attempts at renaming the images did nothing).
   VERIFIED on the files: re-refitted emberblade m, emberblade f, wildsoul m, wildsoul f; all 50 t4 files in
   game/assets/gear/armor are at or under 1400 kB; `glbjson.py` on the wildsoul f chest shows uris to
   `../../chars/hero_wildsoul_*`, the f body's skin atlas by uri, and only the small binder atlas embedded.
   Both original-sex refits again report 0-3 mm moved and 0.0 mm eased on their unchanged bodies.
- The queue goes on (forgebody f started 01:26) with the fixed scripts. QUEUE so far: wildsoul f 01:19 (sheets to
  re-render: they were made while t4 was missing), wildsoul m 01:26 (20 pieces, 0 errors, 0 warnings;
  POKE t1 200, t2 239, t3 1437, t4 1474, mix 313).
- 01:39 WILDSOUL t1 on the real bodies: the lead's requested render of the linen-binder case is done and ACCEPTED
  (`Y:\shots\chargen\armor\wildsoul_f_chk.jpg`: binder covers the bust on the bare side under the one-shoulder mantle,
  band visible across the back; reads as the same look). Found on it: the feather headband was a ring 2 cm off the bare
  scalp (it was sized round the class's old fixed hair mesh; 0.5 bodies have no hair node). `sets_wildsoul._head_ring`
  now goes round the scalp on a 0.5 body; helm t1 rebuilt for f and m and checked (`wildsoul_{f,m}_chk.jpg`).
  The big wildsoul sheets still show the old headband: re-render both at the end (`do_class.sh wildsoul <sex> --nobuild --not4`).
  Hair in general: a headpiece that does not hide hair cannot fit all 25 hair styles; these sit on the scalp.
- QUEUE: forgebody f done 01:35 (20 pieces, 0 errors, 0 warnings; binder on t3 chest 27 % and on the t4 chest).
- 01:41 sheets LOOKED AT and accepted: wildsoul f (looks + poses), wildsoul m (poses), forgebody f (looks + poses).
  Forgebody f: t1 keeps the body's own chest wrap (the rope harness does not take the torso over), t3 and t4 got the
  binder under the open robe / top; all looks decent, hold in punch / run / roll. POKE forgebody f: t1 201, t2 227,
  t3 160, t4 889, mix 220. Wildsoul t3 pokes most on both sexes (f 1386, m 1437: the feather mantle; not a fit matter).
- 01:42 QUEUE: forgebody m done 01:42 (20 pieces, 0 errors, 0 warnings; POKE t1 142, t2 205, t3 151, t4 714, mix 159).
  Poses sheet looked at and accepted: headband / cap / circlet sit on the new head, and the skin carried by the pieces
  matches the body (this is one of the three classes with the new skin layout: the ember scars sit where they should).
- 01:50 QUEUE: soulbinder f done 01:49 (20 pieces, 0 errors, 0 warnings; binder on the t1 one-shoulder shroud, 7 % bare).
  Looks + poses sheets looked at and accepted. POKE t1 174, t2 460, t3 676, t4 741, mix 454.
- 01:57 QUEUE: soulbinder m done 01:56 (20 pieces, 0 errors, 0 warnings; POKE t1 189, t2 449, t3 660, t4 703, mix 464).
  Poses sheet looked at and accepted (hoods, eye wrap, antler crown on the new head; carried skin matches the body).
  Reviewed so far: emberblade f m, wildsoul f m, forgebody f m, soulbinder f m. Left in the queue: pactbinder f m,
  astromancer m f, hunter m f, lampknight m f.
- 02:06 QUEUE: pactbinder f done 02:05 (20 pieces, 0 errors, 0 warnings, no binder needed: every chest covers the bust).
  Looks + poses sheets looked at and accepted. POKE t1 594, t2 257, t3 292, t4 178, mix 194.
- 02:13 QUEUE: pactbinder m done 02:12 (20 pieces, 0 errors, 0 warnings; POKE t1 842, t2 201, t3 506, t4 153, mix 214).
  Poses sheet looked at and accepted (hood, hat, horned mask collar, circlet on the new head). This replaced the t2 / t3
  I built at 23:53 on the 0.4 body and the 0.4 t1 / t4; all 20 earlier files are in `_work/legacy_0.4/`.
  Reviewed: emberblade, wildsoul, forgebody, soulbinder, pactbinder (both sexes). Left: astromancer m f, hunter m f,
  lampknight m f.

## 2026-11-29 08:15 ALL 16 CLASS-SEX SETS BUILT AND REVIEWED (resumed after an API 503; the queue had finished by itself at 02:54)
- QUEUE results (each: 20 pieces, 0 errors, 0 warnings). POKE = vertex-poses out, t1 / t2 / t3 / t4 / mix:
  astromancer m 342 / 315 / 791 / 574 / 253 | astromancer f 270 / 222 / 643 / 644 / 189
  hunter m 122 / 334 / 409 / 1667 / 248      | hunter f 113 / 261 / 344 / 1050 / 200
  lampknight m 267 / 281 / 965 / 1917 / 574  | lampknight f 182 / 302 / 682 / 1035 / 405
- Sheets looked at (looks + poses for the new sexes, poses for the original sexes; astromancer m both): no breakage,
  nothing fixed. Helms, hoods, hats and coifs sit on the new heads; hunter t3's face mask is fine on the new face;
  the astromancer t4 diadem sits on the bare scalp (bodies have no hair node).
- Manifest regenerated 08:14: 320 pieces (+160 aliases for the original sexes), 24 bodies; REGIONS.md status shows
  5/5 for every class, sex and look. 320 .glb in game/assets/gear/armor, no stray temp file, every t4 at or under 1.4 MB.
- Sheets: `Y:\shots\chargen\armor\<class>_<m|f>_looks.jpg` and `_poses.jpg` (16 x 2), plus `wildsoul_{f,m}_chk.jpg`.
- The 0.4 pieces of every class (before the original-sex rebuilds) are in `tools/blender/gear/armor/_work/legacy_0.4/`,
  the 0.4 t4 sources in `_work/t4_authoring/`.

## LOOSE ENDS (work is paused after the import; nothing is running)
1. Long skirts, coats and robes turn into a stiff bowl in the evade roll (all classes with them; the 0.4 t4 coats did
   the same). The leg weight field fixed the stride; the roll needs more (per-leg split of the hem, or a roll-specific
   weight falloff above the knee).
2. Lampknight t2 (both sexes): in the roll the mail skirt shows through the tabard as dark patches.
3. Wildsoul sheets `wildsoul_{f,m}_looks.jpg` / `_poses.jpg` still show the t1 headband 2 cm off the scalp; the PIECES
   are fixed (see `wildsoul_{f,m}_chk.jpg`). Re-render: `./do_class.sh wildsoul f --nobuild --not4`, same for m.
4. Headpieces that do not hide hair (bands, circlets, diadems, the wildsoul t1 band) sit on the scalp: with long or
   voluminous face-designer hair they will sit inside the hair. Either add `hair` to their hides or accept it.
5. Refitted t4 pieces on the female bodies: emberblade chest and pants hit the 30 mm easing cap; verts that needed more
   stay where the cap left them. Looks right on the sheets; not checked closer.
6. Weakest pieces: hunter t3 brass bracer bands (read as loose bangles); wildsoul t3 (highest poke, about 1400 on both
   sexes, from the look itself: feather mantle); lampknight m t4 (1917) and emberblade m t4 (1970) poke most among t4.
7. Not done by me: no game run with any of these pieces (slot 96 never used). CHARGEN verifies in the game.
8. `fix_drapes.py` was never run on shipped files: not needed any more, every piece was rebuilt or refitted with the
   leg weight field built in.
9. SETS_BRIEF.md still says the shared kit is frozen and does not mention `--sex`, `K.sex`, `K.pick`, `K.fit`; the
   real description is in this file and in REGIONS.md section 0.

## 2026-11-29 08:27 IMPORT LANDED, BUILD OK, WORK PAUSED
- `tools/import.ps1` 08:15-08:23: exit 0, 487 s, no error lines. Verified for all 320 armour pieces that Godot's
  imported copy was made from the file now in the folder (the `source_md5` in `.godot/imported/*.md5` equals the file's
  md5; 14 pieces have a .import older than the .glb only because their rebuild came out byte-identical).
- `tools/check.ps1` (whole project) 08:27: TOTAL errors 0, BUILD OK. I changed no C# file.
- Nothing of mine is running (no Blender, no monitor, no game run). Loose ends: the list above.
