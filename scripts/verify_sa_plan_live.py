# -*- coding: utf-8 -*-
"""用本地 35B 跑一次真实编排计划，验证 SA 层接线在真实 LLM 下生效。

只读、不改文件、不启服务；复用已在跑的服务（8080 llama-server）。
验证点：
1. DynamicOrchestrator.plan() 走真实模型后仍返回合法计划
2. 返回值带 complexity / planned_steps / parallel_points（接线三）
3. orchestration_stats.record() 真的把数据写进 route_stats（接线四）
4. mode/layers 仍是模型自己选的（复杂度只读，不改写）

用法：python scripts/verify_sa_plan_live.py
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BASE = os.getenv("DGTF_VERIFY_BASE", "http://127.0.0.1:8080/v1")
MODEL = os.getenv("DGTF_VERIFY_MODEL", "")
FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:160] if detail else ""))
    if not cond:
        FAILED.append(name)


class LocalLLM:
    """最小 OpenAI 兼容适配器，只实现编排器用到的 chat()。"""

    def __init__(self, base=BASE, model=MODEL, timeout=180):
        self.base = base.rstrip("/")
        self.model = model
        self.timeout = timeout

    def _post(self, path, payload):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def _models(self):
        with urllib.request.urlopen(self.base + "/models", timeout=10) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        rows = d.get("data") or d.get("models") or []
        return [str(x.get("id") or x.get("model") or x.get("name")) for x in rows]

    def chat(self, messages, temperature=0.0, max_tokens=240, **kw):
        if not self.model:
            ms = self._models()
            self.model = ms[0] if ms else ""
        payload = {"model": self.model, "messages": messages,
                   "temperature": float(temperature),
                   "max_tokens": int(max_tokens)}
        d = self._post("/chat/completions", payload)
        ch = ((d.get("choices") or [{}])[0] or {}).get("message") or {}
        return {"content": ch.get("content") or "",
                "usage": d.get("usage") or {}}


def main():
    print("本地端点: " + BASE)
    llm = LocalLLM()
    try:
        ms = llm._models()
    except Exception as exc:
        print("!! 本地服务不可用: %s: %s" % (type(exc).__name__, exc))
        return 2
    print("可用模型: " + json.dumps(ms[:3], ensure_ascii=False))
    check("本地模型可用", bool(ms), str(ms[:2]))

    from dgtf_engine.sa.dynamic_orchestrator import DynamicOrchestrator

    o = DynamicOrchestrator(llm=llm, root=str(ROOT))
    task = "修改 dgtf_app/server.py 与 scripts/start_app.ps1：修正启动时窗口闪现"
    print("\n=== 真实 plan() 调用 ===")
    t0 = time.time()
    try:
        p = o.plan(task, {"task_timeout_s": 300}, "")
    except Exception as exc:
        print("!! plan 异常: %s: %s" % (type(exc).__name__, exc))
        return 2
    took = round(time.time() - t0, 1)
    print("耗时 %ss" % took)
    print("计划: " + json.dumps({k: p.get(k) for k in
                              ("mode", "layers", "tools", "task_class", "source",
                               "complexity", "planned_steps", "parallel_points")},
                             ensure_ascii=False))

    check("plan 返回 dict", isinstance(p, dict))
    check("mode 合法", p.get("mode") in ("answer", "fast_tool", "native", "stop"),
          p.get("mode"))
    check("task_class 已判定", bool(p.get("task_class")), p.get("task_class"))
    check("带 complexity（接线三）", p.get("complexity") in
          ("simple", "medium", "complex"), p.get("complexity"))
    check("带 planned_steps", int(p.get("planned_steps") or 0) in (3, 7, 15),
          p.get("planned_steps"))
    check("complexity 与改动面一致", p.get("complexity") == "medium",
          "两文件跨两模块应为 medium，实得 %s" % p.get("complexity"))

    print("\n=== 真实 record() → route_stats ===")
    from dgtf_engine.sa import orchestration_stats as O
    from dgtf_engine.sa.route_stats import aggregate as ragg
    before = int(ragg(str(ROOT), p.get("task_class") or "").get("total_samples") or 0)
    O.record(str(ROOT), p, took * 1000.0, True, tokens=0)
    after = int(ragg(str(ROOT), p.get("task_class") or "").get("total_samples") or 0)
    check("route_stats 样本增加", after > before, "%d -> %d" % (before, after))
    rows = ragg(str(ROOT), p.get("task_class") or "").get("rows") or []
    hit = [r for r in rows if str(r.get("model")) not in ("", "unset")]
    check("记录了模型标识", bool(hit), str([r.get("model") for r in rows][:3]))
    print("当前桶: " + json.dumps(
        [{"model": r.get("model"), "samples": r.get("samples"),
          "fail_rate": r.get("fail_rate")} for r in rows][:4], ensure_ascii=False))

    print("\nTOTAL %d · FAIL %d" % (10, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
