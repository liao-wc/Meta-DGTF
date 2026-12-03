# Meta-DGTF App V2.16.606

## 内容

死 DOM 引用第二轮减债（100 → 82）+ 死代码消除 + 两处真 bug 修复。

### 死代码消除（app.js 25364 → 23690 行，-1674）

- 删除 **67 个「只定义、从未被调用」的孤儿顶层函数**（三重判据：app.js 全文件 `\bNAME\b`
  只出现 1 次 + index.html 无点击引用 + 全 static 目录只有 app.js 一处）。迭代到收敛（0 孤儿）。
- 保留 `toggleSaViz`（SA 可视化语义入口，selftest 断言依赖，加注释说明为何不按孤儿删）。

### 真 bug 修复

- ★ `#sa-jobs-status` / `#sa-dsh-reuse-status` 两个执行器状态块在 12-04 恢复 DOM 时**漏了接线**：
  `loadJobRegistryStatus` / `loadDshReuseStatus` 函数存在但从未被调用，两块永远停在「载入中…」。
  已在 `initDgtfAgentConfig` 补齐轮询（与 `loadWorkflowJobs` 共 30s 周期）。
- `app_selftest` 对应两条断言从「html 有 id + js 有接口」升级为「**更新函数已接线**（出现次数 ≥2）」，
  防「定义了没人调」再被放过。

### 判据修正

- `scripts/local_model/e2e_app_local.py` 的 **E15 墙钟预算**：墙钟只在无资源争用下有效
  （App 守护/learning 不走 local_chain 串行锁，会抢 8772，实测 70.9s → ~610s）。
  改为跑前跑后对比 8772 请求增量，增量超 `calls + max(20, calls*25%)` 判为争用、记 SKIP 而非 FAIL；
  **无争用时仍按 600s 硬判**（已验证：增量 130 < 阈值 153 时照常判红）。

## 门禁

- `fast_gate` 44/44；`app_selftest` 627/0；`check_dead_dom_refs` total=82 baseline=82 new=0。
