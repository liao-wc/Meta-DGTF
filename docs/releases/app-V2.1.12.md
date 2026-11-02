# App V2.1.12 发布说明（2026-11-02）

> 类型：PATCH（深链路 cloud 串行化，质量优先）。引擎 V2.2.124 不变。

## 1. 发现：默认深链路 cloud 并行 B 质量显著偏低

热岛题（同 plan，route 0,1,both,all，rounds auto）：

| 形态 | cap | tokens | 墙钟 | ready |
|---|---|---|---|---|
| cloud 默认并行 B | 0.3482 | 334,542 | 345.0s | false |
| cloud serial（样本1） | **0.9000** | 382,582 | 730.1s | true |
| cloud serial（样本2） | **0.8975** | 413,816 | 645.1s | true |

- serial cloud 两次均 ~0.90/ready=true，B 仅 0.3482/ready=false；
- 质量第一 ⇒ 深链路 cloud（quality 档）改为**串行**；
- 代价墙钟约 645–730s（B 345s），效率第二接受。

## 2. 实现

- build_plan：backend=cloud 且 deep_plan ⇒ engine_mode/parallel=serial；
- `backend_route.parallel=serial` 可审计；fast 档不受影响；
- 实跑 plan 验证：热岛题 backend=cloud、parallel=serial、engine_mode=serial。

## 3. 验证

- App selftest 474/0；fast_gate / 一键验收见最新证据。
