# 混合臂延迟全量读数（2026-11-28）

## mode 维度

```text
deterministic_first：runs 14，done 4，total_ms 1182，avg_ms 84.4
engine_first：runs 19，done 16，total_ms 103856，avg_ms 5466.1
evidence_first：runs 4，done 0，total_ms 300，avg_ms 75.0
```

## 首臂维度

```text
deterministic：runs 14，done 4，total_ms 1182，avg_ms 84.4
engine：runs 23，done 16，total_ms 104156，avg_ms 4528.5
local：暂无首臂调用
cloud：暂无首臂调用
```

## 本次 evidence_first

```text
目标：修复不存在的补丁文件（两轮）
attempt 1：deterministic_first
attempt 2：evidence_first，first=engine，elapsed_ms=147
```

## 结论

三条 mode / 两条首臂已有真实延迟；local/cloud 目前只作为回退候选，未真实首调用。
失败任务的 latency 也会记录，不伪造成功率。