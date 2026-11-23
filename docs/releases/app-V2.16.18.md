# App V2.16.18（2026-11-23）

## M2 技能生命周期
- 新增 dgtf_super_agent/src/skill_lifecycle.py。
- 候选技能来自有工具证据的成功轨迹。
- 两次成功验证且成功数>失败数 → active；失败≥3 → retired。
- 主动召回并注入治理提示，标注“必须重新验证，不得盲信”。
- API：GET /api/self/skills；POST /api/self/learn（propose/validate/promote/retire/observe）。

## 实机
- 从真实桌面点击/输入证据提出技能「桌面表单填写与提交」。
- 两次成功验证 → active。
- 自指问答显示 active 1；治理提示包含工具、步骤与验证要求。
- test_skill_lifecycle 3 PASS。