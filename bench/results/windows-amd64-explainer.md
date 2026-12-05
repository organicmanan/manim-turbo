### windows-amd64-explainer: 12th Gen Intel(R) Core(TM) i5-12500H, 16 logical CPUs, 16 GB RAM
Windows 11, Python 3.12.10, Manim 0.22.1. 8 scenes, 84.1 s of video at 720p30, 2523 frames. Frame-identical to stock: **yes**.

| Run | Stock Manim | manim-turbo | Speed-up |
|---|---:|---:|---:|
| First render (cold) | 32.09 s | 19.44 s | **1.7x** |
| Re-render everything (warm caches) | 24.76 s | 13.05 s | **1.9x** |
| Run again, nothing changed | 12.26 s | 0.24 s | **51.1x** |
| One line changed in one scene | 19.69 s | 3.88 s | **5.1x** |
