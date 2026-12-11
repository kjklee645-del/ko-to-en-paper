#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""
hwpx_apply.py - put the English back into a Hangul (.hwpx) manuscript without
touching anything else.

  python hwpx_apply.py paper.hwpx paper.en.seg.md [more.en.seg.md ...]
         [-o paper_EN.hwpx] [--ko-seg paper.ko.seg.md]

In an English segment file "@@ <id>" + English replaces the paragraph,
"@@ <id> DELETE" removes it (a paragraph that must stay keeps only its objects),
a missing id keeps it. Keep every ⟦n⟧ exactly once; ⟨sN⟩ must be one of the
paragraph's own shapes. Line layout is recalculated when Hangul opens the file.
Requires Python 3.8+ and lxml.
"""
from __future__ import annotations

import argparse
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


HP = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"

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

def drop_layout_cache(p, own: bool = True) -> None:
    for target in ([p] if own else []) + [a for a in p.iterancestors() if lname(a) == "p"]:
        for c in [c for c in target if lname(c).lower() == "linesegarray"]:
            target.remove(c)

class HwpxParaWriter(HwpxPara):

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


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("en_seg", nargs="+")
    ap.add_argument("-o", "--output")
    ap.add_argument("--ko-seg", help="the .ko.seg.md file, to confirm the source did not change")
    args = ap.parse_args(argv)
    if etree is None:
        print("lxml is required for .hwpx: pip install lxml")
        return 2
    src = Path(args.source)
    en = read_en_files([Path(p) for p in args.en_seg])
    ko_meta = read_segfile(Path(args.ko_seg))[0] if args.ko_seg else None
    out = Path(args.output) if args.output else Path(f"{src.stem}_EN{src.suffix}")
    log = hwpx_apply(src, en, out, ko_meta)
    print(f"wrote {out}")
    log.dump("apply")
    return 0

if __name__ == "__main__":
    sys.exit(main())

