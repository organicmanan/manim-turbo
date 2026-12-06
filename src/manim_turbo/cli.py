"""manim-turbo: render every scene of a Manim file in parallel, only the ones that changed, and join them.

  manim-turbo render <file.py> [Scene ...] [-q l|m|h|p|k] [--all] [-o out.mp4] [--jobs N]
                     [--no-fast] [--preset veryfast] [--hook module:function ...]
  manim-turbo list <file.py>
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from importlib.metadata import version

from . import __version__, update
from .join import duration, join
from .paths import cache_dir, home
from .scenes import discover, fingerprints, source_size

QUALITY = {"l": "-ql", "m": "-qm", "h": "-qh", "p": "-qp", "k": "-qk"}
# Peak memory of one worker before it has been measured (GB). Measured peaks replace these.
DEFAULT_GB = {"l": 0.35, "m": 0.45, "h": 0.9, "p": 1.3, "k": 2.2}


# ---------------------------------------------------------------- machine resources

def free_memory_gb() -> float:
    try:
        if os.name == "nt":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ("total", "avail", "tp", "ap", "tv", "av", "ext")]
            s = Status()
            s.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return s.avail / 2 ** 30
        if sys.platform == "darwin":
            # No /proc on macOS: free + inactive + purgeable + speculative pages can be had.
            out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
            page = int(out.split("page size of ")[1].split()[0]) if "page size of " in out else 4096
            pages = {k.strip(): int(v.strip().rstrip(".")) for k, v in
                     (line.split(":", 1) for line in out.splitlines()[1:] if ":" in line)
                     if v.strip().rstrip(".").isdigit()}
            n = sum(pages.get(k, 0) for k in ("Pages free", "Pages inactive", "Pages purgeable", "Pages speculative"))
            return n * page / 2 ** 30
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable"):
                    return int(line.split()[1]) / 2 ** 20
    except Exception:
        pass
    return 8.0


def job_count(requested: int | None, worker_gb: float, todo: int) -> int:
    if requested:
        n = requested
    elif os.environ.get("MANIM_TURBO_JOBS"):
        n = int(os.environ["MANIM_TURBO_JOBS"])
    else:
        cores = os.cpu_count() or 4
        n = min(max(cores - 1, 1), int(free_memory_gb() * 0.85 / worker_gb))
    return max(1, min(n, todo))


class Slots:
    """Machine-wide limit on running workers: one lock file per slot, shared by every manim-turbo run."""

    def __init__(self, n: int):
        self.dir = os.path.join(home(), "slots")
        os.makedirs(self.dir, exist_ok=True)
        self.n = n

    def acquire(self):
        while True:
            for i in range(self.n):
                f = open(os.path.join(self.dir, f"{i}.lock"), "a+b")
                try:
                    if os.name == "nt":
                        import msvcrt
                        f.seek(0)
                        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return f
                except OSError:
                    f.close()
            time.sleep(0.1)

    @staticmethod
    def release(f) -> None:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        f.close()


# ---------------------------------------------------------------- hooks

def load_hooks(specs: list[str]):
    hooks = []
    for spec in specs + [s for s in os.environ.get("MANIM_TURBO_HOOKS", "").split(",") if s.strip()]:
        mod, _, fn = spec.strip().partition(":")
        sys.path.insert(0, os.getcwd())
        hooks.append(getattr(importlib.import_module(mod), fn or "hook"))
    return hooks


def call_hooks(hooks, *args, **kw) -> bool:
    ok = True
    for h in hooks:
        try:
            h(*args, **kw)
        except Exception as e:
            print(f"manim-turbo: hook {h.__module__}.{h.__name__} failed: {e!r}", file=sys.stderr)
            ok = False
    return ok


# ---------------------------------------------------------------- state

def read_state(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_state(path: str, state: dict) -> None:
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def tail(log: str, script: str, n: int = 12) -> str:
    """The error line and where in the scene file it happened; else the last lines of the log."""
    import re

    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return ""
    where = re.findall(re.escape(script) + r":(\d+) in (\w+)", text)
    errors = [l.strip() for l in text.splitlines() if re.match(r"^\s*[A-Za-z_.]*(Error|Exception)\b.*:", l)]
    if errors:
        at = f"{script} line {where[-1][0]} (in {where[-1][1]})\n" if where else ""
        return at + errors[-1]
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    return "\n".join(lines[-n:])


def clean_stale_work() -> None:
    root = cache_dir()
    if not os.path.isdir(root):
        return
    for name in os.listdir(root):
        work = os.path.join(root, name, "work")
        if os.path.isdir(work):
            for pid in os.listdir(work):
                p = os.path.join(work, pid)
                try:
                    if time.time() - os.path.getmtime(p) > 6 * 3600:
                        shutil.rmtree(p, ignore_errors=True)
                except OSError:
                    pass


# ---------------------------------------------------------------- render

def render(a: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    file = os.path.abspath(a.file)
    if os.name == "nt" and "~" in file:  # 8.3 short path (USERN~1): LaTeX reads "~" as a command
        file = os.path.realpath(file)
    if not os.path.isfile(file):
        print(f"manim-turbo: no such file {a.file}", file=sys.stderr)
        return 2
    folder, stem = os.path.dirname(file), os.path.splitext(os.path.basename(file))[0]
    found = discover(file)
    scenes = a.scenes or found
    unknown = [s for s in a.scenes if s not in found] if found else []
    if unknown:
        print(f"manim-turbo: note: not detected as scenes, rendering anyway: {' '.join(unknown)}")
    if not scenes:
        print(f"manim-turbo: no Scene subclasses found in {a.file}", file=sys.stderr)
        return 2
    hooks = load_hooks(a.hook)
    q = a.quality
    clips = os.path.join(folder, "media", "turbo", stem, q)
    os.makedirs(clips, exist_ok=True)
    state_path = os.path.join(clips, "state.json")
    state = read_state(state_path)
    known = state.setdefault("scenes", {})
    every = list(dict.fromkeys(found + scenes))  # same fingerprint whichever scenes are requested
    hashes = fingerprints(file, every, f"{q}|manim {version('manim')}|preset {a.preset or ''}")
    todo = [s for s in scenes if a.all or known.get(s, {}).get("hash") != hashes[s]
            or not os.path.exists(os.path.join(clips, s + ".mp4")) and not known.get(s, {}).get("image")]
    results: dict[str, str] = {}
    for s in scenes:
        if s not in todo:
            results[s] = "skipped"
            call_hooks(hooks, s, os.path.join(clips, s + ".mp4"), "skipped")

    if todo:
        peaks = [v.get("peak_gb", 0) for v in known.values() if v.get("peak_gb")]
        worker_gb = max(peaks) * 1.25 if peaks else DEFAULT_GB[q]
        jobs = job_count(a.jobs, worker_gb, len(todo))
        print(f"manim-turbo: rendering {len(todo)}/{len(scenes)} scene(s) at -q{q} with {jobs} worker(s)"
              f"{'' if a.fast else ' (speed-ups off)'}: {' '.join(todo)}")
        clean_stale_work()
        env = dict(os.environ)
        env.pop("PYTHONDONTWRITEBYTECODE", None)  # every worker reuses compiled bytecode
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        if not a.fast:
            env["MANIM_TURBO_FAST"] = "0"
        if a.preset:
            env["MANIM_TURBO_PRESET"] = a.preset
        slots, lock = Slots(jobs), threading.Lock()
        size = source_size(file)

        def run(s: str) -> None:
            work = os.path.join(clips, "_work", s)
            shutil.rmtree(work, ignore_errors=True)
            os.makedirs(work, exist_ok=True)
            log, stats = os.path.join(clips, s + ".log"), os.path.join(work, "stats.json")
            cmd = [sys.executable, "-m", "manim_turbo.worker", QUALITY[q], "--disable_caching",
                   "--progress_bar", "none", "--media_dir", work, file, s]
            slot = slots.acquire()
            try:
                with open(log, "wb") as out:
                    code = subprocess.call(cmd, cwd=folder, stdout=out, stderr=subprocess.STDOUT,
                                           env={**env, "MANIM_TURBO_STATS": stats})
            finally:
                slots.release(slot)
            video = image = None
            for root, _, names in os.walk(os.path.join(work, "videos")):
                if s + ".mp4" in names and "partial_movie_files" not in root:
                    video = os.path.join(root, s + ".mp4")
            for root, _, names in os.walk(os.path.join(work, "images")):
                image = next((os.path.join(root, n) for n in names if n.startswith(s) and n.endswith(".png")), image)
            with lock:
                info = {"hash": hashes[s]}
                info.update(read_state(stats))
                if code == 0 and video:
                    os.replace(video, os.path.join(clips, s + ".mp4"))
                    status = "rendered"
                elif code == 0 and image:
                    shutil.copyfile(image, os.path.join(clips, s + ".png"))
                    info["image"] = True
                    status = "image"
                else:
                    status = "failed"
                results[s] = status
                if status != "failed":
                    cur = read_state(state_path)
                    cur.setdefault("scenes", {})[s] = info
                    write_state(state_path, cur)
                    os.remove(log)
                    shutil.rmtree(work, ignore_errors=True)
            call_hooks(hooks, s, os.path.join(clips, s + ".mp4") if status == "rendered" else None, status)
            print(f"  {s}: {status} ({info.get('seconds', '?')} s)")

        # Longest first (last measured time, else source length), so the slowest is not started last.
        order = sorted(todo, key=lambda s: (-known.get(s, {}).get("seconds", 0), -size.get(s, 0)))
        queue = list(order)

        def pull() -> None:
            while True:
                with lock:
                    if not queue:
                        return
                    s = queue.pop(0)
                run(s)

        threads = [threading.Thread(target=pull) for _ in range(jobs)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        state = read_state(state_path)
        state.setdefault("scenes", {})

    for s in [s for s in state.get("scenes", {}) if s not in scenes and s not in found]:
        state["scenes"].pop(s)  # a scene that left the file
        for ext in (".mp4", ".png"):
            if os.path.exists(os.path.join(clips, s + ext)):
                os.remove(os.path.join(clips, s + ext))

    failed = [s for s in scenes if results.get(s) == "failed"]
    for s in failed:
        print(f"--- {s} FAILED (log: {os.path.join(clips, s + '.log')}) ---\n{tail(os.path.join(clips, s + '.log'), os.path.basename(file))}")
    videos = [s for s in scenes if os.path.exists(os.path.join(clips, s + ".mp4"))
              and not state["scenes"].get(s, {}).get("image")]
    out = os.path.abspath(a.output or os.path.join(folder, f"{stem}.mp4"))
    final = [(s, os.path.join(clips, s + ".mp4"), results.get(s, "skipped")) for s in scenes]
    if failed:
        write_state(state_path, state)
        call_hooks(hooks, None, None, "failed", clips=final)
        print(f"manim-turbo: {len(failed)} scene(s) failed; nothing joined.")
        return 1
    if not videos:
        write_state(state_path, state)
        print("manim-turbo: no scene produced a video (still images only).")
        return 0
    joined = {"scenes": videos, "hashes": [state["scenes"][s]["hash"] for s in videos], "out": out}
    if state.get("joined") == joined and os.path.exists(out) and not todo:
        print(f"manim-turbo: nothing changed: {out}")
    else:
        join([os.path.join(clips, s + ".mp4") for s in videos], out)
        state["joined"] = joined
        print(f"manim-turbo: {out} ({duration(out):.1f} s of video, {len(videos)} clip(s))")
    write_state(state_path, state)
    ok = call_hooks(hooks, None, out, "joined", clips=final)
    print(f"manim-turbo: done in {time.perf_counter() - t0:.1f} s")
    return 0 if ok else 3


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="manim-turbo", description="Fast parallel, incremental Manim renders.")
    p.add_argument("--version", action="version", version=f"manim-turbo {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="render scenes and join them into one mp4")
    r.add_argument("file")
    r.add_argument("scenes", nargs="*", help="scenes to render, in this order (default: all, source order)")
    r.add_argument("-q", "--quality", choices=list(QUALITY), default="m")
    r.add_argument("--all", action="store_true", help="render every scene even if unchanged")
    r.add_argument("-o", "--output", help="joined mp4 (default: <file folder>/<file>.mp4)")
    r.add_argument("--jobs", type=int, help="parallel workers (default: from cores and free memory)")
    r.add_argument("--no-fast", dest="fast", action="store_false", help="turn the frame-identical speed-ups off")
    r.add_argument("--preset", help="libx264 preset, e.g. veryfast (faster, bigger files, not byte-identical)")
    r.add_argument("--hook", action="append", default=[], metavar="MODULE:FUNCTION",
                   help="call FUNCTION(scene, clip, status) per scene and (None, out, 'joined', clips=[...]) at the end")
    ls = sub.add_parser("list", help="print the scenes manim-turbo would render")
    ls.add_argument("file")
    sub.add_parser("check-update", help="ask GitHub now whether a newer release is out")
    a = p.parse_args(argv)
    if a.cmd == "list":
        print("\n".join(discover(a.file)))
        return 0
    if a.cmd == "check-update":
        found = update.latest(force=True)
        line = update.notice(found)
        print(line or (f"manim-turbo {__version__} is up to date." if found
                       else "manim-turbo: could not reach GitHub to check for updates."))
        return 0
    check = update.Check()  # in the background; the render never waits for it
    rc = render(a)
    check.report()
    return rc


if __name__ == "__main__":
    sys.exit(main())
