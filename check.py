#!/usr/bin/env python3
"""Project quality gate: ruff + pytest. Run: python check.py"""
import subprocess
import sys


def run(args: list[str]) -> int:
    print("+ python -m", " ".join(args))
    return subprocess.call([sys.executable, "-m", *args])


if __name__ == "__main__":
    rc_lint = run(["ruff", "check", "nzlang", "tests"])
    rc_test = run(["pytest", "-q"])
    sys.exit(rc_lint or rc_test)
