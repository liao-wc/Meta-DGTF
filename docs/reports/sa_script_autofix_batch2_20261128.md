# SA 清理剩余脚本/测试解码风险（2026-11-28）

## 修补

1. scripts/app_system_check.py
2. scripts/local_model/test_compare_eval.py
3. scripts/local_model/test_mem_reclaim.py
4. dgtf_super_agent/tests/test_dgtf_tool.py

统一补 `encoding="utf-8", errors="replace"`。

## 验证

- 四处补丁：ok=true / stop_reason=ok
- 四文件 py_compile：PASS

## 剩余扫描

仅剩 `assemble_llama_bin.py` 一处“有 errors=replace 但无 encoding”的扫描误报（已能安全解码）。

## 累计

SA 动作层已修真实源码/脚本 subprocess 解码风险 18 处。
