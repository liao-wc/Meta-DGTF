# -*- coding: utf-8 -*-
"""让 tests 在仓库任意位置都能 `import dgtf_runtime`。"""
import sys
from pathlib import Path

_PACKAGES = Path(__file__).resolve().parents[2]
if str(_PACKAGES) not in sys.path:
    sys.path.insert(0, str(_PACKAGES))
