# App V2.16.46（2026-11-23）

## 安装眼睛和手 + 反馈失败定向补学
- 安装 mss 截图依赖到 D:\DGTF_runtime_deps；本地截图改用 mss，保留 pyautogui fallback。
- 新增 local_vision.py：本地截图、本地 OCR 接口（rapidocr 未装好时诚实降级）、安全鼠标移动检查。
- self_feedback 操作练习扩展到：文件往返、截图、桌面坐标、命令探针、本地眼手；失败自测按域自动补学并重测。
- Self 能力清单新增 local_eyes / local_hands（local_ocr 按真实模块可用性标记）。
- 新增 GET/POST /api/self/vision；聊天“用眼睛看看屏幕/本地OCR/手动一下”可触发。
- 长期记忆摘要支持聊天召回。

## 实测
- 本地截图 mss OK；屏幕 1920×1080；鼠标移动验证 OK。
- 本地 OCR：rapidocr 未安装成功，保持诚实降级，不用假能力。