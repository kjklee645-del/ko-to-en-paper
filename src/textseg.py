#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""textseg - Markdown / LaTeX / plain text blocks: extract and apply."""
from __future__ import annotations

import re
from pathlib import Path

from segfile import HANGUL_RE, Log, lang_of, sha256_of

def protected_lines(lines: list[str], fmt: str) -> list[bool]:
    prot = [False] * len(lines)
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        end_pat = None
        if fmt == "md":
            if re.match(r"^(```|~~~)", s):
                end_pat = re.compile(r"^" + re.escape(s[:3]))
            elif s.startswith("<!--") and "-->" not in s:
                end_pat = re.compile(r"-->")
            elif s == "$$" or (s.startswith("$$") and s.count("$$") == 1):
                end_pat = re.compile(r"\$\$")
        else:
            m = re.match(r"^\\begin\{(verbatim|lstlisting|comment|minted)\*?\}", s)
            if m:
                end_pat = re.compile(r"\\end\{" + m.group(1))
        if end_pat is None:
            i += 1
            continue
        j = i + 1
        while j < n and not end_pat.search(lines[j]):
            j += 1
        for k in range(i, min(j, n - 1) + 1):
            prot[k] = True
        i = j + 1
    return prot


def text_blocks(text: str, fmt: str) -> list[tuple[int, int]]:
    lines = text.split("\n")
    prot = protected_lines(lines, fmt)
    blocks, start = [], None
    for i, ln in enumerate(lines):
        blank = ln.strip() == "" and not prot[i]
        if blank:
            if start is not None:
                blocks.append((start, i - 1))
                start = None
        elif start is None:
            start = i
    if start is not None:
        blocks.append((start, len(lines) - 1))
    return blocks


def strip_tex_comments(s: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in s.split("\n"))


def strip_html_comments(s: str) -> str:
    return re.sub(r"<!--.*?-->", "", s, flags=re.S)


def block_kind(block: str, fmt: str) -> dict:
    s = block.lstrip()
    attrs = {}
    if fmt == "md":
        if s.startswith("#"):
            attrs["kind"] = "heading"
        elif s.startswith("|"):
            attrs["kind"] = "table"
        elif s.startswith(("```", "~~~")):
            attrs["kind"] = "code"
        elif s.startswith("$$"):
            attrs["kind"] = "math"
        elif s.startswith("<!--"):
            attrs["kind"] = "comment"
        elif re.match(r"^([-*+]|\d+\.)\s", s):
            attrs["kind"] = "list"
    else:
        envs = re.findall(r"\\begin\{([A-Za-z*]+)\}", block)
        if envs:
            attrs["env"] = ",".join(dict.fromkeys(envs))
        m = re.match(r"\\((?:sub)*section|chapter|paragraph|title|caption)\*?\{", s)
        if m:
            attrs["kind"] = m.group(1)
    return attrs


def textfile_extract(src: Path) -> tuple[dict, list[dict], Log]:
    log = Log()
    fmt = "tex" if src.suffix.lower() == ".tex" else "md"
    text = src.read_text(encoding="utf-8-sig")
    lines = text.split("\n")
    segments = []
    for n, (a, b) in enumerate(text_blocks(text, fmt), start=1):
        block = "\n".join(lines[a:b + 1])
        visible = strip_tex_comments(block) if fmt == "tex" else strip_html_comments(block)
        attrs = block_kind(block, fmt)
        action = "translate" if HANGUL_RE.search(visible) else "keep"
        if action == "keep" and HANGUL_RE.search(block):
            attrs["ko-comment"] = 1
        if fmt == "tex" and re.search(r"\\usepackage(\[[^\]]*\])?\{kotex\}", block):
            log.add(f"p:{n:04d}: remove \\usepackage{{kotex}} (and Korean font settings) in the English version")
        segments.append({"id": f"p:{n:04d}", "action": action, "lang": lang_of(visible), "attrs": attrs, "text": block})
    meta = {"source": src.name, "format": fmt, "sha256": sha256_of(src)}
    return meta, segments, log


def textfile_apply(src: Path, en: dict, out: Path, ko_meta: dict | None) -> Log:
    log = Log()
    if ko_meta and ko_meta.get("sha256") and ko_meta["sha256"] != sha256_of(src):
        log.add("WARNING: the source file changed after extraction; block ids may not match. Re-run extract.")
    fmt = "tex" if src.suffix.lower() == ".tex" else "md"
    text = src.read_text(encoding="utf-8-sig")
    lines = text.split("\n")
    blocks = text_blocks(text, fmt)
    out_lines: list[str] = []
    prev_end = -1
    applied = deleted = 0
    for n, (a, b) in enumerate(blocks, start=1):
        out_lines.extend(lines[prev_end + 1:a])
        seg = en.get(f"p:{n:04d}")
        if seg is None or "keep" in seg["flags"]:
            out_lines.extend(lines[a:b + 1])
        elif seg["delete"]:
            deleted += 1
        else:
            out_lines.extend(seg["text"].split("\n"))
            applied += 1
        prev_end = b
    out_lines.extend(lines[prev_end + 1:])
    out.write_text("\n".join(out_lines), encoding="utf-8", newline="\n")
    log.add(f"applied {applied} block(s), deleted {deleted}")
    return log
