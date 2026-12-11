"""Run every script test. From the repository root:  python tests/run_all.py"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = ["roundtrip_test.py", "hwpx_test.py", "backtrans_response_test.py"]

failed = []
for name in TESTS:
    print(f"== {name}")
    if subprocess.run([sys.executable, str(HERE / name)]).returncode != 0:
        failed.append(name)
print("\nall tests passed" if not failed else f"\nfailed: {', '.join(failed)}")
sys.exit(1 if failed else 0)
