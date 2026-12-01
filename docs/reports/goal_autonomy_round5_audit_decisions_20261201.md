# 目标第5轮：历史审计提案自主决策

## 依据

- 异常 run 清单：88 个（61 interrupted / 15 error / 其他）。
- 重复题清单：22 组，均为历史版本。
- 配对清单：packed缺md 41→6（5空答案）。

## SA 自主决定

1. 异常 run：不重跑、不删除，保留 run.json 证据（rejected）。
2. 重复题：保留全部历史版本，不自动删除/合并（rejected）。
3. 配对缺口：packed缺md 已修复；md无packed=1338 为历史层产物，不自动归档（superseded）。
- resolved_by=sa_autopilot，全程留痕。

## 结果

- pending 4 → 1。
- 仅剩质量/预算提案：needs_evidence=5，unverified=190，answer_ready_false=204。

## 状态

- App 2.16.235；12/12 effective；健康待稳定。