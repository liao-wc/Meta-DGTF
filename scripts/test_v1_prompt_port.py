# -*- coding: utf-8 -*-
"""V1 四层角色/六视角 prompt 移植判据（离线）。"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.v1_prompt_port import build_round_prompts, prompt_meta


def main() -> int:
    expected = {
        "0": ("0·阴", "1·阳"),
        "1": ("0·阴", "1·阳"),
        "both": ("对撞·阴", "对撞·阳"),
        "all": ("元·阴", "元·阳"),
    }
    for entry, labels in expected.items():
        got = build_round_prompts(entry, 1, 2, "Q", "证据", "", {})
        assert len(got) == 2, (entry, len(got))
        assert tuple(x[0] for x in got) == labels, (entry, [x[0] for x in got])
        for _label, system, user in got:
            assert "反漂亮" in system and "有据" in system
            assert "严格输出 JSON" in system
            assert "第 1/2 圈" in user
    meta = prompt_meta()
    assert meta["perspectives"]["0"] == ["0·阴", "1·阳"]
    assert meta["perspectives"]["both"] == ["对撞·阴", "对撞·阳"]
    assert meta["perspectives"]["all"] == ["元·阴", "元·阳"]
    assert meta["domains"].get("environment") and meta["domains"].get("philosophy")
    from dgtf_v2.v1_prompt_port import detect_domain
    assert detect_domain("欧盟气候政策") == "environment"
    assert detect_domain("道是什么") == "philosophy"
    _sys = build_round_prompts("0", 1, 2, "道是什么", "", "", None, {})[0][1]
    assert "哲学" in _sys and "反漂亮" in _sys and "领域角色" in _sys
    print("TOTAL 0 FAIL V1 prompt port: 4 layers / 6 perspectives / domains / shared rules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
