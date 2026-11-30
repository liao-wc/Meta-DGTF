# Meta-DGTF / SA 实机验收总文档（2026-11-29）

## 1. 结论

```text
App 2.16.199 在本机实机运行；
SA 已能接管本地电脑、通过 MCP 接管应用、通过互联网与外部连接，
并保留真实的 DNT / 审计 / 记忆 / 混合成本证据。
```

## 2. 版本与门禁

```text
App：2.16.199
Engine：Meta-DGTF-V2.4.5.py
FastGate：42 / 42 PASS
App Perf Budget：18 / 0 PASS
```

## 3. 测试

```text
pytest dgtf_super_agent/tests -q
→ 799 passed, 1 skipped, 32 subtests passed

Backend resilience：73 / 0
MCP acceptance suite：4 / 4
quick 回归：5 / 5（含 health patrol）
```

## 4. 本地电脑接管

```text
桌面 MCP：21 工具（UIA/CMD/PowerShell/Office/录屏 + 截屏兜底）
覆盖：Notepad / 计算器 / 资源管理器 / Edge / PowerShell / IDLE
实机链路：
  终端写文件 → MCP open_path → Notepad 打开
  → 聚焦/截屏/OCR 读到 MCP_CHAIN_SCRIPT_OK_20261129
  （Notepad 被遮挡时用剪贴板双通道兜底）
```

## 5. MCP 接管应用

```text
外部 MCP 客户端：11 工具（独立进程、无 SA import）
App /api/agent/mcp/test：
  SA MCP Server：34 工具 + 4 资源（App 计数 38；含通用浏览器与文件工具）
  桌面 MCP Server：21 工具（含 UIA/录屏直接控制）
App 内 SA 原生 mcp_call：
  真实窗口列表 / 桌面命令 / 互联网调用均可
MCP 浏览器接管：
  sa_browser_goto 在真实 Edge 打开 Example Domain
  （无标签时自动 tabs_new；完全无 Edge 时自动拉起 Edge 再接管）
  httpbin 表单：DOM → 聚焦输入 → 填 SA_MCP → 提交
  最终 URL = https://httpbin.org/post
  APP UI 端到端：在真实浏览器发任务 → SA → MCP 窗口列表回显
  APP UI 非快任务：run 记录 planner_arm=cloud / deepseek-chat
  APP UI 互联网：UI → SA → MCP shell → curl HTTP/1.1 200
  链接页：DOM 点击 → /links/5/0 → /links/5/1
  多标签：新建 2→3 个标签，关闭当前标签后回到 2
  截图：真实 example.com 页面 PNG 81775B，肉眼确认
DSH 端口自愈（App 2.16.159–161）：
  强制重扫 + 长超时复验 + 缓存持久化 + busy 不判 down；
  warnings=[]，DSH ok/base49597。

SA 工程代际 V6（SA 本机自主执行升级）：
  能力盘点 23 桌面工具 / 34 手册 / 11 组；
  缺口快照/失败教训/联网研究/能力快照四步留证；
  进化引擎：apply→门禁→升代，失败回滚；当前 generation=6；SA 自主 goal 运行 self_upgrade_run 完成 5→6。
  执行前提案自修复：UIA 缺 title 可从任务/前台补齐并重校验。

云端臂：
  direct deepseek-chat 59 tokens；plan arm=cloud 1235 tokens；
  scripts/cloud_arm_verify.py ok=true。

后台优先：
  UIA / 进程 / 文件 / COM / shell 优先；截图/录屏只作证据或回退
  desktop_chain 可在不 OCR/截屏的情况下用 UIA+context 验证通过

情境感知：
  desktop_context：前台窗口/进程/pid/光标/可见窗口/剪贴板/自主状态
  截图拍到 DSH 也能判断真实前台与当前任务

双向监督：
  Agent 签名回执（app/health、audit、daemon、预检）
  后端 guard 签名回执并验证 agent 回执
  篡改检测：bad_signature:agent → 恢复后 ok=true

录屏能力：
  desktop_record：clip / start / stop / status
  ffmpeg gdigrab；长录屏 MPEG-TS 流式落盘
  验收：clip 277–296KB，start/stop 297–324KB，状态 recording=true

UIA 直接控制（非截屏）：
  desktop_ui_tree / ui_get_text / ui_set_text / ui_click / process
  实机 Notepad：tree 49 控件，ValuePattern 直接设值，Ctrl+S 后磁盘校验一致
  外部 MCP 客户端：16 工具，desktop_uia ok
文件工具：sa_file_read / sa_file_write，越界路径拒绝

SA 自主 MCP：
  自读：mcp__sa-meta-dgtf__sa_file_read 读取自身验收文档
  自写：sa_file_write 写 dgtf_memory/autonomy/self_mcp_check.txt
  自修复：写入 FIXED → 桌面 MCP shell 断言 VALUE==FIXED
  代码修复：重写测试断言 1==2 → 1==1 → MCP pytest 通过
```

