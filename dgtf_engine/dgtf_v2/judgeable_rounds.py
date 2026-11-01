# -*- coding: utf-8 -*-
"""层1 可判定化：可选自动最小圈数（V2.2.92）。

背景：研究层需 3 个逐圈点才能判「连续不涨」；默认 2 圈 ⇒ 判据样本不足。
本模块提供 **默认关闭** 的 opt-in：spiral.min_rounds_judgeable=true 时，
把指定层的最小圈数/计划圈数抬到 target（默认 3），让层1 目标可判定。
默认 false ⇒ 零行为差。
"""
from __future__ import annotations

DEFAULT_LAYERS = ("1", "both")
DEFAULT_TARGET = 3
#: [V2.2.122] 本地链路上限：0.5B 本地跑 8 圈太慢（probe case all 曾 900s 超时），
#:   而云 API 实测 8 圈才能让层1 达成 ⇒ **按端点动态**：云 8、本地 5。
LOCAL_TARGET_CAP = 5


def _is_local_endpoint(config) -> bool:
    """端点是否本地（127.0.0.1/localhost/8772/8773）。"""
    api = dict((config or {}).get("api") or {})
    llm = dict(api.get("local_llm") or {})
    blob = " ".join(str(x) for x in (api.get("base_url"), llm.get("url")))
    return any(k in blob for k in ("127.0.0.1", "localhost", "8772", "8773"))


def _spiral(config) -> dict:
    return dict((config or {}).get("spiral") or {})


def enabled(config) -> bool:
    return bool(_spiral(config).get("min_rounds_judgeable"))


def layers(config) -> list:
    sp = _spiral(config)
    raw = sp.get("min_rounds_judgeable_layers") or list(DEFAULT_LAYERS)
    # ★ [V2.2.93] 字符串写法（如 "1,both"）按逗号拆；否则 "both" 会被拆成
    #   ['b','o','t','h']（假配置静默失效）。
    if isinstance(raw, str):
        raw = [x.strip() for x in raw.replace("，", ",").split(",")
               if x.strip()]
    return [str(x) for x in raw]


def target(config) -> int:
    sp = _spiral(config)
    try:
        tgt = max(1, int(sp.get("min_rounds_judgeable_target")
                         or DEFAULT_TARGET))
    except (TypeError, ValueError):
        tgt = DEFAULT_TARGET
    # ★ [V2.2.122] 本地端点动态降档：云 8 圈才达成，本地 8 圈会拖垮 probe/验收。
    if _is_local_endpoint(config):
        tgt = min(tgt, LOCAL_TARGET_CAP)
    return max(1, tgt)


def judgeable_rounds_plan(config, rounds_map) -> tuple[dict, bool]:
    """返回 (新 rounds_map, 是否改动)；默认关闭时原样返回。"""
    out = dict(rounds_map or {})
    if not enabled(config):
        return out, False
    tgt = target(config)
    changed = False
    for e in layers(config):
        try:
            cur = int(out.get(e) or 0)
        except (TypeError, ValueError):
            cur = 0
        if cur < tgt:
            out[e] = tgt
            changed = True
    return out, changed


def judgeable_min_rounds(config, entry: str, existing=None) -> dict:
    """返回合并后的 min_rounds；默认关闭或非目标层原样返回。"""
    out = dict(existing or {})
    if not enabled(config) or str(entry) not in layers(config):
        return out
    tgt = target(config)
    try:
        cur = int(out.get(str(entry)) or 0)
    except (TypeError, ValueError):
        cur = 0
    out[str(entry)] = max(cur, tgt)
    return out
