#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外部通道 dry-run / 实发入口。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.integrations.external_channels import (
    notify, write_default_config)  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--init-config", action="store_true")
    ap.add_argument("--event", default="test")
    ap.add_argument("--channel", default="")
    ap.add_argument("--payload", default="{}")
    a = ap.parse_args()
    if a.init_config:
        print(write_default_config(a.root))
        return 0
    try:
        payload = json.loads(a.payload)
    except Exception:
        payload = {"raw": a.payload}
    print(json.dumps(notify(a.event, payload, channel=a.channel,
                            root=a.root), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
