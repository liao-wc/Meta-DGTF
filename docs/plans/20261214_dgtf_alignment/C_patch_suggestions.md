# C · README 补丁建议（已应用 2026-12-14）

- 日期：2026-12-14
- 说明：以下为**建议 diff 原文**；其中事实类已应用，许可证选择按 CD1 建议取“确认开源”。
- 实际应用结果见 `TOTAL_summary.md` §0；`LICENSE` 未改（本就是 Apache-2.0）。
- 行号基于 2026-12-14 当前 `README.md`（396 行，`b0994e21` + 工作区改动）。
- 标记 `[待决策]` 的 hunk 需 owner 先拍板，不能直接套用。

## 1. 开源/私有（C01）[待决策]

### 方案 A：确认开源（与 LICENSE / OPEN_SOURCE / README.en 一致）

```diff
@@ -362,11 +362,11 @@
 ## 八、私有、安全与运行数据
 
-- 仓库状态：**private**，不再公开。
-- 许可证：私有；未经授权不得复制、分发或公开。
+- 仓库状态：**public**（2026-11-28 起开源）。
+- 许可证：**Apache-2.0**（见 `LICENSE`、`NOTICE`）；可复制、修改、分发，需保留版权与许可声明。
 - App：2.4.1 为最终 App 版本；不再提升版本、不再构建公开安装包、不再发布 App Release。
 - 更新源：公开 manifest/raw URL 已移除，App 更新检查默认关闭（docs/update_config.json）。
 - 项目门户：已关闭，无公开 GitHub Pages。
 - 运行数据：dgtf_memory/、outputs/、runs/、cache/ 不入库。
 - 安全边界：App 默认仅监听本机；公网部署需自行加 TLS、认证、限流和独立服务账户。
 - 未来公开范围：仅允许独立的 engine-only 仓库和引擎 Release；不得直接公开本仓库。
```

> 注意：最后一行“不得直接公开本仓库”与“仓库已 public”仍然冲突。方案 A 需要同时改这一行，或明确写成“本仓库公开的是源码/文档；模型权重与运行数据不公开”。

### 方案 B：确认私有（与 §八 一致）

```diff
@@ -6,7 +6,7 @@
 > **开源状态（2026-11-28）**：本仓库已开源，许可证 Apache-2.0。源码、文档与验收证据随仓库分发；模型权重、运行记忆、密钥与用户数据不随仓库分发（边界见 [docs/OPEN_SOURCE.md](docs/OPEN_SOURCE.md)）。
->
+> **私有状态（2026-12-14 更正）**：本仓库为私有仓库，许可证为私有；未经授权不得复制、分发或公开。此前“已开源 Apache-2.0”的表述作废，`LICENSE` 与 `docs/OPEN_SOURCE.md` 需同步替换。
```
（方案 B 还必须改 `LICENSE`、`NOTICE`、`README.en.md`、`docs/OPEN_SOURCE.md`，影响 CI/徽章/Release，成本远高于方案 A。）

**建议**：选 A，并同步改 §八最后一行；因为 `LICENSE` 已是 Apache-2.0 全文、`OPEN_SOURCE.md` 与 `README.en.md` 也都按开源写。

## 2. 生产引擎路径（C02/C03）

```diff
@@ -163,13 +163,13 @@
 ### 跑一次
 
 ~~~bash
-python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py "你的问题"
+python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py "你的问题"
 
 # 四层各一圈
-python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py --route 0,1,both,all --rounds 1 "你的问题"
+python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py --route 0,1,both,all --rounds 1 "你的问题"
 
 # 质量/成本预设
-python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py -c configs/方案F-帕累托最优.yaml "你的问题"
+python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py -c configs/方案F-帕累托最优.yaml "你的问题"
 
 # 可判定优先（opt-in）
-python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py -c configs/方案Q-可判定优先.yaml "你的问题"
+python dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py -c configs/方案Q-可判定优先.yaml "你的问题"
 ~~~

@@ -311,7 +311,7 @@
 | 路径 | 是什么 |
 |---|---|
-| dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py | 当前生产引擎（App 2.16.624 冻结） |
+| dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py | 当前生产引擎（App 2.16.636） |
```

## 3. 版本号（C04/C05/C06）[C06 待决策]

```diff
@@ -372,10 +372,10 @@
 ## 九、当前收束
 
-- 版本：引擎 V2.4.1（App 2.16.624 最终冻结）
+- 版本：引擎 V2.4.6（App 2.16.636）
 ...
-- 当前状态：App 2.16.624 私有冻结；引擎 V2.4.1；门禁 395/395
+- 当前状态：App 2.16.636；引擎 V2.4.6；初衷保真门 396/396（`docs/fidelity_gate_latest.json`）
```

