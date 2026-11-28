# Contributing to Meta-DGTF

感谢参与。提交代码即表示你同意以 **Apache-2.0** 许可分发，并通过 DCO 声明有权提交该内容。

## 开发环境

- Python 3.13+（依赖见 `requirements.txt`）
- Git 2.40+
- Windows / Linux / macOS 均可；本地模型与 GPU 不是必需项

```bash
git clone https://github.com/liao-wc/Meta-DGTF.git
cd Meta-DGTF
python -m venv .venv
pip install -r requirements.txt
python scripts/dev.py hooks
python scripts/dev.py doctor
```

## 常用命令

```bash
python scripts/dev.py status          # 当前状态
python scripts/dev.py check           # 密钥/版本/完整性检查
python scripts/dev.py check --full    # 追加 fast_gate
python scripts/dev.py ship -m "feat: xxx"   # 检查 + 提交 + 推送
python scripts/dev.py sync            # 拉取并推送
```

Windows 可直接用根目录的 `dev.cmd`。

## 分支与提交

- `main` 始终可发布；功能分支用 `feat/<topic>`，修复用 `fix/<topic>`
- 提交信息遵循 Conventional Commits：`feat:`、`fix:`、`docs:`、`test:`、`chore:`、`refactor:`
- 每个提交必须带 DCO：`git commit -s`
- 一个 PR 只做一件事；附带复现步骤或验收证据

## 提交前门禁

- `.githooks/pre-commit` 会校验 App 版本、CHANGELOG、文件完整性和 JS 语法
- 涉及 `dgtf_app/` 运行时代码时必须 bump `APP_VERSION` 并补 `docs/releases/app-V<版本>.md`
- CI 还会运行密钥扫描、fast_gate、V2 测试与仓库分类检查

## Pull Request

1. 先开 Issue 描述问题或提案（App / Engine / Local Model / Docs / Ops）
2. Fork 或建分支，保持改动聚焦
3. 本地跑 `python scripts/dev.py check`，涉及引擎时加 `--full`
4. PR 模板中写清楚：改了什么、为什么、如何验证、风险
5. 等 CI 绿后由维护者合并

## 开源边界（不要提交）

- `.env`、Token、私钥、TLS 证书、任何账号凭据
- 模型权重、训练数据、`dgtf_memory/`、用户上传文件、会话日志
- 大体积二进制 / 压缩包（走 Release 或对象存储）
- 来源不明的第三方代码、数据或大段文本；如需引入先更新 `THIRD_PARTY_NOTICES.md`

## 文档与测试

- 行为变化同步更新 README / docs / CHANGELOG
- 新增检查请接入 `scripts/` 并写进 CI，避免只靠人工
- 测试证据放 `docs/` 或 `docs/reports/`，保持可复现

## 行为准则

参与本项目即表示同意 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## 问题反馈

- Bug / 功能建议：使用 Issue 模板
- 安全问题：不要开公开 Issue，使用 **Security -> Report a vulnerability**
