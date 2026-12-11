#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
response_items.py - prepare a point-by-point response to reviewers.

  python response_items.py split decision_letter.docx|.txt|.md [-o paper.items.md]
  python response_items.py changes revised.docx [-o paper.changes.md]

split   cuts the editor's and reviewers' comments into numbered items
        (E.1, R1.1, R1.2, R2.1 ...). Blocks start at lines such as "Reviewer #1",
        "Referee 2", "심사위원 1", "Editor" or "Associate Editor"; items start at
        "1.", "1)", "(1)", "Comment 1:", "Q1", bullets or Word list paragraphs.
        Text before the first numbered item of a block becomes <block>.G
        (general comments). Check the result: merge or split items by hand if needed.
changes lists the tracked insertions and deletions and the comments of the
        revised manuscript, with the section each one is in, to quote in the response.
Standard library only.
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from segfile import utf8_console

WN = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
BLOCK_RE = re.compile(r"^\W*(?:comments?\s+(?:from|by|of)\s+(?:the\s+)?)?(?:(reviewer|referee)\s*#?\s*(\d+|[A-Z]\b|[IVX]+\b)"
                      r"|(심사\s*위원|심사자)\s*#?\s*(\d+)|((?:associate|handling|academic|section|guest)?\s*editor\b|편집\s*위원장?|편집장))", re.I)
ITEM_RE = re.compile(r"^\W{0,3}(?:(?:comment|point|issue|remark|question|q|질문|의견|지적\s*사항)\s*#?\s*)?\(?(\d{1,3})\s*[).:\]]\s*|^\s*[-•*–]\s+", re.I)
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}


def docx_paragraphs(path: Path) -> list:
    """(text, is_list_item) for every paragraph of the main document."""
    z = zipfile.ZipFile(path)
    root = ET.fromstring(z.read("word/document.xml"))
    list_styles = set()  # numbering can come from the paragraph style (List Number, List Bullet ...)
    if "word/styles.xml" in z.namelist():
        for st in ET.fromstring(z.read("word/styles.xml")).iter(WN + "style"):
            name = st.find(WN + "name")
            if st.find(f"{WN}pPr/{WN}numPr") is not None or (name is not None and "list" in name.get(WN + "val", "").lower()):
                list_styles.add(st.get(WN + "styleId"))
    out = []
    for p in root.iter(WN + "p"):
        parts = []
        for el in p.iter():
            if el.tag == WN + "t":
                parts.append(el.text or "")
            elif el.tag == WN + "tab":
                parts.append("\t")
            elif el.tag in (WN + "br", WN + "cr"):
                parts.append("\n")
        ps = p.find(f"{WN}pPr/{WN}pStyle")
        is_list = p.find(f"{WN}pPr/{WN}numPr") is not None or (ps is not None and ps.get(WN + "val") in list_styles)
        out.append(("".join(parts), is_list))
    return out


def block_key(m) -> str:
    if m.group(1):
        n = m.group(2).upper()
        return f"R{ROMAN.get(n, n if n.isdigit() else ord(n) - 64)}"
    if m.group(3):
        return f"R{m.group(4)}"
    return "AE" if re.search(r"associate|handling|section|guest", m.group(5), re.I) else "E"


def split_items(paras: list) -> list:
    items, block, cur, counts = [], None, None, {}
    for text, is_list in paras:
        for line in text.split("\n") if not is_list else [text]:
            s = line.strip()
            if not s:
                continue
            m = BLOCK_RE.match(s)
            if m and len(s) < 80:
                block, cur = block_key(m), None
                rest = s[m.end():].strip(" :*#-–")
                if rest and len(rest.split()) > 3:
                    cur = {"id": f"{block}.G", "block": block, "text": rest}
                    items.append(cur)
                continue
            if block is None:
                continue
            im = ITEM_RE.match(s)
            if im or is_list:
                counts[block] = int(im.group(1)) if im and im.group(1) else counts.get(block, 0) + 1
                n = counts[block]
                cur = {"id": f"{block}.{n}", "block": block, "text": s[im.end():].strip() if im else s}
                items.append(cur)
            elif cur is not None:
                cur["text"] += "\n" + s
            else:
                cur = {"id": f"{block}.G", "block": block, "text": s}
                items.append(cur)
    seen = {}
    for it in items:  # keep ids unique if a reviewer restarts numbering
        k = seen.get(it["id"], 0)
        seen[it["id"]] = k + 1
        if k:
            it["id"] = f"{it['id']}-{k + 1}"
    return items


