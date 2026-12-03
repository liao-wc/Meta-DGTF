# 前沿路线 · 第 81 轮：三步骤长期目标 3/3

## 任务

目标环（P5）：
1. write_file 写 goal_long_artifact.txt，内容 GOAL_LONG_OK
2. append_file 追加 STEP2_OK
3. read_file 读取并报告

每步都有 file_contains 验收器。

## 结果

- goal status=done
- steps_done=3/3
- artifact:
  GOAL_LONG_OK
  STEP2_OK
- 6.6s
- goal_long_3steps：1/1 = 100%（CI 20.7–100）

## 说明

- 验收器不是“看 LLM 回答”，而是检查磁盘文件；
- 步骤 1/2/3 全部通过后才标记 done；
- 这是 P5 长期目标的最小但真实的闭环。

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥27.17