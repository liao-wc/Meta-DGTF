# -*- coding: utf-8 -*-
"""V2.4.29 判据：本地 LLM 慢调用心跳（防 App 停滞看门狗误杀）。

根因（V2.4.26 真跑 20261227_233516）：
- 23:47:46 之后一次本地调用阻塞 >180s 无任何日志输出；
- App `engine_runner` 的停滞看门狗（DGTF_TASK_STALL_S 默认 180s 无日志增长）
  将其判为 stalled 并 kill（error = 任务日志超过 180 秒无增长…）。
- 本版：本地端点 LLM.call 阻塞期间每 DGTF_LLM_HEARTBEAT_S 秒（默认 45，
  0 关闭）由后台线程写一行进度；调用返回/异常都在 finally 里停线程。

- A：真实 LLM.call 入口（本地慢调用出心跳 / 返回后停 / 云端不心跳 /
     异常也停线程 / 0 关闭 / 非法值回退默认）
- B：接线与版本锚点
- C：4 个变异体判红（去掉包裹 / 云端也心跳 / 不停止线程 / 忽略环境变量）
"""
from __future__ import annotations

import importlib.util
import logging
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.29.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2429_hb")


class _SlowOA:
    SLEEP = 0.0
    RAISE = None
    REC = []

    def __init__(self, *a, **k):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        _SlowOA.REC.append(kw)
        if _SlowOA.SLEEP:
            time.sleep(_SlowOA.SLEEP)
        if _SlowOA.RAISE is not None:
            raise _SlowOA.RAISE
        return SimpleNamespace(
            choices=[SimpleNamespace(
                message=SimpleNamespace(content="ok"),
                finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=2,
                                  total_tokens=12),
            model="qwen3.6-35b-a3b")


def _mk_llm(eng, base):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": "disabled", "stages": {}}},
           "output": {}}
    return eng.LLM(cfg)


def _run_call(eng, base="http://127.0.0.1:8080/v1", *, sleep=0.0,
              interval="0.05", raise_exc=False,
              after_sleep=0.0, max_tokens=1000):
    recs = []

    class _H(logging.Handler):
        def emit(self, r):
            recs.append(r.getMessage())

    h = _H()
    old_env = os.environ.get("DGTF_LLM_HEARTBEAT_S")
    orig = eng.openai.OpenAI
    err = None
    llm = None
    _log = eng.logger
    _old_lvl = _log.level
    eng.openai.OpenAI = _SlowOA
    eng.logger.addHandler(h)
    eng.logger.setLevel(logging.INFO)
    _SlowOA.SLEEP = sleep
    _SlowOA.RAISE = RuntimeError("boom") if raise_exc else None
    try:
        if interval is None:
            os.environ.pop("DGTF_LLM_HEARTBEAT_S", None)
        else:
            os.environ["DGTF_LLM_HEARTBEAT_S"] = str(interval)
        llm = _mk_llm(eng, base)
        llm.max_retries = 1
        try:
            llm.call("SYS", "USR", 0.5, max_tokens, stage="s",
                     cost_stage="s")
        except Exception as e:  # noqa: BLE001
            err = e
        _c1 = sum(1 for m in recs if "本地模型生成中" in str(m))
        if after_sleep:
            time.sleep(after_sleep)
        _c2 = sum(1 for m in recs if "本地模型生成中" in str(m))
        return {"recs": list(recs), "beats": _c1, "beats_later": _c2,
                "err": err, "llm": llm}
    finally:
        eng.logger.removeHandler(h)
        eng.logger.setLevel(_old_lvl)
        eng.openai.OpenAI = orig
        _SlowOA.SLEEP = 0.0
        _SlowOA.RAISE = None
        if old_env is None:
            os.environ.pop("DGTF_LLM_HEARTBEAT_S", None)
        else:
            os.environ["DGTF_LLM_HEARTBEAT_S"] = old_env


def _hb_threads():
    return [t for t in threading.enumerate() if t.name == "dgtf-llm-heartbeat"]


