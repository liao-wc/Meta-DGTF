# -*- coding: utf-8 -*-
"""引擎侧参数单源：SA 不再维护第二套模型/联网/思考参数。

读取 Meta-DGTF 的出厂配置 + 用户配置：
  dgtf_config.yaml      出厂默认（只读）
  dgtf_config.user.yaml 用户改过的键（增量）
合并规则与 dgtf_app/params.py 一致：用户配置优先。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "dgtf_config.yaml"
USER_CFG = ROOT / "dgtf_config.user.yaml"


def _load_yaml(path: Path) -> dict:
    try:
        import yaml
        if not path.is_file():
            return {}
        raw = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _flatten(d, prefix=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            key = str(k) if not prefix else prefix + "." + str(k)
            if isinstance(v, dict):
                out.update(_flatten(v, key))
            else:
                out[key] = v
    return out


def _stamp():
    def _m(p):
        try:
            return p.stat().st_mtime_ns
        except Exception:
            return 0
    return (_m(CFG), _m(USER_CFG))


@lru_cache(maxsize=4)
def _flat_cached(c1, c2):
    base = _flatten(_load_yaml(CFG))
    user = _flatten(_load_yaml(USER_CFG))
    base.update(user)
    return base


def engine_flat() -> dict:
    """引擎参数扁平表（出厂 + 用户配置合并）。

    这是全仓唯一的配置合并实现：App 的 effective_flat() 也调用这里，
    再叠加部署模式覆盖，避免两套合并逻辑漂移。
    """
    return dict(_flat_cached(*_stamp()))


def get(key: str, default=None):
    return engine_flat().get(key, default)


def llm_model() -> str:
    return str(get("api.default_model") or "deepseek-flash")


def llm_thinking() -> str:
    return str(get("api.thinking.default") or "disabled")


def llm_effort() -> str:
    return str(get("api.thinking.effort") or "low")


def web_enabled() -> bool:
    v = get("web_search.enabled", True)
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def sa_defaults() -> dict:
    """SA 对话配置应从引擎继承的默认值（显式用户配置仍可覆盖）。"""
    return {
        "model": llm_model(),
        "thinking": llm_thinking(),
        "effort": llm_effort(),
        "web_enabled": web_enabled(),
    }


def describe() -> dict:
    flat = engine_flat()
    return {
        "params_source": [str(CFG), str(USER_CFG)],
        "keys": len(flat),
        "model": llm_model(),
        "thinking": llm_thinking(),
        "effort": llm_effort(),
        "web_enabled": web_enabled(),
        "web_backend": str(get("web_search.backend") or ""),
    }
