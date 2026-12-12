#!/bin/bash
cd /y/tools/chargen/artchar
PY="/c/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe"
rm -f _work/build_all_m.txt _work/build_all_f.txt
[ -f _work/headb_m_maps.npz ] || sh ./rb.sh head_tex.py male
"$PY" facepaint.py all > _work/r9_facepaint.txt 2>&1
sh ./build_all.sh m & sh ./build_all.sh f & wait
sh ./sheets_all.sh defaults thumbs > _work/r9_sheets.txt 2>&1
echo R9FULLDONE > _work/r9_full_done.txt
