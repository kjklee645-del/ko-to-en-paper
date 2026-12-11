#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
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


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

W = "{%s}" % W_NS

ACCEPT_CONTAINERS = {W + n for n in ("ins", "moveTo", "smartTag", "customXml", "dir", "bdo")}

DROP_CONTAINERS = {W + n for n in ("del", "moveFrom", "proofErr")}

ZERO_WIDTH = {
    W + n
    for n in (
        "bookmarkStart", "bookmarkEnd", "commentRangeStart", "commentRangeEnd",
        "permStart", "permEnd", "moveFromRangeStart", "moveFromRangeEnd",
        "moveToRangeStart", "moveToRangeEnd", "customXmlInsRangeStart", "customXmlInsRangeEnd",
    )
}

DROP_IN_RUN = {W + n for n in ("lastRenderedPageBreak", "softHyphen", "delText", "delInstrText")}

SEM_ORDER = ["b", "i", "u", "sup", "sub"]

OTHER_RPR = {
    "rStyle", "color", "highlight", "sz", "strike", "dstrike", "caps", "smallCaps",
    "shd", "vanish", "em", "position", "spacing", "w", "effect", "bdr", "outline",
    "shadow", "emboss", "imprint",
}

def local(tag) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]

def part_code(name: str) -> str | None:
    if name == "word/document.xml":
        return "d"
    if name == "word/footnotes.xml":
        return "fn"
    if name == "word/endnotes.xml":
        return "en"
    if name == "word/comments.xml":
        return "c"
    m = re.match(r"word/(header|footer)(\d*)\.xml$", name)
    if m:
        return ("h" if m.group(1) == "header" else "f") + (m.group(2) or "0")
    return None

def docx_parts(z: zipfile.ZipFile, include_comments: bool) -> list[str]:
    names = z.namelist()
    order = ["word/document.xml", "word/footnotes.xml", "word/endnotes.xml"]
    order += sorted(n for n in names if re.match(r"word/header\d*\.xml$", n))
    order += sorted(n for n in names if re.match(r"word/footer\d*\.xml$", n))
    if include_comments:
        order.append("word/comments.xml")
    return [n for n in order if n in names]

def style_names(z: zipfile.ZipFile) -> dict:
    out = {}
    if "word/styles.xml" not in z.namelist():
        return out
    root = etree.fromstring(z.read("word/styles.xml"))
    for st in root.iter(W + "style"):
        sid = st.get(W + "styleId")
        nm = st.find(W + "name")
        if sid and nm is not None:
            out[sid] = nm.get(W + "val")
    return out

def rpr_key(rpr) -> tuple:
    sem = set()
    other = []
    if rpr is not None:
        for c in rpr:
            name = local(c.tag)
            if not name:
                continue
            val = c.get(W + "val")
            if name in ("b", "i"):
                if val not in ("0", "false", "off"):
                    sem.add(name)
            elif name == "u":
                if val not in ("none", "0"):
                    sem.add("u")
            elif name == "vertAlign":
                if val == "superscript":
                    sem.add("sup")
                elif val == "subscript":
                    sem.add("sub")
            elif name in OTHER_RPR:
                attrs = tuple(sorted((local(k), v) for k, v in c.attrib.items()))
                other.append((name, attrs))
    return frozenset(sem), tuple(sorted(other))

class Atom:
    __slots__ = ("kind", "elem", "rpr", "val")

    def __init__(self, kind, elem, rpr, val):
        self.kind, self.elem, self.rpr, self.val = kind, elem, rpr, val

class Token:
    __slots__ = ("kind", "atoms", "text", "rpr", "label")

    def __init__(self, kind, atoms, text="", rpr=None, label=""):
        self.kind, self.atoms, self.text, self.rpr, self.label = kind, atoms, text, rpr, label

