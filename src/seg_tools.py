#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seg_tools.py - work on segment files: split into parts, list what is left,
count, and change one English rendering everywhere.

  python seg_tools.py split paper.ko.seg.md [--max-chars 6000]
  python seg_tools.py todo paper.ko.seg.md paper.en*.seg.md [--limit 40]
  python seg_tools.py stats paper.ko.seg.md
  python seg_tools.py replace paper.en*.seg.md --from "queue size" --to "queue length"
         [--ids d:0012,d:0040] [--case-sensitive] [--dry-run]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from segfile import EN_TOKEN_RE, HEADER_RE, expand_paths, read_en_files, read_segfile, utf8_console, write_segfile


def heading_like(seg: dict, fmt: str) -> bool:
    a = seg["attrs"]
    if fmt == "docx":
        st = (a.get("style") or "").lower()
        return st.startswith("heading") or st in ("title",)
    return a.get("kind") in ("heading", "section", "chapter", "subsection") or "section" in a.get("kind", "")


def cmd_split(args) -> int:
    path = Path(args.ko_seg)
    meta, segs, order = read_segfile(path)
    fmt = meta.get("format", "docx")
    parts, cur, size = [], [], 0
    for sid in order:
        s = segs[sid]
        n = len(EN_TOKEN_RE.sub("", s["text"])) if s["action"] == "translate" else 0
        if cur and size + n > args.max_chars and heading_like(s, fmt):
            parts.append(cur)
            cur, size = [], 0
        if cur and size > args.max_chars * 1.6:
            parts.append(cur)
            cur, size = [], 0
        cur.append(s)
        size += n
    if cur:
        parts.append(cur)
    stem = path.name.replace(".ko.seg.md", "")
    for k, part in enumerate(parts, start=1):
        out = path.with_name(f"{stem}.ko.part{k:02d}.seg.md")
        segs_out = [{"id": s["id"], "action": s["action"] or "keep", "lang": s["lang"] or "none",
                     "attrs": s["attrs"], "text": s["text"]} for s in part]
        write_segfile(out, meta, segs_out)
        chars = sum(len(EN_TOKEN_RE.sub("", s["text"])) for s in part if s["action"] == "translate")
        print(f"{out.name}: {len(part)} segments, {chars:,} characters to translate, starts at {part[0]['id']}")
    return 0


def cmd_todo(args) -> int:
    _, segs, order = read_segfile(Path(args.ko_seg))
    en = read_en_files([Path(p) for p in args.en_seg])
    missing = [sid for sid in order if segs[sid]["action"] == "translate" and sid not in en]
    print(f"{len(missing)} segment(s) still to translate")
    for sid in missing[: args.limit]:
        print(f"  {sid}  {EN_TOKEN_RE.sub('', segs[sid]['text'])[:70]}")
    return 0 if not missing else 1


def cmd_stats(args) -> int:
    meta, segs, order = read_segfile(Path(args.ko_seg))
    by = {}
    for sid in order:
        key = (segs[sid]["action"], segs[sid]["lang"])
        by[key] = by.get(key, 0) + 1
    print(f"{meta.get('source')} ({meta.get('format')}): {len(order)} segments")
    for (a, lang), c in sorted(by.items()):
        print(f"  {a or '-':9s} {lang or '-':6s} {c}")
    return 0


def cmd_replace(args) -> int:
    """Change one English rendering to another in every English segment file at once."""
    flags = 0 if args.case_sensitive else re.I
    pat = re.compile(r"(?<![A-Za-z])" + re.escape(args.find) + r"(?![A-Za-z])", flags)
    only = set(args.ids.split(",")) if args.ids else None
    total = 0
    for path in expand_paths(args.en_seg):
        lines = path.read_text(encoding="utf-8").split("\n")
        cur = None
        changed = []
        for k, line in enumerate(lines):
            m = HEADER_RE.match(line)
            if m:
                cur = m.group(1)
                continue
            if cur is None or line.startswith("<!--") or (only and cur not in only):
                continue

            def rep(mm, to=args.to):
                if args.case_sensitive:
                    return to
                if mm.group(0)[:1].isupper() and to[:1].islower():
                    return to[:1].upper() + to[1:]
                if mm.group(0)[:1].islower() and args.find[:1].isupper() and to[:1].isupper() and to[1:2].islower():
                    return to[:1].lower() + to[1:]  # "Delay" -> "Delay time" typed capitalized; mid-sentence "delay" -> "delay time"
                return to

            new, n = pat.subn(rep, line)
            if n:
                total += n
                pos = pat.search(line).start()
                a, b = max(0, pos - 30), pos + len(args.find) + 30
                changed.append((cur, n, line[a:b], new[a:a + (b - a) + len(args.to) - len(args.find)]))
                if not args.dry_run:
                    lines[k] = new
        for cid, n, old, new in changed:
            print(f"{path.name} {cid}: {n}x  ...{old}... -> ...{new}...")
        if changed and not args.dry_run:
            path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"{'would change' if args.dry_run else 'changed'} {total} occurrence(s) of '{args.find}' -> '{args.to}'")
    return 0


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("split")
    a.add_argument("ko_seg")
    a.add_argument("--max-chars", type=int, default=6000)
    a.set_defaults(func=cmd_split)
    a = sub.add_parser("todo")
    a.add_argument("ko_seg")
    a.add_argument("en_seg", nargs="*")
    a.add_argument("--limit", type=int, default=40)
    a.set_defaults(func=cmd_todo)
    a = sub.add_parser("stats")
    a.add_argument("ko_seg")
    a.set_defaults(func=cmd_stats)
    a = sub.add_parser("replace", help="change one English rendering everywhere in the English segment files")
    a.add_argument("en_seg", nargs="+")
    a.add_argument("--from", dest="find", required=True)
    a.add_argument("--to", required=True)
    a.add_argument("--ids", help="comma-separated segment ids to limit the change to")
    a.add_argument("--case-sensitive", action="store_true")
    a.add_argument("--dry-run", action="store_true", help="show what would change without writing")
    a.set_defaults(func=cmd_replace)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
