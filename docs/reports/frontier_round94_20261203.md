# 前沿路线 · 第 94 轮：探测-验证-点击策略 2/2

## 策略

1. browser_probe 按钮
2. 验证 displayed + text 含 submit
3. 验证通过才执行填写/点击
4. 探测失败则中止，不点击

## 结果

positive：
- probe 成功，text="Submit order"
- 填写并提交
- 响应 custname=SA_PROBE，custemail=probe@example.com
- ✅

negative：
- probe #no-such-button-xyz 失败
- 中止，不执行点击
- ✅

probe_click_policy：2/2 = 100%（CI 34.2–100）

## 环境

APP 2.16.496
warnings=[]
pending=0
余额 ¥22.91