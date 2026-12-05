"""Find the scenes in a file and fingerprint each one, without importing Manim or the file."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys


def _base_names(node: ast.ClassDef) -> list[str]:
    out = []
    for b in node.bases:
        while isinstance(b, ast.Subscript):
            b = b.value
        if isinstance(b, ast.Name):
            out.append(b.id)
        elif isinstance(b, ast.Attribute):
            out.append(b.attr)
    return out


def _classes(tree: ast.Module) -> list[ast.ClassDef]:
    return [n for n in tree.body if isinstance(n, ast.ClassDef)]


def discover(path: str) -> list[str]:
    """Scene subclasses defined in the file, in source order.

    A class is a scene if a base is named *Scene (Scene, MovingCameraScene, ThreeDScene, a helper
    like MyBaseScene imported from elsewhere) or is a scene class of this file. A scene that only
    serves as a base for other scenes here and has no construct() of its own is left out.
    If nothing is found this way, the file is imported once in a subprocess to ask Python.
    """
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    classes = _classes(tree)
    scenes: dict[str, ast.ClassDef] = {}
    changed = True
    while changed:
        changed = False
        for c in classes:
            if c.name not in scenes and any(b.endswith("Scene") or b in scenes for b in _base_names(c)):
                scenes[c.name] = c
                changed = True
    used_as_base = {b for c in classes for b in _base_names(c)}
    names = [c.name for c in classes if c.name in scenes and not (
        c.name in used_as_base and not any(isinstance(n, ast.FunctionDef) and n.name == "construct" for n in c.body))]
    return names or introspect(path)


def introspect(path: str) -> list[str]:
    code = (
        "import importlib.util,inspect,json,sys\n"
        "from manim import Scene\n"
        "p=sys.argv[1];spec=importlib.util.spec_from_file_location('_turbo_scan',p)\n"
        "m=importlib.util.module_from_spec(spec);sys.modules['_turbo_scan']=m;spec.loader.exec_module(m)\n"
        "c=[v for v in vars(m).values() if inspect.isclass(v) and issubclass(v,Scene) and v.__module__=='_turbo_scan']\n"
        "c.sort(key=lambda v:inspect.getsourcelines(v)[1]);print(json.dumps([v.__name__ for v in c]))\n"
    )
    folder = os.path.dirname(os.path.abspath(path))
    r = subprocess.run([sys.executable, "-c", code, os.path.abspath(path)], cwd=folder, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return []


def _module_files(name: str, level: int, here: str, root: str) -> list[str]:
    """Files under root that an import of `name` (relative `level`) can load."""
    base = here
    for _ in range(max(level - 1, 0)):
        base = os.path.dirname(base)
    starts = [base] if level else [root, here]
    found = []
    for start in starts:
        parts = name.split(".") if name else []
        folder = start
        for i, part in enumerate(parts):
            folder = os.path.join(folder, part)
            init = os.path.join(folder, "__init__.py")
            if os.path.isfile(init):
                found.append(init)
            if i == len(parts) - 1 and os.path.isfile(folder + ".py"):
                found.append(folder + ".py")
        if not parts and os.path.isfile(os.path.join(folder, "__init__.py")):
            found.append(os.path.join(folder, "__init__.py"))
    root_abs = os.path.abspath(root)
    return [os.path.abspath(f) for f in found if os.path.abspath(f).startswith(root_abs + os.sep)]


def local_imports(path: str) -> list[str]:
    """Every .py file in the scene file's folder (or below) that it imports, followed transitively."""
    root = os.path.dirname(os.path.abspath(path))
    seen: set[str] = set()
    todo = [os.path.abspath(path)]
    while todo:
        p = todo.pop()
        try:
            with open(p, encoding="utf-8") as f:
                tree = ast.parse(f.read(), p)
        except (OSError, SyntaxError, ValueError):
            continue
        here = os.path.dirname(p)
        for n in ast.walk(tree):
            names: list[tuple[str, int]] = []
            if isinstance(n, ast.Import):
                names = [(a.name, 0) for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                mod = n.module or ""
                names = [(mod, n.level)] + [((mod + "." if mod else "") + a.name, n.level) for a in n.names]
            for name, level in names:
                for f in _module_files(name, level, here, root):
                    if f not in seen and f != os.path.abspath(path):
                        seen.add(f)
                        todo.append(f)
    return sorted(seen)


def fingerprints(path: str, scenes: list[str], extra: str) -> dict[str, str]:
    """scene -> hash of: its own class source and in-file base classes, all code of the file outside
    the rendered scene classes, every local module it imports, manim.cfg beside it, and `extra`
    (quality + Manim version)."""
    with open(path, encoding="utf-8") as f:
        source = f.read()
    tree = ast.parse(source, path)
    lines = source.splitlines()
    classes = {c.name: c for c in _classes(tree)}

    def text(c: ast.ClassDef) -> str:
        first = min([c.lineno] + [d.lineno for d in c.decorator_list])
        return "\n".join(lines[first - 1:c.end_lineno])

    inside = set()
    for s in scenes:
        c = classes.get(s)
        if c:
            first = min([c.lineno] + [d.lineno for d in c.decorator_list])
            inside.update(range(first - 1, c.end_lineno))
    base = hashlib.sha256(extra.encode())
    base.update("\n".join(l for i, l in enumerate(lines) if i not in inside).encode())
    folder = os.path.dirname(os.path.abspath(path))
    for p in local_imports(path) + [os.path.join(folder, "manim.cfg")]:
        if os.path.isfile(p):
            base.update(os.path.relpath(p, folder).replace("\\", "/").encode())
            with open(p, "rb") as f:
                base.update(f.read())
    out = {}
    for s in scenes:
        h = base.copy()
        chain, c = [], classes.get(s)
        while c is not None and c.name not in chain:
            chain.append(c.name)
            h.update(text(c).encode())
            c = next((classes[b] for b in _base_names(c) if b in classes), None)
        h.update(s.encode())
        out[s] = h.hexdigest()[:16]
    return out


def source_size(path: str) -> dict[str, int]:
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    return {c.name: c.end_lineno - c.lineno for c in _classes(tree)}
