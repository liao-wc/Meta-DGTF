# 0/1/both/all 独立保真审计（2026-11-04）

> 逐层检查 view + contract 是否同时存在；全局 fidelity 1.0 不能替代独立保真。

## 结果

- n=7 份真实 pack；
- current（修复后）全部 independent_ok；
- known_bad=1：
  - 20261104_201928 dialectic 旧跑；
  - 当时 both/all 被 skip，views 缺失、all_closure 缺失；
  - 全局 fidelity 仍 1.0，但独立保真审计抓到失败；
- 证据：docs/traversal_layer_fidelity_latest.json。

## 意义

- 全局 fidelity 1.0 不足以证明四层各自保真；
- 独立审计能抓住“终点层被跳过”这类问题；
- 修复后 current packs 通过。
