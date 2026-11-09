# App 2.4.34（2026-11-10，PATCH · 音频转写）

## 主题

接入 Windows 语音识别：Agent 新增 transcribe_audio。

## 改动

- Agent V0.10.42：transcribe_audio（System.Speech）。
- 支持 WAV + en-US / zh-CN 识别器。
- 只读、可缓存。
- 能力清单 54 features / 81 tools。

## 验证

- ASR 单元测试 PASS（非空英文文本）
- Agent 103 PASS
- 真实 v2 ASR 任务 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 transcribe_audio 工具与脚本；缓存串回退 2.4.33。
