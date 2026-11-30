# SA App 链路最终交接（2026-11-30 · App 2.16.175）

## 交付状态
```text
App：2.16.175（tag v2.16.175）
warnings：[]
自主 daemon：running=true，state=tick
git：main clean，head=b9c8171e（本轮最终提交以最新为准）
普通模式：未改动（App 2.16.166 已回退）
```

## 核心实测
```text
SA 自我状态：187–197ms，backend=sa_core
云端短任务：396–729ms，backend=cloud/deepseek-chat
窗口列举：193ms–1.1s
窗口最小化/还原：528ms/463ms
文件读取：795ms
确认命令：997ms（审计）
sa-desktop MCP：1.44s（进程内）
Excel/Word 写读：6.7s/5.7s，verified
互联网读取：880ms
自主 mission：12.3s done（只读/模板/通用只读兜底）
记忆写入：19.5s，notes/autonomy.md +1 行
mission journal：autonomy_mission seq2532
feedback：987ms→19ms；autonomy：923ms→10ms
sessions：118ms / total=10352；search 77ms / total=835
能力审计：95.8（仅 Douyin 内容缺失，按约束不做）
```

## 主要修复/改动
```text
- SA self_kernel：在线状态优先、动作任务排除
- SA unified：窗口/文件/Excel/Word/命令/MCP/浏览器回退快路径
- SA stdin：MCP 20s 浏览器超时
- 自主 mission：read_file/list_dir、只读命令白名单、确定性只读规划、终态 journal
- 面板缓存：feedback 5s、autonomy 启动预热
- 能力审计：winget ffmpeg/jq 识别；安装 python jq
```

## 已知缺口
```text
1. 共享 browser MCP DOM/点击已修复
   （tabs_get 选中 + page_click_text）；多标签复杂页面未全面验证。
2. 非只读/复杂通用规划仍可能慢；
   显式 actions/模板/常见只读目标已闭环。
3. self_iteration 的 merge_head 与主仓同步性待审计。
4. Douyin day2/day3 真实内容按约束不操作。
```

## 复现命令
```text
健康：GET https://127.0.0.1:8765/api/health?t=TOKEN
SA 状态：POST /api/super_agent/unified/run
云端：POST 同上，body backend=cloud
只读 mission：POST /api/agent/mission
面板：GET /api/sa/feedback?limit=10
       GET /api/autonomy/status
审计：MCP sa_capability_audit
```

## 最后补入能力（Round 136–141）

```text
浏览器共享 MCP：
  browser_mcp.goto 后 tabs_get 选中
  sa_browser_page DOM 可读
  page_click_text 按文本点击
  page_click/page_type 均可用

受控自迭代（Python + App）：
  POST /api/self/iterate
  propose → pending_approval
  decide(approve=true) → merged，merge_head 主仓可解析
  decide(approve=false) → rejected，worktree 丢弃，HEAD 不变
  rollback → rolled_back，文件撤销
  gitignore 路径 → path_ignored 明确拒绝

能力审计：
  score 95.8
  仅 Douyin day2/day3 内容缺失（按约束不操作）
```

## 最终提交

```text
15d16152 docs(sa): App self-iteration reject evidence
ec8f6800 docs(sa): App self-iteration e2e evidence
54b2548a docs(sa): controlled self-iteration e2e evidence
55f16ad4 fix(sa): reject ignored paths in self iteration propose
61fa2fd6 fix(sa): select browser tab before visible DOM reads
05c3eb75 fix(sa): page-level click by text for browser MCP
```

## 完整 MCP 验收套件（2026-11-30 10:21）

