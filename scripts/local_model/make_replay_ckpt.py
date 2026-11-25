# -*- coding: utf-8 -*-
"""用已有产物构造「断点快照」，让引擎只跑元层（回放上游 + 真跑 all）。

为什么需要
----------
本地 0.5B 档跑完整四层要 1 小时以上（实测单层就要 15+ 分钟，减少 rounds 无效）。
但元层的读数通道是否通、能否落盘，是四层完整性的最后一块 —— 必须能验。

引擎的 `--resume-ckpt` 只认自己产出的快照（status ∈ running/interrupted/paused、
题面逐字相同、mode=serial），`views` 里有哪个层就跳过哪个层
（第 27724 行 `_done = [e for e in route if e in self._resume["views"]]`）。

所以：从一份真实产物里取出 0/1 层的 views，构造快照 ⇒ `--route 0,1,all`
只会跑 all。【诚实标注】上游是**回放**（来自 <产物>），只有元层是真跑。

用法：
    python scripts/local_model/make_replay_ckpt.py \
        --from outputs/_e2e_local/20261124_221939_....packed.json \
        --layers 0,1 --out outputs/_run_ckpt/replay_<run>_ckpt.json \
        [--question "..."]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, help="源 packed 产物")
    ap.add_argument("--layers", default="0,1", help="要回放的层（逗号分隔）")
    ap.add_argument("--out", default="", help="输出快照路径")
    ap.add_argument("--question", default="", help="题面（默认取产物的）")
    a = ap.parse_args()

    src = Path(a.src)
    if not src.is_absolute():
        src = ROOT / src
    d = json.loads(src.read_text(encoding="utf-8"))
    views = d.get("views") or {}
    want = [x.strip() for x in str(a.layers).split(",") if x.strip()]
    picked = {k: views[k] for k in want if isinstance(views.get(k), dict)}
    if not picked:
        print("源产物里没有这些层的 view：%s（有：%s）"
              % (want, list(views.keys())))
        return 2

    # ★★ pools 必须一起回放 —— 这是元层能不能「有米下锅」的关键。
    #   元层的 meta_closure.total 来自 pools["both"].duel_suspensions（活跃张力），
    #   只回放 views 不回放 pools ⇒ 张力池为空 ⇒ total=0 ⇒ 没有决策/悬置可做
    #   ⇒ crystallize 永远卡在 0.5。实测（2026-11-25）就是这么卡住的。
    pools = d.get("pools") or {}
    picked_pools = {k: pools[k] for k in picked
                    if isinstance(pools.get(k), dict)}

    q = str(a.question or d.get("question") or "").strip()
    out = Path(a.out) if a.out else (
        ROOT / "outputs" / "_run_ckpt"
        / ("replay_%s_ckpt.json" % time.strftime("%Y%m%d_%H%M%S")))
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "schema": "dgtf.run_ckpt.v1",
        "status": "paused",          # 可续（done 不可续）
        "question": q,
        "mode": "serial",
        "views": picked,
        "pools": picked_pools,
        "layer_scheduler": {},
        "llm_calls": int(d.get("llm_calls") or 0),
        "llm_tokens": 0,
        "replay_meta": {
            "schema": "dgtf.replay_ckpt.v1",
            "from_pack": src.name,
            "from_engine": (d.get("provenance") or {}).get("engine_version"),
            "layers_replayed": sorted(picked),
            "honesty": "上游为回放（不是本次真跑）；只有目标层是真跑",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        },
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("写快照：%s" % out)
    print("回放层：%s（来自 %s）" % (sorted(picked), src.name))
    _ds = ((picked_pools.get("both") or {}).get("duel_suspensions") or [])
    print("回放张力池：%s（both 层 %d 条活跃悬置 —— 元层「决策/行动」的原料）"
          % (sorted(picked_pools), len(_ds)))
    print("题面：%s" % q[:50])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
