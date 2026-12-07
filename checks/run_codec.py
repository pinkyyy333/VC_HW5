"""Run the bundle entry point on the selected GPU and report process metrics."""

import json
import runpy
import time

import torch


def main():
    start = time.perf_counter()
    if torch.cuda.device_count() != 1:
        raise RuntimeError("Expected exactly one visible CUDA GPU")
    torch.cuda.reset_peak_memory_stats()

    runpy.run_path("HyTIP.py", run_name="__main__")
    torch.cuda.synchronize()
    print(json.dumps({
        "gpu": torch.cuda.get_device_name(),
        "torch": str(torch.__version__),
        "torch_cuda": torch.version.cuda,
        "wall_seconds": time.perf_counter() - start,
        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 2**20,
    }))


if __name__ == "__main__":
    main()
