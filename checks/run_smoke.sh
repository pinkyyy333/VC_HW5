#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
bundle="$root/bundle"
python="$root/.conda-env/bin/python"
export CUDA_VISIBLE_DEVICES="${HYTIP_GPU_UUID:?Set HYTIP_GPU_UUID to a GPU UUID from nvidia-smi -L}"
export CUBLAS_WORKSPACE_CONFIG=:4096:8
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
export PYTHONPATH="$bundle/HyTIP:$bundle/experiment"

out=${1:?Pass an absolute path for a new smoke output directory}
[[ "$out" == /* ]]
mkdir -p "$(dirname "$out")"
mkdir "$out"
(
  cd "$bundle/input"
  sha256sum -c ../experiment/ta/SHA256SUMS
) > "$out/input_validation.log"
"$python" "$bundle/experiment/prepare_input.py" --yuv-dir "$bundle/input" \
  --dataset-root "$out/dataset" --frames 2 --sequences TestSeq3 > "$out/prepare.log"

cd "$bundle/HyTIP"
args=(--cond_motion_coder_conf config/Motion.yml --residual_coder_conf config/Inter.yml
      -n 0 --gpus 1 --iframe_quality 32 --QP 32 --quality_level 5
      --experiment_name HyTIP-smoke --test --gop 2 --test_seq_len 2
      --test_dataset TA --test_seqs TestSeq3 --color_transform BT601
      -data "$out/dataset" --save_dir "$out" --YUV_FILE)
if [[ ${HYTIP_ROUND_YUV:-0} == 1 ]]; then args+=(--round_yuv); fi
for mode in compress decompress; do
  cmd=("$python" "$root/checks/run_codec.py" "${args[@]}" "--$mode")
  printf '%q ' "${cmd[@]}" >> "$out/commands.sh"
  printf '\n' >> "$out/commands.sh"
  "${cmd[@]}" > "$out/$mode.log" 2>&1
done
cmp "$out/yuv/TestSeq3_BT601.yuv" "$out/yuv_recon/TestSeq3_BT601.yuv"
"$python" "$root/checks/check_smoke.py" "$bundle/input" "$out" > "$out/verification.json"
cat "$out/verification.json"
