# App V2.11.112 发布说明

日期：2026-11-13
主题：访问口令重启后失效修复 + 验收稳定性

## 访问口令持久化

- 服务启动生成默认随机口令后，写入：
  dgtf_memory/.access_token
- GUI、show_access_url.ps1、自动化脚本重启后仍能读取新口令；
- 修复重启后 .access_token 与进程内存口令不一致导致全部接口 401 的生产问题。

## V2 / worktree / 团队验收稳定性

- V2 未命中项目事实时使用工作区证据重答，标记 llm_source=workspace_evidence；
- 新增 v2.grounded；
- worktree patch 统一 LF，修复 git apply 补丁损坏；
- worktree 验收等待 merge.json 完成重写，消除竞态；
- 浏览器验收自动接受真实运行确认弹窗，并兼容已有历史对话；
- 全量脚本对连接重置/端口拒绝自动重试；
- 团队/V2 验收等待时间覆盖真实长任务。

## 验证结果

- super_agent_worktree_check.py：PASS（patch/cleanup/apply）
- super_agent_v2_check.py：PASS（workspace_evidence + grounded）
- super_agent_browser_check.py：PASS
- super_agent_llm_key_check.py：PASS
- super_agent_source_check.py：PASS
- 团队/V2 在独立复测中 PASS；全量 13 套曾出现并发发布重启干扰，已加入瞬时故障重试。

版本号 2.11.111 → 2.11.112，缓存标记 2.11.112-access-token。
