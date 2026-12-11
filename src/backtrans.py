#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
backtrans.py - back-translation check. The English is translated back into Korean
WITHOUT looking at the Korean original; comparing the two Korean texts shows the
sentences whose meaning may have shifted in translation.

  python backtrans.py prepare paper.ko.seg.md paper.en*.seg.md [-o paper.bt.todo.md]
         [--ids d:0010,d:0011] [--min-chars 20]
  python backtrans.py compare paper.ko.seg.md paper.bt.seg.md [--en paper.en*.seg.md]
         [--glossary paper.glossary.md] [-o 검사_역번역.md] [--docx 역번역_대조.docx]

1. prepare writes a worksheet with the English of each translated segment (objects
   shown as [obj], formatting tags removed). Short segments (headings, labels) are skipped.
2. Back-translate the worksheet into Korean from the English alone (a fresh context
   that has not seen the Korean original). Save it as "@@ <id>" + Korean per segment.
3. compare ranks the segments by signals: numbers, negation, increase/decrease,
   comparison and range words (이상/초과/보다 ...), hedging (수 있다, 것으로 보인다),
   cause words, glossary terms that did not come back, length and overall similarity.
   A signal is a place to look, not an error: paraphrase also changes words.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from segfile import EN_TOKEN_RE, HANGUL_RE, read_en_files, read_segfile, utf8_console
from numutil import ko_numbers
from glossary import glossary_rows
from docxwrite import para, run, save_docx, table

NUM_WORDS = {"한": "1", "두": "2", "세": "3", "네": "4", "다섯": "5", "여섯": "6", "일곱": "7", "여덟": "8", "아홉": "9", "열": "10"}
NUM_WORD_RE = re.compile(r"(?<![가-힣])(한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*(?=개|가지|명|번|차례|곳|대|종|건|편|회|단계|시나리오|조건|그룹|집단|유형|범주|부분|가구|팀|쌍)")
NEG_RE = re.compile(r"않|없[다는었어지이고으음]|없$|못\s?하|못했|못한|못할|아니[다며고라]|불가능")
UP = "증가 상승 향상 개선 확대 늘어 늘었 늘린 높아 높았 높은 높게 많아 많았 많은 많게 길어 길었 커졌 커지 컸 크게 빨라 빨랐".split()
DOWN = "감소 하락 저하 악화 축소 줄어 줄었 줄인 낮아 낮았 낮은 낮게 적어 적었 적은 적게 짧아 짧았 짧은 짧게 작아 작았 작은 작게 느려 느렸".split()
HEDGE_RE = re.compile(r"수\s?있|것으로\s?보|가능성|추정된|추정되|시사|경향이|듯|보인다|보였다|여겨|짐작|예상된|예상되")
CMP_WORDS = "이상 이하 초과 미만 이내 최대 최소 보다 가장".split()
CAUSE_RE = re.compile(r"때문|인해|인한|따라서|결과적으로|원인")
WEIGHT = {"숫자": 3, "부정": 2, "증감": 2, "비교·범위": 2, "추정": 1, "용어": 1, "길이": 1, "인과": 0.5, "유사도": 0.5}


def readable(text: str) -> str:
    t = re.sub(r"⟦\d+⟧", "[obj]", text)
    return re.sub(r"⟨/?(b|i|u|sup|sub|s\d+)⟩", "", t).strip()


def hangul(text: str) -> str:
    return "".join(re.findall(r"[가-힣]", text))


def numbers(text: str) -> Counter:
    c = Counter(ko_numbers(text))
    c.update(NUM_WORDS[m.group(1)] for m in NUM_WORD_RE.finditer(text))
    return c


def count_words(text: str, words: list) -> int:
    return sum(text.count(w) for w in words)


def dice(a: str, b: str) -> float:
    x = Counter(a[i:i + 2] for i in range(len(a) - 1))
    y = Counter(b[i:i + 2] for i in range(len(b) - 1))
    tot = sum(x.values()) + sum(y.values())
    return 2 * sum((x & y).values()) / tot if tot else 1.0


