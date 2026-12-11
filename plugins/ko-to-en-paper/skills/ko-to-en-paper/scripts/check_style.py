#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""
check_style.py - style checks on the English side of a translation.

  python check_style.py paper.en.seg.md [more.en.seg.md ...] --ko paper.ko.seg.md
         [--spelling us|uk] [--abstract-max 250]
         [--highlight-max 85] [--keywords-max 7] [-o report.md]

Reports
  - British spellings in a US manuscript (or American ones in a UK manuscript)
  - Korean-English calques and over-used "AI-sounding" words, with a suggestion
  - abbreviations used before they are defined, defined twice, or used only once
    (the abstract counts separately from the body)
  - abstract word count, highlight length, keyword count
  - number/unit spacing, '~' ranges, '%p', 'e.g.'/'i.e.' commas, 'et al.' periods,
    mixed 'dB(A)'/'dBA', very long sentences
Terminology consistency is checked by check_terms.py. The script only points; decide each case in context.
"""
from __future__ import annotations

import argparse
import glob
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path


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

def sentences(text: str) -> list[str]:
    t = re.sub(r"\b(e\.g|i\.e|et al|Fig|Figs|Eq|Eqs|No|Vol|vs|cf|approx|ca)\.", lambda m: m.group(0).replace(".", "§"), text)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])", t)
    return [p.replace("§", ".") for p in parts if p.strip()]

def find_sections(order: list[str], texts: dict, fmt: str) -> dict:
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


UK_US = {
    "behaviour": "behavior", "behaviours": "behaviors", "behavioural": "behavioral", "colour": "color",
    "colours": "colors", "favour": "favor", "favourable": "favorable", "honour": "honor", "labour": "labor",
    "neighbour": "neighbor", "neighbouring": "neighboring", "neighbourhood": "neighborhood", "odour": "odor",
    "vapour": "vapor", "rigour": "rigor", "endeavour": "endeavor", "humour": "humor", "flavour": "flavor",
    "harbour": "harbor", "tumour": "tumor", "centre": "center", "centres": "centers", "centred": "centered",
    "fibre": "fiber", "litre": "liter", "litres": "liters", "metre": "meter", "metres": "meters",
    "kilometre": "kilometer", "kilometres": "kilometers", "centimetre": "centimeter", "millimetre": "millimeter",
    "theatre": "theater", "calibre": "caliber", "manoeuvre": "maneuver", "manoeuvres": "maneuvers",
    "modelling": "modeling", "modelled": "modeled", "labelling": "labeling", "labelled": "labeled",
    "travelling": "traveling", "travelled": "traveled", "traveller": "traveler", "travellers": "travelers",
    "cancelled": "canceled", "cancelling": "canceling", "signalling": "signaling", "signalled": "signaled",
    "fuelled": "fueled", "levelled": "leveled", "channelled": "channeled", "tunnelling": "tunneling",
    "totalled": "totaled", "counselling": "counseling", "marshalling": "marshaling", "enrolment": "enrollment",
    "fulfil": "fulfill", "fulfils": "fulfills", "skilful": "skillful", "instalment": "installment",
    "programme": "program", "programmes": "programs", "aluminium": "aluminum", "grey": "gray",
    "judgement": "judgment", "judgements": "judgments", "acknowledgement": "acknowledgment",
    "acknowledgements": "acknowledgments", "ageing": "aging", "artefact": "artifact", "artefacts": "artifacts",
    "catalogue": "catalog", "analogue": "analog", "sceptical": "skeptical", "defence": "defense",
    "licence": "license", "offence": "offense", "practise": "practice", "whilst": "while", "amongst": "among",
    "learnt": "learned", "spelt": "spelled", "burnt": "burned", "dreamt": "dreamed", "tyre": "tire",
    "tyres": "tires", "kerb": "curb", "mould": "mold", "storey": "story", "storeys": "stories",
    "draught": "draft", "aeroplane": "airplane", "anaesthesia": "anesthesia", "haemoglobin": "hemoglobin",
    "paediatric": "pediatric", "oesophagus": "esophagus", "foetus": "fetus", "leukaemia": "leukemia",
    "encyclopaedia": "encyclopedia", "towards": "toward", "afterwards": "afterward", "focussed": "focused",
    "focussing": "focusing", "cheque": "check", "plough": "plow", "pyjamas": "pajamas", "jewellery": "jewelry",
}

ISE_OK = set("""advise advised advises advising arise arises arising arose comprise comprised comprises comprising
compromise compromised compromises concise demise despise devise devised devises devising disguise enterprise
enterprises excise exercise exercised exercises expertise franchise improvise improvised incise merchandise noise
noises otherwise paradise poise praise praised precise premise premises promise promised promises raise raised
raises raising revise revised revises revising rise rises rising supervise supervised supervises supervising
surmise surprise surprised surprises surprising televise treatise wise likewise clockwise anticlockwise
counterclockwise advertise advertised advertising chastise apprise reprise cruise bruise guise turquoise tortoise
porpoise valise appraise sunrise imprecise noisy anise mortise circumcise""".split())

YSE_RE = re.compile(r"\b(analys|paralys|catalys|dialys|hydrolys|electrolys)(e|ed|ing)\b", re.I)

ISE_RE = re.compile(r"\b([A-Za-z]{3,})is(e|es|ed|ing|ation|ations|er|ers)\b")

PHRASES = [
    (r"\bit (?:is|was) (?:judged|considered|thought|deemed|determined) that\b", "calque of '~로 판단된다/사료된다': use 'suggests', 'indicates' or state the finding"),
    (r"\bthrough this,", "calque of '이를 통해': 'This allows ...', 'As a result, ...'"),
    (r"\bthrough this (?:study|research|paper|analysis)\b", "calque of '이를 통해/본 연구를 통해': 'This study shows ...'"),
    (r"\bin the case of\b", "calque of '~의 경우': 'for', 'when', 'in'"),
    (r"\bas a result of (?:the )?(?:analysis|analyses|the experiment)", "calque of '분석 결과': 'The analysis showed ...'"),
    (r"\bhas (?:a|the) limitation (?:in )?that\b", "calque of '~라는 한계가 있다': 'is limited in that ...', 'cannot ...'"),
    (r"\butili[sz](?:e|es|ed|ing|ation)\b", "'use' is usually enough"),
    (r"\b(?:carried out|performed|conducted) (?:an? |the )?(?:analysis|analyses|evaluation|comparison|investigation)\b", "prefer the verb: 'analyzed', 'evaluated', 'compared'"),
    (r"\bmeaningful\b", "calque of '의미 있는': 'notable', 'substantial', 'informative' ('significant' only for statistics)"),
    (r"\betc\.?", "calque of '등': list the items or use 'such as ... and ...'"),
    (r"\band so on\b", "calque of '등': list the items"),
    (r"\bthe reason is because\b", "'because ...' or 'The reason is that ...'"),
    (r"\b(?:firstly|secondly|thirdly)\b", "US style: 'First', 'Second', 'Third'"),
    (r"\bin this (?:study|paper), we\b", "'In this study, we' + 'this study' nearby is redundant; pick one subject"),
    (r"\bwas (?:confirmed|identified) that\b", "calque of '~임을 확인하였다': 'We found that ...', 'The results show that ...'"),
    (r"\bit can be (?:seen|confirmed|known|found) that\b", "calque of '~임을 알 수 있다': 'The results show that ...'"),
    (r"\bin order to\b", "'to' is usually enough"),
    (r"\bdelv(?:e|es|ed|ing)\b", "AI-sounding: 'examine', 'study'"),
    (r"\b(?:crucial|pivotal)\b", "AI-sounding: 'important', 'key', or say why it matters"),
    (r"\bunderscor(?:e|es|ed|ing)\b", "AI-sounding: 'show', 'highlight'"),
    (r"\bit is worth noting\b", "AI-sounding: state the point directly"),
    (r"\bin the realm of\b", "AI-sounding: 'in'"),
    (r"\bplays? an? (?:vital|crucial|pivotal|key) role\b", "AI-sounding: say what it does"),
    (r"\b(?:seamless(?:ly)?|groundbreaking|multifaceted|intricate|meticulous(?:ly)?|testament to|paving the way|shed(?:s|ding)? light)\b", "AI-sounding word"),
    (r"\bleverag(?:e|es|ed|ing)\b", "'use', 'exploit', 'build on'"),
]

SENT_START = [
    (r"(?:^|(?<=[.!?]\s))Also,", "sentence-initial 'Also,' is weak; 'In addition,' or restructure"),
    (r"(?:^|(?<=[.!?]\s))And\b", "sentence-initial 'And'"),
    (r"(?:^|(?<=[.!?]\s))But\b", "sentence-initial 'But' (informal for most journals)"),
]

ABBR_DEF_RE = re.compile(r"([A-Za-z][A-Za-z\-–/’' ]{2,90}?)\s*\(([A-Z][A-Za-z0-9\-]*[A-Z0-9](?:s)?)\)")

ABBR_USE_RE = re.compile(r"(?<![\w-])([A-Z][A-Z0-9\-]*[A-Z0-9])s?(?![\w-])")

ABBR_SKIP = set("""I II III IV V VI VII VIII IX X USA UK EU US OK AM PM DOI ISBN URL PDF ID TBD TBV TODO RESULT PENDING
Fig Figs Eq Eqs No Vol Sec Ch HTTP HTTPS GPS AI IEEE ACM SAE ASCE ISO IEC ANSI ORCID CRediT""".split())

def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("en_seg", nargs="+")
    ap.add_argument("--ko", help="Korean segment file (for order and keep segments)")
    ap.add_argument("--spelling", choices=["us", "uk"], default="us")
    ap.add_argument("--glossary", help=argparse.SUPPRESS)
    ap.add_argument("--abstract-max", type=int, default=0, help="word limit for the abstract (0 = do not check)")
    ap.add_argument("--highlight-max", type=int, default=85)
    ap.add_argument("--keywords-max", type=int, default=0)
    ap.add_argument("--long-sentence", type=int, default=40)
    ap.add_argument("-o", "--output")
    args = ap.parse_args(argv)
    if args.glossary:
        print("note: glossary checks moved to check_terms.py (this option is ignored here)")

    en = read_en_files([Path(p) for p in args.en_seg])
    ko_segs, order, fmt = {}, list(en.keys()), "docx"
    if args.ko:
        meta, ko_segs, ko_order = read_segfile(Path(args.ko))
        fmt = meta.get("format", "docx")
        order = ko_order
    texts = OrderedDict()
    for sid in order:
        e = en.get(sid)
        if e is not None:
            if e["delete"]:
                continue
            if "keep" in e["flags"] and sid in ko_segs:
                texts[sid] = ko_segs[sid]["text"]
            else:
                texts[sid] = e["text"]
        elif sid in ko_segs and ko_segs[sid]["action"] == "keep":
            texts[sid] = ko_segs[sid]["text"]
    if fmt == "tex":
        body_started = False
        for sid in list(texts):
            texts[sid] = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in texts[sid].split("\n"))
            if not body_started:
                if "\\begin{document}" in texts[sid]:
                    body_started = True
                texts.pop(sid)
    findings: list[tuple[str, str, str]] = []

    if args.spelling == "us":
        table = UK_US
    else:
        table = {v: k for k, v in UK_US.items() if k not in ("towards", "afterwards", "whilst", "amongst")}
    variant_hits = Counter()
    for sid, t in texts.items():
        s = prose(t, fmt)
        for w in re.findall(r"[A-Za-z]+", s):
            lw = w.lower()
            if lw in table:
                variant_hits[(lw, table[lw])] += 1
                findings.append(("spelling", sid, f"'{w}' -> '{table[lw]}'"))
        if args.spelling == "us":
            for m in ISE_RE.finditer(s):
                word = m.group(0)
                if word.lower() in ISE_OK or word.lower().endswith(("wise", "noise", "rise", "raise", "promise")):
                    continue
                findings.append(("spelling", sid, f"'{word}' looks British (-ise/-isation); US uses -ize/-ization"))
            for m in YSE_RE.finditer(s):
                findings.append(("spelling", sid, f"'{m.group(0)}' -> '{m.group(1)[:-2]}yz{m.group(2)}'"))

    for sid, t in texts.items():
        s = prose(t, fmt)
        for pat, note in PHRASES:
            for m in re.finditer(pat, s, flags=re.I):
                findings.append(("phrase", sid, f"'{m.group(0)}': {note}"))
        for pat, note in SENT_START:
            for m in re.finditer(pat, s):
                findings.append(("phrase", sid, f"'{m.group(0)}': {note}"))

    unit_re = re.compile(r"\b\d+(?:\.\d+)?(km/h|km|m/s²|m/s|ms|dB\(A\)|dBA|dB|Hz|kHz|kg|veh/h|vph|min|mm|cm|GB|MB)\b")
    da, dba = 0, 0
    for sid, t in texts.items():
        s = prose(t, fmt)
        for m in unit_re.finditer(s):
            findings.append(("format", sid, f"'{m.group(0)}': add a space between number and unit"))
        for m in re.finditer(r"\d\s*~\s*\d", s):
            findings.append(("format", sid, f"'{m.group(0)}': use an en dash (–) or 'to' for ranges"))
        for m in re.finditer(r"\d\s*%p\b", s):
            findings.append(("format", sid, f"'{m.group(0)}': write 'percentage points'"))
        for m in re.finditer(r"\d\s+%", s):
            findings.append(("format", sid, f"'{m.group(0)}': no space before % in US style"))
        for m in re.finditer(r"\b(e\.g|i\.e)\.(?![,])", s):
            findings.append(("format", sid, f"'{m.group(0)}': US style puts a comma after {m.group(0)}"))
        for m in re.finditer(r"\bet al(?!\.)\b", s):
            findings.append(("format", sid, "'et al' needs a period: 'et al.'"))
        s_obj = prose(re.sub(r"⟦\d+⟧", "X", t), fmt)
        for m in re.finditer(r"\s+[,.;:](?=\s|$)", s_obj):
            findings.append(("format", sid, f"space before punctuation near '{s_obj[max(0, m.start() - 12):m.end() + 1].strip()}'"))
        for m in re.finditer(r"[a-z][,;][A-Za-z]", s):
            findings.append(("format", sid, f"missing space after punctuation: '{m.group(0)}'"))
        da += len(re.findall(r"dB\(A\)", s))
        dba += len(re.findall(r"\bdBA\b", s))
    if da and dba:
        findings.append(("format", "-", f"mixed 'dB(A)' ({da}x) and 'dBA' ({dba}x): choose one"))

    sec = find_sections(list(texts.keys()), texts, fmt)
    abstract_text = " ".join(prose(texts[s], fmt) for s in sec["abstract"])
    abstract_words = len(abstract_text.split()) if abstract_text else 0
    if args.abstract_max and abstract_words > args.abstract_max:
        findings.append(("length", "abstract", f"{abstract_words} words (limit {args.abstract_max})"))
    for sid in sec["highlights"]:
        for line in prose(texts[sid], fmt).split("\n"):
            line = re.sub(r"^[-*•\s]+", "", line).strip()
            if line and len(line) > args.highlight_max:
                findings.append(("length", sid, f"highlight has {len(line)} characters (limit {args.highlight_max}): '{line[:50]}...'"))
    if sec["keywords"]:
        kw = strip(texts[sec["keywords"][0]])
        kw = re.sub(r"^[*\s]*(keywords|key words|index terms)[*:\s—–-]*", "", kw, flags=re.I)
        items = [k for k in re.split(r"[;,]", kw) if k.strip()]
        if args.keywords_max and len(items) > args.keywords_max:
            findings.append(("length", sec["keywords"][0], f"{len(items)} keywords (limit {args.keywords_max})"))

    lengths = []
    for sid, t in texts.items():
        if fmt in ("docx", "hwpx") and ko_segs.get(sid, {}).get("attrs", {}).get("where") == "table":
            continue
        for snt in sentences(prose(t, fmt)):
            n = len(snt.split())
            lengths.append(n)
            if n > args.long_sentence:
                findings.append(("sentence", sid, f"{n} words: '{snt[:70]}...'"))

    abstract_ids = set(sec["abstract"])
    defs = {"abstract": {}, "body": {}}
    first_use = {"abstract": {}, "body": {}}
    uses = Counter()
    for sid, t in texts.items():
        scope = "abstract" if sid in abstract_ids else "body"
        s = prose(t, fmt)
        if scope == "body" and re.match(r"^\s*(keywords|references|acknowledg)", s, re.I):
            continue
        for m in ABBR_DEF_RE.finditer(s):
            ab = m.group(2).rstrip("s") if m.group(2).endswith("s") and m.group(2)[:-1].isupper() else m.group(2)
            defs[scope].setdefault(ab, []).append(sid)
        for m in ABBR_USE_RE.finditer(s):
            ab = m.group(1)
            if ab in ABBR_SKIP or len(ab) < 2 or not re.search(r"[A-Z].*[A-Z0-9]", ab) or ab.isdigit():
                continue
            if sum(1 for c in ab if c.isupper()) < 2:
                continue
            uses[ab] += 1
            first_use[scope].setdefault(ab, sid)
    order_idx = {sid: k for k, sid in enumerate(texts.keys())}
    for scope in ("abstract", "body"):
        for ab, sid in first_use[scope].items():
            d = defs[scope].get(ab)
            if not d and uses[ab] >= 2:
                findings.append(("abbrev", sid, f"{ab}: used in the {scope} but never defined there"))
            elif d and order_idx[d[0]] > order_idx[sid]:
                findings.append(("abbrev", sid, f"{ab}: used before its definition ({d[0]}) in the {scope}"))
        for ab, ids in defs[scope].items():
            if len(ids) > 1:
                findings.append(("abbrev", ids[1], f"{ab}: defined {len(ids)} times in the {scope} ({', '.join(ids[:4])})"))
    body_uses = Counter()
    for sid, t in texts.items():
        if sid in abstract_ids:
            continue
        for m in ABBR_USE_RE.finditer(prose(t, fmt)):
            body_uses[m.group(1)] += 1
    for ab, ids in defs["body"].items():
        if body_uses[ab] <= 1:
            findings.append(("abbrev", ids[0], f"{ab}: defined but used only once in the body; spell it out instead"))

    cats = Counter(c for c, _, _ in findings)
    lines = ["# Style check", ""]
    lines.append(f"- spelling: {args.spelling.upper()}; segments checked: {len(texts)}")
    if lengths:
        lines.append(f"- sentences: {len(lengths)}, mean {sum(lengths) / len(lengths):.1f} words, longest {max(lengths)}")
    if abstract_text:
        lines.append(f"- abstract: {abstract_words} words" + (f" (limit {args.abstract_max})" if args.abstract_max else ""))
    lines.append("- findings: " + (", ".join(f"{c} {n}" for c, n in cats.most_common()) or "none"))
    lines.append("")
    if findings:
        lines.append("| type | id | finding |")
        lines.append("|---|---|---|")
        for c, sid, msg in findings:
            lines.append(f"| {c} | {sid} | {msg.replace('|', '/')} |")
    report = "\n".join(lines) + "\n"
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"wrote {args.output}")
    print("\n".join(lines[:6]))
    for c, sid, msg in findings[:30]:
        print(f"  [{c}] {sid}: {msg}")
    if len(findings) > 30:
        print(f"  ... {len(findings) - 30} more in the report")
    return 0

if __name__ == "__main__":
    sys.exit(main())

