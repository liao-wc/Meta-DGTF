# 目标轮 63 · shadow 夹具真跑（dialectic 成功，ascend 进行中）

日期：2026-11-15 11:54（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：63

## 夹具真跑

- 第一次：`DGTF_LAYER_SCHEDULER=off`（shadow）+ 默认 dialectic policy，题面「如何理解创造与秩序的关系？」，
  route 0,1,both,all，rounds=1：**成功**（约 4 分钟），产物
  `outputs/20261115_113445_如何理解创造与秩序的关系.packed.json`。
  实测属性：raw shadow=True、enforce=False、policy=dialectic；ontology: shadow=True、
  need_both=True、zero=process_cut、cost.layers=4、planned_skips=[]。
  ⇒ 可满足 test_state_signals（need_both True + zero 合法），仍不满足 test_ontology_scheduler
    （需要 entry_policy=ascend 且 planned_skips={both,all}）。
- 第二次：用临时配置 `runs/_shadow_ascend_cfg.yaml`（traversal_policy 改 ascend）+ shadow 环境跑同一题；
  截至 11:54 仍在跑（已 16 分钟，route all 层内容多）。

## 探针

- 全量探针 PID 18144 在 11:31 前后被外部终止（partial 未更新，case0 未完成）；
  与并行会话/外部清理的时间关联需继续观察。

## 下一步

1. ascend shadow run 完成后评估：若 planned_skips={both,all} 且 need_both=True，则一份夹具同时满足
   ontology_scheduler 与 state_signals；否则分别放置并用 mtime 排序（state_signals 用 dialectic 包，
   ontology_scheduler 用 ascend 包——两者不能同时满足时需拆分测试夹具策略）。
2. guard_replay/survey/enforce_loss 需要专门的学习轨迹夹具（21 份 survey / skip→learn→no-skip）。
3. 探针在安静窗口重跑。
