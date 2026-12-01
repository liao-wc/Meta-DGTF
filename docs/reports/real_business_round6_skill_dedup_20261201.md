# 新目标第6轮：技能库重复治理

## 真实问题

- 同名/同签名技能“本机工具任务：jq 解析…”重复15次。
- 根因：propose 只对非 retired 同签名去重，退役后可被反复重建。

## 修复

- propose：任何相同 signature 均去重（含 retired）。
- scripts/audit_skill_library.py：按签名审计并压缩，保留 active>candidate>best retired。
- 压缩前自动备份。
- 单测 test_skill_dedup.py：1 passed。

## 结果

- 技能总数：36 → 22。
- 重复签名组：1 → 0。
- 状态：active15 / candidate3 / retired4。
- 二次审计 removed=[]。

## 发布

- App 2.16.277