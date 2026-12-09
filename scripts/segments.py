#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
segments.py - split a Korean manuscript into translation segments and put the
English text back without touching anything else.

Formats: .docx (Word), .tex (LaTeX), .md (Markdown, incl. Pandoc).
Requires: Python 3.8+, lxml (only for .docx).

Commands
  extract SRC [-o OUT]              write SRC's segments  -> <stem>.ko.seg.md
  split   KO_SEG [--max-chars N]    cut a segment file into parts at headings
  todo    KO_SEG EN_SEG...          list segments that still need English
  apply   SRC EN_SEG... [-o OUT]    write the English file -> <stem>_EN.<ext>
  stats   KO_SEG                    counts by action / language
  media   SRC.docx [-o DIR]         copy the figures in reading order (look for English labels)
  replace EN_SEG... --from A --to B change one English rendering in every English segment file

Segment file (UTF-8, also used for the English side)
  <!-- ko-to-en-paper segments v1 | source=paper.docx | format=docx | sha256=... -->
  @@ d:0015 translate ko style="heading 1"
  1. 서론

  @@ d:0016 translate ko
  미시적 교통 시뮬레이션은 ...

  A segment's text runs until the next line that starts with "@@ ".
  In an English file:  "@@ <id>" + English text  replaces the paragraph,
                       "@@ <id> DELETE"           removes it,
                       a missing id               leaves it unchanged.

Inline markup (.docx only)
  ⟦n⟧                     object kept exactly as in the source: equation, image,
                          footnote mark, field, tab, line break, comment anchor ...
                          Keep every ⟦n⟧ exactly once; move it if English word
                          order needs it.
  ⟨b⟩ ⟨i⟩ ⟨u⟩ ⟨sup⟩ ⟨sub⟩   bold / italic / underline / superscript / subscript,
                          relative to the paragraph's main text (close with ⟨/b⟩ ...)
  ⟨s1⟩ ... ⟨/s1⟩            other formatting (colour, size, highlight ...) copied
                          from the source run
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import re
import sys
import zipfile
from pathlib import Path

try:
    from lxml import etree
except ImportError:  # .md/.tex still work without lxml
    etree = None

# --------------------------------------------------------------------------
# common helpers
# --------------------------------------------------------------------------

HANGUL_RE = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")
LATIN_RE = re.compile(r"[A-Za-z]")
INVALID_XML_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
HEADER_RE = re.compile(r"^@@ (\S+)(.*)$")
ATTR_RE = re.compile(r'(\w[\w-]*)=("([^"]*)"|\S+)')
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


# --------------------------------------------------------------------------
# segment files
# --------------------------------------------------------------------------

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
    """Return (meta, segments_by_id, order). segment: {id, flags, attrs, text, delete}"""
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


def read_en_files(paths: list[Path]) -> dict:
    merged: dict = {}
    for p in paths:
        _, segs, _ = read_segfile(p)
        merged.update(segs)
    return merged


# --------------------------------------------------------------------------
# DOCX
# --------------------------------------------------------------------------

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = "{%s}" % W_NS
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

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
RPR_ORDER = [
    "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike",
    "outline", "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden",
    "color", "spacing", "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect",
    "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout",
    "specVanish", "oMath",
]
FIELD_LABELS = [("그림", "Fig."), ("수식", "Eq."), ("식", "Eq."), ("표", "Table"), ("부록", "Appendix")]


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


def rpr_set(rpr, name: str, attrs: dict | None = None) -> None:
    for old in rpr.findall(W + name):
        rpr.remove(old)
    el = etree.Element(W + name)
    for k, v in (attrs or {}).items():
        el.set(W + k, v)
    idx = RPR_ORDER.index(name) if name in RPR_ORDER else len(RPR_ORDER)
    for pos, child in enumerate(rpr):
        cname = local(child.tag)
        if cname in RPR_ORDER and RPR_ORDER.index(cname) > idx:
            rpr.insert(pos, el)
            return
    rpr.append(el)


