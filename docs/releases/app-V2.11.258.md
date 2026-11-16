# App V2.11.258 发布说明

日期：2026-11-16
主题：任务入口合并（一套调度器 / 一个执行单元 / 一个观测面）

## 背景

App 里有 5 套"任务/自主"概念并存：goal、mission 队列、task_queue、closed_loop、autonomous-stream，
再加上 2.11.256 的自主循环。入口分散在配置页三段与首屏，同一个"让它自己跑"的动作有四种点法。

## 本版修改

- 删掉配置页「目标」段的 **开始执行目标 / 暂停 / 恢复 / 暂停切换** 四个按钮
  （执行入口统一到 Agent 面板的「自主任务」卡片）；
- 删掉配置页「自主任务」段的输入框与"自主执行"按钮，该段更名为 **「任务记录（只读）」**，
  只保留执行器状态与历史列表；
- 新增 `#dgtf-agent-goal-goto`：从配置页一键跳到自主任务卡片；
- **目标内容编辑/删除、预算设置、goal / mission / queue 的 API 全部保留** —— 先收入口，不动接口。

## 原则

先收入口、不动 API：旧接口继续可用，不打断任何未知调用方；等新路径稳定、调用计数归零后，
再按证据删接口。审计表与剩余三步见 `docs/super_agent_task_consolidation.md`。

## 验证

- `node --check dgtf_app/static/app.js` 通过；
- 页面已不含 `dgtf-agent-goal-run` / `dgtf-agent-mission-goal`；
- 无头 Edge 渲染：配置摘要与自主任务卡片照常工作；
- `fast_gate` 32/0。
