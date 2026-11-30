# 目标第36轮：稳定 token 回归保护

## 实现

- 新增 dgtf_app/access_token_store.py。
- env 优先、复用已有 .access_token、缺失才生成。
- 新增 test_access_token_store.py：4 passed。

## 实测

- 启动前 T0=goTi5c…（32位）。
- App 2.16.230 启动 0.5 秒可访问。
- 启动后 T1 与 T0 完全相同。
- token 不再轮换，旧 URL 继续可用。

## 状态

- pythonw 无控制台；目标保持 active。