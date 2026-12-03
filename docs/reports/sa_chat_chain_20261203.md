# SA 对话链路：为什么卡死、每一段怎么打通

## 结论先说

卡死不是模型本身，主要是三处工程断点：
1. **递归 glob 扫全仓**：search_code 对 `path=.` 用 `rglob('*')`，被 `cache/`、`tmp/` 等大目录拖死（faulthandler 栈直接停在 `pathlib.glob → stat`）。
2. **runner emit 后不退出**：final/done 已发给 App，但进程里有非 daemon 线程，stdout 不 EOF，App 一直等，表现为整条链路卡死。
3. **没有工具级/端到端超时**：任何工具或模型调用一慢，整条链路就无限等；`max_wall` 只写在参数里，没有真正执行。

次因：意图词缺失（“追加/在…下写”被当纯聊天）、模型猜路径 `work/hello4.txt` 被拒、max_steps 后不给答案、算术靠心算（123×456 答成 56136）。

## 证据

- faulthandler 栈：`_exec_search_code → glob.select_recursive_step → stat`，20s 仍未返回。
- agent_loop 审计：search_code `elapsed_ms≈10000`，随后 max_steps 无 final。
- 对话批量测试基线：9/12，write/read/goal 各 75s 超时，总耗时 300.7s。

## 逐段修复

### 1. 输入 → 意图
- `needs_tools/write_intent` 补“追加、写入、写到、存到、文件扩展名、在…下写”。
- 现在“把 hello4.txt 追加一行 world”会判为 tools，而不是纯聊天。

### 2. 意图 → 动作（语义直连）
- 新增 `chat_actions.py`：
  - 写/读文件、追加、搜索、列目录、建/查目标、项目/系统状态、算术。
  - 每个动作直接调用真实工具，返回自然语言回执 + evidence。
- 搜索两阶段：先扫 `dgtf_super_agent/src`，无结果再全仓；文件名命中优先，不读内容。
- 算术用 AST 安全求值，支持中英文运算符，拒绝 import/eval/__。

### 3. 动作 → 工具（不再卡）
- `_exec_tool_timed`：按工具设超时（search 12s、read/write 5s、run_tests 120s 等），超时返回 `tool_timeout`。
- search_code 改为有界 `os.walk`：剪掉 cache/.git/node_modules/dgtf_memory/tmp 等，跳过 >512KB 文件，8s 扫描上限，3000 文件上限。
- append 找不到 `work/x` 时回退工作区同名文件，避免“文件在却被拒”。
- repo_status 增加 dirty_files/dirty_sample。

### 4. 工具 → 最终答复
- `_finalize_answer`：模型到 max_steps 没给 final 时，用工具观察收敛出人话答复。
- 搜索命中/写入路径做**确定性证据注入**，不让模型一句“未找到”吞掉真实结果。
- 写入/追加自动加“产出：路径”。

### 5. 答复 → App（不再等 EOF）
- autonomous_runner 在 emit final/done 后 `sys.stdout.flush(); os._exit()`，不再被非 daemon 线程拖住。
- 新增墙钟看门狗：超过 max_wall+5s，emit 超时 final/done 并退出，App 一定收到终点。

### 6. 对话体验与能力可见
- chat_style：人设/语气/小话/去套话；情绪和小话不再触发联网搜索。
- chat_context：跨会话用户档案（“我叫小周”新会话仍记得）、真实能力卡（读 TOOLS，不吹牛）。
- instructions/reply_style 从 UI 配置贯通到提示词。
- 按用户要求，**移除了输入区能力标签**，能力通过对话框自然语言输入触发。

## 验证

### 12 项真实 App 对话（HTTP 全链路）
| 指标 | 修复前 | 修复后 |
|---|---|---|
| 通过 | 9/12 | **12/12** |
| 总耗时 | 300.7s | **34.8s** |
| write/read/goal | 75s 超时 | 1.7–2.3s |
| search | 卡死/未找到 | 20.7s 返回 4 处真实路径 |
| math | 56136（错） | 56088（AST 直算） |

覆盖：问候、能力卡、情绪、快速排序、算术、跨会话记忆、写文件、读文件、项目状态、列目录、建目标、抓网页。

### 单元/回归
- 42 passed + 32 golden subtests
- 覆盖：人味层、档案/能力卡、文件/追加/搜索/列表/目标/状态/算术、调度排除 mission/web、pipeline。

## 发布

APP 2.16.548
warnings=[]
pending=0
余额 ¥5.94

## 仍未打通/限制

- 任意工具任务仍可能走 LLM 工具循环，慢但已有超时/看门狗兜底，不是无限卡死。
- 浏览器/视觉类任务单次 30–120s，尚未纳入本轮 12 项。
- 12 项只是第一批；下一步扩到 30+ 条，覆盖多轮、错误恢复、浏览器、视觉。
- 工具过程目前显示在“执行过程”，最终答复的人味与工程细节还可再分层。