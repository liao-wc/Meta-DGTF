# 前沿路线 · 第 18 轮：产物验收器

## 前沿检索

- 外部 verifier 必须检查真实产物/测试输出；
- 完成声明不可信（VF 案例：零工具调用却声称完成）；
- 结论：目标步骤验收要落到文件与 pytest。

## 新能力

- file_exists:<path>
- file_contains:<path>::<text>
- test_pass:<test_path>

## 验证

- 单测：file exists/contains/test_pass
- 测试：41 passed
- 目标演练：agent 修复 bugfix_v2/calc.py
  - verify=test_pass
  - attempts=1
  - status=done
  - 直接 pytest = True

## 环境

APP 2.16.463
warnings=[]
pending=0
余额 ¥6.17