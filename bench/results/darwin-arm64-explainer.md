### darwin-arm64-explainer: Apple M1, 8 logical CPUs, 8 GB RAM
Darwin 27.0.0, Python 3.12.13, Manim 0.22.1. 8 scenes, 84.1 s of video at 720p30, 2523 frames. Frame-identical to stock: **yes** (stock vs its own warm-up render: identical).

| Run | Stock Manim | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 13.08 s | 8.1 s | **1.6x** |
| Re-render everything (warm caches) | 11.07 s | 6.86 s | **1.6x** |
| Run again, nothing changed | 6.93 s | 0.06 s | **115.5x** |
| One line changed in one scene | 7.17 s | 1.58 s | **4.5x** |
