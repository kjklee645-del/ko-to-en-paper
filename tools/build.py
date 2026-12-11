"""Build the skill's standalone scripts from src/.

Each entry in src/ (a file with `if __name__ == "__main__"`) may import shared modules
from src/ (segfile, docxcore, hwpxcore, ...). The build inlines those modules into each
entry, keeps only the definitions it uses, hoists the standard-library imports and drops
comments and function docstrings. Every script then runs on its own, even when an agent
gets the skill as text and saves one script to a temporary file. Each built script is
compiled and run alone with --help, and stale scripts in the output folder are removed.

  python tools/build.py [--out SCRIPTS_DIR]
"""
from __future__ import annotations

import argparse
import ast
import io
import py_compile
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
HEADER = ("#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"
          "# ko-to-en-paper: standalone script (reads no other file of the skill).\n")


def entries_and_modules():
    entries, modules = [], []
    for p in sorted(SRC.glob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        has_main = any(isinstance(n, ast.If) and "__main__" in ast.unparse(n.test) for n in tree.body)
        (entries if has_main else modules).append(p.stem)
    return entries, modules


class Module:
    def __init__(self, name: str, local: set):
        self.name = name
        self.text = (SRC / f"{name}.py").read_text(encoding="utf-8")
        tree = ast.parse(self.text)
        lines = self.text.splitlines(keepends=True)
        self.doc = ast.get_docstring(tree, clean=False)
        self.deps, self.imports, self.from_imports, self.blocks, self.body = [], set(), {}, [], []
        self.defined = set()
        for i, node in enumerate(tree.body):
            if i == 0 and isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant) \
                    and isinstance(node.value.value, str):
                continue
            src = "".join(lines[self._start(node) - 1:node.end_lineno])
            if isinstance(node, ast.ImportFrom):
                if node.module == "__future__":
                    continue
                if node.module in local:
                    self.deps.append(node.module)
                    continue
                for a in node.names:
                    self.from_imports.setdefault(node.module, set()).add(a.name if not a.asname else f"{a.name} as {a.asname}")
                continue
            if isinstance(node, ast.Import):
                for a in node.names:
                    self.imports.add(a.name if not a.asname else f"{a.name} as {a.asname}")
                continue
            if isinstance(node, ast.Try) and all(isinstance(b, (ast.Import, ast.ImportFrom)) for b in node.body):
                self.blocks.append(src)
                continue
            if isinstance(node, ast.Expr) and "sys.path" in ast.unparse(node):
                continue
            names = set()
            if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                names.add(node.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names |= {t.id for t in targets if isinstance(t, ast.Name)}
            refs = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} - names
            self.defined |= names
            self.body.append((src, names, refs))

    @staticmethod
    def _start(node):
        decos = getattr(node, "decorator_list", [])
        return min([node.lineno] + [d.lineno for d in decos])


def strip_docstrings(text: str) -> str:
    tree = ast.parse(text)
    lines = text.splitlines(keepends=True)
    edits = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            b = node.body
            if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) \
                    and isinstance(b[0].value.value, str):
                d = b[0]
                indent = lines[d.lineno - 1][:d.col_offset]
                edits.append((d.lineno, d.end_lineno, indent + "pass\n" if len(b) == 1 else ""))
    for start, end, rep in sorted(edits, reverse=True):
        lines[start - 1:end] = [rep] if rep else []
    return "".join(lines)


def strip_comments(text: str) -> str:
    lines = text.splitlines(keepends=True)
    spots = [t.start for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT]
    for row, col in reversed(spots):
        line = lines[row - 1]
        nl = "\n" if line.endswith("\n") else ""
        kept = line[:col].rstrip()
        lines[row - 1] = kept + nl if kept else None
    return "".join(x for x in lines if x is not None)


