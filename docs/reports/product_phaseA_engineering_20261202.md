# SA 全栈产品开发能力 · Phase A：工程命令执行器

## 目标

让 SA 能在项目内安装依赖、构建、打包、创建虚拟环境，
而不是只有 git/python/pytest。

## 已实现

- `_dsh_toolchain`：自动发现 DSH bundled Node 24 / pnpm 11；
- `_safe_engineering_task` / `_engineering_argv`：
  - node --version / 项目内 node 脚本；
  - pnpm --version / install / add / run build|test|lint|typecheck|format；
  - python -m venv；仅允许 venv 内 pip install；
  - python -m build（pyproject）；
  - cmake configure/build；
  - dotnet 版本探测（SDK 缺失时明确报错）。

安全边界：

- 禁止 shell 元字符；
- 禁止全局安装（-g/--user）；
- 禁止 publish/deploy；
- pip 必须项目 `.venv`；
- 项目目录限制在 workspace；
- 输出/超时上限：输出 4000 字符、300s。

## 真实 E2E

```text
node --version     v24.21.0
pnpm --version     11.28.5
pnpm install       Already up to date / 1.2s
python -m venv     ok
venv pip --version pip 26.2.1
pnpm run build     BUILD_OK
```

## 验证

- chat 单测：67 passed；
- dialogue eval：39/39 PASS（node_version 0.63s / pnpm_version 1.34s）；
- fast_gate：42/42 PASS；
- App 2.16.375，health=[]。

## 回滚

- 修改：chat_orchestrator / tests / eval / release；
- 回滚：git revert 本提交并发布上一版；
- 真实工程命令只在临时项目 tmp/eng_probe 验证，未改全局环境。