def set_lang_en(rpr) -> None:
    lang = rpr.find(W + "lang")
    if lang is None:
        rpr_set(rpr, "lang", {"val": "en-US"})
    else:
        lang.set(W + "val", "en-US")


class Atom:
    __slots__ = ("kind", "elem", "rpr", "val")

    def __init__(self, kind, elem, rpr, val):
        self.kind, self.elem, self.rpr, self.val = kind, elem, rpr, val


class Token:
    __slots__ = ("kind", "atoms", "text", "rpr", "label")

    def __init__(self, kind, atoms, text="", rpr=None, label=""):
        self.kind, self.atoms, self.text, self.rpr, self.label = kind, atoms, text, rpr, label


class DocxPara:
    """Tokenised view of one w:p. Used for both extract and apply."""

    def __init__(self, p):
        self.p = p
        self.atoms: list[Atom] = []
        self.ok = True
        self.reason = ""
        self._flatten(p)
        self._group()
        self._build()

    # -- reading ---------------------------------------------------------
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
            else:  # hyperlink, sdt, fldSimple, m:oMath, m:oMathPara, ...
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
        # zero-width marks: keep at the edges, become placeholders only inside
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

    # -- writing ---------------------------------------------------------
    def _make_rpr(self, stack: list[str]):
        sid = None
        for t in reversed(stack):
            if t[0] == "s" and t[1:].isdigit():
                sid = int(t[1:])
                break
        src = self.style_rprs.get(sid) if sid is not None else self.base_rpr
        rpr = copy.deepcopy(src) if src is not None else etree.Element(W + "rPr")
        for x in rpr.findall(W + "rPrChange"):
            rpr.remove(x)
        for t in stack:
            if t == "b":
                rpr_set(rpr, "b")
                rpr_set(rpr, "bCs")
            elif t == "i":
                rpr_set(rpr, "i")
                rpr_set(rpr, "iCs")
            elif t == "u":
                rpr_set(rpr, "u", {"val": "single"})
            elif t == "sup":
                rpr_set(rpr, "vertAlign", {"val": "superscript"})
            elif t == "sub":
                rpr_set(rpr, "vertAlign", {"val": "subscript"})
        set_lang_en(rpr)
        return rpr

    @staticmethod
    def _new_run(rpr, text: str):
        r = etree.Element(W + "r")
        if rpr is not None and len(rpr):
            r.append(rpr)
        t = etree.SubElement(r, W + "t")
        t.text = INVALID_XML_RE.sub("", text)
        t.set(XML_SPACE, "preserve")
        return r

    def _materialize(self, tok: Token, log: Log, pid: str) -> list:
        out = []
        cur_run, cur_src = None, object()
        relabel = tok.label.startswith("field:")
        seen_sep = False
        for a in tok.atoms:
            if a.kind in ("text", "fld", "instr", "runobj"):
                if a.kind == "fld" and a.val == "separate":
                    seen_sep = True
                if relabel and seen_sep and a.kind == "text" and a.elem.text and HANGUL_RE.search(a.elem.text):
                    old = a.elem.text
                    new = old
                    for ko, en in FIELD_LABELS:
                        new = new.replace(ko, en)
                    a.elem.text = new
                    log.add(f"{pid}: field result relabelled '{old}' -> '{new}' (update fields in Word: Ctrl+A, F9)")
                if cur_run is None or a.rpr is not cur_src:
                    cur_run = etree.Element(W + "r")
                    if a.rpr is not None:
                        cur_run.append(copy.deepcopy(a.rpr))
                    cur_src = a.rpr
                    out.append(cur_run)
                cur_run.append(a.elem)
            else:
                cur_run, cur_src = None, object()
                out.append(a.elem)
        return out

    def rebuild(self, en_text: str, log: Log, pid: str) -> None:
        p = self.p
        ppr = p.find(W + "pPr")
        for child in list(p):
            if child is not ppr:
                p.remove(child)
        for t in self.prefix:
            p.append(t.atoms[0].elem)
        if "\n" in en_text:
            log.add(f"{pid}: line breaks in a Word segment were joined with spaces")
            en_text = re.sub(r"\s*\n\s*", " ", en_text)
        stack: list[str] = []
        used: set = set()
        pos = 0
        for m in EN_TOKEN_RE.finditer(en_text):
            if m.start() > pos:
                p.append(self._new_run(self._make_rpr(stack), en_text[pos:m.start()]))
            if m.group(1):
                k = int(m.group(1))
                if k in used or k not in self.ph_map:
                    log.add(f"{pid}: ⟦{k}⟧ is unknown or repeated; ignored")
                else:
                    used.add(k)
                    for el in self._materialize(self.ph_map[k], log, pid):
                        p.append(el)
            else:
                tag = m.group(3)
                if m.group(2):
                    if tag in stack:
                        idx = len(stack) - 1 - stack[::-1].index(tag)
                        del stack[idx]
                    else:
                        log.add(f"{pid}: closing ⟨/{tag}⟩ without an opening tag")
                else:
                    stack.append(tag)
            pos = m.end()
        if pos < len(en_text):
            p.append(self._new_run(self._make_rpr(stack), en_text[pos:]))
        if stack:
            log.add(f"{pid}: unclosed tag(s) {stack}")
        for k, tok in self.ph_map.items():
            if k not in used:
                log.add(f"{pid}: ⟦{k}⟧ ({tok.label}) missing in the English text; appended at the end")
                for el in self._materialize(tok, log, pid):
                    p.append(el)
        for t in self.suffix:
            p.append(t.atoms[0].elem)
        if ppr is not None:
            for x in ppr.findall(W + "pPrChange"):
                ppr.remove(x)
            prpr = ppr.find(W + "rPr")
            if prpr is not None:
                for x in list(prpr):
                    if local(x.tag) in ("ins", "del", "rPrChange", "moveFrom", "moveTo"):
                        prpr.remove(x)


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


