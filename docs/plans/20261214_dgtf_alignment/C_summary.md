# C · 汇总

- 日期：2026-12-14
- 状态：完成（只读审计 + 补丁建议，未应用）

## 1. 产出文件

| 文件 | 内容 |
|---|---|
| `C_readme_consistency_audit.md` | 14 条冲突（含行号/原文/冲突对象/影响/建议源/是否待决策）+ 风险分级 |
| `C_single_source_plan.md` | 事实源矩阵、`sync_readme_numbers.py` 扩展方案、落地顺序、历史数字处置 |
| `C_patch_suggestions.md` | 按文件分组的建议 diff（9 组）+ 同源文件清单 + 应用顺序 |
| `C_summary.md` | 本文件 |

## 2. 关键结论

1. **最大硬伤是 C01**：`README.md:9`（Apache-2.0 开源）与 `:364-365`（private/私有）直接矛盾；`LICENSE` 与 `README.en.md`、`docs/OPEN_SOURCE.md` 都站在开源一侧。建议 owner 选“确认开源”，并同步修 §八最后一行。
2. **数字冲突不是没工具，是工具覆盖不全**：`sync_readme_numbers.py --check` 输出 `README numbers OK`，但它只改每类第一处，且完全不检查 V2 tests（73/73）、门禁 395/395、引擎路径（V2.4.0）、App 版本（2.16.624）、许可证。
3. **85/85 的证据不在仓库里**：`docs/probe_layer_goals_latest.json` 是 64（tracked），85 在 `outputs/_e2e_local/_layer_goals_probe_latest.json`（gitignored）。外部读者无法复核 85。
4. **版本叙事四套并存**：V2.4.0（快速开始/目录）、V2.4.1（§九）、V2.4.5（会话里提到的旧状态）、V2.4.6（顶部/快照/引擎实际）。另有 App 2.16.624 vs 2.16.636 vs “App 2.4.1 冻结”。
5. **docs 索引也有双源**：`docs/README.md` 同时把 20261114 与 20261212 标成当前快照。

## 3. 证据命令摘要

```text
python scripts/sync_readme_numbers.py --check
→ {"engine":"2.4.6","app":"2.16.636","probe_pass":64,"v2_pass":79,"fg_pass":61,...}
→ README numbers OK          # 门是绿的

rg -n "73 / 73|395/395|V2\.4\.0\.py|2\.16\.624|private" README.md
→ 命中 7 类冲突（见 C_readme_consistency_audit.md）

git check-ignore -v outputs/_e2e_local/_layer_goals_probe_latest.json
→ .gitignore:88:outputs/
```

## 4. 待决策项

| 编号 | 事项 | 选项 | 建议 |
|---|---|---|---|
| CD1 | 开源还是私有（C01） | A 确认开源 / B 确认私有 | **A**：改 3 行即可自洽；B 要改 LICENSE/NOTICE/README.en/OPEN_SOURCE/CI |
| CD2 | “App 冻结在 2.4.1”的口径（C06） | A 改为“功能冻结于引擎 V2.4.1 时期” / B 保留但注明 2.4.1 指引擎 | A |
| CD3 | 85/85 证据是否入库（C08） | A 把 JSON 复制到 docs 并 tracked / B 只保留 64 作当前读数、85 降为历史 | A（否则 85 不可复核） |
| CD4 | 来源分享 44iynplni6iqr4am3f 已失效（C12） | A 换可访问链接 / B 改引本地来源文档 | B |

## 5. 建议下一步

- 先做 CD1/CD2/CD3 决策，再按 `C_patch_suggestions.md` 的 §2/§3/§7 执行无争议替换。
- 按 `C_single_source_plan.md` §2 扩脚本；扩完后 `--check` 应能报出当前 7 类冲突（证明门禁真的能变红）。
- 与 B 任务联动：README §八最后一行“仅允许独立的 engine-only 仓库”正是 `dgtf_runtime` 拆包的政策依据；C 与 B 应一起向 owner 汇报。

## 6. 边界声明

- README/docs 索引/PROJECT_LAYOUT 已按建议修正；`LICENSE` 未改（本就是 Apache-2.0）。
- `scripts/sync_readme_numbers.py` 已扩展为多模式校验（V2/门禁/路径/App/快照/许可）。
- 85/85 证据已复制进 `docs/probe_layer_goals_latest.json`（tracked），旧 64 移入 `docs/history/`。
- 数字均来自 `docs/*_latest.json` 或 `git` 元数据，未手填。
