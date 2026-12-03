# 前沿路线 · 第 89 轮：阻塞目标修复恢复 1/1

## 新能力

- agent_goals.update_step(gid, idx, text, verify)
- goals API：action=update_step
- 恢复链：blocked → 修正步骤 → resume → run → done

## 评测

1. 目标步骤验收器故意要求 RIGHT_OK，agent 只能写 WRONG_OK
2. run → blocked（retry=0）
3. update_step 改为写 RIGHT_OK
4. resume_goal + run_goal_loop
5. 结果：
   - blocked=true
   - updated=true
   - resumed=true
   - final_status=done
   - artifact=RIGHT_OK
   - 4.2s
   - goal_repair_resume：1/1 = 100%（CI 20.7–100）

## 发布

APP 2.16.495
- update_step API 已上线
- 不存在的 goal 返回 goal_not_found
- health=[]
- pending=0
- 余额 ¥23.33

## 环境

APP 2.16.495
warnings=[]
pending=0
余额 ¥23.33