# 元 DGTF · v1.21.32 版本更新说明

**发布日期**：2026-09-27
**上一版本**：v1.21.31
**类型**：跨圈质量闭环 + 去重增强

## 改动清单

- [fix-37] 跨圈合并后重跑质量闭环
- [fix-38] all 层候选漂移检测
- [fix-39] all 层 prompt 硬约束
- [fix-40] 研究层正文债务同步
- [fix-41] 结构饱和度停止理由透明化
- [fix-42] 双通道收敛加窗口
- [fix-43] 新增 _cross_round_dedup()

## 配置变更

dgtf_config.yaml 的 spiral 段新增：

    convergence_window: 2

## 兼容性

不改变宪法级原则；不影响单圈行为。

## 建议验证

    python -m py_compile 元DGTF-V1.21.32.py
    python 元DGTF-V1.21.32.py "AI是否可以完成数字ic设计" --route 0,1 --rounds 0:4,1:4 --quiet
