#!/bin/bash
cd /y/tools/chargen/artchar
PY="/c/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe"
{ 
[ -f _work/bodyuv_female.npz ] || sh ./rb.sh bodyuv.py female astromancer
[ -f _work/headb_f_maps.npz ] || sh ./rb.sh head_tex.py female
"$PY" facepaint.py all f
sh ./rb.sh body_build.py astromancer f --rebake
"$PY" make_specs.py r9_pair
sh ./rb.sh face_sheet.py _work/specs/r9_pair.json
"$PY" sheet_compose.py r9_pair
echo R9TESTDONE
} > _work/r9_test_out.txt 2>&1
