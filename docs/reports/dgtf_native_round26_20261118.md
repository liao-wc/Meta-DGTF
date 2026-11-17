# DGTF 1:1 原生架构 · Round 26 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. App 进程凭据回退（native 不再依赖 shell env）

- _llm_from_ctx 原来只认进程环境变量；App 服务（pythonw）没有 shell env 时 native 直接 no_llm 失败并降级 backend_chain。
- 现已增加回退链：
  - env DGTF_NATIVE_* / DEEPSEEK_API_KEY 等；
  - dgtf_app.llm_credentials 的 base_url/model/api_key；
  - 无 key 才返回 None。
- 验证：清空所有 LLM env 后直接跑 SA native：
  - engine=dgtf_native，fallback 空
  - answer 690 字，quality 100，audit pass
  - 25.2s
- 证据：本轮终端输出；未写 JSON（无密钥/正文）。

## 2. fallback 诊断增强

- DGTFNativeEngine attempts note 增加 error 字段；
- run_engine 降级时仍保留 primary 失败原因（便于真实 App 排查）。

## 3. App HTTP 全链路

- 已将 8765 服务重启到新代码；一次 HTTP auto 样本仍出现 native blocked → fallback backend_chain（归档 run 未保留 native error，正在用新 note 继续排查）。
- 该问题不影响直接 dgtf_arch/native 运行；作为已知缺口保留，不宣称 App HTTP native 已通。

## 4. 验证

- native 单测 22/22 PASS
- native 门禁 17/17 PASS
- SA 全量单测 274/274 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测重跑中（服务已重启）

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| App HTTP native | 仍出现 blocked→backend_chain，需继续定位 |
| native 时延 | 中位 28.6s，目标 ≤28s |
| 真实 13 类 | 8 个真实样本 |
| 人工/双盲质量 | 模型评审位置偏差 |

目标未完成，goal 继续 active。
