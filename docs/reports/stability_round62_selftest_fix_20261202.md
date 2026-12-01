# 第62轮：全量验证 + app_selftest 修复归档检索/覆盖率

## 全量测试

- SA 全套：960 passed / 1 skipped / 0 failed。
- 能力矩阵：1.0；链路 effective=12/12；pending=0。

## app_selftest 真实失败与修复

1) 关键词检索命中（数字IC）=0：归档后历史 md 不在顶层；
   修复：/api/outputs 检索无结果时回退 outputs/archive；
   live 验证命中 34。
2) 读数台 covered(232) > main(176)：
   修复：dashboard packed.covered 封顶 main；
   live 验证 main=187 covered=187。
- app_selftest：PASS 626 / FAIL 0。

## 辅助服务恢复

- BGE 8771：200。
- 本地 LLM 8772：ready。
- 8773 shim 仍 down（低风险，App 自动降级）。

## 状态

- App 2.16.370，health warnings=[]。
- fast_gate：42/42 PASS（snapshot 数字同步后）。
- guard project_ok=True；app_flapping/external/evidence 均低风险。
- 余额约 ¥10.0。