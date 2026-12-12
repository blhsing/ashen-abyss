#!/usr/bin/env bash
# Git Bash. Every Blender job runs through rb.sh including those in do_class.sh.
# bash round8.sh test | stride | sample | final CLASS SEX | inspect CLASS SEX
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p _work
export RB_TAIL=1200
unset ASHEN_BASE_DIR
mode=${1:-}
case "$mode" in
  test|stride|sample)
    folder=$mode
    if [[ $mode == stride ]]; then folder=test; fi
    export ASHEN_ARMOR_DIR="Y:/tools/blender/gear/armor/_work/r8_$folder"
    mkdir -p "$ASHEN_ARMOR_DIR"
    log="_work/r8_$mode.log" ;;
  final|inspect)
    if [[ -n "${ASHEN_ARMOR_DIR:-}" ]]; then
      echo "Unset ASHEN_ARMOR_DIR for $mode." >&2
      exit 1
    fi
    log="_work/r8_${mode}_${2:?class}_${3:?sex}.log" ;;
  *) echo "Use test, stride, sample, final CLASS SEX or inspect CLASS SEX" >&2; exit 1 ;;
esac
: > "$log"

select_set() {
  cls=$1
  sex=$2
  [[ $sex == f || $sex == m ]]
  [[ -f sets_${cls}.py && -f Y:/game/assets/chars/hero_${cls}_${sex}_base.glb ]] || {
    echo "Missing script or published body for $cls $sex" >&2
    exit 1
  }
}

# rb.sh echoes its exit code. Require a completion line too, since a Python
# exception can leave the launcher exit code at zero.
job() {
  local done=$1 result
  shift
  result=$(./rb.sh "$@" 2>&1)
  printf '%s\n' "$result" | tee -a "$log"
  if [[ $result != *"rb exit=0"* || $result != *"$done"* ||
        $result == *Traceback* || $result == *MISSING* || $result == *"no action"* ||
        $result == *"no clip"* || $result == *"EMPTY PART"* || $result == *UNWEIGHTED* ]]; then
    echo "Check $log and _work/last_* before continuing." >&2
    exit 1
  fi
}

preview() {
  job "SET $cls $1" build_set.py "$cls" "$1" --sex "$sex" --preview --slots "$2"
}

sheet() {
  local tag=$1 poses=$2 cell=$3
  shift 3
  job "sheet " render_gear.py "$cls" "r8_$tag" "$@" --sex "$sex" --poses "$poses" --cell "$cell"
}

probe() {
  local clips=$1
  shift
  job "POKE " poke_test.py "$cls" "$@" --sex "$sex" --clips "$clips" --behind 0.12 --where
}

motion=rollin,rollclose,rollside,rollback,rollout,rollgame
clips='Roll:0.32,0.39,0.45,0.51,0.58;Jog_Fwd_Loop:0.30,0.80;Sprint_Loop:0.30'
case "$mode" in
  test)
    select_set soulbinder f
    preview t3 chest,boots
    probe Roll:0.45 r8test:t3 --compare
    grep -aEq 'SOLES r8test feet_hidden=True visible_skin_verts_below_50mm=0([[:space:]]|$)' "$log" || {
      echo "Unexpected sole skin in the assembled preview. Check $log." >&2
      exit 1
    }
    sheet test roll 1024x1152 t3 ;;
  stride)
    select_set soulbinder f
    for slot in chest boots; do
      [[ -s "$ASHEN_ARMOR_DIR/arm_soulbinder_f_${slot}_t3.glb" ]] || {
        echo "Run bash round8.sh test first." >&2
        exit 1
      }
    done
    probe "$clips" r8stride:t3 --compare
    sheet stride rest,run2,sprint,rollside,rollback,rollgame 640x720 t3 ;;
  sample)
    for sx in f m; do
      select_set lampknight "$sx"
      preview t2 chest,boots
      sheet sample "$motion" 720x810 t2
      probe "$clips" r8mail:t2 --tabard
      select_set hunter "$sx"
      preview t3 chest,gloves,boots
      sheet sample bracer,bracerflex,rollclose,rollback,game,rollgame 720x810 t3
      probe "$clips" r8coat:t3
    done
    select_set astromancer m
    preview t3 chest,boots
    job "t4 refit of" refit_t4.py "$cls" "$sex" --slots chest,pants,helm,boots
    sheet sample "$motion" 720x810 t3 t4
    probe "$clips" r8robe:t3 r8sig:t4 ;;
  final|inspect)
    select_set "$2" "$3"
    if [[ $mode == final ]]; then
      ./do_class.sh "$cls" "$sex"
      summary="_work/do_${cls}_${sex}.log"
      if grep -Ea 'Traceback|Error|MISSING|UNWEIGHTED|EMPTY PART|far-off vertices|rb exit=[^0]' "$summary" ||
         [[ $(grep -ac 'PIECE arm_' "$summary") != 20 || $(grep -ac 'rb exit=0' "$summary") != 7 ||
            $(grep -ac 'POKE ' "$summary") != 5 || $(grep -ac 'sheet ' "$summary") != 2 ]]; then
        echo "Incomplete build. Inspect $summary." >&2
        exit 1
      fi
    fi
    sheet detail game,rollgame,rollclose,rollside,rollback 720x810 t1 t2 t3 t4
    case "$cls" in
      lampknight) probe "$clips" r8mail:t2 --tabard
                  probe "$clips" r8cape:t3 r8sig:t4 ;;
      hunter) sheet arms bracer,bracerflex,close,game 960x1080 t3 'mix:helm=t2,chest=t1,gloves=t3,pants=t2,boots=t4'
              probe "$clips" r8coat:t3 r8sig:t4 ;;
      soulbinder|astromancer|pactbinder) probe "$clips" r8t1:t1 r8t2:t2 r8t3:t3 r8sig:t4 ;;
    esac ;;
esac
