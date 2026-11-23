# -*- coding: utf-8 -*-
"""Guard: the SA config sheet must keep its original translucent background.

User requirement (2026-11-23): do NOT change the config sheet background
transparency. This check is part of fast_gate self-test and must fail if any
sa-config-open #sheet rule sets a background other than the original
rgba(3,6,16,.40).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSS = ROOT / "dgtf_app" / "static" / "style.css"
ALLOWED = {"rgba(3,6,16,.40)", "rgba(3,6,16,.4)"}
SHEET = re.compile(r"sa-config-open\s+#sheet", re.I)
RULE = re.compile(r"([^{}]+)\{([^{}]*)\}", re.S)
BG = re.compile(r"background(?:-color)?\s*:\s*([^;!}]+)", re.I)


def check(css_path: Path) -> tuple:
    text = css_path.read_text(encoding="utf-8", errors="replace")
    problems = []
    found = 0
    for selector, body in RULE.findall(text):
        if not SHEET.search(selector):
            continue
        found += 1
        m = BG.search(body)
        if not m:
            continue
        value = re.sub(r"\s+", "", m.group(1)).lower()
        if value not in ALLOWED:
            problems.append("forbidden sheet background: %s -> %s"
                            % (re.sub(r"\s+", " ", selector).strip()[:120], value[:80]))
    if not found:
        problems.append("missing sa-config-open #sheet rule")
    exact = bool(re.search(
        r"body\.sa-config-open\s+#sheet\s*\{\s*background\s*:\s*"
        r"rgba\(3,\s*6,\s*16,\s*\.40\)\s*!important\s*;?\s*\}", text))
    if not exact:
        problems.append("original rule body.sa-config-open #sheet rgba(3,6,16,.40) missing")
    return (not problems), problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--css", default=str(DEFAULT_CSS))
    args = ap.parse_args(argv)
    ok, problems = check(Path(args.css))
    if ok:
        print("UI_THEME_INVARIANTS PASS: sa-config-open #sheet stays rgba(3,6,16,.40)")
        return 0
    print("UI_THEME_INVARIANTS FAIL:")
    for p in problems:
        print(" - " + p)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
