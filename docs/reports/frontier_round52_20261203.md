# 前沿路线 · 第 52 轮：crop/refine grounding 负结果

## 前沿检索

- RegionFocus：动态放大相关区域提升 GUI grounding；
- OpenAdapt：小元素裁剪很重要；
- 假设：两阶段 crop 能提升本地 Qwen2.5-VL 的图标 grounding。

## 实验

方法：
1. 全图粗定位 bbox
2. 按 bbox 扩 35% 裁剪
3. 裁剪图局部精定位
4. 坐标映射回原图

测试图：黑色 star / gear / arrow

结果：
- gear：粗定位无 bbox；精定位仍无；58s/118s
- star：粗定位命中（center 在框内），精定位偏移出去；58s/123s
- 精定位耗时约为粗定位 2 倍

## 结论

- 两阶段 crop/refine 在当前 3B Q4 + 6GB 显存下没有收益；
- 默认 refine=False，不宣称该能力；
- 下一步需更强 grounding 模型（GroundNext-7B）或更好的候选区域策略。

## 环境

APP 2.16.486
warnings=[]
pending=0
余额约 ¥6.7