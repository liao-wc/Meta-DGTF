# -*- coding: utf-8 -*-
"""V2.4.23 判据：待签署判定收口为纯函数 gate() 并落盘 signoff_decision。

- A：human_signoff.gate 纯函数判定（空答案 / guardian 未完成 / 可签 / require_pass）
- B：引擎接线（判定在 packed 之前落盘、收尾三分支改用 decision、无双实现）
- C：变异体（去掉空答案判定 / 判定挪到 packed 之后 / 退回内联条件）判红
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dgtf_v2 import human_signoff as HS  # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


def _pack(answer="100 摄氏度", completed=True, guardian_status="pass",
          guardian=None):
    g = guardian if guardian is not None else {"status": guardian_status}
    return {"id": "run_x", "question": "水的沸点",
            "answer_summary": {"answer": answer},
            "external_validation": {"external_validation_completed": completed,
                                    "guardian": g}}


def group_a():
    r = HS.gate(_pack(answer="", completed=True, guardian_status="pass"))
    ck("A1 空答案即使 guardian pass 也不可签",
       r.get("decision") == "no_answer_not_signable", r)
    r2 = HS.gate(_pack(completed=False, guardian_status="error"))
    ck("A2 guardian 未完成 → external_guardian_not_completed + 状态透传",
       r2.get("decision") == "external_guardian_not_completed"
       and r2.get("guardian_status") == "error", r2)
    r3 = HS.gate(_pack(completed=True, guardian_status="pass"))
    ck("A3 有答案 + completed + pass → eligible",
       r3.get("decision") == "eligible" and r3.get("guardian_status") == "pass", r3)
    r4 = HS.gate(_pack(completed=True, guardian_status="partial"), require_pass=True)
    ck("A4 require_pass=True 时 partial 不可签",
       r4.get("decision") == "external_guardian_not_completed"
       and r4.get("guardian_status") == "partial", r4)
    r5 = HS.gate(_pack(completed=True, guardian_status="pass"), require_pass=True)
    ck("A5 require_pass=True 时 pass 可签", r5.get("decision") == "eligible", r5)
    r6 = HS.gate(None)  # type: ignore[arg-type]
    ck("A6 非 dict 输入不炸", r6.get("decision") == "no_answer_not_signable", r6)
    ck("A7 返回值只含判定字段（不伪造其它结构）",
       set(r3.keys()) == {"decision", "guardian_status"}, r3)


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.23.py"
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")


def _order_ok(src):
    i_dec = src.find('result["signoff_decision"] = _sg_gate(result)')
    i_pack = src.find("_render_full_appendix(result, _md_so_far)")
    return 0 <= i_dec < i_pack


def _final_ok(src):
    return ('if _dec == "eligible":' in src
            and 'elif _dec == "no_answer_not_signable":' in src
            and '"skipped": "external_guardian_not_completed"' in src
            and '_sd_dec.get("guardian_status"' in src
            and '_g_ok = (str(_g_sign.get("status")' not in src)


def group_b():
    ck("B1 signoff_decision 在 packed 写盘前落盘", _order_ok(ENG_SRC))
    ck("B2 收尾三分支改用 signoff_decision 且无内联旧判据", _final_ok(ENG_SRC))
    ck("B3 版本号 2.4.23", '__version__ = "2.4.23"' in ENG_SRC)
    ck("B4 gate 在 human_signoff 单一实现",
       "def gate(pack: dict, require_pass: bool | None = None) -> dict:" in
       (HERE / "human_signoff.py").read_text(encoding="utf-8"))


def _load_mod(name, path, src):
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


def group_c():
    hs_path = HERE / "human_signoff.py"
    hs_src = hs_path.read_text(encoding="utf-8")
    guard = ('    if not _answer(p).strip():\n'
             '        return {"decision": "no_answer_not_signable"}\n')
    ck("C1a 变异体源码含守卫锚点", hs_src.count(guard) == 1)
    mut1 = hs_src.replace(guard, "", 1)
    m1 = _load_mod("mut_gate_v2423", hs_path, mut1)
    r = m1.gate(_pack(answer="", completed=True, guardian_status="pass"))
    ck("C1b 变异体：去掉空答案判定 → 判红",
       r.get("decision") != "no_answer_not_signable", r)

    # C2：把 signoff_decision 挪到 packed 之后
    dec_block = ('    # ★ [V2.4.23] 待签署判定在写 packed 之前落盘：产物自身说清\n'
                 '    #   「为什么进/没进待签署库」（旧实现判定只在内存，packed 里查不到）。\n'
                 '    try:\n'
                 '        from dgtf_v2.human_signoff import gate as _sg_gate\n'
                 '        result["signoff_decision"] = _sg_gate(result)\n'
                 '    except Exception:  # noqa: BLE001\n'
                 '        pass\n')
    ck("C2a 变异体源码含判定块锚点", ENG_SRC.count(dec_block) == 1)
    mut2 = ENG_SRC.replace(dec_block, "", 1)
    anchor2 = "            _fa.write(_ap_text)\n"
    ck("C2b 变异体源码含 packed 写后锚点", mut2.count(anchor2) == 1)
    mut2 = mut2.replace(anchor2, anchor2 + dec_block, 1)
    ck("C2c 变异体：判定挪到 packed 之后 → 判红", _order_ok(mut2) is False)

    # C3：退回内联旧判据（不再用 decision 分支）
    old_inline = ('                _g_ok = (str(_g_sign.get("status") or "") in ("pass", "partial", "fail")\n'
                  '                         and (not _require_pass or str(_g_sign.get("status") or "") == "pass"))\n'
                  '                if _ev_sign.get("external_validation_completed") and _g_ok:\n')
    mut3 = ENG_SRC.replace('if _dec == "eligible":', old_inline, 1)
    ck("C3a 变异体源码确实被改写", mut3 != ENG_SRC)
    ck("C3b 变异体：退回内联旧判据 → 判红", _final_ok(mut3) is False)


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
