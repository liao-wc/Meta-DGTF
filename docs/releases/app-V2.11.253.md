# App V2.11.253 发布说明

日期：2026-11-16
主题：启动器三处修复（环境块重复键 / 单实例锁误报 / 口令重读）

## 现象

`scripts/start_app.cmd` 双击后：app 被停掉，报「无法启动 python 进程：已添加项。字典中的关键字:"Path"所添加的关键字:"PATH"」，端口空着不起来。

## 根因

1. Windows PowerShell 5.1 的 `Start-Process -RedirectStandardOutput` 会拷贝当前进程的**原始环境块**；
   块里若同时有 `Path` 与 `PATH`（大小写重复，被工具注入过环境的父进程常见），内部字典按区分大小写插入时抛
   `ArgumentException`。App、Python 都没有问题，症状却表现为「启动失败」。
2. 即使进程起来了：App 有单实例锁，supervisor（10s 轮询）也会拉起实例。启动器起的进程抢不到锁立刻退出，
   `Wait-AppHealth` 见到 `HasExited` 直接判失败，而端口上其实有另一个健康实例在服务。
3. `dgtf_memory/.access_token` 的 mtime 与 app 启动时间一致 —— App 启动阶段会重写该文件。
   启动器拿着启动前读到的旧值探测，整段 120s 全是 HTTP 401，又表现为「启动失败」。

## 修复

- 捕获到上述 `ArgumentException` 时改走 `dgtf_app/launcher.py`（subprocess 走 `os.environ`，天然去重），
  启动后按命令行回定位 pid，后续流程不变；
- `Wait-AppHealth` 在 `HasExited` 时先探一次健康，探通即算成功（别的实例在服务）；
- 健康探针每轮重读 `.access_token`，文件为空才回退启动时捕获的值。

## 遗留

- 三方启动者（start_app.ps1 / launcher.py / app_service_supervisor.py）抢单实例锁时，会留下不监听端口、
  也不退出的游离进程（今天实测一次重启留下 4 个，需手工清理）。属独立缺陷，未纳入本版。
- 401 修复只做了静态检查，没有端到端复测：重复重启会继续制造游离实例。

## 验证

- `PSParser` 无语法错误；文件仍是 UTF-8 with BOM + 纯 LF；
- 污染环境（环境块含 `PATH`/`Path`/`path`）实测：兜底分支被触发，app 正常启动并监听 8765；
- `fast_gate` 32/0；`app_version_check` 通过。