def cmd_split(args) -> int:
    src = Path(args.source)
    if src.suffix.lower() == ".docx":
        paras = docx_paragraphs(src)
    else:
        paras = [(ln, False) for ln in src.read_text(encoding="utf-8-sig").splitlines()]
    items = split_items(paras)
    out = Path(args.output or src.stem + ".items.md")
    head = (f"<!-- ko-to-en-paper segments v1 | source={src.name} | format=items | sha256=- -->\n"
            "<!-- Write the response file as \"@@ <id>\" + English response for each item. Lines starting with \"> \" quote "
            "revised text; a line starting with \"Location:\" says where the change is. Optional ids: intro, closing. -->\n\n")
    body = "".join(f"@@ {it['id']} reviewer={it['block']}\n{it['text']}\n\n" for it in items)
    out.write_text(head + body, encoding="utf-8", newline="\n")
    by = {}
    for it in items:
        by[it["block"]] = by.get(it["block"], 0) + 1
    print(f"wrote {out}: {len(items)} items (" + ", ".join(f"{k} {v}" for k, v in by.items()) + ")")
    if not items:
        print("no reviewer or editor headings found: add a line such as 'Reviewer 1' before each block and run again")
        return 1
    return 0


def heading_styles(z: zipfile.ZipFile) -> set:
    ids = set()
    if "word/styles.xml" in z.namelist():
        for st in ET.fromstring(z.read("word/styles.xml")).iter(WN + "style"):
            name = st.find(WN + "name")
            if name is not None and re.match(r"(heading|title|제목)", name.get(WN + "val", ""), re.I):
                ids.add(st.get(WN + "styleId"))
    return ids


def para_text(p, mode: str) -> str:
    """mode 'new': text after accepting changes; 'old': before."""
    parts = []

    def walk(el, ins=False, dele=False):
        for ch in el:
            tag = ch.tag
            if tag in (WN + "ins", WN + "moveTo"):
                walk(ch, True, dele)
            elif tag in (WN + "del", WN + "moveFrom"):
                walk(ch, ins, True)
            elif tag in (WN + "t", WN + "delText"):
                if (mode == "new" and not dele) or (mode == "old" and not ins):
                    parts.append(ch.text or "")
            elif tag == WN + "tab":
                parts.append(" ")
            elif tag not in (WN + "pPr", WN + "rPr"):
                walk(ch, ins, dele)
    walk(p)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def cmd_changes(args) -> int:
    src = Path(args.source)
    z = zipfile.ZipFile(src)
    root = ET.fromstring(z.read("word/document.xml"))
    heads = heading_styles(z)
    section, rows, comments_at = "(start)", [], {}
    for idx, p in enumerate(root.iter(WN + "p")):
        ps = p.find(f"{WN}pPr/{WN}pStyle")
        new = para_text(p, "new")
        if (ps is not None and ps.get(WN + "val") in heads) or p.find(f"{WN}pPr/{WN}outlineLvl") is not None:
            section = new[:60] or section
        for c in p.iter(WN + "commentRangeStart"):
            comments_at[c.get(WN + "id")] = (section, new)
        ins = [" ".join((t.text or "") for t in e.iter(WN + "t")) for e in p.iter() if e.tag in (WN + "ins", WN + "moveTo")]
        dels = [" ".join((t.text or "") for t in e.iter(WN + "delText")) for e in p.iter() if e.tag in (WN + "del", WN + "moveFrom")]
        ins, dels = [x.strip() for x in ins if x.strip()], [x.strip() for x in dels if x.strip()]
        if ins or dels:
            author = next((e.get(WN + "author") for e in p.iter() if e.tag in (WN + "ins", WN + "del") and e.get(WN + "author")), "")
            rows.append((idx, section, ins, dels, new, author))
    out = [f"# Changes in {src.name}", "", f"- paragraphs with tracked changes: {len(rows)}", ""]
    if rows:
        out += ["| # | section | inserted | deleted | paragraph after the change |", "|---|---|---|---|---|"]
        c = lambda s: s.replace("|", "/")
        for idx, sec, ins, dels, new, author in rows:
            out.append(f"| p{idx} | {c(sec)} | {c(' / '.join(ins))[:200]} | {c(' / '.join(dels))[:200]} | {c(new)[:300]} |")
        out.append("")
    if "word/comments.xml" in z.namelist():
        cs = list(ET.fromstring(z.read("word/comments.xml")).iter(WN + "comment"))
        if cs:
            out += ["## Comments", "", "| section | author | comment | on the text |", "|---|---|---|---|"]
            for cm in cs:
                text = " ".join((t.text or "") for t in cm.iter(WN + "t")).strip()
                sec, anchor = comments_at.get(cm.get(WN + "id"), ("", ""))
                out.append(f"| {sec} | {cm.get(WN + 'author', '')} | {text.replace('|', '/')} | {anchor.replace('|', '/')[:160]} |")
            out.append("")
    dest = Path(args.output or src.stem + ".changes.md")
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {dest}: {len(rows)} changed paragraph(s)")
    return 0


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("split")
    a.add_argument("source")
    a.add_argument("-o", "--output")
    a.set_defaults(func=cmd_split)
    a = sub.add_parser("changes")
    a.add_argument("source")
    a.add_argument("-o", "--output")
    a.set_defaults(func=cmd_changes)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
