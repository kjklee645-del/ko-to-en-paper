#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""textutil - prose, sentences, sections and Korean term helpers shared by the checks."""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from segfile import EN_TOKEN_RE, HANGUL_RE

def strip(text: str) -> str:
    return EN_TOKEN_RE.sub("", text)


def prose(text: str, fmt: str) -> str:
    """Visible prose only: no ⟦n⟧/⟨tags⟩, math, citation keys, LaTeX commands or table cells."""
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
    """Return ids belonging to abstract / highlights / keywords (best effort)."""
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
    """Approximate Korean term counts: unigram stems and 'bare word + stem' bigrams."""
    all_toks = [t for sid in ids for t in tokens(texts[sid])]
    smap = stem_map(all_toks)
    uni, bi = Counter(), Counter()
    for sid in ids:
        prev, prev_bare = None, None
        words = []
        for w in texts[sid].split():
            if re.search(r"[A-Za-z0-9]", w) and HANGUL_RE.search(w):
                # 유형(T1–T5)과 -> 유형; words that start with Latin or digits (LLM을, 10분간) are skipped
                if HANGUL_RE.match(w.lstrip("([{<\"'“‘「『")):
                    words.extend(tokens(w)[:1])
                words.append("")  # do not join a bigram across the Latin part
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
