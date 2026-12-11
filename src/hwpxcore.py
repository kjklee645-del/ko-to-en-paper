#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hwpxcore - read and rewrite HWPX (Hangul) paragraphs without touching anything else."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

try:
    from lxml import etree
except ImportError:
    etree = None

from segfile import EN_TOKEN_RE, HANGUL_RE, INVALID_XML_RE, Log, lang_of, sha256_of

HP = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
HH = "{http://www.hancom.co.kr/hwpml/2011/head}"
# objects that set up the page or section rather than sit in the sentence: they stay at the paragraph's edge
LAYOUT = {"secPr", "colPr", "header", "footer", "pageNum", "pageNumCtrl", "pageHiding", "newNum", "bookmark"}
WHERE = {"footNote": "footnote", "endNote": "endnote", "caption": "caption", "drawText": "textbox",
         "header": "header", "footer": "footer", "hiddenComment": "comment", "memo": "memo", "memogroup": "memo"}
TOKEN_RE = re.compile(r"⟦(\d+)⟧|⟨(/?)([a-z]+)(\d*)⟩")
PREVIEW = "Preview/PrvText.txt"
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
    """Style names and a short description of each character shape (bold, italic, sup ...)."""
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
    """Own text of one hp:p (nested paragraphs in tables, notes and captions are separate)."""

    def __init__(self, p):
        self.p = p
        atoms = []  # ("c", char, charPr) | ("o", element, charPr, inline)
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


def drop_layout_cache(p, own: bool = True) -> None:
    """Remove the line layout cache of p and of the paragraphs holding it. Hangul trusts a cached line
    count and presses changed text into it; a cell or caption that grows makes the holding line taller."""
    for target in ([p] if own else []) + [a for a in p.iterancestors() if lname(a) == "p"]:
        for c in [c for c in target if lname(c).lower() == "linesegarray"]:
            target.remove(c)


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


class HwpxParaWriter(HwpxPara):
    """HwpxPara plus the code that writes a translated paragraph back (used only by apply)."""

    def rebuild(self, en_text: str, log: Log, pid: str) -> bool:
        found = [int(m.group(1)) for m in TOKEN_RE.finditer(en_text) if m.group(1)]
        if sorted(found) != sorted(self.ph):
            log.add(f"{pid}: objects ⟦n⟧ missing or repeated (source {sorted(self.ph)}, English {sorted(found)}); "
                    "paragraph left unchanged")
            return False
        by_n = {n: cp for cp, n in self.style_ids.items()}
        runs, stack, dropped = [], [], set()
        state = {"run": None, "t": None, "cp": None}

        def new_run(cp):
            r = etree.Element(HP + "run")
            r.set("charPrIDRef", cp)
            runs.append(r)
            state.update(run=r, cp=cp, t=None)

        def need_t(cp):
            if state["run"] is None or state["cp"] != cp:
                new_run(cp)
            if state["t"] is None:
                state["t"] = etree.SubElement(state["run"], HP + "t")
            return state["t"]

        def add_text(s, cp):
            s = INVALID_XML_RE.sub("", s)
            t = need_t(cp)
            if len(t):
                t[-1].tail = (t[-1].tail or "") + s
            else:
                t.text = (t.text or "") + s

        def put(a, cp_text):
            a[1].tail = None
            if a[3]:
                need_t(cp_text).append(a[1])
                return
            if state["run"] is None or state["cp"] != a[2]:
                new_run(a[2])
            state["run"].append(a[1])
            state["t"] = None

        for a in self.prefix:
            put(a, a[2])
        pos = 0
        for m in TOKEN_RE.finditer(en_text):
            if m.start() > pos:
                add_text(en_text[pos:m.start()], stack[-1] if stack else self.base)
            pos = m.end()
            if m.group(1):
                put(self.ph[int(m.group(1))], stack[-1] if stack else self.base)
            elif m.group(3) == "s" and m.group(4) and int(m.group(4)) in by_n:
                if not m.group(2):
                    stack.append(by_n[int(m.group(4))])
                elif stack:
                    stack.pop()
            else:
                dropped.add(f"⟨{m.group(3)}{m.group(4)}⟩")
        if pos < len(en_text):
            add_text(en_text[pos:], stack[-1] if stack else self.base)
        for a in self.suffix:
            put(a, a[2])
        if not runs:
            need_t(self.base)
        if dropped:
            log.add(f"{pid}: {' '.join(sorted(dropped))} is not one of this paragraph's character shapes "
                    "(.hwpx keeps only its own ⟨sN⟩); text kept without it")
        old = [c for c in self.p if lname(c) == "run" or lname(c).lower() == "linesegarray"]
        at = self.p.index(old[0]) if old else len(self.p)
        for c in old:
            self.p.remove(c)
        for k, r in enumerate(runs):
            self.p.insert(at + k, r)
        drop_layout_cache(self.p)
        return True

    def delete(self, log: Log, pid: str) -> str:
        parent = self.p.getparent()
        siblings = [c for c in parent if lname(c) == "p"] if parent is not None else []
        if self.prefix or self.suffix or len(siblings) <= 1:
            self.rebuild("".join(f"⟦{n}⟧" for n in sorted(self.ph)), log, pid)
            log.add(f"{pid}: emptied instead of deleted (it holds the section settings or is the only paragraph "
                    f"in its cell or note){'; its objects were kept' if self.ph else ''}")
            return "emptied"
        lost = sorted({kind_of(a[1]).split(":")[-1] for a in self.ph.values() if not a[3]})
        if lost:
            log.add(f"{pid}: deleted together with its {', '.join(lost)}")
        drop_layout_cache(self.p, own=False)
        parent.remove(self.p)
        return "deleted"


