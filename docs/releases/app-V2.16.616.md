# Meta-DGTF App V2.16.616

## 内容

两件事：修 route_stats 的模型标识恒为 unset；把三个新建引擎文件规范为纯 CRLF。

### 一、route_stats 的 model 恒为 unset（真 bug）

**发现方式**：用本地 35B 跑一次真实 `plan()`（45.6s）后，`record()` 落盘的结果
`model` 全是 `unset` —— 因为 `plan.backends` 在多数路径上是空的。

**为什么这很糟**：路由统计的全部意义是「哪个模型在哪类任务上更好」。所有记录都挤进
同一个 `unset` 桶，统计就完全没有区分能力，却看起来在工作。

**修法**：`resolve_identity(model, shape)` —— 模型名优先；缺失时退化为执行形态
（`mode|layers`），并用 `identity_kind` 明确标记 `model` / `shape` / `unset`，
**不把形态伪装成模型名**。

`orchestration_stats.record()` 传入 `shape = mode|layers`。

修复后真实运行结果：`native|1,all`（kind=shape），不再全是 unset。

### 二、三个新建引擎文件是纯 LF（违反引擎铁律）

`task_complexity.py` / `route_stats.py` / `runtime_flags.py` 由写入工具创建，换行是纯 LF，
而引擎要求纯 CRLF。已统一转换，转换后校验 `bareLF=0` 且 `\r\r\n=0`。

★ 附带修掉一处自检写错：`to_crlf.py` 用 `\r\n\r\n` 判断污染，而它是**正常空行**；
真正的污染标记是 `\r\r\n`。三个文件判定 FAIL 但实际转换正确。

### 判据

`scripts/tests_route_stats.py` 从 17 项扩到 **26 项**，新增：
- `identity_kind` 三态标记
- 无 `backends` 时用形态区分（两个不同形态各成一桶，不再合并到 unset）
- `resolve_identity` 四种情形（模型优先 / 空退形态 / 都空 unset / 字面 "unset" 当空）

### 验证

- `fast_gate` **49 / 49**
- `tests_route_stats` **26 / 26**
- `verify_sa_plan_live.py` 真实链路 **10 / 10**（本地 35B，22s）

### 遗留

`dgtf_memory/autonomy/route_stats.json` 有 1 条修复前产生的 `action|unset` 脏桶
（无 `identity_kind`，样本 1 条）。低于 recommend 的 5 条门槛，不影响结论。
属真实运行数据，未擅自删除。
