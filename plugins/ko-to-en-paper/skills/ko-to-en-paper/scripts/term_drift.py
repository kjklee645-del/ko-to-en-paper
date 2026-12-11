#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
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
import csv
import glob
import io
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
    if w.endswith(("ysis", "yses")):
        return w[:-3][:6]
    for suf in SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w[:6]

def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)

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

class Term:
    def __init__(self, ko, main, alts, avoid, abbr, src, line):
        self.ko, self.main, self.alts, self.avoid, self.abbr, self.src, self.line = ko, main, alts, avoid, abbr, src, line
        self.pats = [en_pattern(x) for x in [main] + alts if x]
        if abbr:
            self.pats.append(re.compile(r"(?<![A-Za-z])" + re.escape(abbr) + r"s?(?![A-Za-z])"))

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

    covered = [nospace(v) for t in terms for v in t.ko]
    surface: dict = {}
    def without_glossary_terms(sid: str) -> str:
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
        tk = nospace(t)
        rivals = None
        for sid in ids:
            here = {u for u, s in ko_sets.items() if sid in s and nospace(u) not in tk and tk not in nospace(u)}
            rivals = here if rivals is None else rivals & here
        own = dice(set(sid for sid in pool if tk in ko_rest[sid]), g)
        for u in rivals or ():
            outside = (ko_sets[u] & en_sets.get(g, set())) - set(ids)
            if not outside:
                continue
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
        co = Counter(g for sid in S for g in sorted(gram_sets[sid]))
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
            best, best_score = pick(1)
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
                share = 1 if set(g.split()) & bw else 0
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

