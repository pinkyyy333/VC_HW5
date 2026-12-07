"""Select four measured QPs per clip, then report the verified 120-frame results."""

import argparse
import csv
import itertools
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from analyze_rd import CODECS, FIELDS, SEQUENCES, bd_rate, parse_qp37

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "bundle"
ANCHORS = ("HEVC", "VVC")
MIN_OVERLAP_DB = 1.0
QUALITY = "mean_frame_y_psnr_db"


def write_rows(path, rows, fields):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def read_results(directory):
    return sorted((json.loads(p.read_text()) for p in directory.glob("*.done.json")),
                  key=lambda row: (row["sequence"], row["qp"]))


def anchors():
    with (BUNDLE / "experiment/ta/reference_rd_data.csv").open() as stream:
        rows = [{**row, "source": "TA reference", "frames": int(row["frames"]),
                 "qp": int(row["qp"]), "fps": int(row["fps"]),
                 "y_psnr_db": float(row["y_psnr_db"]), "bitrate_kbps": float(row["bitrate_kbps"])}
                for row in csv.DictReader(stream)]
    for seq, codec in itertools.product(SEQUENCES, ANCHORS):
        directory, prefix = ("hm", "HM") if codec == "HEVC" else ("vtm", "VTM")
        stem = BUNDLE / f"results/baselines/{directory}/{seq}_{prefix}_LDB_QP37"
        subprocess.run([sys.executable, str(ROOT / "overnight/verify_baseline.py"),
                        str(stem), "--verify"], check=True)
        log = stem.with_suffix(".log")
        elapsed = re.findall(r"^real (\S+)", log.read_text(errors="replace"), re.MULTILINE)
        rows.append({**parse_qp37(log, seq, codec), "source": "measured QP37",
                     "encode_wall_seconds": float(elapsed[-1]),
                     "bitstream_bytes": stem.with_suffix(".bin").stat().st_size,
                     "artifact": str(log.relative_to(ROOT))})
    return rows


def ranges(rows, sequence):
    values = {codec: [r["y_psnr_db"] for r in rows if r["sequence"] == sequence and r["codec"] == codec]
              for codec in ANCHORS}
    return {codec: (min(points), max(points)) for codec, points in values.items() if len(points) == 4}


def overlap(minimum, maximum, anchor):
    return max(0.0, min(maximum, anchor[1]) - max(minimum, anchor[0]))


def record_progress(entry):
    path = ROOT / "PROGRESS.md"
    if entry not in path.read_text():
        with path.open("a") as stream:
            stream.write(f"\n{entry}\n")


