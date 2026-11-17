# -*- coding: utf-8 -*-
"""Super Agent 输出格式统一判据：所有链的 run 都符合架构文档第五节契约。"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CONTRACT = ("id", "task", "mode", "created", "status", "ticket_stage",
            "owner", "final", "backend", "stop_reason", "attempts",
            "plan", "timeline", "dispatch_events", "arch",
            "finished_at", "elapsed_s")


def test_normalize_fills_all_contract_fields():
    """空 run 过规范化后必须含全部契约字段。"""
    src = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in tree.body
              if isinstance(n, ast.FunctionDef) and n.name == "_normalize_sa_run")
    # 抠出 setdefault 的键名 + 对 r[k] 的赋值键名（elapsed_s 用赋值而非 setdefault）
    keys = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr == "setdefault" and n.args \
                and isinstance(n.args[0], ast.Constant):
            keys.add(n.args[0].value)
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) \
                        and t.value.id == "r" and isinstance(t.slice, ast.Constant):
                    keys.add(t.slice.value)
    missing = [k for k in CONTRACT if k not in keys and k not in ("id", "task", "mode", "created")]
    # id/task/mode/created 由调用方提供；其余必须 setdefault 补齐
    assert not missing, "规范化缺字段：%s" % missing


def test_old_chain_wrapped():
    """旧链入口必须包装 impl，保证所有 return 都过规范化。"""
    src = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert "_super_agent_unified_run_impl" in fns, "旧链 impl 未拆出"
    wrapper = fns["_super_agent_unified_run"]
    calls = [n.func.id for n in ast.walk(wrapper)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
    assert "_super_agent_unified_run_impl" in calls, "wrapper 未调 impl"
    assert "_normalize_sa_run" in calls, "wrapper 未做规范化"


if __name__ == "__main__":
    test_normalize_fills_all_contract_fields()
    test_old_chain_wrapped()
    print("SA run contract: PASS")