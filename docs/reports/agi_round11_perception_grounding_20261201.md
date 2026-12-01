# AGI 能力矩阵 — 第11轮：感知接地（OCR 坐标与文字定位）

## 前沿调研

- GUI-Lens：OCR 文本框 + 组件检测作为坐标参考，解决高分辨率界面定位。
- ReflexAct：动作前后视觉验证，检测静默失败。
- 采用：OCR word boxes → 中心/框 → locate_text 文字定位 → 可复现探针。

## 实现

- local_vision.ocr_boxes 的 winocr 分支补齐 bounding_rect 四角坐标（此前只有中心）。
- 新增 locate_text(path, needle)：返回 found/text/center/box。
- scripts/perception_eval.py：6 项真实探针。
- 测试 test_perception_grounding.py：2 passed。

## 真实探针

- available eyes/local_ocr = true。
- screenshot 可读 >10KB。
- 截图 OCR 文本 >20 字符。
- OCR boxes 中心均落在 1920×1080。
- 合成图 'SA PERCEPTION 2026' → locate '2026' 命中，中心接近预期。
- practice eyes/hands ok。
- 结果：6/6，pass_ratio=1.0。

## 矩阵增量

- perception 0.95 → 1.00。
- total 0.986 → 0.990。
- 当前最弱：multi_agent 0.95 / reasoning 0.958 / self_learning 0.973。