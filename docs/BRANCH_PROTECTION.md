# main 分支保护策略（私有仓库）

## 决策

仓库已私有，且当前 GitHub 私有免费仓库无法继续通过 API 管理分支保护。因此：

- main 允许仓库所有者直接 push。
- 不使用 PR review 强制。
- 不使用 required status checks 强制。
- 不使用 required signed commits 强制。
- 禁止 force push 和删除 main 作为本地纪律。
- 推送前必须本地通过 acceptance + fidelity gate。
- 每次重要提交前保留 backup / 私有 tag。

## 原因

- 单所有者私有仓库，强制 PR 会造成无意义自审。
- CI 在私有仓库上不应成为提交阻塞。
- 公开 App 已冻结，不再需要公开 release 门。
- 远程保护不可用时，用本地流程和备份替代。

## 如果升级 GitHub Pro/Team

建议启用轻保护：

    enforce_admins: true
    allow_force_pushes: false
    allow_deletions: false
    required_pull_request_reviews: null
    required_status_checks: null
    required_signatures: false

## 操作红线

    不 force push main
    不删除 main
    不把仓库改回 public
    不公开 App 安装包/签署数据/密钥
    推送前跑验收与门禁
