"""Benchmark manim-turbo against stock Manim on the same scene file, on this machine.

    python bench/run.py [--quality m] [--file bench/explainer.py] [--out bench/results]

Everything runs in a fresh temporary folder with a fresh cache, one run at a time:

  warm-up         python -m manim -q<q> -a file.py, untimed, into its own folder (see below)
  stock cold      python -m manim -q<q> -a file.py            (one process, Manim's own caching on)
  stock re-run    the same command again                     (Manim's partial-movie cache)
  stock all       the same with --disable_caching            (re-render everything, warm LaTeX)
  turbo cold      manim-turbo render file.py                 (empty cache)
  turbo --all     manim-turbo render file.py --all           (re-render everything, warm cache)
  turbo no-op     manim-turbo render file.py                 (nothing changed)
  stock edit      change one line in the last scene, re-run stock
  turbo edit      the same edit, re-run manim-turbo

Then every scene's frames are decoded from both renders and compared (MD5 of each frame's pixels).

Why the warm-up: on a fresh Windows Server image, Pango's first layout of a string on the machine
can place glyph points up to ~2e-4 units differently from every later layout (the text SVG itself
differs, before Manim or manim-turbo touch it). Stock Manim then caches that first SVG in its
media folder and reuses it, so without a warm-up the stock baseline would not even match a second
stock render. The warm-up render is also compared, to report whether stock reproduces itself.
Writes <out>/<machine>.json and <out>/<machine>.md, and the GitHub step summary when in CI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

RES = {"l": "480p15", "m": "720p30", "h": "1080p60"}


def machine():
    info = {"os": f"{platform.system()} {platform.release()}", "arch": platform.machine(),
            "cpus": os.cpu_count(), "python": platform.python_version()}
    cpu = platform.processor()
    try:
        if sys.platform == "darwin":
            cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
            mem = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout)
            info["ram_gb"] = round(mem / 2 ** 30)
        elif os.name == "nt":
            import ctypes
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                cpu = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()

            class S(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("m", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
            s = S()
            s.l = ctypes.sizeof(S)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            info["ram_gb"] = round(s.a / 2 ** 30)
        else:
            with open("/proc/cpuinfo") as f:
                cpu = next((l.split(":", 1)[1].strip() for l in f if l.startswith("model name")), cpu)
            with open("/proc/meminfo") as f:
                info["ram_gb"] = round(int(f.readline().split()[1]) / 2 ** 20)
    except Exception:
        pass
    info["cpu"] = cpu or "unknown"
    import manim
    info["manim"] = manim.__version__
    return info


def timed(cmd, cwd, env, log):
    t = time.perf_counter()
    with open(log, "a", encoding="utf-8") as f:
        f.write("\n$ " + " ".join(cmd) + "\n")
        f.flush()
        code = subprocess.call(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
    dt = time.perf_counter() - t
    if code:
        sys.exit(f"bench: command failed ({code}): {' '.join(cmd)}  (log: {log})")
    return round(dt, 2)


def frame_hashes(path):
    import av
    out = []
    with av.open(path) as c:
        for fr in c.decode(video=0):
            out.append(hashlib.md5(fr.to_ndarray(format="rgb24").tobytes()).hexdigest())
    return out


def scenes_of(src):
    return re.findall(r"^class (\w+)\(", open(src, encoding="utf-8").read(), flags=re.M)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", "-q", default="m", choices=list(RES))
    ap.add_argument("--file", default=os.path.join(here, "explainer.py"))
    ap.add_argument("--out", default=os.path.join(here, "results"))
    ap.add_argument("--name", help="label for this machine (default: os-arch)")
    a = ap.parse_args()

    info = machine()
    name = a.name or f"{platform.system()}-{platform.machine()}-{os.path.splitext(os.path.basename(a.file))[0]}".lower()
    work = os.path.realpath(tempfile.mkdtemp(prefix="turbo-bench-"))  # no 8.3 "~": LaTeX breaks on it
    stem = os.path.splitext(os.path.basename(a.file))[0]
    src = os.path.join(work, stem + ".py")
    shutil.copy(a.file, src)
    log = os.path.join(work, "bench.log")
    env = {**os.environ, "MANIM_TURBO_HOME": os.path.join(work, "turbo-home"), "PYTHONWARNINGS": "ignore"}
    py, q = sys.executable, a.quality
    stock = [py, "-m", "manim", "render", f"-q{q}", "-a", "--media_dir", os.path.join(work, "stock"), src]
    turbo = [py, "-m", "manim_turbo", "render", src, "-q", q, "-o", os.path.join(work, "turbo.mp4")]

    t = {}
    print(f"bench: {info['cpu']}, {info['cpus']} CPUs, {info.get('ram_gb', '?')} GB, {info['os']}  ->  {work}", flush=True)
    warm = [py, "-m", "manim", "render", f"-q{q}", "-a", "--disable_caching", "--media_dir", os.path.join(work, "warmup"), src]
    timed(warm, work, env, log)
    t["stock_cold"] = timed(stock, work, env, log)
    t["stock_rerun"] = timed(stock, work, env, log)
    t["stock_all"] = timed(stock[:4] + ["--disable_caching"] + stock[4:], work, env, log)
    t["turbo_cold"] = timed(turbo, work, env, log)
    t["turbo_all"] = timed(turbo + ["--all"], work, env, log)
    t["turbo_noop"] = timed(turbo, work, env, log)

    # Same pixels? Compare every scene's frames.
    names = scenes_of(src)
    same, stock_same, frames = True, True, 0
    for s in names:
        h1 = frame_hashes(os.path.join(work, "stock", "videos", stem, RES[q], s + ".mp4"))
        h2 = frame_hashes(os.path.join(work, "media", "turbo", stem, q, s + ".mp4"))
        h0 = frame_hashes(os.path.join(work, "warmup", "videos", stem, RES[q], s + ".mp4"))
        frames += len(h1)
        if h1 != h2:
            same = False
            print(f"bench: {s} differs ({len(h1)} vs {len(h2)} frames)", flush=True)
        if h0 != h1:
            stock_same = False
            print(f"bench: {s}: stock Manim does not reproduce itself on this machine (warm-up vs timed run)", flush=True)

    with open(src, encoding="utf-8") as f:
        code = f.read()
    with open(src, "w", encoding="utf-8") as f:
        f.write(code.replace('"Version A"', '"Version B"'))
    t["stock_edit"] = timed(stock, work, env, log)
    t["turbo_edit"] = timed(turbo, work, env, log)

    import av
    with av.open(os.path.join(work, "turbo.mp4")) as c:
        video_s = round(c.duration / 1e6, 1)
    res = {"machine": info, "name": name, "quality": RES[q], "scenes": len(names), "video_s": video_s,
           "frames": frames, "frame_identical": same, "stock_reproducible": stock_same, "seconds": t}
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)

    x = lambda base, new: f"{t[base] / t[new]:.1f}x" if t[new] > 0 else "-"
    md = [f"### {name}: {info['cpu']}, {info['cpus']} logical CPUs, {info.get('ram_gb', '?')} GB RAM",
          f"{info['os']}, Python {info['python']}, Manim {info['manim']}. {len(names)} scenes, "
          f"{video_s} s of video at {RES[q]}, {frames} frames. Frame-identical to stock: **{'yes' if same else 'NO'}**"
          f" (stock vs its own warm-up render: {'identical' if stock_same else 'differs'}).",
          "", "| Run | Stock Manim | manim-turbo | Speed-up |", "|---|---:|---:|---:|",
          f"| First render (cold) | {t['stock_cold']} s | {t['turbo_cold']} s | **{x('stock_cold', 'turbo_cold')}** |",
          f"| Re-render everything (warm caches) | {t['stock_all']} s | {t['turbo_all']} s | **{x('stock_all', 'turbo_all')}** |",
          f"| Run again, nothing changed | {t['stock_rerun']} s | {t['turbo_noop']} s | **{x('stock_rerun', 'turbo_noop')}** |",
          f"| One line changed in one scene | {t['stock_edit']} s | {t['turbo_edit']} s | **{x('stock_edit', 'turbo_edit')}** |",
          ""]
    text = "\n".join(md)
    with open(os.path.join(a.out, name + ".md"), "w", encoding="utf-8") as f:
        f.write(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    shutil.rmtree(work, ignore_errors=True)
    sys.exit(0 if same else 3)


if __name__ == "__main__":
    main()
