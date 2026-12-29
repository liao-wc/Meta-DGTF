# -*- coding: utf-8 -*-
"""V2.4.27 判据：本地端点 json_mode + 思考开档 ⇒ 强制关思考 + json_schema。

根因（V2.4.26 真跑 20261227_233516）：
- 旧代码只在 `if not is_thinking:` 里设 response_format；本地端点开思考的
  json_mode 请求（如 dual_judge）拿不到 json_schema 硬约束，模型输出
  "- [question] ..." 纯文本 ⇒ 解析失败 3 次，每次再花 30~60s 走 json_repair，
  对偶判断命中 0/3、降级重试仍 0/3。
- 本版：本地 + json_mode + is_thinking ⇒ 强制关思考 + json_schema；
  云端行为保持不变（思考开档不设 response_format）。

- A：真实 LLM.call 入口（本地/云端 × 思考开/关 × json_mode）
- B：接线与版本锚点
- C：3 个变异体判红（去掉强制块 / 云端也强制 / 不重置 thinking 字段）
"""
from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.27.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2427_jmt")


class _FakeOA:
    REC = []

    def __init__(self, *a, **k):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        _FakeOA.REC.append(kw)
        return SimpleNamespace(
            choices=[SimpleNamespace(
                message=SimpleNamespace(content='{"ok": true}'),
                finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=10,
                                  total_tokens=110),
            model="qwen3.6-35b-a3b")


def _mk_llm(eng, base, default="disabled", stages=None):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": default,
                                "stages": stages or {}}},
           "output": {}}
    return eng.LLM(cfg)


def _call(eng, base, *, stage="dual_judge", json_mode=True, thinking=None,
          default="disabled", stages=None):
    _FakeOA.REC.clear()
    orig = eng.openai.OpenAI
    eng.openai.OpenAI = _FakeOA
    try:
        llm = _mk_llm(eng, base, default=default, stages=stages)
        llm.call("sys", "user asked", 0.3, 3000, json_mode=json_mode,
                 stage=stage, cost_stage=stage, thinking=thinking)
        return dict(_FakeOA.REC[-1]), llm
    finally:
        eng.openai.OpenAI = orig


ST = {"dual_judge": "enabled"}


def group_a():
    kw, llm = _call(ENG, "http://127.0.0.1:8080/v1", stages=ST)
    eb = kw.get("extra_body") or {}
    rf = kw.get("response_format") or {}
    ck("A1 本地 + json_mode + 思考开档 ⇒ 强制 json_schema",
       rf.get("type") == "json_schema"
       and (rf.get("json_schema") or {}).get("name") == "dgtf_json", rf)
    ck("A2 本地 + json_mode + 思考开档 ⇒ enable_thinking=False",
       isinstance(eb.get("chat_template_kwargs"), dict)
       and eb["chat_template_kwargs"].get("enable_thinking") is False, eb)
    ck("A3 本地 + json_mode + 思考开档 ⇒ extra_body.thinking=disabled",
       (eb.get("thinking") or {}).get("type") == "disabled", eb)
    ck("A4 强制关思考后不再把 max_tokens 抬到 32000",
       kw.get("max_tokens") == 3000, kw.get("max_tokens"))
    ck("A5 强制关思考后仍带 temperature",
       kw.get("temperature") == 0.3, kw.get("temperature"))

    llm2 = _mk_llm(ENG, "http://127.0.0.1:8080/v1", stages=ST)
    ck("A6 强制标记按 stage 去重集合存在",
       getattr(llm2, "_json_force_said", None) is None)
    _FakeOA.REC.clear()
    orig = ENG.openai.OpenAI
    ENG.openai.OpenAI = _FakeOA
    # ★ 测试隔离：llm2 在 monkeypatch 之前已构造，其 client 指向真实 SDK；
    #   不替换会把“本地 8080 恰好在线”当成通过条件，CI 无本地服务必红。
    llm2.client = _FakeOA()
    recs = []

    class _H(logging.Handler):
        def emit(self, r):
            recs.append(r.getMessage())

    h = _H()
    ENG.logger.addHandler(h)
    try:
        llm2.call("sys", "u1", 0.3, 3000, json_mode=True,
                  stage="dual_judge", cost_stage="dual_judge")
        llm2.call("sys", "u2", 0.3, 3000, json_mode=True,
                  stage="dual_judge", cost_stage="dual_judge")
    finally:
        ENG.logger.removeHandler(h)
        ENG.openai.OpenAI = orig
    n_warn = sum(1 for m in recs if "本地 json_mode 与思考开档冲突" in str(m))
    ck("A7 同一 stage 只警告一次（不刷屏）",
       n_warn == 1 and llm2._json_force_said == {"dual_judge"},
       (n_warn, getattr(llm2, "_json_force_said", None)))
    ck("A8 强制后响应解析正常、未触发 json_repair",
       int(getattr(llm2, "json_repaired", 0) or 0) == 0)

    kw2, _ = _call(ENG, "http://127.0.0.1:8080/v1", json_mode=False, stages=ST)
    eb2 = kw2.get("extra_body") or {}
    ck("A9 本地 + 非 json_mode + 思考开档 ⇒ 思考保持开启（回归）",
       (eb2.get("chat_template_kwargs") or {}).get("enable_thinking") is True
       and "response_format" not in kw2
       and kw2.get("max_tokens") == 32000, (eb2, kw2.get("max_tokens")))

    kw3, _ = _call(ENG, "https://api.deepseek.com/v1", stages=ST)
    eb3 = kw3.get("extra_body") or {}
    ck("A10 云端 + json_mode + 思考开档 ⇒ 行为不变（不强制 schema）",
       "chat_template_kwargs" not in eb3
       and "response_format" not in kw3
       and kw3.get("max_tokens") == 32000, (eb3, kw3.get("response_format")))

    kw4, _ = _call(ENG, "http://127.0.0.1:8080/v1")
    eb4 = kw4.get("extra_body") or {}
    ck("A11 本地 + json_mode + 思考关（默认）⇒ 旧行为不变",
       (kw4.get("response_format") or {}).get("type") == "json_schema"
       and (eb4.get("chat_template_kwargs") or {}).get("enable_thinking") is False
       and kw4.get("max_tokens") == 3000, (kw4.get("response_format"),
                                           eb4.get("chat_template_kwargs")))

    kw5, _ = _call(ENG, "http://127.0.0.1:8080/v1", thinking="enabled")
    eb5 = kw5.get("extra_body") or {}
    ck("A12 本地 + 显式 thinking=enabled + json_mode ⇒ 同样强制关思考",
       (kw5.get("response_format") or {}).get("type") == "json_schema"
       and (eb5.get("chat_template_kwargs") or {}).get("enable_thinking") is False,
       (kw5.get("response_format"), eb5))


