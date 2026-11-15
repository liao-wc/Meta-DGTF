# 目标轮 81 · web 真跑慢因定位；批跑以 1800s 超时重启

日期：2026-11-15 14:40（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：81

## 诊断

- 批跑首题（2026年11月中国疾控健康防护提示）运行 15+ 分钟后引擎 CPU/模型服务 CPU 双静止，
  TCP 显示到 36.159.70.231:443 的 Established + CloseWait；非死锁，是 web 抓取在等超时。
- 代码依据：`agent_bridge` 的 /v1/tools/search 超时 45s、/v1/tools/fetch 超时 45s，
  config `web_search.quota.per_stage_total=8`、`per_run_total=30` ⇒ 单题最坏可达数分钟到十几分钟；
  简单题（HTTP 404）单跑 300s 也超时，说明 web 真跑普遍偏慢，而非个例。
- 外网连通正常（baidu/bing 200，0.3–0.6s），排除网络整体不可用。

## 处理

- 终止首轮批跑（其 timeout=1800 尚会给 30 分钟，但状态文件未落盘、无产出）；
- 以 timeout=1800、limit=50、web on 重启批跑（PID 18284），让慢题在超时内跑完；
  预计单题 5–15 分钟、50 题需要数小时，跨轮次持续推进。

## replay 读数（未变）

- 可重放 fact 包 38；answered 31 / gaps 0 / official 36；阈值 80/15/110。

## 说明

- 若长跑批处理仍无法把语料扩到阈值，需要评审把 replay_guard 的绝对阈值改为按语料比例口径（用户决策）。
