# Changelog

Newest first. Each entry says what changed, whether you need to do anything, and whether output
changes. Written to be read by people and by AI agents relaying an update.

## 1.1.1
- **Fix:** the update notice's command now names the exact Python manim-turbo runs in
  (`"<python>" -m pip install --upgrade ...`, or `uv pip install --python "<python>" ...` in a venv
  made by uv, which has no pip). In 1.1.0 it said `pip install`, which can belong to another Python
  and leave this one un-updated.
- Action needed: on 1.1.0, upgrade with your environment's Python, not a bare `pip`:
  `<that python> -m pip install --upgrade "manim-turbo[ffmpeg] @ https://github.com/organicmanan/manim-turbo/archive/refs/tags/v1.1.1.zip"`.
  Output unchanged.

## 1.1.0
- **Update notices.** After a render, if a newer release is out, one line starting with `UPDATE:`
  goes to stderr with the new version, this changelog and the update command. At most one check a
  day, 2 s timeout, in the background; nothing is sent but the request. Off with
  `MANIM_TURBO_NO_UPDATE_CHECK=1` and always off in CI. `manim-turbo check-update` checks now.
- **Fix (Windows):** with an empty cache, a scene could crash when it copied a cached text or LaTeX
  SVG while another scene was replacing it (`PermissionError` / `FileNotFoundError`). The scene now
  makes that SVG itself.
- Action needed: none. Output: unchanged, frame-identical to stock Manim.

## 1.0.0
- First release: parallel, incremental renders of any Manim Community project, frame-identical to
  stock Manim; held-frame, copy, shared-cache and geometry-cache speed-ups; hooks; benchmarks on
  Windows, macOS and Linux (x64 and ARM64).
