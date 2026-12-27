# -*- coding: utf-8 -*-
"""V2.4.22 判据：停止点提示词优先级预算 + 本地 ctx 配置化。

- A：_text 按「问题→停止原因→候选→质量→过程读数(背景)」分配预算
- B：synthesize 按本地/云端传 max_chars（本地 = char_budget()）
- C：ctx_tokens 优先级 env > dgtf_config.yaml api.local_ctx_tokens > 16384
- D：变异体（旧拼接顺序 / 去掉配置回落 / 去掉本地 cap 传递）必须判红
"""
from __future__ import annotations

import os
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dgtf_v2 import answer_at_stop as AAS        # noqa: E402
from dgtf_v2 import local_prompt_budget as BUD   # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


def _load_mod(name, path, src):
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


def _heavy_result():
    return {"question": "水的沸点是多少摄氏度" * 20,
            "answer_summary": {"stop_reason": "收敛"},
            "views": {str(i): {"rendered": "━━━ 修行 · entry=0 ━━━\n" + ("过程读数" * 300)}
                      for i in range(1, 5)},
            "quality": {"coverage": 0.0, "answer_quality": "unverified",
                        "answer_ready": False, "flags": ["no_answer"]}}


def _text_ok(mod, max_chars=4778):
    t = mod._text(_heavy_result(), max_chars=max_chars)
    body = t.split("过程读数", 1)[1] if "过程读数" in t else ""
    return ("质量：" in t and "问题：" in t and len(t) <= max_chars
            and len(body) <= 1200 + 200
            and "仅作背景" in t)


def group_a():
    r = _heavy_result()
    t = AAS._text(r, max_chars=4778)
    ck("A1 本地预算 4778：问题/停止/质量都在，长度不超", len(t) <= 4778
       and "问题：" in t and "停止原因：" in t and "质量：" in t, len(t))
    tail = t[t.find("过程读数"):] if "过程读数" in t else ""
    ck("A2 过程读数标注为背景且截到 ≤1200 字", "仅作背景" in tail
       and "不要照抄" in tail and len(tail) - 20 <= 1220, len(tail))
    big = dict(r)
    big["views"] = {str(i): {"rendered": "长" * 5000} for i in range(1, 5)}
    t2 = AAS._text(big, max_chars=4778)
    ck("A3 超长过程读数不再挤掉质量", len(t2) <= 4778 and "质量：" in t2
       and "flags" in t2 and "no_answer" in t2, len(t2))
    t3 = AAS._text(r, max_chars=600)
    ck("A4 极小 max_chars 硬截且不炸", len(t3) <= 600 and "问题：" in t3, len(t3))
    t4 = AAS._text(r)
    ck("A5 默认 9000 上限仍成立", len(t4) <= 9000 and "质量：" in t4, len(t4))
    r2 = {"question": "秩序与创造", "views": {"1": {"rendered":
          "创造与秩序的关系不是对立的，而是相互构成并在同一账本中共同显现，本层能说的是两者同源且不可分。"}},
          "quality": {}}
    t5 = AAS._text(r2, max_chars=4778)
    ck("A6 有真实候选时保留候选段且在质量之前",
       "账本候选答案：" in t5 and t5.find("账本候选答案") < t5.find("质量："))


def _synth_cap(mod, local=True):
    seen = {}
    old_call, old_loc, old_env, old_text = mod._call, mod._local_llm_target, mod._load_env, mod._text

    def _fake_call(base, key, user_text):
        seen["user"] = user_text
        return "", None

    def _wrap_text(result, max_chars=9000):
        seen["max_chars"] = max_chars
        return old_text(result, max_chars=max_chars)

    old_envvars = {}
    mod._call = _fake_call
    mod._text = _wrap_text
    mod._load_env = lambda: None
    mod._local_llm_target = (lambda: {"base": "http://127.0.0.1:8080/v1", "key": "k",
                                      "model": "qwen3.6-35b-a3b", "timeout": 90}) if local else (lambda: None)
    if not local:
        import os as _os
        for k in ("DGTF_API_KEY", "DEEPSEEK_API_KEY"):
            old_envvars[k] = _os.environ.get(k)
            _os.environ[k] = "test-key"
    try:
        r = _heavy_result()
        mod.synthesize(r)
    finally:
        mod._call, mod._local_llm_target, mod._load_env, mod._text = old_call, old_loc, old_env, old_text
        if not local:
            for k, v in old_envvars.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    return seen


def group_b():
    s_loc = _synth_cap(AAS, local=True)
    ck("B1 本地 synthesize 传 max_chars=char_budget()",
       s_loc.get("max_chars") == BUD.char_budget(), s_loc.get("max_chars"))
    ck("B2 本地 user_text ≤ 预算且含质量段",
       len(s_loc.get("user") or "") <= BUD.char_budget()
       and "质量：" in (s_loc.get("user") or ""), len(s_loc.get("user") or ""))
    s_cld = _synth_cap(AAS, local=False)
    ck("B3 云端仍用默认 9000 上限", s_cld.get("max_chars") == 9000, s_cld.get("max_chars"))


