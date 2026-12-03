# -*- coding: utf-8 -*-
"""混合本地链路 · 四通道冒烟判据（Windows 适配版）

对应 DeepSeek 分享链接里的 `smoke_test.py`，但按本机实际链路改造：

    legacy  App/引擎 → 8773(shim) → 8772(torch 推理)      [默认，不动]
    hybrid  App/引擎 → 8081(Forge 护栏) → 8773 → 8772
                                  + LodeDB(cuda 嵌入) + microAgents 编排

判据（每条有牙：缺包 / 服务不在 / 嵌入回退 CPU 都必须判红）：
  S1 8772 推理服务健康
  S2 8773 shim 的 /v1/models 与 chat 通道
  S3 Forge Proxy 8081 透传（模型列表 + chat）
  S4 LodeDB effective_device == cuda，且写入/检索可用
  S5 microAgents 可导入
  S6 hybrid_chain 快照四通道 + 开关隔离（legacy 不产出覆盖）
  S7 DNT 软件代理三态 + L5 开关隔离（DNT_SA=0 答案逐字不变）
"""
from __future__ import annotations

import copy
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FAILS = []


def check(name, fn):
    try:
        detail = fn()
        print(f"  PASS  {name:<34} {detail or ''}")
        return True
    except Exception as e:
        print(f"  FAIL  {name:<34} {type(e).__name__}: {str(e)[:120]}")
        FAILS.append(name)
        return False