class DocxPara:

    def __init__(self, p):
        self.p = p
        self.atoms: list[Atom] = []
        self.ok = True
        self.reason = ""
        self._flatten(p)
        self._group()
        self._build()

    def _flatten(self, container) -> None:
        for child in container:
            tag = child.tag
            if not isinstance(tag, str) or tag == W + "pPr":
                continue
            if tag == W + "r":
                rpr = child.find(W + "rPr")
                for rc in child:
                    rtag = rc.tag
                    if not isinstance(rtag, str) or rtag == W + "rPr" or rtag in DROP_IN_RUN:
                        continue
                    if rtag == W + "t":
                        self.atoms.append(Atom("text", rc, rpr, rc.text or ""))
                    elif rtag == W + "noBreakHyphen":
                        self.atoms.append(Atom("text", rc, rpr, "\u2011"))
                    elif rtag == W + "fldChar":
                        self.atoms.append(Atom("fld", rc, rpr, rc.get(W + "fldCharType")))
                    elif rtag == W + "instrText":
                        self.atoms.append(Atom("instr", rc, rpr, rc.text or ""))
                    else:
                        self.atoms.append(Atom("runobj", rc, rpr, local(rtag)))
            elif tag in ACCEPT_CONTAINERS:
                self._flatten(child)
            elif tag in DROP_CONTAINERS:
                continue
            elif tag in ZERO_WIDTH:
                self.atoms.append(Atom("zw", child, None, local(tag)))
            else:
                self.atoms.append(Atom("obj", child, None, local(tag)))

    @staticmethod
    def _field_label(group: list[Atom]) -> str:
        instr = " ".join(a.val for a in group if a.kind == "instr").strip()
        if not instr:
            return "field"
        if "ZOTERO" in instr or "EN.CITE" in instr or "CSL_CITATION" in instr or "MENDELEY" in instr.upper():
            return "citation-field"
        return "field:" + instr.split()[0]

    def _group(self) -> None:
        toks: list[Token] = []
        atoms = self.atoms
        i, n = 0, len(atoms)
        while i < n:
            a = atoms[i]
            if a.kind == "fld" and a.val == "begin":
                depth, j = 0, i
                while j < n:
                    b = atoms[j]
                    if b.kind == "fld":
                        if b.val == "begin":
                            depth += 1
                        elif b.val == "end":
                            depth -= 1
                            if depth == 0:
                                break
                    j += 1
                if depth != 0:
                    self.ok, self.reason = False, "a field continues into the next paragraph"
                    j = n - 1
                group = atoms[i:j + 1]
                toks.append(Token("ph", group, label=self._field_label(group)))
                i = j + 1
                continue
            if a.kind in ("fld", "instr"):
                self.ok, self.reason = False, "a field starts in a previous paragraph"
                toks.append(Token("ph", [a], label="field-part"))
            elif a.kind == "text":
                if a.val:
                    toks.append(Token("text", [a], text=a.val, rpr=a.rpr))
            elif a.kind == "runobj":
                toks.append(Token("ph", [a], label=a.val))
            elif a.kind == "obj":
                label = a.val
                if a.val == "fldSimple":
                    instr = (a.elem.get(W + "instr") or "").strip()
                    label = "field:" + (instr.split()[0] if instr else "simple")
                toks.append(Token("ph", [a], label=label))
            elif a.kind == "zw":
                toks.append(Token("zw", [a], label=a.val))
            i += 1
        content = [k for k, t in enumerate(toks) if t.kind != "zw"]
        first = content[0] if content else len(toks)
        last = content[-1] if content else -1
        self.prefix, self.suffix, self.tokens = [], [], []
        for k, t in enumerate(toks):
            if t.kind == "zw":
                if k < first:
                    self.prefix.append(t)
                elif k > last:
                    self.suffix.append(t)
                else:
                    t.kind = "ph"
                    self.tokens.append(t)
            else:
                self.tokens.append(t)

    def _build(self) -> None:
        counts: dict = {}
        first_rpr: dict = {}
        for t in self.tokens:
            if t.kind == "text":
                k = rpr_key(t.rpr)
                counts[k] = counts.get(k, 0) + len(t.text)
                first_rpr.setdefault(k, t.rpr)
        self.base_key = max(counts, key=counts.get) if counts else (frozenset(), ())
        self.base_rpr = first_rpr.get(self.base_key)
        base_sem, base_other = self.base_key
        self.style_rprs: dict = {}
        style_ids: dict = {}
        self.ph_map: dict = {}
        self.ph_labels: dict = {}
        out: list[str] = []
        prev_fmt = None
        span: list[str] = []

        def flush():
            if span and prev_fmt is not None:
                opens = "".join(f"⟨{t}⟩" for t in prev_fmt)
                closes = "".join(f"⟨/{t}⟩" for t in reversed(prev_fmt))
                out.append(opens + "".join(span) + closes)
            span.clear()

        n_ph = 0
        for t in self.tokens:
            if t.kind == "text":
                key = rpr_key(t.rpr)
                sem, other = key
                if key == self.base_key:
                    fmt = ()
                elif other == base_other and sem >= base_sem:
                    fmt = tuple(s for s in SEM_ORDER if s in (sem - base_sem))
                else:
                    if key not in style_ids:
                        style_ids[key] = len(style_ids) + 1
                        self.style_rprs[style_ids[key]] = t.rpr
                    fmt = (f"s{style_ids[key]}",)
                text = t.text.replace("⟦", "[").replace("⟧", "]").replace("⟨", "<").replace("⟩", ">")
                if fmt != prev_fmt:
                    flush()
                    prev_fmt = fmt
                span.append(text)
            else:
                flush()
                prev_fmt = None
                n_ph += 1
                self.ph_map[n_ph] = t
                self.ph_labels[n_ph] = t.label
                out.append(f"⟦{n_ph}⟧")
        flush()
        self.text = "".join(out)

    def plain_text(self) -> str:
        return EN_TOKEN_RE.sub("", self.text)

