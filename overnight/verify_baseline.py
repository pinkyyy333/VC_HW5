"""Check a QP37 encoder summary, bitstream, and saved completion marker."""

import argparse
import hashlib
import json
import re
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stem", type=Path)
    parser.add_argument("--bin", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    log = Path(str(args.stem) + ".log")
    stream = args.bin or Path(str(args.stem) + ".bin")
    summary = re.findall(r"^\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)",
                         log.read_text(errors="replace"), re.MULTILINE)
    if len(summary) != 1 or int(summary[0][0]) != 120:
        raise ValueError(f"Expected one 120-frame summary in {log}, got {summary}")
    frames, bitrate, psnr = summary[0]
    size = stream.stat().st_size
    if size <= 0 or min(float(bitrate), float(psnr)) <= 0:
        raise ValueError(f"Nonpositive result in {stream} or {log}")
    result = {
        "frames": int(frames), "bitrate_kbps": float(bitrate), "y_psnr_db": float(psnr),
        "bitstream_bytes": size, "bitstream_sha256": hashlib.sha256(stream.read_bytes()).hexdigest(),
        "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest(),
    }
    if args.verify:
        if result != json.loads(Path(str(args.stem) + ".done.json").read_text()):
            raise ValueError(f"Artifacts changed for {args.stem}")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