C06 的措辞（**待决策**）：把“App 已冻结在 2.4.1”改成——

```diff
-6. 引擎版本提交后打 V<版本>、engine-V<版本>；App 已冻结在 2.4.1，不再打 app-* 标签、不再构建或公开 App Release；
+6. 引擎版本提交后打 V<版本>、engine-V<版本>；App 功能自引擎 V2.4.1 起冻结（当前 `APP_VERSION=2.16.636`），不再打 app-* 标签、不再构建或公开 App Release；
```

## 4. 数字（C07/C09）

```diff
@@ -198,9 +198,9 @@
 | 门 | 结果 |
 |---|---|
 | fast_gate | **61 / 61 PASS** |
-| V2 tests_*.py | **73 / 73 PASS（1243 项检查，SKIP 0）** |
+| V2 tests_*.py | **79 / 79 PASS（1267 项检查，SKIP 1）**（`docs/v2_tests_latest.json`，2026-12-12） |
 | App selftest | **PASS 627 / FAIL 0** |
```

C09 已并入上面 §九 hunk（395 → 396）。

## 5. 四层探针两套数字（C08）[待决策]

前置：先把 85 的证据落库（`docs/probe_layer_goals_latest.json`），旧 64 移入 `docs/history/`。然后：

```diff
@@ -29,7 +29,7 @@
-> **2026-11-12 发布同步（引擎 V2.4.1 / App 2.11.270）**
+> **2026-12-14 状态同步（引擎 V2.4.6 / App 2.16.636）**
...
-| **四层目标探针**（route 0/1/0,1,both/0,1,all） | **64 / 64 PASS**（V2.4.3 复跑：4 case 共 476 calls，墙钟 753.5s；...）；层0 达成 ... all 未达成（0.5） |
+| **四层目标探针**（route 0/1/0,1,both/0,1,all） | **85 / 85 PASS**（V2.4.6 复跑：4 case 共 131 calls，墙钟 1658.5s；`docs/probe_layer_goals_latest.json`）；层0 未测出（excavate）/ 层1 受阻（settle=0.0）/ both 受阻（fuse=0.0）/ all 未达成（crystallize=0.500） |
```

并删掉 §四表格里的重复行（L207），或把它改成与顶部同一行（只留一处）。

## 6. 快照指针（C10/C11）

```diff
@@ -14,7 +14,7 @@
 - **当前版本**：V2.4.6（引擎 V2.4.6 / App 2.16.636；...）
 ...
-- **状态快照**：docs/项目状态快照_20261114.md
+- **状态快照**：docs/项目状态快照_20261212.md
@@ -392,4 +392,4 @@
 ## 版本与快照索引
 - 当前版本**：V2.4.6（引擎）
-- 状态快照：docs/项目状态快照_20261212.md
+- 状态快照：docs/项目状态快照_20261212.md（唯一当前快照；历史见 `docs/README.md` 索引）
```

## 7. 来源分享（C12）[待决策]

```diff
-Meta-DGTF-道生三阶模型源于用户与 DGTF 的长对话（分享 ID: 44iynplni6iqr4am3f），
+Meta-DGTF-道生三阶模型源于用户与 DGTF 的长对话（原始符号定义见
+`docs/history/Meta-DGTF-道生三阶模型-来源与定义.md`；历史分享链接已不可访问），
```

## 8. 同源文件（不属于 README，但同一事实源）

| 文件 | 建议 |
|---|---|
| `docs/README.md:4/52/103/145` | 删除“20261114 为当前快照”的三处表述，只保留一行指向最新快照 |
| `PROJECT_LAYOUT.md:103-110` | Engine 2.4.1 → 2.4.6；V2 tests 78 → 79；fast_gate 42/42 → 61/61；selftest 582 → 627 |
| `docs/PENDING_RELEASE.md` | 已有 `APP_VERSION` 自动区，建议把 README 版本行也纳入同一生成器 |

## 9. 应用顺序建议

1. owner 先定 C01/C06/C08/C12 四项。
2. 按 §2/§3/§7 改（纯事实替换，无争议）。
3. 按 §5 处理探针证据后再改 L32/L207。
4. 最后跑：
   ```bash
   python scripts/sync_readme_numbers.py --check
   python scripts/app_version_check.py
   python scripts/release_process_check.py --pre-tag --no-scripts
   ```
   三条全绿再提交。

## 10. 预计 diff 规模

- 改动行：约 30–40 行（不含 §八方案 B 的连锁改动）。
- 风险：全部为文档；不动引擎/门禁代码。唯一有运行影响的是 `docs/probe_layer_goals_latest.json` 替换（只影响读数，不影响引擎）。
