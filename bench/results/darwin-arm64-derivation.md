### darwin-arm64-derivation: Apple M1, 8 logical CPUs, 8 GB RAM
Darwin 27.0.0, Python 3.12.13, Manim 0.22.1. 6 scenes, 76.0 s of video at 720p30, 2280 frames. Frame-identical to stock: **yes** (stock vs its own warm-up render: identical).

| Run | Stock Manim | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 60.68 s | 44.48 s | **1.4x** |
| Re-render everything (warm caches) | 9.71 s | 6.19 s | **1.6x** |
| Run again, nothing changed | 3.23 s | 0.06 s | **53.8x** |
| One line changed in one scene | 3.11 s | 1.41 s | **2.2x** |
