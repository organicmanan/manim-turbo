"""Frame-identical speed-ups, installed into each render worker before Manim's CLI runs.

Set MANIM_TURBO_FAST=0 (or pass --no-fast) to switch 1-4 off, or MANIM_TURBO_SKIP=name,name for some.

1. held_frames   A held frame (self.wait(), a still between animations) is converted from RGBA to
                 the encoder's pixel format once and encoded N times, instead of N conversions.
2. fast_copy     Mobject.__deepcopy__ (run by every animation as it starts) shares immutable plain
                 values and parsed SVG shapes and copies numeric arrays directly, skipping the generic
                 deepcopy machinery.
3. shared_cache  Compiled LaTeX and Pango text SVGs go to one machine-wide cache, shared safely by
                 parallel processes: each process works in a private folder, copies finished SVGs in
                 from the cache and publishes new ones back with an atomic rename.
4. geometry_cache The finished SVGMobject (points + style of every glyph) is pickled once per machine
                 and loaded in one read, so Text/MathTex skip SVG parsing entirely.
5. encoder_preset Opt-in only (--preset veryfast): faster libx264 preset. NOT byte-identical; larger file.

Every patch checks Manim's internals first. If they do not look as expected, the patch is skipped
with a one-line warning and Manim renders the normal way.
"""
from __future__ import annotations

import contextlib
import inspect
import os
import sys

from .paths import cache_dir

ON = os.environ.get("MANIM_TURBO_FAST", "1") != "0"


class Skip(Exception):
    pass


def _require(func, *names):
    try:
        src = inspect.getsource(func)
    except (OSError, TypeError) as error:
        raise Skip(f"cannot read source of {func.__qualname__}") from error
    missing = [n for n in names if n not in src]
    if missing:
        raise Skip(f"{func.__qualname__} no longer uses {', '.join(missing)}")


def held_frames():
    from fractions import Fraction

    import av
    from manim.scene.video_segment_encoder import VideoSegmentEncoder

    original = VideoSegmentEncoder.write_frame
    params = list(inspect.signature(original).parameters)
    if params != ["self", "pixels", "repeat"]:
        raise Skip(f"unexpected write_frame signature {params}")
    _require(original, "_validate_frame", "_next_pts", "_stream", "_container", "_operation_error",
             "from_ndarray", "range(repeat)")

    def write_frame(self, pixels, *, repeat=1):
        self._validate_frame(pixels, repeat)
        time_base = Fraction(self.spec.frame_rate.denominator, self.spec.frame_rate.numerator)
        try:
            frame = av.VideoFrame.from_ndarray(pixels, format="rgba")
            if repeat > 1:
                # The conversion the encoder would run on every repeat, done once.
                frame = frame.reformat(format=self._stream.pix_fmt)
            for _ in range(repeat):
                frame.pts = self._next_pts
                frame.time_base = time_base
                self._next_pts += 1
                for packet in self._stream.encode(frame):
                    self._container.mux(packet)
        except BaseException as error:
            raise self._operation_error("encode", error) from error

    VideoSegmentEncoder.write_frame = write_frame


def fast_copy():
    import copy
    import enum

    import numpy as np
    import svgelements
    from manim.mobject.mobject import Mobject

    original = Mobject.__deepcopy__
    _require(original, "clone_from_id[id(self)]", "original_id", "__dict__")

    plain = {int, float, bool, str, bytes, type(None), np.float64, np.int64, np.bool_}
    deepcopy, ndarray = copy.deepcopy, np.ndarray

    def __deepcopy__(self, clone_from_id):
        cls = self.__class__
        result = cls.__new__(cls)
        clone_from_id[id(self)] = result
        for k, v in self.__dict__.items():
            t = type(v)
            if t in plain or isinstance(v, (enum.Enum, svgelements.Shape)):
                new = v
            elif t is ndarray and v.dtype != object:
                new = clone_from_id.get(id(v))  # one array under two names stays one array
                if new is None:
                    new = clone_from_id[id(v)] = v.copy(order="K")
            else:
                new = deepcopy(v, clone_from_id)
            setattr(result, k, new)
        result.original_id = str(id(self))
        return result

    Mobject.__deepcopy__ = __deepcopy__


