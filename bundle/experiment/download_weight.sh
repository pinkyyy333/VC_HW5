#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
command -v curl >/dev/null || { echo 'curl is required' >&2; exit 1; }

TARGET="$ROOT/HyTIP/models/PSNR-RGB.pth.tar"
URL='https://github.com/NYCU-MAPL/HyTIP/releases/download/ModelWeights/PSNR-RGB.pth.tar'
mkdir -p "$(dirname "$TARGET")"
if [ -f "$TARGET" ] && [ "$(wc -c < "$TARGET")" -eq 324365046 ]; then
  echo "Existing complete weight: $TARGET"
else
  curl -fL --retry 3 --continue-at - -o "$TARGET" "$URL"
  size=$(wc -c < "$TARGET")
  if [ "$size" -ne 324365046 ]; then
    echo "Unexpected weight size: $size bytes (expected 324365046)" >&2
    exit 1
  fi
  echo "Downloaded PSNR-RGB model: $size bytes"
fi

# advance_model.py's Iframe_Coder (model_name='Intra') loads this DCVC-DC (CVPR 2023)
# intra-frame checkpoint directly; it is not part of HyTIP's own release assets.
# OneDrive blocks non-browser (curl) requests for this file -- even with a
# spoofed User-Agent it serves a login redirect instead of the file -- so this
# cannot be automated here. Download it once with a real browser and drop it in.
INTRA_TARGET="$ROOT/HyTIP/models/cvpr2023_image_psnr.pth.tar"
INTRA_FOLDER_URL='https://1drv.ms/u/s!AozfVVwtWWYoiWdwDhEkZMIfpon5?e=JcGri5'
INTRA_MIN_BYTES=100000000  # real file is ~118 MB; a blocked/login page is a few KB
if [ -s "$INTRA_TARGET" ] && [ "$(wc -c < "$INTRA_TARGET")" -ge "$INTRA_MIN_BYTES" ]; then
  echo "Existing intra-frame weight: $INTRA_TARGET"
else
  {
    echo "Missing or incomplete: $INTRA_TARGET"
    echo "This file can't be fetched with curl (OneDrive blocks non-browser requests)."
    echo "Download it manually, once, with a real browser:"
    echo "  1. Open: $INTRA_FOLDER_URL"
    echo "  2. Select cvpr2023_image_psnr.pth.tar (~118 MB) and download it."
    echo "  3. Copy the downloaded file to: $INTRA_TARGET"
    echo "  4. Re-run this script (or run_smoke.sh / run_full.sh) to continue."
  } >&2
  exit 1
fi
