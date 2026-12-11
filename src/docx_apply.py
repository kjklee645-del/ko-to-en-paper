#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
docx_apply.py - put the English back into a Word (.docx) manuscript without
touching anything else.

  python docx_apply.py paper.docx paper.en.seg.md [more.en.seg.md ...]
         [-o paper_EN.docx] [--ko-seg paper.ko.seg.md] [--comments] [--keep-revisions]

In an English segment file "@@ <id>" + English replaces the paragraph,
"@@ <id> DELETE" removes it, a missing id keeps it. Keep every ⟦n⟧ exactly once.
Tracked changes are accepted (use --keep-revisions to leave those outside the
translated paragraphs). Field results 그림/표/식 become Fig./Table/Eq.
Requires Python 3.8+ and lxml.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from segfile import read_en_files, read_segfile, utf8_console
from docxcore import docx_apply, etree


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("en_seg", nargs="+")
    ap.add_argument("-o", "--output")
    ap.add_argument("--ko-seg", help="the .ko.seg.md file, to confirm the source did not change")
    ap.add_argument("--comments", action="store_true")
    ap.add_argument("--keep-revisions", action="store_true",
                    help="leave tracked changes outside the translated paragraphs as they are")
    args = ap.parse_args(argv)
    if etree is None:
        print("lxml is required for .docx: pip install lxml")
        return 2
    src = Path(args.source)
    en = read_en_files([Path(p) for p in args.en_seg])
    ko_meta = read_segfile(Path(args.ko_seg))[0] if args.ko_seg else None
    out = Path(args.output) if args.output else Path(f"{src.stem}_EN{src.suffix}")
    log = docx_apply(src, en, out, args.comments, ko_meta, args.keep_revisions)
    print(f"wrote {out}")
    log.dump("apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
