# App V2.11.250 发布说明

日期：2026-11-16
主题：移除 CADF 人工盲评门禁，确认 PBOC 计费口径

## 修改

- 人工确认清单移除 cadf_votes（6→5 项）；
- CADF 人工盲评不再作为生产门禁；
- billing_fx 文本改为明确口径：
  DeepSeek 官方 USD 价目 × PBOC/CFETS 结算日中间价快照；
- 新增 docs/billing_fx_policy.md；
- billing_fx 人工确认状态置为完成。

## 验证

- App 人工确认面板显示 5 项；
- billing_fx done=true；
- CADF 自动 A/B 证据保留，人工盲评入口不再计入门禁。

版本号 2.11.249 → 2.11.250。
