#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
term_drift.py - find Korean terms that are NOT in the glossary but were translated
two different ways (e.g. 대기행렬 길이 -> queue length / queue size), and suggest
glossary rows for terms the translation already renders consistently.

  python term_drift.py paper.ko.seg.md paper.en*.seg.md [--glossary paper.glossary.md]
         [--min-count 3] [-o 검사_용어자동.md] [--suggest 용어집_후보.md]

Statistics over segments (co-occurrence of Korean terms and English phrases), so it
needs a few segments per term; it points, a person decides. Glossary terms are
skipped here: check_terms.py checks them.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from segfile import utf8_console
from textutil import korean_terms
from glossary import clean_for_terms, en_words, grams, load_glossaries, nospace, prepare, show, findings_table


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ko_seg", help="Korean segment file")
    ap.add_argument("en_seg", nargs="+", help="English segment file(s)")
    ap.add_argument("--glossary", action="append", default=[], help="glossary file; repeat for more")
    ap.add_argument("--min-count", type=int, default=3, help="segments a Korean term needs before it is checked")
    ap.add_argument("-o", "--output", help="Markdown report")
    ap.add_argument("--suggest", help="write suggested glossary rows here")
    args = ap.parse_args(argv)
    meta, fmt, ko, order, en, pool, en_text, ko_text, ko_flat = prepare(args.ko_seg, args.en_seg, False)
    terms, _ = load_glossaries([Path(g) for g in args.glossary])
    E, W, I = [], [], []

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
            co_u = Counter(g for sid in sorted(ids) for g in sorted(gram_sets[sid]))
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
        co = Counter(g for sid in S for g in sorted(gram_sets[sid]))  # sorted: same result on every run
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
            co2 = Counter(g for sid in miss for g in sorted(gram_sets[sid]))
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

    out = [f"# Terminology drift: {meta.get('source', '?')}", "",
           f"- translated segments compared: {len(pool)}; glossary terms skipped: {len(terms)}",
           f"- warnings: {len(W)}, info: {len(I)}", ""]
    out += findings_table(E, W, I)
    if auto_rows:
        out += ["## Frequent terms not in the glossary", "", "| 한국어 | main English | segments | other English |", "|---|---|---|---|"]
        for t, best, have, k, alt, alt_n, miss, score in auto_rows:
            out.append(f"| {t} | {best} | {have}/{k} | {(alt + f' ({alt_n})') if alt else ''} |")
        out.append("")
    if len(sugg_lines) > 2:
        out += ["## Suggested glossary rows", ""] + sugg_lines + [""]
    report = "\n".join(out) + "\n"
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"wrote {args.output}")
    if args.suggest and len(sugg_lines) > 2:
        Path(args.suggest).write_text("\n".join(sugg_lines) + "\n", encoding="utf-8")
        print(f"wrote {args.suggest}: {len(sugg_lines) - 2} suggested rows")
    print("\n".join(out[:4]))
    for typ, sid, msg in W[:25]:
        print(f"  W [{typ}] {sid}: {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
