# 项目管理基线（Meta-DGTF）

> 角色：项目负责人（PM）｜更新：2026-11-28 15:20｜单一事实源：`main` + GitHub Actions + `docs/` 证据
> 原则：**先绿后快**。任何发布、依赖升级、自动化提交，都以 main CI 全绿为前提。

## 1. 当前迭代（2026-11-28 ~ 2026-12-05）

**主题**：主线稳定 + 2.16.133 可复现发布 + 依赖/文档债务第一轮清理。

| 优先级 | 事项 | 状态 |
|---|---|---|
| P0 | main CI 全绿 | ✅ 73051d54 五任务全绿 |
| P0 | 2.16.133 发布 tag 与 Release 产物 | ✅ 4 个资产（zip/SBOM/SHA256SUMS/cosign bundle） |
| P0 | 2.16.134 主线集成 | ✅ 已进 main（按节奏当日不再重复打 tag） |
| P1 | 依赖 PR 分诊 | ✅ 关闭 5 个 pip 单包 PR；合并 #29/#30；现存 2 个分组 PR |
| P1 | 发布包瘦身 | ✅ 519MB → 163MB（本地验证，下次 tag 生效） |
| P1 | 全历史密钥扫描 | ✅ gitleaks 5 条，详见 §6 |
| P2 | 英文 README | ✅ `README.en.md` |

## 2. 健康度看板

| 指标 | 当前 | 目标 |
|---|---|---|
| main CI | 全绿（73051d54） | 连续 5 次绿 |
| 未推送本地提交 | 0（与 origin 同步） | 0 |
| 最新正式发布 | app-V2.16.133 | Release + SBOM + 校验和 |
| 开放依赖 PR | 2（pip 分组 / Actions 分组） | ≤ 2 |
| 源码发布包 | 163MB（实测，不含 .git/归档/权重/视频） | ≤ 200MB |
| 开源安全 | Secret Scanning / Push Protection / 私密漏洞上报 / Dependabot Alerts 已开 | 保持 |
| 全历史密钥扫描 | 已完成一次，5 条历史命中 | 轮换 token + 周期扫描 |

## 3. 里程碑

1. **M1 主线稳定（本周）**：CI 全绿、2.16.133 tag、版本一致性硬门。
2. **M2 依赖治理（下周）**：2 个分组 PR 评审；pip 月度窗口；Actions 周度窗口。
3. **M3 开源可用（12 月）**：英文 README 已完成；补最小示例、Good First Issue、贡献者流程演练。

## 4. 发布 Definition of Done

1. `python scripts/dev.py check` 通过（密钥/版本/完整性）。
2. 本地 `fast_gate` 通过（发版机执行 `dev.cmd check --full`）。
3. main CI 五个任务全绿。
4. 版本一致：`APP_VERSION` / 根 README / App README / CHANGELOG / NAMING / PROJECT_LAYOUT / PENDING_RELEASE / 静态缓存串 / `docs/releases/app-V<version>.md`。
5. 打 tag `app-V<version>` 并确认 `release-artifact` 成功。
6. 在 `CHANGELOG.md` 与 `docs/releases/` 留下可验证证据。

## 5. 风险登记

| 风险 | 已发生 | 缓解 |
|---|---|---|
| 后台自动开发与人工操作并发，产生版本回退/部分提交 | 多次（2.16.132/133/134） | 发布前跑 check；版本字段统一由 `scripts/app_release.py` 修改；CI app 任务作硬门 |
| `fast_gate` 依赖本机凭据/记忆/App 运行时，托管 CI 无法全量 | 是 | CI 只跑离线可复现测试；发版机跑 `check --full` |
| 依赖 PR 堆积 | 曾 7 个 | 已改分组：Actions 周更、pip 月更；当前仅 2 个分组 PR |
| 历史提交含 archive/ 旧凭据 | 5 条 | 见 §6；建议轮换 + 评估历史重写 |
| 大文件/权重入仓 | — | `.gitignore` + `git archive` 发布排除 + CI 分类检查 |

## 6. 全历史密钥扫描（2026-11-28）

工具：gitleaks 8.30.1；范围：3905 commits / 1.04GB；耗时 2m36s。
命中 5 条，全部位于 `archive/`（commit 286523eb，2026-11-10）：

| 类型 | 位置 | 结论 | 动作 |
|---|---|---|---|
| JWT ×3 | `archive/logs/_real_v129multi.log` 等 | `iss=uploader_access_resource`，`exp=2025-09-04`，已过期 | 无需轮换，保留记录 |
| 聊天挂件 token | `archive/legacy_root/_t.html` | 32 位 hex，可能仍有效 | **建议轮换该挂件 token** |
| 误报 | `archive/logs/abrun/...` 的 `dedup_key` | 业务字段，非凭据 | 无需处理 |

**处置决定（2026-11-28，PM 自行处理）**：

- 4 个含泄露内容的文件已从 HEAD 移除（本地文件保留；git 历史仍存在）。
- **暂不做历史重写**：后台自动开发仍在活动，force push 会改写所有 SHA、影响 tag/Release 与协作者，且有被旧克隆重新推回的风险。待自动化暂停后再评估。
- 新增每周 gitleaks 全历史扫描（`.github/workflows/gitleaks.yml`），上述 5 条已分诊指纹登记在 `.gitleaksignore`，后续只报新泄露。
- 仍建议轮换聊天挂件 token（需服务方后台权限，PM 无法代办）。

## 7. 例行节奏

- **每次推送**：CI 必须绿；红灯当天修，不带病发版。
- **每日**：巡检 main、CI、开放 PR、Release 产物。
- **每周五**：依赖批处理 + 周报 + 下迭代目标。
- **每两周**（或紧急修复）：一个正式 tag；避免同一天连续多个正式版本。

## 8. 待办清单

- [x] app-V2.16.133 Release 产物验证。
- [x] 依赖 PR 分诊：保留分组更新，关闭单包 pip PR。
- [x] 发布包改用 `git archive`，排除归档/权重/视频（163MB）。
- [x] 全历史 gitleaks 扫描。
- [x] 英文 README。
- [ ] 轮换聊天挂件 token（需服务方后台权限）。
- [ ] 决策是否重写历史清除 archive/ 旧凭据。
- [ ] 评审 2 个 Dependabot 分组 PR。