```text
scripts/mcp_acceptance_suite.py
ok=true（18/18 全绿）

external_client   24 tools
app_sa            38 tools
app_desktop       28 tools
desktop_chain     ok
desktop_uia       ok（tree 49，ValuePattern）
desktop_office    ok（Excel/Word 回读）
desktop_record    ok（clip 235KB / long 254KB）
closed_loop       ok（file/cmd verified）
mutual_supervision ok
desktop_context   ok（6 windows）
evolution         ok（generation 9）
cloud_arm         ok（direct 59 / planner 1259 tokens）
browser_internet  ok（Example Domain）
desktop_parallel  ok（3 tasks，6 windows，30 processes）
hybrid_shared_task ok（det=match，cloud=match，675 tokens）
hybrid_file       ok（det=match，cloud=match）
cleanup           ok（无残留）
shared_mcp        ok（sa_status / sa_memory_health）
```

hybrid desktop 失败修复：

```text
前台标题为空（explorer.exe）时，
deterministic 复核改用 pid + 窗口数确认；
重跑 det=match，cloud=match。
```

## 恢复后新增能力（2026-11-30 10:10–10:30）

```text
通用只读 mission 确定性动作：
  status_probe  → SA/daemon/guard 心跳
  window_list   → 可见窗口列表
  process_list  → 运行进程列表

实测：
  “检查本机 SA 运行状态并报告”  12.3s done
  “列出当前可见窗口标题”        12.3s done（6 窗口）
  “列出当前运行的进程”           done

hybrid 共享任务：
  前台标题为空时用 pid+窗口数复核；
  desktop：det=match，cloud=match
  file：det=match，cloud=match

完整 MCP 验收：18/18 全绿（ok=true）
App 自检：618 PASS / 0 FAIL
```

## 恢复后继续（2026-11-30 10:10–10:40）

```text
通用只读 Mission 确定性动作：
  status_probe   SA/daemon/guard 心跳
  window_list    可见窗口
  process_list   运行进程
  disk_probe     磁盘剩余/总容量
  read latest docs/reports 最新报告
  write_file     显式“写入文件 X 内容 Y”（workspace-write+allow_write）

实测：
  状态 mission        12.3s done
  窗口 mission        12.3s done（6 窗口）
  进程 mission        done
  磁盘 mission        12.4s done（190.5/343.3GB）
  最新报告 mission    12.4s done，输出正文
  文件写入 mission    23.5s done，文件内容正确

App UI 真实发送：
  共享浏览器打开 App → Super Agent → 输入问题 → 开始深究
  会话 auto-mx05j16l，n=4，status=done
  activity 记录 window_list 工具调用

浏览器多标签：
  打开 example.com/example.org，tabs 2 个，关闭后 tabs=[]

完整 MCP 验收：
  二次运行仍 18/18 全绿（ok=true）

清理：
  两个 Example Domain 测试页已关闭，
  保留 App/Bing/DeepSeek 用户页。
```

### 系统资源 Mission

```text
system_probe：
  “检查当前 CPU 和内存使用情况” → 12.3s done
  输出 CPU 42.7%；内存 20.84/31.88GB（65.4%）

已具备的确定性 Mission 动作：
  status_probe / window_list / process_list /
  disk_probe / system_probe / latest-report / write_file
```

### 稳定性补强（2026-11-30 12:00）

```text
自主 mission 单步硬超时：
  state.step_timeout_s（默认90s）
  超时记录“执行超时（Ns）已放弃本次返回”
  实测：step_fn sleep5 + timeout1 → 1.0s blocked

浏览器 DOM 自动等待：
  sa_browser_page 空快照自动重试（最多6×0.8s）
  本地测试页 25ms 可读；
  example.com 空因无可见交互节点，不是等待问题

App API 已暴露 step_timeout_s 参数
```

## App 2.16.176 本地优先与 Mission 快动作

```text
App：2.16.176
自检：618 PASS / 0 FAIL
本地优先：DGTF_BUDGET_MODE=local_first，DGTF_LOCAL_BONUS=2.0
route 示例：engine → mission → remote → dsh → ...
Mission 快动作：状态/窗口/进程/磁盘/CPU内存/最新报告
意图修复：混合系统打法 2.3s 本地概念回答
```

