# -*- coding: utf-8 -*-
import sys
from pathlib import Path

SUPER = Path(__file__).resolve().parents[1]
PROJECT = SUPER.parent
for _p in (str(SUPER), str(PROJECT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
