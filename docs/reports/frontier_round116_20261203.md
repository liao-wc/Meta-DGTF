# 前沿路线 · 第 116 轮：坐标↔目标绑定 5/5

## 新能力

_coord_map / _numeric_target_bind：
- 从“标签 + (x,y)”提取目标到坐标映射
- 最终答案的每个标签必须在子任务证据中出现
- 同一标签坐标冲突 → coord_mismatch
- 标签规范化：去 center/中心/坐标 后缀、取末词

已接入 multi_agent_run：
numeric_target_ok / numeric_target_errors。

## 单元用例

1. Submit/Cancel 坐标正确 → ok
2. 两目标坐标互换 → coord_mismatch:submit/cancel
3. 只报 Submit → ok
4. Delete 未在证据中 → unknown_label
5. 中文“提交”未在证据中 → unknown_label

5/5 = 100%（CI 56.6–100）

## 发布波折（诚实）

- 守卫 version_same、app_version_check 多次失败
- 陈旧 .app_release.lock、README/PROJECT_LAYOUT/docs 版本不同步
- 手动同步版本与文档后 app_release READY
- start_app.ps1 超时，改为直接 pythonw 启动
- 最终 APP 2.16.512，warnings=[]，pending=0，余额 ¥19.66

## 限制

- 标签解析依赖“标签 + (x,y)”格式，自由文本可能漏检
- 数值仍是文本一致性，不是视觉真值