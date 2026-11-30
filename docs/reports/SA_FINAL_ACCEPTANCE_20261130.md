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

## 9. 新增 Mission 能力（2026-11-30）

```text
screenshot：截屏 12.4s，1920x1080 PNG
read_file：读取文件 step=1，正文输出
list_dir：列出目录 9.3s
web_fetch：读取网页 12.7s，标题/正文
office_read：Excel/Word 直读（python-docx/openpyxl）
动作去重：重复动作只执行一次
```

## 10. 自我反馈记忆

```text
dgtf_memory/self/journal.jsonl
autonomy_mission 记录 31 条
最新：读取网页 example.com，done，step=1
```

## 11. 真实 UI 点击

```text
Mission 快动作“磁盘”点击后：
  目标=检查系统磁盘剩余空间并报告
  步数=1
  actions=[{"op":"disk_probe"}]
截图：docs/reports/ui_after_disk_preset_20261130.png
```

## 12. 最终回归（2026-11-30 13:40）

```text
App 自检：618 PASS / 0 FAIL
MCP 套件：18/18 全绿
App：2.16.184
warnings：[]
```

## 13. 受控自迭代

```text
propose：
  docs/reports/self_iteration_merge_probe_20261130.md
  test_cmd: python -c "print('ok')"
  status=pending_approval
  iteration_id=iter-20261130-140613-b29091

decide approve=true：
  status=merged
  worktree commit=1e618128
  merge commit=cfcd0bb1

验证：主工作区文件存在，worktree 清理，git clean
```

## 14. 本地回答

```text
目标：本地回答：用一句话解释什么是光合作用
local_answer → Forge 4B
done，step=1
答案正确，不静默上云
```

## 15. Office 直读

```text
Excel：A1=MISSION_OFFICE_OK，done
Word：MISSION_WORD_OK，done
直读：openpyxl / python-docx
COM 仅兜底
```

## 16. App 2.16.188 最终状态

```text
App：2.16.188
自检：618 PASS / 0 FAIL
warnings：[]
MCP 套件：18/18
```

## 17. 本地快答 UI

```text
点击“本地快答” → 结果框：
  local_hybrid · 1708ms
  正确回答
证据：docs/reports/ui_local_answer_result_20261130.png
```

## 18. 显式云臂

```text
backend=cloud
774ms，done，答案正确
local_first 下显式云臂仍可用
```

## 19. 在线心跳

```text
daemon age=6.1s，ticks=456
guardian age=1.6s，ticks=3311，stopped=false
```

## 20. 快动作入口

```text
状态 / 窗口 / 进程 / 磁盘 / CPU内存
文件 / 网页 / 最新报告 / 截屏 / 本地快答
```


## 21. P0-P3 计划收口（App 2.16.189）

```text
P0 UI 自动化：SA 模式 auto 3/3，测试页自动关闭，用户 tab 不变
P1 规划预算：plan_budget_s，超时 blocked/plan_timeout，plan_ms=1000
P2 余额守卫：balance_guard，402 drill 6/6，balance 15+15
P3 连续性：/api/sa/self/continuity，limits=5，task_stats
新增单测：8 passed
完整 MCP 套件：18/18
App 自检：618 PASS / 0 FAIL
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
