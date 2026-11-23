# App V2.16.20（2026-11-23）

## M4 数字身体与 D 盘依赖策略
- runtime_deps：D:\DGTF_runtime_deps 作为依赖目标；D:\DGTF_cache\{pip,downloads,temp,browser} 作为缓存/下载/临时目录。
- 新增 ensure_install(specs)：pip --target D 盘、缓存 D 盘、manifest.jsonl 记录版本/来源/结果；拒绝非法包名。
- 新增 self_budget：每日自我迭代 20 次、依赖安装 8 次、token 2M、墙钟 7200s；可查看/消耗/超限拒绝。
- 自我模型状态与 /api/self/body 增加 deps/budget/paths；自我面板显示预算和依赖目录。
- 实机安装 six==1.17.0 到 D:\DGTF_runtime_deps，耗时 6.6s，manifest 记录成功。

## 边界
- 安装接口是用户/自我层显式调用，不由后台自动无限安装；非法包名/超预算会被拒绝。
- 现有系统 Python 仍在 C 盘；新增依赖优先 D 盘 target。