#!/usr/bin/env bash
# Rebuild blendB's weapons (GLB + preview.png + preview_side.png + bake/ PNGs) under LoadGuard.
#   bash build_blendB.sh                 # all six
#   bash build_blendB.sh enra_bracer     # one (script name without .py)
# Append "fast" as the 2nd argument for a quick un-baked preview (no GLB written).
cd "$(dirname "$0")"
OUTROOT=../../weapons
declare -A ID=( [raijin_katana]=prop_raijin_katana [hayate_nodachi]=prop_hayate_nodachi
                [hayate_shuriken_v3]=prop_hayate_shuriken_v3 [enra_chainblade]=prop_enra_chainblade
                [enra_bracer]=prop_enra_bracer [tomoe_blade]=prop_tomoe_blade )
list=${1:-"raijin_katana hayate_nodachi hayate_shuriken_v3 enra_chainblade enra_bracer tomoe_blade"}
for s in $list; do
  p=${ID[$s]}; d="$OUTROOT/$p"; mkdir -p "$d"
  echo "== $p"
  ~/.loadguard/lg.exe run --slot blendB --mem 6G --cpu 40 --wait 3600 -- \
    blender -b --factory-startup -P "$s.py" -- "$d/$p.glb" "$d/preview.png" "$d/preview_side.png" $2 2>&1 |
    grep -E "TRIS|BBOX|UVCOVER|EXPORTED|Error|Traceback"
done
