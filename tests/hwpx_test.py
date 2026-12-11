"""Tests for hwpx_extract.py and hwpx_apply.py on a synthetic Hangul file.

Each script is copied alone into an empty folder and run isolated, the way an agent
runs it. Run from the repository root:  python tests/hwpx_test.py
"""
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "plugins" / "ko-to-en-paper" / "skills" / "ko-to-en-paper" / "scripts"
HP = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def run(script, *args, cwd):
    """Copy the script alone into an empty folder and run it isolated, as a buyer's agent would."""
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / script
        target.write_bytes((DIST / script).read_bytes())
        res = subprocess.run([sys.executable, "-I", str(target), *args], cwd=cwd, capture_output=True, text=True)
    return res.returncode, res.stdout + res.stderr


def segs(path):
    out = {}
    for block in re.split(r"\n(?=@@ )", Path(path).read_text(encoding="utf-8")):
        m = re.match(r"@@ (\S+) ([^\n]*)\n?(.*)", block, re.S)
        if m:
            out[m.group(1)] = (m.group(2), m.group(3).strip())
    return out


def section(path):
    return etree.fromstring(zipfile.ZipFile(path).read("Contents/section0.xml"))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        w = Path(tmp)
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_hwpx_fixture.py"), str(w / "sample_ko.hwpx")],
                       check=True, capture_output=True)
        return checks(w)


