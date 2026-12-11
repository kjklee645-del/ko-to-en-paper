"""Identity round trip for the Word and text-format scripts.

Every segment is written back with its own text. The result must read back to the same
segments and, for Word, keep the same objects (tables, images, equations, comments,
footnotes, fields, section breaks). Each script is copied alone into an empty folder and
run isolated. Run from the repository root:

  python tests/roundtrip_test.py [SOURCE ...]

Without arguments it uses the input files of the evals.
"""
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "plugins" / "ko-to-en-paper" / "skills" / "ko-to-en-paper" / "scripts"
DEFAULT = [ROOT / "evals" / "docx-tracked-comment-equation" / "files" / "report_ko.docx",
           ROOT / "evals" / "md-results-traps" / "files" / "sample_ko.md",
           ROOT / "evals" / "tex-ieee-method-section" / "files" / "method_ko.tex"]
OBJECTS = ["<w:tbl>", "<w:drawing>", "<m:oMath>", "<m:oMathPara", "<w:commentReference", "<w:commentRangeStart",
           "<w:footnoteReference", "<w:fldChar", "<w:hyperlink", "<w:sectPr", "<w:numPr>"]
fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def run(script, *args, cwd):
    with tempfile.TemporaryDirectory() as tmp:
        lone = Path(tmp) / script
        lone.write_bytes((S / script).read_bytes())
        res = subprocess.run([sys.executable, "-I", str(lone), *args], cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stdout + res.stderr)
    return res.returncode


def segments(path):
    out = {}
    for block in re.split(r"\n(?=@@ )", Path(path).read_text(encoding="utf-8")):
        m = re.match(r"@@ (\S+)[^\n]*\n?(.*)", block, re.S)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def counts(path):
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    return {k: xml.count(k) for k in OBJECTS + ["<w:ins ", "<w:del "]}


def tracked_texts(path):
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    return [t for m in re.finditer(r"<w:ins [^>]*>(.*?)</w:ins>", xml, re.S)
            if (t := "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", m.group(1))).strip())]


def roundtrip(src, w):
    word = src.suffix.lower() == ".docx"
    (w / src.name).write_bytes(src.read_bytes())
    extract = ("docx_extract.py",) if word else ("seg_text.py", "extract")
    apply = ("docx_apply.py",) if word else ("seg_text.py", "apply")
    ko = f"{src.stem}.ko.seg.md"
    check(run(*extract, src.name, "-o", ko, cwd=w) == 0, f"{src.name}: extract")
    segs = segments(w / ko)
    (w / "identity.en.seg.md").write_text("\n".join(f"@@ {k}\n{v}\n" for k, v in segs.items()), encoding="utf-8")
    out = f"{src.stem}_RT{src.suffix}"
    check(run(*apply, src.name, "identity.en.seg.md", "-o", out, "--ko-seg", ko, cwd=w) == 0, f"{src.name}: apply")
    run(*extract, out, "-o", "back.seg.md", cwd=w)
    check(segments(w / "back.seg.md") == segs, f"{src.name}: same {len(segs)} segments read back")
    if not word:
        same = (w / out).read_bytes() == (w / src.name).read_bytes()
        print(f"  info {src.name}: output {'is byte-identical to' if same else 'differs in layout from'} the source")
        return
    c1, c2 = counts(w / src.name), counts(w / out)
    check(all(c1[k] == c2[k] for k in OBJECTS), f"{src.name}: every object kept")
    check(c2["<w:ins "] == c2["<w:del "] == 0, f"{src.name}: tracked changes accepted by default")
    inserted = tracked_texts(w / src.name)
    if not inserted:
        return
    # leave out the paragraphs that hold tracked insertions: --keep-revisions must keep them as they are
    rest = {k: v for k, v in segs.items() if not any(x in v for x in inserted)}
    (w / "partial.en.seg.md").write_text("\n".join(f"@@ {k}\n{v}\n" for k, v in rest.items()), encoding="utf-8")
    run(*apply, src.name, "partial.en.seg.md", "-o", "kept.docx", "--keep-revisions", cwd=w)
    run(*apply, src.name, "partial.en.seg.md", "-o", "accepted.docx", cwd=w)
    check(counts(w / "kept.docx")["<w:ins "] == c1["<w:ins "] and tracked_texts(w / "kept.docx") == inserted,
          f"{src.name}: --keep-revisions keeps tracked insertions in paragraphs left as they are")
    xml = zipfile.ZipFile(w / "accepted.docx").read("word/document.xml").decode("utf-8")
    check(counts(w / "accepted.docx")["<w:ins "] == 0 and all(x in xml for x in inserted),
          f"{src.name}: by default those insertions are accepted and their text kept")


def main():
    sources = [Path(a) for a in sys.argv[1:]] or DEFAULT
    for src in sources:
        with tempfile.TemporaryDirectory() as tmp:
            roundtrip(src.resolve(), Path(tmp))
    print("ALL PASSED" if not fails else f"{len(fails)} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
