# 混合策略时延矩阵（2026-11-30）

同一问题：用一句话解释什么是光合作用

| 路径 | 耗时 | 后端 | 状态 |
| --- | ---: | --- | --- |
| A 本地快答 /api/sa/local_answer | 2876ms | local_hybrid | ok |
| B 显式云臂 backend=cloud | 706ms | cloud | done |
| C 默认 local_first unified | 9.2s | local_hybrid | done |

## 结论
```text
本地快答 <3s；显式云臂最快；
默认 local_first 保证本地优先但含异步/调度开销；
三条路径均返回正确答案。
```

## 当前
```text
App：2.16.188
warnings：[]
```