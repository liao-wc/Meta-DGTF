# Meta-DGTF App V2.16.617

## 内容

门禁闭环的**真实自愈验证**，以及验证中发现并修复的两个设计缺陷：门禁全量扫描、
结构化诊断只认多行文本。

### 验证：闭环真的能自愈

新增 `scripts/verify_gate_loop_live.py`，用临时探针 `scripts/_sa_gate_probe.ps1`
走完整链路（用完即删，不碰任何真实脚本）：

```
写入含 -NoNewWindow 的坏脚本
  → infer_gates 推断出 ps_syntax
  → 真跑门禁，判红（scanned=1）
  → structure_gate_failure 产出诊断
       "scripts\_sa_gate_probe.ps1: 后台服务不应共享控制台，改用 -WindowStyle Hidden"
  → fix_fn 真修文件
  → 第二轮跑门禁，通过
  → 独立复跑确认真的绿了（不是闭环自欺）
```

12/12 PASS，两轮收敛。

### 缺陷一：门禁总是全量扫描

`ps_syntax` 的 cmd 固定为全扫，改一个文件也要扫 35 个。后果不只是慢——错误信息会被
`output[-2000:]` 截断淹没，探针的报错根本看不到，诊断等于失效。

修法：
- 映射表新增 `file_scoped: true` 与 `{files}` 占位
- `Verifier.run_gate(name, files=...)` 替换占位；无 files 时退化为全扫
- `run_inferred_gates` / `verify_and_retry` 都把变更文件传下去

修复后 `scanned: 1`。

★ 过程中漏过一处：`verify_and_retry` 内部的 `run_gate(g)` 一开始没传 files，
外层改了内层没改，仍显示全扫。**「改了入口忘了内层调用」是这类重构的典型漏点。**

### 缺陷二：结构化诊断只认多行文本

`check_ps_syntax.py` 输出单行 JSON，原来按行匹配会把整行当成一条诊断，信息量等于零。

修法：诊断函数增加 JSON 分支，解析 `results` 里 `ok:false` 的条目并拼出
`path: issues`。现在能准确给出「哪个文件、什么问题」。

### 判据

- `tests_gate_loop` 18 → **23 项**：新增定向扫描（files 真的传到门禁）、
  映射表 `file_scoped` 与 `{files}` 占位、JSON 输出可被诊断解析
- `tests_gate_loop` 的 `fake_run_gate` 桩同步新签名（改公共接口必须同步所有桩）

### 验证

- `fast_gate` **49 / 49**
- `tests_gate_loop` **23 / 23**
- `verify_gate_loop_live` **12 / 12**（真实门禁、真实文件、两轮自愈）