def shared_cache():
    import atexit
    import shutil
    from importlib.metadata import version
    from pathlib import Path

    import manim.mobject.text.tex_mobject as tex_mobject
    import manim.utils.tex_file_writing as tex_file_writing
    from manim import config
    from manim.mobject.text.text_mobject import MarkupText, Text

    _require(tex_file_writing.tex_to_svg_file, "generate_tex_file", "with_suffix(\".svg\")")
    if getattr(tex_mobject, "tex_to_svg_file", None) is not tex_file_writing.tex_to_svg_file:
        raise Skip("tex_mobject no longer imports tex_to_svg_file")
    for cls in (Text, MarkupText):
        _require(cls._text2svg, "text_dir", "_text2hash", ".svg")

    root = os.path.join(cache_dir(), f"manim-{version('manim')}")
    if "~" in root:  # Windows short path (USERN~1): LaTeX reads "~" as a command
        raise Skip("cache path contains '~'")
    work = os.path.join(root, "work", str(os.getpid()))
    shared_tex = os.path.join(root, "Tex")
    for d in (shared_tex, os.path.join(work, "Tex"), os.path.join(work, "texts")):
        os.makedirs(d, exist_ok=True)
    atexit.register(shutil.rmtree, work, ignore_errors=True)
    state = {"tex": shared_tex}

    def dirs():
        # Lazy: runs at the first text/formula, after Manim has read -q and manim.cfg
        # (Pango is given the frame size, so text is cached per frame size).
        if "text" not in state:
            text = os.path.join(root, f"texts_{config.pixel_width}x{config.pixel_height}")
            with contextlib.suppress(OSError):
                os.makedirs(text, exist_ok=True)
            state["text"] = text
        # Manim rewrites and deletes files in these folders, so each process has its own.
        config.tex_dir = os.path.join(work, "Tex")
        config.text_dir = os.path.join(work, "texts")
        return state

    def fetch(shared, private):
        if os.path.exists(private):
            return True
        if os.path.exists(shared):
            try:
                shutil.copyfile(shared, private)
                return True
            except OSError:  # Windows: another process is replacing it right now; make our own
                with contextlib.suppress(OSError):
                    os.remove(private)
        return False

    def publish(private, shared):
        if not os.path.isdir(os.path.dirname(shared)):
            return
        tmp = f"{shared}.{os.getpid()}.tmp"
        try:
            shutil.copyfile(private, tmp)
            os.replace(tmp, shared)
        except OSError:  # another process is publishing or reading the same file
            with contextlib.suppress(OSError):
                os.remove(tmp)

    original_tex = tex_file_writing.tex_to_svg_file

    def tex_to_svg_file(expression, environment=None, tex_template=None):
        s = dirs()
        template = tex_template if tex_template is not None else config["tex_template"]
        name = tex_file_writing.generate_tex_file(expression, environment, template).stem + ".svg"
        private = os.path.join(work, "Tex", name)
        if not fetch(os.path.join(s["tex"], name), private):
            made = original_tex(expression, environment, tex_template)
            if Path(made).exists():
                publish(str(made), os.path.join(s["tex"], name))
            return made
        return Path(private)

    tex_file_writing.tex_to_svg_file = tex_to_svg_file
    tex_mobject.tex_to_svg_file = tex_to_svg_file

    for cls in (Text, MarkupText):
        original = cls._text2svg

        def _text2svg(self, color, _original=original):
            s = dirs()
            name = self._text2hash(color) + ".svg"
            private = os.path.join(work, "texts", name)
            if fetch(os.path.join(s["text"], name), private):
                return str(Path(private).resolve())
            made = _original(self, color)
            if os.path.exists(made):
                publish(made, os.path.join(s["text"], name))
            return made

        cls._text2svg = _text2svg


