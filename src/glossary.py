#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""glossary - glossary loading, English term matching and helpers for the terminology checks."""
from __future__ import annotations

import csv
import io
import re
from collections import Counter
from pathlib import Path

from segfile import EN_TOKEN_RE, HANGUL_RE, read_en_files, read_segfile
from textutil import prose

EN_STOP = set("""a an the of in on at for to by with from as and or but nor is are was were be been being this that
these those it its their our we they which who whom whose than then there here into onto over under between among per
via about after before during while when where how what why not no can could may might will would should must also
such each every all any both either neither more most less least very much many few other another same different only
just even if so thus however therefore i e g et al s has have had do does did using used use uses based show shows
shown showed one two three four five six seven eight nine ten first second third well new rather relatively whereas
because although since until upon within without across along toward towards respectively approximately mainly
study studies research paper result results table fig figure section eq""".split())
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'’\-]*")
CITE_PAREN_RE = re.compile(r"\([^()]*\b(?:19|20)\d{2}[a-z]?\b[^()]*\)")
NARRATIVE_CITE_RE = re.compile(r"\b[A-Z][A-Za-z'’\-]+(?:\s+(?:and|&)\s+[A-Z][A-Za-z'’\-]+|\s+et\s+al\.)?\s*\((?:19|20)\d{2}[a-z]?\)")


def clean_for_terms(text: str) -> str:
    t = CITE_PAREN_RE.sub(" ", text)
    t = NARRATIVE_CITE_RE.sub(" ", t)
    t = re.sub(r"\b(?:Table|Fig\.|Figure|Eq\.|Section|Appendix)\s*\(?[\dA-Z]+\)?", " ", t)
    return re.sub(r"[\d.,%±]+", " ", t)


SUFFIXES = ("izations", "ization", "ications", "ication", "ational", "ations", "ation", "ison", "ings", "ing",
            "ments", "ment", "ness", "ities", "ity", "ives", "ive", "ated", "ates", "ate", "ied", "ies", "zed", "zes",
            "zing", "ze", "ion", "ers", "er", "ed", "es", "s", "ly")


def stem(w: str) -> str:
    """Light stemmer: analysis/analyzed -> analy, calling/calls -> call, validation/validated -> valid."""
    if w.endswith(("ysis", "yses")):
        return w[:-3][:6]
    for suf in SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w[:6]


def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


FAMILY_RULES = [("ications", "y"), ("ication", "y"), ("ified", "ify"), ("ifies", "ify"), ("ifying", "ify"),
                ("izations", "ize"), ("ization", "ize"), ("ized", "ize"), ("izes", "ize"), ("izing", "ize"),
                ("yses", "yze"), ("ysis", "yze"), ("yzed", "yze"), ("yzes", "yze"), ("yzing", "yze"),
                ("ations", "ate"), ("ation", "ate"), ("ated", "ate"), ("ates", "ate"), ("ating", "ate"),
                ("ies", "y"), ("ied", "y"), ("ying", "y"), ("sses", "ss"), ("xes", "x"), ("ches", "ch"),
                ("shes", "sh"), ("ing", ""), ("ed", ""), ("s", "")]


def family(w: str) -> str:
    """Conservative key for inflected and verb/noun forms of one word; agent nouns (-or, -er) stay apart."""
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


def grams(words: list[str], nmax: int = 3, surface: dict | None = None) -> set:
    """Stemmed n-grams (n = 1..3) so that word forms group together; surface keeps how they were written."""
    out = set()
    for n in range(1, nmax + 1):
        for i in range(len(words) - n + 1):
            g = words[i:i + n]
            if g[0] in EN_STOP or g[-1] in EN_STOP or any(len(x) < 2 for x in g):
                continue
            if n == 1 and (len(g[0]) < 3 or g[0].isdigit()):
                continue
            key = " ".join(stem(x) for x in g)
            if surface is not None:
                surface.setdefault(key, Counter())[" ".join(g)] += 1
            out.add(key)
    return out


