# -*- coding: utf-8 -*-
"""Meta-DGTF-Agent 版本：对外显示带 V，包元数据用 SemVer。"""
from __future__ import annotations

SEMVER = "0.10.57"
VERSION = "V" + SEMVER


def parse(v: str) -> tuple[int, int, int]:
    s = str(v or "").strip().lstrip("Vv")
    parts = s.split(".")
    if len(parts) != 3:
        raise ValueError("invalid version: " + str(v))
    return int(parts[0]), int(parts[1]), int(parts[2])


def bump(part: str = "patch") -> str:
    major, minor, patch = parse(SEMVER)
    if part == "major":
        major, minor, patch = major + 1, 0, 0
    elif part == "minor":
        minor, patch = minor + 1, 0
    else:
        patch += 1
    return "V%d.%d.%d" % (major, minor, patch)