def geometry_cache():
    """Cache the finished SVGMobject (points + style), not just the SVG file.

    Text and MathTex spend most of their build time re-parsing SVGs (ElementTree, svgelements,
    path conversion). Manim already keeps an in-memory map of finished SVG mobjects; this extends
    the same idea to disk: the parsed result is pickled once per machine and loaded in one read.
    The key covers the class, the SVG bytes, the parse settings, the renderer and the Manim version.
    """
    import hashlib
    import pickle
    from importlib.metadata import version

    import manim.mobject.svg.svg_mobject as svg_mobject
    from manim import config

    SVGMobject = svg_mobject.SVGMobject
    original = SVGMobject.init_svg_mobject
    _require(original, "SVG_HASH_TO_MOB_MAP", "generate_mobject", "id_to_vgroup_dict", "self.add(*mob)")
    _require(SVGMobject.generate_mobject, "get_file_path", "id_to_vgroup_dict", "self.flip(RIGHT)")
    folder = os.path.join(cache_dir(), f"manim-{version('manim')}", "geometry")
    os.makedirs(folder, exist_ok=True)
    tag = f"{version('manim')}|{sys.version_info[:2]}".encode()

    def key(self):
        try:
            with open(self.get_file_path(), "rb") as f:
                data = f.read()
        except Exception:
            return None
        h = hashlib.sha256(tag)
        for part in (type(self).__module__, type(self).__qualname__, repr(self.svg_default),
                     repr(self.path_string_config), repr(config.renderer)):
            h.update(part.encode() + b"\0")
        h.update(data)
        return h.hexdigest()[:32]

    def init_svg_mobject(self, use_svg_cache):
        if use_svg_cache and hash_obj_key(self) in svg_mobject.SVG_HASH_TO_MOB_MAP:
            return original(self, use_svg_cache)  # Manim's own in-memory hit
        k = key(self)
        path = os.path.join(folder, k + ".pkl") if k else None
        if path and os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    mob = pickle.load(f)
                self.add(*mob)
                self.id_to_vgroup_dict = mob.id_to_vgroup_dict
                if use_svg_cache:
                    svg_mobject.SVG_HASH_TO_MOB_MAP[hash_obj_key(self)] = mob.copy()
                return self
            except Exception:
                pass  # unreadable entry: build it the normal way and overwrite
        result = original(self, use_svg_cache)
        if path:
            tmp = f"{path}.{os.getpid()}.tmp"
            try:
                with open(tmp, "wb") as f:
                    pickle.dump(self.copy(), f, protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(tmp, path)
            except Exception:
                with contextlib.suppress(OSError):
                    os.remove(tmp)
        return result

    def hash_obj_key(self):
        return svg_mobject.hash_obj(self.hash_seed)

    SVGMobject.init_svg_mobject = init_svg_mobject


def encoder_preset():
    """Opt-in (--preset veryfast): a faster libx264 preset. Not byte-identical: larger files."""
    import dataclasses

    preset = os.environ.get("MANIM_TURBO_PRESET")
    if not preset:
        return
    from manim.scene.video_segment_encoder import VideoSegmentEncoder

    original = VideoSegmentEncoder.__init__
    _require(original, "self.spec.options", "self.spec.codec")

    def __init__(self, *, target, spec):
        if spec.codec == "libx264":
            options = dict(spec.options)
            options["preset"] = preset
            spec = dataclasses.replace(spec, options=tuple(sorted(options.items())))
        original(self, target=target, spec=spec)

    VideoSegmentEncoder.__init__ = __init__


PATCHES = (held_frames, fast_copy, shared_cache, geometry_cache, encoder_preset)


def install(quiet: bool = False) -> list[str]:
    """Apply every patch that fits the installed Manim. Returns the names applied."""
    applied = []
    skip = {n.strip() for n in os.environ.get("MANIM_TURBO_SKIP", "").split(",")}
    patches = PATCHES if ON else (encoder_preset,)
    for patch in [p for p in patches if p.__name__ not in skip]:
        try:
            patch()
            applied.append(patch.__name__)
        except Exception as error:  # a different Manim build: render the normal way, never fail
            if not quiet:
                print(f"manim-turbo: {patch.__name__} skipped ({error})", file=sys.stderr)
    return applied
