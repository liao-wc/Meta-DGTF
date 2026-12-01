# 第42轮：修改后自校验与自动回滚，评测 26/26

## 新增能力

- .py / .json 修改后立即校验：
  - Python：py_compile；
  - JSON：json.loads。
- 校验失败自动回滚：
  - 修改/按行改/追加：恢复备份；
  - 新建：删除坏文件；
  - 多文件批量：全部恢复；
  - 生成并保存：恢复备份或删除。
- 错误返回 syntax_invalid_rolled_back，不留下坏文件。

## 真实评测（26/26 PASS）

  auto_rollback 1.06s：
  把 x = 1 改成 x = ( → 校验失败 → 文件恢复为 x = 1
  其余 25 项全部 PASS。

## 回归

- 对话/编排测试：47 passed。
- SA 全套：947 passed / 1 skipped / 0 failed。
- fast_gate：42/42 PASS。
- App 2.16.355，health warnings=[]，余额 ¥14.98。