def show(g: str, surface: dict, texts: list | None = None) -> str:
    forms = surface.get(g)
    if not forms:
        return g
    out = []
    for w, _ in forms.most_common(2):
        real = w
        if texts:
            pat = re.compile(r"(?<![A-Za-z])" + r"[\s\-–]+".join(re.escape(x) + r"[a-z]{0,3}" for x in w.split())
                             + r"(?![A-Za-z])", re.I)
            for t in texts:
                m = pat.search(t)
                if m:
                    real = m.group(0).lower() if not m.group(0).isupper() else m.group(0)
                    break
        if real not in out:
            out.append(real)
    return "/".join(out)


def en_pattern(term: str) -> re.Pattern:
    words = [w for w in re.split(r"[\s\-–]+", term.lower()) if w]
    body = r"[\s\-–]+".join(re.escape(w) + r"[a-z]{0,4}" for w in words)
    return re.compile(r"(?<![A-Za-z])" + body + r"(?![A-Za-z])", re.I)


# ---------------------------------------------------------------- glossary

class Term:
    def __init__(self, ko, main, alts, avoid, abbr, src, line):
        self.ko, self.main, self.alts, self.avoid, self.abbr, self.src, self.line = ko, main, alts, avoid, abbr, src, line
        self.pats = [en_pattern(x) for x in [main] + alts if x]
        if abbr:
            self.pats.append(re.compile(r"(?<![A-Za-z])" + re.escape(abbr) + r"s?(?![A-Za-z])"))


def term_used(term: Term, text: str) -> bool:
    """True when the text uses the term's English (or another form of the same words)."""
    if any(p.search(text) for p in term.pats):
        return True
    # verb/noun forms of the same word count too (verification ~ verified ~ verify, analysis ~ analyzed),
    # but not different words that share a stem (simulator vs simulation, detector vs detection)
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
    """(line number, cells) for a Markdown table, TSV or CSV glossary (Excel: save as 'CSV UTF-8')."""
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".csv":
        for n, row in enumerate(csv.reader(io.StringIO(text)), start=1):
            yield n, [c.strip() for c in row]
        return
    for n, line in enumerate(text.splitlines(), start=1):
        yield n, split_cells(line)


def load_glossaries(paths: list[Path]) -> tuple[list[Term], list[tuple[bool, str]]]:
    """Terms from one or more glossaries. A Korean term listed twice with different English is a
    conflict: inside one file it is an error; across files the first file wins (an override)."""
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
    # keep the longer phrase when one contains another ('green time' inside 'green time prolongation')
    found = [g for g in found if not any(g != h and f" {g} " in f" {h} " for h in found)]
    # likely stand-ins keep the term's head at the end (validation gate) or its first word in front (queue size)
    def likely(g: str) -> bool:
        return g.split()[-1] == head or g.split()[0] == first

    if any(likely(g) for g in found):
        found = [g for g in found if likely(g)]
    found.sort(key=lambda g: (len(g.split()), g))
    return found[:2]


# ---------------------------------------------------------------- abbreviations

def long_form(before: str, abbr: str) -> str:
    """Words before '(ABBR)' whose initials spell the abbreviation."""
    letters = re.sub(r"[^A-Za-z]", "", abbr.rstrip("s") if abbr.endswith("s") and abbr[:-1].isupper() else abbr).lower()
    words = before.split()
    for k in range(1, min(len(words), 9) + 1):
        cand = words[-k:]
        initials = "".join(p[0] for w in cand for p in re.split(r"[-–]", w) if p and p[0].isalpha()).lower()
        if initials == letters or "".join(w[0] for w in cand if w[0].isalpha()).lower() == letters:
            return " ".join(cand)
    return " ".join(words[-max(1, len(letters)):])


def prepare(ko_seg: str, en_segs: list, en_only: bool):
    """Read both sides; return what the terminology checks share."""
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
