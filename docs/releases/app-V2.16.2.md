# App V2.16.2（2026-11-23）

## 本地资料库导入读取修复
- PDF 优先 PyMuPDF 提取文本层；文本层为空/扫描件时，渲染页面走 DeepSeek Vision OCR。
- 图片资料解析失败时同样走 Vision OCR。
- 导入资料 RAG 命中修复：解释型/资料型问题也会注入导入资料；
  中文补 2 字滑窗 bigram，文件名参与打分，泛问「这份资料」回退首块。
- 导入完成后清空项目背景缓存，新的锚点立即可用。

## 实机
- 导入扫描件「[REDACTED_NAME]-简历.pdf」：OCR 2446 字，kind=pdf（OCR）。
- 查询「我的简历有哪些技能」：引擎引用 dgtf_app/anchors/[REDACTED_NAME]-简历.pdf.txt，返回集成电路/EDA 技能清单。
- 证据：docs/reports/library_import_ocr_fix_20261123.json
## 普通模式 DGTF 引擎接入（补充）
- 普通模式 /api/tasks 启动引擎时，external_anchor.path 自动指向 app 导入锚点。
- 锚点块改为 400 字、tier=2，claim 不再被引擎截断丢失技能条目。
- 实机：引擎日志「外部锚点：载入 6 条」，可判定 EDA/Verilog/FPGA 条目。
- 证据：docs/reports/library_engine_anchor_fix_20261123.json

## 普通模式简历注入（补充 2）
- 道生 plan 把「我的简历」判 project_context=false，导致 _prompt_prefix 为空。
- 已改为：导入资料相关时强制 project_context=true，前缀 7009 字含[REDACTED_NAME]简历。
- 实机任务 20261123_145544_88dd5f：project_context=True。
- 证据：docs/reports/normal_mode_resume_injection_20261123.json

## 长任务日志定格修复（补充 3）
- 现象：UI 日志停在 [layer-sched] 任意跳转，但引擎日志仍在继续。
- 原因：运行中任务每次 1.5s 轮询都计算 quality_actual，产物/日志变大后超时；前端 catch 后不再重试。
- 修复：运行中跳过 quality_actual；前端轮询瞬时失败退避重试（最多 12 次）。
- 证据：docs/reports/task_log_stream_fix_20261123.json

## SA 直连强能力（补充 4）
- 对话框直连任意 shell（需全权限 + 确认；强制执行可绕过工具黑名单，写审计）。
- URL 抓取（https，只读；本地 CA 缺失时显式 unverified）。
- 搜索证据：返回来源；无结果明确“不知道”。
- 项目：多文件 + 测试 + 隔离分支交付；实测 6 文件项目 14.4s。
- 证据：docs/reports/sa_full_capabilities_20261123.json

## 对话框强能力直连（最终）
- server 层直连分发：shell / URL 抓取 / 搜索证据 / 自动项目，绕过行动运行时误判。
- 实测：shell 0.2s、强制执行 0.4s、URL 0.8s、搜索 0.6s、无证据 0.5s。
- 自动项目：LLM 生成 files/tests → 隔离分支交付；实测 5 文件 15.6s。
- 多文件项目：6 文件 + 单测 14.4s。
- 证据：docs/reports/sa_direct_capabilities_final_20261123.json
