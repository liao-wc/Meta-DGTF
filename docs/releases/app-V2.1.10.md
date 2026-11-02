# App V2.1.10 发布说明

发布日期：2026-11-02

上一版：App 2.1.09

## 主题

还原读数台 85% 半透明背景。

## 改动

- 移除 App 2.1.09 给 .stats-body 加的近不透明背景，恢复透明
- 面板整体仍由 .sheet 的 rgba(8,9,10,.85) 提供 85% 半透明底
- 保留顶部裁切修复：safe center/flex-start，超一屏从顶部开始并可滚动
- selftest 样式断言同步：读数区不自己铺色

## 验证

- 浏览器计算样式：.stats-body backgroundColor = rgba(0,0,0,0)
- 首行 top=113 > 容器 top=84
- App 全方位检查
- App selftest
- App 版本一致性
- fast_gate

## 静态缓存

2.1.10-translucent
