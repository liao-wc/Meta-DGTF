# App V2.11.214 发布说明

日期：2026-11-14
主题：口令轮换宽限

## 问题

全量运行中 ui_contract 大量接口返回：

HTTP Error 401: Unauthorized

原因是验收客户端与 App 启动时持有的 access_token 发生轮换，
已打开的页面/缓存 token 的客户端立即失效。

## 修复

_granted 同时接受：

- 当前 dgtf_memory/.access_token；
- App 启动时的 _TOKEN。

口令轮换后，已打开的页面和正在跑的验收客户端不会突然 401；
进程重启后只保留新口令。

## 验证

ui_contract 专项：

before: 多接口 401
after : PASS

coordinator 专项：PASS

router 专项仍偶发：

TimeoutError: The read operation timed out

本地路由模型慢，继续治理。

版本号 2.11.213 → 2.11.214，缓存标记 2.11.214-token-grace。
