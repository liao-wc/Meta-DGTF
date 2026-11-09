# App 2.4.39（2026-11-10，PATCH · OCR 语言选项）

## 主题

ocr_image 增加 language 参数。

## 改动

- Agent V0.10.43：ocr_image(path, language)。
- 指定语言引擎不可用时回退用户配置语言并返回实际 lang。
- 能力数量保持 54 features / 81 tools。

## 验证

- OCR 语言参数单元测试 PASS
- Agent 103 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 language 参数；缓存串回退 2.4.38。
