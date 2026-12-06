"""Tell the user (or the AI agent running manim-turbo) when a newer release is out.

At most one request a day to GitHub's public releases API, 2 s timeout, in a background thread:
a render never waits for it and a failed check is silent. Nothing about the user or the project
is sent. Off with MANIM_TURBO_NO_UPDATE_CHECK=1, and always off in CI.

When there is a newer release, one line goes to stderr, in a fixed format agents can act on:
    UPDATE: manim-turbo 1.2.0 is available (installed 1.1.0). What changed: <url>. Update: <command>
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.request

from . import __version__
from .paths import home

REPO = "organicmanan/manim-turbo"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
CHANGELOG = f"https://github.com/{REPO}/blob/main/CHANGELOG.md"
DAY = 24 * 3600


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def enabled() -> bool:
    return not (os.environ.get("MANIM_TURBO_NO_UPDATE_CHECK") or os.environ.get("CI"))


def _state_path() -> str:
    return os.path.join(home(), "update.json")


def latest(force: bool = False) -> str | None:
    """The newest released version, from a cache under a day old or from GitHub. None if unknown."""
    path = _state_path()
    state: dict = {}
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        if not force and time.time() - state.get("checked", 0) < DAY:
            return state.get("latest")
    except (OSError, ValueError):
        pass
    try:
        req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": f"manim-turbo/{__version__}"})
        with urllib.request.urlopen(req, timeout=2) as r:
            tag = json.load(r)["tag_name"]
        found = ".".join(map(str, _version(tag)))
    except Exception:
        found = None  # offline or GitHub down: try again tomorrow, say nothing
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"checked": time.time(), "latest": found or state.get("latest")}, f)
        os.replace(tmp, path)
    except OSError:
        pass
    return found or state.get("latest")


def notice(found: str | None) -> str | None:
    if not found or _version(found) <= _version(__version__):
        return None
    url = f"https://github.com/{REPO}/archive/refs/tags/v{found}.zip"
    return (f"UPDATE: manim-turbo {found} is available (installed {__version__}). What changed: {CHANGELOG}. "
            f"Update: {upgrade_command(f'manim-turbo[ffmpeg] @ {url}')}")


def upgrade_command(spec: str) -> str:
    """The command that upgrades THIS environment: a bare `pip` can belong to another Python."""
    exe = sys.executable
    if importlib.util.find_spec("pip") is not None:
        return f'"{exe}" -m pip install --upgrade "{spec}"'
    if shutil.which("uv"):  # a venv made by uv has no pip
        return f'uv pip install --upgrade --python "{exe}" "{spec}"'
    return f'"{exe}" -m ensurepip && "{exe}" -m pip install --upgrade "{spec}"'


class Check:
    """Start at the beginning of a run; report() at the end prints the notice if there is one."""

    def __init__(self) -> None:
        self.found: str | None = None
        self.thread = None
        if enabled():
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def _run(self) -> None:
        self.found = latest()

    def report(self) -> None:
        if self.thread is None:
            return
        self.thread.join(timeout=2.5)
        line = notice(self.found)
        if line:
            sys.stdout.flush()  # so the notice is the last line of the run
            print(line, file=sys.stderr, flush=True)
