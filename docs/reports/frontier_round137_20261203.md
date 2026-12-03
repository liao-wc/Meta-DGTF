# 前沿路线 · 第 137 轮：5 步中途阻塞恢复 1/1

## 目标

5 步双文件目标，第 3 步故意写 WRONG→阻塞：
1-2 步应保留完成
3 步修正后 resume
4-5 步继续完成

## 结果

- 阻塞时：status=blocked，done=2/5
- update_step 修正第 3 步
- resume + run2 → done
- 最终 done=5/5
- A=STEP1STEP2，B=STEP3STEP4
- 12.7s
- 1/1 = 100%（CI 20.7–100）

## 修复

goal_long5 glob 会误匹配 goal_long5_recover：
- goal_long_5steps 收紧为 goal_long5_2*.json
- recover 单独一行

## 环境

APP 2.16.525
warnings=[]
pending=0
余额 ¥16.60

## 限制

- 仍为文件工具链，无外部状态变化
- 仅一次阻塞/一次修复；多段失败未测