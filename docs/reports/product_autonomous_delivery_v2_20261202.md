# 自主交付 v2：逐任务生成 + E2E 自动修复

## 新增

- 读取 TASKS.json，逐任务调用 remote LLM 生成代码并应用；
- 任务状态/证据回写 TASKS.json；
- 构建失败修复之外，浏览器 E2E 失败也会带错误回 LLM 修复、重建、重跑（最多2轮）；
- 质量门继续记录 lint/typecheck/test/perf/bundle/security（未配置显式 not_configured）；
- 失败自动回滚仍保留。

## 真实交付

```text
deliver-real-demo（待办清单）
PASS task_T1 / T2 / T3 / T4
PASS generate / install / build / e2e / quality
PASS acceptance / final_gate / deploy_dry_run / package
耗时 45.2s
交付包：deliveries/deliver-real-demo_20261202_180702
最终签署门：52f784b5ca889ce2
```

## 验证

- 交付单测：v1 + E2E修复 2 passed；
- dialogue eval：autonomous_delivery PASS；
- 最新整体 eval 58/60：c_project、vite_hmr 偶发失败，定向复测均 PASS；
- fast_gate：42/42 PASS；
- App 2.16.389，health=[]。

## 限制

- c_project/vite_hmr 在并发评测下仍有偶发失败，需稳定化；
- lint/typecheck/coverage 依赖项目自身配置；
- 完整验收因耗时被手动停止，当前未对389跑完整发布门。