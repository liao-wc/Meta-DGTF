# -*- coding: utf-8 -*-
"""v2_prompt_port 完整判据：四层 / 六视角 / 领域 / guard / 专用 prompt。"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.v2_prompt_port import (build_round_prompts, detect_domain,
                                    prompt_meta, validate_layer_data,
                                    audit_answer, audit_domain,
                                    build_judge_prompt, build_ing_prompt,
                                    build_he_prompt, build_probe_prompt)


def main() -> int:
    expect = {"0": ("0·阴", "1·阳"), "1": ("0·阴", "1·阳"),
              "both": ("对撞·阴", "对撞·阳"),
              "all": ("元·阴", "元·阳")}
    for entry, labels in expect.items():
        got = build_round_prompts(entry, 1, 3, "道是什么", "证据", "", {}, {})
        assert tuple(x[0] for x in got) == labels, (entry, [x[0] for x in got])
        for _p, system, user in got:
            assert "反漂亮" in system and "领域角色" in system
            assert "第 1/3 圈 · 摊开" in user, user[:200]
            assert "严格输出 JSON" in system
    assert detect_domain("欧盟气候政策") == "environment"
    assert detect_domain("道是什么") == "philosophy"
    assert detect_domain("考古发现") == "history"
    assert detect_domain("合同违约责任") == "law"
    assert detect_domain("API 部署") == "technology"
    assert detect_domain("高血压患者如何用药") == "medicine"
    assert detect_domain("基金的回撤与流动性") == "finance"
    assert detect_domain("小学课程评估") == "education"
    assert detect_domain("联合国制裁机制") == "international_relations"
    assert detect_domain("焦虑障碍的认知行为治疗") == "psychology"
    assert detect_domain("桥梁抗震载荷") == "engineering"
    assert validate_layer_data("0", {"candidates": [], "rendered": "x"})["ok"]
    assert not validate_layer_data("both", {"rendered": "x"})["ok"]
    a = audit_answer("综上所述，这说明。")
    assert not a["ok"] and a["banned"]
    assert audit_domain("environment", "单年与长期均值分开；给指标/基线/时空边界；说明政策工具与代价")["ok"]
    assert len(build_judge_prompt([], "Q")) == 2
    assert len(build_ing_prompt("上游", [{"desc": "候选"}], "Q")) == 2
    assert len(build_he_prompt("对撞余烬", "Q")) == 2
    assert len(build_probe_prompt("0", "缺口", "Q")) == 2
    meta = prompt_meta()
    assert meta["perspectives"]["0"] == ["0·阴", "1·阳"]
    assert "environment" in meta["domains"]
    assert len(meta["domains"]) >= 12
    print("TOTAL 0 FAIL v2_prompt_port: layers/perspectives/domains/guards/special")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
