# 第35轮：本地工具失败快速答复

## 真实问题

- 本地工具失败（文件不存在/匹配不唯一/路径越界/无备份）时，
  worker 仍回退 DSH，用户要空等约 35s+ 才拿到错误。

## 修复

- 本地工具返回 ok=false 时，立即返回明确原因：
  “未能完成：匹配到多处，请给出更精确的原文（未执行 DSH）”。
- executor=sa_tool，status=error，保留 steps 证据。
- 实测：2.0s 返回明确原因，不再调用 DSH。

## 回归

- 对话评测 23/23 PASS。
- 对话/编排测试：41 passed。
- fast_gate：42/42 PASS。
- 最近全套：926 passed / 1 skipped / 0 failed。
- App 2.16.350，health warnings=[]，余额 ¥16.74。