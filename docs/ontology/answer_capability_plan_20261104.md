# App plan 答案能力声明（2026-11-04）

daosheng plan 新增 `answer_capability`：
- `cloud_key_present`；
- `free_answer_expected`；
- `mode`：cloud_available / process_only；
- `reason`。

当前环境无云 key：
- mode=process_only；
- free_answer_expected=false；
- 明确“只能给过程，不保证答案”。

证据：scripts/test_answer_capability.py。

## 边界
- 这是声明，不阻止空答案；
- 有云 key 也不保证答案质量。
