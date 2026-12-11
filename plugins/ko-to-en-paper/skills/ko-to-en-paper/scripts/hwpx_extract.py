#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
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
import hashlib
import re
import sys
import zipfile
from pathlib import Path

try:
    from lxml import etree
except ImportError:
    etree = None


HANGUL_RE = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")

LATIN_RE = re.compile(r"[A-Za-z]")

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


HP = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"

HH = "{http://www.hancom.co.kr/hwpml/2011/head}"

LAYOUT = {"secPr", "colPr", "header", "footer", "pageNum", "pageNumCtrl", "pageHiding", "newNum", "bookmark"}

WHERE = {"footNote": "footnote", "endNote": "endnote", "caption": "caption", "drawText": "textbox",
         "header": "header", "footer": "footer", "hiddenComment": "comment", "memo": "memo", "memogroup": "memo"}

PARSER = etree.XMLParser(resolve_entities=False, huge_tree=True) if etree is not None else None

def lname(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""

def kind_of(el) -> str:
    name = lname(el)
    if name == "ctrl" and len(el):
        return "ctrl:" + lname(el[0])
    return name

def section_names(z: zipfile.ZipFile) -> list:
    names = [n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)]
    return sorted(names, key=lambda n: int(re.search(r"(\d+)", n.rsplit("/", 1)[1]).group(1)))

def open_hwpx(src: Path) -> zipfile.ZipFile:
    try:
        z = zipfile.ZipFile(src)
    except zipfile.BadZipFile:
        raise SystemExit(f"{src.name} is not an .hwpx package (an .hwp file renamed?). "
                         "Save it in Hangul with File > Save As > HWPX.")
    if not section_names(z):
        raise SystemExit(f"{src.name} has no Contents/section*.xml, so it is not an .hwpx document.")
    return z

def parse_part(z: zipfile.ZipFile, name: str):
    try:
        return etree.fromstring(z.read(name), PARSER)
    except etree.XMLSyntaxError as e:
        raise SystemExit(f"{name} could not be read as XML ({e}). If the file is password-protected or a "
                         "distribution document (배포용 문서), save an unprotected copy in Hangul first.")

def header_info(z: zipfile.ZipFile) -> tuple:
    styles, chars = {}, {}
    if "Contents/header.xml" in z.namelist():
        root = parse_part(z, "Contents/header.xml")
        for st in root.iter(HH + "style"):
            styles[st.get("id")] = st.get("name") or st.get("engName") or ""
        for cp in root.iter(HH + "charPr"):
            feats = [{"supscript": "superscript"}.get(lname(c), lname(c)) for c in cp
                     if lname(c) in ("bold", "italic", "supscript", "subscript")]
            ul = cp.find(HH + "underline")
            if ul is not None and ul.get("type", "NONE") != "NONE":
                feats.append("underline")
            chars[cp.get("id")] = (feats, cp.get("height"), cp.get("textColor"))
    return styles, chars

def chars_of(text: str, cp: str) -> list:
    return [("c", " " if x in "\r\n" else x, cp) for x in (text or "")]

