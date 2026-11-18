# Super Agent 架构深度优化与项目接管 · 收官报告（2026-11-18）

## 目标

提高效率，逐层优化 Super Agent 架构，再做整体优化、App-SA 优化、App 优化；
让 SA 完全接管项目并接通 App 与外部能力；授权安装依赖/工具到本机 D 盘；
自动完成测试与验收并写文档。

## 1. 架构层优化

- 执行内核统一：sa_core 直接使用 DGTFNativeRuntime（LayerScheduler/JumpStack/EML），
  不再调用第二套 StatefulChainTeam 作为主内核。
- 入口分类：
  - chat/answer → fast_answer（一次回答，不跑四层）
  - tools → fast_tool（简单只读）或 native 工具执行
  - research → native 四层研究
- 四层映射：
  - LAYER_TOOLS：每层可用工具
  - LAYER_BACKENDS：每层可用后端
  - NativeToolExecutor 在层内执行工具，证据回写层上下文
- 能力跳转：工具无证据/失败 → 该层后端 → 下一层；
  capability_jumps 可审计。
- DAG 吸收：planner 节点图在 sa_core 内执行，依赖结果注入后继；
  节点失败回到同一 native 内核单次兜底。
- 旧经验继承：AnswerCache、NativeGate 并发闸、预算地板、证据检索缓存、
  工具结果缓存（只读工具）、审计/发布/验收外层。

## 2. 性能优化

| 场景 | 优化前 | 优化后 |
|---|---|---|
| 读取 README（fast_tool） | 23.8s | 2.4s |
| 日期 fast_answer | 1.8s | 2.3s |
| 深度 DAG | 421s | 128.7s |
| 工具任务 native 路由 | 0/1/both/all | 1/all |
| 非动作任务工具层 | 0/1/both/all 重复 | 仅 layer 1 |

## 3. 全权限与项目接管

- App full 默认权限：danger-full-access
- 写文件、命令、run_python、网络工具全部可用
- SA 在 App 中真实写出接管报告：
  - docs/reports/sa_takeover_r21.md（2245B）
  - run 状态 done、audit pass、permission danger-full-access
  - 层跳转：layer 1 tool → layer all tool
- App/SA 外部联调：
  - 搜索类任务 run：engine sa_core、audit pass、permission danger-full-access，
    真实 web_search/fetch_url 工具链

## 4. 本地能力安装

目标：D:/DGTF_runtime_deps

- beautifulsoup4 / lxml / pypdf / openpyxl
- python-docx / python-pptx / Pillow / httpx
- capabilities/manifest.json：all_ok=true
- runtime_deps.py 自动挂载；scripts/install_capabilities.py 可重装/校验

## 5. 自动测试与验收

| 项 | 结果 |
|---|---|
| 最终验收 --skip-service | 38 PASS / 9 SKIP / 0 FAIL |
| SA 全量单测 | 307/307 PASS（skipped=1） |
| fast_gate | 37/37 PASS |
| App 自测 | 495/0 PASS（本轮复跑） |
| App 默认 full 工具任务 | audit pass、danger-full-access |
| 深度 DAG | n1/n2 done、audit warn、128.7s |
| 外部搜索 | audit pass、真实 web 工具 |

## 6. 产物与提交

- 报告：docs/reports/full_autonomy_round1_20261118.md
- 接管报告：docs/reports/sa_takeover_r21.md
- 性能证据：docs/reports/app_fasttool_r20.json、app_fastroute_r19.json、
  app_layercaps_r21.json、app_optimized_r17.json
- 权限证据：docs/reports/app_permission_optimized_r18.json
- 依赖清单：capabilities/manifest.json
- 关键提交：
  - 9dd7e2c6 DAG 优化/全权限
  - dc94b134 fast_tool/依赖安装
  - 本轮收官提交（见 git log）

## 6.1 外部 API 辅助（补齐）
- 新增 external_api.py + capabilities/external_apis.json：
  - deepseek（OpenAI 兼容，直接复用 SA 自身 key：Super_Agent_API_KEY）
  - generic_http（任意 HTTP API）
- WorkspaceTools 增加 external_api 工具；native both/all 层可调用。
- 意图路由器在规则未命中时调用模型判断；模型/外部 API 可用时走 external API，
  不可用时回退规则。
- 实测：external_api.chat 返回 1（deepseek-chat，SA key）；/models 返回 200；歧义任务被判为 tools；
  “你好”走 rule_greeting。
- 证据：docs/reports/external_api_r22.json

## 7. 已知边界

1. 深度 DAG 128.7s 仍偏慢，主要成本是 n1 四层 LLM + n2 综合。
2. 深度任务 audit 为 warn（不是 fail），但未全绿。
3. 工具结果缓存仅只读工具；写/执行不缓存（安全约束）。
4. mission worker Windows 文件锁仍有偶发 PermissionError。
5. App 自测、验收均通过，但真实外部服务可用性仍受网络/密钥影响。

## 8. 结论

Super Agent 已在统一 native 内核上完成：
- 分层能力映射与能力跳转
- fast_answer / fast_tool / DAG 三类执行路径
- 全权限 App-SA 接管
- 外部能力与本地依赖接入
- 自动测试、验收、接管报告与文档

剩余工作主要是深度 DAG 性能与 mission 后台稳定性，不是架构未通。