def accept_all_revisions(root) -> int:
    """Accept every tracked change left in a part (insertions kept, deletions dropped)."""
    n = 0
    for tag in ("ins", "moveTo"):
        for el in list(root.iter(W + tag)):
            parent = el.getparent()
            if parent is None:
                continue
            if local(parent.tag) in ("rPr", "trPr", "tcPr", "pPr"):
                parent.remove(el)
            else:
                idx = parent.index(el)
                for child in list(el):
                    parent.insert(idx, child)
                    idx += 1
                parent.remove(el)
            n += 1
    for tag in ("del", "moveFrom"):
        for el in list(root.iter(W + tag)):
            parent = el.getparent()
            if parent is None:
                continue
            if local(parent.tag) == "trPr":
                tr = parent.getparent()
                if tr is not None and tr.getparent() is not None:
                    tr.getparent().remove(tr)
                    n += 1
                    continue
            parent.remove(el)
            n += 1
    for tag in ("rPrChange", "pPrChange", "sectPrChange", "tblPrChange", "trPrChange", "tcPrChange",
                "tblGridChange", "numberingChange", "moveFromRangeStart", "moveFromRangeEnd",
                "moveToRangeStart", "moveToRangeEnd"):
        for el in list(root.iter(W + tag)):
            if el.getparent() is not None:
                el.getparent().remove(el)
                n += 1
    return n


def safe_delete(p, log: Log, pid: str) -> None:
    parent = p.getparent()
    ppr = p.find(W + "pPr")
    keeps_section = ppr is not None and ppr.find(W + "sectPr") is not None
    only_in_cell = parent is not None and parent.tag == W + "tc" and len(parent.findall(W + "p")) == 1
    if keeps_section or only_in_cell or parent is None:
        for child in list(p):
            if child is not ppr:
                p.remove(child)
        log.add(f"{pid}: emptied instead of deleted (it holds a section break or is the only paragraph in a table cell)")
    else:
        parent.remove(p)