def bundle(entry: str, local: set) -> str:
    mods, order = {}, []

    def visit(name, stack=()):
        if name in order:
            return
        if name in stack:
            raise SystemExit(f"import cycle: {' -> '.join(stack + (name,))}")
        m = mods.setdefault(name, Module(name, local))
        for d in m.deps:
            visit(d, stack + (name,))
        order.append(name)

    visit(entry)
    seen = {}
    for name in order:
        for d in mods[name].defined:
            if d in seen and d != "main":
                raise SystemExit(f"{entry}: '{d}' is defined in both {seen[d]} and {name}")
            seen[d] = name
    # keep only the definitions the entry needs, directly or through other definitions
    keep = {name: [] for name in order}
    needed = set()
    for src, names, refs in mods[entry].body:
        keep[entry].append(src)
        needed |= refs
    chosen = set()
    changed = True
    while changed:
        changed = False
        for name in order[:-1]:
            for i, (src, names, refs) in enumerate(mods[name].body):
                if (name, i) in chosen or not (names & needed or not names):
                    continue
                chosen.add((name, i))
                needed |= refs
                changed = True
    for name in order[:-1]:
        keep[name] = [src for i, (src, _, _) in enumerate(mods[name].body) if (name, i) in chosen]
    used_text = "\n".join(s for name in order for s in keep[name])
    used_names = {n.id for n in ast.walk(ast.parse(used_text)) if isinstance(n, ast.Name)} | \
                 {n.value.id for n in ast.walk(ast.parse(used_text)) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    imports, froms, blocks = set(), {}, []
    for name in order:
        m = mods[name]
        imports |= {i for i in m.imports if i.split(" as ")[-1].split(".")[0] in used_names}
        for k, v in m.from_imports.items():
            v = {x for x in v if x.split(" as ")[-1] in used_names}
            if v:
                froms.setdefault(k, set()).update(v)
        blocks += [b for b in m.blocks if b not in blocks and any(w in used_names for w in ("etree",))]
    out = [HEADER, f'"""{mods[entry].doc}"""\n' if mods[entry].doc else "", "from __future__ import annotations\n\n"]
    out += [f"import {i}\n" for i in sorted(imports)]
    out += [f"from {k} import {', '.join(sorted(v))}\n" for k, v in sorted(froms.items())]
    out += ["\n"] + [b.rstrip() + "\n\n" for b in blocks]
    for name in order:
        if keep[name]:
            out.append("\n" + "\n\n".join(s.rstrip() for s in keep[name]) + "\n\n")
    code = "".join(out)
    body = code[code.index("from __future__"):]
    body = strip_comments(strip_docstrings(body))
    return code[:code.index("from __future__")] + body


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "plugins" / "ko-to-en-paper" / "skills" / "ko-to-en-paper" / "scripts"))
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    entries, modules = entries_and_modules()
    local = set(modules)
    total = 0
    rows = []
    for e in entries:
        code = bundle(e, local)
        path = out / f"{e}.py"
        path.write_text(code, encoding="utf-8", newline="\n")
        py_compile.compile(str(path), doraise=True)
        with tempfile.TemporaryDirectory() as tmp:
            lone = Path(tmp) / path.name
            lone.write_bytes(path.read_bytes())
            r = subprocess.run([sys.executable, "-I", str(lone), "--help"], capture_output=True, text=True, cwd=tmp)
            if r.returncode != 0:
                raise SystemExit(f"{e}: --help failed when run alone:\n{r.stderr[-800:]}")
        size = len(code.encode("utf-8"))
        total += size
        rows.append((e, size))
    built = {f"{e}.py" for e in entries}
    for stale in sorted(out.glob("*.py")):
        if stale.name not in built:
            stale.unlink()
            print(f"removed stale {stale.name}")
    for cache in out.glob("__pycache__"):
        for f in cache.iterdir():
            f.unlink()
        cache.rmdir()
    for e, size in sorted(rows, key=lambda r: -r[1]):
        print(f"{e:22s} {size / 1024:6.1f} KB")
    print(f"{len(rows)} scripts, {total / 1024:.1f} KB in all -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
