# 第48轮：长问题超时修复，真实长问答成功率恢复

## 真实故障

- 长问题（≥80字）直连 remote 生成约18s+，
  但 backend_timeout_s 固定20s、整体预算25s，
  导致超时后回退 DSH，用户看到 23s 后 error。

## 根因与修复

- 根因：长回答生成时间与固定 20s 后端预算不匹配。
- 修复：问题≥80字时整体预算45s、remote 后端预算40s。
- App 2.16.357 部署。

## 真实 E2E（修复后）

  LONG 23.71s sa_direct done
    workers: remote ok 18147ms / self_check ok
  EN   4.58s sa_direct done（中文翻译式回答）

## 回归

- 对话评测：28/28 PASS。
- 对话/编排测试：55 passed。
- fast_gate：42/42 PASS。
- 最近全套：954 passed / 1 skipped / 0 failed。
- App 2.16.357，health warnings=[]。
- guard：project_ok=True，仅 app_flapping（低风险）。
- 余额 ¥12.95。