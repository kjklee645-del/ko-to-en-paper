"""Regression test for backtrans.py, response_items.py and response_letter.py: run each script
alone on the synthetic inputs in tests/fixtures and compare with the reviewed reference outputs.

Run from the repository root:  python tests/backtrans_response_test.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "plugins" / "ko-to-en-paper" / "skills" / "ko-to-en-paper" / "scripts"
fails = []


def run(script, *args, cwd):
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp) / script
        t.write_bytes((S / script).read_bytes())
        r = subprocess.run([sys.executable, "-I", str(t), *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def same(new, old, label):
    a = Path(new).read_text(encoding="utf-8")
    b = Path(old).read_text(encoding="utf-8")
    ok = a == b
    print(("  ok   " if ok else "  FAIL ") + label)
    if not ok:
        fails.append(label)


bt = ROOT / "tests" / "fixtures" / "bt"
with tempfile.TemporaryDirectory() as w:
    w = Path(w)
    for f in bt.iterdir():
        (w / f.name).write_bytes(f.read_bytes())
    print("back-translation")
    run("backtrans.py", "prepare", "consistency_ko.ko.seg.md", "good.en.seg.md", "-o", "new.bt.todo.md", cwd=w)
    same(w / "new.bt.todo.md", w / "consistency_ko.bt.todo.md", "prepare: same worksheet")
    for kind, short in (("shifted", "shifted"), ("faithful", "faithful")):
        run("backtrans.py", "compare", "consistency_ko.ko.seg.md", f"{kind}.bt.seg.md", "--en", "good.en.seg.md",
            "--glossary", "consistency.glossary.md", "-o", f"new_{short}.md", "--docx", f"new_{short}.docx", cwd=w)
        same(w / f"new_{short}.md", w / f"{kind}.md", f"compare {kind}: same report")

resp = ROOT / "tests" / "fixtures" / "resp"
with tempfile.TemporaryDirectory() as w:
    w = Path(w)
    for f in resp.iterdir():
        (w / f.name).write_bytes(f.read_bytes())
    print("reviewer response")
    run("response_items.py", "split", "decision.txt", "-o", "new.items.md", cwd=w)
    same(w / "new.items.md", w / "paper.items.md", "split .txt: same items")
    run("response_items.py", "split", "decision.docx", "-o", "new_docx.items.md", cwd=w)
    same(w / "new_docx.items.md", w / "docx.items.md", "split .docx: same items")
    run("response_items.py", "changes", "revised.docx", "-o", "new.changes.md", cwd=w)
    same(w / "new.changes.md", w / "paper.changes.md", "changes: same list")
    code, out = run("response_letter.py", "paper.items.md", "paper.responses.md", "-o", "new.docx", "--md", "new.md",
                    "--manuscript", "Manuscript TRC-D-26-00123: An outlier filter for adaptive signal control", cwd=w)
    print("  " + out.strip().splitlines()[0])
    same(w / "new.md", w / "Response_to_Reviewers.md", "letter: same Markdown")

print("ALL PASSED" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
