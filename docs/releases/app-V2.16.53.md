# App V2.16.53（2026-11-23）

## SA 软件/依赖/上网能力
- 新增 software_manager.py：pip 安装到隔离目录 D:\DGTF_runtime_deps\sa_packages，winget 搜索，网络探测，下载，命令环境检查。
- 新增 API：GET/POST /api/self/software（status/network/install_python/winget_search/winget_install/download）。
- SA 聊天可执行：“检查网络”“安装 Python 包 X”“搜索软件 X”。
- 官方大脑工具新增：check_network、install_python_package、search_software，模型可自行调用。
- Self 能力清单新增 software_install / software_winget / network_probe。
- 实测：pip 安装 tabulate 0.10.0 到隔离目录成功；网络 PyPI/DeepSeek 文档均 200；winget 搜索 7zip 成功。