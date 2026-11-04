# clean 口径明确化（2026-11-04）

- 用户可见的 clean 输出改为 `过程 clean(过程)=True`；
- 目的：明确“层过程干净”不等于“答案无缺口”；
- 预览：旧 C.md 中 clean 矛盾从 1 组降为 0 组；
- 但“达标层 4/4 vs 缺口”矛盾仍在；
- 这是措辞/口径修正，不是语义修复。

证据：docs/clean_label_preview_latest.json；scripts/test_clean_label.py。