def group_c():
    old_ctx = BUD._config_ctx
    old_cache = dict(BUD._CFG_CTX_CACHE)
    try:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dgtf_config.yaml"
            p.write_text("api:\n  local_ctx_tokens: 8192\n", encoding="utf-8")
            BUD.ROOT = Path(td)
            BUD._CFG_CTX_CACHE.update({"mtime": None, "val": None})
            ck("C1 config api.local_ctx_tokens 生效（8192→2048 字符预算）",
               BUD.ctx_tokens(env={}) == 8192 and BUD.char_budget(env={}) == 2048,
               (BUD.ctx_tokens(env={}), BUD.char_budget(env={})))
            ck("C2 env 覆盖 config",
               BUD.ctx_tokens(env={"DGTF_EXTERNAL_AI_CTX": "16384"}) == 16384)
            p.write_text("api:\n  local_ctx_tokens: 32768\n", encoding="utf-8")
            import os as _os
            _os.utime(p, (p.stat().st_atime + 5, p.stat().st_mtime + 5))
            ck("C3 config 改值后 mtime 缓存刷新",
               BUD.ctx_tokens(env={}) == 32768, BUD.ctx_tokens(env={}))
    finally:
        BUD._config_ctx = old_ctx
        BUD._CFG_CTX_CACHE.clear()
        BUD._CFG_CTX_CACHE.update(old_cache)
        BUD.ROOT = HERE.parent.parent.parent
    ck("C4 真实配置 = 16384 → 4778 字符", BUD.ctx_tokens(env={}) == 16384
       and BUD.char_budget(env={}) == 4778)


def group_d():
    aa_path = HERE / "answer_at_stop.py"
    bud_path = HERE / "local_prompt_budget.py"
    aa_src = aa_path.read_text(encoding="utf-8")
    new_body = ('    fixed = ["问题：" + q[:1500], "停止原因：" + stop[:300]]\n'
                '    if cands:\n'
                '        fixed.append("账本候选答案：\\n- " + "\\n- ".join(x[:400] for x in cands[:4]))\n'
                '    fixed.append(quality[:400])\n'
                '    head = "\\n\\n".join(fixed)\n'
                '    if len(head) >= cap:\n'
                '        return head[:cap]\n'
                '    room = cap - len(head) - 2\n'
                '    if texts and room >= 80:\n'
                '        label = "过程读数（仅作背景，不要照抄）：\\n"\n'
                '        room_body = min(1200, room - len(label))\n'
                '        if room_body > 0:\n'
                '            body = "\\n".join(t[:600] for t in texts[:4])\n'
                '            return head + "\\n\\n" + label + body[:room_body]\n'
                '    return head')
    old_body = ('    parts = ["问题：" + q[:1500], "停止原因：" + stop[:300]]\n'
                '    if cands:\n'
                '        parts.append("账本候选答案：\\n- " + "\\n- ".join(x[:400] for x in cands[:4]))\n'
                '    if texts:\n'
                '        parts.append("过程读数：\\n" + "\\n".join(t[:1200] for t in texts[:4]))\n'
                '    parts.append(quality[:400])\n'
                '    return "\\n\\n".join(parts)[:cap]')
    mut1 = aa_src.replace(new_body, old_body, 1)
    ck("D1a 变异体源码确实被改写", mut1 != aa_src)
    m1 = _load_mod("mut_text_v2422", aa_path, mut1)
    ck("D1b 变异体：旧拼接顺序（过程读数挤掉质量）→ 判红",
       _text_ok(m1, 4778) is False)

    mut2 = aa_src.replace("                _cap = _char_budget()", "                _cap = 9000", 1)
    ck("D2a 变异体源码确实被改写", mut2 != aa_src)
    m2 = _load_mod("mut_cap_v2422", aa_path, mut2)
    ck("D2b 变异体：本地不传 char_budget → 判红",
       _synth_cap(m2, local=True).get("max_chars") != BUD.char_budget())

    bud_src = bud_path.read_text(encoding="utf-8")
    # ★ [V2.4.32] ctx_tokens 改为「min(config, 服务端 n_ctx)」后，
    #   变异体改为直接把 config 回落替换成 DEFAULT_CTX_TOKENS。
    mut3 = bud_src.replace(
        "        n = int(str(_config_ctx() or DEFAULT_CTX_TOKENS))\n",
        "        n = DEFAULT_CTX_TOKENS\n", 1)
    ck("D3a 变异体源码确实被改写", mut3 != bud_src)
    m3 = _load_mod("mut_ctx_v2422", bud_path, mut3)
    old_roots = (m3.ROOT, BUD.ROOT, dict(BUD._CFG_CTX_CACHE))
    try:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dgtf_config.yaml"
            p.write_text("api:\n  local_ctx_tokens: 8192\n", encoding="utf-8")
            m3.ROOT = Path(td)
            ck("D3b 变异体：去掉 config 回落 → 判红",
               m3.ctx_tokens(env={}) != 8192, m3.ctx_tokens(env={}))
    finally:
        m3.ROOT, BUD.ROOT, BUD._CFG_CTX_CACHE = old_roots[0], old_roots[1], old_roots[2]


def main():
    group_a()
    group_b()
    group_c()
    group_d()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