## 最终复验（App 2.16.176 + local_first）

```text
MCP 验收套件：18/18 全绿
App 自检：618 PASS / 0 FAIL
本地优先 plan：engine → mission → remote → dsh
本地概念问答：190ms
Mission 快动作：状态/窗口/进程/磁盘/CPU内存/最新报告
```

### App 2.16.177：本地优先短问答

```text
短问答跳过 11 层审计 → backend_dispatch(local_first)
local_hybrid（Forge 4B / wackMall 35B）闲聊权重最高
工具任务仍 engine/mission 优先
忽略非本地 preferred

实测：普通知识问答 14.2s，local_hybrid 5634ms，答案正确，无云调用
App 自检：618 PASS / 0 FAIL
```

### App 2.16.177 最终验收

```text
MCP 套件：18/18 全绿
App 自检：618 PASS / 0 FAIL
本地短问答：14.2s，local_hybrid 5634ms，无云调用
App 2.16.177，warnings=[]
```

### App 2.16.178 本地确定性探针

```text
磁盘/CPU/窗口/进程/状态问答：58–168ms，sa_core
普通知识问答：25.4s，local_hybrid，答案正确
App 自检：618 PASS / 0 FAIL
App 2.16.178，warnings=[]
```

### App 2.16.179 本地混合预热

```text
启动后台预热 local_hybrid
首次普通问答：25.4s → 10.1s
local_hybrid 3497ms，答案正确，无云调用
App 自检：618 PASS / 0 FAIL
本地-only 路由模式已提供（local_only）
```

### App 2.16.180 Mission 面板可见性

```text
自主任务面板从隐藏区移到 Agent 面板顶部
App 自检：618 PASS / 0 FAIL
浏览器真实面板点击仍未完成（DOM 为空）
```

### local_only 端到端

```text
App unified run budget_mode=local_only
11.3s，local_hybrid 4339ms，仅本地 attempt，无云调用，答案正确
```

### Mission 快动作真实 UI

```text
App 2.16.180 Agent 面板截图：
  自主任务 → 快动作 → 状态/窗口/进程/磁盘/CPU内存/最新报告 可见
证据：docs/reports/ui_agent_panel_20261130.png
余额看板：¥6.61
```

### App 2.16.181 预算模式 UI

```text
Super Agent 配置页：预算模式（本次生效）
  默认 / local_first / local_only / balanced / frugal / premium
聊天 payload 带 budget_mode，不写配置
App 自检：618 PASS / 0 FAIL
服务端 BUDGET_HTML=True
```

### App 2.16.182 预算模式记忆

```text
预算模式 UI + localStorage 记忆
聊天 payload 自动带 budget_mode
App 自检：618 PASS / 0 FAIL
服务端 BUDGET_PERSIST=True
```

### App 2.16.183 本地混合保活

```text
local_hybrid 启动预热 + 每5分钟保活
App 自检：618 PASS / 0 FAIL
真实点击验收仍失败（点击后面板关闭）
```

### App 2.16.183 完整验收

```text
MCP 套件：18/18 全绿
cloud_arm ok（direct 59 / planner 1255）
hybrid_shared_task det/cloud match（624 tokens）
hybrid_file det/cloud match
App：2.16.183，warnings=[]
```

### 自主 daemon 三步 Mission

```text
daemon running=true，state=idle
3 步 mission（状态/磁盘/窗口）：
  26.7s done，step=3，history=3，stop=budget_steps
  last_output=可见窗口6个
```

### Mission 快动作真实点击

```text
点击“磁盘”按钮（坐标 379,674）
目标=检查系统磁盘剩余空间并报告
步数=1
actions=[{"op":"disk_probe"}]
截图：docs/reports/ui_after_disk_preset_20261130.png
余额 ¥6.09
```

### App 2.16.184 截屏 Mission

```text
screenshot 只读动作 + 快动作“截屏”
mission：12.4s done，1920x1080 PNG
App 自检：618 PASS / 0 FAIL
```