def signals(ko: str, bt: str, gloss: list) -> list:
    out = []
    n1, n2 = numbers(ko), numbers(bt)
    if n1 != n2:
        miss, extra = list((n1 - n2).elements()), list((n2 - n1).elements())
        out.append(("숫자", f"원문에만 {', '.join(miss)}" * bool(miss) + (" / " if miss and extra else "")
                    + f"역번역에만 {', '.join(extra)}" * bool(extra)))
    g1, g2 = len(NEG_RE.findall(ko)), len(NEG_RE.findall(bt))
    if g1 != g2:
        out.append(("부정", f"부정 표현 원문 {g1}개, 역번역 {g2}개"))
    u1, d1, u2, d2 = count_words(ko, UP), count_words(ko, DOWN), count_words(bt, UP), count_words(bt, DOWN)
    if (u1 and not u2 and d2) or (d1 and not d2 and u2):
        out.append(("증감", f"원문 증가 {u1}·감소 {d1}, 역번역 증가 {u2}·감소 {d2}"))
    diff = [w for w in CMP_WORDS if ko.count(w) != bt.count(w)]
    if diff:
        out.append(("비교·범위", ", ".join(f"{w} {ko.count(w)}→{bt.count(w)}" for w in diff)))
    h1, h2 = bool(HEDGE_RE.search(ko)), bool(HEDGE_RE.search(bt))
    if h1 != h2:
        out.append(("추정", "원문은 추정 표현, 역번역은 단정" if h1 else "원문은 단정, 역번역은 추정 표현"))
    if bool(CAUSE_RE.search(ko)) != bool(CAUSE_RE.search(bt)):
        out.append(("인과", "인과 표현이 한쪽에만 있음"))
    k_flat, b_flat = ko.replace(" ", ""), bt.replace(" ", "")
    lost = [kv[0] for kv, back in gloss if any(v in k_flat for v in kv) and not any(v in b_flat for v in back)]
    if lost:
        out.append(("용어", "되돌아오지 않은 용어: " + ", ".join(lost[:5])))
    hk, hb = hangul(ko), hangul(bt)
    if len(hk) >= 20:
        r = len(hb) / len(hk)
        if r < 0.6 or r > 1.6:
            out.append(("길이", f"역번역이 원문의 {r:.0%} (빠지거나 더해진 내용?)"))
        if dice(hk, hb) < 0.2:
            out.append(("유사도", "전체 표현이 많이 다름"))
    return out


def load_gloss(paths: list) -> list:
    out = []
    for p in paths:
        for _, cells in glossary_rows(Path(p)):
            if not cells or len(cells) < 2 or not HANGUL_RE.search(cells[0]) or set(cells[0]) <= set("-: "):
                continue
            vs = [v.strip().replace(" ", "") for v in re.split(r"[,;，]", cells[0]) if v.strip()]
            abbr = re.findall(r"\(([A-Z][A-Za-z0-9\-]*[A-Z0-9])s?\)", cells[1])
            if vs:
                out.append((vs, vs + abbr))  # a back-translation may keep the abbreviation (LLM)
    return out


def cmd_prepare(args) -> int:
    meta, ko, order = read_segfile(Path(args.ko_seg))
    en = read_en_files([Path(p) for p in args.en_seg])
    only = set(args.ids.split(",")) if args.ids else None
    segs = []
    for sid in order:
        e = en.get(sid)
        if e is None or e["delete"] or "keep" in e["flags"] or ko[sid]["action"] != "translate":
            continue
        if (only and sid not in only) or (not only and len(hangul(ko[sid]["text"])) < args.min_chars):
            continue
        segs.append((sid, readable(e["text"])))
    out = Path(args.output or Path(args.ko_seg).name.replace(".ko.seg.md", ".bt.todo.md"))
    head = (f"<!-- ko-to-en-paper back-translation worksheet | source={meta.get('source', '')} -->\n"
            "<!-- Translate each segment into Korean from the English alone, without the Korean original. "
            "Save the result as \"@@ <id>\" + Korean in a .bt.seg.md file. -->\n\n")
    out.write_text(head + "".join(f"@@ {sid}\n{txt}\n\n" for sid, txt in segs), encoding="utf-8", newline="\n")
    print(f"wrote {out}: {len(segs)} segments to back-translate from English only "
          f"(save the Korean as \"@@ <id>\" + text in a .bt.seg.md file)")
    return 0


