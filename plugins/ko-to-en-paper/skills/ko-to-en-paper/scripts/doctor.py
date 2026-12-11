#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ko-to-en-paper: standalone script (reads no other file of the skill).
"""doctor.py - check that this machine can run the ko-to-en-paper scripts."""
from __future__ import annotations

import platform
import shutil
import sys


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ok = True
    py = sys.version_info
    print(f"Python {py.major}.{py.minor}.{py.micro} on {platform.system()} {platform.release()}")
    if py < (3, 8):
        print("  [X] Python 3.8 or newer is required")
        ok = False
    try:
        import lxml
        print("  [OK] lxml (needed for .docx and .hwpx)")
    except ImportError:
        print("  [X] lxml missing -> pip install lxml   (Windows: py -m pip install lxml)")
        ok = False
    pandoc = shutil.which("pandoc")
    print(f"  [{'OK' if pandoc else '--'}] pandoc {'found' if pandoc else 'not found (optional: only for converting other formats)'}")
    enc = (sys.stdout.encoding or "").lower()
    if platform.system() == "Windows" and "utf" not in enc:
        print("  [!] console encoding is", enc, "- set PYTHONUTF8=1 (setx PYTHONUTF8 1) so Korean prints correctly")
    try:
        print("  [OK] Korean output test: 한글 ⟦1⟧ ⟨b⟩")
    except Exception:
        print("  [!] the console cannot show Korean; reports are still written correctly as UTF-8 files")
    print("ready" if ok else "fix the [X] items above")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())

