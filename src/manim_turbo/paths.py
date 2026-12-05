"""Where manim-turbo keeps machine-wide state (cache, slot locks). Override with MANIM_TURBO_HOME."""
from __future__ import annotations

import os
import sys


def home() -> str:
    if os.environ.get("MANIM_TURBO_HOME"):
        path = os.environ["MANIM_TURBO_HOME"]
    elif os.name == "nt":
        path = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "manim-turbo")
    elif sys.platform == "darwin":
        path = os.path.expanduser("~/Library/Caches/manim-turbo")
    else:
        path = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "manim-turbo")
    path = os.path.abspath(path)
    if os.name == "nt" and "~" in path:  # 8.3 short path (USERN~1): LaTeX reads "~" as a command
        path = os.path.realpath(path)
    return path


def cache_dir() -> str:
    return os.path.join(home(), "cache")
