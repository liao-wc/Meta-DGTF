# Super-Agent V2 独立主链验收（2026-11-10）

## 目标

将 B（DGTF V2 生产主链）的结构经验与 A（Super-Agent 编排链）合并成 Super-Agent V2 主链；单独开发 Super-Agent 项目；先不关联 B；继续完善并接入 App。

## 完成内容

### 1. 独立 V2 主链

- src/v2_mainchain.py
- 合并 0/1/both/all 层结构 + 阶段/工具/复核
- 支持 review/repair、lane 重试、落盘

### 2. 无 B 依赖

- 移除 Agent 项目 dgtf_engine / dgtf_app
- 移除主项目 src/_engine
- 移除 runtime_factory / v2_loader / v2_team_runner
- 移除旧 backend=v2
- standalone_no_b_audit：PASS
  - 源文件无 dgtf import
  - 运行时 dgtf_v2=False / dgtf_engine=False

### 3. 独立项目

- src/v2_chain_tools.py
- src/v2_chain_runner.py
- src/v2_chain_cli.py
- 可用 workspace / llm / auto
- CLI 可独立运行

### 4. App 接入

- 对话框 backend=dry / v2main
- v2main 实时 phase/tool_call/tool_result/review/final
- V2主链 / V2主链LLM / V2历史 / V2统计 / V2健康 / V2详情 / V2导出
- v2main 对话框 UI E2E：PASS

## 验证

| 项 | 结果 |
|---|---|
| Agent 测试 | OK（skipped=1） |
| standalone_no_b_audit | PASS |
| App Agent 测试 | 9 PASS |
| App 全量检查 | PASS |
| Super Agent E2E | 8/8 PASS |
| v2main 对话框 UI E2E | PASS |
| App 版本一致性 | PASS（2.4.99） |
| LLM 模式 | 多任务 done（Super-Agent_API_KEY） |

## 版本

- Super-Agent：V0.10.59
- App：2.4.99
- 主仓 HEAD：5308cc3 之后
- B 生产引擎：主项目 dgtf_engine 保留（DGTF 自身），未修改

## 边界

- Super-Agent 包不再 import B
- 主项目 dgtf_engine 仍属于 DGTF 自身
- V1 主链未修改
- 未执行 git push

## 残余

- 主项目仍有 DGTF 生产引擎目录（非 Super-Agent 包）
- 部分历史文档/脚本仍提到旧 v2
- Agent 测试有 1 个 skip（B 依赖测试已移除）