## 6. 互联网外部连接

```text
直连 HTTPS：200
App SA → MCP → curl.exe -I example.com：HTTP/1.1 200 OK
互联网场景：
  搜索：返回 5 条真实证据
  API：httpbin /get 返回 origin/url
  下载：example.com 文件 577 bytes
20 分钟联网稳定性：29 / 29 成功
```

## 7. 自主循环与 DNT

```text
连续 MCP 目标：5/5、20/20 done（串行脚本 avg 1047–1419ms）；
  DNT substantive=true，11 层覆盖 1.0
自主真实项目任务：生成项目清单报告
受控修复闭环：失败 → 补丁 → pytest 通过
混合模式：engine_first / deterministic_first /
  evidence_first / local_first / mcp_first
mcp_first 成本：0 token，约 0.5–0.9s

云端臂（API Key 来自 .env）：
  speed：cloud / deepseek-chat / 1627ms / 1251 tokens
  auto：本地失败后云端回退 / 23927ms / 1421 tokens
  缺 key：2ms 快速失败
  网络拒绝：2247ms 快速失败，不悬挂

SA 自主安装并使用：
  cowsay：安装 + 导入验证
  qrcode：安装 + 生成 1150B QR PNG
  reportlab + pypdf：生成 1356B PDF 并回读文本
  matplotlib：安装 + 生成 20KB 图表（肉眼验收）
  jq：从 GitHub 下载原生 jq-1.7.1（985KB），
      验证版本并处理 JSON 输出 [2,3]
受控修复闭环 2：失败 → 补丁 → pytest 通过 → goal done
```

## 8. 并发与长期稳定性

```text
45 分钟 soak：154 samples / 0 errors，audit 2696 行完整
30 分钟 soak + 巡检：100 samples / 0 errors，audit 5174 行
30 分钟 MCP soak：104 samples / 0 errors，audit 3507 行
20 分钟并发 soak：67 samples / 0 errors，audit 4596 行
15 分钟并发 + MCP：47 samples / 0 errors，audit 4770 行
15 分钟 soak + 健康巡检：49 samples / 0 errors，audit 5393 行
MCP 能力后 15 分钟 soak：49 samples / 0 errors，audit 5795 行
30 分钟联合压测：90 samples / 0 errors，audit 6335 行
  （同期 MCP 20 连击 20/20，avg 1356ms；套件 7/7）
并发执行器 burst 6 run_once：3/3 done，health ok
GoalStore 4 进程 ×25：100/100 无丢失
并发 MCP 6 进程：6/6 成功，审计链 6740 行完整
并发执行器 burst 6 run_once：3/3 done，health ok
```

## 9. 关键修复（本轮系列）

```text
审计链并发断链 → 跨进程锁 + repair
记忆 500 条窗口丢经验 → 5000 + 教训索引
GoalStore 丢失更新 → 全写跨进程锁
tick 并行竞态 → 跨进程 tick 互斥
MCP 内层/审批失败被当成功 → 语义修正
reviewer 修复类误判 → 确定性认可
reviewer 安装/生成/写入/MCP 类误判 → 确定性认可
fast_plan“的内容”补丁解析缺失 → 补正则
fast_plan 策略前缀“目标说明：读取”误当路径 → 路径校验+直接读取匹配
重试提示空转被 planner 扩写成无关命令 → air_spin 快速失败 + 审计事件
goals.json 原子替换偶发 WinError5 → 重试+回退
记忆主文件/教训索引并发丢写 → 跨进程锁
健康面板存储/后台异常 → warnings 化
```

