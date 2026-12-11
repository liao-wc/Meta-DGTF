# Meta-DGTF App V2.16.627

## 修的是什么

**后端不可用时只说「codebuddy CLI 或 node 解释器不存在」，分不清缺哪个。**

这条消息在 `backend_impls.py` 里有 3 处（`available()` 两处、`_call()` 一处）。
排查 2.16.626 那个路径失效问题时，就是被它绕进去了——真实原因是**入口路径错了**，
但消息说"或 node 不存在"，得自己去验 node 在不在、入口在不在。

## 修法

新增 `codebuddy_missing()`，返回可直接进日志的**具体原因**：

| 情况 | 消息 |
|---|---|
| node 找不到 | `node 解释器不存在（PATH 无 node，.workbuddy/binaries 下也没扫到）` |
| 入口找不到 | `codebuddy CLI 入口不存在（找过 versions/*/resources/app.asar.unpacked/cli/bin/codebuddy 与旧硬编码路径）` |
| 两样都在 | `""`（调用方兜底为 `codebuddy CLI 不可用`） |

三处消息统一改为 `codebuddy_missing() or "codebuddy CLI 不可用"`。

## 实测

正常态（两样都在）：`missing = ''`，`workbuddy_chat/tools` 仍 `avail=True`，零影响。

变异体（临时替换 `_find_node` / `codebuddy_entry`）：

```
缺 node  -> node 解释器不存在（PATH 无 node，.workbuddy/binaries 下也没扫到）
缺入口   -> codebuddy CLI 入口不存在（找过 versions/*/... 与旧硬编码路径）
两者都有 -> ''
```

## 为什么值得单独发一版

不是功能改动，是**可诊断性**。上一版修的是路径，但下次路径再因 WorkBuddy
升级而变（版本目录名会变），排查者还会遇到同一条模糊消息。把"缺什么"说清，
下一次不需要再绕。

## 判据

- `test_sa_dispatch_policy`：PASS
- `test_sa_all_capabilities`：PASS
- `test_sa_autonomy_gaps`：8/8
