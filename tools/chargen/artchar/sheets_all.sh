#!/bin/sh
# sheets_all.sh [names...]: render + compose the contact sheets (default: all), then the thumbnails and the manifest
PY="/c/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe"
cd /y/tools/chargen/artchar
"$PY" make_specs.py > /dev/null
names="$@"
[ -z "$names" ] && names="defaults defaults_game presets_extra sliders_m_a sliders_m_b sliders_f_a sliders_f_b hair_m hair_f beards brows skin_tones eye_colours overlays_m overlays_f poses thumbs"
for n in $names; do
  ./rb.sh face_sheet.py Y:/tools/chargen/artchar/_work/specs/$n.json | grep -a "frames of sheet\|rror\|Trace\|rb exit" | tail -2
  if [ "$n" = "thumbs" ]; then "$PY" make_thumbs.py; else "$PY" sheet_compose.py $n | tail -1; fi
done
"$PY" make_manifest.py | tail -1