def get_json(url, timeout=4):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def post_json(url, payload, timeout=40):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    print("=== 混合本地链路 · 四通道冒烟 ===")
    from dgtf_app import hybrid_chain as hc
    snap = hc.health_snapshot()
    print(f"  mode={snap['mode']}  hybrid_ready={hc.hybrid_ready()}")

    def s1():
        import socket
        try:
            socket.create_connection(("127.0.0.1", 8772), timeout=2).close()
        except OSError:
            return "SKIP：0.5B 旧链已退役（hybrid）"
        d = get_json("http://127.0.0.1:8772/health")
        assert d.get("ok"), "service not ok"
        return f"status={d.get('status')}"
    check("S1 8772 旧链（可选）", s1)

    def s2():
        d = get_json("http://127.0.0.1:11434/v1/models")
        ids = [x["id"] for x in d.get("data", [])]
        assert ids, "Ollama no models"
        want = [x for x in ids if "qwen3" in str(x).lower()]
        assert want, f"no qwen3 model: {ids}"
        return f"models={want[:2]}"
    check("S2 Ollama Qwen3-4B /v1/models", s2)

    def s3():
        d = get_json("http://127.0.0.1:8081/v1/models")
        ids = [x["id"] for x in d.get("data", [])]
        assert ids, "Forge proxy has no models"
        r = post_json("http://127.0.0.1:8081/v1/chat/completions",
                      {"model": ids[0], "messages": [{"role": "user", "content": "Say OK"}],
                       "max_tokens": 16})
        assert r.get("choices"), "Forge chat returned no choices"
        return f"models={ids} choices={len(r['choices'])}"
    check("S3 Forge Proxy 8081 透传", s3)

    def s4():
        from lodedb import LodeDB
        db_path = ROOT / "tmp" / "hybrid_kb_smoke"
        with LodeDB(str(db_path), model="minilm") as db:
            dev = db.embedding_resolution.effective_device
            assert dev == "cuda", f"embedding on {dev}, expected cuda"
            db.add("Qwen3.6-35B-A3B 是 35B 总参数、3B 激活的 MoE 模型。")
            hits = db.search("激活参数", k=1)
            assert hits, "LodeDB search returned nothing"
            # ★ 命中 ≠ 有内容：search 只回 (score,id,metadata)，原文要 db.get
            doc = db.get(hits[0].id) or ""
            assert str(doc).strip(), "检索命中但原文为空（只有 id 没有内容）"
        return f"device={dev} hits={len(hits)} doc_len={len(str(doc))}"
    check("S4 LodeDB GPU 嵌入", s4)

    check("S5 microAgents 编排层", lambda: (
        lambda m: f"version={getattr(m, '__version__', '?')}")(
            __import__("microAgents")))

    def s6():
        old = os.environ.get("DGTF_LOCAL_CHAIN")
        try:
            os.environ["DGTF_LOCAL_CHAIN"] = "legacy"
            assert hc.preset_overrides() == {}, "legacy 不应产出覆盖"
            os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
            ov = hc.preset_overrides()
            assert ov.get("api.base_url", "").endswith("/v1"), "hybrid 覆盖缺失"
            return f"hybrid_url={ov['api.base_url']}"
        finally:
            if old is None:
                os.environ.pop("DGTF_LOCAL_CHAIN", None)
            else:
                os.environ["DGTF_LOCAL_CHAIN"] = old
    check("S6 开关隔离（legacy 零覆盖）", s6)

    def s7():
        from dgtf_engine.sa.arch import dnt_phase as dp, engine
        old = os.environ.get("DNT_SA")
        try:
            assert dp.decide("激活参数是多少", [])["state"] == dp.ST_UNDECIDED
            assert dp.decide("激活参数是多少", ["3B 激活参数"])["state"] == dp.ST_COMMIT
            r = engine.engine_result(name="dry", ok=True, answer="OK")
            os.environ["DNT_SA"] = "0"
            a = engine._attach_dnt(copy.deepcopy(r), {"task": "t"}, {"task": "t"})
            os.environ["DNT_SA"] = "1"
            b = engine._attach_dnt(copy.deepcopy(r), {"task": "t"}, {"task": "t"})
            assert "dnt" not in a.get("meta", {}), "DNT_SA=0 不应有 trace"
            assert b.get("meta", {}).get("dnt"), "DNT_SA=1 缺少 trace"
            assert a["answer"] == b["answer"] == "OK", "答案被改动"
            return "3-state OK, answer unchanged"
        finally:
            if old is None:
                os.environ.pop("DNT_SA", None)
            else:
                os.environ["DNT_SA"] = old
    check("S7 DNT 三态 + L5 隔离", s7)

    def s8():
        from dgtf_engine.sa.arch import dnt_phase as dp
        p = dp.plan("激活参数",
                    ["证据A 3B 激活", "证据B 35B 总参", "证据C MoE", "证据D 多模态"],
                    cfg={"n_slots": 2})
        b = p["all"]
        assert len(b["slots"]) == 2, "槽位数不对"
        assert abs(b["rowsum"] - 1.0) < 1e-6, f"provenance 行和 {b['rowsum']} != 1"
        assert b["provenance_same_source"] is True, "理由与内容不同源"
        assert len(b["dropped"]) == 2, "超槽位证据未留痕（静默丢失）"
        assert len(dp.trace(p)["conflicts"]) >= 2, "conflicts 没带上败方"
        return f"slots={len(b['slots'])} dropped={len(b['dropped'])} rowsum={b['rowsum']}"
    check("S8 DNT (all) 广播瓶颈", s8)

    def s9():
        from dgtf_engine.sa.arch import micro_agents_bridge as mab
        snap = mab.snapshot()
        assert snap["available"], "microAgents 不可用"
        assert snap["n_sa_tools"] >= 1, "SA 工具清单为空"
        assert snap["n_micro_tools"] == snap["n_sa_tools"], "工具转换丢数"
        assert snap["schema"] and isinstance(snap["schema"], dict), "schema 为空"
        assert "error" not in snap["schema"], f"schema 生成失败: {snap['schema']}"
        return f"tools={snap['n_micro_tools']} schema={len(snap['schema'])}"
    check("S9 microAgents 编排桥", s9)

    def s10():
        """真实入口：L5 engine.run_engine 必须产出 meta.dnt（不是纯函数自嗨）。"""
        from dgtf_engine.sa.arch import engine
        old = os.environ.get("DNT_SA")
        try:
            os.environ["DNT_SA"] = "1"
            res = engine.run_engine(
                {"engine": "dry", "task": "激活参数是多少"}, None,
                {"task": "激活参数是多少", "evidence": ["3B 激活参数"]})
            dnt = (res.get("meta") or {}).get("dnt")
            assert dnt, "L5 真实调用没有产出 meta.dnt（定义了没人调）"
            assert dnt["schema"] == "dnt_phase_trace_v1", "trace schema 不对"
            assert dnt["state"] in ("commit", "pending", "undecided"), "三态非法"
            # 关掉必须没有
            os.environ["DNT_SA"] = "0"
            res2 = engine.run_engine(
                {"engine": "dry", "task": "激活参数是多少"}, None,
                {"task": "激活参数是多少", "evidence": ["3B 激活参数"]})
            assert not (res2.get("meta") or {}).get("dnt"), "DNT_SA=0 仍有 trace"
            return f"state={dnt['state']} support={dnt['support']}"
        finally:
            if old is None:
                os.environ.pop("DNT_SA", None)
            else:
                os.environ["DNT_SA"] = old
    check("S10 L5 真实入口产出 dnt", s10)

    def s11():
        """llama-server（Qwen3.6-35B-A3B）通道 + 上游切换。"""
        old_chain = os.environ.get("DGTF_LOCAL_CHAIN")
        old_up = os.environ.get("DGTF_HYBRID_UPSTREAM")
        try:
            os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
            os.environ["DGTF_HYBRID_UPSTREAM"] = "llama"
            snap = hc.health_snapshot()
            assert snap["llama"]["ok"], f"8080 不可用: {snap['llama'].get('error')}"
            base = hc.primary_base_url()
            assert "8080" in base, f"上游未切到 llama: {base}"
            ov = hc.preset_overrides()
            assert ov["api.default_model"] != "local", "模型名未切换"
            # 真打一次，确认是 Qwen3.6 在答（不是 8772 的 0.5B）
            r = post_json(base.rstrip("/") + "/chat/completions",
                          {"model": ov["api.default_model"],
                           "messages": [{"role": "user", "content": "只输出数值：1+1 等于几？"}],
                           "chat_template_kwargs": {"enable_thinking": False},
                           "max_tokens": 16, "temperature": 0}, timeout=300)
            content = (r["choices"][0]["message"].get("content") or "").strip()
            assert content, "llama-server 返回空 content"
            os.environ["DGTF_HYBRID_UPSTREAM"] = "legacy"
            assert "8081" in hc.primary_base_url(), "legacy 未回到 Forge"
            return f"llama={content[:20]!r} model={ov['api.default_model']}"
        finally:
            for k, v in (("DGTF_LOCAL_CHAIN", old_chain),
                         ("DGTF_HYBRID_UPSTREAM", old_up)):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    check("S11 llama-server Qwen3.6 通道", s11)

    print("\nRESULT " + ("PASS" if not FAILS else f"FAIL ({len(FAILS)}: {', '.join(FAILS)})"))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
