#!/bin/sh
# it.sh <tag> [bake] [extra head_render args]: one look-dev round of the two heads: (re-bake maps,) paint, render
#   -> shots/chargen/_wip/hr_<kind>_<tag>.jpg
PY="/c/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe"
cd /y/tools/chargen/artchar
tag="$1"
if [ "$2" = "bake" ]; then
  (./rb.sh head_tex.py male > _work/o_m.txt 2>&1 &)
  ./rb.sh head_tex.py female | grep -a "saved\|rror\|Trace"
  sleep 4
  while ! grep -q "rb exit" _work/o_m.txt; do sleep 2; done
  grep -a "saved\|rror\|Trace" _work/o_m.txt
fi
"$PY" facepaint.py all | tail -1
(./rb.sh head_render.py male $tag $3 $4 $5 $6 > _work/o_m.txt 2>&1 &)
./rb.sh head_render.py female $tag $3 $4 $5 $6 | tail -4
sleep 2
while ! grep -q "rb exit" _work/o_m.txt; do sleep 2; done
tail -4 _work/o_m.txt