def xml_bytes(root, original: bytes) -> bytes:
    m = re.match(rb"<\?xml[^>]*\?>", original)
    decl = m.group(0) if m else b'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
    return decl + etree.tostring(root, encoding="UTF-8")


def fix_caret(settings: bytes, roots: list) -> bytes | None:
    """Point a caret left on a body paragraph that is gone at the start of the body, as Hangul would."""
    m = re.search(rb"<(?:[\w.-]+:)?CaretPosition\b[^>]*>", settings)
    if not m:
        return None
    tag = m.group(0)
    lid, para = re.search(rb'listIDRef="(\d+)"', tag), re.search(rb'paraIDRef="(\d+)"', tag)
    body = [c for root in roots for c in root if lname(c) == "p"]
    if not body or not lid or lid.group(1) != b"0" or not para or int(para.group(1)) < len(body):
        return None
    start = 0
    for a in HwpxPara(body[0]).prefix:
        start += 8 * max(1, len(a[1])) if lname(a[1]) == "ctrl" else 8
    new = re.sub(rb'paraIDRef="\d+"', b'paraIDRef="0"', tag)
    new = re.sub(rb'\bpos="\d+"', f'pos="{start}"'.encode(), new)
    return settings.replace(tag, new, 1)


def preview_text(roots: list, limit: int = 1024) -> bytes:
    lines, size = [], 0
    for root in roots:
        for p in root.iter(HP + "p"):
            if size >= limit:
                break
            text = HwpxPara(p).plain().strip()
            if text and where_of(p).get("where") not in ("memo", "comment"):
                lines.append(text)
                size += len(text) + 2
    return "\r\n".join(lines)[:limit].encode("utf-8")


def hwpx_apply(src: Path, en: dict, out: Path, ko_meta: dict | None) -> Log:
    log = Log()
    if out.resolve() == src.resolve():
        raise SystemExit("choose an output name other than the source file (-o)")
    if ko_meta and ko_meta.get("sha256") not in (None, "-", sha256_of(src)):
        log.add("WARNING: the source file changed after extraction; paragraph ids may not match. Re-run extract.")
    zin = open_hwpx(src)
    roots, raws, changed, known = {}, {}, set(), set()
    applied = deleted = 0
    top_deleted = False
    for k, name in enumerate(section_names(zin)):
        raws[name] = zin.read(name)
        root = roots[name] = parse_part(zin, name)
        for idx, p in enumerate(list(root.iter(HP + "p"))):
            pid = f"s{k}:{idx:04d}"
            known.add(pid)
            seg = en.get(pid)
            if seg is None or not any(a is root for a in p.iterancestors()):
                continue
            w = HwpxParaWriter(p)
            if seg["delete"]:
                top = p.getparent() is root
                top_deleted = w.delete(log, pid) == "deleted" and top or top_deleted
                deleted += 1
                changed.add(name)
            elif "keep" not in seg["flags"] and w.rebuild(seg["text"], log, pid):
                applied += 1
                changed.add(name)
    parts = {name: xml_bytes(roots[name], raws[name]) for name in changed}
    names = zin.namelist()
    if parts:
        ordered = [roots[n] for n in section_names(zin)]
        if top_deleted and "settings.xml" in names:
            fixed = fix_caret(zin.read("settings.xml"), ordered)
            if fixed:
                parts["settings.xml"] = fixed
        if PREVIEW in names:
            parts[PREVIEW] = preview_text(ordered)
        if any(n.startswith("META-INF/signature") for n in names):
            log.add("the source carried a digital signature, which no longer matches the changed text")
    infos = sorted(zin.infolist(), key=lambda i: i.filename != "mimetype")
    with zipfile.ZipFile(out, "w") as zout:
        for item in infos:
            zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
            zi.compress_type = zipfile.ZIP_STORED if item.filename == "mimetype" else item.compress_type
            zi.external_attr = item.external_attr
            zout.writestr(zi, parts.get(item.filename, zin.read(item.filename)))
    log.add(f"applied {applied} paragraph(s), deleted {deleted}")
    unknown = [k for k in en if k not in known]
    if unknown:
        log.add(f"ids not found in the source: {unknown[:10]}{' ...' if len(unknown) > 10 else ''}")
    return log
