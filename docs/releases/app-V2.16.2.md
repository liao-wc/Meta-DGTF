# App V2.16.2（2026-11-23）

## 本地资料库导入读取修复
- PDF 优先 PyMuPDF 提取文本层；文本层为空/扫描件时，渲染页面走 DeepSeek Vision OCR。
- 图片资料解析失败时同样走 Vision OCR。
- 导入资料 RAG 命中修复：解释型/资料型问题也会注入导入资料；
  中文补 2 字滑窗 bigram，文件名参与打分，泛问「这份资料」回退首块。
- 导入完成后清空项目背景缓存，新的锚点立即可用。

## 实机
- 导入扫描件「[REDACTED_NAME]-简历.pdf」：OCR 2446 字，kind=pdf（OCR）。
- 查询「我的简历有哪些技能」：引擎引用 dgtf_app/anchors/[REDACTED_NAME]-简历.pdf.txt，返回集成电路/EDA 技能清单。
- 证据：docs/reports/library_import_ocr_fix_20261123.json