def checks(w):

    print("extract")
    code, out = run("hwpx_extract.py", "sample_ko.hwpx", cwd=w)
    ko = segs(w / "sample_ko.ko.seg.md")
    check(code == 0, "extract exits 0")
    check("memo or hidden-comment paragraph(s) left out" in out, "memo left out by default, with a note")
    check(not any("where=memo" in v[0] for v in ko.values()), "no memo segment by default")
    hdr = [k for k, v in ko.items() if "where=header" in v[0]]
    check(len(hdr) == 1 and ko[hdr[0]][1] == "교통연구 제1권", "page header paragraph labeled where=header")
    body = [k for k, v in ko.items() if v[1].startswith("본 연구는")]
    check(body and "ph=1:ctrl:fieldBegin,2:ctrl:fieldEnd,3:ctrl:footNote" in ko[body[0]][0],
          "memo field and footnote appear as objects in the body paragraph")
    first = [k for k, v in ko.items() if v[1] == "1. 서론"]
    check(first and "ph=" not in ko[first[0]][0], "section settings and page header stay out of the heading text")
    code, out = run("hwpx_extract.py", "sample_ko.hwpx", "--comments", "-o", "with_memo.seg.md", cwd=w)
    memo = [v for v in segs(w / "with_memo.seg.md").values() if "where=memo" in v[0]]
    check(len(memo) == 1 and memo[0][1] == "이 문장은 다시 확인할 것", "--comments extracts the memo text")

    print("identity apply")
    ident = "\n".join(f"@@ {k}\n{v[1]}\n" for k, v in ko.items() if v[0].startswith("translate"))
    (w / "identity.en.seg.md").write_text(ident, encoding="utf-8")
    code, out = run("hwpx_apply.py", "sample_ko.hwpx", "identity.en.seg.md", "-o", "identity.hwpx",
                    "--ko-seg", "sample_ko.ko.seg.md", cwd=w)
    check(code == 0 and "WARNING" not in out, "identity apply runs without warnings")
    run("hwpx_extract.py", "identity.hwpx", "-o", "identity.ko.seg.md", cwd=w)
    back = segs(w / "identity.ko.seg.md")
    check(back == ko, "identity round trip gives the same segments")

    print("translation apply")
    en = {
        first[0]: "1. Introduction",
        hdr[0]: "Journal of Transport Studies, Vol. 1",
    }
    for k, (head, text) in ko.items():
        if text.startswith("미시적"):
            en[k] = ("Microscopic traffic simulation is widely used to evaluate ⟨s1⟩signalized intersection⟨/s1⟩ "
                     "operation. The mean delay increased by 30 s or more⟨s2⟩2⟨/s2⟩.⟦1⟧Next line⟦2⟧continues.")
        elif text.startswith("교통량은"):
            en[k] = "Traffic flow is obtained from the following equation: ⟦1⟧ where k is the density."
        elif text.startswith("본 연구는"):
            en[k] = "This study used ⟦1⟧field data⟦2⟧⟦3⟧."
        elif text.startswith("⟦1⟧ 자료는"):
            en[k] = "⟦1⟧ The data were collected in March 2024."
        elif text.startswith("표"):
            en[k] = "Table ⟦1⟧. Delay by intersection"
        elif text == "구분":
            en[k] = "Category"
        elif text == "지체시간(초)":
            en[k] = "Delay (s)"
        elif text == "신호교차로 A":
            en[k] = "Signalized intersection A"
    (w / "sample.en.seg.md").write_text("\n".join(f"@@ {k}\n{v}\n" for k, v in en.items()), encoding="utf-8")
    code, out = run("hwpx_apply.py", "sample_ko.hwpx", "sample.en.seg.md", "-o", "sample_EN.hwpx",
                    "--ko-seg", "sample_ko.ko.seg.md", cwd=w)
    check(code == 0 and f"applied {len(en)} paragraph(s), deleted 0" in out, f"applied all {len(en)} paragraphs")
    run("hwpx_extract.py", "sample_EN.hwpx", "-o", "back.seg.md", "--comments", cwd=w)
    back = segs(w / "back.seg.md")
    check(all(back[k][1] == v for k, v in en.items()), "every English paragraph reads back exactly")
    check(not any(v[0].startswith("translate") for k, v in back.items() if "where=memo" not in v[0]),
          "no Korean left outside the memo")
    a, b = zipfile.ZipFile(w / "sample_ko.hwpx"), zipfile.ZipFile(w / "sample_EN.hwpx")
    check([i.filename for i in a.infolist()] == [i.filename for i in b.infolist()], "package entries in the same order")
    i0 = b.infolist()[0]
    check(i0.filename == "mimetype" and i0.compress_type == zipfile.ZIP_STORED and b.read("mimetype") == b"application/hwp+zip",
          "mimetype first, stored, unchanged")
    changed = sorted(n for n in a.namelist() if a.read(n) != b.read(n))
    check(changed == ["Contents/section0.xml", "Preview/PrvText.txt"], f"only the section and preview text change ({changed})")
    check(b"Introduction" in b.read("Preview/PrvText.txt") and "서론".encode() not in b.read("Preview/PrvText.txt"),
          "preview text is English")
    check(a.read("settings.xml") == b.read("settings.xml"), "caret left alone when no body paragraph is deleted")
    check(b.read("Contents/section0.xml").startswith(b'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?><hs:sec'),
          "original XML declaration kept")
    sa, sb = section(w / "sample_ko.hwpx"), section(w / "sample_EN.hwpx")

    def kinds(r):
        names = ("secPr", "colPr", "header", "tbl", "tc", "equation", "script", "footNote", "fieldBegin", "fieldEnd",
                 "autoNum", "tab", "lineBreak", "caption", "p")
        return {n: len(list(r.iter(HP + n))) for n in names}

    check(kinds(sa) == kinds(sb), f"every object kept {kinds(sb)}")
    check(sb.find(f".//{HP}script").text == "q = k v", "equation script untouched")
    cache = {}
    for p in sb.iter(HP + "p"):
        text = "".join(t.xpath("string()") for t in p.findall(f"{HP}run/{HP}t"))
        cache[text] = p.find(HP + "linesegarray") is not None
    check(cache.get("This English sentence stays as it is.") is True, "untouched paragraph keeps its layout cache")
    check(cache.get("32.5") is True, "untouched cell keeps its layout cache")
    check(cache.get("Category") is False and cache.get("1. Introduction") is False, "changed paragraphs lose their layout cache")
    table_holder = [p for p in sb if p.tag == HP + "p" and p.find(f".//{HP}tbl") is not None][0]
    check(table_holder.find(HP + "linesegarray") is None, "paragraph holding the changed table loses its cache too")
    check(len(set(etree.tostring(sb).split(b'xmlns:hp="')) - {b""}) <= 2 and b"ns0:" not in etree.tostring(sb),
          "no new namespace prefixes")

    print("edge cases")
    mi = [k for k in en if en[k].startswith("Microscopic")][0]
    eq = [k for k in en if en[k].startswith("Traffic flow")][0]
    fn_para = [k for k in en if en[k].startswith("This study")][0]
    cell = [k for k in en if en[k] == "Delay (s)"][0]
    edge = (f"@@ {eq}\nTraffic flow is obtained from the following equation, where k is the density.\n\n"
            f"@@ {mi}\nBold ⟨i⟩x⟨/i⟩ and ⟨s9⟩y⟨/s9⟩.⟦1⟧A⟦2⟧B.\n\n@@ {cell} DELETE\n\n@@ {fn_para} DELETE\n\n"
            f"@@ {first[0]} DELETE\n\n@@ s0:0999\nNo such id.\n")
    (w / "edge.en.seg.md").write_text(edge, encoding="utf-8")
    code, out = run("hwpx_apply.py", "sample_ko.hwpx", "edge.en.seg.md", "-o", "edge.hwpx", cwd=w)
    check("objects ⟦n⟧ missing or repeated" in out, "missing object: paragraph left unchanged, with a note")
    check("⟨i⟩ ⟨s9⟩ is not one of this paragraph's character shapes" in out, "unknown shapes dropped, with a note")
    check(f"{fn_para}: deleted together with its fieldBegin, fieldEnd, footNote" in out, "deleting a paragraph names the objects it took")
    check(f"{first[0]}: emptied instead of deleted" in out and f"{cell}: emptied instead of deleted" in out,
          "section-settings paragraph and only-paragraph-in-cell are emptied")
    check("ids not found in the source: ['s0:0999']" in out, "unknown id reported")
    se = section(w / "edge.hwpx")
    p0 = se.find(HP + "p")
    check(p0.find(f"{HP}run/{HP}secPr") is not None and p0.find(f".//{HP}header") is not None, "section settings and page header kept")
    check(se.find(f".//{HP}footNote") is None, "deleted paragraph's footnote is gone")
    check([len(c.findall(f"{HP}subList/{HP}p")) for c in se.iter(HP + "tc")] == [1, 1, 1, 1], "every cell keeps one paragraph")
    settings = zipfile.ZipFile(w / "edge.hwpx").read("settings.xml")
    check(b'paraIDRef="0" pos="24"' in settings, f"caret on a deleted paragraph moves to the body start ({settings[-90:-40]})")

    print("guards")
    code, out = run("hwpx_apply.py", "sample_ko.hwpx", "sample.en.seg.md", "-o", "sample_ko.hwpx", cwd=w)
    check(code != 0 and "other than the source" in out, "refuses to overwrite the source")
    (w / "fake.hwpx").write_bytes(b"\xd0\xcf\x11\xe0 not a zip")
    code, out = run("hwpx_extract.py", "fake.hwpx", cwd=w)
    check(code != 0 and "not an .hwpx package" in out, "binary .hwp renamed to .hwpx is explained")
    with zipfile.ZipFile(w / "locked.hwpx", "w") as z:
        z.writestr("mimetype", "application/hwp+zip")
        z.writestr("Contents/section0.xml", b"\x89\x12\x00binary")
    code, out = run("hwpx_extract.py", "locked.hwpx", cwd=w)
    check(code != 0 and "distribution document" in out, "protected section is explained")
    code, out = run("hwpx_extract.py", "sample_ko.ko.seg.md", cwd=w)
    check(code == 2 and "reads .hwpx" in out, "wrong extension is explained")

    print("text-level character shape")
    sys.path.insert(0, str(ROOT / "src"))
    import hwpxcore
    p = etree.fromstring(f'<hp:p xmlns:hp="{HP[1:-1]}"><hp:run charPrIDRef="0"><hp:t>가나다</hp:t>'
                         f'<hp:t charPrIDRef="7">굵게</hp:t><hp:t>라마바사</hp:t></hp:run></hp:p>')
    check(hwpxcore.HwpxPara(p).text == "가나다⟨s1⟩굵게⟨/s1⟩라마바사", "an hp:t with its own charPrIDRef becomes ⟨s1⟩")

    print()
    print("ALL PASSED" if not FAILS else f"{len(FAILS)} FAILED")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
