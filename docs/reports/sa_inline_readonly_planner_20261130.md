# 通用只读 mission 确定性规划兜底（Round 133，2026-11-30）

## 问题
```text
无 template/actions 的通用 mission：
  goal=列出 tmp 目录前 3 个文件名并保存到记忆
  真实执行 50s 仍卡 step0，manual stop 后 blocked。
```

## 修复
```text
autonomy_driver.start：
  无显式 actions 且非 plan_only 时，
  调用 _inline_readonly_actions(goal) 做确定性只读规划：
    tmp 列目录 → list_dir tmp
    docs/…md 读取 → read_file
    git/工作区状态 → run_cmd git status --short
  命中则不再等通用 LLM 规划。
```

## 实测
```text
goal=列出 tmp 目录前 3 个文件名（无 template/actions）：
  12.3s
  status=done
  steps_done=1
  stop_reason=budget_steps
  last_note=actions:ok
```

## 边界
```text
只对常见只读目标做确定性兜底；
未命中的目标仍走原规划链；
普通模式未动。
```

## 当前
```text
App：2.16.175
warnings：[]
```