def docx_apply(src: Path, en: dict, out: Path, include_comments: bool, ko_meta: dict | None,
               keep_revisions: bool = False) -> Log:
    log = Log()
    accepted = 0
    if ko_meta and ko_meta.get("sha256") and ko_meta["sha256"] != sha256_of(src):
        log.add("WARNING: the source file changed after extraction; paragraph ids may not match. Re-run extract.")
    zin = zipfile.ZipFile(src)
    modified = {}
    known: set = set()
    applied = deleted = 0
    for part in docx_parts(zin, include_comments):
        code = part_code(part)
        root = etree.fromstring(zin.read(part))
        paras = list(root.iter(W + "p"))
        known.update(f"{code}:{i:04d}" for i in range(len(paras)))
        changed = False
        for idx, p in enumerate(paras):
            pid = f"{code}:{idx:04d}"
            seg = en.get(pid)
            if seg is None:
                continue
            if seg["delete"]:
                safe_delete(p, log, pid)
                deleted += 1
                changed = True
                continue
            if "keep" in seg["flags"]:
                continue
            dp = DocxPara(p)
            if not dp.ok:
                log.add(f"{pid}: skipped ({dp.reason})")
                continue
            dp.rebuild(seg["text"], log, pid)
            applied += 1
            changed = True
        if not keep_revisions:
            n_acc = accept_all_revisions(root)
            if n_acc:
                accepted += n_acc
                changed = True
        if changed:
            modified[part] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = modified.get(item.filename)
            if data is None:
                data = zin.read(item.filename)
            info = zipfile.ZipInfo(item.filename, date_time=item.date_time)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            zout.writestr(info, data)
    log.add(f"applied {applied} paragraph(s), deleted {deleted}")
    if accepted:
        log.add(f"accepted {accepted} remaining tracked change(s) so the English file is clean (--keep-revisions to skip)")
    unknown = [k for k in en if k not in known]
    if unknown:
        log.add(f"ids not found in the source: {unknown[:10]}{' ...' if len(unknown) > 10 else ''}")
    return log


# --------------------------------------------------------------------------
# Markdown / LaTeX
# --------------------------------------------------------------------------

def protected_lines(lines: list[str], fmt: str) -> list[bool]:
    prot = [False] * len(lines)
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        end_pat = None
        if fmt == "md":
            if re.match(r"^(```|~~~)", s):
                end_pat = re.compile(r"^" + re.escape(s[:3]))
            elif s.startswith("<!--") and "-->" not in s:
                end_pat = re.compile(r"-->")
            elif s == "$$" or (s.startswith("$$") and s.count("$$") == 1):
                end_pat = re.compile(r"\$\$")
        else:
            m = re.match(r"^\\begin\{(verbatim|lstlisting|comment|minted)\*?\}", s)
            if m:
                end_pat = re.compile(r"\\end\{" + m.group(1))
        if end_pat is None:
            i += 1
            continue
        j = i + 1
        while j < n and not end_pat.search(lines[j]):
            j += 1
        for k in range(i, min(j, n - 1) + 1):
            prot[k] = True
        i = j + 1
    return prot


def text_blocks(text: str, fmt: str) -> list[tuple[int, int]]:
    lines = text.split("\n")
    prot = protected_lines(lines, fmt)
    blocks, start = [], None
    for i, ln in enumerate(lines):
        blank = ln.strip() == "" and not prot[i]
        if blank:
            if start is not None:
                blocks.append((start, i - 1))
                start = None
        elif start is None:
            start = i
    if start is not None:
        blocks.append((start, len(lines) - 1))
    return blocks


def strip_tex_comments(s: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in s.split("\n"))


def strip_html_comments(s: str) -> str:
    return re.sub(r"<!--.*?-->", "", s, flags=re.S)


