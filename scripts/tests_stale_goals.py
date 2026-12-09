# -*- coding: utf-8 -*-
"""判据：stale_goals 检测逻辑（注入上下文，纯函数，零外部依赖）。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import importlib.util
spec = importlib.util.spec_from_file_location(
    "stale_goals", ROOT / "dgtf_engine" / "sa" / "stale_goals.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:160] if detail else ""))
    if not cond:
        FAILED.append(name)


class FakeCtx:
    def __init__(self, files=(), dirty=50, app_alive=True):
        self.files = set(files)
        self._dirty = dirty
        self._app = app_alive

    def file_exists(self, rel):
        return rel in self.files

    def dirty_count(self):
        return self._dirty

    def app_alive(self):
        return self._app


G1 = {"id": "g1", "status": "pending", "title": "将工作区脏状态收敛为按主题分组的可审计提交",
      "objective": "对当前 30+ 个已修改文件按主题分组",
      "success_criteria": ["生成 docs/reports/dirty_commit_plan_latest.json"]}
G2 = {"id": "g2", "status": "pending", "title": "建立 App 服务与依赖健康的一键回归验收脚本",
      "objective": "整合依赖健康核验",
      "success_criteria": ["产出 docs/reports/app_health_regression_latest.json",
                           "dgtf_app/README.md 中新增运行命令"]}
G3 = {"id": "g3", "verdict": "done", "status": "done", "title": "完成的事项"}


def main():
    # 1) 产物路径提取
    p1 = M.artifact_paths(G1)
    check("提取单个产物路径", p1 == ["docs/reports/dirty_commit_plan_latest.json"], str(p1))
    p2 = M.artifact_paths(G2)
    check("提取多个产物路径且去重", len(p2) == 2, str(p2))
    check("产物路径保序",
          p2[0] == "docs/reports/app_health_regression_latest.json", str(p2))

    # 2) 前提信号
    check("识别脏状态前提", "dirty_workspace" in M.premise_signals(G1),
          str(M.premise_signals(G1)))
    check("非脏目标无该前提", "dirty_workspace" not in M.premise_signals(G2))

    # 3) 判定：前提失效（脏文件个位数）+ 产物缺失
    r = M.evaluate(G1, FakeCtx(files=set(), dirty=1))
    check("前提失效判 premise_dead", r["verdict"] == "premise_dead", str(r))
    check("带脏文件数证据", "dirty_workspace:1" in r["reason"], str(r["reason"]))

    # 4) 前提仍成立（30+ 脏）→ pending
    r = M.evaluate(G1, FakeCtx(files=set(), dirty=35))
    check("30+ 脏文件判 pending", r["verdict"] == "pending", str(r))

    # 5) 产物齐 → done（即使前提信号存在，产物最硬）
    r = M.evaluate(G1, FakeCtx(
        files={"docs/reports/dirty_commit_plan_latest.json"}, dirty=35))
    check("产物齐全判 done", r["verdict"] == "done", str(r))

    # 6) 部分产物 → 不算 done
    r = M.evaluate(G2, FakeCtx(
        files={"docs/reports/app_health_regression_latest.json"}, dirty=35))
    check("部分产物不判 done", r["verdict"] == "pending", str(r))
    check("missing 列全缺项", "dgtf_app/README.md" in r["missing"], str(r["missing"]))

    # 7) scan 只看 pending
    all_goals = [G1, G2, G3]
    out = M.scan(all_goals, FakeCtx(files=set(), dirty=1))
    check("scan 跳过非 pending", len(out["rows"]) == 2, str(len(out["rows"])))
    check("scan 汇总计数", out["counts"].get("premise_dead") == 1
          and out["counts"].get("pending") == 1, str(out["counts"]))
    check("scan stale 列表", len(out["stale"]) == 1
          and out["stale"][0]["id"] == "g1", str(out["stale"]))

    # 8) 边界：无产物信号的目标不误判
    plain = {"id": "p", "status": "pending", "title": "做个调研"}
    r = M.evaluate(plain, FakeCtx(files=set(), dirty=1))
    check("无产物信号不误判 stale", r["verdict"] == "pending", str(r))
    check("标注 no_artifact_signal", r["reason"] == "no_artifact_signal", str(r["reason"]))

    # 8b) ★ 误伤边界：标题提到「App 服务」但不要求恢复的目标，不能判 premise_dead
    health_goal = {"id": "h", "status": "pending",
                   "title": "建立 App 服务与依赖健康的一键回归验收脚本",
                   "success_criteria": ["产出 docs/reports/app_health.json"]}
    r = M.evaluate(health_goal, FakeCtx(files=set(), dirty=1))
    check("App 服务类目标不误判前提失效", r["verdict"] == "pending", str(r))
    check("前提信号为空", M.premise_signals(health_goal) == [],
          str(M.premise_signals(health_goal)))

    # 9) 真实 goals 只读扫描（用注入 ctx，不碰真实 git/文件）
    import json
    goals = json.loads((ROOT / "dgtf_memory" / "autonomy" / "goals.json")
                       .read_text(encoding="utf-8")).get("goals", [])
    real = M.scan(goals, FakeCtx(files=set(), dirty=1))
    check("真实 goals 扫描出 3 pending", len(real["rows"]) == 3,
          str(real["counts"]))
    check("真实扫描识别 g-d120b2c11a71 前提失效",
          any(r["id"] == "g-d120b2c11a71" and r["verdict"] == "premise_dead"
              for r in real["rows"]),
          str([(r["id"], r["verdict"]) for r in real["rows"]]))

    print("\nTOTAL %d · FAIL %d" % (17, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
