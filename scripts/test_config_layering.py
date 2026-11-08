# -*- coding: utf-8 -*-
"""C 方案配置继承判据：dgtf_config 基底 + profile 覆盖。"""
from __future__ import annotations
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from importlib.machinery import SourceFileLoader

ENGINE = ROOT / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V2.4.1.py"
mod = SourceFileLoader("dgtf_engine_cfg_test", str(ENGINE)).load_module()


def _v2(cfg):
    return ((cfg.get("scheduler") or {}).get("v2") or {})


def main() -> int:
    base = ROOT / "dgtf_config.yaml"
    c0 = mod.load_config(str(base))
    assert _v2(c0).get("standalone_native") is True
    assert _v2(c0).get("execution_plane") == "native"

    # 模拟 App profile：只写 shadow/eml，不再写 standalone
    with tempfile.TemporaryDirectory() as td:
        prof = Path(td) / "profile.yaml"
        prof.write_text(
            "scheduler:\n  v2:\n    shadow: true\n"
            "    eml_path: dgtf_memory/v2_events.jsonl\n",
            encoding="utf-8")
        c1 = mod.load_config(str(prof))
        assert _v2(c1).get("standalone_native") is True, _v2(c1)
        assert "dgtf_config.yaml" in " ".join(c1.get("_config_sources") or [])

        # profile 显式 false 必须覆盖基底 true（回滚 V1）
        prof.write_text(
            "scheduler:\n  v2:\n    standalone_native: false\n",
            encoding="utf-8")
        c2 = mod.load_config(str(prof))
        assert _v2(c2).get("standalone_native") is False
    print("TOTAL 0 FAIL config layering: base inherited + profile override wins")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
