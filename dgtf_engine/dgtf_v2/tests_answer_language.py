# -*- coding: utf-8 -*-
"""答案语言守卫判据（answer_hygiene.language_audit / guard）。

背景：真 API 诊断里 HTTP 404 题整句输出日文且一次 answer_ready=True。
V2.2.79 只在证据选择降权，最终答案层没守卫。本判据锁住末端。

覆盖：
  A 中文题 + 整句日文      ⇒ mismatch（历史事故原样复现）
  B 中文题 + 韩文          ⇒ mismatch
  C 中文题 + 中文答案      ⇒ 不误判
  D 中文题 + 中文含日文专名 ⇒ 不误判（引用不算主导）
  E 英文题 + 英文答案      ⇒ 不误判（非中文题不检查）
  F guard 真把 answer_ready 打掉 + 留痕 + 证据带读数
  G 变异体：阈值调成不可达 ⇒ A 必须不再判红（证明阈值真参与判定，不是恒绿）
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2 import answer_hygiene as hy  # noqa: E402

BAD_JA = ("404 Not Found HTTP の404 Not Found はクライアントエラーレスポンス"
          "ステータスコードで、サーバーがリクエストされたリソースを見つける"
          "ことができないことを示します")


def main() -> int:
    checks = []

    def ck(name, cond, detail=""):
        checks.append((bool(cond), name, detail))

    # A：历史事故原样
    a = hy.language_audit("HTTP 404 状态码表示什么？", BAD_JA)
    ck("A 中文题+整句日文 ⇒ mismatch", not a["ok"] and len(a["mismatch"]) == 1,
       "kana=%d ratio=%s" % (a["answer_script"]["kana"], a["kana_ratio"]))

    # B：韩文
    b = hy.language_audit("HTTP 404 状态码表示什么？",
                          "HTTP 404는 서버가 요청한 리소스를 찾을 수 없음을 나타냅니다")
    ck("B 中文题+韩文 ⇒ mismatch", not b["ok"],
       "hangul=%d" % b["answer_script"]["hangul"])

    # C：正常中文
    c = hy.language_audit("HTTP 404 状态码表示什么？",
                          "HTTP 404 表示服务器找不到请求的资源，属于客户端错误状态码。")
    ck("C 中文题+中文答案 ⇒ 不误判", c["ok"], str(c["mismatch"]))

    # D：中文含日文专名（引用，不算主导）
    d = hy.language_audit("什么是动画？", "动画（アニメ）指以逐帧方式制作的影像作品。")
    ck("D 中文含日文专名 ⇒ 不误判", d["ok"], "kana=%d" % d["answer_script"]["kana"])

    # E：英文题不检查
    e = hy.language_audit("What does HTTP 404 mean?",
                          "404 Not Found indicates the requested resource is missing.")
    ck("E 英文题 ⇒ 不检查语言", e["ok"] and e["question_lang"] == "other",
       e["question_lang"])

    # F：guard 真打掉 ready + 留痕
    packed = {"question": "HTTP 404 状态码表示什么？",
              "decision_trace": {"answer_ready": True}}
    rep = hy.guard(packed, BAD_JA)
    dt = packed["decision_trace"]
    ck("F guard 打掉 answer_ready",
       dt.get("answer_ready") is False and dt.get("raw_answer_ready"))
    ck("F2 guard 留痕原因", "语言" in str(dt.get("answer_ready_reason") or ""),
       str(dt.get("answer_ready_reason"))[:60])
    ck("F3 证据含 language 读数", (rep.get("language") or {}).get("ok") is False)

    # G：变异体 —— 阈值调高到不可达，A 必须不再判红
    old = hy._LANG_KANA_MIN
    try:
        hy._LANG_KANA_MIN = 10 ** 6
        g = hy.language_audit("HTTP 404 状态码表示什么？", BAD_JA)
    finally:
        hy._LANG_KANA_MIN = old
    ck("G 变异体：阈值调死 ⇒ A 不再判红（判据非恒绿）", g["ok"] is True)

    fail = [x for x in checks if not x[0]]
    for ok, name, detail in checks:
        print(("PASS " if ok else "FAIL ") + name
              + (("  [" + detail + "]") if detail and not ok else ""))
    print("answer_hygiene 语言守卫：%d/%d" % (len(checks) - len(fail), len(checks)))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
