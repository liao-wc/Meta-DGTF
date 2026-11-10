# 元 DGTF · v1.21.35 版本更新说明

**发布日期**：2026-09-27  
**上一版本**：v1.21.34  
**类型**：v1.21.34 全跑暴露问题修复

---

## 一、背景

v1.21.34 全跑（四层 4 圈）暴露 4 个问题：

1. 元层 amp 占比 89%/100%/63%，阈值 0.55 反复误报；
2. 元层闭环 closure_reason 只写数字，无未交代张力列表；
3. 修行层跑满 4 圈未触发任何停止判据，判据不适配修行层；
4. self-check 反馈写进 pool.meta 但终端不可见。

---

## 二、改动清单

### [fix-56] 元层 amp 阈值单设

entry==all 时 amp 比例阈值 thr 从 0.55 提到 0.75。

理由：元层几乎全是 & 候选（position 大量 0），
0.55 阈值会把元层正常工作误报为 amp 比例偏高。

### [fix-57] 元层闭环 closure_reason 加列表

闭环清算 clean=False 时，closure_reason 除数字外还包含
具体未交代张力列表；终端也逐条打印未交代张力。

### [fix-58] 修行层不用 idle_new_amp 判据

修行层禁用 idle_new_amp 停止判据。

理由：修行层产出是视角展开不是结构累积，
连续无新 & 在修行层意义不同。idle_new_thread 判据保留。

### [fix-59] self-check 反馈日志可见化

_apply_view_to_pool 写入 pool.meta 时同步打印到终端。

### [fix-60] 修行层 hard_max = 6

DEFAULT_CONFIG 加 per_entry["0"]["hard_max"] = 6。

理由：修行层 4 圈仍持续有新 &，4 圈不足以触发停止判据。

### [fix-61] 元层额外多跑 N 圈

新增 all_extra_rounds 配置（默认 2）。

[fix-53] 元层闭环优先于停止的条件从 layer_no < rounds_n
扩展到 layer_no < _total_rounds。

效果：元层闭环未清算时，可在基础圈数之外多跑最多 2 圈
去尝试清算。

---

## 三、配置变更

dgtf_config.yaml 的 spiral 段可新增：

    spiral:
      all_extra_rounds: 2
      per_entry:
        "0":
          hard_max: 6

若不添加，代码取默认值。

---

## 四、兼容性

- 向后兼容：不改变任何函数签名；
- 不改变宪法级原则；
- 不影响单圈行为。

---

## 五、建议验证

    python -m py_compile 元DGTF-V1.21.35.py
    python 元DGTF-V1.21.35.py "AI是否可以完成数字ic设计" \
        --route 0,1,both,all --rounds 0:4,1:4,both:4,all:4

观察：
1. 元层是否不再触发 too_many_amp_candidates（[fix-56]）；
2. 元层闭环未清算时是否打印具体未交代张力列表（[fix-57]）；
3. 修行层是否不再因 idle_new_amp 触发停止（[fix-58]）；
4. 终端是否出现 [上一圈 self-check 反馈] 日志（[fix-59]）；
5. 元层是否可能跑超过 4 圈（[fix-61]）。
