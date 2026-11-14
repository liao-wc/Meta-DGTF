# App V2.11.223 发布说明

日期：2026-11-14
主题：本地运行“受理即返回”（准备与提交后台化）

## 改动

- `dgtf_app/server.py` `_super_agent_unified_run` 本地分支：把 isolation 准备与 `_agent_local_chat_async` 提交整体移入后台线程（`sa-local-submit`）；
- 请求线程只做受理：写入 `status=queued` 的 run 记录并立即返回 run id，调用方按 `status` 轮询；
- 背景：实测 `mode=local` 的 run 请求耗时 **45–70s**（isolation 15s 上限 + DSH 绑定/提交），是 `timeline` 去重超时的最后根因；
- 版本 2.11.222 → 2.11.223。

## 验证

- `py_compile` 通过；重启后 run 请求应在 <1s 返回，后台线程随后把 run 推进到 running/done。
