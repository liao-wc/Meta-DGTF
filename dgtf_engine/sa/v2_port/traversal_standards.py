# -*- coding: utf-8 -*-
"""按 traversal policy 选择终点标准：ascend→1，descend→0，dialectic→all。"""
from __future__ import annotations


def endpoint_standard(policy: str, ledger: dict) -> tuple[bool, str]:
    p = str(policy or "").strip().lower()
    layers = (ledger or {}).get("layers") or {}
    if p == "ascend":
        return bool((layers.get("1") or {}).get("standard_ok")), "1"
    if p == "descend":
        return bool((layers.get("0") or {}).get("standard_ok")), "0"
    return bool((ledger or {}).get("standard_all")), "all"
