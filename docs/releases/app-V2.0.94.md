# App V2.0.94 发布说明

发布日期：2026-11-02

上一版：App 2.0.93

## 主题

预算降级阈值由 ¥8 调整为 ¥5。

## 改动

- configs/道生专属模式.yaml：app_daosheng.budget.degrade_below_cny 8.0 → 5.0
- daosheng_mode.py：内置默认与兜底同步为 5.0；文档注释同步
- selftest：预算阈值断言同步为 5.0

## 新边界

余额 ≥ ¥5：ok，质量档
¥4 ≤ 余额 < ¥5：degrade，降级 daosheng_fast
余额 < ¥4：warn，告警并降级

## 验证

- 余额边界：4.9 degrade；5.0 / 5.5 / 8.0 ok
- App 全方位检查
- App 版本一致性
- App selftest
- fast_gate

## 静态缓存

2.0.94-budget5
