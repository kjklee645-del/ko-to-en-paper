#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hwpx_apply.py - put the English back into a Hangul (.hwpx) manuscript without
touching anything else.

  python hwpx_apply.py paper.hwpx paper.en.seg.md [more.en.seg.md ...]
         [-o paper_EN.hwpx] [--ko-seg paper.ko.seg.md]

In an English segment file "@@ <id>" + English replaces the paragraph,
"@@ <id> DELETE" removes it (a paragraph that must stay keeps only its objects),
a missing id keeps it. Keep every ⟦n⟧ exactly once; ⟨sN⟩ must be one of the
paragraph's own shapes. Line layout is recalculated when Hangul opens the file.
Requires Python 3.8+ and lxml.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from segfile import read_en_files, read_segfile, utf8_console
from hwpxcore import etree, hwpx_apply


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("en_seg", nargs="+")
    ap.add_argument("-o", "--output")
    ap.add_argument("--ko-seg", help="the .ko.seg.md file, to confirm the source did not change")
    args = ap.parse_args(argv)
    if etree is None:
        print("lxml is required for .hwpx: pip install lxml")
        return 2
    src = Path(args.source)
    en = read_en_files([Path(p) for p in args.en_seg])
    ko_meta = read_segfile(Path(args.ko_seg))[0] if args.ko_seg else None
    out = Path(args.output) if args.output else Path(f"{src.stem}_EN{src.suffix}")
    log = hwpx_apply(src, en, out, ko_meta)
    print(f"wrote {out}")
    log.dump("apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