def cmd_compare(args) -> int:
    meta, ko, order = read_segfile(Path(args.ko_seg))
    bt = read_segfile(Path(args.bt_seg))[1]
    en = read_en_files([Path(p) for p in args.en]) if args.en else {}
    gloss = load_gloss(args.glossary)
    rows = []
    for sid in order:
        if sid not in bt or sid not in ko:
            continue
        k = EN_TOKEN_RE.sub(" ", ko[sid]["text"]).strip()
        b = bt[sid]["text"].strip()
        sig = signals(k, b, gloss)
        rows.append((sid, k, readable(en[sid]["text"]) if sid in en else "", b, sig, sum(WEIGHT[s[0]] for s in sig)))
    missing = [s for s in bt if s not in ko]
    flagged = sorted((r for r in rows if r[5] > 0), key=lambda r: -r[5])
    kinds = Counter(s[0] for r in rows for s in r[4])
    out = [f"# 역번역 대조: {meta.get('source', '?')}", "",
           f"- 비교한 세그먼트: {len(rows)}, 확인할 곳: {len(flagged)}",
           "- 신호: " + (", ".join(f"{k} {v}" for k, v in kinds.most_common()) or "없음"), ""]
    if missing:
        out += [f"- 원문에 없는 id: {', '.join(missing[:10])}", ""]
    if flagged:
        out += ["| id | 점수 | 확인할 점 | 원문 | 역번역 |", "|---|---|---|---|---|"]
        for sid, k, e, b, sig, score in flagged:
            c = lambda s: s.replace("|", "/").replace("\n", " ")[:160]
            out.append(f"| {sid} | {score:g} | {c('; '.join(f'{a}: {m}' for a, m in sig))} | {c(k)} | {c(b)} |")
        out.append("")
    report = "\n".join(out) + "\n"
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"wrote {args.output}")
    if args.docx:
        body = para(run(f"역번역 대조: {meta.get('source', '')}", bold=True, size=28))
        body += para(run("음영 표시 행은 원문과 역번역이 달라진 신호가 있는 곳입니다. 신호는 확인할 곳일 뿐 오류는 아닙니다.", size=18))
        cells = [(sid, k, e, b, "\n".join(f"{a}: {m}" for a, m in sig)) for sid, k, e, b, sig, _ in rows]
        shades = ["FCE4D6" if r[5] >= 3 else "FFF2CC" if r[5] > 0 else None for r in rows]
        body += table((900, 3900, 3900, 3900, 2600), ("id", "원문", "영문", "역번역", "확인할 점"), cells, shades)
        save_docx(Path(args.docx), body, landscape=True)
        print(f"wrote {args.docx}")
    print("\n".join(out[:4]))
    for sid, k, e, b, sig, score in flagged[:15]:
        print(f"  {sid} ({score:g}): " + "; ".join(f"{a}: {m}" for a, m in sig))
    return 0


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("prepare")
    a.add_argument("ko_seg")
    a.add_argument("en_seg", nargs="+")
    a.add_argument("-o", "--output")
    a.add_argument("--ids", help="comma-separated ids to include (default: every translated segment)")
    a.add_argument("--min-chars", type=int, default=20, help="skip segments with fewer Korean characters")
    a.set_defaults(func=cmd_prepare)
    a = sub.add_parser("compare")
    a.add_argument("ko_seg")
    a.add_argument("bt_seg")
    a.add_argument("--en", nargs="+", help="English segment files, to show the English in the table")
    a.add_argument("--glossary", action="append", default=[])
    a.add_argument("-o", "--output")
    a.add_argument("--docx", help="Word review table")
    a.set_defaults(func=cmd_compare)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
