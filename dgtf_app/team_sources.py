# -*- coding: utf-8 -*-
"""Pure helpers for exposing team rows in the unified chat view."""
from __future__ import annotations


def apply_team_view(out: dict, row: dict) -> dict:
    """Copy team child/source fields onto a unified status payload."""
    out = dict(out or {})
    row = dict(row or {})
    out["children"] = row.get("children") or []
    out["sources"] = row.get("sources") or []
    out["children_done"] = row.get("children_done")
    out["elapsed_s"] = row.get("elapsed_s")
    return out
