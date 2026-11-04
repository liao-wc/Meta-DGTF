# 独立综合模块与 CLI（2026-11-05）

## 新增
- `dgtf_engine/dgtf_v2/standalone_synthesis.py`：
  - `build_prompt`：强制两个创造概念、两种构成、禁止账本词；
  - `synthesize`：真云调用；
  - `write_markdown`：带 provenance/caveat；
- `scripts/standalone_synthesize.py`：
  - 从 packed 读取候选材料；
  - 默认 dry-run，不花云；
  - `--run` 才真正调用。

## 边界
- 仍是外部综合，不是 DGTF 原生答案；
- 默认不自动接入引擎/App；
- 盲评缺陷仍在：锚点前提可能未证；
- dry-run 只验证流程，不验证质量。

证据：scripts/test_standalone_synthesis.py；scripts/test_standalone_synthesize_cli.py。
