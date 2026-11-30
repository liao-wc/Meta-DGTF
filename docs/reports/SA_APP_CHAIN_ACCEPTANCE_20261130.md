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

## 已知缺口
```text
1. 共享 browser MCP 的受控标签页 DOM 为空，
   DOM 点击/输入闭环未完成；已加 20s 超时保护。
2. 浏览器挂起根因未完全定位，先回退 HTTP 并明确标注。
3. Word/Excel 首次 COM 启动 5–7s。
4. 通用自主规划仍可能 50s+；显式 actions/模板已闭环。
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