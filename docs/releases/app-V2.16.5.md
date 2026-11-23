# App V2.16.5（2026-11-23）

## 语音输入：与 DSH 配置同款本地 SenseVoice
- provider：sensevoice-local。
- 模型：~/.dsh/speech-to-text/sensevoice/models/sensevoice-onnx/model.int8.onnx + tokens.txt。
- 参数：int8、threads=2、use_itn=true、segmentSeconds=30。
- 交互：点击录音 / 再点结束；转写插入当前光标位置；页面加载读取 /api/sa/asr/status。
- 本地失败自动回退官方 ASR（DGTF_ASR_FALLBACK=1）。

## 实测
- TTS 生成「语音输入测试一二三」→ 本地 ASR 输出「语音输入测试123。」
- 冷启动 6.9s；热推理 0.4s。
- 证据：docs/reports/local_sensevoice_asr_20261123.json

## 依赖
- sherpa-onnx==2.0.3