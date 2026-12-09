#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_terms.py - terminology consistency between a Korean manuscript and its English translation.

  python check_terms.py paper.ko.seg.md paper.en*.seg.md --glossary paper.glossary.md
         [--glossary my-terms.md] [--min-count 3] [-o 검사_용어.md] [--suggest 용어집_후보.md]

What it reports
  1  Glossary: every segment whose Korean contains a glossary term must use that term's English.
     One Korean cell may list variants ("검지기, 감지기"); Korean spacing is
     ignored (대기행렬길이 = 대기행렬 길이); short forms written after ';' in the English cell count.
     A miss shows what the translation used instead. Words in the 피할 표현 column are errors, and
     so is a Korean term listed twice in one glossary with different English. With several
     glossaries (manuscript first, then a personal term list) the first one wins; overrides are
     listed as info. Glossaries may be Markdown tables, TSV or CSV.
  2  Same Korean, different English: frequent Korean terms that are NOT in the glossary and the
     English the translation used for them. Two renderings of one term usually mean drift.
  3  One English term, several spellings: capitalization (Outlier Filter / outlier filter),
     closed or hyphenated forms (multiagent / multi-agent), and the full form written again after
     its abbreviation was defined.
  4  Suggestions: Korean-English pairs the translation used consistently, ready to paste into the
     glossary (--suggest writes them to a file).
Only translated segments are compared, so the check also works on a partial translation.

  python check_terms.py --en-only draft.seg.md [draft.en.seg.md] --glossary terms.md
