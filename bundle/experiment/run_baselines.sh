#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
HM=${HM_BIN:-$ROOT/experiment/ta/HEVC/bin/TAppEncoder}
VTM=${VTM_BIN:-$ROOT/experiment/ta/VVC/bin/EncoderAppStatic}
HM_CFG="$ROOT/experiment/ta/HEVC/cfg"
VTM_CFG="$ROOT/experiment/ta/VVC/cfg"
OUT="$ROOT/results/baselines"

[ -x "$HM" ] || { echo "HM encoder missing: $HM" >&2; exit 1; }
[ -x "$VTM" ] || { echo "VTM encoder missing: $VTM" >&2; exit 1; }
mkdir -p "$OUT/hm" "$OUT/vtm"

for seq in TestSeq1 TestSeq2 TestSeq3; do
  raw="$ROOT/input/$seq.yuv"
  [ -f "$raw" ] || { echo "Input missing: $raw" >&2; exit 1; }
  hm_log="$OUT/hm/${seq}_HM_LDB_QP37.log"
  vtm_log="$OUT/vtm/${seq}_VTM_LDB_QP37.log"
  echo "HM-18.0 LDB QP37: $seq"
  "$HM" -c "$HM_CFG/encoder_lowdelay_main10.cfg" -c "$HM_CFG/$seq.cfg" \
    -i "$raw" -q 37 -b "$OUT/hm/${seq}_HM_LDB_QP37.bin" -o '' \
    > "$hm_log" 2>&1 || { tail -n 50 "$hm_log" >&2; exit 1; }
  grep -E '^[[:space:]]*[0-9]+[[:space:]]+a[[:space:]]' "$hm_log" | tail -n 1

  echo "VTM-24.0 LDB QP37: $seq"
  "$VTM" -c "$VTM_CFG/encoder_lowdelay_vtm.cfg" -c "$VTM_CFG/$seq.cfg" \
    -i "$raw" -q 37 -b "$OUT/vtm/${seq}_VTM_LDB_QP37.bin" -o /dev/null \
    > "$vtm_log" 2>&1 || { tail -n 50 "$vtm_log" >&2; exit 1; }
  grep -E '^[[:space:]]*[0-9]+[[:space:]]+a[[:space:]]' "$vtm_log" | tail -n 1
done
