# 待发布变更

最后发布：App 2.10.31

## 待发布

- 自主任务多阶段拆解（先/再/然后/最后）
- 自主任务阶段进度持久化
- 失败重试跳过已完成阶段
- 最终 verify 阶段
- 多阶段结果合并
- 最终验收器（require_terms）
- 验收失败自动重跑
- 自动修复规划（replan step）
- 确定性算术修复
- 修复成功后二次 verify
- require_files 验收
- require_regex 验收
- require_file_contains 文件内容验收
- Mission 优先级调度
- Mission 领取锁
- 双 Worker 并行执行
- Mission Worker 动态扩容至 3
- Worker 空闲自动退出
- Worker 生命周期审计 API/事件
- 高优先级 Mission 阶段间抢占
- Mission 失败退避重试
- Mission 结果自学习
- 自学习自适应重试
- 自学习 API/面板
- 失败模式改进建议
- 拒绝模型伪造验收补全
- DSH 入口级接管 API/面板
- DSH 接管开关（本对话入口先交给 Super Agent）
- Super Agent 先处理任务，再决定是否调用 DSH
- mission owner_pid/heartbeat
- Worker 死亡后自动重新领取
- 已完成阶段跨重试/跨进程跳过

## 发布策略

- 小改动：累计 10 个版本后批量发布
- 中等改动：累计 5 个版本后批量发布
- 大改动：单独批量发布
- 日常只提交代码，不每版发布
- 不自动 git push

## 下一次计划

- 小批量：2.10.40
- 中批量：2.11.0
