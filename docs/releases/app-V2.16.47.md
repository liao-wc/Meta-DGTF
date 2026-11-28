# App V2.16.47（2026-11-23）

## 本地眼睛/手完整可用
- 本地 OCR 真正装上：rapidocr-onnxruntime + onnxruntime + opencv 安装到独立目录 D:\DGTF_runtime_deps\ocr，不再污染基础依赖目录。
- local_vision 自动加载 OCR 目录；本地 OCR 实测识别 “SA EYES 2026” 成功（2.5s）。
- 修复截图引擎探测、鼠标 DPI 校验；本地截图/眼睛/手均可用。
- 新增真实窗口打字练习：创建临时 Tk 测试窗口，pyautogui 输入 “SA HANDS 2026”，剪贴板回读校验通过，然后关闭测试进程；不会保存或影响用户窗口。
- 反馈练习现在覆盖：文件往返、截图、桌面坐标、命令探针、本地 OCR/眼睛、鼠标动作、窗口打字（限频每小时）。

## 自反馈与自主
- 失败自测按域补学；未通过项写 feedback_gaps.jsonl，通过后 resolved。
- 长期记忆摘要可被聊天召回。