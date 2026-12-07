#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
bundle="$root/bundle"
python="$root/.conda-env/bin/python"
job="$bundle/results/reproduction"
mkdir -p "$job"
exec 9>"$job/job.lock"
flock -n 9
export TZ=Asia/Taipei
exec >> "$root/logs/hytip_formal_background.log" 2>&1
note() { printf '[%s] %s\n' "$(date -Is)" "$*"; }
trap 'code=$?; note "HyTIP experiment exited with code $code"; printf "%s\n" "$code" > "$job/exit_code"' EXIT
printf 'running\n' > "$job/exit_code"

export CUDA_VISIBLE_DEVICES="${HYTIP_GPU_UUID:?Set HYTIP_GPU_UUID to a GPU UUID from nvidia-smi -L}"
export CUBLAS_WORKSPACE_CONFIG=:4096:8
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
export PYTHONPATH="$root/checks:$bundle/HyTIP:$bundle/experiment"
gpu_ready() {
  local used
  for ((wait_count=0; wait_count<240; wait_count++)); do
    used=$(nvidia-smi -i "$CUDA_VISIBLE_DEVICES" --query-gpu=memory.used --format=csv,noheader,nounits)
    [[ "$used" =~ ^[0-9]+$ ]]
    if (( used < 2048 )); then return; fi
    note "A6000 in use ($used MiB); retry in one minute"
    sleep 60
  done
  return 1
}

note "Validating source inputs and preparing dataset"
cd "$bundle/input"
sha256sum -c ../experiment/ta/SHA256SUMS
cd "$root"
sha256sum bundle/input/*.yuv bundle/HyTIP/models/*.pth.tar \
  bundle/HyTIP/{HyTIP.py,trainer.py,dataloader.py} bundle/HyTIP/config/{Inter,Motion}.yml \
  bundle/experiment/prepare_input.py checks/{run_codec,check_smoke}.py \
  overnight/{formal.sh,measure_run.py} logs/pip-freeze.txt logs/conda-explicit.txt > "$job/protocol.sha256"
fingerprint=$(sha256sum "$job/protocol.sha256" | cut -d ' ' -f 1)
"$python" "$bundle/experiment/prepare_input.py" --yuv-dir "$bundle/input" --dataset-root "$job/dataset"

cd "$bundle/HyTIP"
gop=32
run_point() {
  local stage=$1 seq=$2 qp=$3 frames=$4 run marker mode saved
  mkdir -p "$job/$stage"
  marker="$job/$stage/${seq}_qp${qp}.done.json"
  if [[ -s "$marker" ]]; then
    saved=$("$python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["attempt"])' "$marker")
    if "$python" "$root/overnight/measure_run.py" "$bundle/input" "$saved" "$seq" "$qp" "$frames" "$gop" "$fingerprint" | cmp -s "$marker" -; then
      note "Rechecked cached $stage $seq QP=$qp"
      return
    fi
  fi
  gpu_ready
  run=$(mktemp -d "$job/$stage/${seq}_qp${qp}.attempt.XXXXXX")
  note "Starting $stage $seq QP=$qp ($frames frames): $run"
  local args=(--cond_motion_coder_conf config/Motion.yml --residual_coder_conf config/Inter.yml
              -n 0 --gpus 1 --iframe_quality "$qp" --QP "$qp" --quality_level 5
              --experiment_name "${seq}-${stage}-${qp}" --test --gop "$gop" --test_seq_len "$frames"
              --test_dataset TA --test_seqs "$seq" --color_transform BT601
              -data "$job/dataset" --save_dir "$run" --YUV_FILE --round_yuv)
  if [[ "$frames" == 120 ]]; then args+=(--full_seq); fi
  for mode in compress decompress; do
    local cmd=("$python" "$root/checks/run_codec.py" "${args[@]}" "--$mode")
    printf '%q ' "${cmd[@]}" >> "$run/commands.sh"
    printf '\n' >> "$run/commands.sh"
    "${cmd[@]}" > "$run/$mode.log" 2>&1 || { tail -n 45 "$run/$mode.log"; return 1; }
  done
  "$python" "$root/overnight/measure_run.py" "$bundle/input" "$run" "$seq" "$qp" "$frames" "$gop" "$fingerprint" > "$run/result.json"
  cp "$run/result.json" "$marker.tmp"
  mv -T "$marker.tmp" "$marker"
  note "Verified $stage $seq QP=$qp"
}
for seq in TestSeq1 TestSeq2 TestSeq3; do
  for qp in 0 16 32 48 63; do run_point pilot32 "$seq" "$qp" 32; done
done
note "All 32-frame pilot points verified"
"$python" "$root/overnight/finish_reproduction.py" select "$job"
while read -r seq qp; do run_point full120 "$seq" "$qp" 120; done < "$job/selected_qps.tsv"
"$python" "$root/overnight/finish_reproduction.py" report "$job"
note "Full measurements and report complete"
