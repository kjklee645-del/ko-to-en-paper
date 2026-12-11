#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""
response_letter.py - check the responses against the reviewer items and build the
point-by-point response letter (Word and/or Markdown).

  python response_letter.py paper.items.md paper.responses.md [-o Response_to_Reviewers.docx]
         [--md Response_to_Reviewers.md] [--title "Response to Reviewers"] [--manuscript "ID and title"]

Response file: "@@ <item id>" + English response. Lines starting with "> " quote the
revised manuscript text; a line starting with "Location:" says where the change is.
Optional "@@ intro" (opening letter to the editor) and "@@ closing".
Checks: every item answered (error), no Korean left (error), unknown ids, responses
that say text was changed but not where, very short or repeated responses (warnings).
Exit status 1 when an error is found.
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape


HANGUL_RE = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")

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


FONT = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Malgun Gothic"/>'

def run(text: str, bold: bool = False, italic: bool = False, color: str | None = None,
        size: int | None = None, highlight: str | None = None) -> str:
    rpr = FONT + ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "")
    rpr += f'<w:color w:val="{color}"/>' if color else ""
    rpr += f'<w:sz w:val="{size}"/>' if size else ""
    rpr += f'<w:highlight w:val="{highlight}"/>' if highlight else ""
    pieces = [f'<w:t xml:space="preserve">{escape(x)}</w:t>' for x in text.split("\n")]
    return f"<w:r><w:rPr>{rpr}</w:rPr>{'<w:br/>'.join(pieces)}</w:r>"

def para(runs: str, indent: int = 0, after: int = 120, shade: str | None = None,
         keep_next: bool = False, border: bool = False) -> str:
    ppr = '<w:keepNext/>' if keep_next else ""
    if border:
        ppr += '<w:pBdr><w:left w:val="single" w:sz="12" w:space="8" w:color="A6A6A6"/></w:pBdr>'
    ppr += f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""
    ppr += f'<w:spacing w:after="{after}"/>'
    ppr += f'<w:ind w:left="{indent}"/>' if indent else ""
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs}</w:p>"

def save_docx(path: Path, body: str, landscape: bool = False) -> None:
    size = '<w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>' if landscape else '<w:pgSz w:w="11906" w:h="16838"/>'
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           f'{body}<w:sectPr>{size}<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
           'w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" '
          'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)


CHANGE_RE = re.compile(r"\b(revis|add|modif|chang|clarif|updat|rewr|rewrote|includ|expand|correct|remov|delet|replac|insert|"
                       r"rephras|extend|moved|incorporat)\w*", re.I)

WHERE_RE = re.compile(r"\b(?:Section|Subsection|[Pp]age|[Ll]ines?|Table|Fig\.?|Figure|Eq\.?|Equation|Appendix|Abstract|"
                      r"Introduction|Conclusions?|Discussion|Methods?|Results|Highlights|[Pp]aragraph)\b|\b[pl]{1,2}\.\s*\d")

BLOCK_NAME = {"E": "Editor", "AE": "Associate Editor"}

def parts(text: str) -> tuple:
    body, quotes, where = [], [], ""
    for ln in text.split("\n"):
        s = ln.strip()
        if s.startswith(">"):
            quotes.append(s.lstrip("> ").strip())
        elif re.match(r"^(location|위치)\s*:", s, re.I):
            where = s.split(":", 1)[1].strip()
        else:
            body.append(ln)
    return "\n".join(body).strip(), quotes, where

def check(items: dict, iorder: list, resp: dict) -> tuple:
    E, W, I = [], [], []
    seen = {}
    for iid in iorder:
        r = resp.get(iid)
        if r is None or not r["text"].strip():
            E.append((iid, "no response"))
            continue
        body, quotes, where = parts(r["text"])
        if HANGUL_RE.search(r["text"]):
            E.append((iid, "Korean text left in the response"))
        if CHANGE_RE.search(body) and not where and not WHERE_RE.search(body) and not quotes:
            W.append((iid, "says the manuscript was changed but not where (add a Location: line or quote the revised text)"))
        n = len(body.split())
        if n < 12:
            I.append((iid, f"short response ({n} words)"))
        key = re.sub(r"\W+", " ", body.lower()).strip()
        if len(key) > 40 and key in seen:
            W.append((iid, f"same response as {seen[key]}"))
        seen.setdefault(key, iid)
    for rid in resp:
        if rid not in items and rid not in ("intro", "closing"):
            W.append((rid, "response id not in the items file"))
    return E, W, I

