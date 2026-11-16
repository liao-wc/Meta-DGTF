"""端口绑定：把 SA 的副作用出口替换成仿真替身，跑完原样还原。

为什么打补丁而不是改代码：P1 阶段要求"不碰现有模块"。SA 的出口都是
**函数内 import**（`from .llm import OpenAICompatibleClient`）或模块级函数
（`dsh_client.available`），因此在 import 之后替换模块属性即可生效，且
退出上下文时能逐项还原。

同时必须清掉 SA 的进程级缓存（route_kernel 里 6 个 dict + cost_dashboard 1 个）：
不清的话第二个场景会读到第一个场景的答案，仿真结果不可信。
"""
from __future__ import annotations

import contextlib

SA = "dgtf_super_agent.src"

_CACHE_ATTRS = {
    "route_kernel": ("_RETRIEVAL_CACHE", "_ANSWER_CACHE", "_ANSWER_RUN_CACHES",
                     "_FP_CACHE", "_ANSWER_INFLIGHT"),
    "cost_dashboard": ("_CURRENT_IDS_CACHE",),
}

# 这些 SA 模块自带 `import time`，重试退避与文件锁都会真睡 —— 一并换成虚拟钟。
_CLOCK_MODULES = ("route_kernel", "retry", "cost_optimizer")


def reset_sa_caches():
    """把 SA 的进程级缓存清空（dict/list 原地清，保持对象身份不变）。"""
    import importlib
    cleared = []
    for mod_name, attrs in _CACHE_ATTRS.items():
        try:
            mod = importlib.import_module("%s.%s" % (SA, mod_name))
        except Exception:
            continue
        for a in attrs:
            v = getattr(mod, a, None)
            if isinstance(v, dict):
                v.clear()
                cleared.append("%s.%s" % (mod_name, a))
            elif isinstance(v, list):
                v.clear()
                cleared.append("%s.%s" % (mod_name, a))
    return cleared


@contextlib.contextmanager
def bind(llm_factory, dsh, clock):
    """绑定仿真端口。用法：

        with bind(LLMFactory(script), FakeDSH("up"), VirtualClock()):
            ... 调 SA 代码 ...
    """
    from .clock import ClockShim

    llm_mod = __import__("%s.llm" % SA, fromlist=["llm"])
    dsh_mod = __import__("%s.dsh_client" % SA, fromlist=["dsh_client"])
    rk_mod = __import__("%s.route_kernel" % SA, fromlist=["route_kernel"])
    clock_mods = []
    for name in _CLOCK_MODULES:
        try:
            mod = __import__("%s.%s" % (SA, name), fromlist=[name])
        except Exception:
            continue
        if hasattr(mod, "time"):
            clock_mods.append(mod)

    saved = {
        ("llm", "OpenAICompatibleClient"): getattr(llm_mod, "OpenAICompatibleClient", None),
        ("dsh", "available"): getattr(dsh_mod, "available", None),
        ("dsh", "submit"): getattr(dsh_mod, "submit", None),
        ("dsh", "cancel"): getattr(dsh_mod, "cancel", None),
        ("dsh", "status"): getattr(dsh_mod, "status", None),
    }
    saved_clocks = [(m, m.time) for m in clock_mods]

    cleared = reset_sa_caches()
    llm_mod.OpenAICompatibleClient = llm_factory
    dsh_mod.available = dsh.available
    dsh_mod.submit = dsh.submit
    dsh_mod.cancel = dsh.cancel
    dsh_mod.status = dsh.status
    for m in clock_mods:
        m.time = ClockShim(clock)
    rk_mod.time = ClockShim(clock)
    try:
        yield {"cleared": cleared, "clocks": [m.__name__ for m in clock_mods]}
    finally:
        if saved[("llm", "OpenAICompatibleClient")] is not None:
            llm_mod.OpenAICompatibleClient = saved[("llm", "OpenAICompatibleClient")]
        for key, attr in (("dsh", "available"), ("dsh", "submit"),
                          ("dsh", "cancel"), ("dsh", "status")):
            orig = saved[(key, attr)]
            if orig is not None:
                setattr(dsh_mod, attr, orig)
        for m, orig in saved_clocks:
            m.time = orig
        reset_sa_caches()
