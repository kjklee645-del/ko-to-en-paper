#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
docx_extract.py - split a Word (.docx) manuscript into translation segments.

  python docx_extract.py paper.docx [-o paper.ko.seg.md] [--comments] [--media DIR]

Writes the segment file (UTF-8): "@@ <id> translate|keep <lang> attrs" lines start
segments. Inline markup: ⟦n⟧ = object kept as is (equation, image, field, footnote
mark, tab, break, comment anchor); ⟨b⟩ ⟨i⟩ ⟨u⟩ ⟨sup⟩ ⟨sub⟩ = formatting relative to
the paragraph's main text; ⟨sN⟩ = other formatting copied from the source run.
--media DIR also copies the figures in reading order (to read their labels).
Requires Python 3.8+ and lxml.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

from segfile import EN_TOKEN_RE, utf8_console, write_segfile
from docxcore import W, docx_extract, etree


def copy_media(source: str, output: str | None) -> int:
    """Copy the images of a .docx in reading order, with the caption that follows each one."""
    src = Path(source)
    out = Path(output or (src.stem + "_media"))
    out.mkdir(parents=True, exist_ok=True)
    z = zipfile.ZipFile(src)
    rels = {}
    if "word/_rels/document.xml.rels" in z.namelist():
        for r in etree.fromstring(z.read("word/_rels/document.xml.rels")):
            rels[r.get("Id")] = r.get("Target")
    paras = list(etree.fromstring(z.read("word/document.xml")).iter(W + "p"))
    r_embed = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
    n = 0
    for idx, p in enumerate(paras):
        for rid in [el.get(r_embed) for el in p.iter() if el.get(r_embed)]:
            target = rels.get(rid)
            if not target:
                continue
            name = "word/" + target.lstrip("/") if not target.startswith("word/") else target
            name = name.replace("word//", "word/").replace("word/../", "")
            if name not in z.namelist():
                continue
            n += 1
            caption = ""
            for q in paras[idx + 1: idx + 4]:
                t = "".join(x.text or "" for x in q.iter(W + "t")).strip()
                if t:
                    caption = t
                    break
            dest = out / f"fig{n:02d}_{Path(name).name}"
            dest.write_bytes(z.read(name))
            print(f"{dest.name}  (d:{idx:04d})  next text: {caption[:70]}")
    print(f"{n} image(s) -> {out}. Open them: English labels inside figures are the author's own terms; "
          "Korean text inside figures must be redrawn.")
    return 0



def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("-o", "--output")
    ap.add_argument("--comments", action="store_true", help="also segment Word comments")
    ap.add_argument("--media", metavar="DIR", help="also copy the figures in reading order to DIR")
    args = ap.parse_args(argv)
    if etree is None:
        print("lxml is required for .docx: pip install lxml")
        return 2
    src = Path(args.source)
    meta, segs, log = docx_extract(src, args.comments)
    out = Path(args.output) if args.output else Path(src.stem + ".ko.seg.md")
    write_segfile(out, meta, segs)
    n_tr = sum(1 for s in segs if s["action"] == "translate")
    chars = sum(len(EN_TOKEN_RE.sub("", s["text"])) for s in segs if s["action"] == "translate")
    print(f"wrote {out}: {len(segs)} segments, {n_tr} to translate ({chars:,} characters)")
    log.dump("notes")
    if args.media:
        copy_media(args.source, args.media)
    return 0


if __name__ == "__main__":
    sys.exit(main())
