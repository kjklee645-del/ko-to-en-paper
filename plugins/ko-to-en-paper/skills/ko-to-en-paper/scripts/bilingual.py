#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""
bilingual.py - side-by-side review file (Korean | English) for the author.

  python bilingual.py paper.ko.seg.md paper.en.seg.md [more.en.seg.md ...] -o paper_bilingual.docx
  python bilingual.py paper.ko.seg.md paper.en.seg.md -o paper_bilingual.md

Rows follow the source order. Objects show as [그림], [수식], [각주] ...; formatting
tags are removed so the text reads cleanly. Only segments that were translated,
deleted or are still untranslated are listed (English-only parts are skipped).
No third-party packages needed.
"""
from __future__ import annotations

import argparse
import glob
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape


HEADER_RE = re.compile(r"^@@ (\S+)(.*)$")

ATTR_RE = re.compile(r'(\w[\w-]*)=("([^"]*)"|\S+)')

def utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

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


LABELS = {
    "drawing": "그림", "AlternateContent": "그림", "pict": "그림", "object": "개체", "oMath": "수식",
    "oMathPara": "수식", "footnoteReference": "각주", "endnoteReference": "미주", "commentReference": "메모",
    "tab": "탭", "br": "줄바꿈", "cr": "줄바꿈", "hyperlink": "링크", "sdt": "콘텐츠 컨트롤", "sym": "기호",
    "citation-field": "인용 필드", "bookmarkStart": "책갈피", "bookmarkEnd": "책갈피",
    "commentRangeStart": "메모 범위", "commentRangeEnd": "메모 범위",
}

def readable(text: str, ph_attr: str) -> str:
    kinds = {}
    for part in (ph_attr or "").split(","):
        if ":" in part:
            k, v = part.split(":", 1)
            kinds[k] = v
    def label(m):
        kind = kinds.get(m.group(1), "")
        if kind.startswith("field:"):
            return f"[필드 {kind[6:]}]"
        return f"[{LABELS.get(kind, kind or '개체')}]"
    t = re.sub(r"⟦(\d+)⟧", label, text)
    return re.sub(r"⟨/?(b|i|u|sup|sub|s\d+)⟩", "", t)

def rows_for(ko_path: Path, en_paths: list[Path], only_done: bool = False):
    meta, ko, order = read_segfile(ko_path)
    en = read_en_files(en_paths)
    rows = []
    for sid in order:
        s = ko[sid]
        e = en.get(sid)
        if s["action"] != "translate" and e is None:
            continue
        where = s["attrs"].get("style") or s["attrs"].get("kind") or s["attrs"].get("where") or ""
        if s["attrs"].get("where") == "table":
            where = f"표{s['attrs'].get('tbl')} r{s['attrs'].get('r')}c{s['attrs'].get('c')}"
        ph = s["attrs"].get("ph", "")
        if e is None:
            if only_done:
                continue
            en_txt = "(미번역)"
        elif e["delete"]:
            en_txt = "(삭제)"
        else:
            en_txt = readable(e["text"], ph)
        rows.append((sid, where, readable(s["text"], ph), en_txt))
    return meta, rows

def write_md(path: Path, meta: dict, rows) -> None:
    out = [f"# 대역 검토: {meta.get('source', '')}", "", "| id | 위치 | 한국어 | English |", "|---|---|---|---|"]
    for sid, where, ko, en in rows:
        c = lambda s: s.replace("|", "\\|").replace("\n", "<br>")
        out.append(f"| {sid} | {c(where)} | {c(ko)} | {c(en)} |")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")

def cell(text: str, width: int, bold: bool = False, shade: str | None = None) -> str:
    paras = []
    for line in text.split("\n"):
        rpr = '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Malgun Gothic"/>' \
              + ("<w:b/>" if bold else "") + '<w:sz w:val="18"/></w:rPr>'
        paras.append(f'<w:p><w:pPr><w:spacing w:after="0"/></w:pPr><w:r>{rpr}<w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>')
    shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""
    return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shd}</w:tcPr>{"".join(paras)}</w:tc>'

def write_docx(path: Path, meta: dict, rows) -> None:
    widths = (1100, 900, 6000, 6000)
    head = "".join(cell(h, w, True, "D9D9D9") for h, w in zip(("id", "위치", "한국어", "English"), widths))
    body = []
    for sid, where, ko, en in rows:
        shade = "FFF2CC" if en in ("(미번역)",) else ("EDEDED" if en == "(삭제)" else None)
        body.append("<w:tr>" + cell(sid, widths[0]) + cell(where, widths[1]) + cell(ko, widths[2]) + cell(en, widths[3], shade=shade) + "</w:tr>")
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    title = escape(f"대역 검토: {meta.get('source', '')}")
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        f'<w:p><w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr><w:t>{title}</w:t></w:r></w:p>'
        '<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblLayout w:type="fixed"/>'
        '<w:tblBorders><w:top w:val="single" w:sz="4" w:color="999999"/><w:left w:val="single" w:sz="4" w:color="999999"/>'
        '<w:bottom w:val="single" w:sz="4" w:color="999999"/><w:right w:val="single" w:sz="4" w:color="999999"/>'
        '<w:insideH w:val="single" w:sz="4" w:color="999999"/><w:insideV w:val="single" w:sz="4" w:color="999999"/></w:tblBorders>'
        f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid>'
        f'<w:tr><w:trPr><w:tblHeader/></w:trPr>{head}</w:tr>{"".join(body)}</w:tbl>'
        '<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
        '<w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720" w:header="360" w:footer="360" w:gutter="0"/></w:sectPr>'
        '</w:body></w:document>'
    )
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)

def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ko_seg")
    ap.add_argument("en_seg", nargs="+")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--only-done", action="store_true", help="list only translated or deleted segments")
    args = ap.parse_args(argv)
    meta, rows = rows_for(Path(args.ko_seg), [Path(p) for p in args.en_seg], args.only_done)
    out = Path(args.output)
    if out.suffix.lower() == ".docx":
        write_docx(out, meta, rows)
    else:
        write_md(out, meta, rows)
    todo = sum(1 for r in rows if r[3] == "(미번역)")
    print(f"wrote {out}: {len(rows)} rows ({todo} still untranslated)")
    return 0

if __name__ == "__main__":
    sys.exit(main())

