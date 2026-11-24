# -*- coding: utf-8 -*-
"""判据：签核请求必须按「内容指纹」去重，否则同题同答每跑一次就堆一个待签核。

背景（2026-11-24）：docs/human_signoff_pending 堆了 90 个请求，前 5 个问题占 58%。
根因是 answer_sha 含 run_id —— 同题同答每跑一次指纹就变，没有任何去重入口。
修法见 dgtf_v2/human_signoff.py 的 content_sha。

构造性判据（临时目录，不碰真实 docs/）：
  D1 同内容第二次请求 ⇒ skipped=already_pending，且不新增文件
  D2 同内容已在 signed(solved) ⇒ skipped=already_signed，且不落 pending
  D3 signed 但 label=rejected ⇒ 不豁免，仍要落 pending（上次被否就该重审）
  D4 内容不同 ⇒ 正常落 pending
  D5 有牙自检：把 content_sha 换成含 run_id 的旧口径 ⇒ D1 必须不成立
"""
from __future__ import annotations

import importlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))

P, F = [], []


def ck(n, ok, info=""):
    (P if ok else F).append(n)
    print(("PASS " if ok else "FAIL ") + n + (" :: " + str(info) if info and not ok else ""))


def _pack(rid, q, ans, contract=True):
    asum = {"answer": ans, "answer_ready": False, "answer_quality": "unverified"}
    if contract:
        asum["answer_contract"] = {"tension": "t", "residual_risk": "r", "falsifier": "f"}
    return {"id": rid, "question": q, "answer_summary": asum}


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="dgtf_signoff_dedup_"))
    pend = tmp / "pending"
    sign = tmp / "signed"
    pend.mkdir()
    sign.mkdir()

    hs = importlib.import_module("dgtf_v2.human_signoff")

    Q = "同题同答是否只请求一次签核？"
    A1 = "这是同一份答案正文，长度足够用于指纹。" * 3

    # ── D1 同内容第二次 ⇒ already_pending，且不新增文件 ──
    r1 = hs.make_request(_pack("run_a", Q, A1), pending_dir=pend,
                         persist=True, signed_dir=sign)
    ck("D1a 首次请求正常落盘", not r1.get("skipped") and len(list(pend.glob("*.json"))) == 1,
       "skipped=%s files=%d" % (r1.get("skipped"), len(list(pend.glob("*.json")))))
    r2 = hs.make_request(_pack("run_b", Q, A1), pending_dir=pend,
                         persist=True, signed_dir=sign)
    n_after = len(list(pend.glob("*.json")))
    ck("D1b 同内容第二次 ⇒ already_pending", r2.get("skipped") == "already_pending",
       "skipped=%s" % r2.get("skipped"))
    ck("D1c 不重复落盘", n_after == 1, "files=%d" % n_after)
    ck("D1d 指向已存在的 run_id", r2.get("existing_run_id") == "run_a",
       "existing=%s" % r2.get("existing_run_id"))

    # ── D2 已签 solved ⇒ already_signed ──
    for f in pend.glob("*.json"):
        f.unlink()
    (sign / "run_s1.json").write_text(json.dumps({
        "run_id": "run_s1", "question": Q,
        "answer_excerpt": A1[:800],
        "label": "solved", "status": "signed",
    }, ensure_ascii=False), encoding="utf-8")
    r3 = hs.make_request(_pack("run_c", Q, A1), pending_dir=pend,
                         persist=True, signed_dir=sign)
    ck("D2a 已签 solved ⇒ 不再请求", r3.get("skipped") == "already_signed",
       "skipped=%s" % r3.get("skipped"))
    ck("D2b 不落 pending", len(list(pend.glob("*.json"))) == 0,
       "files=%d" % len(list(pend.glob("*.json"))))

    # ── D3 已签 rejected ⇒ 不豁免 ──
    (sign / "run_s1.json").write_text(json.dumps({
        "run_id": "run_s1", "question": Q,
        "answer_excerpt": A1[:800],
        "label": "rejected", "status": "signed",
    }, ensure_ascii=False), encoding="utf-8")
    # 目录 mtime 未变（改写同名文件），清缓存以照实反映
    hs._IDX_CACHE.clear()
    r4 = hs.make_request(_pack("run_d", Q, A1), pending_dir=pend,
                         persist=True, signed_dir=sign)
    ck("D3a 已签 rejected ⇒ 仍要重新请求", not r4.get("skipped"),
       "skipped=%s" % r4.get("skipped"))
    ck("D3b 确实落盘", len(list(pend.glob("*.json"))) == 1,
       "files=%d" % len(list(pend.glob("*.json"))))

    # ── D4 内容不同 ⇒ 正常落盘，但同题旧版必须收敛 ──
    r5 = hs.make_request(_pack("run_e", Q, "完全不同的另一份答案正文。" * 5),
                         pending_dir=pend, persist=True, signed_dir=sign)
    ck("D4 内容不同 ⇒ 正常落盘", not r5.get("skipped"), "skipped=%s" % r5.get("skipped"))
    # 此时 pending 里理论上有 run_d(D3) + run_e(D4) 两条同问题
    pend_files = list(pend.glob("*.json"))
    sup_files = list((pend / "superseded").glob("*.json")) if (pend / "superseded").is_dir() else []
    ck("D6a 同题只保留最新一条待签", len(pend_files) == 1,
       "pending=%s" % [f.name for f in pend_files])
    ck("D6b 旧版本移入 superseded 留痕而不是删除", len(sup_files) >= 1,
       "superseded=%s" % [f.name for f in sup_files])
    ck("D6c 保留的是最新那条", any("run_e" in f.name for f in pend_files),
       "pending=%s" % [f.name for f in pend_files])

    # ── D5 有牙自检：把指纹换成「每次调用都不同」（等价于含 run_id 的旧口径），
    #        D1b 的去重必须失效 —— 否则说明这些判据根本没咬住真实缺陷。
    _orig_sha = hs._content_sha
    _seq = [0]

    def _unstable_sha(question, excerpt):
        _seq[0] += 1
        return "unstable_%d" % _seq[0]

    try:
        for f in pend.glob("*.json"):
            f.unlink()
        hs._content_sha = _unstable_sha
        hs._IDX_CACHE.clear()
        hs.make_request(_pack("run_m1", Q, A1), pending_dir=pend,
                        persist=True, signed_dir=sign)
        r_mut = hs.make_request(_pack("run_m2", Q, A1), pending_dir=pend,
                                persist=True, signed_dir=sign)
    finally:
        hs._content_sha = _orig_sha
        hs._IDX_CACHE.clear()
    ck("D5 变异体：指纹每次不同 ⇒ 去重必须失效（D1b 会变红）",
       not r_mut.get("skipped"), "变异下 skipped=%s（若为空才说明去重依赖指纹稳定性）"
       % r_mut.get("skipped"))
    ck("D5b 恢复真实指纹后同内容仍稳定",
       _orig_sha(Q, A1) == _orig_sha(Q, A1))

    print("\nTOTAL %d FAIL %d" % (len(F), 0 if not F else len(F)))
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 1 if F else 0


if __name__ == "__main__":
    raise SystemExit(main())
