#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seed_glossary.py - collect term candidates from a Korean segment file so the
glossary can be fixed before translation starts.

  python seed_glossary.py paper.ko.seg.md [-o paper.glossary.md] [--min-count 3]

Output (Markdown) has five parts:
  1. English parts already in the document (title/abstract/keywords) and their
     Korean counterparts - align these first; they are the author's own choices
  2. Korean terms written with English in parentheses, e.g. 대규모 언어모델(LLM)
  3. abbreviations and their English expansions found anywhere in the file
  4. frequent Korean terms and two-word terms (approximate; a person decides)
  5. organisation / law / standard names that need official English names
Fill the English column, delete rows that are not terms, keep the file next to
the manuscript and pass it to check_terms.py --glossary.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from segfile import EN_TOKEN_RE, read_segfile, utf8_console
from textutil import korean_terms

ORG_RE = re.compile(r"[가-힣]{2,}(?:부|청|처|원|연구원|공단|공사|재단|위원회|협회|학회|대학교|센터|진흥원|법|시행령|시행규칙|기준|지침|규정|표준)\b")
PAIR_RE = re.compile(r"((?:[가-힣A-Za-z0-9·\-]+\s){0,2}[가-힣][가-힣A-Za-z0-9·\-]*)\s*\(([A-Za-z][A-Za-z0-9 ,.;:/&'’\-–]{1,80})\)")
EN_DEF_RE = re.compile(r"([A-Za-z][A-Za-z\-–’' ]{2,80}?)\s*\(([A-Z][A-Za-z0-9\-]*[A-Z0-9]s?)\)")


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ko_seg")
    ap.add_argument("-o", "--output")
    ap.add_argument("--min-count", type=int, default=3)
    ap.add_argument("--top", type=int, default=80)
    args = ap.parse_args(argv)
    meta, segs, order = read_segfile(Path(args.ko_seg))
    texts = {sid: EN_TOKEN_RE.sub(" ", segs[sid]["text"]) for sid in order}
    out = [f"# Glossary draft: {meta.get('source', '')}", "",
           "Fill the English column and delete rows that are not terms. One Korean cell may list spelling variants "
           "('검지기, 감지기'); the English cell may add allowed short forms after ';'. "
           "Put wrong renderings to catch in 피할 표현.", ""]

    # 1. parallel English / Korean front matter
    out.append("## 1. Parts already in English (align with the Korean versions first)")
    en_ids = [sid for sid in order[:80] if segs[sid]["lang"] == "en" and len(texts[sid]) > 40]
    ko_front = []
    for k, sid in enumerate(order[:80]):
        t = texts[sid]
        if re.search(r"(초록|요약|국문)", t) and len(t) < 40:
            ko_front = [s for s in order[k + 1:k + 10] if segs[s]["lang"] in ("ko", "mixed")]
            break
    if en_ids:
        out.append(f"- English segments near the start: {', '.join(en_ids[:12])}")
        if ko_front:
            out.append(f"- Korean abstract-like segments: {', '.join(ko_front)}")
        out.append("- Read both side by side and copy the author's English choices into the table below.")
    else:
        out.append("- none found")
    out.append("")

    # 2. Korean (English) pairs
    out.append("## 2. Korean terms with English in parentheses (the English is binding)")
    out.append("")
    out.append("| 한국어 | English | 근거·메모 | 피할 표현 | 빈도 |")
    out.append("|---|---|---|---|---|")
    pairs = Counter()
    first = {}
    for sid in order:
        for m in PAIR_RE.finditer(texts[sid]):
            ko = m.group(1).strip()
            en = m.group(2).strip()
            if re.fullmatch(r"[A-Z]?\d{4}[a-z]?|.*\b(19|20)\d{2}[a-z]?\b.*|[A-Z][a-z]+ (등|외).*", en) or "등" in en:
                continue
            if re.fullmatch(r"[A-Za-zμ°%]{1,4}(?:[/·][A-Za-z²³0-9]{1,4})*[²³]?|\d.*", en):
                continue  # units such as km/h, m/s², dB, ms
            if re.fullmatch(r"[A-Z]{1,2}\d+(?:-[a-z])?(?:\s*[–\-,]\s*[A-Z]{0,2}\d+(?:-[a-z])?)*", en):
                continue  # labels such as C0, T1–T5, L0–L2, T3-b (keep as they are)
            words = ko.split()
            term = words[-1]
            if len(words) > 1 and not re.search(r"(는|은|을|를|이|가|의|에|서|고|며|여|로|과|와|도|한|된|인|된|할|하는|하여|있는|없는)$", words[-2]):
                term = words[-2] + " " + term
            key = (term, en)
            pairs[key] += 1
            first.setdefault(key, sid)
    for (ko, en), c in sorted(pairs.items(), key=lambda kv: first[kv[0]]):
        out.append(f"| {ko} | {en} | 원문 병기 ({first[(ko, en)]}); 앞 단어 범위 확인 |  | {c} |")
    if not pairs:
        out.append("| (none) | | | | |")
    out.append("")

    # 3. abbreviations
    out.append("## 3. Abbreviations")
    out.append("")
    out.append("| 약어 | English expansion found | 근거 | 빈도 |")
    out.append("|---|---|---|---|")
    exp = {}
    for sid in order:
        if segs[sid]["lang"] in ("en", "mixed"):
            for m in EN_DEF_RE.finditer(texts[sid]):
                exp.setdefault(m.group(2), (m.group(1).strip(), sid))
    abbr = Counter()
    for sid in order:
        for a in re.findall(r"\b[A-Z][A-Za-z0-9\-]*[A-Z0-9]\b", texts[sid]):
            if sum(1 for ch in a if ch.isupper()) >= 2:
                abbr[a] += 1
    for a, c in abbr.most_common(60):
        e, sid = exp.get(a, ("", ""))
        out.append(f"| {a} | {e} | {('영문 정의 ' + sid) if sid else '정의 찾기'} | {c} |")
    out.append("")

    # 4. frequent terms
    out.append("## 4. Frequent Korean terms (approximate - keep only real terms)")
    out.append("")
    out.append("| 한국어 | English | 근거·메모 | 피할 표현 | 빈도 |")
    out.append("|---|---|---|---|---|")
    uni, bi = korean_terms(texts, [sid for sid in order if segs[sid]["action"] == "translate"])
    rows = []
    for term, c in bi.most_common():
        if c < args.min_count:
            break
        rows.append((term, c, "두 단어 용어"))
    for term, c in uni.most_common():
        if c < args.min_count:
            break
        rows.append((term, c, ""))
    for term, c, note in rows[: args.top]:
        out.append(f"| {term} |  | {note} |  | {c} |")
    out.append("")

    # 5. organisations, laws, standards
    out.append("## 5. Organisations, laws, standards (use the official English name; check the date)")
    out.append("")
    out.append("| 한국어 | English | 근거·메모 | 피할 표현 | 빈도 |")
    out.append("|---|---|---|---|---|")
    orgs = Counter()
    for sid in order:
        for m in ORG_RE.finditer(texts[sid]):
            orgs[m.group(0)] += 1
    for o, c in orgs.most_common(40):
        out.append(f"| {o} |  | 공식 영문명 확인 |  | {c} |")
    if not orgs:
        out.append("| (none) | | | | |")
    out.append("")

    text = "\n".join(out) + "\n"
    dest = Path(args.output) if args.output else Path(Path(args.ko_seg).name.replace(".ko.seg.md", "") + ".glossary.md")
    dest.write_text(text, encoding="utf-8")
    print(f"wrote {dest}: {len(pairs)} parenthesised pairs, {len(abbr)} abbreviations, {len(rows)} frequent terms, {len(orgs)} organisation/law names")
    return 0


if __name__ == "__main__":
    sys.exit(main())
