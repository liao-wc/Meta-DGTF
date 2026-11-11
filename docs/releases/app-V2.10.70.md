# App V2.10.70（2026-11-11，MINOR · 目标自主执行）

## 主题

App 2.10.60 → 2.10.70：Super Agent 目标自主执行、目标栏、停止目标、无窗口 worker、DSH 入口接管与自动重述。

## 改动

- 目标接入 App：当前目标、目标状态、目标轮次显示。
- 输入框外上方目标栏：执行/暂停时显示，紧贴输入框，支持暂停/继续、编辑、删除。
- `/目标` 命令：Super Agent 自主执行 / DSH Agent 交给 DSH。
- `/目标停止`、`/停止目标`：暂停目标并停止排队/执行中目标任务。
- 目标 active 自动创建“最小可验证推进”mission，连续多轮推进。
- 目标执行在 Super Agent 对话内实时显示，2.5 秒刷新；执行期间不切 DSH。
- DSH 入口任务优先交给 Super Agent；显示接管结果。
- Super Agent 守护接管 App/DSH 健康与 DSH 守护。
- MALFORMED_RESPONSE 自动重述；轮次异常自动继续；恢复后自动续跑。
- mission claim 使用 OS 级锁；worker 全无窗口。
- 修复 self_check 500；状态条显示守护健康。

## 验证

- 目标连续执行：PASS
- 目标栏显示/隐藏/暂停/编辑/删除：PASS
- /目标 与 /目标停止：PASS
- DSH 入口 Super Agent 接管：PASS
- MALFORMED 自动重述：PASS
- 轮次异常自动继续：PASS
- worker 无命令窗口：PASS
- App 全量检查：PASS
- 固定浏览器复用：PASS

## 说明

未 push；私有冻结版本。
