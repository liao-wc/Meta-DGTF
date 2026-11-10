# Super Agent Round 200 审计（2026-11-10）

## 版本

| 项 | 值 |
|---|---|
| Agent | V0.10.40 |
| App | 2.4.32 |
| Engine | Meta-DGTF-V2.4.1 |
| 主仓 HEAD | 4a8997c |
| App health | 2.4.32 |
| Agent team health | V0.10.40 |

## 能力规模

- 52 features / 79 tools
- 4 子 Agent：0 / 1 / both / all
- 单入口 Super Agent，事件全部落在 App 对话

## 本轮回归

| 项 | 结果 |
|---|---|
| Agent 测试 | 101 PASS |
| App Agent 测试 | 9 PASS |
| App 全量检查 | PASS |
| Super Agent E2E | 8/8 PASS |
| 审批 UI E2E | 4/4 PASS |
| 历史回放 E2E | 3/3 PASS |
| 确定性能力评测 | 23/23 PASS |
| 真实 v2 质量评测 | 5/5 PASS（历史证据） |
| 真实 v2 多文件缓存 | cache_hits=6 PASS |
| App 缓存率/健康分 | 0.179 / 86 good |
| 512 并发 | 512/512 PASS |
| 1024 + 4096 backlog | 失败（403 refused），已回退 |

## 核心能力

- 文件 / Shell / 后台 Shell / 交互 Shell
- Git / 计划 / 回退 / 差异
- Office / PDF / 图像 / 音频 / 视频元数据 / 归档
- HTTP / 浏览器导航/表单/上传/下载/HTML/PDF / 截图
- MCP tools/resources/prompts + Sampling + Elicitation（App 交互）
- 定时任务：interval / daily / cron / 自然语言 / 时区 / 并发 3 / 错过补偿 / 安全默认
- 长期记忆 / 检查点续跑
- 写门禁 / 自动重试 / 幂等编辑 / 明确复核 / 严格输出
- 跨阶段读取缓存（短文件/并发/路径归一化），真实多文件 6 命中
- 只读工具裁剪 78 → 58
- App：能力清单 / 统计洞察 / 趋势 / 健康评分 / 成本 / 缓存趋势图 / CSV 下载 / 工具明细 / 预览 / Elicitation / 重试

## 已知缺口

1. 图像 OCR / 音频转写已接入；合成样本 OCR 3/3、ASR 1/3；低置信度已标记 low_confidence。
2. 持久交互终端 API + App 面板已实现；UI E2E PASS；5 会话命令并发 3.2s；空闲 30 分钟自动清理；会话删除 UI PASS（textContent）。
3. 1024 同时连接已通过 HTTP 256 工作线程池：1024/1024 PASS（65.41s）；512 回归 PASS（33.84s）。
4. 全链路离线审计 PASS；质量回放 ready=10/128、verified=1/128，真实质量仍是缺口。
5. 定时任务 allow_unsafe 已有 App「定时写」勾选+确认；真实 v2 写文件 done。
6. 成本窗口/计费模型尚未结算。

## 证据

- docs/super_agent_eval_latest.json（23/23）
- docs/super_agent_llm_eval_latest.json（5/5）
- docs/agent_cache_pressure_e2e_latest.json（cache_hits=6）
- docs/agent_cache_hit_e2e_latest.json
- docs/agent_schedule_nl_e2e_latest.json
- docs/agent_stats_csv_e2e_latest.json
- docs/agent_schedule_concurrency_e2e_latest.json
- docs/agent_schedule_missed_e2e_latest.json
- docs/app_audit_latest.json
- docs/super_agent_round200_snapshot.json

## 结论

核心 DSH 类能力与 App 闭环已完成并通过回归；
OCR/ASR、App 实时终端、1024 并发、真实全链质量仍为缺口，目标保持 active。
