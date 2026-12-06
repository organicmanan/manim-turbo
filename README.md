# manim-turbo

[![ci](https://github.com/organicmanan/manim-turbo/actions/workflows/ci.yml/badge.svg)](https://github.com/organicmanan/manim-turbo/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![platforms](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-x64%20%2B%20ARM64-informational)

**Render any [Manim Community](https://www.manim.community/) project faster, and re-render it in a
fraction of a second. Same pixels as stock Manim, no changes to your code.**

```sh
pip install "manim-turbo[ffmpeg] @ https://github.com/organicmanan/manim-turbo/archive/refs/tags/v1.1.1.zip"
manim-turbo render scenes.py
```

| On a 12th-gen Intel i5 laptop, 720p30 | Stock Manim | manim-turbo | |
|---|---:|---:|---:|
| Run again after changing one line | 19.7 s | 3.9 s | **5.1× faster** |
| Run again, nothing changed | 12.3 s | 0.24 s | **51× faster** |
| Re-render everything | 24.8 s | 13.1 s | **1.9× faster** |
| First render, empty caches | 32.1 s | 19.4 s | **1.7× faster** |
| Frames identical to stock Manim | | | **2,523 / 2,523** |

Every number on this page was measured with the benchmark in [`bench/`](bench/), which you can run
on your own machine in one command. CI runs it on six platforms on every push.

## Why it is faster

Stock `manim -a scenes.py` renders scenes one after another in one process, and re-renders a
scene whenever anything in the file changed. manim-turbo:

1. **Renders scenes in parallel**, one process each, longest first. The number of workers comes
   from your cores and from the peak memory each scene used last time.
2. **Renders only what changed.** Each scene has a fingerprint: its own source, the code around it,
   every local module it imports, `manim.cfg`, quality and Manim version. Change one scene and only
   that scene renders; change nothing and nothing renders.
3. **Makes each frame cheaper**, without changing a pixel:
   - a held frame (`wait()`) is converted to the encoder's format once, not once per frame;
   - `Mobject.copy()` skips the generic deep-copy machinery;
   - LaTeX and text are compiled once per machine into a shared cache, safe across processes;
   - the finished shape of each `Text`/`MathTex` is cached, so SVG parsing is skipped.
4. **Joins the clips without re-encoding** into one mp4, and keeps the per-scene clips.

Your scene files don't import manim-turbo and need no changes. `--no-fast` turns step 3 off.

## Benchmarks

Two projects, both in [`bench/`](bench/):
- **explainer**: 8 scenes, 84 s of video. Text, shapes, a plot, a tracker, transforms, held frames. No LaTeX.
- **derivation**: 6 scenes, 76 s of video. Heavy `MathTex`: equation steps, `TransformMatchingTex`,
  a matrix, a plot with numbered axes.

Method: each run starts from a fresh temporary folder and fresh caches, one run at a time. Stock
is `python -m manim render -qm -a` (one process, Manim's own caching on); "re-render everything"
is stock with `--disable_caching` against `manim-turbo --all`. The edit changes one string in the
last scene. Then every frame of every scene is decoded from both renders and compared by MD5.

### Windows 11, Intel Core i5-12500H (16 threads), 16 GB, Python 3.12, Manim 0.22.1

| explainer, 720p30 | Stock | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 32.09 s | 19.44 s | **1.7×** |
| Re-render everything (warm caches) | 24.76 s | 13.05 s | **1.9×** |
| Run again, nothing changed | 12.26 s | 0.24 s | **51×** |
| One line changed in one scene | 19.69 s | 3.88 s | **5.1×** |
| Frame-identical | | | 2,523 of 2,523 frames |

| derivation, 720p30 | Stock | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 128.16 s | 95.63 s | **1.3×** |
| Re-render everything (warm caches) | 19.31 s | 17.01 s | **1.1×** |
| Run again, nothing changed | 9.30 s | 0.41 s | **23×** |
| One line changed in one scene | 7.41 s | 4.23 s | **1.8×** |
| Frame-identical | | | 2,280 of 2,280 frames |

The laptop had about 2 GB of free memory during these runs, which capped manim-turbo at a few
workers. With more free memory the parallel numbers go up; the incremental ones don't depend on it.

### macOS 27, Apple M1 (8 cores), 8 GB, Python 3.12, Manim 0.22.1

| explainer, 720p30 | Stock | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 13.08 s | 8.10 s | **1.6×** |
| Re-render everything (warm caches) | 11.07 s | 6.86 s | **1.6×** |
| Run again, nothing changed | 6.93 s | 0.06 s | **116×** |
| One line changed in one scene | 7.17 s | 1.58 s | **4.5×** |
| Frame-identical | | | 2,523 of 2,523 frames |

| derivation, 720p30 | Stock | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 60.68 s | 44.48 s | **1.4×** |
| Re-render everything (warm caches) | 9.71 s | 6.19 s | **1.6×** |
| Run again, nothing changed | 3.23 s | 0.06 s | **54×** |
| One line changed in one scene | 3.11 s | 1.41 s | **2.2×** |
| Frame-identical | | | 2,280 of 2,280 frames |

Stock Manim is about twice as fast on the M1 as on the Windows laptop, so parallelism has less to
win on full renders; the incremental gains are larger.

### Every platform, from CI

<!-- CI-RESULTS -->
GitHub-hosted runners (4 vCPUs, 3 on macOS 15), Python 3.12, Manim 0.22.1, the explainer benchmark at 720p30
(8 scenes, 2523 frames). Each cell is stock Manim → manim-turbo. "Frames identical" compares every
frame of every scene by MD5 against stock Manim. From CI run
[47566825742](https://github.com/organicmanan/manim-turbo/actions/runs/47566825742); shared runners are noisy,
so treat the timings as indicative.

| Runner | OS | CPU | First render (cold) | Re-render everything | Nothing changed | One line changed | Frames identical |
|---|---|---|---:|---:|---:|---:|---:|
| `windows-latest` | Windows Server 2025 x64 | AMD EPYC 9V45 96-Core Processor, 4 threads | 26.2 → 16.4 s (**1.6x**) | 20.4 → 11.9 s (**1.7x**) | 9.8 → 0.1 s (**140.7x**) | 10.1 → 1.9 s (**5.3x**) | 2523/2523 |
| `windows-11-arm` | Windows 11 ARM64 (x64 Python, emulated) | Microsoft Cobalt 100, 4 threads | 54.8 → 30.0 s (**1.8x**) | 47.5 → 25.3 s (**1.9x**) | 26.3 → 0.2 s (**131.6x**) | 27.1 → 4.7 s (**5.7x**) | 2523/2523 |
| `macos-15-intel` | macOS 15 Intel | Intel(R) Core(TM) i7-8700B CPU @ 3.20GHz, 4 threads | 36.9 → 19.2 s (**1.9x**) | 30.8 → 16.5 s (**1.9x**) | 20.1 → 0.1 s (**154.5x**) | 20.5 → 3.4 s (**6.1x**) | 2523/2523 |
| `macos-15` | macOS 15 Apple Silicon | Apple M1 (Virtual), 3 threads | 21.7 → 16.1 s (**1.4x**) | 22.2 → 14.1 s (**1.6x**) | 9.7 → 0.1 s (**88.5x**) | 8.4 → 1.8 s (**4.6x**) | 2523/2523 |
| `ubuntu-latest` | Ubuntu 24.04 x64 | Intel(R) Xeon(R) 6975P-C, 4 threads | 20.7 → 12.6 s (**1.6x**) | 18.6 → 11.6 s (**1.6x**) | 8.3 → 0.1 s (**138.5x**) | 9.1 → 1.8 s (**5.0x**) | 2523/2523 |
| `ubuntu-24.04-arm` | Ubuntu 24.04 ARM64 | Arm Neoverse (aarch64), 4 threads | 24.7 → 12.5 s (**2.0x**) | 21.9 → 11.7 s (**1.9x**) | 10.3 → 0.1 s (**128.9x**) | 6.5 → 2.1 s (**3.1x**) | 2523/2523 |

On `windows-latest`, stock Manim's own untimed warm-up render did not match its timed run (Pango's
first-layout drift, see Limitations); the timed stock run and manim-turbo matched frame for frame.
<!-- /CI-RESULTS -->

### Run it yourself

```sh
python bench/run.py                              # explainer, 720p
python bench/run.py --file bench/derivation.py   # needs LaTeX
python bench/run.py -q l                         # 480p, quicker
```

Results go to `bench/results/<os>-<arch>-<project>.md` and `.json`, with your CPU, RAM and versions.
The exit code is 3 if any frame differs from stock Manim.

### When it is not faster

- **A few very short scenes.** Each worker pays about 2 s to import Manim, so three 2-second scenes
  render faster in one stock process. The gain grows with the number and length of scenes.
- **First render of a LaTeX-heavy file.** Compiling LaTeX dominates and is the same work either way;
  manim-turbo only spreads it across processes. Every later run is cached.
- **One long scene.** Parallelism needs several scenes; split a long scene into parts to benefit.

## Install

Windows (x64, ARM64), macOS (Intel, Apple Silicon) and Linux. No admin rights.
On Windows ARM64, use x64 Python (it runs under Windows' built-in emulation): Manim's
dependencies `manimpango` and `skia-pathops` have no native win-arm64 wheels. CI tests it that way.

```sh
pip install "manim-turbo[ffmpeg] @ https://github.com/organicmanan/manim-turbo/archive/refs/tags/v1.1.1.zip"
uv tool install "manim-turbo[ffmpeg] @ https://github.com/organicmanan/manim-turbo/archive/refs/tags/v1.1.1.zip"
```

Needs Manim Community 0.19 to 0.22 and its own requirements (on macOS `brew install cairo pango
pkg-config`; on Linux `libcairo2-dev libpango1.0-dev`; LaTeX only if you use `Tex`/`MathTex`).
To join clips it uses `ffmpeg` from your PATH, else the `imageio-ffmpeg` binary (the `[ffmpeg]`
extra), else PyAV, which Manim already installs.

### Updates

When a newer release is out, `manim-turbo render` ends with one line on stderr:

```
UPDATE: manim-turbo 1.2.0 is available (installed 1.1.1). What changed: <CHANGELOG.md link>. Update: "<this python>" -m pip install --upgrade "..."
```

At most one check a day against GitHub's public releases API, 2 s timeout, in the background;
nothing is sent but the request. Off with `MANIM_TURBO_NO_UPDATE_CHECK=1`; always off in CI.
`manim-turbo check-update` checks now. What changed: [`CHANGELOG.md`](CHANGELOG.md).

**AI agents:** if a run prints a line starting with `UPDATE:`, tell the user once per session: the
new version, what changed (read `CHANGELOG.md`), and the update command. Ask before updating; never
update in the middle of a job. Run the command exactly as printed: it targets the right Python.

## Usage

```sh
manim-turbo render scenes.py                    # every scene, in source order, 720p30
manim-turbo render scenes.py Intro Proof Outro  # these scenes, in this order
manim-turbo render scenes.py -q l               # l=480p15 m=720p30 h=1080p60 p=1440p60 k=2160p60
manim-turbo render scenes.py --all              # render everything again
manim-turbo render scenes.py -o out/final.mp4 --jobs 4
manim-turbo render scenes.py --no-fast          # stock Manim code paths (to compare or rule out)
manim-turbo render scenes.py --preset veryfast  # faster libx264 encode, larger file (opt-in, not pixel-identical)
manim-turbo list scenes.py                      # what would be rendered
manim-turbo check-update                       # is a newer release out?
```

Output: `<folder>/<file>.mp4` (or `-o`). Clips: `<folder>/media/turbo/<file>/<quality>/<Scene>.mp4`.
If a scene fails, its log is kept beside the clips, the last lines are printed, the scenes that
succeeded are recorded, and nothing is joined. The exit code is 1; the next run renders only the
failed scenes.

### Hooks

Run your own code after each scene and after the join, for example to collect metadata or run checks:

```sh
manim-turbo render scenes.py --hook mypipeline.hooks:on_render
```

```python
def on_render(scene, path, status, clips=None):
    # per scene: status is "rendered", "skipped", "image" or "failed"
    # at the end: scene is None, path is the joined mp4, status is "joined" (or "failed"),
    #             clips is [(scene, clip_path, status), ...] in viewing order
    ...
```

Hooks can also be set with `MANIM_TURBO_HOOKS=mod:fn,mod2:fn2`. If a hook raises, the exit code is 3.

## Details

**Fingerprints.** A scene renders again when its fingerprint changes or its clip is missing. The
fingerprint covers the scene class and its base classes in the same file, all code in the file
outside the rendered scene classes, every local module the file imports (same folder or below,
transitively), `manim.cfg` beside the file, the quality and the Manim version. Fingerprints, render
times and peak memory are stored in `media/turbo/<file>/<quality>/state.json`.

**Scene discovery** reads the file without running it: a class counts as a scene if a base class
name ends in `Scene` or is a scene from the same file. Otherwise the file is imported once. Pass
scene names to override.

**Speed-ups** check Manim's internals before patching. If something doesn't match (another Manim
version), that patch is skipped with a one-line warning and Manim renders the normal way. Turn
single patches off with `MANIM_TURBO_SKIP=held_frames,fast_copy,shared_cache,geometry_cache`.

**Cache** lives in `%LOCALAPPDATA%\manim-turbo`, `~/Library/Caches/manim-turbo` or
`~/.cache/manim-turbo` (override with `MANIM_TURBO_HOME`). It is safe to delete.

**Workers:** `--jobs` or `MANIM_TURBO_JOBS`; otherwise the smaller of (cores − 1) and free memory
divided by the measured per-worker peak. The limit is machine-wide, so several renders running at
once share the same slots.

## Limitations

- Cairo renderer only. OpenGL scenes run, without the `held_frames` speed-up.
- Images, SVGs, fonts and data files a scene loads are not fingerprinted: use `--all` after
  changing them. Modules imported from outside the file's folder aren't either.
- Clips are joined by stream copy, so they must share codec, resolution and frame rate (true for one
  file at one quality). Mixing scenes with and without sound can leave the joined audio wrong.
- On a fresh Windows Server image, Pango can lay out a string slightly differently (glyph points
  ~2e-4 units apart) the first time it sees it than every later time. This happens in stock Manim
  too, and both stock Manim and manim-turbo cache that first text SVG, so the very first render of
  a new text on such a machine can differ by a few edge pixels from a later re-render.
  `bench/run.py` does an untimed warm-up render first for this reason.
- A scene with no animations produces a PNG, which is kept but left out of the joined video.
- Scenes run in separate processes in no fixed order. A scene that reads state another scene writes
  (module globals, files on disk) can see something different than under `manim -a`.

## License

MIT
