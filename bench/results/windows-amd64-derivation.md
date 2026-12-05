### windows-amd64-derivation: 12th Gen Intel(R) Core(TM) i5-12500H, 16 logical CPUs, 16 GB RAM
Windows 11, Python 3.12.10, Manim 0.22.1. 6 scenes, 76.0 s of video at 720p30, 2280 frames. Frame-identical to stock: **yes**.

| Run | Stock Manim | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 128.16 s | 95.63 s | **1.3x** |
| Re-render everything (warm caches) | 19.31 s | 17.01 s | **1.1x** |
| Run again, nothing changed | 9.3 s | 0.41 s | **22.7x** |
| One line changed in one scene | 7.41 s | 4.23 s | **1.8x** |
