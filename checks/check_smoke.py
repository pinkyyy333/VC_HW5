"""Verify two real coded frames and measure luma loss with the existing converter."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import torch

from dataloader import VideoTestData
from prepare_input import BYTES_PER_FRAME, HEIGHT, SEQUENCES, WIDTH, convert_frame
from util.YUV_Transformation import RGB2YUV_v2
from util.stream_helper_SPS import NalType, read_header, read_ip_remaining_segment, read_sps_remaining


Y_SAMPLES = WIDTH * HEIGHT


def psnr(sse, sample_count):
    return 10 * math.log10(255**2 * sample_count / sse) if sse else math.inf


def luma_sse(original, reconstructed):
    y_original = np.frombuffer(original, dtype=np.uint8, count=Y_SAMPLES).astype(np.int32)
    y_reconstructed = np.frombuffer(reconstructed, dtype=np.uint8, count=Y_SAMPLES)
    delta = y_original - y_reconstructed
    return int(np.sum(delta * delta, dtype=np.int64))


def summarize(errors):
    frame_psnr = [psnr(error, Y_SAMPLES) for error in errors]
    return {
        "frame_sse": errors,
        "frame_y_psnr_db": [value if math.isfinite(value) else "inf" for value in frame_psnr],
        "mean_frame_y_psnr_db": sum(frame_psnr) / len(errors) if all(errors) else "inf",
        "pooled_y_psnr_db": psnr(sum(errors), len(errors) * Y_SAMPLES) if any(errors) else "inf",
    }


def stream_frames(path):
    frames = []
    parameters = {}
    segment_counts = {NalType.NAL_I: 1, NalType.NAL_P: 7}
    with path.open("rb") as stream:
        while stream.tell() < path.stat().st_size:
            header = read_header(stream)
            kind, sps_id = header["nal_type"], header["sps_id"]
            if kind == NalType.NAL_SPS:
                parameters[sps_id] = read_sps_remaining(stream, sps_id)
            else:
                read_ip_remaining_segment(stream, segment_counts[kind])
                frames.append({"type": kind.name, **parameters[sps_id]})
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--roundtrip-only", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    source_frames = {}
    roundtrip = {}
    for sequence in SEQUENCES:
        with (args.inputs / f"{sequence}.yuv").open("rb") as stream:
            source_frames[sequence] = [stream.read(BYTES_PER_FRAME) for _ in range(2)]
        errors = {"truncate": [], "round_nearest": []}
        for original in source_frames[sequence]:
            rgb = torch.from_numpy(convert_frame(original)).permute(2, 0, 1)[None].float() / 255
            y = RGB2YUV_v2(rgb)[0, 0] * 255
            errors["truncate"].append(luma_sse(original, y.to(torch.uint8).numpy().tobytes()))
            errors["round_nearest"].append(luma_sse(original, y.round().to(torch.uint8).numpy().tobytes()))
        roundtrip[sequence] = {key: summarize(values) for key, values in errors.items()}
    dataset = VideoTestData(args.output / "dataset", sequence=["TA"], GOP=32,
                            test_seq_len=120, use_seqs=["TestSeq3"], full_seq=True)
    assert [entry[2:] for entry in dataset.gop_list] == [[1, 33], [33, 65], [65, 97], [97, 121]]
    result = {"roundtrip_first_two_frames": roundtrip, "full_sequence_gop_plan": dataset.gop_list}
    if args.roundtrip_only:
        print(json.dumps(result, indent=2))
        return

    stem = "TestSeq3_BT601"
    bitstream = args.output / "bin" / f"{stem}.bin"
    encoded = (args.output / "yuv" / f"{stem}.yuv").read_bytes()
    decoded = (args.output / "yuv_recon" / f"{stem}.yuv").read_bytes()
    assert len(encoded) == len(decoded) == 2 * BYTES_PER_FRAME
    assert encoded == decoded
    assert bitstream.stat().st_size > 0
    frames = stream_frames(bitstream)
    assert [frame["type"] for frame in frames] == ["NAL_I", "NAL_P"]
    for mode in ("enc", "dec"):
        with (args.output / "report" / f"TestSeq3_{mode}.csv").open() as report:
            assert [row["frame"] for row in csv.DictReader(report)] == ["frame_1", "frame_2"]
    errors = [luma_sse(original, decoded[i * BYTES_PER_FRAME:(i + 1) * BYTES_PER_FRAME])
              for i, original in enumerate(source_frames["TestSeq3"])]
    assert all(errors)
    result.update({
        "encoded_decoded_yuv_equal": True,
        "reconstruction_sha256": hashlib.sha256(decoded).hexdigest(),
        "bitstream_bytes": bitstream.stat().st_size,
        "bitrate_kbps": bitstream.stat().st_size * 8 * 60 / 2 / 1000,
        "bitstream_frames": frames,
        "decoded_luma": summarize(errors),
    })
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