def select(job):
    rows = anchors()
    candidates = read_results(job / "pilot32")
    if len(candidates) != 15 or any(p["frames"] != 32 for p in candidates):
        raise ValueError("Expected 15 verified 32-frame pilot points")
    write_rows(job / "pilot32_rd.csv", candidates,
               ("sequence", "qp", "frames", "fps", "bitstream_bytes", "bitrate_kbps",
                QUALITY, "pooled_y_psnr_db", "attempt"))
    selected = []
    details = {}
    for seq in SEQUENCES:
        anchor_ranges = ranges(rows, seq)
        points = [r for r in candidates if r["sequence"] == seq]
        ranked = []
        for group in itertools.combinations(points, 4):
            qualities = [p[QUALITY] for p in group]
            rates = [p["bitrate_kbps"] for p in group]
            if any(a >= b for a,b in zip(qualities, qualities[1:])) or any(a >= b for a,b in zip(rates, rates[1:])):
                continue
            lo, hi = qualities[0], qualities[-1]
            widths = {codec: overlap(lo, hi, band) for codec, band in anchor_ranges.items()}
            coverage = min(width / (anchor_ranges[codec][1] - anchor_ranges[codec][0])
                           for codec, width in widths.items())
            max_gap = max(b - a for a,b in zip(qualities, qualities[1:]))
            ranked.append(((coverage, sum(widths.values()), -max_gap), group, widths))
        if not ranked:
            raise ValueError(f"{seq}: no monotonic four-point choice")
        _, group, widths = max(ranked, key=lambda r:r[0])
        if min(widths.values()) < MIN_OVERLAP_DB:
            raise ValueError(f"{seq}: less than {MIN_OVERLAP_DB} dB pilot overlap: {widths}")
        selected.extend((seq, p["qp"]) for p in group)
        details[seq] = {
            "qps": [p["qp"] for p in group], "pilot_y_psnr_db": [p[QUALITY] for p in group],
            "anchor_y_psnr_ranges_db": anchor_ranges, "pilot_overlap_db": widths,
        }
    (job / "selection.json").write_text(json.dumps({
        "basis": "Monotonic, maximize smallest anchor coverage, then total overlap, then minimize largest gap",
        "minimum_overlap_db": MIN_OVERLAP_DB, "selected": details,
    }, indent=2) + "\n")
    (job / "selected_qps.tsv").write_text("".join(f"{seq}\t{qp}\n" for seq, qp in selected))
    choices = "、".join(f"{seq} {data['qps']}" for seq, data in details.items())
    record_progress(f"- 15/15 組 32 幀 pilot 通過。正式使用 QP：{choices}。詳見 `selection.json`。")
    print(json.dumps(details, indent=2))


