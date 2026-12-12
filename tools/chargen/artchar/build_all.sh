#!/bin/sh
# build_all.sh <lane: m|f> [extra args]: every class body of one sex, one after the other (log: _work/build_all_<lane>.txt)
cd /y/tools/chargen/artchar
lane="$1"; shift
for c in emberblade astromancer hunter soulbinder wildsoul forgebody lampknight pactbinder; do
  echo "=== $c $lane $(date +%H:%M:%S)" >> _work/build_all_$lane.txt
  ./rb.sh body_build.py $c $lane "$@" 2>&1 | grep -a "EXPORTED\|rror\|Trace\|stopped\|neck:\|rb exit" >> _work/build_all_$lane.txt
done
echo "=== done $lane $(date +%H:%M:%S)" >> _work/build_all_$lane.txt
