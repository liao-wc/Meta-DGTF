# App V2.16.660

## 修复：高频 SA webhook 请求不再因产物落盘卡死导致 HTTP 无响应

### 现象

连续向 `/api/super_agent/sources/webhook` POST 同一任务（source 已正确注册），
前若干次返回 200，之后客户端稳定收到 `RemoteDisconnected: Remote end closed
connection without response`，且断开耗时递减（~1.1s → ~0.8s）。`/api/ping`、
`/api/health` 全程正常。

### 诊断（六层打点 + py-spy 交叉验证）

逐层注入临时打点（`_diag_wh2/3/4/5/6/7`，均从干净备份重建、用完即还原），
路径收敛为：

```
do_POST → WH_GUARD_OK → WH_CALL_HANDLER → H2_RUN_ENTER → IMPL_ENTER
→ IMPL_FAST_DONE → IMPL_SAVE_BIND → IMPL_SAVE_ASYNC → AS_ENTER → AS_BIND
→ ✗（AS_ARCH_DONE 永不出现）
```

- 卡死点精确落在 `_sa_async_save()` 里的
  `_arch_wrap.wrap_terminal_run(...)`；
- v7 在 `_json()` 入口打点：断连的 15 次请求里 `JSON_ENTER` 全是
  ping/health，**没有任何 webhook 路径** —— handler 从未写响应；
- `py-spy dump` 在压力测试结束后抓栈，所有线程 idle，说明 handler 最终完成，
  是响应写回前连接已被关闭；
- 错误日志同期持续出现
  `[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED] count:104/105 threshold:100`
  —— 这是**运行环境**的文件删除保护，不是项目代码；`wrap_terminal_run`
  经 `_finish → publication.stage/publish` 落盘并清理旧产物，高频调用下清理
  被拦截而阻塞。旁证：`dgtf_memory/super_agent_runs/` 从 202 涨到 271。

### 修复

`dgtf_app/server.py::_sa_async_save()`：确定性快答（`backend` 为
`fast_local`/`deterministic`，或 `owner == sa_quick_answer`）不再补 11 层
架构信封，改为轻量 `arch` 标记（`status: skipped,
reason: deterministic_fast_lane`）。快答无工具链/审计需求，跳过
`publication` 落盘与清理；真实派发链（dispatch / team / v2 / local）不受影响。

### 验证

- 修复后同一 15 次连续 webhook POST **全部 200**，耗时 0.07–0.47s
  （修复前 1–3s，且第 7–11 次起断连）；
- `super_agent_runs/` 目录数在 15 次前后保持 271（修复前每次 +1）；
- `fast_gate` 61/61、`app_selftest_gate` 627/627、`eval_harness` 10/10；
- `source_check` / `outbox_webhook_check` / `github_outbound_check` /
  `feishu_outbound_check` 四项 webhook 相关专项全部 PASS。

### 影响面 / 回滚

只影响确定性快答 run 的 `arch` 字段形态（由后补 11 层变为 skipped 标记）；
回滚只需还原 `_sa_async_save()` 的条件分支并回退版本。

### 诊断代码处理

`_patch_diag_wh2..wh7.py`、`_diag_wh_client*.py`、`_diag_wh2_run.py` 等为过程证据，
保留在工作区（`.gitignore` 忽略，不入库）；`dgtf_app/server.py` 已从
`dgtf_memory/_server_backup_diag_wh2.py`（与上一版提交逐字节一致）完整还原后
再应用正式修复，无残留打点。
