#!/bin/bash
# REU programs the recommended way (Fafa, 26 Dec): no cartridge, 512 KB REU, TSB Neo loaded from the TSB Neo disk with
# its own loader (LOAD"TSB",8 / RUN -> TSB.NEO). IMG VIEWER (2 scenarios), WRITEIMAGES2REU + SHOWIMAGESINREU and tsb_reu
# against TSB Neo's goldens. All 8 machines; MACHINES="pal-stock-stock ..." limits them. Logs: build/matrix/neo_disk/.
cd "$(dirname "$0")/.."
[ -f corpus/tsbneo_260228.d64 ] || { echo "SKIP neo_disk_reu: corpus/tsbneo_260228.d64 missing"; exit 0; }
ALL=${MACHINES:-"pal-stock-stock ntsc-stock-stock pal-jiffy-stock ntsc-jiffy-stock pal-stock-jiffy ntsc-stock-jiffy pal-jiffy-jiffy ntsc-jiffy-jiffy"}
LOGDIR=build/matrix/neo_disk; mkdir -p "$LOGDIR"; fails=0
for m in $ALL; do
  if [[ $m == *jiffy* ]] && { [ ! -f "${JIFFY_KERNAL:-corpus/roms/JiffyDOS_C64/JiffyDOS_C64_6.01.bin}" ] ||
                               [ ! -f "${JIFFY_DOS:-corpus/roms/JiffyDOS_1541/JiffyDOS_1541-II_6.00.bin}" ]; }; then
    echo "$m: SKIP (JiffyDOS ROMs missing)"; continue
  fi
  rest=${m#*-}; mach="--video ${m%%-*} --kernal ${rest%-*} --dos ${rest#*-}"; log=$LOGDIR/$m.log; rc=0
  python3 tools/demo_capture.py check --disk-boot -j "${JOBS:-6}" $mach img_viewer_koala img_viewer_artstudio writeimages2reu > "$log" 2>&1 || rc=1
  python3 tools/demo_capture.py check --disk-boot --scenarios tests/commands.json --golden tests/golden/commands $mach tsb_reu >> "$log" 2>&1 || rc=1
  n=$(grep -c '^PASS ' "$log"); [ "$n" = 4 ] || rc=1
  echo "$m: $n/4 pass"
  [ $rc = 0 ] || { fails=$((fails + 1)); grep -vE '^(PASS|machine)' "$log" | sed 's/^/    /'; }
done
[ $fails = 0 ] && echo "PASS neo_disk_reu" || { echo "FAIL neo_disk_reu ($fails machines)"; exit 1; }
