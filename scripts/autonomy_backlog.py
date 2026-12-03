#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate P3 open-ended backlog from project signals."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.backlog import generate


if __name__ == "__main__":
    out = generate(ROOT)
    print(json.dumps(out, ensure_ascii=True, indent=1))
