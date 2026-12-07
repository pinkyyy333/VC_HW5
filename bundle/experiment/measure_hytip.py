#!/usr/bin/env python3
"""Measure one HyTIP point from its real bitstream and reconstructed YUV420."""

import argparse
import csv
import math
from pathlib import Path

import numpy as np


WIDTH, HEIGHT, FRAMES = 1280, 720, 120
Y_SAMPLES = WIDTH * HEIGHT
FRAME_BYTES = Y_SAMPLES * 3 // 2
FPS = {"TestSeq1": 50, "TestSeq2": 50, "TestSeq3": 60}
FIELDS = ("sequence", "codec", "qp", "fps", "frames", "bitrate_kbps", "y_psnr_db")


def measure_y_psnr(reference, reconstruction):
    expected = FRAMES * FRAME_BYTES
    for path in (reference, reconstruction):
        if path.stat().st_size != expected:
            raise ValueError(f"{path}: expected {expected} bytes, found {path.stat().st_size}")
    sse = 0
    with reference.open("rb") as source, reconstruction.open("rb") as decoded:
        for _ in range(FRAMES):
            a = np.frombuffer(source.read(Y_SAMPLES), dtype=np.uint8).astype(np.int32)
            b = np.frombuffer(decoded.read(Y_SAMPLES), dtype=np.uint8).astype(np.int32)
            delta = a - b
            sse += int(np.sum(delta * delta, dtype=np.int64))
            source.seek(FRAME_BYTES - Y_SAMPLES, 1)
            decoded.seek(FRAME_BYTES - Y_SAMPLES, 1)
    if sse == 0:
        return math.inf
    return 10 * math.log10((255**2 * Y_SAMPLES * FRAMES) / sse)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sequence", required=True, choices=tuple(FPS))
    parser.add_argument("--qp", required=True, type=int, choices=range(64))
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--reconstruction", required=True, type=Path)
    parser.add_argument("--bitstream", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    if args.bitstream.stat().st_size <= 0:
        raise ValueError(f"Empty bitstream: {args.bitstream}")
    row = {
        "sequence": args.sequence,
        "codec": "HyTIP",
        "qp": args.qp,
        "fps": FPS[args.sequence],
        "frames": FRAMES,
        "bitrate_kbps": args.bitstream.stat().st_size * 8 * FPS[args.sequence] / FRAMES / 1000,
        "y_psnr_db": measure_y_psnr(args.reference, args.reconstruction),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    old = []
    if args.output.exists():
        with args.output.open(newline="") as stream:
            old = [r for r in csv.DictReader(stream)
                   if (r["sequence"], r["codec"], int(r["qp"])) !=
                   (row["sequence"], row["codec"], row["qp"])]
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(old + [row])
    print(f"{args.sequence} QP={args.qp}: {row['bitrate_kbps']:.3f} kbps, "
          f"Y-PSNR={row['y_psnr_db']:.4f} dB")


if __name__ == "__main__":
    main()
