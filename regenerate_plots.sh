#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export MPLBACKEND=Agg
"${HYTIP_PYTHON:-$root/.conda-env/bin/python}" "$root/bundle/experiment/analyze_rd.py" \
  --ta-reference "$root/bundle/experiment/ta/reference_rd_data.csv" \
  --hytip-points "$root/results/hytip_full.csv" \
  --hm-logs "$root/bundle/results/baselines/hm" \
  --vtm-logs "$root/bundle/results/baselines/vtm" \
  --output-dir "${1:-$root/results/regenerated}"
