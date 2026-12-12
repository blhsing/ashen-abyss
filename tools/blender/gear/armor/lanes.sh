#!/bin/bash
cd /y/tools/blender/gear/armor
lane() { sx=$1; for c in emberblade astromancer hunter soulbinder wildsoul forgebody lampknight pactbinder; do echo "START $c $sx $(date +%H:%M)" >> _work/lane_$sx.txt; bash round8.sh final $c $sx > _work/final_${c}_$sx.out 2>&1; echo "END $c $sx rc=$? $(date +%H:%M)" >> _work/lane_$sx.txt; done; }
lane m & lane f & wait
echo ALLARMOR > _work/lanes_done.txt
