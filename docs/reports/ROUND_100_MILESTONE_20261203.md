# SA 100 轮里程碑报告（2026-12-03）

## 本轮新增

- 审计过滤器：goal_id / event / limit
- API 参数：/api/agent/goals?action=audit&goal_id=&event=&format=md|csv
- 实测：goal_id 过滤 3 条、event 过滤 1 条
- APP 2.16.489，health=[]，pending=0，余额 ¥3.73

## 100 轮累计能力

### P1 官方 benchmark
- 自适应 SimpleQA：n=592，judge 41.9%，CI 38.0–45.9（宽 7.9）
- 累计成本 ¥2.72，全量估算 ¥19.93
- 覆盖 592/4332 = 13.7%，**未完成全量**

### P2 仓库级
- 合成多文件重构 13/13（18 文件追加、单/双符号迁移）
- 真实 SWE-bench Lite 5/5：requests×3 + flask×2
- 限制：离线派生测试、Python3.13 shim、非官方 harness

### P3 浏览器/电脑
- 浏览器 7/7：静态/多页/动态异步/登录多标签/持久 profile/真实 httpbin
- UIA：读/输入/点击/关闭 + HWND 所有权安全门
- 限制：真实复杂站点/反爬/验证码未覆盖

### P4 多模态
- 本地 GPU Qwen2.5-VL-3B（llama.cpp mtmd）
- 视觉任务 7/7（读字/按钮/图标/形状）
- OCR 锚定 grounding 0.1–0.2s
- crop/refine 实验负结果，不启用
- 限制：3B Q4、6GB 显存，不是前沿 VLM

### P5 长期目标
- 目标板/执行环/验收器/审批门/审计日志/审计面板/MD/CSV 下载/过滤
- 限制：多智能体与长期任务仍只有基础能力

## 与“前沿”的真实差距

1. P1 全量未跑完（预算不足）
2. SWE 5/5 不是官方 harness 分数
3. OSWorld 类任务仅为本地 fixture + httpbin
4. 视觉为 3B 量化模型，非 VLM 前沿
5. 多智能体/长期目标未做大规模验证

## 结论

SA 已具备“可验证的能力环”：benchmark 序贯评测、仓库级修复、浏览器操作、本地视觉、目标审计。
但距离前沿仍是“有闭环、无规模”：**不能宣称前沿**。

## 环境

APP 2.16.489
health=[]
pending=0
余额 ¥3.73