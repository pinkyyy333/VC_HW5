#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
read -r -a POINTS <<< "${HYTIP_POINTS:-0 21 42 63}"
[ "${#POINTS[@]}" -eq 4 ] || { echo 'HYTIP_POINTS must contain four integer QPs' >&2; exit 1; }
tag=$(IFS=_; echo "${POINTS[*]}")
conda run -n hytip-repro --no-capture-output python "$ROOT/experiment/analyze_rd.py" \
  --ta-reference "$ROOT/experiment/ta/reference_rd_data.csv" \
  --hytip-points "$ROOT/results/hytip_rd_${tag}.csv" \
  --hm-logs "$ROOT/results/baselines/hm" \
  --vtm-logs "$ROOT/results/baselines/vtm" \
  --output-dir "$ROOT/results/analysis_${tag}"
