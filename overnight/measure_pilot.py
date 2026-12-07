"""Validate a short HyTIP encode/decode and measure the actual RD point."""

import argparse
import csv
import json
from pathlib import Path

from check_smoke import luma_sse, stream_frames, summarize
from prepare_input import BYTES_PER_FRAME

FPS = {"TestSeq1": 50, "TestSeq2": 50, "TestSeq3": 60}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("sequence", choices=FPS)
    parser.add_argument("qp", type=int)
    parser.add_argument("frames", type=int)
    args = parser.parse_args()

    name = f"{args.sequence}_BT601"
    bitstream = args.output / "bin" / f"{name}.bin"
    encoded = args.output / "yuv" / f"{name}.yuv"
    decoded = args.output / "yuv_recon" / f"{name}.yuv"
    expected_size = args.frames * BYTES_PER_FRAME
    if encoded.stat().st_size != expected_size or decoded.stat().st_size != expected_size:
        raise ValueError("Reconstruction size does not match the requested frame count")
    header_frames = stream_frames(bitstream)
    if [f["type"] for f in header_frames] != ["NAL_I"] + ["NAL_P"] * (args.frames - 1):
        raise ValueError("Expected exactly one I-frame followed by P-frames")
    for mode in ("enc", "dec"):
        with (args.output / "report" / f"{args.sequence}_{mode}.csv").open() as log:
            if [r["frame"] for r in csv.DictReader(log)] != [f"frame_{i+1}" for i in range(args.frames)]:
                raise ValueError(f"Unexpected frame order in {mode} log")

    errors = []
    with (args.inputs / f"{args.sequence}.yuv").open("rb") as original, \
            encoded.open("rb") as encoder, decoded.open("rb") as decoder:
        for index in range(args.frames):
            enc = encoder.read(BYTES_PER_FRAME)
            dec = decoder.read(BYTES_PER_FRAME)
            if enc != dec:
                raise ValueError(f"Encoder and decoder reconstruction differ at frame {index+1}")
            errors.append(luma_sse(original.read(BYTES_PER_FRAME), dec))

    timings = {}
    for mode in ("compress", "decompress"):
        timings[mode] = json.loads((args.output / f"{mode}.log").read_text().splitlines()[-1])
    print(json.dumps({
        "sequence": args.sequence, "qp": args.qp, "frames": args.frames, "fps": FPS[args.sequence],
        "bitstream_bytes": bitstream.stat().st_size,
        "bitrate_kbps": bitstream.stat().st_size * 8 * FPS[args.sequence] / args.frames / 1000,
        "encoded_decoded_yuv_equal": True, **summarize(errors), **timings,
    }, indent=2))


if __name__ == "__main__":
    main()
