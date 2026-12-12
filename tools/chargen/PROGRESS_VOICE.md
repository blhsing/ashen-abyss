# PROGRESS — VOICE agent (chargen 0.5: other-sex hero voices)

Brief: CONTRACT.md §5. Pipeline `Y:\tools\voice_tw\` (VoxCPM2 voice design, CPU). Test slot 97. No commit / push / release.

## 2026-11-28
- `voices.py`: 8 new voices `hero_<class>_<sex>`: emberblade_f, astromancer_m, hunter_m, soulbinder_f, wildsoul_f,
  forgebody_f, lampknight_m, pactbinder_f. Same character and anchor sentence as the counterpart. Pitch ranges: women
  165-250/260, men 90-150. `designs=8`. The original voices keep their ids `hero_<class>`; `HERO_ALIAS` maps
  `hero_<class>_<original sex>` to them, and `voices.ensure` and `profiles.resolve` both use it. No file is renamed.
- `profiles.py`: one polish profile per new voice (the counterpart's room, with the EQ moved to the new register).
- `Y:\game\data\vo_lines.json`: 207 -> 247 lines. 40 new lines `hero_<class>_<sex>_<what>`, same texts and speakers,
  inserted after each counterpart block. Backup: `%LOCALAPPDATA%\AshenAbyssTools\voice_tw\stage\vo_lines.before_sex.json`.
- `Y:\game\src\Dialogue.cs` (an additive change to a shared file):
  - Speakers entries for the 8 profiles and 40 literal `L()` declarations (check_ids.py needs them literal);
  - `DialogueDb.HeroLineId(classKey, sex, what)`;
  - `StoryVoice.Speak` now calls `HeroLineId(..., null, what)`, which gives the same behaviour as before until CHARGEN
    passes the sex;
  - test switch `--hero-voice=m|f`, which forces the sex for hero barks (used for the in-game spot check).
  - check.ps1: BUILD OK. Backup: `...\voice_tw\stage\Dialogue.cs.before_sex`.
- `check_ids.py`: no longer reads `m` / `f` as line kinds, and checks that the sex lines are complete.
- Batch: `Y:\tools\voice_tw\run_sex_voices.ps1` (`gen.py all --voice <v>` per new voice, VT_THREADS 8), started 22:15
  with an idle-priority guard (`idle_guard_audio.ps1`). The pid is in `Y:\tools\voice_tw\RUNNING.txt` while it runs.
  - Run log: `%LOCALAPPDATA%\AshenAbyssTools\voice_tw\logs\sex_voices_run.log`; detail in `gen.log`.
  - Resume: run `run_sex_voices.ps1` again (it is resumable).
- 23:03 batch done: 8 of 8 voices pass the normal audit in their first design round (no rejected round, no exception).
  report.json: 247 ok, 0 failed, 0 missing, drift 0 of 247. Per-voice numbers are in `Y:\tools\voice_tw\RUNNING.txt`
  and the DECISION.md audit table. Only the 40 new .ogg files were written to `game/assets/audio/vo`; import.ps1 run.
- `Dialogue.cs`: under `--hero-voice` only, `HeroLineId` logs `[test] --hero-voice=X: hero bark 'what' → id`. check.ps1 OK.
- In-game check (run.ps1 WITH sound, slot 97, `--pilot-test=campaign:170 --speed=2`):
  - `--new=hunter --hero-voice=m`: `hero_hunter_m_levelup` played; ERR=0 WRN=0; no "has no recording" note
    (log game_20261128_231209.log);
  - `--new=emberblade --hero-voice=f`: `hero_emberblade_f_levelup` played; ERR=0 WRN=0 (log game_20261128_231526.log).
  - slot97.* moved to `saves_test_backup\voice_20261128_slot97.*`.
- Credits (`Y:\credits\voice_tw.md`): 40 voices, 247 lines. README.md has a new section, "Hero voices by sex".
- `manifest_audio.json` was NOT changed: it has never listed voice files. It holds sfx, amb and music only, and is
  written by `tools/audio`. The game loads `vo/<id>.ogg` by path and reads `data/vo_lines.json` for timing.
- Open for CHARGEN: pass the hero's sex to `DialogueDb.HeroLineId` in `StoryVoice.Speak` (see the CHANGE (VOICE) line).
- Nothing of mine is running.
