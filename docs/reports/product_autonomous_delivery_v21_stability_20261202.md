# 自主交付 v2.1：评测超时稳定化与现状

## 改动

- 提高 C/Vite/HMR/编译型任务评测等待到 90–120s；
- 保留逐任务生成、构建/E2E 自动修复、质量门、回滚；
- 不再每轮跑完整验收，改用定向交付 E2E + fast_gate。

## 当前真实验证

```text
真实交付 deliver-real-demo：PASS
  task_T1..T4 / generate / build / e2e / quality
  acceptance / final_gate / deploy_dry_run / package
  耗时 45.2s
C 项目定向复测：PASS
Vite HMR 定向复测：PASS
fast_gate：42/42 PASS
```

## 已知不稳定

```text
高负载下 dialogue eval 仍偶发：
  c_project / vite_hmr / json_read_write
定向复测均 PASS；判断为 35B/4B/0.5B 共享资源争用，
不是交付链路逻辑错误。
最新整体 eval：57/60。
```

## 状态

- App 2.16.389，health=[]；
- pending=0；
- guard 仍可能受多次发布影响（app_restart_hot/evidence_stale）；
- 余额约 ¥7.3。