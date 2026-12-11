#!/usr/bin/env python3
# -*- coding: utf-8 -*-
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
import re
import sys
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

from segfile import EN_TOKEN_RE, HANGUL_RE, utf8_console
from textutil import find_sections, prose, sentences
from glossary import EN_STOP, en_pattern, load_glossaries, long_form, nospace, prepare, findings_table, term_used, used_instead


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
        misses = [sid for sid in hits if not term_used(term, en_text[sid])]
        gl_rows.append((term, len(hits), len(hits) - len(misses)))
        for sid in misses:
            alt = used_instead(term, en_text[sid])
            W.append(("glossary", sid, f"'{'/'.join(term.ko)}' should be '{term.main}'"
                      + (f"; found: {', '.join(repr(a) for a in alt)}" if alt else "")))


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
