# -*- coding: utf-8 -*-
"""App 探活 CLI：退出码 0 = `/api/health` 的 JSON ok=true，1 = 不健康/不可达。

供计划任务与运维脚本复用（`scripts/run_scheduled_e2e.ps1` 在 Windows PowerShell 5.1
下无法用 System.Net 与 App 握手：实测报「基础连接已经关闭: 发送时发生错误」，
所以探活统一交给 python；这里与 gate_browser_e2e.py 用同一套 urllib + 自签名放行）。

用法：
    python scripts/app_health_probe.py            # 默认 https://127.0.0.1:8765
    python scripts/app_health_probe.py --url https://127.0.0.1:8765/api/health --timeout 15
"""
from __future__ import annotations

import argparse
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_URL = "https://127.0.0.1:8765/api/health"


def probe(url: str = DEFAULT_URL, timeout: float = 8.0) -> bool:
    try:
        token = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except OSError:
        return False
    try:
        with urllib.request.urlopen(url + "?t=" + token, timeout=timeout,
                                    context=ssl._create_unverified_context()) as r:
            return json.loads(r.read().decode("utf-8", "replace")).get("ok") is True
    except Exception:  # noqa: BLE001 —— 不可达/401/超时都算不健康
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--json", action="store_true", help="打印 JSON 而不是 1/0")
    a = ap.parse_args()
    ok = probe(a.url, a.timeout)
    if a.json:
        print(json.dumps({"ok": ok, "url": a.url}, ensure_ascii=False))
    else:
        print("1" if ok else "0")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
