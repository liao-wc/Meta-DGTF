# App V2.11.262 发布说明

日期：2026-11-16
主题：Agent 面板标签错位修复 + CADF 盲评废题过滤

> 版本号说明：本修复最初挂在 2.11.260 上，同一时间窗内另一处改动（执行器端口）占用了
> 2.11.260 与 2.11.261，故本段编为 2.11.262。

## 1. 「任务队列 / 消费者结果」点开是空白

**现象**：Agent 面板点「任务队列」显示的是「自主任务」卡片；点「消费者结果」显示的是「CADF 盲评」；真正的队列和结果列表看不见，看着像空白。

**根因**：切换逻辑按 DOM 顺序给 section 编索引：

```js
const secs = document.querySelectorAll('#view-agent .agent-sec');
secs.forEach((s, i) => s.classList.toggle('agent-tab-hidden', i !== idx));
```

但 tab 组之外还挂着两个 `.agent-sec`：

| DOM 序 | 元素 | 属于 tab 组 |
|---|---|---|
| 0 | `#sa-mission-sec`（自主任务） | 否 |
| 1 | `#sa-cadf-blind-sec`（CADF 盲评） | 否 |
| 2 | 任务队列 ← tab 0 | 是 |
| 3 | 消费者结果 ← tab 1 | 是 |
| … | … | … |

索引整体前移 2 位：`tab 0` → section 0，`tab 1` → section 1。初始化那行（默认显示 tab 0）同样错位，所以**一进面板看到的就是「自主任务」**。

**修法**：选择器收窄到 tab 组真正的作用域 —— `#view-agent .agent-grid .agent-sec`，两处（点击 + 初始化）。

## 2. CADF 盲评出废题

**现象**：A 和 B 两个选项是同一句话（`A：0.7 percent` / `B：0.7 percent`），评了没有任何信息量。

**根因**：数据集 `docs/context_ab_blind_latest.json` 30 行里 **28 行 `baseline_answer == pruned_answer`**；`_cadf_blind_next()` 按 `len(votes) % len(rows)` 无条件轮转出题，不看两侧答案是否可区分。

**修法**：

- 新增 `_cadf_answers_same(base, pruned)`：空白折叠 + 大小写归一 + 去包裹引号后判等。只做归一不做语义改写，宁可多判可区分，也不吞真差异。
- `_cadf_blind_next()` 只在「可区分池」里取题；**`case_id` 仍返回 rows 的原始下标** —— 投票端 `_cadf_blind_vote` 靠 `idx % 2` 还原 `ab/ba`，换索引会张冠李戴。
- 池子空了返回 `no_discriminative_cases`，不再硬出一张废题。
- 返回体新增 `pool` / `rows`；前端统计行显示「可评 2/30 题」，池子有多小一眼能看见。

## 3. 验证

**结构探针** `_probe_20261116_cadf_tab.py` 19/19：

- DOM：grid 内恰好 10 个 section（对应 tab 0–9）、grid 外恰好 2 个（`sa-mission-sec` / `sa-cadf-blind-sec`）、旧选择器 idx0 确为「自主任务」、「任务队列 / 消费者结果」是 grid 内第 0/1 个、app.js 两处选择器均已收窄且无残留。
- 后端（AST 抠函数 + 沙箱数据，真实数据集字节未变）：
  - 真实集：可评 2 / 总 30，`case_id=3`，选项确实不同，`pool/rows` 读数正确；
  - 变异体 1：全同答案 ⇒ `no_discriminative_cases`；
  - 变异体 2：唯一可评题 ⇒ 只出它，不串到同答案行；
  - 变异体 3：空数据集 ⇒ `no_blind_dataset`；
  - `case_id` 原始下标的 `ab/ba` 顺序与选项一致（专守"换索引导致投票记反"）。

**真入口点击** `_probe_tab_cdp.mjs`（无头 Edge + CDP，真点 tab）：

| 点击 | grid 内可见 section |
|---|---|
| 任务队列 | 任务队列 |
| 消费者结果 | 消费者结果 |
| 技术知识 | 技术知识库 |
| Super Agent 会话 | Super Agent 会话 |

同一次运行读到 `#agent-task-n = 130`（队列真加载）、CADF 统计行 `已评 0 · baseline 0 / pruned 0 / tie 0 · 可评 2/30 题`、选项 `A：5.7 percent` / `B：The PPI year-over-year reported in REC-02 is 5.7 percent.`（不再相同）。

**门禁**：`node --check` 通过；`py_compile` 通过；fast_gate 32/0；App selftest 495/0；`app_version_check` exit 0。

## 4. 遗留问题（不是 UI bug）

数据集 28/30 不可评，等于**上下文裁剪对答案零影响**的证据。当前产物上盲评可评池只剩 2 道，出不了 A/B 结论。要继续用 CADF，得重造剪枝臂让它真改变答案；否则就该承认这一版 A/B 无差异。
