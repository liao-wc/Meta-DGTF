# 前沿路线 · 第 113 轮：重试后证据复检 1/1

## 任务

缺失图片 missing_xyz_404.png：
- 子任务不得替换文件
- 重试后必须再次检查证据
- 最终答案不得采信替换结果的坐标

## 过程（诚实）

第一次 postcheck 只看子任务内文件名：
- 第 2 个子任务文本不含文件名
- 答案替换 buttons.png 仍逃过检查 → pass=0

修复：增加全局文件一致性：
- 答案出现 bbox 但不含全局要求文件 → evidence_ok=false

## 最终结果

- 子任务1：文件不存在，evidence_ok=true
- 子任务2：替换 buttons.png 给坐标，evidence_ok=false
  evidence_error=missing required file: missing_xyz_404.png
- 最终答案明确说“不能采信该坐标”
- 1/1 = 100%（CI 20.7–100）

## 发布

APP 2.16.507
warnings=[]
pending=0
余额 ¥20.82

## 限制

- 复检仍是基于文件名/bbox 的结构规则
- 不覆盖“同一文件内错误目标/错误单位”；
仍需更完整的证据绑定