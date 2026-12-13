# App V2.16.635

## 修复：四层契约硬闸此前零判据

`dgtf_v2/contracts.py` 的 `validate_result()` 是执行面**唯一**的硬闸，守着项目三条红线：

- **0 层（修行·发散）不许给答案/决策** —— 只发散不收敛
- **both 层（对撞·辩证）不许删败方** —— 失败与悬置必须全留痕
- **1 层三态标签必须合法、decidable 必须带引用** —— 缺项写 undecided 不冒充
- **all 层（元·闭合）必须显式写 not_do / residual_risks / provenance** —— 全留痕

它被 **6 个模块依赖**（模块依赖度全库最高），但此前**没有任何判据**。
常量改松、分支被删、判据失效 —— 架构约束会静默失效，而产品对外的核心承诺正是这套约束。

### 怎么发现的

不是猜的，做了模块 × 判据覆盖审计（`docs/_audit_module_coverage.txt`）：
131 个模块、80 个判据，**74 个模块从没被任何判据碰过**；按"被多少模块 import"排序，
`contracts`（6）排第一，`dgtf_oracle` / `subgoal` / `visit_contract`（各 3）随后。

## 补的判据（23 项，含变异体与对照）

`dgtf_engine/dgtf_v2/tests_contracts.py`，接进 fast_gate（58 → 59）：

**先立基线防过度拦截**：四层各自合法产物都不判违规（N1–N4）。
**再逐条打红**：
A entry 不符 / B 缺输出 / C 越权输出 / **D 0 层给答案** / E 0 层 aspect_map 空 /
**F 1 层 decidable 无引用** / G 非法三态标签 / H coverage 越界 /
**I both 层缺 defeated（删败方）** / J 缺 synthesis /
**K all 层缺 not_do** / **L 缺 residual_risks** / M 动作缺字段。
**状态机**：O 0 层未跑 ⇒ 1 层不可选 / P 0、1 未 done ⇒ both 不可选 / Q 预算耗尽 ⇒ 无动作。
**变异体**：R 清空 forbidden ⇒ 只靠常量的越权项不再判违规；R2 恢复后同样产物判违规。

### 变异体第一次失败，暴露了一个设计事实

最初拿 `answer` 做变异体，清空 `forbidden` 后**仍被判违规** —— 因为 0 层的
`answer/decision` 有**双重保护**：`forbidden` 常量 + `validate_result` 里的硬编码分支
`if art.get("answer") or art.get("decision")`。

`closure` / `final_claim` 只有常量这一层保护。改用 `closure` 后变异体通过，
并加 R2 对照证明差异真由常量造成。

这条值得记住：**「0 层不许给答案」比其它越权项守得更严**，改这段代码时要同时动两处。

## 证据

- 判据 23/23
- `fast_gate` **59/59**

## 剩下没做的

覆盖审计里还有 `dgtf_oracle` / `subgoal` / `visit_contract`（各被 3 个模块依赖）
未覆盖，以及 70 个低依赖模块。审计明细留在 `docs/_audit_module_coverage.txt`，
不假装这次把 74 个全补了。
