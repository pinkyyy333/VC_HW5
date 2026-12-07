#!/usr/bin/env python3
"""Combine TA anchors, QP37 logs, and HyTIP points; draw RD and PCHIP BD-rate."""

import argparse
import csv
import math
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import PchipInterpolator


SEQUENCES = ("TestSeq1", "TestSeq2", "TestSeq3")
CODECS = ("HEVC", "VVC", "HyTIP")
FPS = {"TestSeq1": 50, "TestSeq2": 50, "TestSeq3": 60}
FIELDS = ("sequence", "codec", "encoder", "config", "qp", "fps", "frames",
          "bitrate_kbps", "y_psnr_db")
SUMMARY = re.compile(r"^\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)", re.MULTILINE)


def read_rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def parse_qp37(log, sequence, codec):
    match = SUMMARY.search(log.read_text(errors="replace"))
    if match is None:
        raise ValueError(f"Could not find the encoder summary line in {log}")
    frames, kbps, psnr = match.groups()
    if int(frames) != 120:
        raise ValueError(f"{log}: expected 120 frames, got {frames}")
    return {"sequence": sequence, "codec": codec,
            "encoder": "HM-18.0" if codec == "HEVC" else "VTM-24.0",
            "config": "LDB", "qp": 37, "fps": FPS[sequence], "frames": 120,
            "bitrate_kbps": float(kbps), "y_psnr_db": float(psnr)}


def bd_rate(method, anchor):
    """Average log-rate difference over the shared PSNR interval."""
    def curve(rows):
        points = sorted((float(r["y_psnr_db"]), float(r["bitrate_kbps"])) for r in rows)
        if len(points) != 4 or any(not math.isfinite(x) or not math.isfinite(y) or y <= 0
                                    for x, y in points):
            raise ValueError("Each curve needs four finite, positive RD points")
        quality = np.array([p[0] for p in points])
        if np.any(np.diff(quality) <= 0):
            raise ValueError("PSNR values must be distinct")
        rate = np.array([p[1] for p in points])
        if np.any(np.diff(rate) <= 0):
            raise ValueError("Bitrate must increase with PSNR")
        return quality, PchipInterpolator(quality, np.log(rate), extrapolate=False)

    q_method, f_method = curve(method)
    q_anchor, f_anchor = curve(anchor)
    lo = max(q_method[0], q_anchor[0])
    hi = min(q_method[-1], q_anchor[-1])
    if hi <= lo:
        raise ValueError("No overlapping PSNR range; adjust HyTIP QPs")
    mean_log_delta = ((f_method.antiderivative()(hi) - f_method.antiderivative()(lo)) -
                      (f_anchor.antiderivative()(hi) - f_anchor.antiderivative()(lo))) / (hi - lo)
    return 100 * (math.exp(float(mean_log_delta)) - 1), lo, hi


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ta-reference", required=True, type=Path)
    parser.add_argument("--hytip-points", required=True, type=Path)
    parser.add_argument("--hm-logs", required=True, type=Path)
    parser.add_argument("--vtm-logs", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    all_rows = read_rows(args.ta_reference) + read_rows(args.hytip_points)
    for sequence in SEQUENCES:
        all_rows.append(parse_qp37(args.hm_logs / f"{sequence}_HM_LDB_QP37.log",
                                   sequence, "HEVC"))
        all_rows.append(parse_qp37(args.vtm_logs / f"{sequence}_VTM_LDB_QP37.log",
                                   sequence, "VVC"))

    with (args.output_dir / "all_rd_points.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)

    comparisons = []
    for sequence in SEQUENCES:
        curves = {codec: [r for r in all_rows if r["sequence"] == sequence and r["codec"] == codec]
                  for codec in CODECS}
        for codec, rows in curves.items():
            if len(rows) != 4:
                raise ValueError(f"{sequence}/{codec}: expected four RD points, got {len(rows)}")
        fig, ax = plt.subplots(figsize=(7, 5))
        for codec, rows in curves.items():
            rows = sorted(rows, key=lambda r: float(r["bitrate_kbps"]))
            ax.plot([float(r["bitrate_kbps"]) for r in rows],
                    [float(r["y_psnr_db"]) for r in rows], marker="o", label=codec)
        ax.set_xscale("log")
        ax.set_xlabel("Bitrate (kbps, log scale)")
        ax.set_ylabel("Y-PSNR (dB)")
        ax.set_title(sequence)
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(args.output_dir / f"{sequence}_RD.png", dpi=180)
        plt.close(fig)
        for anchor in ("HEVC", "VVC"):
            bd, lo, hi = bd_rate(curves["HyTIP"], curves[anchor])
            comparisons.append({"sequence": sequence, "method": "HyTIP",
                                "anchor": anchor, "bd_rate_percent": bd,
                                "overlap_y_psnr_min": lo, "overlap_y_psnr_max": hi})
            print(f"{sequence}: HyTIP vs {anchor}: {bd:+.3f}% "
                  f"(overlap {lo:.3f}-{hi:.3f} dB)")
    with (args.output_dir / "bd_rate.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=comparisons[0].keys())
        writer.writeheader()
        writer.writerows(comparisons)


if __name__ == "__main__":
    main()
