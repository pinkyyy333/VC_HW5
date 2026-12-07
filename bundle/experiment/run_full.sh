#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT/HyTIP"
read -r -a POINTS <<< "${HYTIP_POINTS:-0 21 42 63}"
[ "${#POINTS[@]}" -eq 4 ] || { echo 'HYTIP_POINTS must contain four integer QPs' >&2; exit 1; }
tag=$(IFS=_; echo "${POINTS[*]}")
POINT_CSV="$ROOT/results/hytip_rd_${tag}.csv"
EXPECTED_YUV_BYTES=165888000

conda run -n hytip-repro --no-capture-output python "$ROOT/experiment/prepare_input.py" \
  --yuv-dir "$ROOT/input" --dataset-root "$ROOT/dataset"

for seq in TestSeq1 TestSeq2 TestSeq3; do
  for qp in "${POINTS[@]}"; do
    out="$ROOT/results/full/${seq}_qp${qp}"
    bin="$out/bin/${seq}_BT601.bin"
    recon="$out/yuv/${seq}_BT601.yuv"
    mkdir -p "$out"
    if [ -s "$bin" ] && [ -f "$recon" ] && [ "$(wc -c < "$recon")" -eq "$EXPECTED_YUV_BYTES" ]; then
      echo "Verified outputs exist; skipping $seq QP=$qp"
    else
      echo "Running HyTIP: $seq QP=$qp"
      conda run -n hytip-repro --no-capture-output python HyTIP.py \
        --cond_motion_coder_conf ./config/Motion.yml \
        --residual_coder_conf ./config/Inter.yml \
        -n 0 --gpus 1 --iframe_quality "$qp" --QP "$qp" --quality_level 5 \
        --experiment_name "HyTIP-${seq}-qp${qp}" --test --compress \
        --gop 32 --test_seq_len 120 --full_seq \
        --test_dataset TA --test_seqs "$seq" --color_transform BT601 \
        -data "$ROOT/dataset" --save_dir "$out" --YUV_FILE \
        > "$out/run.log" 2>&1 || { tail -n 50 "$out/run.log" >&2; exit 1; }
    fi
    conda run -n hytip-repro --no-capture-output python "$ROOT/experiment/measure_hytip.py" \
      --sequence "$seq" --qp "$qp" --reference "$ROOT/input/${seq}.yuv" \
      --reconstruction "$recon" --bitstream "$bin" \
      --output "$POINT_CSV"
  done
done

echo "HyTIP raw points: $POINT_CSV"
