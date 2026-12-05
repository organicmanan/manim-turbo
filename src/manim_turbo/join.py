"""Join clips into one mp4 without re-encoding: ffmpeg's concat demuxer, else a PyAV remux."""
from __future__ import annotations

import os
import shutil
import subprocess


def ffmpeg_exe() -> str | None:
    exe = os.environ.get("MANIM_TURBO_FFMPEG")
    if exe:
        return None if exe == "pyav" else exe
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def join(clips: list[str], out: str) -> None:
    """All clips must sit in one folder (the list file uses bare relative names)."""
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".part.mp4"
    if len(clips) == 1:
        shutil.copyfile(clips[0], tmp)
    else:
        exe = ffmpeg_exe()
        if exe:
            _join_ffmpeg(exe, clips, tmp)
        else:
            _join_pyav(clips, tmp)
    os.replace(tmp, out)


def _join_ffmpeg(exe: str, clips: list[str], out: str) -> None:
    folder = os.path.dirname(os.path.abspath(clips[0]))
    listing = os.path.join(folder, "_concat.txt")
    with open(listing, "w", encoding="utf-8", newline="\n") as f:
        for c in clips:
            name = os.path.basename(c).replace("'", "'\\''")
            f.write(f"file '{name}'\n")
    cmd = [exe, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
           "-i", "_concat.txt", "-c", "copy", "-movflags", "+faststart", out]
    r = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
    os.remove(listing)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg concat failed: {r.stderr.strip()[-500:]}")


def _join_pyav(clips: list[str], out: str) -> None:
    import av

    with av.open(clips[0]) as first:
        templates = list(first.streams)
        with av.open(out, "w", format="mp4") as dst:
            outs = [dst.add_stream_from_template(s) for s in templates]
            offsets = [0] * len(outs)
            for clip in clips:
                with av.open(clip) as src:
                    ends = list(offsets)
                    for packet in src.demux():
                        i = packet.stream.index
                        if i >= len(outs) or packet.dts is None:
                            continue
                        shift = round(offsets[i] / packet.time_base)  # offsets are in seconds
                        packet.pts = (packet.pts or 0) + shift
                        packet.dts += shift
                        end = (packet.pts + (packet.duration or 0)) * packet.time_base
                        ends[i] = max(ends[i], end)
                        packet.stream = outs[i]
                        dst.mux(packet)
                    offsets = [max(ends)] * len(outs)


def duration(path: str) -> float:
    import av

    with av.open(path) as c:
        if c.duration:
            return c.duration / 1_000_000
        s = c.streams.video[0]
        return float(s.duration * s.time_base) if s.duration else 0.0
