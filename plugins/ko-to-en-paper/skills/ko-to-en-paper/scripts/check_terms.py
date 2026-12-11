#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""
check_terms.py - terminology consistency between a Korean manuscript and its
English translation: the glossary, the 피할 표현 column and spelling variants.

  python check_terms.py paper.ko.seg.md paper.en*.seg.md --glossary paper.glossary.md
         [--glossary my-terms.csv] [-o 검사_용어.md]
  python check_terms.py --en-only draft.seg.md [draft.en.seg.md] --glossary terms.md

What it reports
  1  Glossary: every segment whose Korean contains a glossary term must use that
     term's English. One Korean cell may list variants ("검지기, 감지기"); Korean
     spacing is ignored; short forms written after ';' in the English cell count.
     A miss shows what the translation used instead. Words in the 피할 표현 column
     are errors, and so is a Korean term listed twice in one glossary with
     different English. With several glossaries the first one wins; overrides are
     info. Glossaries may be Markdown tables, TSV or CSV.
  2  One English term, several spellings: capitalization, closed or hyphenated
     forms, and the full form written again after its abbreviation was defined.
--en-only checks an English draft by itself (no Korean source): check 2 and the
피할 표현 column. Same Korean rendered two ways is found by term_drift.py.
Exit status 1 when an avoid-word or a conflict inside one glossary is found.
"""
from __future__ import annotations

import argparse
import csv
import glob
import io
import re
import sys
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path


HANGUL_RE = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")

HEADER_RE = re.compile(r"^@@ (\S+)(.*)$")

ATTR_RE = re.compile(r'(\w[\w-]*)=("([^"]*)"|\S+)')

EN_TOKEN_RE = re.compile(r"⟦(\d+)⟧|⟨(/?)(b|i|u|sup|sub|s\d+)⟩")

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


def strip(text: str) -> str:
    return EN_TOKEN_RE.sub("", text)

def prose(text: str, fmt: str) -> str:
    t = strip(text)
    if fmt in ("tex", "md"):
        t = re.sub(r"\$\$.+?\$\$", "X", t, flags=re.S)
        t = re.sub(r"\\\[.+?\\\]", "X", t, flags=re.S)
        t = re.sub(r"\\begin\{(equation|align|gather|multline|eqnarray|tabular|tabularx|algorithmic|algorithm)\*?\}.*?\\end\{\1\*?\}", "X", t, flags=re.S)
        t = re.sub(r"(?<![\\$])\$(?!\$).+?(?<!\\)\$", "X", t, flags=re.S)
        t = re.sub(r"\\(?:cite[a-zA-Z]*|ref|eqref|autoref|cref|Cref|label|includegraphics|url|href|SI|si|num|qty|unit|IEEEmembership|thanks|markboth)\*?(?:\[[^\]]*\])*\{[^{}]*\}(?:\{[^{}]*\})?", "X", t)
        t = re.sub(r"\\[a-zA-Z]+\*?", "", t)
        t = re.sub(r"\[@[^\]]*\]", "X", t)
        t = t.replace("{", "").replace("}", "").replace("~", " ")
        if fmt == "md":
            t = "\n".join(ln for ln in t.split("\n") if not ln.lstrip().startswith("|"))
    return t

def sentences(text: str) -> list[str]:
    t = re.sub(r"\b(e\.g|i\.e|et al|Fig|Figs|Eq|Eqs|No|Vol|vs|cf|approx|ca)\.", lambda m: m.group(0).replace(".", "§"), text)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])", t)
    return [p.replace("§", ".") for p in parts if p.strip()]

def find_sections(order: list[str], texts: dict, fmt: str) -> dict:
    sec = {"abstract": [], "highlights": [], "keywords": []}
    mode = None
    for sid in order:
        t = strip(texts.get(sid, "")).strip()
        low = t.lower()
        if fmt == "tex":
            if "\\begin{abstract}" in t:
                mode = "abstract"
            if mode == "abstract":
                sec["abstract"].append(sid)
                if "\\end{abstract}" in t:
                    mode = None
            if re.search(r"\\begin\{IEEEkeywords\}|\\keywords\{|^keywords", t, re.I):
                sec["keywords"].append(sid)
            continue
        head = re.sub(r"^[#*\s]+|[*:\s]+$", "", low)
        if head in ("abstract", "summary"):
            mode = "abstract"
            continue
        if head == "highlights":
            mode = "highlights"
            continue
        if low.startswith(("keywords", "key words", "index terms", "**keywords")):
            sec["keywords"].append(sid)
            mode = None
            continue
        if mode and (re.match(r"^(#+\s|\d+(\.\d+)*\.?\s+[A-Z])", t) or len(t) < 60 and t.istitle() and mode == "abstract" and sec["abstract"]):
            mode = None
        if mode:
            sec[mode].append(sid)
    return sec


EN_STOP = set("""a an the of in on at for to by with from as and or but nor is are was were be been being this that
these those it its their our we they which who whom whose than then there here into onto over under between among per
via about after before during while when where how what why not no can could may might will would should must also
such each every all any both either neither more most less least very much many few other another same different only
just even if so thus however therefore i e g et al s has have had do does did using used use uses based show shows
shown showed one two three four five six seven eight nine ten first second third well new rather relatively whereas
because although since until upon within without across along toward towards respectively approximately mainly
study studies research paper result results table fig figure section eq""".split())

WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'’\-]*")

def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)

FAMILY_RULES = [("ications", "y"), ("ication", "y"), ("ified", "ify"), ("ifies", "ify"), ("ifying", "ify"),
                ("izations", "ize"), ("ization", "ize"), ("ized", "ize"), ("izes", "ize"), ("izing", "ize"),
                ("yses", "yze"), ("ysis", "yze"), ("yzed", "yze"), ("yzes", "yze"), ("yzing", "yze"),
                ("ations", "ate"), ("ation", "ate"), ("ated", "ate"), ("ates", "ate"), ("ating", "ate"),
                ("ies", "y"), ("ied", "y"), ("ying", "y"), ("sses", "ss"), ("xes", "x"), ("ches", "ch"),
                ("shes", "sh"), ("ing", ""), ("ed", ""), ("s", "")]

def family(w: str) -> str:
    w = w.lower()
    for suf, rep in FAMILY_RULES:
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not (suf == "s" and w.endswith("ss")):
            w = w[: -len(suf)] + rep
            break
    return w[:-1] if w.endswith("e") and len(w) > 4 else w

def singular(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is", "ics", "'s")):
        return w[:-1]
    return w

def en_words(text: str, split_hyphens: bool = False) -> list[str]:
    out = []
    for w in WORD_RE.findall(text):
        w = w.lower().strip("'’-")
        parts = [x for x in re.split(r"[-–]", w) if x] if split_hyphens else [w]
        out.extend(singular(x) for x in parts)
    return out

def en_pattern(term: str) -> re.Pattern:
    words = [w for w in re.split(r"[\s\-–]+", term.lower()) if w]
    body = r"[\s\-–]+".join(re.escape(w) + r"[a-z]{0,4}" for w in words)
    return re.compile(r"(?<![A-Za-z])" + body + r"(?![A-Za-z])", re.I)

class Term:
    def __init__(self, ko, main, alts, avoid, abbr, src, line):
        self.ko, self.main, self.alts, self.avoid, self.abbr, self.src, self.line = ko, main, alts, avoid, abbr, src, line
        self.pats = [en_pattern(x) for x in [main] + alts if x]
        if abbr:
            self.pats.append(re.compile(r"(?<![A-Za-z])" + re.escape(abbr) + r"s?(?![A-Za-z])"))

def term_used(term: Term, text: str) -> bool:
    if any(p.search(text) for p in term.pats):
        return True
    fams = [family(w) for w in re.findall(r"[A-Za-z]+", text)]
    for name in [term.main] + term.alts:
        ts = [family(w) for w in re.findall(r"[A-Za-z]+", name)]
        n = len(ts)
        if n and any(fams[i:i + n] == ts for i in range(len(fams) - n + 1)):
            return True
    return False

def split_cells(line: str) -> list[str] | None:
    s = line.strip()
    if s.startswith("|"):
        return [c.strip() for c in s.strip("|").split("|")]
    if "\t" in s:
        return [c.strip() for c in s.split("\t")]
    return None

def glossary_rows(path: Path):
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".csv":
        for n, row in enumerate(csv.reader(io.StringIO(text)), start=1):
            yield n, [c.strip() for c in row]
        return
    for n, line in enumerate(text.splitlines(), start=1):
        yield n, split_cells(line)

def load_glossaries(paths: list[Path]) -> tuple[list[Term], list[tuple[bool, str]]]:
    terms: list[Term] = []
    conflicts: list[tuple[bool, str]] = []
    seen: dict = {}
    for path in paths:
        avoid_col = None
        for n, cells in glossary_rows(path):
            if not cells or len(cells) < 2:
                continue
            if set(cells[0]) <= set("-: ") and set(cells[1]) <= set("-: "):
                continue
            if cells[0] in ("한국어", "Korean", "ko", "약어") or cells[1].lower() in ("english", "en", "영어", "english expansion found"):
                avoid_col = next((k for k, c in enumerate(cells) if "피할" in c or "avoid" in c.lower()), None)
                continue
            ko_cell, en_cell = cells[0], cells[1]
            if not ko_cell or not en_cell or ko_cell.startswith("("):
                continue
            variants = [v.strip() for v in re.split(r"[,;，]", ko_cell) if v.strip()]
            parts = [x.strip() for x in en_cell.split(";") if x.strip()]
            if not parts:
                continue
            m_ab = re.search(r"\(([A-Z][A-Za-z0-9\-]*)\)\s*$", parts[0])
            abbr = m_ab.group(1) if m_ab else ""
            if re.fullmatch(r"[A-Z][A-Z0-9\-]+", ko_cell):
                abbr = ko_cell
            clean = [re.sub(r"\s*\([^)]*\)\s*$", "", x).strip() for x in parts]
            avoid = []
            if avoid_col is not None and len(cells) > avoid_col and cells[avoid_col]:
                avoid = [a.strip() for a in re.split(r"[;]", cells[avoid_col]) if a.strip()]
            keep = []
            for v in variants:
                key = nospace(v)
                if key in seen and seen[key][0].lower() != clean[0].lower():
                    first, where, fname = seen[key]
                    if fname == path.name:
                        conflicts.append((True, f"'{v}' is '{first}' ({where}) and '{clean[0]}' ({path.name}:{n}); keep one row"))
                    else:
                        conflicts.append((False, f"'{v}': using '{first}' from {where}; {path.name}:{n} has '{clean[0]}'"))
                    continue
                seen.setdefault(key, (clean[0], f"{path.name}:{n}", path.name))
                keep.append(v)
            if keep:
                terms.append(Term(keep, clean[0], clean[1:], avoid, abbr, path.name, n))
    return terms, conflicts

def used_instead(term: Term, text: str) -> list[str]:
    words = en_words(text)
    tw = [singular(w) for w in re.split(r"[\s\-–]+", term.main.lower()) if w]
    head = tw[-1] if tw else ""
    content = [w for w in tw if w not in EN_STOP]
    found = []
    for want in ([head], content):
        for n in range(2, len(tw) + 2):
            for i in range(len(words) - n + 1):
                g = words[i:i + n]
                if g[0] in EN_STOP or g[-1] in EN_STOP or any(w in EN_STOP and w != "of" for w in g):
                    continue
                if any(w in g for w in want) and " ".join(g) not in found:
                    found.append(" ".join(g))
        if found:
            break
    first = content[0] if content else head
    found = [g for g in found if not any(g != h and f" {g} " in f" {h} " for h in found)]
    def likely(g: str) -> bool:
        return g.split()[-1] == head or g.split()[0] == first

    if any(likely(g) for g in found):
        found = [g for g in found if likely(g)]
    found.sort(key=lambda g: (len(g.split()), g))
    return found[:2]

def long_form(before: str, abbr: str) -> str:
    letters = re.sub(r"[^A-Za-z]", "", abbr.rstrip("s") if abbr.endswith("s") and abbr[:-1].isupper() else abbr).lower()
    words = before.split()
    for k in range(1, min(len(words), 9) + 1):
        cand = words[-k:]
        initials = "".join(p[0] for w in cand for p in re.split(r"[-–]", w) if p and p[0].isalpha()).lower()
        if initials == letters or "".join(w[0] for w in cand if w[0].isalpha()).lower() == letters:
            return " ".join(cand)
    return " ".join(words[-max(1, len(letters)):])

def prepare(ko_seg: str, en_segs: list, en_only: bool):
    meta, ko, order = read_segfile(Path(ko_seg))
    fmt = meta.get("format", "docx")
    en = read_en_files([Path(p) for p in en_segs]) if en_segs else {}

    def ko_plain(sid):
        t = EN_TOKEN_RE.sub(" ", ko[sid]["text"])
        if fmt == "tex":
            t = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in t.split("\n"))
        return t

    pool = [] if en_only else [sid for sid in order if sid in en and not en[sid]["delete"]
                               and "keep" not in en[sid]["flags"] and HANGUL_RE.search(ko_plain(sid))]
    en_text = {sid: prose(en[sid]["text"], fmt) for sid in pool}
    ko_text = {sid: ko_plain(sid) for sid in pool}
    ko_flat = {sid: nospace(t) for sid, t in ko_text.items()}
    return meta, fmt, ko, order, en, pool, en_text, ko_text, ko_flat

def findings_table(E: list, W: list, I: list) -> list:
    out = []
    if E or W or I:
        out += ["| level | type | id | finding |", "|---|---|---|---|"]
        for level, rows in (("E", E), ("W", W), ("I", I)):
            for typ, sid, msg in rows:
                out.append(f"| {level} | {typ} | {sid} | {msg.replace('|', '/')} |")
        out.append("")
    return out


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ko_seg", help="Korean segment file (with --en-only: the segment file of the English document)")
    ap.add_argument("en_seg", nargs="*", help="English segment file(s)")
    ap.add_argument("--en-only", action="store_true",
                    help="check an English document by itself (no Korean source): spelling variants, abbreviations, 피할 표현")
    ap.add_argument("--glossary", action="append", default=[], help="glossary file; repeat for more (the first wins)")
    ap.add_argument("-o", "--output", help="Markdown report")
    args = ap.parse_args(argv)
    if not args.en_seg and not args.en_only:
        ap.error("give the English segment file(s), or --en-only to check an English document by itself")
    meta, fmt, ko, order, en, pool, en_text, ko_text, ko_flat = prepare(args.ko_seg, args.en_seg, args.en_only)
    E, W, I = [], [], []

    terms, conflicts = load_glossaries([Path(g) for g in args.glossary])
    for same_file, c in conflicts:
        if same_file:
            E.append(("glossary conflict", "-", c))
        else:
            I.append(("glossary override", "-", c))
    gl_rows = []
    for term in terms:
        hits = [sid for sid in pool if any(nospace(v) in ko_flat[sid] for v in term.ko)]
        misses = [sid for sid in hits if not term_used(term, en_text[sid])]
        gl_rows.append((term, len(hits), len(hits) - len(misses)))
        for sid in misses:
            alt = used_instead(term, en_text[sid])
            W.append(("glossary", sid, f"'{'/'.join(term.ko)}' should be '{term.main}'"
                      + (f"; found: {', '.join(repr(a) for a in alt)}" if alt else "")))


    all_ids = [sid for sid in order if (sid in en and not en[sid]["delete"]) or (sid not in en and ko[sid]["action"] == "keep")]
    body = OrderedDict()
    full = OrderedDict()
    heading_ids = set()
    for k_ref, sid in enumerate(all_ids):
        head_txt = EN_TOKEN_RE.sub("", ko[sid]["text"] if sid not in en else en[sid]["text"]).strip().strip("#*: ").lower()
        if head_txt in ("references", "reference", "bibliography", "참고문헌", "literature cited") or "\\begin{thebibliography}" in head_txt \
                or head_txt.startswith("\\bibliography"):
            all_ids = all_ids[:k_ref]
            break
    for sid in all_ids:
        raw = en[sid]["text"] if sid in en and "keep" not in en[sid]["flags"] else ko[sid]["text"]
        if HANGUL_RE.search(EN_TOKEN_RE.sub("", raw)):
            continue
        full[sid] = prose(raw, fmt)
        a = ko[sid]["attrs"]
        style = (a.get("style") or "").lower()
        txt = prose(raw, fmt)
        if fmt == "tex":
            txt = prose(re.sub(r"\\(?:sub)*section\*?\{[^}]*\}|\\caption\{[^}]*\}|\\title\{[^}]*\}", " ", raw), fmt)
        if (style.startswith(("heading", "title", "caption")) or a.get("kind") in ("heading",)
                or re.match(r"^\s*(?:#|\*\*)?\s*(Table|Fig\.|Figure|Figs\.)\s*\d", txt)):
            heading_ids.add(sid)
        body[sid] = txt
    forms = defaultdict(Counter)
    for sid, txt in body.items():
        if sid in heading_ids:
            continue
        for snt in sentences(txt):
            ws = re.findall(r"[A-Za-z][A-Za-z0-9\-]*", snt)
            for n in (2, 3, 4):
                for i in range(1, len(ws) - n + 1):
                    g = ws[i:i + n]
                    if g[0].lower() in EN_STOP or g[-1].lower() in EN_STOP:
                        continue
                    forms[" ".join(w.lower() for w in g)][" ".join(g)] += 1
    reported = []
    for lp in sorted(forms, key=lambda x: -len(x.split())):
        f = forms[lp]
        capped = {x: c for x, c in f.items() if sum(1 for w in x.split() if w[0].isupper() and not w.isupper()) >= 2}
        lower = f.get(lp, 0)
        if capped and lower and not any(lp in r for r in reported):
            reported.append(lp)
            W.append(("capitalization", "-", f"{', '.join(f'{x!r} ×{c}' for x, c in capped.items())} vs '{lp}' ×{lower}"))
    words_all = Counter()
    bigrams_all = Counter()
    for sid, txt in body.items():
        ws = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-]*[A-Za-z]|[A-Za-z]", txt)]
        words_all.update(ws)
        bigrams_all.update(" ".join(ws[i:i + 2]) for i in range(len(ws) - 1))
    for w, c in words_all.items():
        if "-" not in w or not all(p.isalpha() for p in w.split("-")) or len(w.split("-")) != 2:
            continue
        closed, opened = w.replace("-", ""), w.replace("-", " ")
        if words_all.get(closed):
            W.append(("hyphenation", "-", f"'{w}' ×{c} vs '{closed}' ×{words_all[closed]}: choose one"))
        if bigrams_all.get(opened):
            I.append(("hyphenation", "-", f"'{w}' ×{c} vs '{opened}' ×{bigrams_all[opened]} (hyphenate only before a noun)"))
    sec = find_sections(list(body.keys()), body, fmt)
    abstract_ids = set(sec["abstract"])
    defined = {}
    for sid, txt in body.items():
        if sid in abstract_ids:
            continue
        for m in re.finditer(r"([A-Za-z][A-Za-z\-–’' ]{2,90}?)\s*\(([A-Z][A-Za-z0-9\-]*[A-Z0-9]s?)\)", txt):
            ab = m.group(2)
            if ab not in defined:
                defined[ab] = (long_form(m.group(1), ab).lower(), sid)
    order_idx = {sid: k for k, sid in enumerate(body.keys())}
    for ab, (lf, sid0) in defined.items():
        if len(lf.split()) < 2:
            continue
        pat = re.compile(r"(?<![A-Za-z])" + re.escape(lf).replace("\\ ", r"[\s\-]+") + r"s?(?![A-Za-z])(?!\s*\()", re.I)
        later = [sid for sid, txt in body.items() if order_idx[sid] > order_idx[sid0] and sid not in abstract_ids
                 and sid not in heading_ids and pat.search(txt)]
        if later:
            W.append(("abbreviation", ",".join(later[:6]), f"'{lf}' written out again after {ab} was defined in {sid0}; use {ab}"))

    scope = dict(full)
    scope.update(en_text)
    pool_set = set(pool)
    for term in terms:
        for a in term.avoid:
            ap_ = en_pattern(a)
            for sid, txt in scope.items():
                if not ap_.search(txt):
                    continue
                if sid in pool_set or args.en_only:
                    E.append(("avoid", sid, f"'{a}' is listed under 피할 표현 for '{term.main}'"))
                else:
                    W.append(("avoid", sid, f"'{a}' (피할 표현 for '{term.main}') is in English kept from the original"))

    out = [f"# Terminology check: {meta.get('source', '?')}", ""]
    if args.en_only:
        out.append(f"- English-only check (no Korean source): {len(body)} segments; glossary terms: {len(terms)} from {len(args.glossary)} file(s)")
    else:
        out.append(f"- translated segments compared: {len(pool)}; glossary terms: {len(terms)} from {len(args.glossary)} file(s)")
    out.append(f"- errors: {len(E)}, warnings: {len(W)}, info: {len(I)}")
    used = [r for r in gl_rows if r[1]]
    if used:
        ok = sum(1 for r in used if r[1] == r[2])
        out.append(f"- glossary terms found in the source: {len(used)}, used consistently: {ok}")
    out.append("")
    out += findings_table(E, W, I)
    if used:
        out += ["## Glossary coverage", "", "| 한국어 | English | segments | consistent |", "|---|---|---|---|"]
        for term, n, okn in sorted(used, key=lambda r: (r[2] - r[1], -r[1])):
            out.append(f"| {'/'.join(term.ko)} | {term.main} | {n} | {okn} |")
        out.append("")
    report = "\n".join(out) + "\n"
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"wrote {args.output}")
    print("\n".join(line for line in out[:6] if not line.startswith("|")))
    for level, rows in (("E", E), ("W", W)):
        for typ, sid, msg in rows[:25]:
            print(f"  {level} [{typ}] {sid}: {msg}")
    return 1 if E else 0

if __name__ == "__main__":
    sys.exit(main())

