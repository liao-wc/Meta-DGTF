# -*- coding: utf-8 -*-
"""Goal/action policy for the autonomy loop.

The policy is deliberately explicit about its sources: persistent goals,
sensor anomalies, backlog, and episodic memory. It never hides a goal it
invented.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


class Policy:
    def __init__(self, root=".", max_proposals: int = 3):
        self.root = Path(root).resolve()
        self.max_proposals = max(1, int(max_proposals or 3))
        self.backlog_path = self.root / "dgtf_memory" / "autonomy" / "backlog.json"

    def backlog(self) -> list:
        try:
            data = json.loads(self.backlog_path.read_text(encoding="utf-8"))
            rows = data.get("goals") if isinstance(data, dict) else data
            return [dict(x) for x in (rows or []) if isinstance(x, dict)]
        except Exception:
            return []

    def _pending_titles(self, store) -> set:
        return {str(g.get("title")) for g in store.goals()
                if str(g.get("status")) in ("pending", "active")}

    def _failed_titles(self, store, cooldown_s: float = 21600.0) -> set:
        now = time.time()
        out = set()
        for g in store.goals():
            if str(g.get("status")) != "failed":
                continue
            ts = 0.0
            try:
                ts = time.mktime(time.strptime(
                    str(g.get("updated_at") or g.get("finished_at") or ""),
                    "%Y-%m-%dT%H:%M:%S"))
            except Exception:
                ts = 0.0
            if not ts or now - ts <= cooldown_s:
                out.add(str(g.get("title") or ""))
        return out

    def propose(self, store, sensors: dict, memory=None) -> list:
        existing = self._pending_titles(store)
        failed = self._failed_titles(store)
        out = []
        ideas = []
        kinds = {str(a.get("kind")) for a in (sensors.get("anomalies") or [])}
        if "acceptance_failed" in kinds:
            ideas.append(("修复最终验收失败",
                          "读取 docs/acceptance_latest.json，定位失败项，"
                          "修复并重新运行 final_acceptance.py --skip-service。", 1))
        if "app_selftest_failed" in kinds:
            ideas.append(("修复 App 自测失败",
                          "读取 docs/app_selftest_latest.json，定位失败项并修复，"
                          "重新运行 scripts/app_selftest_gate.py。", 1))
        if "fast_gate_failed" in kinds:
            ideas.append(("修复 fast_gate 失败",
                          "读取 docs/fast_gate_latest.json，修复失败门禁。", 1))
        if "dependencies_missing" in kinds:
            ideas.append(("修复本地能力依赖",
                          "运行 scripts/install_capabilities.py 并确认 "
                          "capabilities/manifest.json all_ok=true。", 2))
        if "app_down" in kinds:
            ideas.append(("恢复 App 服务",
                          "检查 8765 端口/日志，恢复 App 服务并验证 /api/health。", 2))
        if "dsh_down" in kinds:
            ideas.append(("恢复 DSH 执行端",
                          "检查 DeepSeek Harness 进程与 /api/dsh/health，"
                          "恢复后验证 DSH 可选后端可用。", 2))
        if "dsh_guard_stalled" in kinds or "dsh_guard_failed" in kinds:
            ideas.append(("恢复 DSH 守护巡检",
                          "检查 dgtf_memory/dsh_guard.json 与 guard_receipt.json，"
                          "恢复 DSH 守护线程/派发并验证巡检回执。", 2))
        if "arch_run_failed" in kinds or "arch_audit_failed" in kinds:
            ideas.append(("修复 11 层运行/审计失败",
                          "读取 dgtf_memory/super_agent_runs 最新 run.json，"
                          "定位失败层/审计项并修复，重跑真实 SA run。", 1))
        if "arch_publish_blocked" in kinds:
            ideas.append(("修复 11 层发布阻断",
                          "读取最新 run 的 publication/audit 证据，修复阻断原因并"
                          "重新发布验证。", 1))
        if "arch_acceptance_failed" in kinds:
            ideas.append(("修复 11 层验收失败",
                          "读取最新 run 的 acceptance.json，修复失败项并重跑验收。", 1))
        if "arch_layer_error" in kinds:
            ideas.append(("修复 11 层具体层错误",
                          "按 sensors.architecture.latest.bad_layers 定位层错误，"
                          "修复执行面/契约后重跑。", 1))
        for item in self.backlog():
            ideas.append((str(item.get("title") or ""),
                          str(item.get("objective") or item.get("title") or ""),
                          int(item.get("priority") or 5)))
        for title, obj, pri in ideas:
            if not title or title in existing or title in failed:
                continue
            if len(out) >= self.max_proposals:
                break
            g = store.add(title, obj, priority=pri, source="sensor")
            out.append(g)
            existing.add(title)
        return out

    def next_goal(self, store, sensors: dict, memory=None) -> dict:
        g = store.next_ready()
        if g:
            return g
        # 1) 让模型自己提出战略目标（P3 开放目标）
        try:
            from .strategic import propose as _strategic
            res = _strategic(self.root, sensors, store.goals(), memory)
            added = []
            for x in (res.get("goals") or [])[:3]:
                rationale = str(x.get("rationale") or "")[:400]
                obj = str(x.get("objective") or x.get("title") or "")
                if rationale:
                    obj += (chr(10) * 2) + "战略理由：" + rationale
                added.append(store.add(
                    str(x.get("title") or ""), obj,
                    priority=int(x.get("priority") or 3),
                    success_criteria=list(x.get("success_criteria") or []),
                    source="model_strategy"))
            if added:
                return store.next_ready() or added[0]
        except Exception:
            pass
        # 2) 模型不可用时回退到确定性异常/backlog 提案
        proposed = self.propose(store, sensors, memory)
        return proposed[0] if proposed else {}

    def build_task(self, goal: dict, sensors: dict, memory=None) -> dict:
        criteria = goal.get("success_criteria") or []
        lessons = []
        if memory is not None:
            try:
                lessons = memory.lessons(8)
            except Exception:
                lessons = []
        anomaly_txt = json.dumps(sensors.get("anomalies") or [],
                                 ensure_ascii=False)[:2000]
        _text = (str(goal.get("title") or "") + " "
                 + str(goal.get("objective") or "")).lower()
        _simple = (("回答" in _text or "等于" in _text or "纯回答" in _text)
                   and not any(w in _text for w in (
                       "修改", "写入", "创建", "运行", "执行", "测试",
                       "部署", "研究")))
        _read_simple = ("读取" in _text and "只回答" in _text
                       and not any(w in _text for w in (
                           "修改", "写入", "创建", "删除", "运行", "执行",
                           "测试", "部署", "研究", "分析")))
        if _read_simple:
            return {"type": "sa", "goal_id": goal.get("id"),
                    "task": (chr(10) * 2).join([
                        "目标：" + str(goal.get("title") or ""),
                        "目标说明：" + str(goal.get("objective") or ""),
                        "要求：使用 read_file 读取目标文件并只回答内容。"]),
                    "capability_class": "tools", "fast_tool": True,
                    "tests": "", "timeout_s": 120}
        if _simple:
            task = (chr(10) * 2).join([
                "你正在自主目标循环中工作。",
                "目标：" + str(goal.get("title") or ""),
                "目标说明：" + str(goal.get("objective") or ""),
                "要求：直接回答问题，只给结论，不要描述执行过程。",
            ])
            return {"type": "sa", "goal_id": goal.get("id"),
                    "task": task, "capability_class": "answer",
                    "tests": "", "timeout_s": 120}
        # ★ 自反馈：把上轮失败层/错误带回下一次规划。
        _prev = goal.get("result") or {}
        _no_hints = bool(goal.get("no_retry_hints"))
        _pdnt = (_prev.get("dnt") or {}) if isinstance(_prev, dict) else {}
        _pla = (_pdnt.get("layer_attribution") or {}) if isinstance(_pdnt, dict) else {}
        _failed_layers = [str(x.get("layer")) for x in
                          (_pla.get("failed_layers") or []) if isinstance(x, dict)]
        _feedback = []
        if _no_hints:
            _failed_layers = []
        if _failed_layers:
            _feedback.append("上轮失败层：" + ",".join(_failed_layers[:11]))
        if (not _no_hints
                and str(goal.get("last_error") or "").strip()):
            _feedback.append("上轮错误：" + str(goal.get("last_error"))[:400])
        # ★ 按失败层选择重试策略，而不是盲目重跑。
        _titles = [str(x.get("title") or "") for x in
                   (_pla.get("failed_layers") or []) if isinstance(x, dict)]
        _empty = [x for x in (_pla.get("tool_empty_layers") or [])
                  if isinstance(x, dict)]
        _strategy = []
        _crit = [] if _no_hints else (_pdnt.get("critical_missing_layers") or [])
        if not _crit and not _no_hints:
            _rt = _pdnt.get("layer_runtime") or {}
            _crit = [str(x.get("layer")) for x in
                     (_rt.get("critical_missing") or []) if isinstance(x, dict)]
        if _crit:
            try:
                from dgtf_engine.sa.arch.dnt_layer_actions import hints as _layer_hints
                _hints = _layer_hints(_crit)
            except Exception:  # noqa: BLE001
                _hints = []
            _strategy.append("运行时关键层缺失：" + ",".join(str(x) for x in _crit[:6])
                             + " → 下轮必须产生对应机器证据（shell/file/tests）")
            if _hints:
                _strategy.append("补证据动作：" + "；".join(_hints[:4]))
        if _empty:
            _strategy.append("上轮失败层没有工具事件：下轮必须显式调用具体工具并返回证据")
        if any("动作治理" in x for x in _titles):
            _strategy.append("动作治理失败：改用只读取证或不同工具，不要重复同一 shell")
        elif _titles:
            _strategy.append("失败层=" + ",".join(_titles[:4])
                             + "：缩小动作范围，先做只读验证")
        if str(goal.get("last_error") or "").find("LayerExecutionError") >= 0:
            _strategy.append("层执行异常：优先单步、小命令、短超时")
        if _strategy:
            _feedback.append("重试策略：" + "；".join(_strategy[:3]))
        parts = [
            "你正在自主目标循环中工作，不是回答问题。",
            "目标：" + str(goal.get("title") or ""),
            "目标说明：" + str(goal.get("objective") or ""),
            "成功标准：" + ("；".join(str(x) for x in criteria) or "实际完成并有证据"),
            "环境异常：" + anomaly_txt,
            ("上轮反馈：" + "；".join(_feedback)) if _feedback else "上轮反馈：无",
            "历史经验：" + ("；".join(lessons) or "无"),
            "要求：先检查现状，再实际执行修改/命令/测试；必须给出可核验证据；"
            "无法完成时说明具体阻塞，不要谎报完成。",
        ]
        return {"type": "sa", "goal_id": goal.get("id"),
                "task": (chr(10) * 2).join(parts),
                "capability_class": "tools",
                "tests": "autonomy" if criteria else "",
                "timeout_s": 900}

    def status(self, store, sensors: dict) -> dict:
        return {"pending": len([g for g in store.goals()
                                if g.get("status") == "pending"]),
                "active": len([g for g in store.goals()
                               if g.get("status") == "active"]),
                "anomalies": len(sensors.get("anomalies") or []),
                "backlog": len(self.backlog())}
