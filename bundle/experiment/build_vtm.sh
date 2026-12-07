#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
VVC="$ROOT/experiment/ta/VVC"
SRC="$VVC/src/VVCSoftware_VTM"
JOBS=${JOBS:-4}

command -v git >/dev/null || { echo 'git is required' >&2; exit 1; }
command -v cmake >/dev/null || { echo 'cmake is required' >&2; exit 1; }
command -v g++ >/dev/null || { echo 'g++ is required' >&2; exit 1; }
mkdir -p "$VVC/src" "$VVC/bin"
if [ ! -d "$SRC/.git" ]; then
  git clone --depth 1 --branch VTM-24.0 \
    https://vcgit.hhi.fraunhofer.de/jvet/VVCSoftware_VTM.git "$SRC"
fi
cmake -S "$SRC" -B "$VVC/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$VVC/build" --target EncoderAppStatic --parallel "$JOBS"
found=$(find "$VVC" -type f -name EncoderAppStatic -perm -u+x | head -n 1)
[ -n "$found" ] || { echo 'VTM build finished, but EncoderAppStatic was not found' >&2; exit 1; }
cp "$found" "$VVC/bin/EncoderAppStatic"
echo "VTM encoder ready: $VVC/bin/EncoderAppStatic"