An English draft without an aligned Korean source (segments.py extract of the English file, plus
any edits) gets check 3 and the 피할 표현 column only.
Exit status 1 when an avoid-word or a conflict inside one glossary is found.
"""
from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from segments import EN_TOKEN_RE, HANGUL_RE, read_en_files, read_segfile, utf8_console  # noqa: E402
from check_style import find_sections, prose, sentences  # noqa: E402
from seed_glossary import korean_terms  # noqa: E402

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

    def used_in(self, text: str) -> bool:
        if any(p.search(text) for p in self.pats):
            return True
        # verb/noun forms of the same word count too (verification ~ verified ~ verify, analysis ~ analyzed),
        # but not different words that share a stem (simulator vs simulation, detector vs detection)
        fams = [family(w) for w in re.findall(r"[A-Za-z]+", text)]
        for term in [self.main] + self.alts:
            ts = [family(w) for w in re.findall(r"[A-Za-z]+", term)]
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


# ---------------------------------------------------------------- main

def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ko_seg", help="Korean segment file (with --en-only: the segment file of the English document)")
    ap.add_argument("en_seg", nargs="*", help="English segment file(s)")
    ap.add_argument("--en-only", action="store_true",
                    help="check an English document by itself (no Korean source): spelling variants, abbreviations, 피할 표현")
    ap.add_argument("--glossary", action="append", default=[], help="glossary file; repeat for more (the first wins)")
    ap.add_argument("--min-count", type=int, default=3, help="segments a Korean term needs before it is checked automatically")
    ap.add_argument("-o", "--output", help="Markdown report")
    ap.add_argument("--suggest", help="write suggested glossary rows here")
    args = ap.parse_args(argv)
    if not args.en_seg and not args.en_only:
        ap.error("give the English segment file(s), or --en-only to check an English document by itself")

    meta, ko, order = read_segfile(Path(args.ko_seg))
    fmt = meta.get("format", "docx")
    en = read_en_files([Path(p) for p in args.en_seg]) if args.en_seg else {}

    def ko_plain(sid):
        t = EN_TOKEN_RE.sub(" ", ko[sid]["text"])
        if fmt == "tex":
            t = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in t.split("\n"))
        return t

    pool = [] if args.en_only else [sid for sid in order if sid in en and not en[sid]["delete"]
                                    and "keep" not in en[sid]["flags"] and HANGUL_RE.search(ko_plain(sid))]
    en_text = {sid: prose(en[sid]["text"], fmt) for sid in pool}
    ko_text = {sid: ko_plain(sid) for sid in pool}
    ko_flat = {sid: nospace(t) for sid, t in ko_text.items()}

    E, W, I = [], [], []

    # 1. glossary ------------------------------------------------------
    terms, conflicts = load_glossaries([Path(g) for g in args.glossary])
    for same_file, c in conflicts:
        if same_file:
            E.append(("glossary conflict", "-", c))
        else:
            I.append(("glossary override", "-", c))
    gl_rows = []
    for term in terms:
        hits = [sid for sid in pool if any(nospace(v) in ko_flat[sid] for v in term.ko)]
        misses = [sid for sid in hits if not term.used_in(en_text[sid])]
        gl_rows.append((term, len(hits), len(hits) - len(misses)))
        for sid in misses:
            alt = used_instead(term, en_text[sid])
            W.append(("glossary", sid, f"'{'/'.join(term.ko)}' should be '{term.main}'"
                      + (f"; found: {', '.join(repr(a) for a in alt)}" if alt else "")))

    # 2. same Korean, different English -------------------------------
    covered = [nospace(v) for t in terms for v in t.ko]
    surface: dict = {}
    def without_glossary_terms(sid: str) -> str:
        """English of glossary terms whose Korean is in this segment is already accounted for."""
        t = en_text[sid]
        for term in terms:
            if any(nospace(v) in ko_flat[sid] for v in term.ko):
                for pat in term.pats:
                    t = pat.sub(" | ", t)
        return t

    gram_sets = {sid: grams(en_words(clean_for_terms(without_glossary_terms(sid)), split_hyphens=True), surface=surface)
                 for sid in pool}
    gl_keys = sorted({nospace(v) for term in terms for v in term.ko}, key=len, reverse=True)
    ko_rest = {}
    for sid in pool:
        flat = ko_flat[sid]
        for v in gl_keys:
            flat = flat.replace(v, "|")
        ko_rest[sid] = flat
    df = Counter(g for s in gram_sets.values() for g in s)
    uni, bi = korean_terms(ko_text, pool)
    cands = [(t, 0.4) for t, c in bi.most_common() if c >= args.min_count]
    cands += [(t, 0.6) for t, c in uni.most_common() if c >= max(args.min_count, 4)]
    ko_vocab = [t for t, c in bi.items() if c >= 2] + [t for t, c in uni.items() if c >= 2]
    ko_sets = {u: {sid for sid in pool if nospace(u) in ko_rest[sid]} for u in ko_vocab}
    en_sets = defaultdict(set)
    for sid, gs in gram_sets.items():
        for g in gs:
            en_sets[g].add(sid)

    def dice(ko_ids: set, g: str) -> float:
        e = en_sets.get(g, set())
        return 2 * len(ko_ids & e) / (len(ko_ids) + len(e)) if ko_ids or e else 0.0

    best_cache: dict = {}

    def best_of(u: str) -> tuple:
        if u not in best_cache:
            ids = ko_sets[u]
            co_u = Counter(g for sid in ids for g in gram_sets[sid])
            best_cache[u] = max(((dice(ids, g), g) for g, c in co_u.items() if c >= 2), default=(0.0, None))
        return best_cache[u]

    def explained_elsewhere(t: str, g: str, ids: list) -> bool:
        """True when another Korean word in the same segments is what the English g translates."""
        tk = nospace(t)
        rivals = None
        for sid in ids:
            here = {u for u, s in ko_sets.items() if sid in s and nospace(u) not in tk and tk not in nospace(u)}
            rivals = here if rivals is None else rivals & here
        own = dice(set(sid for sid in pool if tk in ko_rest[sid]), g)
        for u in rivals or ():
            outside = (ko_sets[u] & en_sets.get(g, set())) - set(ids)
            if not outside:
                continue  # the rival only meets g in these same segments: no independent evidence
            d_u = dice(ko_sets[u], g)
            top_d, top_g = best_of(u)
            if d_u > own and (top_g == g or d_u >= 0.9 * top_d):
                return True
        return False

    auto_rows = []
    for t, need in cands[:80]:
        key = nospace(t)
        if any(key == c or c in key for c in covered):
            continue
        S = [sid for sid in pool if key in ko_rest[sid]]
        k = len(S)
        if k < args.min_count:
            continue
        co = Counter(g for sid in S for g in gram_sets[sid])
        kw = len(t.split())

        def pick(min_n: int):
            b, bs = None, None
            for g, c in co.items():
                if c < 2 or len(g.split()) < min_n:
                    continue
                n = len(g.split())
                score = (round(2 * c / (k + df[g]), 3), c, -abs(n - kw), n)
                if bs is not None and score <= bs:
                    continue
                if explained_elsewhere(t, g, [sid for sid in S if g in gram_sets[sid]]):
                    continue
                b, bs = g, score
            return b, bs

        best, best_score = pick(2) if " " in t else (None, None)
        if best is None or best_score[0] < need:
            best, best_score = pick(1)  # a two-word Korean term usually needs two English words; fall back if not
        if best is None or best_score[0] < need:
            continue
        have = [sid for sid in S if best in gram_sets[sid]]
        miss = [sid for sid in S if best not in gram_sets[sid]]
        alt, alt_n = None, 0
        if len(miss) >= 2:
            co2 = Counter(g for sid in miss for g in gram_sets[sid])
            bw = set(best.split())
            alt_score = None
            for g, c in co2.items():
                if c < 2 or set(g.split()) <= bw or (" " in t and len(best.split()) > 1 and len(g.split()) < 2):
                    continue
                n = len(g.split())
                share = 1 if set(g.split()) & bw else 0  # queue size vs queue length: same head, likely the same term
                d2 = 2 * c / (len(miss) + df[g])
                score = (round(d2, 1), share, c, -abs(n - kw), n)
                if d2 < 0.6 or (alt_score is not None and score <= alt_score):
                    continue
                if explained_elsewhere(t, g, [sid for sid in miss if g in gram_sets[sid]]):
                    continue
                alt, alt_score, alt_n = g, score, c
        txts = [en_text[s] for s in S]
        auto_rows.append((t, show(best, surface, txts), len(have), k, show(alt, surface, txts) if alt else None, alt_n, miss, best_score[0]))
        if alt and alt_n >= 2:
            W.append(("same Korean, different English", ",".join(miss[:6]),
                      f"'{t}': '{show(best, surface, txts)}' in {len(have)}/{k} segments, '{show(alt, surface, txts)}' in {alt_n} "
                      f"({', '.join(miss[:6])}). Pick one, or list both in the glossary if the senses differ"))
        elif miss and len(have) / k < 0.75:
            I.append(("rendering not found", ",".join(miss[:6]),
                      f"'{t}': '{show(best, surface, txts)}' in {len(have)}/{k} segments; check {', '.join(miss[:6])}"))

    # 3. one English term, several spellings ---------------------------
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

    # 피할 표현: translated segments, and English kept from the original (before the references)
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

    # 4. suggestions -----------------------------------------------------
    def trim_particle(t: str) -> str:
        return re.sub(r"(을|를|은|는|이|가|의|에|로|와|과)$", "", t) if len(t.split()[-1]) > 2 else t

    sugg_lines = ["| 한국어 | English | 근거·메모 | 피할 표현 | 빈도 |", "|---|---|---|---|---|"]
    bigram_keys = [nospace(r[0]) for r in auto_rows if " " in r[0]]
    seen_sugg = set()
    for t, best, have, k, alt, alt_n, miss, score in auto_rows:
        if miss or score < 0.5 or k < max(3, args.min_count):
            continue
        key = nospace(t)
        if " " not in t:
            if len(best.split("/")[0].split()) < 2 or any(key in c for c in covered) or any(key in b and key != b for b in bigram_keys):
                continue
        t2 = trim_particle(t)
        if t2 in seen_sugg:
            continue
        seen_sugg.add(t2)
        sugg_lines.append(f"| {t2} | {best.split('/')[0]} | 자동 추출: {k}개 세그먼트에서 같은 영어 (확인 후 추가) |  | {k} |")

    # report -------------------------------------------------------------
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
    if E or W or I:
        out.append("| level | type | id | finding |")
        out.append("|---|---|---|---|")
        for level, rows in (("E", E), ("W", W), ("I", I)):
            for typ, sid, msg in rows:
                out.append(f"| {level} | {typ} | {sid} | {msg.replace('|', '/')} |")
        out.append("")
    if used:
        out.append("## Glossary coverage")
        out.append("")
        out.append("| 한국어 | English | segments | consistent |")
        out.append("|---|---|---|---|")
        for term, n, okn in sorted(used, key=lambda r: (r[2] - r[1], -r[1])):
            out.append(f"| {'/'.join(term.ko)} | {term.main} | {n} | {okn} |")
        out.append("")
    if auto_rows:
        out.append("## Frequent terms not in the glossary (automatic)")
        out.append("")
        out.append("| 한국어 | main English | segments | other English |")
        out.append("|---|---|---|---|")
        for t, best, have, k, alt, alt_n, miss, score in auto_rows:
            out.append(f"| {t} | {best} | {have}/{k} | {(alt + f' ({alt_n})') if alt else ''} |")
        out.append("")
    if len(sugg_lines) > 2:
        out.append("## Suggested glossary rows")
        out.append("")
        out.extend(sugg_lines)
        out.append("")
    report = "\n".join(out) + "\n"
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"wrote {args.output}")
    if args.suggest and len(sugg_lines) > 2:
        Path(args.suggest).write_text("\n".join(sugg_lines) + "\n", encoding="utf-8")
        print(f"wrote {args.suggest}: {len(sugg_lines) - 2} suggested rows")
    print("\n".join(line for line in out[:6] if not line.startswith("|")))
    for level, rows in (("E", E), ("W", W)):
        for typ, sid, msg in rows[:25]:
            print(f"  {level} [{typ}] {sid}: {msg}")
    return 1 if E else 0


if __name__ == "__main__":
    sys.exit(main())
