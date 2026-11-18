# -*- coding: utf-8 -*-
"""Auto-loaded headless guard for Python entrypoints under this directory."""
import sys
from pathlib import Path

_root = Path(__file__).resolve().parent
for _p in (str(_root), str(_root.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
try:
    from headless_boot import install as _install
    _install()
except Exception:
    pass
