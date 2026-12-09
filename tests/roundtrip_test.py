"""Identity round-trip test for segments.py on a .docx/.md/.tex file.

Every segment is written back with its own text; the output must keep the same
visible text and the same objects (images, equations, tables, fields, comments).
Usage: python tests/roundtrip_test.py plugins/ko-to-en-paper/skills/ko-to-en-paper/scripts <source> <workdir>
"""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

scripts, src, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
work.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(scripts))
import segments as S  # noqa: E402

ko = work / (src.stem + ".ko.seg.md")
subprocess.run([sys.executable, str(scripts / "segments.py"), "extract", str(src), "-o", str(ko)], check=True)
meta, segs, order = S.read_segfile(ko)
en = work / (src.stem + ".identity.en.seg.md")
S.write_segfile(en, meta, [{"id": i, "action": "", "lang": "", "attrs": {}, "text": segs[i]["text"]} for i in order])
# headers without action words: rewrite to plain "@@ id"
txt = en.read_text(encoding="utf-8")
txt = re.sub(r"^@@ (\S+)[ \t]*\S*[ \t]*$", r"@@ \1", txt, flags=re.M)
en.write_text(txt, encoding="utf-8")
out = work / (src.stem + "_RT" + src.suffix)
subprocess.run([sys.executable, str(scripts / "segments.py"), "apply", str(src), str(en), "-o", str(out), "--ko-seg", str(ko)], check=True)

ko2 = work / (src.stem + "_RT.ko.seg.md")
subprocess.run([sys.executable, str(scripts / "segments.py"), "extract", str(out), "-o", str(ko2)], check=True, capture_output=True)
_, segs2, order2 = S.read_segfile(ko2)
diff = 0
for i in order:
    a = segs[i]["text"]
    b = segs2.get(i, {}).get("text")
    if a != b:
        diff += 1
        if diff <= 8:
            print("DIFF", i)
            print("   src:", a[:220])
            print("   out:", (b or "<missing>")[:220])
print(f"segments: {len(order)} -> {len(order2)}; text differences: {diff}")

if src.suffix.lower() == ".docx":
    def counts(path):
        x = zipfile.ZipFile(path).read("word/document.xml").decode("utf8")
        keys = ["<w:tbl>", "<w:drawing>", "<m:oMath>", "<m:oMathPara", "<w:commentReference",
                "<w:commentRangeStart", "<w:footnoteReference", "<w:fldChar", "<w:hyperlink", "<w:sectPr",
                "<w:ins ", "<w:del ", "<w:numPr>"]
        return {k: x.count(k) for k in keys}
    c1, c2 = counts(src), counts(out)
    for k in c1:
        flag = "" if c1[k] == c2[k] else "   <-- changed"
        print(f"  {k:24s} {c1[k]:5d} -> {c2[k]:5d}{flag}")
