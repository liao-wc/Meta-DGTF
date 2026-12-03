# -*- coding: utf-8 -*-
"""混合系统模式 · 四行冒烟（链路真实打通才 PASS）。

对应分享对话的最终交付标准：四行全 PASS 才可声称部署完成。
这里按本机实际链路落地为：

  S1 35B 主推理：llama.cpp CUDA（-ngl 99 --n-cpu-moe 40）/v1/models + chat
  S2 快通道：Forge 8081 -> Ollama 11434（Qwen3-4B instruct-cpu，choices 非空）
  S3 记忆/检索：LodeDB /health effective_device=cuda + /search 命中非空原文
  S4 编排/契约：microAgents 可导入 + 工具 schema 非空 + SA 11 层 + DNT 三态

用法：
    python scripts/hybrid_smoke_test.py
    python scripts/hybrid_smoke_test.py --out docs/reports/hybrid_smoke_latest.txt
失败即退出码 1，不把「服务在」冒充「链路通」。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FAILS = []


def _post(url: str, payload: dict, timeout: float = 120.0) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _get(url: str, timeout: float = 15.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def check(label: str, fn):
    t0 = time.time()
    try:
        detail = fn()
        print("PASS  %-30s %6.1fs  %s" % (label, time.time() - t0, detail))
        return True
    except Exception as exc:  # noqa: BLE001
        print("FAIL  %-30s %6.1fs  %s: %s"
              % (label, time.time() - t0, type(exc).__name__, str(exc)[:200]))
        FAILS.append(label)
        return False


def s1_llama() -> str:
    d = _get("http://127.0.0.1:8080/v1/models", timeout=10)
    ids = [x.get("id") for x in (d.get("data") or []) if isinstance(x, dict)]
    assert ids, "8080 无模型"
    r = _post("http://127.0.0.1:8080/v1/chat/completions",
              {"model": "qwen3.6-35b-a3b",
               "messages": [{"role": "user",
                             "content": "只回答一个数字：1+1等于几？"}],
               "chat_template_kwargs": {"enable_thinking": False},
               "max_tokens": 16, "temperature": 0, "stream": False},
              timeout=120)
    content = (r["choices"][0]["message"].get("content") or "").strip()
    assert content, "8080 chat content 为空"
    return f"model={Path(ids[0]).name[:36]} content={content[:20]!r}"


def s2_fast() -> str:
    d = _get("http://127.0.0.1:8081/v1/models", timeout=10)
    ids = [x["id"] for x in (d.get("data") or []) if isinstance(x, dict)]
    assert ids, "8081 无模型"
    r = _post("http://127.0.0.1:8081/v1/chat/completions",
              {"model": ids[0],
               "messages": [{"role": "user", "content": "只回答两个字：收到"}],
               "max_tokens": 16, "temperature": 0, "stream": False},
              timeout=120)
    assert r.get("choices"), "8081 chat 无 choices"
    return f"models={ids} choices={len(r['choices'])}"


def s3_lodedb() -> str:
    h = _get("http://127.0.0.1:8774/health", timeout=10)
    assert h.get("ok"), "8774 health not ok"
    assert h.get("effective_device") == "cuda", f"embedding={h.get('effective_device')}"
    r = _post("http://127.0.0.1:8774/search",
              {"query": "激活参数", "k": 2}, timeout=90)
    assert r.get("ok"), f"search not ok: {r}"
    assert r.get("gpu_ok"), "search gpu_ok=false"
    hits = r.get("hits") or []
    assert hits, "search 无命中"
    text = str((hits[0] or {}).get("text") or "").strip()
    assert text, "命中但原文为空（只有 id 没有内容）"
    return f"device=cuda hits={len(hits)} text={text[:24]!r}"


def s4_orchestration() -> str:
    import microAgents  # noqa: F401
    from dgtf_engine.sa.arch import contracts
    from dgtf_engine.sa.arch import dnt_phase as dp
    from dgtf_engine.sa.arch import micro_agents_bridge as mab
    snap = mab.snapshot()
    assert snap.get("available"), "microAgents bridge unavailable"
    assert snap.get("n_sa_tools", 0) >= 1, "SA 工具清单为空"
    assert snap.get("n_micro_tools") == snap.get("n_sa_tools"), "工具转换丢数"
    assert snap.get("schema") and isinstance(snap["schema"], dict), "schema 为空"
    assert len(getattr(contracts, "LAYERS", [])) == 11, "11 层契约不成立"
    assert dp.decide("激活参数是多少", [])["state"] == dp.ST_UNDECIDED
    assert dp.decide("激活参数是多少", ["3B 激活参数"])["state"] == dp.ST_COMMIT
    return ("microAgents=%s tools=%s schema=%s layers=11 dnt=3-state"
            % (getattr(microAgents, "__version__", "?"),
               snap["n_micro_tools"], len(snap["schema"])))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "reports"
                                         / "hybrid_smoke_latest.txt"))
    args = ap.parse_args(argv)
    lines = []
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print("=== 混合系统模式 · 四行冒烟 %s ==="
              % time.strftime("%Y-%m-%dT%H:%M:%S"))
        check("S1 35B 主推理 (llama.cpp)", s1_llama)
        check("S2 快通道 (Forge→Ollama 4B)", s2_fast)
        check("S3 记忆/检索 (LodeDB CUDA)", s3_lodedb)
        check("S4 编排/契约 (microAgents/SA)", s4_orchestration)
        print("RESULT " + ("PASS 4/4" if not FAILS
                           else "FAIL %d/4: %s" % (len(FAILS), ", ".join(FAILS))))
    text = buf.getvalue()
    print(text, end="")
    try:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print("WARN 写冒烟证据失败：%s" % exc)
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
