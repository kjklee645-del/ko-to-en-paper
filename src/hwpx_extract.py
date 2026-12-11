#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hwpx_extract.py - split a Hangul (.hwpx) manuscript into translation segments.

  python hwpx_extract.py paper.hwpx [-o paper.ko.seg.md] [--comments]

Every paragraph with text becomes a segment, including table cells, footnotes,
endnotes and captions (ids s<section>:<paragraph>). Inline markup: ⟦n⟧ = object kept
as is (equation, table or picture anchor, footnote mark, field, tab, line break ...);
⟨sN⟩ ... ⟨/sN⟩ = text with another character shape (the fmt attribute says which:
bold, italic, supscript, size, color ...). Memos are left out unless --comments.
Save .hwp files as .hwpx in Hangul first.
Requires Python 3.8+ and lxml.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from segfile import EN_TOKEN_RE, utf8_console, write_segfile
from hwpxcore import etree, hwpx_extract


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("-o", "--output")
    ap.add_argument("--comments", action="store_true", help="also extract memo and hidden-comment paragraphs")
    args = ap.parse_args(argv)
    if etree is None:
        print("lxml is required for .hwpx: pip install lxml")
        return 2
    src = Path(args.source)
    if src.suffix.lower() != ".hwpx":
        print("this script reads .hwpx; save .hwp files as .hwpx in Hangul (File > Save As > HWPX)")
        return 2
    meta, segs, log = hwpx_extract(src, args.comments)
    out = Path(args.output) if args.output else Path(src.stem + ".ko.seg.md")
    write_segfile(out, meta, segs)
    n_tr = sum(1 for s in segs if s["action"] == "translate")
    chars = sum(len(EN_TOKEN_RE.sub("", s["text"])) for s in segs if s["action"] == "translate")
    print(f"wrote {out}: {len(segs)} segments, {n_tr} to translate ({chars:,} characters)")
    log.dump("notes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