def write_analysis(path, points, comparisons):
    lines = [
        "# HyTIP 實驗分析", "",
        "每支影片使用四個經驗證的 120 幀操作點。BD-rate 正值表示達到同等 Y-PSNR 時需要更多碼率，負值表示節省。", "",
        "| 影片 | 比較 | BD-rate | 共同 Y-PSNR (dB) | 覆蓋參考曲線 |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for r in comparisons:
        lines.append(f"| {r['sequence']} | 相對 {r['anchor']} | {r['bd_rate_percent']:+.2f}% | "
                     f"{r['overlap_y_psnr_min']:.2f}–{r['overlap_y_psnr_max']:.2f} | "
                     f"{r['anchor_coverage_percent']:.1f}% |")
    lines += ["", "各片的量測範圍：", ""]
    for seq in SEQUENCES:
        selected = sorted((p for p in points if p["sequence"] == seq), key=lambda p: p["qp"])
        luma = [p[QUALITY] for p in selected]
        rates = [p["bitrate_kbps"] for p in selected]
        lines.append(f"- {seq} 的 QP 為 {', '.join(str(p['qp']) for p in selected)}，"
                     f"範圍 {min(rates):.1f}–{max(rates):.1f} kbps、{min(luma):.2f}–{max(luma):.2f} dB。")
    lower = sum(row["bd_rate_percent"] < 0 for row in comparisons)
    weakest = min(comparisons, key=lambda r: r["anchor_coverage_percent"])
    lines += [
        "", f"六項比較中有 {lower} 項的 HyTIP 平均碼率較低。覆蓋最少的是 "
        f"{weakest['sequence']} 相對 {weakest['anchor']}，因此該 BD-rate 只描述 "
        f"{weakest['overlap_db']:.2f} dB 的共同區間。",
        "", "HyTIP 每部片使用四個 I-frame，HM/VTM LDB 只在首幀使用 I-frame。"
        "HyTIP 的 RGB 編解碼包含 BT.601 往返與量化，HM/VTM 使用內部精度計算 summary。"
        "因此測得的差異包含 GOP、色彩流程與量測精度的影響。",
        "", "時間包含程序初始化、模型載入與輸出。詳見 `timing.csv`。",
    ]
    path.write_text("\n".join(lines) + "\n")


def report(job):
    rows = anchors()
    hy = read_results(job / "full120")
    wanted = {(seq, int(qp)) for seq, qp in (line.split() for line in (job / "selected_qps.tsv").read_text().splitlines())}
    hy = [p for p in hy if (p["sequence"], p["qp"]) in wanted]
    if len(hy) != 12 or any(p["frames"] != 120 or p["iframe_indices"] != [1,33,65,97] for p in hy):
        raise ValueError("Expected all 12 selected, verified 120-frame points")
    for point in hy:
        enc, dec = point["compress"], point["decompress"]
        rows.append({**point, "codec": "HyTIP", "encoder": "HyTIP PSNR-RGB", "config": "BT.601, GOP 32",
                     "source": "measured full sequence", "y_psnr_db": point[QUALITY],
                     "encode_wall_seconds": enc["wall_seconds"], "decode_wall_seconds": dec["wall_seconds"],
                     "encode_peak_allocated_mib": enc["peak_allocated_mib"],
                     "decode_peak_allocated_mib": dec["peak_allocated_mib"],
                     "encode_peak_reserved_mib": enc["peak_reserved_mib"],
                     "decode_peak_reserved_mib": dec["peak_reserved_mib"],
                     "artifact": str(Path(point["attempt"]).relative_to(ROOT))})

    out = job / "report"
    out.mkdir(exist_ok=True)
    fields = FIELDS + ("source", "bitstream_bytes", "pooled_y_psnr_db", "encode_wall_seconds",
                       "decode_wall_seconds", "encode_peak_allocated_mib", "decode_peak_allocated_mib",
                       "encode_peak_reserved_mib", "decode_peak_reserved_mib", "artifact")
    write_rows(out / "results.csv", rows, fields)
    overlap_rows = []
    for seq, codec in itertools.product(SEQUENCES, ANCHORS):
        method = [r for r in rows if r["sequence"] == seq and r["codec"] == "HyTIP"]
        anchor = [r for r in rows if r["sequence"] == seq and r["codec"] == codec]
        bd, lo, hi = bd_rate(method, anchor)
        if hi - lo < MIN_OVERLAP_DB or not math.isfinite(bd):
            raise ValueError(f"{seq}/{codec}: insufficient formal overlap, {hi-lo:.3f} dB")
        anchor_span = max(r["y_psnr_db"] for r in anchor) - min(r["y_psnr_db"] for r in anchor)
        overlap_rows.append({
            "sequence": seq, "method": "HyTIP", "anchor": codec, "bd_rate_percent": bd,
            "overlap_y_psnr_min": lo, "overlap_y_psnr_max": hi,
            "overlap_db": hi-lo, "anchor_coverage_percent": 100*(hi-lo)/anchor_span,
        })
    hytip_csv = job / "hytip_full.csv"
    write_rows(hytip_csv, [r for r in rows if r["codec"] == "HyTIP"], FIELDS)
    subprocess.run([sys.executable, str(BUNDLE / "experiment/analyze_rd.py"),
                    "--ta-reference", str(BUNDLE / "experiment/ta/reference_rd_data.csv"),
                    "--hytip-points", str(hytip_csv),
                    "--hm-logs", str(BUNDLE / "results/baselines/hm"),
                    "--vtm-logs", str(BUNDLE / "results/baselines/vtm"),
                    "--output-dir", str(out)], check=True)
    write_rows(out / "bd_rate.csv", overlap_rows, tuple(overlap_rows[0]))
    write_rows(out / "timing.csv", [r for r in rows if r["source"] != "TA reference"],
               ("sequence", "codec", "qp", "frames", *fields[12:]))
    write_analysis(out / "analysis.md", hy, overlap_rows)
    record_progress("- 正式 HyTIP 12/12 組通過 120 幀及重建驗證，已產生 36 筆 RD 數據、三張曲線、六筆 PCHIP BD-rate 和時間統計，見 `bundle/results/reproduction/report/`。")
    print(f"Verified {len(rows)} RD points, 3 plots and {len(overlap_rows)} BD-rate rows in {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("select", "report"))
    parser.add_argument("job", type=Path)
    args = parser.parse_args()
    (select if args.stage == "select" else report)(args.job)
