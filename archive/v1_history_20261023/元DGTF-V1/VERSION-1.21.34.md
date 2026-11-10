# 元 DGTF · v1.21.34 版本更新说明

**发布日期**：2026-09-27  
**上一版本**：v1.21.33  
**类型**：v1.21.33 全跑暴露问题修复

---

## 一、背景

v1.21.33 全跑（四层 4 圈）暴露 6 个问题：

1. [fix-46] markers 过宽，元层描述 all 自身被误报为漂移（68%）；
2. [fix-45] 元层饱和度判定直接停，导致闭环清算未完成；
3. both 层 amp 阈值 0.55 偏严，77%/61%/57% 反复触发；
4. 元层闭环未清算时仍停，4/6 类对撞张力未交代；
5. self-check 诚实度提高但结论未反馈到下一圈；
6. 体力耗尽与自然停止在日志上难区分。

---

## 二、改动清单

### [fix-50] 回退 markers 扩展

撤销 v1.21.33 加入的 all 前缀 markers（all 的 / all 中 / all 里 /
all 自身 / all 作为）。理由：它们是误报源。元层描述 all 自身
（如“all 中包含 X”“all 缺 X”）本来就是元层该输出的。

### [fix-51] 元层饱和度降级为软判据

元层饱和度判定 sat_verdict is False 时，不再直接推 idle_new_amp，
只打印日志。研究层保持原逻辑。

理由：元层的任务是消化对撞张力，不是累积结构。用饱和度判据停
会导致闭环清算未完成。

### [fix-52] both 层 amp 阈值单设

entry==both 时 thr=0.65；entry 为 0/1 时 thr=0.75；all 时 0.55。

理由：对撞层面对两个已完成的 view，候选本就是关系型，属性≠位置
更普遍。0.55 偏严。

### [fix-53] 元层闭环优先于停止

元层停止理由触发时，先跑 _settle_meta 预检查。若 clean=False 且
仍有未交代张力，推迟停止。

### [fix-54] self-check 反馈闭环

_apply_view_to_pool 里读取 view.self_check：
- ing_rephrased=True
- suspicious_candidates >= 3
- suspicious_amps >= 2
任一命中时，写一条 [上一圈 self-check 反馈] 到 pool.meta。
下一圈 prompt 通过 pool.meta 能读到。

### [fix-55] 体力耗尽标记明确化

体力耗尽时 stop_reason 明确写：
「体力耗尽（hard_max=N 圈走满，未触发任何停止判据，是被截断
不是自然停止）」

---

## 三、配置变更

无需改配置文件。所有改动都走默认值。

---

## 四、兼容性

- 向后兼容：不改变任何函数签名；
- 不改变宪法级原则；
- 不影响单圈行为：单圈路径不变。

---

## 五、建议验证

    python -m py_compile 元DGTF-V1.21.34.py
    python 元DGTF-V1.21.34.py "AI是否可以完成数字ic设计" \
        --route 0,1,both,all --rounds 0:4,1:4,both:4,all:4

观察：
1. 元层是否不再出现 all_candidate_drift 高比例（[fix-50]）；
2. 元层是否因为闭环未清算而多跑一圈（[fix-53]）；
3. both 层 too_many_amp_candidates 是否更少触发（[fix-52]）；
4. self-check 反馈是否在下一圈 pool 里出现（[fix-54]）；
5. 体力耗尽时 stop_reason 是否明确标注被截断（[fix-55]）。
