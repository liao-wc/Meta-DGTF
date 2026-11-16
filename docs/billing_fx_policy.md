# 生产计费汇率口径（已确认）

日期：2026-11-16
状态：confirmed（用户确认）

## 口径

1. 模型单价：DeepSeek 官方 USD 价目（deepseek-chat 映射 Flash 档）；
2. 汇率：中国人民银行/中国外汇交易中心（PBOC/CFETS）人民币汇率中间价；
3. 取数：使用**任务结算日最近一次已发布的中间价快照**，记录 fx_rate、fx_date、fx_source；
4. 不使用实时交易价、不使用第三方汇率；
5. USD 金额保留 6 位小数，CNY 金额保留 4 位小数；
6. 历史成本记录保留当时 fx_date/fx_rate，不因后续汇率变化重算；
7. 快照非实时，仅用于内部成本核算与预算控制，不作为对外结算报价。

## 代码现状

usage 已记录：
- cost_method=official_pricing_usd_pboc_fx
- pricing_source=DeepSeek 官方价目
- fx_source=PBOC/CFETS 中间价
- fx_date / fx_rate

## 决策

采用上述口径，billing_fx 人工确认项置为已完成。
