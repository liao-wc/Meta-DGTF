# 项目管理基线（Meta-DGTF）

> 角色：项目负责人（PM）｜建立：2026-11-28｜单一事实源：`main` + GitHub Actions + `docs/` 证据
> 原则：**先绿后快**。任何发布、依赖升级、自动化提交，都以 main CI 全绿为前提。

## 1. 当前迭代（2026-11-28 ~ 2026-12-05）

**主题**：主线稳定 + 2.16.133 可复现发布 + 依赖/文档债务第一轮清理。

| 优先级 | 事项 | 状态 |
|---|---|---|
| P0 | main CI 全绿 | ✅ d741fb01 五任务全绿 |
| P0 | 2.16.133 发布 tag 与 Release 产物 | ⏳ 进行中 |
| P1 | 依赖 PR 分诊（7 个 Dependabot） | 待排期 |
| P1 | 发布版本一致性门禁固化 | 待落地 |
| P2 | 英文 README / Good First Issue | 待排期 |

## 2. 健康度看板

| 指标 | 当前 | 目标 |
|---|---|---|
| main CI | 全绿 | 连续 5 次绿 |
| 未推送本地提交 | 0 | 0 |
| 最新发布 | app-V2.16.133 | Release + SBOM + 校验和 |
| 开放依赖 PR | 7（5 pip + 2 GitHub Actions） | ≤ 2 |
| 开源安全 | Secret Scanning / Push Protection / 私密漏洞上报 / Dependabot Alerts 已开 | 保持 |
| 全历史密钥扫描 | 未完成（仓库 342MB / 3904 commits） | gitleaks 全量一次 |

## 3. 里程碑

1. **M1 主线稳定（本周）**：CI 全绿、2.16.133 tag、版本一致性硬门。
2. **M2 依赖治理（下周）**：Dependabot 分批合并/关闭；pip 更新改为月度或分组。
3. **M3 开源可用（12 月）**：英文 README、最小可运行示例、Good First Issue、贡献者流程演练。

## 4. 发布 Definition of Done

1. `python scripts/dev.py check` 通过（密钥/版本/完整性）。
2. 本地 `fast_gate` 通过（发版机执行 `dev.cmd check --full`）。
3. main CI 五个任务全绿。
4. 版本一致：`APP_VERSION` / 根 README / App README / CHANGELOG / NAMING / PROJECT_LAYOUT / PENDING_RELEASE / `docs/releases/app-V<version>.md`。
5. 打 tag `app-V<version>` 并确认 `release-artifact` 成功。
6. 在 `CHANGELOG.md` 与 `docs/releases/` 留下可验证证据。

## 5. 风险登记

| 风险 | 已发生 | 缓解 |
|---|---|---|
| 后台自动开发与人工操作并发，产生版本回退/部分提交 | 2 次（2.16.132、2.16.133） | 发布前跑 check；版本字段统一由 `scripts/app_release.py` 修改；CI app 任务作硬门 |
| `fast_gate` 依赖本机凭据/记忆/App 运行时，托管 CI 无法全量 | 是 | CI 只跑离线可复现测试；发版机跑 `check --full` |
| Dependabot PR 堆积 | 曾 7 个 | 已改分组：Actions 周更、pip 月更；当前仅 2 个分组 PR |
| 历史提交未做全量密钥扫描 | — | 已开 Secret Scanning + Push Protection；补 gitleaks |
| 大文件/模型权重误入仓 | — | `.gitignore` + 发布排除 + CI 分类检查 |

## 6. 例行节奏

- **每次推送**：CI 必须绿；红灯当天修，不带病发版。
- **每日**：巡检 main、CI、开放 PR、Release 产物。
- **每周五**：依赖批处理 + 周报 + 下迭代目标。
- **每两周**（或紧急修复）：一个正式 tag；避免同一天连续多个正式版本。

## 7. 待办清单

- [ ] 观察 app-V2.16.133 Release 产物（zip/SHA256SUMS/SBOM/cosign）。
- [ ] 依赖 PR 分诊：仅保留 GitHub Actions 补丁升级，pip 更新改月度分组。
- [ ] 版本一致性门禁固化：发布脚本一次改全所有版本字段。
- [ ] 全历史 gitleaks 扫描并留档。
- [ ] 英文 README 与最小运行示例。
