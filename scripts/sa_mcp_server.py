# -*- coding: utf-8 -*-
"""Entry point for the Meta-DGTF SA MCP server."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.sa_mcp_server import main

if __name__ == "__main__":
    raise SystemExit(main())
