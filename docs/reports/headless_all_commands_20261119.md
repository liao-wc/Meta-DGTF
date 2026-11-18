# 所有项目命令无头化（2026-11-19）

## 目标
项目相关 Python 命令（App / SA / daemon / scripts / 子进程）不再弹控制台窗口。

## 实现

1. 根级 headless_boot.py
   - install()：Windows 下包装 subprocess.Popen
   - 非 detached 子进程统一加 CREATE_NO_WINDOW
   - 保留 DETACHED_PROCESS 语义

2. 用户级 sitecustomize（安装器生成）
   - scripts/install_headless_user.py --install
   - 写 %APPDATA%\Python\Python313\site-packages\sitecustomize.py
   - 仅在以下条件激活：
     - cwd 在项目根下
     - sys.argv[0] 在项目根下
     - DGTF_HEADLESS=1
   - 不污染无关 Python 项目
   - --uninstall / --status 可管理

3. 项目内 sitecustomize 兜底
   - sitecustomize.py
   - scripts/sitecustomize.py
   - dgtf_app/sitecustomize.py
   供显式 PYTHONPATH 或子目录启动使用。

4. 既有 App/SA 守卫
   - dgtf_super_agent/src/headless.py 包导入守卫
   - dgtf_app/server.py Popen 守卫
   - App 用 pythonw 启动
   - detached worker 用 DETACHED_PROCESS
   - Startup VBS 用 pythonw

## 验证

- 项目根/scripts/dgtf_app 下：
  python -c "import subprocess; ..." → _DGTF_HEADLESS_GUARD=True, HeadlessPopen
- 项目外 cwd（%TEMP%）：
  同样命令 → False，确认不污染其他项目
- App 自测 505/0
- SA 全量单测 354/354 PASS（skipped=1）
- fast_gate 37/0

## 边界

- 用户直接打开的终端窗口本身不会被隐藏；这里保证的是项目启动的子进程/后台进程无控制台。
- 使用 python -S 会跳过 sitecustomize；项目包内 headless 守卫仍可兜底。
- DETACHED_PROCESS 子进程保持无控制台，不强行叠加 CREATE_NO_WINDOW。
- 用户级 sitecustomize 只对本机当前 Python 用户生效；卸载用安装器。