### 文件 Mission 与去重

```text
读取文件 <path> → read_file
列出目录 <path> → list_dir
重复动作自动去重
实测：done，step=1，actions=1，输出正文
```

### web_fetch Mission（互联网）

```text
只读 web_fetch：读取网页 https://example.com
12.7s done，step=1，标题/正文正确
executor 测试 6 passed
```

### 自我反馈记忆

```text
dgtf_memory/self/journal.jsonl
autonomy_mission 记录 31 条
最新：读取网页 example.com，done，step=1
```

### Office Mission（Excel 读取）

```text
读取Excel文件 tmp/mission_excel.xlsx
done，step=1，office_read
输出 MISSION_OFFICE_OK
修复 tmp 启发式误加 list_dir
```

### Office 直读后完整验收

```text
MCP 套件：18/18 全绿
desktop_office Excel/Word 全 ok
cloud_arm / hybrid 双 match
App 2.16.184
```

### 本地回答 Mission

```text
“本地回答：<问题>” → local_answer
done step=1，Forge 4B 正确作答
不静默上云
```

### 受控自迭代 e2e

```text
propose（docs 无害变更 + py 测试）→ pending_approval
decide approve=false → rejected
worktree 清理，主分支未改动
```

### 最终完整验收

```text
MCP 套件：18/18 全绿
cloud_arm / hybrid / desktop_office 全 ok
App 2.16.184
```

### app_launch Mission（打开应用）

```text
“打开记事本” → app_launch
workspace-write，done step=1
Notepad 已启动并清理
```

### 余额兜底与云端→本地

```text
余额测试更新到 local_first 默认：
  test_remote_balance：15/15
  test_native_balance_fallback：15/15
欠费 remote 被剔除，本地兜底
```

### context_probe Mission（情境感知）

```text
“查看当前前台窗口和剪贴板” → context_probe
done step=1：前台窗口/进程/光标/剪贴板/自主状态
```

### App 2.16.185 本地快答 API

```text
POST /api/sa/local_answer
3.58s，local_hybrid，答案正确，<5s
App 自检：618 PASS / 0 FAIL
```

### App 2.16.186 本地快答 UI

```text
SA 任务面板“本地快答”按钮
调用 /api/sa/local_answer（3.58s）
App 自检：618 PASS / 0 FAIL
```

### 本地快答按钮点击

```text
坐标点击 (772,674) 命中按钮并高亮
API /api/sa/local_answer：3.58s，local_hybrid，正确
UI 日志答案未在可视区域捕获（未完全验收）
```

### 本地快答 UI 完整闭环

```text
点击“本地快答” → 结果框显示
  local_hybrid · 1708ms
  你好！有什么问题我可以帮助你吗？
截图：docs/reports/ui_local_answer_result_20261130.png
```

### App 2.16.187 最终完整验收

```text
MCP 套件：18/18
cloud_arm / hybrid / office 全 ok
App 自检 618，warnings=[]
本地快答 UI：1708ms
```

### 显式云计算臂

```text
task=用一句话解释什么是量子纠缠
backend=cloud
774ms，done，答案正确
local_first 下显式云臂仍可用
```

### SA 在线心跳（13:55）

```text
daemon age=6.1s ticks=456
guardian age=1.6s ticks=3311 stopped=false
goals done=698 / total=882
```

### 混合策略时延矩阵

```text
同一问题：
  本地快答 2876ms local_hybrid
  显式云臂 706ms cloud
  默认 local_first 9.2s local_hybrid
三条路径均正确
```

### 受控自迭代合并

```text
propose → test → worktree commit → approve → merge
iteration_id=iter-20261130-140613-b29091
status=merged
merge commit cfcd0bb1
主工作区文件存在，worktree 清理
```

## 停止条件

```text
按用户要求：余额不足或 09:00 后停止。
当前时间 08:31；到点只做最终健康确认，不再改代码。
```