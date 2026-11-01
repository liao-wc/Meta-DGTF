# App V2.0.90 发布说明

发布日期：2026-11-01

上一版：App 2.0.89

## 主题

修复读数台不显示。

## 根因

- 读数台 renderHistory 引用未定义变量 _qt。
- loadDash 捕获 ReferenceError 后，把 stats-body 写成“读取失败：_qt is not defined”。

## 修复

- 补 quality_actual/_qt 定义。
- UI 自动化增加读数台回归：页面可打开、无读取失败、关键读数渲染。

## 验证

- UI 自动化 PASS（301 轮、累计调用 20,333、token 153.49M）
- App 全方位检查
- App 版本一致性
- App selftest
- fast_gate

## 静态缓存

2.0.90-dashfix
