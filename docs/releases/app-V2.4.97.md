# App 2.4.97（2026-11-10，PATCH · 对话框 v2main）

## 主题

Super Agent 对话框新增 v2main 后端：独立 V2 主链，不依赖 DGTF 生产引擎。

## 改动

- autonomous_runner 支持 --backend v2main
- v2main 使用 workspace 工具链
- 事件：start/phase/review/final/done
- App 后端下拉新增 v2main

## 验证

- 对话框 v2main：session/start/phase×4/review/final/done PASS
- final 3031 字
- App 版本一致性 PASS
- E2E 8/8 PASS
