# 物理断网测试

需要管理员 PowerShell。

```powershell
powershell -ExecutionPolicy Bypass -File scripts/physical_offline_test.ps1 -Adapter "以太网"
```

脚本会禁用网卡 60 秒，期间手动执行离线签署测试，然后自动恢复网卡。

当前环境不是管理员，所以未执行物理断网；逻辑断网 E2E 见 `docs/offline_e2e_latest.json`。
