# Changelog

Newest first. Each entry says what changed, whether you need to do anything, and whether output
changes. Written to be read by people and by AI agents relaying an update.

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
