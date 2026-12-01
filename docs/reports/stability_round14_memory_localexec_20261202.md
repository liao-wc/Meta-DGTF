# 第14轮：长期记忆注入 + 安全命令本地执行

## 对话能力

- 长期记忆注入：
  - 直连前检索 memory_search top3 事实（score≥8）。
  - 通过 system_extra 注入 remote system prompt，仅作背景。
  - 无命中不注入，不增加延迟。
- 多轮会话记忆实测仍通过：
  T1 请记住代号蓝鲸七号 → 收到；T2 我的代号是什么 → 蓝鲸七号。

## 任务能力

- 安全命令本地执行（try_local_task 扩展）：
  - allowlist：git status / diff --stat / log -1 / rev-parse / branch，
    仓库内 python 脚本；拒绝 shell 元字符；超时15s。
- 实测：
  「运行 "git status --short" 并只给输出」→ 2.5s，
  executor=sa_tool，backend=local_exec，返回真实 git 输出。

## 回归

- SA 全套：911 passed / 1 skipped / 0 failed。
- 对话能力测试：14 passed。
- fast_gate：42/42 PASS。
- App 2.16.322，health warnings=[]，余额 ¥20.49。

## 下一轮

- 独立执行队列/SA 原生 executor，摆脱主 DSH 忙时限制。
- 任务进度流式反馈。
- 长期记忆写入闭环（对话事实自动入 memory）。