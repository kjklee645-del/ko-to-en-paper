#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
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
import copy
import glob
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

class DocxParaWriter(DocxPara):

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

def accept_all_revisions(root) -> int:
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
            dp = DocxParaWriter(p)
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

