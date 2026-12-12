# CHARGEN progress (slot 92)
Started 2026-11-28. Brief: CONTRACT.md §4. No commits/pushes/releases.

## Log
- 2026-11-28: read AGENT_RULES, CONTRACT; surveyed Save/Hero/GearVisual/CharModel/MainMenu/HeroPortrait3D/Audio. No face art yet (game/assets/chars/face absent), no CHANGE lines.
- Mesh census (glb JSON, scripts/glb.ps1): 65-bone UAL skeleton, only `Head`/`neck_01` above the spine -> no face bones, so
  the placeholder morphs are RUNTIME BLEND SHAPES (fm_<key>_<pole>, same names ART-CHAR will ship) made from smooth fields,
  not bone scales. Heads: male bodies 1818 verts, female 1942 (shared topology per sex). Hair styles in today's bodies:
  eb short(486) / fb topknot(486+226) / pb=lk(757) / ws=astro(3084) / hunter(3504) / soulbinder bald; beard eb=ws(608);
  brows m 646, f 912. Texture means: scripts/texmean.ps1 (hardcoded in HeroLook.TexMean).
- NEW files: HeroLook.cs (Sex, FaceData, SaveData.Sex/Face, migration, body file by sex, voice by sex, SexStats),
  FaceManifest.cs (json reader + built-in placeholder set: 31 sliders, 6 hair, 2 beards, 3 brows, 10/8/8 swatches,
  16 class defaults + 7 presets per sex), FaceRig.cs (CharModel partial: CreateHero, PrepareFace, SetFace, morph shapes,
  asset fitting, recolor, overlays), FaceDesigner.cs (designer + FaceDesignerPanel "face"), TownMirror.cs.
- Small edits in others' files: Save.cs (Repair -> HeroLook.Migrate), Hero.cs (NewCharacter sex/face params,
  SexStats.Apply, armour mul), Game.cs (NewGame optional sex/face), GearVisual.cs (BaseBodyId, PrepareFace, armour by sex,
  RecolorGear, TickFace), Player.cs (CreateHero, SetFace on change), HeroPortrait3D.cs (sex/face, own materials),
  AudioMan.cs (VoiceFor), SkillTreeUi.cs (trait line), InventoryUi.cs (體質 rows, 外觀 button), DemoMode.cs (random sex/face),
  Ui.cs (register "face"), char.gdshader (instance recolor/iris idx 6/7, tone_mask, overlay_tex), LevelGen.cs + Populate.cs (mirror POI).
- 22:5x background jobs (bash, own): ui_menu.sh (class select + designer shots, 900 then 1080) -> ui_menu.log;
  fair.sh (dps/ehp harness m1 f1 m2 f2 off) then boss.sh (pilot boss lampknight/emberblade/astromancer frost lv23 m/f) -> fair.log, boss.log, boss.txt.
  Stop: kill the bash task / run.ps1 children I started (never by name). Resume: rerun the script.
- Smoke results: save/migrate/stats 36/36 PASS; morph+colour+perf 238/238 PASS (every slider 0.8-30 mm on all 16 class/sex heads,
  collar seam 0.00 mm, all assets/presets apply); slider SetFace mean/worst see log; body face prep ~50-60 ms once per body (prewarmed on title).
- Designer camera bug (stance idle crouches: head at 1.36 m) fixed: calm Idle_Loop + lens follows the Head bone.
- 23:0x UI run 1 (900): 75 pass / 6 fail (left pane overflowed at 大/特大 with the sex row + caption) -> sex toggle moved over the
  stage (top of the gap), caption folded into the sheet note; plate back to "name · class"; sex-aware name suggestions;
  designer: no weapons in the close-up, softer lights, farther lens, swatch rows fixed. --winsize=WxH added (Game.cs) because
  --win forces 1600x900 (the -EngineArgs --resolution run was really 1600x900 too; the logical layout is 1920x1080 in both).
- CONTRACT.md: CHANGE (face API, manifest schema, node/shape names) + REQUEST CHARGEN->VOICE (file names) appended.
- 23:1x UI rerun: 81/81 PASS at 1600x900 and at a real 1920x1080 window (--winsize). World part 10/10 PASS (sex+face kept,
  world model, inventory portrait, hide-helm, designer panel in town, save, mirror opens designer, face survives gear change).
  Demo: random sexes/faces logged per scene.
- Fair harness (60 s dummy, --samegear, starter, 4 classes x lv10/30/50, two runs per sex): fair_table.txt.
  Male EHP edge 1.040-1.084 (mean 1.062 with armour +6 %); female single-target DPS edge mean 1.050 (median ~1.04), run-to-run
  noise rms 3-4 %; a few combos show bot-rotation threshold effects (astromancer lv30 f x1.53, forgebody lv10 f x0.86) that are
  consistent within a sex. -> male armour 6 % -> 4 % (EHP edge ~1.055) to match the measured DPS edge. Static table now:
  male ehp x1.055, female dps x1.059 (model), power f/m 1.001-1.003.
