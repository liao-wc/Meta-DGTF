# App 2.4.33（2026-11-10，PATCH · OCR 能力）

## 主题

接入 Windows OCR：Agent 新增 ocr_image，App 能力清单同步。

## 改动

- Agent V0.10.41：ocr_image 工具（Windows.Media.Ocr）。
- 只读、可缓存。
- 能力清单 53 features / 80 tools。
- App 无新增按钮，工具事件直接显示 OCR 结果。

## 验证

- OCR 单元测试 PASS（HELLO OCR 123）
- Agent 102 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 ocr_image 工具与 ocr_image.ps1；缓存串回退 2.4.32。
