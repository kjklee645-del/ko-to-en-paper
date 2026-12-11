#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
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
from collections import Counter, defaultdict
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


PARTICLES = sorted(
    """에서는 에서의 에서도 으로는 으로써 으로서 에게서 이라는 이라고 라는 라고 이며 이고 이나 에서 에게 으로 까지 부터
    보다 처럼 마다 조차 라도 에는 에도 와의 과의 로의 로서 로써 와는 과는 이란 란 의 은 는 이 가 을 를 에 와 과 도 만 로 나""".split(),
    key=len, reverse=True,
)

VERBISH = re.compile(r"(하다|한다|하였다|했다|하는|하여|하고|하며|하면|해야|되다|된다|되었다|됐다|되는|되어|되며|되고|된|될|"
                     r"이다|였다|있다|없다|있는|없는|있으며|없으며|같은|같이|위한|위해|대한|통해|따른|따라|인한|의한|보다|않은|않는|않았다|"
                     r"준다|주는|주었다|보인다|보였다|보여준다|나타났다|나타난다|나타내는|시사한다|가능하다|필요하다|확인되었다)$")

def tokens(text: str) -> list[str]:
    return re.findall(r"[가-힣]+(?:[·\-][가-힣]+)*", text)

def stem_map(all_tokens: list[str]) -> dict:
    options = {}
    support = defaultdict(set)
    for t in set(all_tokens):
        opts = [t] + [t[: -len(p)] for p in PARTICLES if t.endswith(p) and len(t) - len(p) >= 2]
        options[t] = opts
        for o in opts:
            support[o].add(t)
    best = {}
    for t, opts in options.items():
        best[t] = max(opts, key=lambda o: (len(support[o]), len(o)))
    return best

KO_STOP = set("""본 연구 연구 결과 경우 대상 이를 이러한 또한 그러나 따라서 다음 각각 기반 통해 위해 대한 관련 이후 최근 기존 다양한
가지 사이 정도 하나 여러 모든 특히 주로 동일 이상 이하 미만 초과 반면 함께 먼저 즉 및 등 수 있도록 필요한 실제 해당 각 이 그 저
위의 아래 경우에는 때문 때문에 가능 가능성 측면 부분 전체 일부 대부분 정도로 이상의 이하의
과정 방법 방식 사용 활용 이용 수준 내용 상황 문제 형태 기능 단계 목적 의미 범위 요소 특성 관계 차이 변화 영향 필요
제시 수행 적용 확인 고려 제공 기존의 다음과""".split())

def korean_terms(texts: dict, ids: list) -> tuple[Counter, Counter]:
    all_toks = [t for sid in ids for t in tokens(texts[sid])]
    smap = stem_map(all_toks)
    uni, bi = Counter(), Counter()
    for sid in ids:
        prev, prev_bare = None, None
        words = []
        for w in texts[sid].split():
            if re.search(r"[A-Za-z0-9]", w) and HANGUL_RE.search(w):
                if HANGUL_RE.match(w.lstrip("([{<\"'“‘「『")):
                    words.extend(tokens(w)[:1])
                words.append("")
            else:
                words.append(w)
        for w in words:
            hw = "".join(tokens(w))
            if not hw or not HANGUL_RE.search(w) or re.search(r"[A-Za-z0-9]", w):
                prev = None
                continue
            st = smap.get(hw, hw)
            if not VERBISH.search(hw) and len(st) >= 2:
                uni[st] += 1
                if prev is not None and prev == prev_bare:
                    bi[f"{prev} {st}"] += 1
            prev_bare = hw
            prev = hw if smap.get(hw, hw) == hw and not VERBISH.search(hw) else None
    for c in (uni, bi):
        for term in list(c):
            if term in KO_STOP or any(w in KO_STOP for w in term.split()):
                del c[term]
    return uni, bi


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
                continue
            if re.fullmatch(r"[A-Z]{1,2}\d+(?:-[a-z])?(?:\s*[–\-,]\s*[A-Z]{0,2}\d+(?:-[a-z])?)*", en):
                continue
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