def groups(items: dict, iorder: list) -> list:
    out = []
    for iid in iorder:
        b = items[iid]["attrs"].get("reviewer") or iid.split(".")[0]
        if not out or out[-1][0] != b:
            out.append((b, []))
        out[-1][1].append(iid)
    return out

def block_title(b: str) -> str:
    return BLOCK_NAME.get(b, f"Reviewer {b[1:]}" if b.startswith("R") else b)

def label(iid: str) -> str:
    n = iid.split(".", 1)[1] if "." in iid else iid
    return "General comments" if n.startswith("G") else f"Comment {n}"

def build_docx(path: Path, title: str, ms: str, items: dict, iorder: list, resp: dict) -> None:
    body = para(run(title, bold=True, size=32), after=200)
    if ms:
        body += para(run(ms, italic=True, size=22), after=240)
    for key in ("intro",):
        if key in resp:
            body += "".join(para(run(x, size=22)) for x in resp[key]["text"].strip().split("\n\n"))
    for b, ids in groups(items, iorder):
        body += para(run(block_title(b), bold=True, size=28), after=160, keep_next=True)
        for iid in ids:
            body += para(run(label(iid), bold=True, size=22, color="1F4E79"), after=60, keep_next=True)
            body += para(run(items[iid]["text"], italic=True, size=22, color="1F4E79"), after=120, border=True, indent=240)
            r = resp.get(iid)
            text, quotes, where = parts(r["text"]) if r else ("(no response yet)", [], "")
            first = True
            for chunk in [x for x in text.split("\n\n") if x.strip()] or [""]:
                body += para((run("Response: ", bold=True, size=22) if first else "") + run(chunk.strip(), size=22))
                first = False
            for q in quotes:
                body += para(run(q, size=21), indent=480, shade="F2F2F2", after=80)
            if where:
                body += para(run("Location: ", bold=True, size=20) + run(where, italic=True, size=20), after=200)
    if "closing" in resp:
        body += "".join(para(run(x, size=22)) for x in resp["closing"]["text"].strip().split("\n\n"))
    save_docx(path, body)

def build_md(title: str, ms: str, items: dict, iorder: list, resp: dict) -> str:
    out = [f"# {title}", ""] + ([f"*{ms}*", ""] if ms else [])
    if "intro" in resp:
        out += [resp["intro"]["text"].strip(), ""]
    for b, ids in groups(items, iorder):
        out += [f"## {block_title(b)}", ""]
        for iid in ids:
            out += [f"**{label(iid)}**", ""] + [f"> *{ln}*" if ln.strip() else ">" for ln in items[iid]["text"].split("\n")] + [""]
            r = resp.get(iid)
            text, quotes, where = parts(r["text"]) if r else ("(no response yet)", [], "")
            out += [f"**Response:** {text}", ""]
            out += [f"> {q}" for q in quotes] + ([""] if quotes else [])
            if where:
                out += [f"**Location:** *{where}*", ""]
    if "closing" in resp:
        out += [resp["closing"]["text"].strip(), ""]
    return "\n".join(out) + "\n"

def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("items")
    ap.add_argument("responses")
    ap.add_argument("-o", "--output", help="Word file to write")
    ap.add_argument("--md", help="Markdown file to write")
    ap.add_argument("--title", default="Response to Reviewers")
    ap.add_argument("--manuscript", default="", help="manuscript ID and title shown under the heading")
    args = ap.parse_args(argv)
    _, items, iorder = read_segfile(Path(args.items))
    _, resp, _ = read_segfile(Path(args.responses))
    E, W, I = check(items, iorder, resp)
    print(f"{len(iorder)} items, {sum(1 for i in iorder if i in resp)} answered; errors {len(E)}, warnings {len(W)}, info {len(I)}")
    for level, rows in (("E", E), ("W", W), ("I", I)):
        for iid, msg in rows[:30]:
            print(f"  {level} {iid}: {msg}")
    if args.output:
        build_docx(Path(args.output), args.title, args.manuscript, items, iorder, resp)
        print(f"wrote {args.output}")
    if args.md:
        Path(args.md).write_text(build_md(args.title, args.manuscript, items, iorder, resp), encoding="utf-8")
        print(f"wrote {args.md}")
    return 1 if E else 0

if __name__ == "__main__":
    sys.exit(main())