def table_coords(root) -> dict:
    coords = {}
    for ti, tbl in enumerate(root.iter(W + "tbl"), start=1):
        for ri, tr in enumerate(tbl.findall(W + "tr"), start=1):
            for ci, tc in enumerate(tr.findall(W + "tc"), start=1):
                coords[tc] = (ti, ri, ci)
    return coords

def where_of(p, coords: dict) -> dict:
    attrs = {}
    for anc in p.iterancestors():
        tag = anc.tag
        if tag == W + "txbxContent":
            attrs["where"] = "textbox"
            break
        if tag == W + "tc" and anc in coords:
            ti, ri, ci = coords[anc]
            attrs["where"] = "table"
            attrs["tbl"] = ti
            attrs["r"] = ri
            attrs["c"] = ci
            break
    return attrs

def docx_extract(src: Path, include_comments: bool) -> tuple[dict, list[dict], Log]:
    log = Log()
    z = zipfile.ZipFile(src)
    names = style_names(z)
    segments = []
    for part in docx_parts(z, include_comments):
        code = part_code(part)
        root = etree.fromstring(z.read(part))
        coords = table_coords(root)
        for idx, p in enumerate(root.iter(W + "p")):
            dp = DocxPara(p)
            plain = dp.plain_text()
            if not dp.text.strip():
                continue
            pid = f"{code}:{idx:04d}"
            attrs = {}
            ps = p.find(W + "pPr/" + W + "pStyle")
            if ps is not None:
                attrs["style"] = names.get(ps.get(W + "val"), ps.get(W + "val"))
            attrs.update(where_of(p, coords))
            if p.find(W + "pPr/" + W + "numPr") is not None:
                attrs["list"] = 1
            if dp.ph_labels:
                attrs["ph"] = ",".join(f"{k}:{v}" for k, v in dp.ph_labels.items())
            lang = lang_of(plain)
            action = "translate" if HANGUL_RE.search(plain) else "keep"
            if not dp.ok:
                action = "keep"
                attrs["why"] = dp.reason
                log.add(f"{pid}: left unchanged because {dp.reason}")
            for k, tok in dp.ph_map.items():
                if tok.label == "hyperlink":
                    txt = "".join(x.text or "" for x in tok.atoms[0].elem.iter(W + "t"))
                    if HANGUL_RE.search(txt):
                        log.add(f"{pid}: hyperlink text '{txt[:40]}' is Korean and stays as is (⟦{k}⟧)")
                if tok.label == "citation-field":
                    log.add(f"{pid}: citation-manager field ⟦{k}⟧ kept; refresh it from Zotero/EndNote/Mendeley after switching the style to English")
            segments.append({"id": pid, "action": action, "lang": lang, "attrs": attrs, "text": dp.text})
    meta = {"source": src.name, "format": "docx", "sha256": sha256_of(src)}
    return meta, segments, log


def copy_media(source: str, output: str | None) -> int:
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

