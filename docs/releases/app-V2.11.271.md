# App V2.11.271 发布说明

日期：2026-11-16
主题：跑命令 `run_cmd`（白名单 + 超时 + 截断 + 固定工作目录）

## 为什么

结构化动作已经能写、能改、能软删，但执行器**没法验证自己干得对不对**：
新写的 Python 语法有没有崩、工作区被弄脏没有 —— 这些都得人肉去看。
一条受控的跑命令通道，才能把"改完再验"接成闭环，而且全程零 API 成本。

## 四条硬约束

| # | 约束 | 实现 |
|---|------|------|
| 1 | 命令白名单 | `CMD_RULES` 程序 + 子命令双匹配；`CMD_DENY_PROGS` 兜底；`CMD_DENY_FLAGS` 挡"会写文件/另起程序"的参数；命令串里的 shell 元字符一律拒；`shell=False` |
| 2 | 超时杀进程 | 默认 30s、上限 120s；超时 `taskkill /F /T` 连进程树杀 |
| 3 | 输出截断 | stdout/stderr 各 ≤8KB，保留头尾并标注省略字符数 |
| 4 | 固定工作目录 + 最小环境 | `cwd` 永远是工作区根；环境变量走 `ENV_KEEP` 白名单，密钥类天然不透传 |

放行的命令只有验证类：

```
python -m py_compile / compileall / json.tool      python --version
git status / rev-parse / ls-files / log / show     git diff --stat / --name-only
node --check                                        node --version
```

`rm` / `del` / `format` / `cmd` / `powershell` / `curl` / `pip` / `npm` 这类程序**永远**
不放行 —— 就算有人往 `CMD_RULES` 里加了规则，也会先被 `CMD_DENY_PROGS` 挡住。

## 为什么还要 `check_paths`

白名单管的是"跑什么程序"，管不了"拿什么当参数"。
`python -m py_compile ../outside.py` 程序合法、子命令合法，但它会把 `__pycache__`
写到工作区外面。所以执行侧再按 root 校一遍参数里的路径（绝对路径 / `..` / 解析后越界，三种都拒）。
`validate_action` 拿不到 root，这一层只能在执行侧做 —— 这是**有意的不对称**，不是漏网。

## 接线与可观测

- `apply_action(root, action, detail=None)` —— `detail` 是**纯增量**出口，`run_cmd` 把
  `rc / stdout / stderr / timed_out / dropped / ms` 填进去，其它动作不碰它，老调用点不用改；
- `ActionExecutor` 把它转到 `StepResult.output`，任务流水里能直接看到命令输出；
- `preview_actions()` 对 `run_cmd` **只校验不执行**：命令可能有副作用（写 `__pycache__`、动索引），
  预览必须保证零改动。

## 判据

- `TestRunCmd` 12 条全绿（含 25 条反例）；
- **变异体 7/7 被杀**：把每条约束逐个敲掉，对应判据都会红；
- 其中两条判据专门防"假绿"：
  - 超时用**心跳文件**判（命令永不自己退出，只看"超时后还写不写"），不跟固定 deadline 赛跑；
  - 预览"不执行"用"真跑会留 `__pycache__`"反证，否则那条断言是空的；
- 真机零成本：`py_compile` rc=0、`git status --short` rc=0；
- `fast_gate` 32/0。

## 边界

- 不做管道/重定向/通配符（没有 shell），需要串联就写多条动作；
- 参数路径用正斜杠（`dgtf_app/server.py`），反斜杠在引号切分时可能被吃掉；
- 白名单是硬编码的，扩展要改代码 —— 故意如此，避免"配置文件一改就把闸门拆了"；
- 超时只能杀本进程及其子进程树；被 `taskkill` 漏掉的极端情况未覆盖；
- 命令输出只进流水，不写文件。
