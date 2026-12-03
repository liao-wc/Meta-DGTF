# 前沿路线 · 第 168 轮：工件保留清单 17/20

## 新能力

scripts/artifact_retention_check.py：
- 扫描 docs/reports/swebench_*.json 与磁盘 case
- 按实例生成 artifacts_manifest.json
- 输出 ARTIFACT_RETENTION.md 表（实例/仓库/可重放/用例路径）
- 明确列出缺口

## 结果

- 实例：20
- 可重放：17/20
- 缺口：requests-1963、requests-2317、requests-3362
- 清单路径：
  dgtf_memory/evals/artifacts_manifest.json
  docs/reports/ARTIFACT_RETENTION.md

## 意义

把“事后恢复失败”变成“事前可见缺口”，
后续发布/评测可以直接消费清单。

## 限制

- 只是清单，不自动备份/恢复
- 未接入发布门禁
- 缺口仍存在

## 环境

APP 2.16.542
warnings=[]
pending=0
余额 ¥7.85