# Super Agent 历史任务查看与回到最新

时间：2026-11-12 18:24 CST

## 新增

- 最近任务行可点击；
- 点击后统一输出区显示该历史任务的完整答案；
- 元信息标记「历史 ·」；
- 出现「最新」按钮，可一键回到最新任务；
- 选中行高亮。

## 实机验证

    历史任务数：5
    点击第 2 条：selected=1，latest 按钮出现
    统一输出切换为历史任务答案
    点击最新：selected=0，latest 按钮隐藏，恢复最新输出

截图：docs/ui_super_agent_history_pinned_20261112.png

## 门禁

app_version_check：PASS
app_full_check：PASS
file_integrity_check：bad=0