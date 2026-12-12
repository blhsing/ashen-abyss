#!/bin/sh
# do_class.sh <class> <sex> [--preview] [--nobuild] [--not4]
# Everything for one class and sex (character creation 0.5): t1..t3 built on hero_<class>_<sex>_base.glb, the t4 pieces
# refitted to it, hanging cloth of the t4 pieces put on the leg weight field, the two contact sheets
# (Y:\shots\chargen\armor\<class>_<sex>_looks.jpg / _poses.jpg) and the poke test. Run from this folder (Git Bash).
# For the class's ORIGINAL sex without a sexed body file this is the plain 0.4 build (legacy names).
# Log: _work/do_<class>_<sex>.log (the lines printed here are the summary).
cls="$1"; sex="$2"; shift 2
prev=""; nobuild=""; not4=""
for a in "$@"; do
  case "$a" in --preview) prev="--preview";; --nobuild) nobuild=1;; --not4) not4=1;; esac
done
cd "$(dirname "$0")"
log="_work/do_${cls}_${sex}.log"
: > "$log"
say() { echo "$@" | tee -a "$log"; }
case "$cls" in
  emberblade|soulbinder|wildsoul|forgebody|pactbinder) orig=m;;
  *) orig=f;;
esac
say "== $cls $sex (original sex $orig) $(date +%H:%M)"
# The original sex on a re-exported body: the build REPLACES the shipped 0.4 files (same names). Binary assets are not
# in git, so the first, untouched version of every piece of the class is kept in _work/legacy_0.4/ (only once).
if [ "$sex" = "$orig" ] && [ -z "$ASHEN_ARMOR_DIR" ] && [ -f "Y:/game/assets/chars/hero_${cls}_${sex}_base.glb" ]; then
  mkdir -p _work/legacy_0.4
  n=0
  for f in Y:/game/assets/gear/armor/arm_${cls}_helm_t?.glb Y:/game/assets/gear/armor/arm_${cls}_chest_t?.glb Y:/game/assets/gear/armor/arm_${cls}_gloves_t?.glb Y:/game/assets/gear/armor/arm_${cls}_pants_t?.glb Y:/game/assets/gear/armor/arm_${cls}_boots_t?.glb; do
    [ -f "$f" ] || continue
    b=$(basename "$f")
    if [ ! -f "_work/legacy_0.4/$b" ]; then cp -p "$f" "_work/legacy_0.4/$b" && n=$((n+1)); fi
  done
  say "kept $n untouched 0.4 pieces of $cls in _work/legacy_0.4/ ($(ls _work/legacy_0.4/arm_${cls}_*.glb 2>/dev/null | wc -l) there now)"
fi
if [ -z "$nobuild" ]; then
  for l in t1 t2 t3; do
    ./rb.sh build_set.py "$cls" "$l" --sex "$sex" $prev 2>&1 | grep -a -E "PIECE|SET |fit |eased|moved|binder|drapes|WARNING|EMPTY|UNWEIGHT|Error|Traceback|File \"|rb exit" | cut -c1-260 | tee -a "$log"
  done
fi
if [ -z "$not4" ]; then
  if [ "$sex" != "$orig" ] || [ -f "Y:/game/assets/chars/hero_${cls}_${sex}_base.glb" ] || [ -n "$ASHEN_BASE_DIR" ]; then
    ./rb.sh refit_t4.py "$cls" "$sex" 2>&1 | grep -a -E "PIECE|refit|nothing to do|WARNING|Error|Traceback|File \"|rb exit" | cut -c1-260 | tee -a "$log"
  else
    ./rb.sh fix_drapes.py "$cls" --looks t4 2>&1 | grep -a -E "DRAPES|island|Error|Traceback|rb exit" | cut -c1-200 | tee -a "$log"
  fi
fi
mix="mix:helm=t2,chest=t1,gloves=t3,pants=t2,boots=t4"
./rb.sh render_gear.py "$cls" looks base t1 t2 t3 t4 "$mix" --sex "$sex" --poses rest,restback,idle,atk,run,back 2>&1 | grep -a -E "outfit|sheet|MISSING|Error|Traceback|rb exit" | cut -c1-200 | tee -a "$log"
./rb.sh render_gear.py "$cls" poses t1 t2 t3 t4 "$mix" --sex "$sex" --poses atk2,atk,run2,sprint,roll,close --cell 640x720 2>&1 | grep -a -E "sheet|Error|Traceback|rb exit" | cut -c1-200 | tee -a "$log"
./rb.sh poke_test.py "$cls" t1 t2 t3 t4 "$mix" --sex "$sex" 2>&1 | grep -a -E "POKE|Error|Traceback|rb exit" | cut -c1-200 | tee -a "$log"
say "== done $cls $sex $(date +%H:%M)"
