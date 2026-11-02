# App V2.1.09 发布说明

发布日期：2026-11-02

上一版：App 2.1.08

## 主题

修复读数台顶部内容被裁切。

## 根因

.stats-body 使用 flex + justify-content:center。内容总高超过容器时，flex 居中会把内容同时向上下溢出，顶部两行被裁到视口外，scrollTop 仍为 0。

## 修复

- 改为 justify-content:flex-start
- 支持 safe alignment 的浏览器使用 justify-content:safe center：内容短时居中，内容超一屏时从顶部开始并可滚动
- UI 自动化新增断言：读数台首行不能被滚动容器裁掉
- 读数区增加近不透明背景，避免首屏背景的模型标题/按钮卡透出遮挡读数

## 验证

- 浏览器实测：首行从 -85px 恢复为容器顶部内可见；可滚动查看全部内容
- App 全方位检查
- App selftest
- App 版本一致性
- fast_gate

## 静态缓存

2.1.09-dashclip
