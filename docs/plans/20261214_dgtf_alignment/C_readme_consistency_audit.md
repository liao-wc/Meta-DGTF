# C · README 一致性审计

- 日期：2026-12-14
- 审计对象：`README.md`（396 行，29,135 字节，mtime 2026-12-14 01:33）
- 旁证：`README.en.md`、`docs/OPEN_SOURCE.md`、`LICENSE`、`docs/*_latest.json`、`docs/项目状态快照_20261212.md`、`docs/app_version_latest.json`
- 性质：只读 + 补丁建议；**未修改** README/LICENSE
- 结论：README 的“顶部现状”与“§八私有声明”“§五目录”“§九收束”四块互相打架；数字冲突的根因不是没有单一事实源，而是**已有的 `scripts/sync_readme_numbers.py` 覆盖面不足（多处只替换第一处）**。

> **落地状态（2026-12-14）**：CD1/CD2/CD3/CD4 已按建议执行；14 条冲突中的事实类已修，
> 证据（85/85）已入库并转为 tracked。审计表保留为“修复前快照”，修复后的结果见
> `TOTAL_summary.md` §0 与 `git diff`。

## 1. 证据命令

```bash
rg -n "Apache-2.0|private|私有" README.md README.en.md docs/OPEN_SOURCE.md LICENSE
rg -n "V2\.4\.0|V2\.4\.1|V2\.4\.5|V2\.4\.6" README.md
rg -n "2\.16\.[0-9]+|2\.4\.1 冻结|App 2\.4\.1" README.md
rg -n "79 / 79|73 / 73|395/395|64 / 64|85 / 85|53 / SKIP" README.md
rg -n "项目状态快照_" README.md docs/README.md
python scripts/sync_readme_numbers.py --check
```

`sync_readme_numbers.py --check` 实际输出（2026-12-14 本机）：

```json
{"engine":"2.4.6","app":"2.16.636","selftest_pass":627,"probe_pass":64,"v2_pass":79,"fg_pass":61,"acc_pass":53,"acc_skip":7,"acc_fail":0}
README numbers OK
```

> 即：门禁自检通过，但 README 仍有 7 类冲突。原因是脚本只校验它认识的那几行。

## 2. 冲突清单

| 编号 | 文件:行号 | 原文（节选） | 冲突对象 | 影响 | 建议单一事实源 | 需用户决策 |
|---|---|---|---|---|---|---|
| C01 | `README.md:9` ↔ `:364-365` | L9「本仓库已开源，许可证 Apache-2.0」；L364「仓库状态：**private**，不再公开」；L365「许可证：私有；未经授权不得复制、分发或公开」 | `LICENSE`（Apache-2.0 全文）、`docs/OPEN_SOURCE.md`、`README.en.md` | **对外最大硬伤**：用户不知道能不能用；与“开源项目”定位直接矛盾 | 二选一后，由 `docs/OPEN_SOURCE.md` 单一维护“开源状态”，README 只引用 | **是** |
| C02 | `README.md:15` ↔ `:166-175` | L15 生产引擎 `Meta-DGTF-V2.4.6.py`；L166-175 四条命令全部是 `Meta-DGTF-V2.4.0.py` | 引擎目录实际最高版 `V2.4.6.py` | 复制粘贴即跑旧引擎，复现不了当前读数 | 取 `engine/` 下最高版本文件（`release_process_check` 已有此逻辑） | 否 |
| C03 | `README.md:313` ↔ `:15` | L313 目录表「`Meta-DGTF-V2.4.0.py` \| 当前生产引擎（App 2.16.624 冻结）」 | 同上 | 同上；括号里的 App 版本也过期 | 同上 + `docs/app_version_latest.json` | 否 |
| C04 | `README.md:375`、`:379` ↔ `:14-15` | L375「版本：引擎 V2.4.1」；L379「引擎 V2.4.1；门禁 395/395」 | L14「当前版本 V2.4.6」；`docs/项目状态快照_20261212.md` | §九“当前收束”与顶部现状相差 5 个 PATCH | 版本由 `NAMING.md` + 最高版引擎文件生成 | 否 |
| C05 | `README.md:19`、`:313`、`:375`、`:379` ↔ `:14` | L14「App 2.16.636」；其余写 `2.16.624` | `dgtf_app/server.py:74` `APP_VERSION = "2.16.636"`；`docs/app_version_latest.json` | 用户/审计对不上 App 版本 | `APP_VERSION` 为唯一源 | 否 |
| C06 | `README.md:341`、`:366` | L341「App 已冻结在 2.4.1，不再打 app-* 标签」；L366「App：2.4.1 为最终 App 版本」 | `APP_VERSION=2.16.636`；README 他处 App 2.16.x | 版本语义混乱：2.4.1 是引擎版本，不是 App 版本 | 明确“App 功能冻结于引擎 V2.4.1 时期”这一表述，版本号仍以 APP_VERSION 为准 | **是**（措辞口径） |
| C07 | `README.md:30` ↔ `:201` | L30「V2 **79 / 79 PASS（1267 项检查，SKIP 1）**」；L201「**73 / 73 PASS（1243 项检查，SKIP 0）**」 | `docs/v2_tests_latest.json`：`files=79, passed=79, skips=1, checks=1267`（2026-12-12T06:17:45） | 同一份 README 两个 V2 结果，读者不知信哪个 | `docs/v2_tests_latest.json` | 否 |
| C08 | `README.md:32` ↔ `:207` | L32「四层目标探针 **64 / 64 PASS**（V2.4.3，476 calls，753.5s）」；L207「**85 / 85 PASS**（V2.4.6，131 calls，1658.5s）」 | `docs/probe_layer_goals_latest.json` = **64**（tracked，2026-11-16）；`outputs/_e2e_local/_layer_goals_probe_latest.json` = **85**（**gitignored，不入库**，2026-12-11） | 85 的证据不随仓库分发，外部不可复核；脚本只同步 64 那行 | 把 85 的 JSON 落到 `docs/probe_layer_goals_latest.json`（tracked），旧的 64 移入 `docs/history/`；README 只留当前一行 | **是**（要不要把 85 的产物入库） |
| C09 | `README.md:379` | 「门禁 395/395」 | `docs/fidelity_gate_latest.json`：`pass=396, fail=0`（2026-12-12） | 少 1 项，且未注明是哪个门 | `docs/fidelity_gate_latest.json` | 否 |
| C10 | `README.md:17`、`:35`、`:395` ↔ `docs/README.md:4/52/145-146` | README L17 快照 20261114；L395 快照 20261212；docs 索引同时把 20261114 标“当前”、20261212 标“状态快照” | 实际最新快照 `docs/项目状态快照_20261212.md` | “当前快照”有 2–3 个指向 | 只允许一个“当前状态快照”指针（由收束脚本改写） | 否 |
| C11 | `README.md:28` | 「**2026-11-12 发布同步（引擎 V2.4.1 / App 2.11.270）**」，但同段内容是 79/79、61/61、627/0（2026-12 读数） | 段落自身的日期/版本与内容 | 时间线错乱，读者无法判断读数属于哪一版 | 该 banner 由版本+证据日期生成 | 否 |
| C12 | `README.md:65` | 「分享 ID: 44iynplni6iqr4am3f」 | DeepSeek share API 返回 0 条消息（当前不可访问） | 来源不可复核 | 改引用 `docs/history/...-来源与定义.md` 或可访问分享 | **是**（换成哪个来源） |
| C13 | `README.md:30`、`:31` | 「发布流程门 PASS（N/A 项带原因）」等无文件链接 | 未在 README 内给 `docs/*_latest.json` 链接 | 读者无法一键核验 | 每个数字后附证据文件相对路径 | 否 |
| C14 | `README.md:389` | 「0.5B 本地底座…」 | `docs/项目状态快照_20261212.md`：默认后端 `qwen3.6-35b-a3b` | 读者以为默认是 0.5B | 区分“默认后端/本地档” | 否 |