def group_a():
    r = _run_call(ENG, sleep=0.28, interval="0.04")
    ck("A1 本地慢调用产生心跳行（>=2）",
       r["beats"] >= 2 and r["err"] is None, (r["beats"], r["err"]))
    hb = [m for m in r["recs"] if "本地模型生成中" in str(m)]
    ck("A2 心跳行含已等待秒数 / stage / max_tokens",
       bool(hb) and "已等待" in hb[0] and "stage=s" in hb[0]
       and "max_tokens=1000" in hb[0], hb[:1])

    r2 = _run_call(ENG, sleep=0.12, interval="0.04", after_sleep=0.22)
    ck("A3 调用返回后心跳停止（不再增加）",
       r2["beats"] >= 1 and r2["beats_later"] == r2["beats"]
       and not _hb_threads(), (r2["beats"], r2["beats_later"], _hb_threads()))

    r3 = _run_call(ENG, base="https://api.deepseek.com/v1", sleep=0.2,
                   interval="0.04")
    ck("A4 云端端点不心跳", r3["beats"] == 0 and r3["err"] is None, r3["beats"])

    r4 = _run_call(ENG, sleep=0.16, interval="0.04", raise_exc=True,
                   after_sleep=0.2)
    ck("A5 失败调用抛错且心跳线程在 finally 里停掉",
       isinstance(r4["err"], RuntimeError) and r4["beats"] >= 1
       and r4["beats_later"] == r4["beats"] and not _hb_threads(),
       (r4["beats"], r4["beats_later"], _hb_threads()))

    r5 = _run_call(ENG, sleep=0.15, interval="0")
    ck("A6 DGTF_LLM_HEARTBEAT_S=0 关闭心跳", r5["beats"] == 0, r5["beats"])

    r6 = _run_call(ENG, sleep=0.15, interval="bad")
    ck("A7 非法间隔回退默认 45s（0.15s 内不心跳、不崩）",
       r6["beats"] == 0 and r6["err"] is None, (r6["beats"], r6["err"]))

    r7 = _run_call(ENG, sleep=0.02, interval="0.04")
    ck("A8 快调用不产生心跳且无线程残留",
       r7["beats"] == 0 and not _hb_threads(), r7["beats"])


def group_b():
    src = ENG_PATH.read_text(encoding="utf-8")
    i_st = src.find("self._heartbeat_start(")
    i_cr = src.find("resp = self.client.chat.completions.create(**kwargs)")
    i_sp = src.find("self._heartbeat_stop(_hb)")
    ck("B1 create 被 heartbeat_start/stop 包裹（start < create < stop）",
       0 <= i_st < i_cr < i_sp, (i_st, i_cr, i_sp))
    ck("B2 停止在 finally 块里",
       "finally:\n                    if _hb is not None:\n"
       "                        self._heartbeat_stop(_hb)" in src)
    ck("B3 心跳只对本地端点启动（_local_endpoint 守卫）",
       src.count('if getattr(self, "_local_endpoint", False):\n'
                 '                    try:\n'
                 '                        _hb = self._heartbeat_start(') == 1)
    ck("B4 版本号两处 = 2.4.29",
       "Meta-DGTF-道生三阶模型 · V2.4.29" in src
       and '__version__ = "2.4.29"' in src)


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")

    wrap = (
        '                _hb = None\n'
        '                if getattr(self, "_local_endpoint", False):\n'
        '                    try:\n'
        '                        _hb = self._heartbeat_start(\n'
        '                            stage, kwargs.get("max_tokens"))\n'
        '                    except Exception:  # noqa: BLE001\n'
        '                        _hb = None\n'
        '                try:\n'
        '                    resp = self.client.chat.completions.create(**kwargs)\n'
        '                finally:\n'
        '                    if _hb is not None:\n'
        '                        self._heartbeat_stop(_hb)\n')
    ck("C1a 变异体源码含心跳包裹块", src.count(wrap) == 1)
    m1 = _load_engine("dgtf_v2429_m1", src.replace(
        wrap, '                resp = self.client.chat.completions.create(**kwargs)\n', 1))
    r1 = _run_call(m1, sleep=0.2, interval="0.04")
    ck("C1b 变异体：去掉包裹 ⇒ 无心跳判红", r1["beats"] == 0, r1["beats"])

    guard = ('                if getattr(self, "_local_endpoint", False):\n'
             '                    try:\n'
             '                        _hb = self._heartbeat_start(\n')
    ck("C2a 变异体源码含本地守卫", src.count(guard) == 1)
    m2 = _load_engine("dgtf_v2429_m2", src.replace(
        guard, '                if True:\n'
               '                    try:\n'
               '                        _hb = self._heartbeat_start(\n', 1))
    r2 = _run_call(m2, base="https://api.deepseek.com/v1", sleep=0.2,
                   interval="0.04")
    ck("C2b 变异体：云端也心跳 ⇒ A4 判红", r2["beats"] > 0, r2["beats"])

    env_line = '_os.getenv("DGTF_LLM_HEARTBEAT_S", "45")'
    ck("C3a 变异体源码含环境变量读取", src.count(env_line) == 1)
    m3 = _load_engine("dgtf_v2429_m3", src.replace(
        env_line, '"45"', 1))
    r3 = _run_call(m3, sleep=0.2, interval="0.04")
    ck("C3b 变异体：忽略环境变量 ⇒ 短调用无心跳判红", r3["beats"] == 0,
       r3["beats"])

    stop_blk = ('        try:\n'
                '            _stop, _t = handle\n'
                '            _stop.set()\n')
    ck("C4a 变异体源码含 stop 置位行", src.count(stop_blk) == 1)
    m4 = _load_engine("dgtf_v2429_m4", src.replace(
        stop_blk, '        try:\n'
                  '            _stop, _t = handle\n'
                  '            if False:\n'
                  '                _stop.set()\n', 1))
    r4 = _run_call(m4, sleep=0.12, interval="0.04", after_sleep=0.25)
    ck("C4b 变异体：不置位停止 ⇒ 返回后心跳仍增长判红",
       r4["beats_later"] > r4["beats"], (r4["beats"], r4["beats_later"]))


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