- 23:3x hair colour reworked (shader instance_index 8 recolor_ref: target colour x (strand brightness / texture mean)^k,
  k 0.6 hair / 0.25 brows+beard, dark gaps floored) - the old ratio blew out contrast (zebra brows). Designer key light specular 0.3.
  Armour-by-sex rule tested (no sex armour files yet -> hidden on a sex body, 0.4 body keeps its own). perf p99 113 µs / slider change.
- Boss checks (boss.sh, frost lv23, seed 4242): see boss.txt. Final full windowed suite + 1080 menu: final.sh -> final.log.
- KNOWN interim look: the other sex uses the class's 0.4 body (e.g. a female emberblade shows the male head with the beard
  painted into the male skin atlas); flagged on the class sheet. Needs ART-CHAR bodies.
- 23:5x FINAL: whole --suite=chargen windowed 366/366 PASS (1600x900), menu part at a real 1920x1080 window 81/81 PASS,
  headless rerun after the last edits 273/275 then 232/232 (forehead poles renamed flat/round to match ART-CHAR's shipped
  fm_forehead_flat/_round on the new hero_emberblade_m/f_base bodies, which already load by sex). Boss checks 6/6 kills
  (boss.txt). Contract answers appended (ART-CHAR asset shapes kept, VOICE HeroLineId gets the sex, ART-ARMOR tokens).
- No background jobs left running. Test saves moved to saves_test_backup/chargen.
## 2026-11-29 real art (lead request)
- Real data live: manifest (37 sliders, 26 hair, 8 beards, 17 brows, 31 overlays, 12/12/12 colours, 32 presets), 16 sex bodies
  with 70 fm_* shapes, assets keep their own shapes, tint masks (skin tone + iris), ART-CHAR thumbnails used for cards.
- Overlays: CPU compositor removed; char.gdshader blends up to 6 layers itself (overlay_tex0..5, overlay_a/b) on a per-hero
  head material (marked "face_overlays", updated in place so portrait/designer copies keep their grade).
- Never bald: an empty/unknown/other-sex asset id or an open colour falls back to the class default preset's
  (CharModel.Effective, ApplyColours); random faces never pick "own"; designer shows 原本 only where the body has a mesh.
- White bands: rims had no shadow. Designer: shadows on all back lights + explicit 4096 shadow atlas, rims moved well
  behind (outline only), spec 0.4; isolated per light with --designer-lights=key,fill,rim,rim2 (_wip/light_*.png). Menu
  stage rims and HeroPortrait3D rim/kick now cast shadows (portrait dims them at 低 where shadows are off).
- Runs: headless 539/539, windowed realshots+faceshots+menu+world 142/142, realshots again 48/48. Shots: ui/real/ (16 designer
  front+side, 16 portraits). Sexed armour: loads for emberblade m/f, astromancer f, hunter f, soulbinder m, wildsoul m/f,
  forgebody m/f, lampknight f, pactbinder m (aliases); hidden (fallback rule) for astromancer m, hunter m, soulbinder f,
  lampknight m, pactbinder f - not delivered yet. Re-check after ART-ARMOR's final import.
## 2026-11-29 follow-ups (lead) and pause
- Sawtooth: hair/beard/brow cut-out materials get a runtime variant of char.gdshader (`CharModel.HairShader`, "char_hair"):
  render_mode depth_prepass_alpha (solid core writes depth, fringe blends), alpha feathered by a 5-tap ~1.5 texel blur +
  smoothstep. Chosen over alpha-to-coverage because the gameplay viewport has no MSAA (TAA/FXAA), where A2C does nothing;
  the blend works at every quality, cost = 4 extra alpha samples on hair pixels. Portrait/designer own copies recognise it.
  Remaining at close-up: the fray SHAPE in ART-CHAR's textures (blocks of equal-length strands) + their textures have
  mipmaps OFF -> REQUEST to ART-CHAR in CONTRACT.md.
- 光頭 card: cards without an ART-CHAR thumbnail are rendered like theirs (neutral head, reference tone, no beard, bare
  shoulders, grey-blue background, 3/4 view, head-and-shoulders framing). Rendered thumbs now use the same stage.
- Sexed armour: new suite part `armour` (all 16 heroes, t1..t4 per slot resolve to own-sex ids; t4/t2 portraits in
  ui/real/armour/). Waiting for ART-ARMOR's import of all 160 new-sex pieces at the time of writing.
- Loose ends: hairline fray shape + mipmaps (ART-CHAR); soulbinder/wildsoul/forgebody m carried skin needs new-atlas UVs
  (ART-ARMOR, per ART-CHAR's note); overlay tab shows sliders only (no thumbnails); eye-colour/overlays never checked on
  low quality settings; HeroPortrait3D rim shadows add two directional shadow maps (measured nothing).
- 08:2x FINAL before pause: ART-ARMOR's 160 new-sex pieces imported; ART-CHAR round 6 already imported (import.ps1 re-run:
  nothing pending). Round-5 shots copied to ui/_round5/. Full windowed --suite=chargen 729/729 PASS (incl. new `armour` part:
  all 16 heroes resolve every slot t1..t4 to own-sex pieces; t4/t2 portraits in ui/real/armour/). Round 6 looks sound in the
  game (crop/swept both sexes, defaults, helm preview): KEPT, not restored. check.ps1 green. Nothing running. PAUSED.
