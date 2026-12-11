#!/usr/bin/env python3
# -*- coding: utf-8 -*-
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
import sys
from pathlib import Path

from segfile import EN_TOKEN_RE, read_en_files, read_segfile, utf8_console, write_segfile
from textseg import textfile_apply, textfile_extract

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
