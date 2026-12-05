"""One render process: install the speed-ups, then run Manim's own CLI unchanged.

Usage: python -m manim_turbo.worker <manim render args...>
If MANIM_TURBO_STATS is set, wall time and peak memory are written there as JSON at exit.
"""
from __future__ import annotations

import json
import os
import sys
import time


def peak_rss_gb() -> float:
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class Counters(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                    (n, ctypes.c_size_t) for n in (
                        "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                        "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                        "PagefileUsage", "PeakPagefileUsage")]
            c = Counters()
            c.cb = ctypes.sizeof(c)
            psapi = ctypes.WinDLL("psapi")
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
            kernel = ctypes.WinDLL("kernel32")
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb)
            return c.PeakWorkingSetSize / 2 ** 30
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak / 2 ** 30 if sys.platform == "darwin" else peak / 2 ** 20  # bytes on macOS, KiB elsewhere
    except Exception:
        return 0.0


def main() -> None:
    start = time.perf_counter()
    from . import fast

    fast.install()
    from manim.__main__ import main as manim_main

    code = 0
    try:
        manim_main(["--hide-splash", "render", *sys.argv[1:]], prog_name="manim", standalone_mode=False)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException:
        import traceback

        traceback.print_exc()
        code = 1
    stats = os.environ.get("MANIM_TURBO_STATS")
    if stats:
        try:
            with open(stats, "w", encoding="utf-8") as f:
                json.dump({"seconds": round(time.perf_counter() - start, 2), "peak_gb": round(peak_rss_gb(), 3)}, f)
        except OSError:
            pass
    sys.stdout.flush()
    sys.exit(code)


if __name__ == "__main__":
    main()
