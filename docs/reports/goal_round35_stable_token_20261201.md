# 目标第35轮：App 稳定 token（根因修复）

## 根因

- 默认启动每次随机生成 access token，旧书签/旧客户端重启后 401，表现为 App 打不开。

## 修复

- 启动优先读取并复用 dgtf_memory/.access_token；仅文件不存在才生成。
- --token / DGTF_ACCESS_TOKEN 优先级不变。

## 实测

- 启动前 T0=goTi5c…（32位）。
- 用 T0 访问 health：1.0s 就绪。
- 启动后 T1 与 T0 完全相同。
- App 2.16.229，pythonw 无控制台。

## 结论

- 旧访问地址/旧 token 在重启后继续有效，不再因 token 轮换 401。