def block_kind(block: str, fmt: str) -> dict:
    s = block.lstrip()
    attrs = {}
    if fmt == "md":
        if s.startswith("#"):
            attrs["kind"] = "heading"
        elif s.startswith("|"):
            attrs["kind"] = "table"
        elif s.startswith(("```", "~~~")):
            attrs["kind"] = "code"
        elif s.startswith("$$"):
            attrs["kind"] = "math"
        elif s.startswith("<!--"):
            attrs["kind"] = "comment"
        elif re.match(r"^([-*+]|\d+\.)\s", s):
            attrs["kind"] = "list"
    else:
        envs = re.findall(r"\\begin\{([A-Za-z*]+)\}", block)
        if envs:
            attrs["env"] = ",".join(dict.fromkeys(envs))
        m = re.match(r"\\((?:sub)*section|chapter|paragraph|title|caption)\*?\{", s)
        if m:
            attrs["kind"] = m.group(1)
    return attrs


def textfile_extract(src: Path) -> tuple[dict, list[dict], Log]:
    log = Log()
    fmt = "tex" if src.suffix.lower() == ".tex" else "md"
    text = src.read_text(encoding="utf-8-sig")
    lines = text.split("\n")
    segments = []
    for n, (a, b) in enumerate(text_blocks(text, fmt), start=1):
        block = "\n".join(lines[a:b + 1])
        visible = strip_tex_comments(block) if fmt == "tex" else strip_html_comments(block)
        attrs = block_kind(block, fmt)
        action = "translate" if HANGUL_RE.search(visible) else "keep"
        if action == "keep" and HANGUL_RE.search(block):
            attrs["ko-comment"] = 1
        if fmt == "tex" and re.search(r"\\usepackage(\[[^\]]*\])?\{kotex\}", block):
            log.add(f"p:{n:04d}: remove \\usepackage{{kotex}} (and Korean font settings) in the English version")
        segments.append({"id": f"p:{n:04d}", "action": action, "lang": lang_of(visible), "attrs": attrs, "text": block})
    meta = {"source": src.name, "format": fmt, "sha256": sha256_of(src)}
    return meta, segments, log


def textfile_apply(src: Path, en: dict, out: Path, ko_meta: dict | None) -> Log:
    log = Log()
    if ko_meta and ko_meta.get("sha256") and ko_meta["sha256"] != sha256_of(src):
        log.add("WARNING: the source file changed after extraction; block ids may not match. Re-run extract.")
    fmt = "tex" if src.suffix.lower() == ".tex" else "md"
    text = src.read_text(encoding="utf-8-sig")
    lines = text.split("\n")
    blocks = text_blocks(text, fmt)
    out_lines: list[str] = []
    prev_end = -1
    applied = deleted = 0
    for n, (a, b) in enumerate(blocks, start=1):
        out_lines.extend(lines[prev_end + 1:a])
        seg = en.get(f"p:{n:04d}")
        if seg is None or "keep" in seg["flags"]:
            out_lines.extend(lines[a:b + 1])
        elif seg["delete"]:
            deleted += 1
        else:
            out_lines.extend(seg["text"].split("\n"))
            applied += 1
        prev_end = b
    out_lines.extend(lines[prev_end + 1:])
    out.write_text("\n".join(out_lines), encoding="utf-8", newline="\n")
    log.add(f"applied {applied} block(s), deleted {deleted}")
    return log


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------

def cmd_extract(args) -> int:
    src = Path(args.source)
    ext = src.suffix.lower()
    if ext == ".docx":
        if etree is None:
            print("lxml is required for .docx: pip install lxml")
            return 2
        meta, segs, log = docx_extract(src, args.comments)
    elif ext in (".md", ".markdown", ".tex", ".txt"):
        meta, segs, log = textfile_extract(src)
    else:
        print(f"unsupported file type: {ext} (use .docx, .tex or .md; convert .hwp/.hwpx to .docx first)")
        return 2
    out = Path(args.output) if args.output else Path(src.stem + ".ko.seg.md")
    write_segfile(out, meta, segs)
    n_tr = sum(1 for s in segs if s["action"] == "translate")
    chars = sum(len(EN_TOKEN_RE.sub("", s["text"])) for s in segs if s["action"] == "translate")
    print(f"wrote {out}: {len(segs)} segments, {n_tr} to translate ({chars:,} characters)")
    log.dump("notes")
    return 0


