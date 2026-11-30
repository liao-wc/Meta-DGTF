# SA 最终验收汇总（2026-11-30）

## 1. 版本与运行

```text
App：2.16.183
引擎：V2.4.5
SA：V0.14.0
warnings：[]
自主 daemon：running=true，state=idle
余额看板：约 ¥6.29
```

## 2. 本地优先

```text
DGTF_BUDGET_MODE=local_first
DGTF_LOCAL_BONUS=2.0

闲聊链：local_hybrid → engine → mission → remote → ...
工具链：engine → mission → remote → local_hybrid → dsh → ...

local_only（可选，UI 可选）：
  chat：local_hybrid → engine → mission
  tools：engine → mission
  云端全部排除
```

实测：

```text
普通知识问答：10–11s，backend=local_hybrid，无云调用，答案正确
local_only 端到端：11.3s，仅 1 条 local_hybrid attempt
本地混合预热：启动预热 + 每5分钟保活
本地探针：磁盘 168ms / 窗口 58ms / CPU 120ms
```

## 3. 云端臂与混合策略

```text
cloud_arm ok
  direct_model=deepseek-chat，direct_tokens=59
  plan_arm=cloud，plan_tokens=1255

hybrid_shared_task ok
  det=match / cloud=match / cloud_tokens=624

hybrid_file ok
  det=match / cloud=match
```

## 4. 自主 daemon

```text
3 步只读 mission：
  状态 / 磁盘 / 窗口
  26.7s
  status=done，step=3，history=3
  last_output=可见窗口 6 个
```

## 5. App UI

```text
Mission 快动作：状态/窗口/进程/磁盘/CPU内存/最新报告
真实 UI 截图：docs/reports/ui_agent_panel_20261130.png
预算模式 UI：默认/local_first/local_only/balanced/frugal/premium
  localStorage 记忆上次选择
```

局限：快动作真实点击后的字段回填尚未完成（点击后 Agent 面板关闭）。

## 6. 全量测试

```text
App 自检：618 PASS / 0 FAIL
MCP 验收套件：18/18 全绿
external_client 24 / app_sa 38 / app_desktop 28
desktop_chain / UIA / Office / record 全 ok
closed_loop / mutual_supervision / evolution 全 ok
browser_internet / desktop_parallel / cleanup 全 ok
```

## 7. 已知缺口

```text
1. Mission 快动作真实点击字段回填未验收；
2. local_hybrid 首问约 10s，尚未压到 <5s；
3. 复杂自主任务规划仍依赖模型/网络；
4. Douyin day2/day3 内容按约束未操作；
5. 余额约 ¥6.29，云端重任务需控制。
```

## 8. 证据索引

```text
docs/reports/app183_full_acceptance_20261130.md
docs/reports/app183_keepalive_20261130.md
docs/reports/app182_budget_persist_20261130.md
docs/reports/app181_budget_ui_20261130.md
docs/reports/local_only_e2e_20261130.md
docs/reports/app180_mission_ui_shot_20261130.md
docs/reports/ui_agent_panel_20261130.png
docs/reports/sa_autonomy_3step_20261130.md
docs/reports/SA_HANDOFF_20261130.md
```
