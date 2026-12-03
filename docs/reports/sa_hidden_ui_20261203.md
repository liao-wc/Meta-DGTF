# SA 隐藏界面收口（2026-12-03）

## 背景

用户问“SA 还有哪些隐藏界面”。排查发现两类隐藏：

1. 三个配置页区块被 CSS 与 JS 双重隐藏（非白名单区块被搬进 display:none 容器）；
2. 若干独立页面只能直接输 URL（/chatbot、/long_task.html、/static/_accept.html、/static/index.v1.html）。

## 实测结论（隐藏区块可用）

- 临时恢复三块后真实浏览器渲染成功，并显示真实运行数据：
  - 调度台：队列、plan 进度、子会话、角色灯、统一输出；
  - 统一总控：自动调度/自检修复、汇聚过程、来源过滤；
  - 本地任务：并发上限、运行中任务。
- 后端接口实测 200：/api/super_agent/unified/status、/timeline、/api/agent/local/jobs。
- 关键坑：仅去掉 display:none 不够，initSuperAgentUnified() 只在页面加载时可见才启动轮询，
  恢复后需显式调用 pollSuperAgentUnified()。

## 隐藏区块清单（隐藏容器实测枚举 16 项）

    sa-memory-observe-sec / sa-console-sec / sa-unified-control-sec / sa-local-jobs-sec
    sa-architecture-sec / sa-autonomy-sec / sa-overview-sec / sa-sessions-sec / sa-goal-sec
    sa-executor-sec / sa-learning-sec / sa-dsh-actions-sec / sa-dgtf-sec / sa-tasks-sec
    sa-backend-status / dsh-health-banner

## 最终改动

- 运行观测并入 SA 可视化：新增分区「运行观测」，承载 4 个区块
  调度台 / 统一总控 / 本地任务 / 长任务；
  原来独立的「SA 运行」页与工具栏按钮已移除；
  app.js 的 startSaRunPolling() 在切到该分区时启动，每 3s 仅在该分区可见时轮询；
  默认「总览」分区下运行区块保持隐藏。
- 系统观测分区：3 个动态观测项（记忆 EML 观测 / 后端状态 / DSH 健康）
  从隐藏容器改挂到 SA 可视化「系统观测」；隐藏容器 #sa-ops-hidden 不再创建。
- 清理冗余：删除 9 个旧静态区块与 .sa-config-view-hidden 类；
  删除旧版工作台（index.v1.html / app.v1.js / style.v1.css）与验收台（_accept.html）；
  保留 Chatbot 与长任务两个独立页面，收进「工具与页面」分区（2 张卡片，新窗口打开）。
- 配置页保持 6 个可见配置区块。

## 验证结果

- 浏览器实测（真实浏览器 + 脚本驱动分区切换）：
  - 总览分区默认不显示运行区块（feedVis=false）；
  - 运行观测分区：feedH=650、gVis=true、errs=0；
  - 系统观测分区：slotKids=3；
  - 工具与页面分区：cards=2、iframes=0；
  - 配置页：boxH=1227、secs=6、ops=false、slotKids=3、errs=0。
- 单测：42 passed（engine mount / chat actions / backend impls）。
- 对话回归：基础 12/12 + 扩展 28/28 = 40/40（2.16.594 发布轮）。
- 发布：APP 2.16.595；health=[]、pending=0。

## 回滚方式

- 仅改 dgtf_app/static/{index.html,app.js}；git revert 对应提交即可。
- 删除的旧版页面/验收台如需恢复，可从 git 历史取回；后端接口与数据未改动。
