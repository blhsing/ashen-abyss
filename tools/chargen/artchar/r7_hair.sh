#!/bin/sh
cd /y/tools/chargen/artchar
./rb.sh hair_build.py male all > _work/r7_build_m.txt 2>&1
./rb.sh hair_build.py female all > _work/r7_build_f.txt 2>&1
./rb.sh hair_sheet.py male > _work/r7_sheet_m.txt 2>&1
./rb.sh hair_sheet.py female > _work/r7_sheet_f.txt 2>&1
echo ALLDONE > _work/r7_done.txt
