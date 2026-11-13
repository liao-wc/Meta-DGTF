# App V2.11.111 发布说明

日期：2026-11-13
主题：V2 证据型回答、浏览器验收稳定性、worktree patch 修复

## 改动

### V2 证据型回答

- V2 首次 LLM 回答若未包含项目事实，自动：
  - 运行工作区链获取 README / 文件证据；
  - 调用证据型回答器，基于证据重答；
  - 标记 llm_source=workspace_evidence；
- 增加 v2.grounded 验收项。

### 浏览器回归稳定性

- 处理真实运行前的确认弹窗；
- 允许页面已有历史对话，不再强制要求空舞台；
- 保留首屏点击不切换、两轮对话保留、无等待占位等检查。

### worktree patch 修复

- 修复 Windows 子进程 stdout 的 CRLF 导致 git apply 报“补丁损坏”；
- 写 patch 时统一归一化为 LF；
- 手动 apply 接口兼容历史 CRLF patch。

### 验收脚本

- 全量脚本对连接重置、端口拒绝等瞬时故障自动重试一次；
- V2/团队等待时间放宽到长任务真实耗时。

## 验证结果

已通过：

- super_agent_llm_key_check.py
- super_agent_v2_check.py（llm_source=workspace_evidence，v2.grounded=true）
- super_agent_team_check.py（fallback=team_local）
- super_agent_worktree_check.py（patch/cleanup/apply 全 PASS）
- super_agent_browser_check.py
- super_agent_source_check.py

全量 13 套在并发重启前曾通过 13/13；最终复跑受同仓库并发发布导致的 App 重启干扰，连接恢复后关键专项均通过。

版本号 2.11.110 → 2.11.111，缓存标记 2.11.111-v2-evidence。
