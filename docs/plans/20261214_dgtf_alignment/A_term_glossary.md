# A · 术语表（Glossary）

- 日期：2026-12-14
- 用途：统一文档/代码/提示词用词，停止“同名不同义、同义不同名”
- 约束：本表只定义**当前仓库**事实，不引入未实现的概念

## 1. 核心符号

| 中文名 | 英文名 / 推荐标识符 | 定义（当前事实） | 禁止混用词 |
|---|---|---|---|
| 修行层 | `layer0` / `practice` / entry `"0"` | 发散层：摊开潜在方面，产出 aspect_map / suspensions / probe_queue / novelty_curve；**不答不裁不闭合** | 「0 态」「潜藏状态」「0 token」 |
| 研究层 | `layer1` / `research` / entry `"1"` | 收敛层：对可判定子问题给三态答案 + 弃权 + 引用 + 债务；**不闭合决策** | 「1 态」「确定结构」「最终答案层」 |
| 对撞层 | `both` / `dialectic` / `collision` | 论证层：把 0 的方面与 1 的答案放进同一论证场，产出 synthesis / argument_graph / tension_set；**不删败方** | 「& 层」可作为口语，但代码/契约字段一律写 `both` |
| 元层 | `all` / `meta` / `closure` | 闭合层：decision / actions / not_do / residual_risks / provenance / confidence；**不重写前层** | 「(all) 层」「顿悟层」「终点层」 |
| 生成流 | `ing`（仅历史/提示词用语） | 旧框架的时态算子；当前无独立层，指“上游生成物”，在 both 提示词里以「ing 输出」出现 | 「ing 层」「第 5 层」 |
| 张力 | `tension` / `tension_set` / `tension_from` / `&` | both 层的一等产物：不可通约点的显式记录；`&` 只作历史符号与提示词标记 | 「冲突分」「矛盾度」（尚无此指标） |
| 回滚 / 续跑 | `rollback` / `resume_ckpt` / `live_checkpoint` / `...` | 层级断点：复用已完成层、跑中快照；**不是** token 级撤回 | 「KV 回滚」「句内回滚」 |
| 全息整合 | `(all)` / `integration` | 旧框架的收敛意象；当前对应 all 层闭合包，**不是必须到 1.0 的终点** | 「all=1.0」「顿悟达成」 |
| 道势能 | `potential`（仅 `traversal_plan.py` 角色名） | 旧框架的动态采样势能（熵+梯度方差）；**当前无实现** | 「potential 变量」「动态温度」（当前是固定 0.6 默认） |
| 转化门 | `/` / `transition` | 旧框架的采样切换；当前对应层间 handoff 与 policy/jump 跳转 | 「softmax 门」「硬切换阈值」 |

## 2. 机制与产物

| 中文名 | 英文名 / 推荐标识符 | 定义 | 禁止混用词 |
|---|---|---|---|
| 三通道 | `content` / `context` / `self` | 写了什么 / 凭什么写 / 自己怎么看这次写 | 「三平面」（三平面是 EML/调度/契约） |
| 三平面 | `EML` / `Scheduler` / `contracts` | 知识面 / 控制面 / 执行面，各有唯一写入权 | 「三层」「四层」 |
| 四层契约 | `F2`–`F5` | F2=all ClosurePackage；F3=1 AnswerSet；F4=both 论证图；F5=0 生成+审计 | 「接口文档」「schema」 |
| 闭合包 | `ClosurePackage` | all 层交付物：decision/actions/not_do/residual_risks/provenance/confidence | 「总结」「结论段」 |
| 答案集 | `AnswerSetPackage` | 1 层交付物：三态答案、coverage、citations | 「答案列表」 |
| 论证图 | `argument_graph` | both 层交付物：synthesis、defeated、undecided、conflict_resolution | 「胜负表」「评分表」 |
| 悬置 | `suspension` | 判断过、决定不碰，写明理由与状态；**不打分** | 「失败」「TODO」 |
| 债务 | `debt` / `debt_set` | 研究层未清偿的可判定项；可重新挂账 | 「待办」「欠账」 |
| 未对齐 | `unaligned` / `undecided` | 合法结果，不是错误 | 「失败」「未完成」 |
| 读数 | `reading` / `quality_reading` | 门的实测数值 + 证据文件 | 「分数」「评分」（易与评分混淆） |
| 证据单一事实源 | `evidence_source` | `docs/*_latest.json` 里的当前有效读数 | 「README 数字」（README 是展示层，不是源） |
| 待决策 | `pending_decision` | 必须由仓库所有者拍板的事项（如许可证二选一） | 「TODO」「待定」 |

## 3. 写文档时的三条硬规则

1. **层 id 只用** `0 / 1 / both / all`；`0 修行 / 1 研究 / both 对撞 / all 元` 只在首次出现时作注释。
2. **旧符号只在两种场合出现**：历史/研究文档（`docs/history/`、`docs/research/`、`docs/business/`）与提示词引文；产品/契约文档一律用当前术语，并加一句“旧符号 `&`/`(all)`/`ing` 的对应关系见 `A_concept_alignment.md`”。
3. **不把“张力”写成形容词**。张力必须有载体：`tension_set`、`tension_from`、`defeated`、`undecided` 之一。
