#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT/HyTIP"
mkdir -p "$ROOT/results/smoke"
conda run -n hytip-repro --no-capture-output python "$ROOT/experiment/prepare_input.py" \
  --yuv-dir "$ROOT/input" --dataset-root "$ROOT/dataset" --frames 2 --sequences TestSeq3

args=(--cond_motion_coder_conf ./config/Motion.yml
      --residual_coder_conf ./config/Inter.yml
      -n 0 --gpus 1 --iframe_quality 32 --QP 32 --quality_level 5
      --experiment_name HyTIP-smoke --test --gop 2 --test_seq_len 2
      --test_dataset TA --test_seqs TestSeq3 --color_transform BT601
      -data "$ROOT/dataset" --save_dir "$ROOT/results/smoke" --YUV_FILE)

conda run -n hytip-repro --no-capture-output python HyTIP.py "${args[@]}" --compress
conda run -n hytip-repro --no-capture-output python HyTIP.py "${args[@]}" --decompress

encoded="$ROOT/results/smoke/yuv/TestSeq3_BT601.yuv"
decoded="$ROOT/results/smoke/yuv_recon/TestSeq3_BT601.yuv"
cmp "$encoded" "$decoded"
echo 'Smoke test passed: encoded and decoded YUV are byte-identical.'
