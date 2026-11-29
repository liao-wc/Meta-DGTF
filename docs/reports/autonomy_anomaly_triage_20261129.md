# Guard 异常分诊与自愈（Round 79，2026-11-29）

## 分诊前
```text
selenium_automation
bge_duplicate
mission_worker_needed
external_automation_unresolved
evidence_stale
```

## 根因与处理
```text
selenium_automation：
  残留 msedgedriver PID 21336（19:28 启动）→ 已终止
bge_duplicate：
  两个 rag_embed_service；仅 PID 28860 监听 8771，
  PID 28032 未监听 → 终止；服务重启后 PID 9936 监听正常
external_automation_unresolved：
  improvement_actions.jsonl 中 guardian:headless_automation /
  guardian:bge_duplicate 两条 open → 标记 done
mission_worker_needed：
  mission queue 已为 0，属旧心跳瞬时残留 → 自动消失
evidence_stale：
  docs/acceptance_latest.json 年龄约 3.9 天（>6h TTL）
  → 需跑完整验收刷新，暂保留
```

## 工具
```text
scripts/autonomy_repair.py（默认 dry-run，--apply 才动手）
  stale_automation_drivers：>30min 的 msedgedriver/chromedriver
  duplicate_rag_embed：只保留监听 8771 的实例
  resolve_stale_guardian_actions：按签名标记 done
```

## 结果
```text
修复：kill 3 个进程，resolve 2 条动作
guard 重启后扫描：selenium_procs=0，bge_procs=0，headless=0
异常：从 5 类降到只剩 evidence_stale（1 个文件，重复计数 3）
BGE 8771 监听已恢复（PID 9936）
```

## 下一步
```text
后台跑完整 final_acceptance 刷新 docs/acceptance_latest.json；
刷新后再确认 guard 异常清零；
再跑一次 quick + FastGate 收口。
```