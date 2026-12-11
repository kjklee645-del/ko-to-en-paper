#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""
seg_text.py - Markdown, LaTeX and plain-text manuscripts: extract translation
segments (blocks separated by blank lines) and put the English back.

  python seg_text.py extract paper.tex [-o paper.ko.seg.md]
  python seg_text.py apply paper.tex paper.en.seg.md [more.en.seg.md ...]
         [-o paper_EN.tex] [--ko-seg paper.ko.seg.md]

Fenced code, HTML comments, verbatim and math environments stay as they are.
Segment file: "@@ <id> ..." lines start segments; in an English file "@@ <id>" +
English replaces the block, "@@ <id> DELETE" removes it, a missing id keeps it.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import re
import sys
from pathlib import Path


HANGUL_RE = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")

LATIN_RE = re.compile(r"[A-Za-z]")

HEADER_RE = re.compile(r"^@@ (\S+)(.*)$")

ATTR_RE = re.compile(r'(\w[\w-]*)=("([^"]*)"|\S+)')

EN_TOKEN_RE = re.compile(r"⟦(\d+)⟧|⟨(/?)(b|i|u|sup|sub|s\d+)⟩")

def utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def lang_of(text: str) -> str:
    ko = len(HANGUL_RE.findall(text))
    la = len(LATIN_RE.findall(text))
    if ko == 0 and la == 0:
        return "none"
    if ko == 0:
        return "en"
    if la == 0 or ko >= la:
        return "ko"
    return "mixed"

class Log:
    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, msg: str) -> None:
        self.items.append(msg)

    def dump(self, title: str) -> None:
        if self.items:
            print(f"\n[{title}] {len(self.items)} note(s)")
            for m in self.items[:200]:
                print("  -", m)
            if len(self.items) > 200:
                print(f"  ... {len(self.items) - 200} more")

def fmt_attrs(attrs: dict) -> str:
    out = []
    for k, v in attrs.items():
        v = str(v)
        out.append(f'{k}="{v}"' if (" " in v or not v) else f"{k}={v}")
    return " ".join(out)

def write_segfile(path: Path, meta: dict, segments: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(
            "<!-- ko-to-en-paper segments v1 | source={source} | format={format} | sha256={sha256} -->\n".format(**meta)
        )
        f.write(
            "<!-- Translate the text under each '@@' line. Keep ⟦n⟧ and ⟨tags⟩. "
            "'@@ <id> DELETE' removes a paragraph. Ids you leave out stay unchanged. -->\n\n"
        )
        for s in segments:
            head = f"@@ {s['id']} {s['action']} {s['lang']}"
            attrs = fmt_attrs(s.get("attrs", {}))
            if attrs:
                head += " " + attrs
            f.write(head + "\n")
            body = s["text"]
            body = "\n".join(("\\" + ln) if ln.startswith("@@ ") else ln for ln in body.split("\n"))
            f.write(body + "\n\n")

def parse_header_rest(rest: str) -> tuple[list[str], dict]:
    words, attrs = [], {}
    pos = 0
    rest = rest.strip()
    while pos < len(rest):
        m = ATTR_RE.match(rest, pos)
        if m:
            attrs[m.group(1)] = m.group(3) if m.group(3) is not None else m.group(2)
            pos = m.end()
        else:
            nxt = rest.find(" ", pos)
            if nxt == -1:
                nxt = len(rest)
            words.append(rest[pos:nxt])
            pos = nxt
        while pos < len(rest) and rest[pos] == " ":
            pos += 1
    return words, attrs

def read_segfile(path: Path) -> tuple[dict, dict, list[str]]:
    meta: dict = {}
    segs: dict = {}
    order: list[str] = []
    cur = None
    buf: list[str] = []

    def finish():
        if cur is None:
            return
        while buf and buf[-1].strip() == "":
            buf.pop()
        lines = [ln[1:] if ln.startswith("\\@@ ") else ln for ln in buf]
        cur["text"] = "\n".join(lines)
        if cur["id"] not in segs:
            order.append(cur["id"])
        segs[cur["id"]] = cur

    with open(path, encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.rstrip("\n").rstrip("\r")
            if line.startswith("<!-- ko-to-en-paper segments"):
                for part in line.strip("<!-> ").split("|"):
                    if "=" in part:
                        k, v = part.strip().split("=", 1)
                        meta[k.strip()] = v.strip()
                continue
            if cur is None and line.startswith("<!--"):
                continue
            m = HEADER_RE.match(line)
            if m:
                finish()
                words, attrs = parse_header_rest(m.group(2))
                flags = [w for w in words if w]
                cur = {
                    "id": m.group(1),
                    "flags": flags,
                    "attrs": attrs,
                    "delete": any(w.upper() == "DELETE" for w in flags),
                    "action": next((w for w in flags if w in ("translate", "keep")), ""),
                    "lang": next((w for w in flags if w in ("ko", "en", "mixed", "none")), ""),
                }
                buf = []
                continue
            if cur is not None:
                buf.append(line)
    finish()
    return meta, segs, order

def expand_paths(paths: list) -> list:
    out = []
    for p in paths:
        p = Path(p)
        if not p.exists() and any(ch in str(p) for ch in "*?["):
            hits = sorted(Path(x) for x in glob.glob(str(p)))
            if hits:
                out += hits
                continue
        out.append(p)
    return out

def read_en_files(paths: list[Path]) -> dict:
    merged: dict = {}
    for p in expand_paths(paths):
        _, segs, _ = read_segfile(p)
        merged.update(segs)
    return merged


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


TEXT_EXT = (".md", ".markdown", ".tex", ".txt")

def cmd_extract(args) -> int:
    src = Path(args.source)
    if src.suffix.lower() not in TEXT_EXT:
        print(f"unsupported file type: {src.suffix} (this script reads .md, .tex and .txt)")
        return 2
    meta, segs, log = textfile_extract(src)
    out = Path(args.output) if args.output else Path(src.stem + ".ko.seg.md")
    write_segfile(out, meta, segs)
    n_tr = sum(1 for s in segs if s["action"] == "translate")
    chars = sum(len(EN_TOKEN_RE.sub("", s["text"])) for s in segs if s["action"] == "translate")
    print(f"wrote {out}: {len(segs)} segments, {n_tr} to translate ({chars:,} characters)")
    log.dump("notes")
    return 0

def cmd_apply(args) -> int:
    src = Path(args.source)
    en = read_en_files([Path(p) for p in args.en_seg])
    ko_meta = read_segfile(Path(args.ko_seg))[0] if args.ko_seg else None
    out = Path(args.output) if args.output else Path(f"{src.stem}_EN{src.suffix}")
    log = textfile_apply(src, en, out, ko_meta)
    print(f"wrote {out}")
    log.dump("apply")
    return 0

def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("extract")
    a.add_argument("source")
    a.add_argument("-o", "--output")
    a.set_defaults(func=cmd_extract)
    a = sub.add_parser("apply")
    a.add_argument("source")
    a.add_argument("en_seg", nargs="+")
    a.add_argument("-o", "--output")
    a.add_argument("--ko-seg", help="the .ko.seg.md file, to confirm the source did not change")
    a.set_defaults(func=cmd_apply)
    args = ap.parse_args(argv)
    return args.func(args)

if __name__ == "__main__":
    sys.exit(main())

