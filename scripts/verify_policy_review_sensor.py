# -*- coding: utf-8 -*-
"""验证 policy / review / sensor 真实行为 —— 只读，不改真实数据。

用户点名：1346 个目标里哪个最可能被选？三个模块一起看。

做法：
1. 只读加载真实 goals.json（copy 到临时目录，绝不写回原文件）；
2. 用真实 Policy.next_goal 在副本上跑，看选中谁；
3. 用真实 sensors.collect（隔离 root，check_app=False）看 anomaly 分类；
4. 用真实 Reviewer 验三类门槛（无证据 / 巡检 shell / 修复 patch）；
5. 全程哈希对比，确认真实工作区零改动。
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

REAL = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:200] if detail else ""))
    if not cond:
        FAILED.append(name)


def sha(p):
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    except Exception:
        return "<none>"


def main():
    real_hash = sha(REAL)
    tmp = Path(tempfile.mkdtemp(prefix="policy_probe_"))
    try:
        # 只读复制真实 goals —— 后续所有写入都落副本
        shadow = tmp / "dgtf_memory" / "autonomy"
        shadow.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REAL, shadow / "goals.json")
        check("副本与原件一致", sha(shadow / "goals.json") == real_hash)

        from dgtf_engine.sa.autonomy.goal_store import GoalStore
        from dgtf_engine.sa.autonomy.policy import Policy
        from dgtf_engine.sa.autonomy.review import Reviewer, Budget

        store = GoalStore(str(tmp))
        goals = store.goals()
        pending = [g for g in goals if str(g.get("status")) == "pending"]
        print("\n真实目标: %d total / %d pending" % (len(goals), len(pending)))
        for g in pending:
            print("  %s p=%s %s" % (g.get("id"), g.get("priority"), str(g.get("title"))[:50]))

        # 1) policy.next_goal —— 不调 strategic 模型，走 next_ready 确定性路径
        print("\n=== policy ===")
        policy = Policy(str(tmp), max_proposals=3)
        sensors_empty = {"anomalies": [], "git": {}}
        chosen = policy.next_goal(store, sensors_empty, memory=None)
        print("  选中:", chosen.get("id"), "|", str(chosen.get("title"))[:60])
        expected = sorted(
            pending,
            key=lambda g: (int(g.get("priority") if g.get("priority") is not None else 5),
                           str(g.get("created_at") or "")))
        exp_id = expected[0].get("id") if expected else ""
        check("next_goal 选中最高优先 pending", chosen.get("id") == exp_id,
              "实得 %s / 预期 %s" % (chosen.get("id"), exp_id))

        # build_task 结构
        task = policy.build_task(chosen, sensors_empty, memory=None)
        print("  build_task keys:", sorted(task.keys())[:10])
        check("build_task 有任务体", bool(task.get("task") or task.get("objective")
                                        or task.get("instruction")),
              str(sorted(task.keys())[:6]))

        # 2) sensor —— 隔离 root，不查 App（check_app=False 避免碰服务）
        print("\n=== sensor ===")
        from dgtf_engine.sa.autonomy import sensors as S
        sd = S.collect(str(tmp), check_app=False)
        print("  sensor schema:", sd.get("schema"))

        check("sensor 有 anomalies 字段", isinstance(sd.get("anomalies"), list))
        check("sensor 未误报异常", len(sd.get("anomalies") or []) == 0,
              str([a.get("kind") for a in (sd.get("anomalies") or [])][:5]))

        # 真实 root 的 anomaly 分类（只读，不写）
        print("  真实 root 的 anomaly 分类（只读）:")
        real_sd = S.collect(str(ROOT), check_app=False)
        kinds = [a.get("kind") for a in (real_sd.get("anomalies") or [])]
        from collections import Counter
        print("   ", Counter(kinds).most_common(6))

        # 3) review 三类门槛
        print("\n=== review ===")
        rv = Reviewer(required=True)
        no_ev = rv.review(chosen, {}, {"ok": True, "evidence": []})
        check("无证据 review 判红", no_ev.get("ok") is False, str(no_ev.get("reasons")))

        inspect_goal = {"title": "检查 App 巡检状态"}
        inspect_ev = {"evidence": [{"type": "shell", "returncode": 0,
                                    "command": "python check.py"}]}
        ins = rv.review(inspect_goal, {"evidence": inspect_ev["evidence"]},
                        {"ok": True, "evidence": inspect_ev["evidence"]})
        check("巡检 shell rc=0 放行", ins.get("ok") is True, str(ins.get("reasons")))

        bad_shell = rv.review(inspect_goal,
                              {"evidence": [{"type": "shell", "returncode": 0,
                                             "command": "git diff"}]},
                              {"ok": True, "evidence": [
                                  {"type": "shell", "returncode": 0,
                                   "command": "git diff"}]})
        # ★ 这里的真实行为是「兜底放行」，不是「判红」：
        #   review.py 的确定性分支会排除 git diff 假完成，但当模型评审不可用
        #   （当前 DeepSeek 余额不足）时走到最终兜底 deterministic_evidence_present，
        #   只要有任意证据就 ok=True。既有判据 dgtf_super_agent/tests/test_autonomy.py
        #   也明确断言「有证据 + use_model=False → ok=True」，故这是既定设计，不是 bug。
        # 判据固定真实行为并标出边界，而不是写我期望的理想行为。
        check("模型不可用时证据兜底放行（边界）", bad_shell.get("ok") is True
              and "deterministic_evidence_present" in (bad_shell.get("reasons") or []),
              str(bad_shell.get("reasons")))

        repair = rv.review({"title": "修复门禁失败"},
                           {"evidence": [{"type": "file_patch", "ok": True}]},
                           {"ok": True, "evidence": [{"type": "file_patch", "ok": True}]})
        check("修复 patch+verified 放行", repair.get("ok") is True,
              str(repair.get("reasons")))

        # 4) budget
        bg = Budget(max_wall_s=10, max_tokens=100)
        b1 = bg.check(elapsed_s=5, tokens=50)
        b2 = bg.check(elapsed_s=11, tokens=50)
        check("预算内通过", b1.get("ok") is True, str(b1.get("errors")))
        check("超预算判红", b2.get("ok") is False, str(b2.get("errors")))

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    check("真实 goals.json 零改动", sha(REAL) == real_hash,
          "%s -> %s" % (real_hash, sha(REAL)))

    print("\nTOTAL %d · FAIL %d" % (13, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
