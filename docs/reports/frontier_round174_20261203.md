# 前沿路线 · 第 174 轮：SWE case 全量快照（零成本）

## 背景

此前只有 3 个重建用例进入 docs/reports/swe_cases，
其余 17 个仍只在 gitignore 的 dgtf_memory 下，存在丢失风险。

## 新能力

scripts/swe_case_snapshot.py：
- 扫描 dgtf_memory/evals/work/swe_*_case
- 复制 test_*.py / probe_*.py / *.json 到 docs/reports/swe_cases
- 写 SNAPSHOT_MANIFEST.json（case → files）
- 幂等：内容相同不重复复制

## 结果

- 快照 case：20
- 复制文件：28
- docs/reports/swe_cases 现有：
  23 个目录、34 个 .py
- 无 LLM 成本

## 意义

把“工件会丢”变成“工件受版本管理”，
后续可用该目录直接重建/审查用例。

## 限制

- 只快照测试用例，不快照仓库源码
- 用例仍是“验证已修复仓库”形式
- 未接入 CI/发布门禁

## 环境

APP 2.16.542
warnings=[]
pending=0
余额 ¥5.56