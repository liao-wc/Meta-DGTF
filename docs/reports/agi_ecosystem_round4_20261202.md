# AGI 生态闭环 · 第 4 轮：双源检索 + 安全自愈

## 新增

### 官方文档 + GitHub 双源

- 官方文档注册表：React/Vite/TypeScript/Vitest/Playwright/Python/FastAPI/SQLite/Docker/GitHub Actions/Rust；
- 研究回答同时引用官方文档与 GitHub 候选；
- 官方链接注入 research LLM 提示。

### 研究笔记反哺交付

- research_notes.jsonl 记录问题/候选/结果；
- ecosystem brief 附带最近研究问题；
- 交付 LLM 上下文包含生态 brief。

### 安全自愈

`生态修复` 自动执行安全动作：
- 补 traces/research_notes/lessons 文件；
- app_flapping → cooldown marker（不重启）；
- dsh 离线 → 深度健康探测；
- 不可逆动作仅计划/人工。

## 实机结果

```text
修复前：81/100 balanced
安全动作：
  ensure agent_traces/events.jsonl
  ensure learning/research_notes.jsonl
  ensure learning/lessons.jsonl
  cooldown_marker
  dsh_health_probe ok=true state=ok
修复后：88/100 balanced
证据：docs/reports/ecosystem_repair_20261202_212719.md
```

## 测试

```text
test_research_answer_task PASS
test_ecosystem_graph_and_brief PASS
test_ecosystem_task PASS
test_ecosystem_repair_task PASS
```

## 说明

测试文件曾因整文件读写截断丢失 2 个生态测试；已从 git 历史恢复并按定向追加方式补回。