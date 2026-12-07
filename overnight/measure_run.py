"""Verify the ordered decoded frames and compute one HyTIP RD point."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from check_smoke import luma_sse, stream_frames, summarize
from prepare_input import BYTES_PER_FRAME, HEIGHT, WIDTH

FPS = {"TestSeq1": 50, "TestSeq2": 50, "TestSeq3": 60}


def measure(inputs, output, sequence, qp, frames, gop, fingerprint):
    name = f"{sequence}_BT601"
    bitstream = output / "bin" / f"{name}.bin"
    encoded = output / "yuv" / f"{name}.yuv"
    decoded = output / "yuv_recon" / f"{name}.yuv"
    original = inputs / f"{sequence}.yuv"
    if original.stat().st_size != 120 * BYTES_PER_FRAME:
        raise ValueError("Expected a complete TA input")
    if any(path.stat().st_size != frames * BYTES_PER_FRAME for path in (encoded, decoded)):
        raise ValueError("Reconstruction size does not match frame count")
    headers = stream_frames(bitstream)
    expected = ["NAL_I" if i % gop == 0 else "NAL_P" for i in range(frames)]
    if [h["type"] for h in headers] != expected:
        raise ValueError("Bitstream I/P order or count does not match GOP plan")
    for i, header in enumerate(headers):
        if (header["width"], header["height"], header["qp"]) != (WIDTH, HEIGHT, qp):
            raise ValueError(f"Frame {i+1}: unexpected coded size or QP: {header}")
    suffix = "_FullSeq" if frames == 120 else ""
    for mode in ("enc", "dec"):
        with (output / "report" / f"{sequence}_{mode}{suffix}.csv").open() as log:
            if [r["frame"] for r in csv.DictReader(log)] != [f"frame_{i+1}" for i in range(frames)]:
                raise ValueError(f"Unexpected frame order in {mode} log")
    errors = []
    recon_hash = hashlib.sha256()
    with original.open("rb") as source, encoded.open("rb") as enc, decoded.open("rb") as dec:
        for i in range(frames):
            frame = dec.read(BYTES_PER_FRAME)
            if enc.read(BYTES_PER_FRAME) != frame:
                raise ValueError(f"Encoder and decoder reconstruction differ at frame {i+1}")
            recon_hash.update(frame)
            errors.append(luma_sse(source.read(BYTES_PER_FRAME), frame))
    quality = summarize(errors)
    if not isinstance(quality["mean_frame_y_psnr_db"], float) or not math.isfinite(quality["mean_frame_y_psnr_db"]):
        raise ValueError("Expected finite sequence PSNR")
    stages = {mode: json.loads((output / f"{mode}.log").read_text().splitlines()[-1])
              for mode in ("compress", "decompress")}
    size = bitstream.stat().st_size
    return {
        "sequence": sequence, "qp": qp, "frames": frames, "fps": FPS[sequence], "gop": gop,
        "iframe_indices": [i + 1 for i, kind in enumerate(expected) if kind == "NAL_I"],
        "bitstream_bytes": size, "bitrate_kbps": size * 8 * FPS[sequence] / frames / 1000,
        "bitstream_sha256": hashlib.sha256(bitstream.read_bytes()).hexdigest(),
        "reconstruction_sha256": recon_hash.hexdigest(), "encoded_decoded_yuv_equal": True,
        "protocol_sha256": fingerprint, "attempt": str(output), **quality, **stages,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("sequence", choices=FPS)
    parser.add_argument("qp", type=int)
    parser.add_argument("frames", type=int)
    parser.add_argument("gop", type=int)
    parser.add_argument("fingerprint")
    args = parser.parse_args()
    print(json.dumps(measure(**vars(args)), indent=2))


if __name__ == "__main__":
    main()
