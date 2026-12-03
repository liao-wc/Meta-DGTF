# App V2.16.512

## 新增

- 多智能体证据绑定：文件 / 目标 / 单位（2.16.508）
- 数值坐标证据一致性：最终坐标必须出现在子任务证据（2.16.510）
- 坐标↔目标绑定：同一目标坐标不得与证据冲突（2.16.512）
- 多智能体 critic 文件预检 + 重试后证据复检（2.16.506/507）

## 验证

- evidence_bind：5/5
- numeric_evidence：4/4
- numeric_target_bind：5/5
- multi_agent postcheck 回归：1/1

## 说明

修复发布过程：陈旧 .app_release.lock 与版本标记不一致导致守卫 version_same；
由 app_release 直接完成 2.16.512。
