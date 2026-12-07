#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
archive=${1:?Pass the path to FinalProject.zip}
mkdir -p "$root/bundle/input"
unzip -n -j "$archive" 'Test Sequences/TestSeq[123].yuv' -d "$root/bundle/input"
(
  cd "$root/bundle/input"
  sha256sum -c ../experiment/ta/SHA256SUMS
)
