# AGI 能力矩阵 — 第2轮：本地 OCR

## 前沿调研

- local-ocr：Windows 原生 OCR → RapidOCR → Tesseract 降级链。
- mcp-ocr-api：RapidOCR + ONNXRuntime，离线 CPU。
- 选择：Windows 原生 OCR（winocr + Pillow），零模型下载、CPU 轻量。

## 实现

- local_vision 新增 `_winocr_result` 与 RapidOCR→winocr 降级。
- available() 识别 winocr，local_ocr=true。
- ocr_boxes/ocr_local 均可走 winocr。
- 测试 test_local_vision_winocr.py：2 passed。
- 依赖记录：docs/requirements_local_ocr.txt。

## 真实结果

- 截图 1920x1080。
- OCR 返回 1188 字符，含中文/URL/UI 文本。
- self_feedback.tick run=922，practice_ok=true。
- eyes_hands：local_ocr=true，ocr_text='SA EYES 2026'。

## 矩阵增量

- perception 0.90 → 0.95。
- total 0.888 → 0.892。
- 当前最弱：planning 0.6、multi_agent 0.6。