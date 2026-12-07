#!/usr/bin/env python3
"""Convert the TA's planar 8-bit YUV420 clips to HyTIP's RGB PNG layout.

The BT.601 inverse below matches the coefficient matrix and offsets used by
HyTIP's RGB2YUV_v2 conversion. It deliberately processes one frame at a time.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image


WIDTH = 1280
HEIGHT = 720
FRAMES = 120
SEQUENCES = ("TestSeq1", "TestSeq2", "TestSeq3")
RGB_TO_YUV = np.array(
    [[0.257, 0.504, 0.098],
     [-0.148, -0.291, 0.439],
     [0.439, -0.368, -0.071]],
    dtype=np.float32,
)
YUV_TO_RGB = np.linalg.inv(RGB_TO_YUV)
OFFSETS = np.array([16 / 256, 128 / 256, 128 / 256], dtype=np.float32)
BYTES_PER_FRAME = WIDTH * HEIGHT * 3 // 2


def convert_frame(frame):
    y_size = WIDTH * HEIGHT
    uv_size = y_size // 4
    y = np.frombuffer(frame, dtype=np.uint8, count=y_size).reshape(HEIGHT, WIDTH)
    u = np.frombuffer(frame, dtype=np.uint8, count=uv_size, offset=y_size).reshape(HEIGHT // 2, WIDTH // 2)
    v = np.frombuffer(frame, dtype=np.uint8, count=uv_size, offset=y_size + uv_size).reshape(HEIGHT // 2, WIDTH // 2)
    yuv = np.stack((y, np.repeat(np.repeat(u, 2, 0), 2, 1),
                    np.repeat(np.repeat(v, 2, 0), 2, 1)), axis=-1)
    rgb = (yuv.astype(np.float32) / 255 - OFFSETS) @ YUV_TO_RGB.T
    return np.rint(np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yuv-dir", required=True, type=Path)
    parser.add_argument("--dataset-root", required=True, type=Path)
    parser.add_argument("--frames", type=int, default=FRAMES,
                        help="Use 2 for a quick smoke test; full experiment uses 120")
    parser.add_argument("--sequences", nargs="+", choices=SEQUENCES, default=SEQUENCES)
    args = parser.parse_args()
    if not 1 <= args.frames <= FRAMES:
        parser.error("--frames must be between 1 and 120")

    for seq in args.sequences:
        source = args.yuv_dir / f"{seq}.yuv"
        expected = FRAMES * BYTES_PER_FRAME
        if source.stat().st_size != expected:
            raise ValueError(f"{source}: expected {expected} bytes for 120 YUV420 frames")
        target = args.dataset_root / "TA" / seq
        target.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as stream:
            for index in range(1, args.frames + 1):
                frame = stream.read(BYTES_PER_FRAME)
                if len(frame) != BYTES_PER_FRAME:
                    raise EOFError(f"{source}: incomplete frame {index}")
                Image.fromarray(convert_frame(frame), mode="RGB").save(
                    target / f"frame_{index}.png"
                )
        print(f"{seq}: wrote {args.frames} RGB PNG frames to {target}")


if __name__ == "__main__":
    main()
