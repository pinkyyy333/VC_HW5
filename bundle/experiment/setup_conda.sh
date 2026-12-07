#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
command -v conda >/dev/null || { echo 'conda is required on this workstation' >&2; exit 1; }
CONDA_BASE=$(conda info --base)
# shellcheck disable=SC1091
source "$CONDA_BASE/etc/profile.d/conda.sh"

if conda env list | awk '{print $1}' | grep -qx 'hytip-repro'; then
  echo 'Using existing conda environment: hytip-repro'
else
  conda create -y -n hytip-repro python=3.10.9
fi
conda activate hytip-repro
cd "$ROOT/HyTIP"
bash ./install.sh

# install.sh pulls numpy/pytorch from conda without pinning MKL; on a channel
# that resolves to the newest MKL (2024.1+), PyTorch 2.1.2's bundled libtorch_cpu
# fails to import with "undefined symbol: iJIT_NotifyEvent" (MKL/PyTorch ABI
# break). Pin back to the last known-good MKL for this PyTorch build.
conda install -y mkl==2023.1.0 --solver=classic

# install.sh's own `conda install -y torchinfo` silently fails on channels
# that don't carry it (no `set -e` in install.sh), but torchinfo is a hard
# top-level import in HyTIP.py / HyTIP_SingleRate.py.
python -m pip install torchinfo

python -c 'import torch; from torchvision import transforms; print("torch", torch.__version__, "CUDA", torch.cuda.is_available())'
