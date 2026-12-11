# Meta-DGTF App V2.16.626

## 修的是什么

**SA 的 `workbuddy_chat` / `workbuddy_tools` 两个 q=4 后端长期不可用，只能退到 q=1 的 `deepseek_web`。**

## 根因

`dgtf_engine/sa/backend_impls.py` 第 18 行：

```python
CODEBUDDY_REL = "E:/workbuddy/resources/app.asar.unpacked/cli/bin/codebuddy"
```

WorkBuddy 实际装在**版本化目录**里：

```
E:\workbuddy\versions\5.12.3\resources\app.asar.unpacked\cli\bin\codebuddy
             ^^^^^^^^^^^^^^ 少了这一段
```

路径失效 ⇒ `codebuddy_entry()` 恒 False ⇒ `codebuddy_cmd()` 返回 `[]` ⇒
`available()` 恒报「codebuddy CLI 或 node 解释器不存在」。

**没报错，只是静默降级**——所以长期没被发现。SA 一直用 q=1 的 web 检索后端
替 q=4 的对话后端，质量差距肉眼看不见，只在调度判据里露出来。

## 修法

新增 `_discover_codebuddy()`，按优先级真实发现：

1. `DGTF_CODEBUDDY_EXE` 环境变量（显式覆盖）
2. 扫 `<安装根>/versions/*/resources/app.asar.unpacked/cli/bin/codebuddy`，
   取版本号最大的（版本号按数字元组比较，不按字典序）
3. 旧硬编码 `CODEBUDDY_REL` 作最后兜底
4. 都找不到 → 返回 `""`，让调用方明确报「CLI 不存在」，**绝不猜**

安装根候选：旧路径的上四级 + `E:/D:/C:/workbuddy` 三个盘符，去重。

`codebuddy_exe()` 与 `codebuddy_entry()` 都改用发现函数。

## 实测

| 后端 | 修前 | 修后 |
|---|---|---|
| `workbuddy_chat` (q=4) | 不可用 | **可用** |
| `workbuddy_tools` (q=4) | 不可用 | **可用** |
| `dsh` (q=4) | 不可用 | 不可用（无活动 DSH 会话，判定合理） |
| `deepseek_web` (q=1) | 可用 | 可用 |

发现结果：

```
discover = E:\workbuddy\versions\5.12.3\resources\app.asar.unpacked\cli\bin\codebuddy
entry    = ...\cli\dist\codebuddy-lite-wb.mjs   ← 按注释预期回退（dist 只有 lite）
cmd      = [node.EXE, ...\codebuddy-lite-wb.mjs]
```

## 连带修的判据口径

`test_sa_dispatch_policy` / `test_sa_all_capabilities` 原来拿「**全部**可用后端的
最高 quality」比链首，而 `plan()` 是 **kind 分档优先**（纯对话先 CHAT/HYBRID）。
云端与 DSH 全不可用时，CHAT 档只剩 q=1，TOOLS 档 engine q=3 ⇒ 判据必红，
但红的是「设计如此」。

收窄为**同档内比最高质**，并加一条「链首必须属于主档」。仍锁排序规则，
变异体自检：同档塞一个 quality=99 的后端没排第一 ⇒ 判红。

## 判据

- `test_sa_dispatch_policy`：PASS
- `test_sa_all_capabilities`：PASS
- `test_sa_autonomy_gaps`：**8/8**（原 7/8，`remote_balance` 随链首恢复而过）
- `fidelity_gate`：**396/396**
- `fast_gate`：**55/55**
