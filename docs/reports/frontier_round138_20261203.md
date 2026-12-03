# 前沿路线 · 第 138 轮：两段失败恢复 1/1

## 目标

5 步双文件目标，两段阻塞：
- 第 2 步故意错误 → 阻塞（done=1）
- 修正、resume → 第 4 步故意错误 → 阻塞（done=3）
- 修正、resume → 最终 done=5/5

## 结果

- block1：blocked，done=1
- block2：blocked，done=3
- final：done，done=5/5
- A=STEP1WRONG2/STEP2
- B=STEP3WRONG4/STEP4
- 14.3s
- 1/1 = 100%（CI 20.7–100）

## 意义

多次阻塞/恢复之间，已完成步骤持续保留；
修复只影响当前阻塞步骤。

## 局限

- 仍为受控文件任务
- 未测恢复中外部状态变化/并发修改
- WRONG 内容留在文件里，验收只查目标串

## 环境

APP 2.16.525
warnings=[]
pending=0
余额 ¥16.60