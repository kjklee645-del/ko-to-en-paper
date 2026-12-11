#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""
check_preservation.py - compare Korean source segments with their English
translation and flag anything that was lost or changed in meaning.

  python check_preservation.py paper.ko.seg.md paper.en.seg.md [more.en.seg.md ...] [-o report.md]

Checks per segment
  E  untranslated segment, Korean left in the English, ⟦n⟧ objects lost or repeated,
     unbalanced ⟨tags⟩, citation keys / cross-reference labels / math changed,
     table structure changed
  W  numbers missing (Korean 만·억 units are converted first), symbols (± ≤ ≥ × ...) lost,
     inequality words (이상/이하/초과/미만/이내) not rendered or rendered with the wrong
     strictness, %p not rendered as percentage points, author-year citations not
     converted (등 -> et al., A·B -> A and B), figure/table/equation numbers lost,
     placeholders such as [TBD] changed
  I  numbers that appear only in the English
Exit status 1 when there is at least one E.
"""
from __future__ import annotations

import argparse
import glob
import re
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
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


KO_UNIT = {"조": 10 ** 12, "억": 10 ** 8, "천만": 10 ** 7, "백만": 10 ** 6, "만": 10 ** 4, "천": 10 ** 3}

KO_NUM_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*(천만|백만|조|억|만(?!큼|족|약|일)|천(?!분)))?")

EN_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "thousand": 1000, "once": 1, "twice": 2, "single": 1, "double": 2, "triple": 3,
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
    "eighth": 8, "ninth": 9, "tenth": 10, "half": 0.5, "quarter": 0.25, "dozen": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "both": 2, "pair": 2,
}

EN_SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}

EN_NUM_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*(thousand|million|billion|trillion)\b)?")

EN_WORD_RE = re.compile(r"\b(" + "|".join(EN_WORDS) + r")\b", re.I)

def norm(v) -> str:
    try:
        d = Decimal(str(v)).normalize()
    except InvalidOperation:
        return str(v)
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s

def plain(text: str) -> str:
    text = EN_TOKEN_RE.sub(" ", text)
    text = re.sub(r"\\(?:label|ref|eqref|cite[a-zA-Z]*|includegraphics|url|href|bibliography\w*)\*?(\[[^\]]*\])*\{[^}]*\}", " ", text)
    text = re.sub(r"\[@[^\]]*\]|@[A-Za-z][\w:.\-]*", " ", text)
    text = re.sub(r"https?://\S+|10\.\d{4,9}/\S+", " ", text)
    return text

def ko_numbers(text: str) -> list[str]:
    t = plain(text)
    out = []
    matches = list(KO_NUM_RE.finditer(t))
    i = 0
    while i < len(matches):
        m = matches[i]
        val = Decimal(m.group(1).replace(",", ""))
        unit = m.group(2)
        if unit:
            val *= KO_UNIT[unit]
            last_unit = KO_UNIT[unit]
            j = i + 1
            while j < len(matches):
                n = matches[j]
                gap = t[matches[j - 1].end():n.start()]
                if gap.strip():
                    break
                nu = n.group(2)
                nv = Decimal(n.group(1).replace(",", ""))
                if nu and KO_UNIT[nu] < last_unit:
                    val += nv * KO_UNIT[nu]
                    last_unit = KO_UNIT[nu]
                elif not nu and nv < last_unit:
                    val += nv
                    last_unit = 1
                else:
                    break
                j += 1
            out.append(norm(val))
            i = j
            continue
        out.append(norm(val))
        i += 1
    return out

def en_numbers(text: str) -> tuple[list[str], list[str]]:
    t = plain(text)
    hard = []
    for m in EN_NUM_RE.finditer(t):
        v = Decimal(m.group(1).replace(",", ""))
        if m.group(2):
            v *= Decimal(str(EN_SCALE[m.group(2).lower()]))
        hard.append(norm(v))
    soft = [norm(EN_WORDS[m.group(1).lower()]) for m in EN_WORD_RE.finditer(t)]
    return hard, soft


SYMBOLS = "±∓≤≥≦≧×÷°′″‰√∑∏∫∞≈≃≅≠≡∝∈∉⊂→←↔⇒⇔∀∃∂∇μΩαβγδεζηθικλνξπρστυφχψωΓΔΘΛΞΠΣΦΨ"

INEQ = {
    "이상": (["or more", "or higher", "or greater", "or larger", "or longer", "or above", "and above",
             "and over", "at least", "≥", "no less than", "no fewer than", "minimum of", "not less than"],
            ["more than", "greater than", "higher than", "exceed", "above", "over "]),
    "이하": (["or less", "or lower", "or fewer", "or below", "or shorter", "and below", "at most", "≤",
             "no more than", "no greater than", "up to", "maximum of", "not more than", "not exceeding"],
            ["less than", "lower than", "fewer than", "below", "under "]),
    "초과": (["more than", "greater than", "higher than", "exceed", "above", ">", "over "],
            ["or more", "at least", "≥", "or higher", "or greater"]),
    "미만": (["less than", "fewer than", "lower than", "below", "under", "<", "shorter than", "smaller than"],
            ["or less", "at most", "≤", "or lower", "or fewer", "up to"]),
    "이내": (["within", "up to", "at most", "≤", "no more than", "or less", "not exceeding"], []),
}

INEQ_RE = re.compile(r"(\d[\d,.]*\s*(?:%p|%|[A-Za-z/()°]+|[가-힣]{0,3})?\s*)(이상|이하|초과|미만|이내)")

KO_CITE_RE = re.compile(
    r"([A-Z][A-Za-z'’\-]+(?:\s[A-Z][A-Za-z'’\-]+)?)"
    r"(?:\s*(?:·|‧|∙|・|와|과|및|&)\s*([A-Z][A-Za-z'’\-]+))?"
    r"(\s*(?:등|외))?\s*[,，]\s*((?:19|20)\d{2}[a-z]?)"
)

KO_NAME_CITE_RE = re.compile(r"([가-힣]{2,4})\s*(?:외|등)(?:\s*\d인)?\s*[,，(]?\s*((?:19|20)\d{2}[a-z]?)")

XREF = [
    (re.compile(r"그림\s*(\d+[a-z]?)"), r"(?:Fig\.|Figs\.|Figure|Figures)\s*(?:[\dA-Za-z(),–\-\s]|and)*?\b{n}\b", "그림"),
    (re.compile(r"표\s*(\d+)"), r"(?:Table|Tables)\s*(?:[\dA-Za-z(),–\-\s]|and)*?\b{n}\b", "표"),
    (re.compile(r"(?:수식|식)\s*\(?(\d+)\)?"), r"(?:Eq\.|Eqs\.|Equation|Equations)\s*(?:[\d(),–\-\s]|and)*?\(?{n}\)?", "식"),
    (re.compile(r"부록\s*([A-Z0-9]+)"), r"Appendix\s*{n}\b", "부록"),
    (re.compile(r"(\d+(?:\.\d+)*)\s*(?:장|절)"), r"(?:Section|Sections|Chapter|Sec\.)\s*{n}\b", "절"),
]

MARKER_RES = [
    re.compile(r"\[TBD[^\]]*\]"), re.compile(r"\[RESULT PENDING[^\]]*\]"), re.compile(r"\[TBV\]"),
    re.compile(r"\\todo\{"), re.compile(r"\\note\{"), re.compile(r"\bTODO\b"),
]

URL_RE = re.compile(r"https?://[^\s)\]}>\"']+|10\.\d{4,9}/[^\s)\]}>\"']+|[\w.+-]+@[\w-]+\.[\w.]+")

PANDOC_KEY_RE = re.compile(r"@([A-Za-z0-9_][\w:.#$%&\-+?<>~/]*)")

TEX_CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\]){0,2}\{([^}]*)\}")

TEX_KEYS_RE = re.compile(r"\\(label|ref|eqref|autoref|cref|Cref|pageref)\{([^}]*)\}")

NUM_CITE_RE = re.compile(r"\[(\d+(?:\s*[,–\-]\s*\d+)*)\]")

def strip_comments(text: str, fmt: str) -> str:
    if fmt == "tex":
        return "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in text.split("\n"))
    if fmt == "md":
        return re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return text

def math_spans(text: str) -> list[str]:
    spans = []
    t = text
    for pat in (r"\$\$(.+?)\$\$", r"\\\[(.+?)\\\]",
                r"\\begin\{(equation|align|gather|multline|eqnarray|displaymath)\*?\}(.+?)\\end\{\1\*?\}"):
        for m in re.finditer(pat, t, flags=re.S):
            spans.append(m.group(m.lastindex))
        t = re.sub(pat, " ", t, flags=re.S)
    for m in re.finditer(r"(?<![\\$])\$(?!\$)(.+?)(?<!\\)\$", t, flags=re.S):
        spans.append(m.group(1))
    out = []
    for s in spans:
        s = re.sub(r"\\(?:text|textrm|mbox|textnormal)\{[^{}]*\}", r"\\text{}", s)
        out.append(re.sub(r"\s+", "", s))
    return out

def tag_counts(text: str) -> tuple[Counter, list[str]]:
    c = Counter()
    stack, problems = [], []
    for m in re.finditer(r"⟨(/?)(b|i|u|sup|sub|s\d+)⟩", text):
        name = m.group(2)
        if m.group(1):
            if name in stack:
                del stack[len(stack) - 1 - stack[::-1].index(name)]
            else:
                problems.append(f"⟨/{name}⟩ without opening tag")
        else:
            stack.append(name)
            c[name] += 1
    if stack:
        problems.append(f"unclosed {stack}")
    return c, problems

def check_segment(sid: str, ko: str, en: str, fmt: str) -> list[tuple[str, str]]:
    f: list[tuple[str, str]] = []
    ko_v = strip_comments(ko, fmt)
    en_v = strip_comments(en, fmt)

    left = HANGUL_RE.findall(EN_TOKEN_RE.sub("", en_v))
    if left:
        frag = "".join(re.findall(r"[^\s]*[\uac00-\ud7a3]+[^\s]*", en_v)[:3])
        f.append(("E", f"Korean left in the English: {frag[:60]}"))

    ph_ko = Counter(re.findall(r"⟦(\d+)⟧", ko))
    ph_en = Counter(re.findall(r"⟦(\d+)⟧", en))
    if ph_ko != ph_en:
        lost = sorted(set(ph_ko) - set(ph_en), key=int)
        extra = sorted((set(ph_en) - set(ph_ko)) | {k for k, v in ph_en.items() if v > 1}, key=int)
        f.append(("E", f"objects ⟦n⟧ lost {lost} / unknown or repeated {extra}"))

    tc_ko, _ = tag_counts(ko)
    tc_en, probs = tag_counts(en)
    for p in probs:
        f.append(("E", f"formatting tags: {p}"))
    if tc_ko != tc_en:
        f.append(("W", f"formatting tags differ: source {dict(tc_ko)} / English {dict(tc_en)}"))

    kn = Counter(ko_numbers(ko_v))
    hard, soft = en_numbers(en_v)
    hn, sn = Counter(hard), Counter(soft)
    missing = []
    for v, c in kn.items():
        have = hn.get(v, 0) + sn.get(v, 0)
        if have < c:
            missing.extend([v] * (c - have))
    if missing:
        f.append(("W", f"numbers missing in the English: {', '.join(missing[:12])}"))
    extra = [v for v, c in hn.items() if c > kn.get(v, 0) and v not in ("0",)]
    if extra:
        f.append(("I", f"numbers only in the English: {', '.join(extra[:12])}"))

    for ch in SYMBOLS:
        a, b = ko_v.count(ch), en_v.count(ch)
        if a > b:
            f.append(("W", f"symbol '{ch}' appears {a}x in the source but {b}x in the English"))

    en_low = " " + en_v.lower() + " "
    for m in INEQ_RE.finditer(ko_v):
        word = m.group(2)
        ok_list, wrong_list = INEQ[word]
        num = re.match(r"\d[\d,.]*", m.group(1)).group(0).rstrip(".,")
        if not any(x in en_low for x in ok_list):
            f.append(("W", f"'{m.group(0).strip()}' ({word}): no matching English expression found "
                           f"(e.g. {ok_list[0]!r}{' / ' + ok_list[1] if len(ok_list) > 1 else ''})"))
        else:
            window = en_low
            idx = en_low.find(num.replace(",", "")) if num else -1
            if idx < 0 and num:
                idx = en_low.find(num)
            if idx >= 0:
                window = en_low[max(0, idx - 40): idx + 40]
            bad = [x for x in wrong_list if x in window and not any(o in window for o in ok_list)]
            if bad:
                f.append(("W", f"'{m.group(0).strip()}' ({word}) may have the wrong strictness: found {bad[0]!r}"))

    n_pp = len(re.findall(r"%\s*p(?![a-z])", ko_v))
    if n_pp:
        n_en = len(re.findall(r"percentage[- ]points?|\bpp\b|\bp\.p\.", en_v, flags=re.I))
        if n_en < n_pp:
            f.append(("W", f"%p appears {n_pp}x but 'percentage point(s)' {n_en}x"))
        if re.search(r"\d\s*%p\b", en_v):
            f.append(("E", "'%p' left in the English (write 'percentage points')"))

    for m in KO_CITE_RE.finditer(ko_v):
        a1, a2, etal, year = m.group(1), m.group(2), m.group(3), m.group(4)
        a1_last = a1.split()[-1]
        if etal:
            pat = re.escape(a1_last) + r"\s+et\s+al\.?\s*,?\s*\(?\s*" + re.escape(year)
            want = f"{a1_last} et al., {year}"
        elif a2:
            pat = re.escape(a1_last) + r"\s*(?:and|&)\s*" + re.escape(a2) + r"\s*,?\s*\(?\s*" + re.escape(year)
            want = f"{a1_last} and {a2}, {year}"
        else:
            pat = re.escape(a1_last) + r"\s*,?\s*\(?\s*" + re.escape(year)
            want = f"{a1_last}, {year}"
        if not re.search(pat, en_v):
            f.append(("W", f"citation '{m.group(0).strip()}' -> expected '{want}' (or the journal's style)"))
    for m in KO_NAME_CITE_RE.finditer(ko_v):
        f.append(("W", f"Korean-name citation '{m.group(0).strip()}': use the romanised name from the reference list"))

    for name, rx in (("Pandoc citation keys", PANDOC_KEY_RE), ("\\cite keys", TEX_CITE_RE)):
        if rx is TEX_CITE_RE:
            a = Counter(k.strip() for g in rx.findall(ko_v) for k in g.split(","))
            b = Counter(k.strip() for g in rx.findall(en_v) for k in g.split(","))
        else:
            a = Counter(rx.findall(" ".join(re.findall(r"\[[^\]]*@[^\]]*\]", ko_v))))
            b = Counter(rx.findall(" ".join(re.findall(r"\[[^\]]*@[^\]]*\]", en_v))))
        if a != b:
            f.append(("E", f"{name} differ: lost {sorted((a - b).elements())[:6]} / added {sorted((b - a).elements())[:6]}"))
    a, b = Counter(NUM_CITE_RE.findall(ko_v)), Counter(NUM_CITE_RE.findall(en_v))
    if a != b and (a or b):
        f.append(("W", f"numeric citations differ: lost {sorted((a - b).elements())[:6]} / added {sorted((b - a).elements())[:6]}"))
    a, b = Counter(TEX_KEYS_RE.findall(ko_v)), Counter(TEX_KEYS_RE.findall(en_v))
    if a != b:
        f.append(("E", f"\\label/\\ref keys differ: lost {sorted((a - b).elements())[:6]} / added {sorted((b - a).elements())[:6]}"))

    for rx_ko, en_tpl, label in XREF:
        for m in rx_ko.finditer(ko_v):
            n = m.group(1)
            if not re.search(en_tpl.format(n=re.escape(n)), en_v):
                f.append(("W", f"cross-reference '{m.group(0)}' not found as {label} -> English label + {n}"))

    if fmt in ("md", "tex"):
        a, b = Counter(math_spans(ko_v)), Counter(math_spans(en_v))
        if a != b:
            lost = list((a - b).elements())[:3]
            f.append(("E", f"math changed or lost: {[x[:40] for x in lost]}"))
        if fmt == "tex":
            envs_a = re.findall(r"\\(begin|end)\{([^}]*)\}", ko_v)
            envs_b = re.findall(r"\\(begin|end)\{([^}]*)\}", en_v)
            if envs_a != envs_b:
                f.append(("E", "LaTeX environments changed (\\begin/\\end sequence differs)"))
            for tok in ("&", "\\\\", "\\caption", "\\includegraphics", "\\item"):
                if ko_v.count(tok) != en_v.count(tok):
                    f.append(("W", f"count of {tok!r} changed: {ko_v.count(tok)} -> {en_v.count(tok)}"))
        if fmt == "md":
            rows_a = [ln.count("|") for ln in ko.split("\n") if ln.lstrip().startswith("|")]
            rows_b = [ln.count("|") for ln in en.split("\n") if ln.lstrip().startswith("|")]
            if rows_a != rows_b:
                f.append(("E", f"Markdown table structure changed: rows/pipes {rows_a} -> {rows_b}"))

    for rx in MARKER_RES:
        a, b = len(rx.findall(ko)), len(rx.findall(en))
        if a != b:
            f.append(("W", f"marker {rx.pattern!r}: {a} in the source, {b} in the English"))
    a, b = Counter(URL_RE.findall(ko_v)), Counter(URL_RE.findall(en_v))
    if a - b:
        f.append(("E", f"links/DOIs/e-mails changed: {list((a - b).elements())[:3]}"))
    return f

def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ko_seg")
    ap.add_argument("en_seg", nargs="+")
    ap.add_argument("-o", "--output", help="write a Markdown report here")
    ap.add_argument("--only-translated", action="store_true", help="do not report segments that are still untranslated")
    args = ap.parse_args(argv)

    meta, ko, order = read_segfile(Path(args.ko_seg))
    fmt = meta.get("format", "docx")
    en = read_en_files([Path(p) for p in args.en_seg])
    results: list[tuple[str, str, str]] = []
    untranslated = []
    for sid in order:
        s = ko[sid]
        e = en.get(sid)
        if e is None:
            if s["action"] == "translate":
                untranslated.append(sid)
            continue
        if e["delete"] or "keep" in e["flags"]:
            continue
        for level, msg in check_segment(sid, s["text"], e["text"], fmt):
            results.append((level, sid, msg))
    unknown = [k for k in en if k not in ko]

    counts = Counter(l for l, _, _ in results)
    if untranslated and not args.only_translated:
        counts["E"] += len(untranslated)
    lines = [f"# Preservation check: {meta.get('source', '?')}", ""]
    lines.append(f"- segments to translate: {sum(1 for i in order if ko[i]['action'] == 'translate')}")
    lines.append(f"- English segments read: {len(en)} (deleted: {sum(1 for v in en.values() if v['delete'])})")
    lines.append(f"- errors: {counts.get('E', 0)}, warnings: {counts.get('W', 0)}, info: {counts.get('I', 0)}")
    if untranslated and not args.only_translated:
        lines.append(f"- untranslated: {len(untranslated)} -> {', '.join(untranslated[:15])}{' ...' if len(untranslated) > 15 else ''}")
    if unknown:
        lines.append(f"- ids not in the source: {', '.join(unknown[:10])}")
    lines.append("")
    if results:
        lines.append("| level | id | finding | source (start) |")
        lines.append("|---|---|---|---|")
        for level, sid, msg in sorted(results, key=lambda r: ({"E": 0, "W": 1, "I": 2}[r[0]], order.index(r[1]) if r[1] in order else 0)):
            src = EN_TOKEN_RE.sub("", ko[sid]["text"]).replace("|", "/").replace("\n", " ")[:50]
            lines.append(f"| {level} | {sid} | {msg.replace('|', '/')} | {src} |")
    else:
        lines.append("No findings.")
    report = "\n".join(lines) + "\n"
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"wrote {args.output}")
    print("\n".join(lines[:8]))
    shown = [r for r in results if r[0] != "I"][:25]
    for level, sid, msg in shown:
        print(f"  {level} {sid}: {msg}")
    return 1 if counts.get("E", 0) else 0

if __name__ == "__main__":
    sys.exit(main())