## 3. 为什么门禁是绿的，README 还是错的

`scripts/sync_readme_numbers.py` 的实际行为（2026-12-14 复核）：

| 检查项 | 正则/逻辑 | 覆盖范围 | 漏洞 |
|---|---|---|---|
| fast_gate 顶部 | `fast_gate \*\*N/M\*\*`，`count=1` | 仅第一处 | 第二处不校验 |
| fast_gate 表格 | `\| fast_gate \| ...`，`count=1` | 仅第一处 | — |
| V2 tests | **没有对应 pattern** | 0 处 | 73/73 永远不会被纠正 |
| 四层探针 | `**N / M PASS**（V... 复跑：4 case...`，`count=1` | 仅第一处（64） | 85 那行不校验；且脚本注释明确“不覆盖版本标签” |
| App selftest | 表格 + 顶部 `count=1` | 2 处 | 其他处的 2.16.624 不校验 |
| 验收 | `PASS n / SKIP n / FAIL n` | 含“一键验收”的行 | 其他验收数字不校验 |
| 版本号 | 只读取最高版引擎，**不回写路径** | 0 处路径 | V2.4.0 路径、§九 V2.4.1 都能存活 |
| 许可证 | **无检查** | 0 | private/私有可长期与 Apache-2.0 并存 |

`docs/app_version_latest.json` 里“README 当前版本 ok”“README 实测数字与证据一致 ok”两项也只覆盖 `sync_readme_numbers` 的子集，所以给不出反对意见。

## 4. 风险分级

| 级别 | 条目 | 理由 |
|---|---|---|
| P0（对外可信度） | C01 开源/私有 | 法律与信任风险；必须先拍板 |
| P1（复现失败） | C02、C03、C07、C08 | 照 README 跑会得到不同结果/不同引擎 |
| P2（版本混乱） | C04、C05、C06、C10、C11 | 版本叙事不统一，影响发布流程门 |
| P3（可追溯性） | C09、C12、C13、C14 | 数字/来源不可核验 |

## 5. 审计边界

- 本文件是修复前审计快照；补丁已应用，逐条结果见 `TOTAL_summary.md` §0。
- C01/C06/C08/C12 列为待决策项，未擅自拍板。
- 未删除任何历史数字；历史数字的处置见 `C_single_source_plan.md`。
