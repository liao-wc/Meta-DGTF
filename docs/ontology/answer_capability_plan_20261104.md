# App plan 答案能力声明（2026-11-04）

daosheng plan 新增 `answer_capability`：
- `cloud_key_present`；
- `free_answer_expected`；
- `mode`：cloud_available / process_only；
- `reason`。

当前仓库 .env 含 DGTF_API_KEY / DGTF_BASE_URL：
- 进程 env 里没有，但 plan 现在会读 .env；
- 当前 mode=cloud_available；
- free_answer_expected=true；
- 只有真正没有 env/.env/凭据时才 process_only。

证据：scripts/test_answer_capability.py。

## 边界
- 这是声明，不阻止空答案；
- 云 key 存在不等于本轮真跑用了云；
- 有云 key 也不保证答案质量。