class HwpxPara:

    def __init__(self, p):
        self.p = p
        atoms = []
        for run in p.findall(HP + "run"):
            cp = run.get("charPrIDRef", "0")
            for ch in run:
                if lname(ch) == "t":
                    tcp = ch.get("charPrIDRef", cp)
                    atoms += chars_of(ch.text, tcp)
                    for sub in ch:
                        if isinstance(sub.tag, str):
                            atoms.append(("o", sub, tcp, True))
                        atoms += chars_of(sub.tail, tcp)
                elif isinstance(ch.tag, str):
                    atoms.append(("o", ch, cp, False))

        def edge(a):
            return a[0] == "o" and not a[3] and kind_of(a[1]).split(":")[-1] in LAYOUT

        k, j = 0, len(atoms)
        while k < j and edge(atoms[k]):
            k += 1
        while j > k and edge(atoms[j - 1]):
            j -= 1
        self.prefix, body, self.suffix = atoms[:k], atoms[k:j], atoms[j:]
        count = {}
        for a in body:
            if a[0] == "c":
                count[a[2]] = count.get(a[2], 0) + 1
        self.base = max(count, key=count.get) if count else (body[0][2] if body else "0")
        self.style_ids, self.ph, parts, open_s = {}, {}, [], None
        for a in body:
            if a[0] == "o":
                n = len(self.ph) + 1
                self.ph[n] = a
                parts.append(f"⟦{n}⟧")
                continue
            if a[2] != open_s:
                if open_s and open_s != self.base:
                    parts.append(f"⟨/s{self.style_ids[open_s]}⟩")
                if a[2] != self.base:
                    self.style_ids.setdefault(a[2], len(self.style_ids) + 1)
                    parts.append(f"⟨s{self.style_ids[a[2]]}⟩")
                open_s = a[2]
            parts.append(a[1])
        if open_s and open_s != self.base:
            parts.append(f"⟨/s{self.style_ids[open_s]}⟩")
        self.text = "".join(parts)

    def plain(self) -> str:
        return EN_TOKEN_RE.sub("", self.text)

def where_of(p) -> dict:
    for anc in p.iterancestors():
        name = lname(anc)
        if name == "tc":
            addr = anc.find(HP + "cellAddr")
            if addr is None:
                return {"where": "table"}
            return {"where": "table", "r": addr.get("rowAddr", "?"), "c": addr.get("colAddr", "?")}
        if name in WHERE:
            return {"where": WHERE[name]}
        if name == "fieldBegin" and anc.get("type") == "MEMO":
            return {"where": "memo"}
    return {}

def hwpx_extract(src: Path, comments: bool = False) -> tuple:
    log = Log()
    z = open_hwpx(src)
    styles, chars = header_info(z)
    segments, memos = [], 0
    for k, name in enumerate(section_names(z)):
        root = parse_part(z, name)
        for idx, p in enumerate(root.iter(HP + "p")):
            hp = HwpxPara(p)
            plain = hp.plain()
            if not plain.strip():
                continue
            where = where_of(p)
            if where.get("where") in ("memo", "comment") and not comments:
                memos += 1
                continue
            attrs = {}
            sname = styles.get(p.get("styleIDRef", ""), "")
            if sname:
                attrs["style"] = sname
            attrs.update(where)
            if hp.ph:
                attrs["ph"] = ",".join(f"{n}:{kind_of(a[1])}" for n, a in hp.ph.items())
            if hp.style_ids:
                _, bsize, bcolor = chars.get(hp.base, ([], None, None))
                hints = []
                for cp, n in hp.style_ids.items():
                    feats, size, color = chars.get(cp, ([], None, None))
                    extra = feats + (["size"] if size != bsize else []) + (["color"] if color != bcolor else [])
                    hints.append(f"s{n}:{'+'.join(extra) or 'other'}")
                attrs["fmt"] = ",".join(hints)
            pid = f"s{k}:{idx:04d}"
            segments.append({"id": pid, "action": "translate" if HANGUL_RE.search(plain) else "keep",
                             "lang": lang_of(plain), "attrs": attrs, "text": hp.text})
            for n, a in hp.ph.items():
                script = a[1].find(HP + "script") if kind_of(a[1]) == "equation" else None
                if script is not None and HANGUL_RE.search(script.text or ""):
                    log.add(f"{pid}: equation ⟦{n}⟧ has Korean in it ({(script.text or '').strip()[:40]}); "
                            "change it in Hangul's equation editor")
            if any(kind_of(a[1]) in ("insertBegin", "deleteBegin") for a in hp.ph.values()):
                log.add(f"{pid}: holds tracked changes, kept as objects; accept or reject them in Hangul first")
    if memos:
        log.add(f"{memos} memo or hidden-comment paragraph(s) left out (--comments includes them)")
    meta = {"source": src.name, "format": "hwpx", "sha256": sha256_of(src)}
    return meta, segments, log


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

