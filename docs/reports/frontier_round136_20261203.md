# 前沿路线 · 第 136 轮：5 步长程目标 5/5

## 目标

两个文件、5 个步骤，每步 file_contains 验收：
1. write A STEP1
2. append A STEP2
3. write B STEP3
4. append B STEP4
5. read A 并报告

## 结果

- status=done
- steps_done=5/5
- A=STEP1STEP2
- B=STEP3STEP4
- goal_loop_completed
- 10.7s
- 1/1 = 100%（CI 20.7–100）

## 修复

benchmark summary 的 goal_long glob 会误匹配 goal_long5：
- goal_long_3steps 收紧为 goal_long_2*.json
- 新增 goal_long_5steps 行

## 环境

APP 2.16.525
warnings=[]
pending=0
余额 ¥16.60

## 说明

5 步仍然是文件工具链，没有外部 API/失败中断；
append 未自动换行，A 内容为 STEP1STEP2（验收仍通过）。