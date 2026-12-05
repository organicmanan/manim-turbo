### darwin-arm64-explainer: Apple M1, 8 logical CPUs, 8 GB RAM
Darwin 27.0.0, Python 3.12.13, Manim 0.22.1. 8 scenes, 84.1 s of video at 720p30, 2523 frames. Frame-identical to stock: **yes**.

| Run | Stock Manim | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 14.05 s | 10.0 s | **1.4x** |
| Re-render everything (warm caches) | 12.03 s | 8.42 s | **1.4x** |
| Run again, nothing changed | 5.3 s | 0.06 s | **88.3x** |
| One line changed in one scene | 7.26 s | 1.54 s | **4.7x** |
