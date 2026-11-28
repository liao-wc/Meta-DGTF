# 开源说明（Open Source）

Meta-DGTF 自 2026-11-28 起以 **Apache License 2.0** 开源。

## 1. 开源范围

随仓库分发：

- `dgtf_engine/`：四层螺旋引擎与 V2 三平面核心
- `dgtf_app/`：本地 Web 工作台与后端服务
- `dgtf_super_agent/`、`dgtf_memory/`：调度与记忆模块的源码
- `docs/`、`scripts/`、`.github/`：文档、验收脚本与 CI 配置
- 测试、门禁与可复现的证据文件

不随仓库分发（本地保留）：

| 类别 | 路径 / 示例 | 原因 |
|---|---|---|
| 模型权重 | `local_model/models/`、`llm_sft/**/*.safetensors` | 体积大，需单独获取 |
| 运行记忆 | `dgtf_memory/`、`runs/`、`outputs/` | 含会话与运行数据 |
| 密钥配置 | `.env`、`dgtf_config.user.yaml`、`*.yaml.bak` | 每台机器私有 |
| 日志与缓存 | `logs/`、`cache/`、`dgtf_app/runs/` | 运行产物，可重建 |
| 用户资料 | `dgtf_app/anchors/_raw/`、上传文件 | 个人数据，绝不上传 |
| 历史归档 | 根目录 `*.zip` | 大文件，走 Release 或线下分发 |

这些边界由 `.gitignore` 与 `scripts/secret_scan.py` 共同守护；CI 每次 push/PR 都会跑密钥扫描。

## 2. 快速开始

```bash
git clone https://github.com/liao-wc/Meta-DGTF.git
cd Meta-DGTF
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
.`dev.cmd` doctor      # Windows；Linux/macOS 用 python scripts/dev.py doctor
python scripts/start_app.py
```

## 3. 开发流程（一键完成）

| 命令 | 作用 |
|---|---|
| `dev.cmd status` | 分支、领先/落后、改动统计 |
| `dev.cmd check` | 密钥扫描 + 版本一致性 + 文件完整性 |
| `dev.cmd check --full` | 追加 fast_gate 引擎门禁 |
| `dev.cmd ship -m "feat: ..."` | 检查 -> add -> commit -s -> push |
| `dev.cmd sync` | fetch + rebase + push |
| `dev.cmd hooks` | 启用 `.githooks/pre-commit` |
| `dev.cmd doctor` | 环境、远端、钩子自检 |

Linux/macOS 将 `dev.cmd` 换成 `python scripts/dev.py` 即可。

## 4. 发布

1. 改版本号：`python scripts/app_release.py --version <x.y.z>`
2. 更新 `CHANGELOG.md` 与 `docs/releases/`
3. 打标签 `app-V<x.y.z>` / `engine-V<x.y.z>` 并推送
4. `release-artifact` 工作流自动打包、生成 SBOM、cosign 签名并发布 Release

## 5. 仓库治理

- 默认分支 `main`，保持可构建、可验收
- 提交使用 Conventional Commits，并带 DCO sign-off（`git commit -s`）
- 安全漏洞走 GitHub Private Vulnerability Reporting，不要开公开 Issue
- 讨论与提问使用 GitHub Issues / Discussions
- 许可证：Apache-2.0（见 `LICENSE`、`NOTICE`）

## 6. 联系

维护者：[@liao-wc](https://github.com/liao-wc)

安全问题请使用仓库 **Security -> Report a vulnerability**。