def heading_like(seg: dict, fmt: str) -> bool:
    a = seg["attrs"]
    if fmt == "docx":
        st = (a.get("style") or "").lower()
        return st.startswith("heading") or st in ("title",)
    return a.get("kind") in ("heading", "section", "chapter", "subsection") or "section" in a.get("kind", "")


def cmd_split(args) -> int:
    path = Path(args.ko_seg)
    meta, segs, order = read_segfile(path)
    fmt = meta.get("format", "docx")
    parts, cur, size = [], [], 0
    for sid in order:
        s = segs[sid]
        n = len(EN_TOKEN_RE.sub("", s["text"])) if s["action"] == "translate" else 0
        if cur and size + n > args.max_chars and heading_like(s, fmt):
            parts.append(cur)
            cur, size = [], 0
        if cur and size > args.max_chars * 1.6:
            parts.append(cur)
            cur, size = [], 0
        cur.append(s)
        size += n
    if cur:
        parts.append(cur)
    stem = path.name.replace(".ko.seg.md", "")
    for k, part in enumerate(parts, start=1):
        out = path.with_name(f"{stem}.ko.part{k:02d}.seg.md")
        segs_out = [{"id": s["id"], "action": s["action"] or "keep", "lang": s["lang"] or "none",
                     "attrs": s["attrs"], "text": s["text"]} for s in part]
        write_segfile(out, meta, segs_out)
        chars = sum(len(EN_TOKEN_RE.sub("", s["text"])) for s in part if s["action"] == "translate")
        print(f"{out.name}: {len(part)} segments, {chars:,} characters to translate, starts at {part[0]['id']}")
    return 0


def cmd_todo(args) -> int:
    _, segs, order = read_segfile(Path(args.ko_seg))
    en = read_en_files([Path(p) for p in args.en_seg])
    missing = [sid for sid in order if segs[sid]["action"] == "translate" and sid not in en]
    print(f"{len(missing)} segment(s) still to translate")
    for sid in missing[: args.limit]:
        print(f"  {sid}  {EN_TOKEN_RE.sub('', segs[sid]['text'])[:70]}")
    return 0 if not missing else 1


def cmd_apply(args) -> int:
    src = Path(args.source)
    en = read_en_files([Path(p) for p in args.en_seg])
    ko_meta = None
    if args.ko_seg:
        ko_meta, _, _ = read_segfile(Path(args.ko_seg))
    ext = src.suffix.lower()
    out = Path(args.output) if args.output else Path(f"{src.stem}_EN{src.suffix}")
    if ext == ".docx":
        if etree is None:
            print("lxml is required for .docx: pip install lxml")
            return 2
        log = docx_apply(src, en, out, args.comments, ko_meta, args.keep_revisions)
    else:
        log = textfile_apply(src, en, out, ko_meta)
    print(f"wrote {out}")
    log.dump("apply")
    return 0


def cmd_replace(args) -> int:
    """Change one English rendering to another in every English segment file at once."""
    flags = 0 if args.case_sensitive else re.I
    pat = re.compile(r"(?<![A-Za-z])" + re.escape(args.find) + r"(?![A-Za-z])", flags)
    only = set(args.ids.split(",")) if args.ids else None
    total = 0
    for path in [Path(p) for p in args.en_seg]:
        lines = path.read_text(encoding="utf-8").split("\n")
        cur = None
        changed = []
        for k, line in enumerate(lines):
            m = HEADER_RE.match(line)
            if m:
                cur = m.group(1)
                continue
            if cur is None or line.startswith("<!--") or (only and cur not in only):
                continue

            def rep(mm, to=args.to):
                if not args.case_sensitive and mm.group(0)[:1].isupper() and to[:1].islower():
                    return to[:1].upper() + to[1:]
                return to

            new, n = pat.subn(rep, line)
            if n:
                total += n
                pos = pat.search(line).start()
                a, b = max(0, pos - 30), pos + len(args.find) + 30
                changed.append((cur, n, line[a:b], new[a:a + (b - a) + len(args.to) - len(args.find)]))
                if not args.dry_run:
                    lines[k] = new
        for cid, n, old, new in changed:
            print(f"{path.name} {cid}: {n}x  ...{old}... -> ...{new}...")
        if changed and not args.dry_run:
            path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"{'would change' if args.dry_run else 'changed'} {total} occurrence(s) of '{args.find}' -> '{args.to}'")
    return 0


