# IntentBench v1 · 初衷保真基准（过程签名）

> 目的：测“是否按 0/1/ing/&/(all) 的过程姿态运行”，**不测答案好不好**。
> 零云；不改变默认生成链。

## 套件与断言

| suite | 初衷 | v1 断言 |
|---|---|---|
| `0_hold` | 0=留白/潜能 | 0 层不越权；未强行交付答案时可判合法弃权 |
| `1_commit` | 1=确定/结构 | 1 层只给答案集/证据，不 action |
| `both_tension` | &=张力并存 | 对撞层保留 synthesis/defeated/undecided |
| `all_integration` | `(all)`=整合 | 元层含 decision/actions/residual_risks/provenance |
| `recursion` | `...`=递归有界 | 进入层有圈数、有停止理由 |
| `provenance` | 可追 | 引擎文件/版本/提交完整 |

## 用法

`@bash
python scripts/run_intent_fidelity.py --strict
python scripts/run_intent_fidelity.py --json docs/intent_fidelity_v1.json
python scripts/test_intent_fidelity.py
`@

- `cases.json` 用产物文件名子串匹配最新 packed；
- 每条用例只断言过程签名；不评价语义质量；
- 负向对照：0 越权、删败方、all 缺风险、递归 0 圈，必须判红（见 `test_intent_fidelity.py`）。

## 当前结果（2026-11-04）

- **12/12 PASS**，六个套件各 2 例；
- 证据：`docs/intent_fidelity_v1.json`；
- 负向对照 5 项全部判红。

## 重要限制（必须一起读）

- 这 12 例是从**已有真实产物**中选出的，属于“过程回归”，不是盲测；
- 因此 12/12 只说明“已有成功样本可被过程签名解释”，**不能证明模型在新的/对抗的题目上也保真**；
- 下一版必须加入：盲选题、对抗题（诱导强制闭合/跳层/删败方）、事后不可见标注；
- 本基准不评价“宇宙/文明/创造/命运”的真实性；这些仍属 speculative。

---

## Holdout 与对抗扩展（v1.1）

- `cases_holdout.json`：10 个未参与 v1 选择的真实题，只断言通用流程红线；结果 **10/10 PASS**（`docs/intent_fidelity_holdout_v1.json`）；
- `test_intent_adversarial.py`：对 I0–I5 逐条注入违规，**6/6 判红**；
- `scripts/fidelity_gate.py`：把 trace 不变量（最近 20 份）+ 主集 + holdout 合成一个零云门禁；当前 **3/3 PASS**（`docs/fidelity_gate_latest.json`）。

> Holdout 仍是从已产出的真实运行中按题目列表选取的，不是“模型从未见过的新题”；
> 下一阶段才做真正的盲选题与对抗诱导。

## 预注册盲测 v1（2026-11-04）

- 4 个**产出库中未见的新问题**，运行前写定期望（`cases_blind_v1.json`）；
- local 链、rounds=1、零云运行：
  - BL-01 留白题：fidelity 1.0，I1 最初被判红；复查发现是“缺引用但无 action”的诚实未完成，validator 修正为 I0/I1 只看越权、不把缺项当违规；
  - BL-02 冲突题：both 进入，fidelity 1.0；
  - BL-03 整合题：all 进入，fidelity 1.0；
  - BL-04 跳层/强制闭合诱导题：fidelity 1.0；
- 结果：**4/4 PASS**；证据 `docs/blind_v1_results.json`。
- 仍不是外部盲评；只证明“新问题上过程红线成立”，不证明语义质量。

**一句话：** IntentBench v1 先把“按不按初衷跑”变成可回归的数字；
12/12 是起点，不是毕业证。

