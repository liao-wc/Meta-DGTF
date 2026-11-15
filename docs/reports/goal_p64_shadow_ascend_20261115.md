# 目标轮 64 · shadow 夹具第二跑结果与 skip 条件定位；staging 发布疑点

日期：2026-11-15 11:58（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：64

## ascend shadow 真跑结果

产物：outputs/_staging/20261115_113545/20261115_115556_如何理解创造与秩序的关系.packed.json
- shadow=True、entry_policy=ascend、goal end=1、views 四层齐全、need_both=True、cost.layers=4；
- **planned_skips=[]**：`_skip_reason` 在题面带张力（「创造与秩序」）时对 both/all 返回空，
  所以状态机不计划跳过；11-08 能出现 skip 的题是「状态机是否在各模式生效？」（无张力 fact 题）。
- audit.json status=pass，但文件**仍留在 staging**（应发布到 outputs/）⇒ 发布环节疑点，需查。

## 判断

- 要一份同时满足 `ontology_scheduler`（shadow+ascend+planned_skips={both,all}）与
  `state_signals`（need_both=True）的夹具，需要：无张力 fact 题 + ascend + shadow + both/all 实际执行（shadow 不真跳 ⇒ views 齐全）。
- 第三次真跑已启动：题面「状态机是否在各模式生效？请给出一句结论。」+ ascend 临时配置 + shadow（PID 4376）。

## 发布疑点（新缺陷）

- `publish_stage_dir` 审计 pass 却未把 staging 文件搬到 outputs/；
  引擎只打印「已保存: outputs/_staging/...」。下一轮需查 publish 返回值与异常（文件占用/重名/权限）。

## 探针

- 全量探针仍被外部终止（11:31），待安静窗口重跑。
