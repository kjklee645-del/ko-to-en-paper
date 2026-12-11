"""Check the skill folder and optionally write an uploadable ZIP.

Checks: SKILL.md frontmatter (only keys Claude skills accept, name, description length),
every script and reference named in the documents exists and every file is named, text
files only, and every script runs alone with --help from an empty folder.

  python tools/check_skill.py [--zip dist/ko-to-en-paper.zip]

Run tools/build.py first.
"""
import argparse
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "ko-to-en-paper"
SKILL = ROOT / "plugins" / NAME / "skills" / NAME
ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
problems = []


def fail(msg):
    problems.append(msg)
    print("  FAIL", msg)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", help="write the skill folder to this ZIP after the checks pass")
    args = ap.parse_args(argv)

    print("frontmatter")
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        fail("SKILL.md has no frontmatter")
        return 1
    keys = set(re.findall(r"^([A-Za-z_-]+):", m.group(1), re.M))
    if keys - ALLOWED_KEYS:
        fail(f"frontmatter keys Claude skills do not accept: {sorted(keys - ALLOWED_KEYS)}")
    name = re.search(r"^name: (.+)$", m.group(1), re.M).group(1).strip()
    desc = re.search(r"^description: (.+)$", m.group(1), re.M).group(1).strip()
    if name != NAME:
        fail(f"name {name!r} != {NAME!r}")
    if len(desc) > 1024 or "<" in desc or ">" in desc:
        fail(f"description: {len(desc)} characters (max 1024), angle brackets not allowed")
    print(f"  name {name}; description {len(desc)} characters; SKILL.md {len(text.splitlines())} lines")

    print("files named in the documents")
    refs_dir, scripts_dir = SKILL / "references", SKILL / "scripts"
    docs = text + "".join(p.read_text(encoding="utf-8") for p in refs_dir.glob("*.md"))
    named_scripts = set(re.findall(r"\b([a-z_]+\.py)\b", docs))
    named_refs = set(re.findall(r"references/([a-z0-9-]+\.md)", text))
    have_scripts = {p.name for p in scripts_dir.glob("*.py")}
    have_refs = {p.name for p in refs_dir.glob("*.md")}
    for s in sorted(named_scripts - have_scripts):
        fail(f"a document names {s}, which is not in scripts/")
    for s in sorted(have_scripts - named_scripts):
        fail(f"scripts/{s} is never mentioned")
    for r in sorted(named_refs - have_refs):
        fail(f"SKILL.md names references/{r}, which is missing")
    for r in sorted(have_refs - named_refs):
        fail(f"references/{r} is not linked from SKILL.md")

    print("files")
    files = [p for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    for p in files:
        try:
            p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            fail(f"not a UTF-8 text file: {p.relative_to(SKILL)}")
    chars = sum(len(p.read_text(encoding="utf-8", errors="replace")) for p in files)
    print(f"  {len(files)} files, {chars:,} characters")

    print("each script alone")
    with tempfile.TemporaryDirectory() as tmp:
        for s in sorted(have_scripts - {"doctor.py"}):
            lone = Path(tmp) / s
            lone.write_bytes((scripts_dir / s).read_bytes())
            res = subprocess.run([sys.executable, "-I", str(lone), "--help"], cwd=tmp, capture_output=True, text=True)
            lone.unlink()
            if res.returncode != 0 or "usage:" not in res.stdout:
                fail(f"{s} --help failed alone: {res.stderr[-200:]}")
        if any(Path(tmp).iterdir()):
            fail("a script left files behind")
    print(f"  {len(have_scripts)} scripts")

    if problems:
        print(f"\n{len(problems)} problem(s)")
        return 1
    if args.zip:
        out = Path(args.zip)
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(files):
                z.write(p, f"{NAME}/{p.relative_to(SKILL).as_posix()}")
        print(f"\nwrote {out} ({out.stat().st_size / 1024:.0f} KB, {len(files)} files)")
    else:
        print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
