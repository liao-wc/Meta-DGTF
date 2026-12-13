# -*- coding: utf-8 -*-
"""答案卫生门判据（answer_hygiene 的模板泄漏/危险标记/自陈换题守卫）。

背景：`answer_hygiene.guard()` 是**唯一**能把 `answer_ready` 打掉的卫生门
（模板泄漏 / 危险成功标记 / 自陈换题）。在此之前它**没有任何判据** ——
常量被改错、正则失效、strip 失灵，都没人会发现，而后果是脏答案被标 ready 放出去。

覆盖：
  A 模板泄漏标记 ===WEB-NEED=== 被检出
  B 危险成功标记被检出
  C 自陈换题/伪合被检出
  D 自相矛盾（clean=True 同时承认缺口）被检出
  E 干净答案不被误判
  F strip_template_leaks 真去掉标记且保留正文
  G guard 在模板泄漏时把 answer_ready 打掉并留痕
  H guard 在自陈换题时打掉
  I guard 在干净答案时**不**动 answer_ready（防过度拦截）
  J 变异体：清空 MARKERS ⇒ A 必须不再检出（证明常量真参与判定，非恒绿）
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2 import answer_hygiene as hy  # noqa: E402


def main() -> int:
    checks = []

    def ck(name, cond, detail=""):
        checks.append((bool(cond), name, detail))

    # A 模板泄漏
    a = hy.scan("答案如下 ===WEB-NEED=== 请联网核实")
    ck("A 模板泄漏标记被检出", a["markers"] == ["===WEB-NEED==="] and not a["clean"],
       str(a.get("markers")))

    # B 危险成功标记
    b = hy.scan("结论：clean=True，全部通过。")
    ck("B 危险成功标记被检出", "clean=True" in b["danger_claims"] and not b["clean"],
       str(b.get("danger_claims")))

    # C 自陈换题
    c = hy.scan("原问题仍然没有回答，这里换个角度谈。")
    ck("C 自陈换题/伪合被检出", len(c["self_defeat"]) >= 1, str(c.get("self_defeat")))

    # D 自相矛盾
    d = hy.scan("clean=True 但仍有缺口 2 个未闭环。")
    ck("D 自相矛盾被检出", len(d["contradictions"]) >= 1, str(d.get("contradictions")))

    # E 干净答案不误判
    e = hy.scan("HTTP 404 表示服务器找不到请求的资源。")
    ck("E 干净答案不被误判", e["clean"] is True, str(e))

    # F strip 真去掉标记、保留正文
    f = hy.strip_template_leaks("第一行\n===WEB-NEED===\n第二行")
    ck("F strip 去标记留正文", "===WEB-NEED===" not in f and "第一行" in f and "第二行" in f,
       repr(f))

    # G guard 模板泄漏 ⇒ 打掉 ready
    g_packed = {"question": "Q", "decision_trace": {"answer_ready": True}}
    hy.guard(g_packed, "答 ===WEB-NEED=== 需要联网")
    g_dt = g_packed["decision_trace"]
    ck("G guard 模板泄漏打掉 ready",
       g_dt.get("answer_ready") is False and g_dt.get("raw_answer_ready") is True,
       str(g_dt))

    # H guard 自陈换题 ⇒ 打掉 ready
    h_packed = {"question": "Q", "decision_trace": {"answer_ready": True}}
    hy.guard(h_packed, "原问题仍然没有回答，我换个对象讨论。")
    ck("H guard 自陈换题打掉 ready",
       h_packed["decision_trace"].get("answer_ready") is False,
       str(h_packed["decision_trace"]))

    # I guard 干净答案 ⇒ 不动 ready（防过度拦截）
    i_packed = {"question": "Q", "decision_trace": {"answer_ready": True}}
    hy.guard(i_packed, "HTTP 404 表示资源未找到。")
    ck("I guard 干净答案不动 ready",
       i_packed["decision_trace"].get("answer_ready") is True,
       str(i_packed["decision_trace"]))

    # J 变异体：清空 MARKERS ⇒ A 必须不再检出
    old = hy.MARKERS
    try:
        hy.MARKERS = ()
        j = hy.scan("答案如下 ===WEB-NEED=== 请联网核实")
    finally:
        hy.MARKERS = old
    ck("J 变异体：清空 MARKERS ⇒ 不再检出（非恒绿）", j["markers"] == [] and j["clean"] is True)

    fail = [x for x in checks if not x[0]]
    for ok, name, detail in checks:
        print(("PASS " if ok else "FAIL ") + name
              + (("  [" + detail[:120] + "]") if detail and not ok else ""))
    print("answer_hygiene 卫生门：%d/%d" % (len(checks) - len(fail), len(checks)))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
