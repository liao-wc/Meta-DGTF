# 前沿路线 · 第 173 轮：App 重启后目标持久 1/1

## 场景

1. 创建 2 步目标，只执行第 1 步（done=1，文件 AR1）
2. 重启 App 进程（stop pythonw → start，等待 health）
3. 通过 /api/agent/goals 查找目标：仍存在，status=in_progress
4. 新进程续跑剩余步骤
5. 最终 status=done，done=2，文件 AR1AR2

## 结果

- 重启后 API 可查到目标
- 最终 done=2，文本 AR1AR2
- 1/1 = 100%（CI 20.7–100）

## 发现

- /api/agent/goals 返回的 steps 不带 done 标志
  → 只能以 DB 状态为准
- 续跑 1 个 LLM 步骤后余额从 ¥7.85 降到 ¥5.56
  → 后续要控制 LLM 使用

## 限制

- 只重启一次；未测重启时并发写/DB 损坏
- 目标仍为文件工具链
- 未测 App 内自动调度恢复

## 环境

APP 2.16.542
warnings=[]
pending=0
余额 ¥5.56