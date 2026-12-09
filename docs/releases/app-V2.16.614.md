# Meta-DGTF App V2.16.614

## 内容

SA 分层能力方案「阶段四：数据驱动路由」落地。新增任务类型 × 模型的路由统计层，
累积真实运行数据并给出建议，但**不自动改写路由决策**。

### 新增（`dgtf_engine/sa/route_stats.py`，纯数据层）

- **`record_route(task_class, model, ok, elapsed_ms, tokens, rounds, gate)`**：
  按 `task_class × model` 累加 n / ok / fail / avg_ms / tokens / rounds_sum /
  gate_pass / gate_fail，写入 `dgtf_memory/autonomy/route_stats.json`。
  桶数上限 400，按 last_at 淘汰。
- **`aggregate(task_class)`**：输出打分行（fail_rate / avg_rounds / avg_ms /
  tokens / samples），按「失败率 → 平均轮数 → 平均耗时 → token」排序。
- **`recommend(task_class, min_samples=5)`**：样本不足返回 `ready=False`
  并注明 `insufficient_samples`；**绝不用 2、3 条数据编排名**。
- **`snapshot()`**：给 UI/审计的紧凑视图。

### 接线

`orchestration_stats.record()` 末尾顺带写 route_stats —— 与既有记录同一次调用、
同一份 plan，不新增侵入点。模型标识取 `plan.backends`（空则记 `unset`）。

★ 修一个静默失效：原用 `from .route_stats import` 相对导入，若该模块被以顶层方式
导入（脚本 / 测试）会 ValueError，异常被 except 吞掉 ⇒ 路由数据静默不落盘。
改为双路导入（包内相对 / 顶层绝对）。

### 判据

- `scripts/tests_route_stats.py`：17 项断言，重点覆盖「样本不足不编排名」、
  失败率/轮数排序、任务类型隔离、文件损坏不崩、接线真的落盘。
- `fast_gate` 新增第 49 项 `route_stats`；A5f 48→49；README/快照数字 49/49。

## 尚未做（刻意）

- **不自动改 mode/backends**：建议是给人看的、给后续阶段用的，当前没有足够数据
  支撑自动切换。等 `recommend()` 在真实任务里连续给出稳定结论再谈接入。

## 门禁

- `fast_gate` **49 / 49**
