#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""numutil - numbers in Korean and English text (만/억 units, number words), shared by the checks."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from segfile import EN_TOKEN_RE

# ---------------------------------------------------------------- numbers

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