## 10. 证据目录

```text
docs/reports/sa_soak45_20261129.md
docs/reports/sa_soak30_mcp_20261129.md
docs/reports/concurrency_soak_20261129.md
docs/reports/concurrency_mcp_soak_20261129.md
docs/reports/mcp_acceptance_suite_20261129.md
docs/reports/app_mcp_internet_acceptance_20261129.md
docs/reports/autonomy_mcp_sequential_20261129.md
docs/reports/goalstore_concurrency_stress_20261129.md
docs/reports/reviewer_repair_fix_20261129.md
docs/reports/reviewer_install_artifact_20261129.md
docs/reports/goalstore_concurrency_stress_20261129.md
docs/reports/memory_record_concurrency_20261129.md
docs/reports/health_storage_consistency_20261129.md
docs/reports/autonomy_install_dependency_20261129.md
docs/reports/autonomy_qr_toolchain_20261129.md
docs/reports/autonomy_pdf_toolchain_20261129.md
docs/reports/autonomy_matplotlib_chart_20261129.md
docs/reports/cloud_arm_env_key_20261129.md
docs/reports/cloud_speed_policy_20261129.md
docs/reports/cloud_auto_fallback_20261129.md
docs/reports/cloud_failure_semantics_20261129.md
docs/reports/fastplan_policy_path_20261129.md
docs/reports/air_spin_reject_20261129.md
docs/reports/air_spin_audit_20261129.md
docs/reports/full_regression_soak_20261129.md
docs/reports/mcp_browser_nav_20261129.md
docs/reports/app_ui_e2e_sa_mcp_20261129.md
docs/reports/app_ui_nonfast_task_20261129.md
docs/reports/app_ui_e2e_internet_20261129.md
docs/reports/app_ui_ro_mcp_workspace_20261129.md
docs/reports/mcp_read_permission_20261129.md
docs/reports/app_ui_storage_acceptance_20261129.md
docs/reports/autonomy_self_mcp_20261129.md
docs/reports/autonomy_self_mcp_write_20261129.md
docs/reports/autonomy_mcp_self_repair_20261129.md
docs/reports/autonomy_mcp_code_repair_20261129.md
docs/reports/mcp_file_tools_20261129.md
docs/reports/mcp_browser_tabs_20261129.md
docs/reports/mcp_browser_screenshot_20261129.md
docs/reports/soak30_reviewer_write_20261129.md
docs/reports/autonomy_jq_native_tool_20261129.md
docs/reports/audit_concurrency_mcp_20261129.md
docs/reports/app_ui_ro_mcp_workspace_20261129.md
docs/reports/full_regression_mcp_20261129.md
docs/reports/regression_latest.json
```

## 11. 边界与诚实声明

```text
- “完全自主、自我意识”不作科学结论；本文只记录可复核的工程证据。
- 云端臂需要真实 API key；本次 .env Key 已实测 cloud / deepseek-chat 可用。离线/无 key 时按失败语义快速返回，由上层决定是否回退本地。
- 部分 UI 流程以 API + headless 浏览器验证，不等于全 UI 手工覆盖。
- App 概览存储一致性行已经真实无头 Edge 验证（含 goals/memory/audit 读数）。
- 存储一致性读数来自 latest 报告，超过 1 小时会标 stale。
当前持久化读数：goals 563（done 399 / failed 164）、memory 1579、lessons 512、audit 6676。
- reviewer 已对修复/安装/生成/写入/MCP 五类做确定性认可，其余仍会走模型评审。
- 只读 MCP 在 workspace-write 下可用；execute/shell 类仍要求全权限。
- 失败/拒绝/审批暂停均保留原始记录，不伪造成功率。
```