# 目标轮 70 · acceptance 质量门差异分析：standard_all 应按四层路由口径统计

日期：2026-11-15 12:58（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：70

## 现状（实测）

- fact packs 已累积到 107（并行会话批跑 2 条成功：Argus、考古季）；
- `lead_process_gate_audit` 全局 standard_all 比率 0.43（46/107），audit_unrepaired=40；
- 但按路由拆分：
  - 四层（route 含 both/all）包 112 份，standard_all 真 81 份 ⇒ **比率 0.723**；
  - fact-only（route 0,1）包 107 份：both/all 未跑 ⇒ standard_all=False，但 0/1 层 fact_ok 107/107。
- 结论：当前守卫把「fact-only 包」也计入四层 standard 分母，导致新批跑越多、比率越低（0.49→0.43）。
  fact 题按引擎调度本来就不跑 both/all，因此不能用四层 standard 判它。

## 建议（下一轮）

1. 批跑器强制 `--route 0,1,both,all`（或对 fact 题显式跑四层）再计入 standard_all；
   按 81/112 的比例，再补约 12 条四层全达标包可达 0.75。
2. `audit_unrepaired==0`：需引擎把每包的 decidability_audit bad 行修复（repaired 计数）——
   需要逐包看 bad 行的 issue 类型，属于引擎质量面。
3. 也可让守卫按路由作用域统计（fact-only 用 fact_ok，四层用 standard_all），但这是改门禁口径，需谨慎评审。

## 探针

- 全量探针 PID 22652 运行中（12:49 启动，case 0；预计 60-90 分钟），完成后合并证据清 probe 时序 FAIL。