def cmd_media(args) -> int:
    """Copy the images of a .docx in reading order, with the caption that follows each one."""
    src = Path(args.source)
    out = Path(args.output or (src.stem + "_media"))
    out.mkdir(parents=True, exist_ok=True)
    z = zipfile.ZipFile(src)
    rels = {}
    if "word/_rels/document.xml.rels" in z.namelist():
        rroot = etree.fromstring(z.read("word/_rels/document.xml.rels"))
        for r in rroot:
            rels[r.get("Id")] = r.get("Target")
    root = etree.fromstring(z.read("word/document.xml"))
    paras = list(root.iter(W + "p"))
    R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
    n = 0
    for idx, p in enumerate(paras):
        embeds = [el.get(R_EMBED) for el in p.iter() if el.get(R_EMBED)]
        for rid in embeds:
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
    print(f"{n} image(s) -> {out}. Open them: English labels inside figures are the author's own terms; Korean text inside figures must be redrawn.")
    return 0


def cmd_stats(args) -> int:
    meta, segs, order = read_segfile(Path(args.ko_seg))
    by = {}
    for sid in order:
        s = segs[sid]
        key = (s["action"], s["lang"])
        by[key] = by.get(key, 0) + 1
    print(f"{meta.get('source')} ({meta.get('format')}): {len(order)} segments")
    for (a, l), c in sorted(by.items()):
        print(f"  {a or '-':9s} {l or '-':6s} {c}")
    return 0


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("extract")
    a.add_argument("source")
    a.add_argument("-o", "--output")
    a.add_argument("--comments", action="store_true", help="also segment Word comments")
    a.set_defaults(func=cmd_extract)
    a = sub.add_parser("split")
    a.add_argument("ko_seg")
    a.add_argument("--max-chars", type=int, default=6000)
    a.set_defaults(func=cmd_split)
    a = sub.add_parser("todo")
    a.add_argument("ko_seg")
    a.add_argument("en_seg", nargs="*")
    a.add_argument("--limit", type=int, default=40)
    a.set_defaults(func=cmd_todo)
    a = sub.add_parser("apply")
    a.add_argument("source")
    a.add_argument("en_seg", nargs="+")
    a.add_argument("-o", "--output")
    a.add_argument("--ko-seg", help="the .ko.seg.md file, to confirm the source did not change")
    a.add_argument("--comments", action="store_true")
    a.add_argument("--keep-revisions", action="store_true",
                   help="leave tracked changes outside the translated paragraphs as they are")
    a.set_defaults(func=cmd_apply)
    a = sub.add_parser("stats")
    a.add_argument("ko_seg")
    a.set_defaults(func=cmd_stats)
    a = sub.add_parser("replace", help="change one English rendering everywhere in the English segment files")
    a.add_argument("en_seg", nargs="+")
    a.add_argument("--from", dest="find", required=True)
    a.add_argument("--to", required=True)
    a.add_argument("--ids", help="comma-separated segment ids to limit the change to")
    a.add_argument("--case-sensitive", action="store_true")
    a.add_argument("--dry-run", action="store_true", help="show what would change without writing")
    a.set_defaults(func=cmd_replace)
    a = sub.add_parser("media", help="copy the figures of a .docx in reading order")
    a.add_argument("source")
    a.add_argument("-o", "--output")
    a.set_defaults(func=cmd_media)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
