#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
codec=${1:?Use hm or vtm}
case "$codec" in
  hm)
    tag=HM-18.0
    commit=fb4486d5ab5d0cd3b6a71659c7d5eb4509f2a4ce
    repo=https://vcgit.hhi.fraunhofer.de/jvet/HM
    cfg="$root/ta_package/HEVC Reference Encoders/cfg"
    preset=encoder_lowdelay_main10.cfg
    target=TAppEncoder
    ;;
  vtm)
    tag=VTM-24.0
    commit=ca331de230f27e0489df9d2fa6c006e2dcd2ed89
    repo=https://vcgit.hhi.fraunhofer.de/jvet/VVCSoftware_VTM
    cfg="$root/ta_package/VVC Reference Encoders/cfg"
    preset=encoder_lowdelay_vtm.cfg
    target=EncoderApp
    ;;
  *) exit 2 ;;
esac
work="$root/overnight/build/$codec"
out="$root/bundle/results/baselines/$codec"
mkdir -p "$work" "$out"
exec 9>"$work/job.lock"
flock -n 9
exec >> "$root/logs/${codec}_qp37_background.log" 2>&1
note() { printf '[%s] %s\n' "$(date -Is)" "$*"; }
trap 'code=$?; note "$codec exited with code $code"; printf "%s\n" "$code" > "$work/exit_code"' EXIT
printf 'running\n' > "$work/exit_code"
note "Started $tag QP37 workflow (pid $$)"
cd "$root/bundle/input"
sha256sum -c ../experiment/ta/SHA256SUMS

src="$work/source"
if [[ ! -f "$src/CMakeLists.txt" ]]; then
  if ! timeout 90 git clone --depth 1 --branch "$tag" "$repo.git" "$src"; then
    # Fall back to the archive for the exact TA revision.
    archive="$work/$commit.tar.gz"
    repo_name=${repo##*/}
    curl --fail --location --retry 2 --connect-timeout 15 --max-time 150 \
      --output "$archive" "$repo/-/archive/$commit/$repo_name-$commit.tar.gz"
    mkdir -p "$src"
    tar -xzf "$archive" -C "$src" --strip-components=1
    sha256sum "$archive" > "$work/source_archive.sha256"
  fi
fi
if [[ -d "$src/.git" ]]; then
  actual=$(git -C "$src" rev-parse HEAD)
  [[ "$actual" == "$commit" ]] || { note "Expected $commit, got $actual"; exit 1; }
elif [[ ! -s "$work/source_archive.sha256" ]]; then
  note "Missing source provenance"; exit 1
else
  sha256sum -c "$work/source_archive.sha256"
fi
printf '%s\n%s\n' "$repo" "$commit" > "$work/source.txt"
note "Building $tag (two compile jobs)"
cmake -S "$src" -B "$work/cmake" -DCMAKE_BUILD_TYPE=Release
cmake --build "$work/cmake" --target "$target" --parallel 2
encoder=$(find "$src" "$work/cmake" -type f \( -name "$target" -o -name "${target}Static" \) -perm -u+x -print -quit)
[[ -x "$encoder" ]]
printf '%s\n' "$encoder" > "$work/executable.txt"
sha256sum "$encoder" "$cfg/$preset" "$cfg"/TestSeq?.cfg > "$work/binary_and_configs.sha256"

for seq in TestSeq1 TestSeq2 TestSeq3; do
  codec_label=HM
  [[ "$codec" == hm ]] || codec_label=VTM
  stem="$out/${seq}_${codec_label}_LDB_QP37"
  if [[ -s "$stem.done.json" && -s "$stem.bin" && -s "$stem.log" ]] &&
      "$root/.conda-env/bin/python" "$root/overnight/verify_baseline.py" "$stem" --verify; then
    note "Reusing $seq with verified artifacts"
    continue
  fi
  run=$(mktemp -d "$out/${seq}.attempt.XXXXXX")
  cmd=("$encoder" -c "$cfg/$preset" -c "$cfg/$seq.cfg"
       -i "$root/bundle/input/$seq.yuv" -q 37 -b "$run/stream.bin" -o /dev/null)
  printf '%q ' "${cmd[@]}" > "$run/command.sh"
  printf '\n' >> "$run/command.sh"
  note "Encoding $seq QP37, log $run/encoder.log"
  /usr/bin/time -p "${cmd[@]}" > "$run/encoder.log" 2>&1
  "$root/.conda-env/bin/python" "$root/overnight/verify_baseline.py" "$run/encoder" --bin "$run/stream.bin" > "$run/result.json"
  mv -T "$run/stream.bin" "$stem.bin"
  cp "$run/encoder.log" "$stem.log"
  mv -T "$run/result.json" "$stem.done.json"
  note "Completed $seq QP37"
done
note "All three $tag QP37 runs complete"
