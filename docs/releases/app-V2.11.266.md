# App V2.11.266 发布说明

日期：2026-11-16
主题：结构化动作执行器 —— 零成本写路径打通

## 为什么

- DSH：余额不足，重启后不处理队列里的 turn；
- 远端 API：`HTTP 402 Payment Required`（四个 phase 全挂）；
- 本地 8773：不是通用模型，只回 QA 校验 JSON。

三条"让模型自己调工具"的路同时断了。但"写文件"这件事本身不需要模型——
需要的是**明确要写什么**，加**能证明只写了该写的地方**。

## 怎么做

任务可以携带一份动作序列：

```json
"actions": [
  {"op": "mkdir",      "path": "tmp"},
  {"op": "write_file", "path": "tmp/sim_write_probe.txt", "content": "SIM_WRITE_OK
"}
]
```

执行前逐条校验：

| 检查 | 规则 |
|---|---|
| op | 只允许 `write_file` / `append_file` / `mkdir` |
| 路径 | 必须是仓库内相对路径，禁绝对路径/盘符/`..` |
| 范围 | 只允许 `tmp/` 与 `dgtf_memory/` |
| 体积 | content ≤ 64KB |
| 二次确认 | 解析后再 `relative_to(base)`，越界即拒 |

`pick()` 优先级：**有 actions 就用手动作执行器**（不看权限、不看 DSH、不看模型）。有 actions 的写任务也不再强制要求 DSH 在线。

## 实测

```
start=True
mission: done  budget_steps  step=2  note=write tmp/sim_write_probe.txt (13 B)
$ cat tmp/sim_write_probe.txt
SIM_WRITE_OK
```

零 API 调用。单测 20/20，其中 6 条非法动作全部被拒。

## 边界

- 这是"**照单执行**"，不是"模型自主决定写什么"。动作来源可以是人写的、模板生成的，
  或将来从 DSH/远端的一次成功运行里"录"下来复用；
- 只支持文件三件套；跑命令、改已有代码尚未开放（那些需要更细的 diff 校验）；
- 一旦账户充值，`executor=remote` / DSH 仍可切回"模型自由发挥"，本版不冲突。