def group_b():
    src = ENG_PATH.read_text(encoding="utf-8")
    i_force = src.find("本地 json_mode 与思考开档冲突")
    i_rf = src.find('kwargs["response_format"] = {')
    ck("B1 强制块在 response_format 设置之前", 0 <= i_force < i_rf,
       (i_force, i_rf))
    ck("B2 强制条件只看本地端点",
       src.count('and bool(getattr(self, "_local_endpoint", False))):') == 1)
    ck("B3 版本号两处 = 2.4.27",
       "Meta-DGTF-道生三阶模型 · V2.4.27" in src
       and '__version__ = "2.4.27"' in src)
    i_dj = src.find('stage="dual_judge"')
    ck("B4 dual_judge 真实调用点仍带 json_mode=True",
       i_dj > 0 and "json_mode=True" in src[max(0, i_dj - 200):i_dj])


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")
    blk = (
        '        if (json_mode and is_thinking\n'
        '                and bool(getattr(self, "_local_endpoint", False))):\n'
        '            _jf = getattr(self, "_json_force_said", None)\n'
        '            if not isinstance(_jf, set):\n'
        '                _jf = set()\n'
        '                self._json_force_said = _jf\n'
        '            if str(stage or "") not in _jf:\n'
        '                _jf.add(str(stage or ""))\n'
        '                logger.warning(\n'
        '                    "本地 json_mode 与思考开档冲突：强制关思考 + json_schema"\n'
        '                    "（stage=%s）", stage)\n'
        '            is_thinking = False\n'
        '            th = "disabled"\n')
    ck("C1a 变异体源码含强制块", src.count(blk) == 1)
    m1 = _load_engine("dgtf_v2427_m1", src.replace(blk, "", 1))
    kw1, _ = _call(m1, "http://127.0.0.1:8080/v1", stages=ST)
    eb1 = kw1.get("extra_body") or {}
    ck("C1b 变异体：去掉强制块 ⇒ 拿不到 json_schema 判红",
       "response_format" not in kw1
       and (eb1.get("chat_template_kwargs") or {}).get("enable_thinking") is True,
       (kw1.get("response_format"), eb1.get("chat_template_kwargs")))

    cond = '                and bool(getattr(self, "_local_endpoint", False))):\n'
    ck("C2a 变异体源码含本地端点条件", src.count(cond) == 1)
    m2 = _load_engine("dgtf_v2427_m2", src.replace(cond, "                ):\n", 1))
    kw2, _ = _call(m2, "https://api.deepseek.com/v1", stages=ST)
    ck("C2b 变异体：云端也被强制 ⇒ 云端回归判红",
       "response_format" in kw2
       or "chat_template_kwargs" in (kw2.get("extra_body") or {}),
       (kw2.get("response_format"), kw2.get("extra_body")))

    th_line = '            th = "disabled"\n'
    ck("C3a 变异体源码含 th 重置行", src.count(th_line) == 1)
    m3 = _load_engine("dgtf_v2427_m3", src.replace(th_line, "", 1))
    kw3, _ = _call(m3, "http://127.0.0.1:8080/v1", stages=ST)
    ck("C3b 变异体：不重置 th ⇒ extra_body.thinking 仍 enabled 判红",
       ((kw3.get("extra_body") or {}).get("thinking") or {}).get("type") != "disabled",
       (kw3.get("extra_body") or {}).get("thinking"))


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
