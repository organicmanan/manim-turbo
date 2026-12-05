### darwin-arm64-derivation: Apple M1, 8 logical CPUs, 8 GB RAM
Darwin 27.0.0, Python 3.12.13, Manim 0.22.1. 6 scenes, 76.0 s of video at 720p30, 2280 frames. Frame-identical to stock: **yes**.

| Run | Stock Manim | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 58.3 s | 43.81 s | **1.3x** |
| Re-render everything (warm caches) | 9.5 s | 5.94 s | **1.6x** |
| Run again, nothing changed | 5.54 s | 0.06 s | **92.3x** |
| One line changed in one scene | 3.05 s | 1.42 s | **2.1x** |
