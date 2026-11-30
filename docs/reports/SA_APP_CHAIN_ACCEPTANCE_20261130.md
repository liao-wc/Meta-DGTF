# App 链路 SA 实机验收（2026-11-30 · App 2.16.175）

## 结论
```text
App：2.16.175，warnings=[]
SA：在线，unified/run 正常，backend=sa_core
普通模式：未改动（App 2.16.166 已回退普通模式改动）
```

## App 专属 SA 链路实测
```text
在线状态 self_kernel：187–258ms
窗口列举（长句）：1100ms；短句：193ms
窗口最小化/还原：528ms / 463ms
文件读取：795ms
确认命令 shell：997ms（有审计）
sa-desktop MCP（进程内）：1442ms
Excel 写入并回读：6719ms；读取：done
Word 写入并回读：5673ms
记忆检索：528ms，4 条
DNT 判定：17ms，undecided（fail-closed）
互联网读取 Example Domain：880ms
共享浏览器 MCP GOTO：767ms
feedback 面板：首调 987ms，二次 19ms
autonomy status：首调 923ms，二次 10ms
```

## 混合/云端臂
```text
cloud_arm_verify：ok=true
  direct deepseek-chat：59 tokens
  cloud planner：1255 tokens
共享 MCP 验收：sa_status / sa_memory_health 均 ok
```

## 自主 mission

```text
tmp_list：12.7s，done，actions:ok
doc_read：10.3s，done，actions:ok
两步骤 list_dir+read_file：16.6s，done，2 步 actions:ok
note_append 记忆写入：19.5s，done，memory 新增 1 行
```

## 云端显式路径

```text
backend=cloud 短任务：396–729ms
status=done，backend=cloud，model=deepseek-chat
```

## 最终能力矩阵（App 2.16.175）

```text
本地/桌面
  window list          193ms–1.1s
  window minimize      528ms
  window restore       463ms
  file read            795ms
  confirmed shell      997ms（审计）
  sa-desktop MCP       1.44s（进程内）
  Excel write+read     6.7s，verified
  Word write+read      5.7s，verified

云端/混合
  backend=cloud 短任务  396–729ms，deepseek-chat
  cloud_arm_verify     direct 59 / planner 1255 tokens

自主循环
  tmp_list mission     12.7s done actions:ok
  doc_read mission     10.3s done actions:ok
  two-step mission     16.6s done，2 步
  note_append memory   19.5s done，记忆 +1 行
  mission journal      autonomy_mission seq2532

SA 面板
  feedback             987ms → 19ms（5s 缓存）
  autonomy status      923ms → 10ms（启动预热）
  sessions history     118ms，total 10352
  sessions search      77ms，total 835

自我审计
  capability audit     781ms，score 95.8
  缺失仅 Douyin 内容（按约束不操作）
```

## 复现命令

```text
App 健康：
  GET https://127.0.0.1:8765/api/health?t=TOKEN

SA 自我状态：
  POST /api/super_agent/unified/run
  {"task":"用一句话说明当前本机 SA 在线状态","mode":"auto",
   "async":true,"dispatch":true,"permission":"danger-full-access"}

云端短任务：
  {"task":"1+1 等于几","backend":"cloud", ...}

自主只读 mission：
  POST /api/agent/mission
  {"action":"start","goal":"列 tmp","template":"tmp_list",
   "permission":"read-only","allow_write":false}

面板缓存：
  GET /api/sa/feedback?limit=10
  GET /api/autonomy/status
```

## 已知缺口

```text
1. 共享 browser MCP DOM 已修复：tabs_get 选中 + page_click_text；
   多标签/复杂页面仍未全面验证。
2. Word/Excel 首次 COM 启动 5–7s。
3. 非只读/复杂通用规划仍可能慢；
   显式 actions/模板/常见只读目标已闭环。
4. self_iteration merge_head 与主仓同步性待审计。
5. Douyin day2/day3 内容按约束不操作。
```

## 清理
```text
测试 Office/记事本/临时文件已清理；
临时 HTTP 服务已关；tabs_list=[]；
普通模式未改动。
```

## 证据文件
```text
docs/reports/app_sa_chain_status_20261130.md
docs/reports/app_sa_window_lifecycle_20261130.md
docs/reports/app_sa_mcp_file_20261130.md
docs/reports/app_sa_office_20261130.md
docs/reports/app_sa_daemon_word_20261130.md
docs/reports/sa_feedback_stats_fast_20261130.md
docs/reports/app_sa_browser_dom_limit_20261130.md
```