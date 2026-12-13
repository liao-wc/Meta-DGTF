# C · 单一事实源方案

- 日期：2026-12-14
- 目标：让 README 的每个数字/版本/许可状态都只从**一个可机读源**来，且门禁能在漂移时变红
- 原则：**不新建第二套源**。仓库已有 `scripts/sync_readme_numbers.py` + `docs/*_latest.json` + `scripts/release_process_check.py`，方案是扩它们，不是另起炉灶

## 1. 事实源矩阵

| 事实 | 唯一源（SSOT） | 派生到 | 当前缺口 | 检查方式 |
|---|---|---|---|---|
| 引擎版本 | `dgtf_engine/dgtf_v2/engine/` 下最高 `Meta-DGTF-V*.py` 的 `__version__`（引擎 `:106`） | README L14/15/313/375/379/394；`PROJECT_LAYOUT.md`；`docs/项目状态快照_*.md` | 路径仍写 V2.4.0；§九仍写 V2.4.1 | `release_process_check.py` P1 已有；需扩到 README 全部路径 |
| App 版本 | `dgtf_app/server.py:74` `APP_VERSION` | README L14/19/313/375/379；`docs/app_version_latest.json` | README 仍有 2.16.624 | `scripts/app_version_check.py`（已存在，但只查部分锚点） |
| 门禁读数 | `docs/fast_gate_latest.json`、`v2_tests_latest.json`、`app_selftest_latest.json`、`acceptance_latest.json`、`fidelity_gate_latest.json` | README §四表格 + 顶部摘要 | 73/73、395/395 无源可对；85 的源不在 docs | 扩 `sync_readme_numbers.py` 的 pattern 覆盖率 |
| 四层探针 | `docs/probe_layer_goals_latest.json`（应 tracked） | README L32、L207 | 当前文件是 64；85 在 `outputs/`（gitignored） | 同上；新增“证据必须 tracked”检查 |
| 当前快照 | `docs/项目状态快照_<最新>.md` | README L17/L35/L395；`docs/README.md` L4/52/103/145-146 | 3 处指向 20261114，2 处指向 20261212 | 新增“当前快照唯一指针”检查 |
| 开源状态/许可 | 待决策后：`LICENSE` 首行 + `docs/OPEN_SOURCE.md` §0 | README L9/§八 | 二者矛盾 | 新增“README 许可语句必须与 LICENSE 首行一致” |
| 发布证据日期 | 各 `*_latest.json` 的 `iso` | README 括号里的日期 | L28 banner 日期 2026-11-12 与内容 2026-12 不符 | 同一 pattern 里一起同步 |

## 2. 扩 `scripts/sync_readme_numbers.py`（最小改动）

现状：每个 pattern 都用 `count=1`，只改第一处。改成“按锚点全量替换 + 覆盖检查”：

1. **去掉 `count=1`**：`fast_gate`、`App selftest`、四层探针、验收数字全部允许出现多次，全部改。
2. **新增 pattern：V2 tests**
   ```python
   pat_v2 = r"(\*\*)(\d+)( / )(\d+)( PASS（)(\d+)( 项检查，SKIP )(\d+)(）\*\*)"
   # 期望：f["v2_pass"], f["v2_total"], f["v2_checks"], f["v2_skips"]
   ```
   需要在 `_facts()` 增加 `v2_checks=int(v2.get("checks") or 0)`、`v2_skips=int(v2.get("skips") or 0)`。
3. **新增 pattern：门禁 395/395**
   ```python
   pat_fidelity = r"(门禁 )(\d+)(/)(\d+)"
   # 期望：fidelity_gate_latest.json 的 pass/pass
   ```
   需 `_load("docs/fidelity_gate_latest.json")`。
4. **新增版本路径替换**
   ```python
   pat_engine_path = r"dgtf_engine/dgtf_v2/engine/Meta-DGTF-V[\d.]+\.py"
   # 替换为最高版路径；同时替换 README 的命令行、目录表、§九
   ```
5. **新增 App 版本替换**：`2\.16\.\d{3}` → `docs/app_version_latest.json.version`（注意别误伤引擎 2.4.x）。
6. **新增快照替换**：`docs/项目状态快照_\d{8}\.md` → 最新快照文件名（`max(glob)`）。
7. **新增证据发布日期校验**：`（V([\d.]+) 复跑：4 case 共 (\d+) calls，墙钟 ([\d.]+)s` 的版本标签**保持人工**（脚本已有注释说明原因），但数字必须与证据一致；若证据 `meta.engine_version` 与标签不符，输出 `WARN` 而非静默。
8. **新增“证据必须 tracked”检查**：`subprocess.run(["git","ls-files","--error-unmatch", path])`；85 的 `outputs/...` 会直接 FAIL，逼着把证据搬进 `docs/`。

## 3. 单一事实源的落地顺序

| 步 | 动作 | 产出 | 风险 |
|---|---|---|---|
| S1 | 先决定 C01（开源/私有）与 C08（85 证据是否入库） | 决策记录 | 无 |
| S2 | 把 `outputs/_e2e_local/_layer_goals_probe_latest.json`（85）复制为 `docs/probe_layer_goals_latest.json`，旧 64 改名 `docs/history/probe_layer_goals_20261116.json` | tracked 证据 | 低；只新增/移动 docs 文件 |
| S3 | 按 §2 扩脚本；先 `--check` 看会报多少条 | 报错清单 | 低；只读 |
| S4 | 按 `C_patch_suggestions.md` 修 README；再 `--check` 应变绿 | README 改动 | 中；需 owner 审 |
| S5 | 把新检查接进 `fast_gate` 的 `readme_numbers` 项（已有）+ `release_process_check` P2 | 门禁变红能力 | 中；改门禁脚本需单独批准 |

## 4. 历史数字怎么处理（不删行）

- README 只保留**当前有效**一行；旧读数移到 `docs/releases/history/` 或 `docs/history/`，并在 README 用一句“历史读数见 …”指过去。
- 禁止在 README 同一节并列两套“当前”读数（C07/C08 就是这么来的）。
- `sync_readme_numbers.py` 的重写逻辑只作用于“当前行”，历史行由人工/归档脚本维护。

## 5. 明确不做的事

- 不新建 `VERSION` 文件作为第二套版本源（`NAMING.md` + 引擎文件 + `APP_VERSION` 已是三处硬锚点，加第四处只会更乱）。
- 不为了“看起来一致”删掉失败/未达标读数（`all` 0.5/0.75 必须保留）。
- 不在本轮直接改 README（C 任务只出建议；改 README 需 owner 批准）。
