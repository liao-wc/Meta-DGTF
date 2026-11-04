# 新 ascend/descend 独立盲评（2026-11-05）

盲评员：独立 AI（blind-reviewer）；只读答案，不看项目自评。

## A = ascend（route 0→1）
- directness 3；substance 3；falsifiability 3；tension 4；novelty 4；
- **overall 3**；
- 最大缺陷：关系答案未落定；唯一直接谈关系的候选自相矛盾（登记构成创造 vs 登记只是标记）；对撞层 `__BUDGET_STOP__`、元层 0 圈；
- 未证前提：V5.0 跳变无指认、10/17 与 10/31 外部事实未核、密度唯一差异、吸收判据未验；
- 定义展开：有；换题：部分。

## B = descend（route 1→0）
- directness 2；substance 3；falsifiability 2；tension 3；novelty 3；
- **overall 2**；
- 最大缺陷：把“如何理解”换成“如何测量/能否判定”的方法论；自认“换对象，并非逼近答案”；答案层无关系实质；
- 未证前提：操作化定义、共同时间基准、准实验前提、1017 外部事实、α=1.000；
- 定义展开/换题：是。

## 结论
- 两份都不能按项目自称 `verified/ready` 采信；
- A 略优于 B；
- 两者 directness 与 falsifiability 均偏弱；
- 需重做综合层，撤下未兑现的 ready 声明。

## 引擎护栏更新
- 新增 self-defeat 正则：`换对象.{0,24}并非.{0,12}逼近`；
- 对 B 产物离线回放：guard 命中并强制 `answer_ready=False`；
- 对 A 的“关系未落定”未加正则（避免误杀诚实留白）。

证据：docs/blind_ascend_descend/scores_reviewer.json。
