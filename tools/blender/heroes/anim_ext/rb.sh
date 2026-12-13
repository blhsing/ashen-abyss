#!/bin/sh
# rb.sh <script.py> [args...] -> background Blender through the throttled launcher; full log in _work/last_<script>.txt
s="$1"; shift
a=""; for x in "$@"; do a="$a,'$x'"; done
out="Y:/tools/blender/heroes/anim_ext/_work/last_${s%.py}.txt"
powershell -NoProfile -ExecutionPolicy Bypass -Command "& 'Y:/tools/blender/run_blender.ps1' -A @('-b','--factory-startup','--python-exit-code','1','--python','Y:/tools/blender/heroes/anim_ext/$s','--'$a) 2>&1 | Out-File -Encoding utf8 '$out'; exit \$LASTEXITCODE"
code=$?
grep -a -E "WROTE|EXPORTED|slide|SLIDE|FAIL|Error|Traceback|File \"|assert|Exception" "$out" | tail -${RB_TAIL:-60}
echo "rb exit=$code"
