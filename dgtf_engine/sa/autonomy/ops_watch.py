# -*- coding: utf-8 -*-
"""维护任务新鲜度守望（2026-11-30 由 ops 交接给 SA 总守护）。

只读：检查六个维护动作最近一次落盘的日志时间（``tmp/*.log`` / ``logs/*.log``），
判断「该跑的东西最近到底跑没跑」。不启动、不修改任何计划任务 ——
符合 guard 的边界：「只管健康与安全重启，不做策略决策、不静默改代码」。

阈值留了余量（每日任务按 30h、30 分钟任务按 90min、周任务按 8 天），
避免机器休眠/补跑造成误报；返回的 issues 由 guard.supervise 转成告警
（6 小时去重），并写进 guard.json 的 ``ops_watch`` 字段供审计。
"""
from __future__ import annotations

import time
from pathlib import Path

# (名字, 日志相对路径, 最大允许间隔秒, 说明)
WATCH = (
    ("BrowserE2E", "logs/browser_e2e_scheduled.log", 30 * 3600,
     "每日 09:00 浏览器 E2E"),
    ("CleanC_Temp", "tmp/cleanup_c_temp.log", 30 * 3600,
     "每日 03:00 C 盘 Temp 清理"),
    ("CleanOrphans", "tmp/cleanup_orphan_browsers.log", 90 * 60,
     "每 30 分钟浏览器孤儿清理"),
    ("EmGC", "tmp/eml_gc.log", 8 * 86400,
     "每周日 04:00 EML 热记忆归档"),
    ("CleanEditBaks", "tmp/cleanup_edit_backups.log", 8 * 86400,
     "每周日 04:30 发布前快照清理"),
    ("Backup", "logs/backup_scheduled.log", 30 * 3600,
     "每日 03:30 加密备份 + 校验"),
)


def _human(seconds) -> str:
    try:
        s = float(seconds)
    except (TypeError, ValueError):
        return "?"
    if s < 3600:
        return "%.0f 分钟" % (s / 60.0)
    if s < 86400:
        return "%.1f 小时" % (s / 3600.0)
    return "%.1f 天" % (s / 86400.0)


def collect(root=".") -> dict:
    """返回 {ok, checked_at, rows, issues}；issues 为空即全部按计划落盘。"""
    r = Path(root).resolve()
    now = time.time()
    issues, rows = [], []
    for name, rel, max_age, desc in WATCH:
        p = r / rel
        try:
            age = now - p.stat().st_mtime
        except OSError:
            rows.append({"name": name, "rel": rel, "age_s": None,
                         "fresh": False, "desc": desc})
            issues.append({"kind": "missing_log", "name": name,
                           "detail": "%s 从未落日志（%s）" % (desc, rel)})
            continue
        fresh = age <= float(max_age)
        rows.append({"name": name, "rel": rel, "age_s": round(age),
                     "fresh": fresh, "desc": desc})
        if not fresh:
            issues.append({
                "kind": "stale", "name": name,
                "detail": "%s 已 %s 没跑（阈值 %s，日志 %s）"
                          % (desc, _human(age), _human(max_age), rel)})
    return {"ok": not issues, "checked_at": now, "rows": rows,
            "issues": issues}
