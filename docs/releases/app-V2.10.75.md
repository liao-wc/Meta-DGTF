# App V2.10.75（2026-11-11，PATCH · 目标执行入口与自迭代链路）

## 改动

- 移除输入框上方目标栏，目标只保留在 Super Agent 配置页。
- 配置页新增“开始执行目标”：检查目标、恢复 active、执行并切对话视图。
- 架构卡显示 DSH 会话条数与 token 规模估算。
- 代码门新增 propose API；propose/apply 支持 CRLF/LF 换行归一化。
- deterministic 目标自动读取 code_gate_candidates.jsonl 生成提案，下一轮自动应用。
- 亮色主题补齐配置面板/输入控件/面板遮罩。

## 验证

- App 全量验收：PASS
- 开始执行目标：PASS
- 代码门 propose/apply：PASS
- 自动提案→自动应用：PASS
- 亮色配置面板：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
