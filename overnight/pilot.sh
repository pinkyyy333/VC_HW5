#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
bundle="$root/bundle"
python="$root/.conda-env/bin/python"
pilot="$bundle/results/pilot_round_yuv_12frames"
mkdir -p "$pilot"
exec 9>"$pilot/job.lock"
flock -n 9
exec >> "$root/logs/hytip_pilot_background.log" 2>&1
note() { printf '[%s] %s\n' "$(date -Is)" "$*"; }
trap 'code=$?; note "HyTIP pilot exited with code $code"; printf "%s\n" "$code" > "$pilot/exit_code"' EXIT
printf 'running\n' > "$pilot/exit_code"
export CUDA_VISIBLE_DEVICES="${HYTIP_GPU_UUID:?Set HYTIP_GPU_UUID to a GPU UUID from nvidia-smi -L}"
export CUBLAS_WORKSPACE_CONFIG=:4096:8
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
export PYTHONPATH="$root/checks:$bundle/HyTIP:$bundle/experiment"
export HYTIP_ROUND_YUV=1
frames=12
note "Started GPU pilot workflow (pid $$)"
(
  cd "$bundle/input"
  sha256sum -c ../experiment/ta/SHA256SUMS
)
for (( attempt=1; attempt<=480; attempt++ )); do
  used=$(nvidia-smi -i "$CUDA_VISIBLE_DEVICES" --query-gpu=memory.used --format=csv,noheader,nounits)
  [[ "$used" =~ ^[0-9]+$ ]]
  if (( used < 2048 )); then break; fi
  note "A6000 in use ($used MiB), checking again in one minute"
  sleep 60
done
(( used < 2048 ))
if [[ ! -s "$pilot/smoke_passed" ]]; then
  smoke=$(mktemp -d "$pilot/smoke_attempt.XXXXXX")
  note "Running rounded YUV smoke, output $smoke/run"
  bash "$root/checks/run_smoke.sh" "$smoke/run" > "$smoke/smoke.log" 2>&1
  printf '%s\n' "$smoke/run/verification.json" > "$pilot/smoke_passed"
  note "Rounded YUV smoke passed"
fi
"$python" "$bundle/experiment/prepare_input.py" --yuv-dir "$bundle/input" \
  --dataset-root "$pilot/dataset" --frames "$frames"
cd "$bundle/HyTIP"
for seq in TestSeq1 TestSeq2 TestSeq3; do
  for qp in 0 16 32 48 63; do
    marker="$pilot/${seq}_qp${qp}.done.json"
    if [[ -s "$marker" ]]; then
      note "Reusing completed $seq QP=$qp"
      continue
    fi
    run=$(mktemp -d "$pilot/${seq}_qp${qp}.attempt.XXXXXX")
    note "Starting $seq QP=$qp at $run"
    for mode in compress decompress; do
      cmd=("$python" "$root/checks/run_codec.py"
           --cond_motion_coder_conf config/Motion.yml --residual_coder_conf config/Inter.yml
           -n 0 --gpus 1 --iframe_quality "$qp" --QP "$qp" --quality_level 5
           --experiment_name "${seq}-pilot-${qp}" --test --gop "$frames" --test_seq_len "$frames"
           --test_dataset TA --test_seqs "$seq" --color_transform BT601
           -data "$pilot/dataset" --save_dir "$run" --YUV_FILE --round_yuv "--$mode")
      printf '%q ' "${cmd[@]}" >> "$run/commands.sh"
      printf '\n' >> "$run/commands.sh"
      "${cmd[@]}" > "$run/$mode.log" 2>&1
    done
    "$python" "$root/overnight/measure_pilot.py" "$bundle/input" "$run" "$seq" "$qp" "$frames" > "$run/result.json"
    cp "$run/result.json" "$marker.tmp"
    mv -T "$marker.tmp" "$marker"
    note "Verified $seq QP=$qp"
  done
done
"$python" - "$pilot" <<'PY'
import csv
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
fields = ("sequence", "qp", "frames", "fps", "bitstream_bytes", "bitrate_kbps",
          "mean_frame_y_psnr_db", "pooled_y_psnr_db")
rows = [json.loads(path.read_text()) for path in root.glob("*.done.json")]
assert len(rows) == 15
with (root / "pilot_rd.csv.tmp").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda row: (row["sequence"], row["qp"])))
(root / "pilot_rd.csv.tmp").replace(root / "pilot_rd.csv")
PY
note "All 15 pilot runs complete"
