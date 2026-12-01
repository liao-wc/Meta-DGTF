# 第36轮：产物配对缺口清零，pending=0

## 真实问题

- outputs 历史产物配对缺口：md 无 packed=1354，packed 无 md=8。
- 长期 pending 提案：产物配对缺口需人工确认。

## 处理（可回滚）

- 先用 export_packed_md.py 回放生成 2 个缺失 md。
- 归档孤儿产物到 outputs/archive：
  - md_only：1354 个；
  - packed_only：6 个（空答案不可回放）。
- manifest：docs/reports/outputs_archive_manifest_20261202.json（1360 条）。
- 恢复：python scripts/archive_orphan_outputs.py --restore <manifest>。
- 新增 scripts/archive_orphan_outputs.py（默认 dry-run）。

## 结果

- outputs 审计配对缺口：missing_md_n=0，missing_pack_n=0。
- pending_proposals：1 → 0。
- effective=12/12，active=12。
- health warnings=[]、fast_gate 42/42 PASS。
- App 2.16.350，余额 ¥16.55。

## Guard

- app_restart_hot 仍为开发期自造成；本轮未重启 App。