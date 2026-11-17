# DGTF Super-Agent V2

独立 Super-Agent V2 主链项目。当前不再单独开发，作为主项目内的高内聚子项目维护。

## DGTF 完整架构（V0.12.0）

从 App 2.13.0 起，主入口（`/api/super_agent/unified/run`，`dispatch=true`）走 11 层：

```text
哲学 → 符号方法 → 交互 → 编排 → oracle → 引擎
→ 输出调度 → 发布前五段审计 → 产物发布 → 发布后验收 → 外部验证
```

- 实现：`src/dgtf_arch/`（16 个模块，纯函数可单测）
- 内核：`src/dgtf_v2_port/`（dgtf_v2 完整移植：133 模块 + V2.4.1 引擎快照，`scripts/port_dgtf_v2_kernel.py` 可重放）
- 文档：`docs/super_agent_architecture.md`；ADR：`docs/dgtf_architecture_adoption_20261117.md`
- 回滚：`DGTF_SA_ARCH=0`
- 旧链（`dispatch=false` / `team` / `v2` / `local`）终态由 `wrap_terminal_run` 补架构信封（legacy=true）。

## 目录分类

- src/   Python 包（主链、工具、运行器、CLI）
- tests/             115 个单元测试与 fixtures
- docs/              主链设计、验收、归档说明
- scripts/           独立审计脚本
- runs/              运行产物（gitignore）

## 主链入口

    python -m src.v2_chain_cli --task "检查工作区" --mode workspace

## 测试

    python -m unittest discover -s dgtf_super_agent/tests -t dgtf_super_agent

## 边界

- v2main 不导入 dgtf_engine / dgtf_v2
- 主项目 dgtf_engine 保留为 DGTF 自身生产引擎
- App 通过 sys.path 注入 dgtf_super_agent 后导入 src