# Meta-DGTF App V2.16.209（2026-11-30）

## 巡检修复：解码加固 + 混合链 D8 时长/阈值门禁

### dgtf_app/tsa_autostart.py
- taskkill 的两处 subprocess 调用补 `errors="replace"`（保留 locale 解码，中文 Windows 下诊断信息不再变乱码）。
- 修复点：taskkill 输出含非 locale 字节时 `text=True` 会抛 UnicodeDecodeError，把「进程已杀死」误判成 `kill_failed`，且 stop() 提前返回导致 PID 文件残留。
- 影响面：只影响异常路径的诊断字符串，不改变进程控制逻辑。

### scripts/hybrid_delivery_check.py（D8 长稳）
- 新增 `--min-duration`：D8 把 `duration_s` 纳入硬判据（默认 0 = 保持旧行为）。
  背景：旧 D8 只看样本数与百分比，run8 只有 2369.7s（< 45min 要求）仍 PASS。
- 新增 `--min-gpu-free-mb` / `--max-llama-p95`：显存余量与 llama p95 达阈值时打印 WARN，只告警不判 FAIL（桌面占用波动会误报）。
- D8 明细行现在固定输出 `duration=…s`，证据可审计。

### 说明
- 本轮不改答案引擎、不改质量门、不改预算默认档。
- 验证：`scripts/hybrid_delivery_check.py --min-samples 1`（PASS，duration 可见）、
  `--min-duration 999999`（按预期只因 duration FAIL）、`py_compile` 全绿。
