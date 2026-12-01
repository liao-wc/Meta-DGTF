# 低余额保护（续作目标第1步）

## 背景

- 余额 ¥1.57，接近停止阈值 ¥1。
- 目标：余额<¥2 时禁止按 token 计费的付费后端。

## 实现

- App unified run 读取余额，<¥2 设置 low_balance 并回落 local_first。
- backend plan 在 low_balance 下过滤 COST_PAID 后端。
- 保留免费/本地/外部本地工具后端。
- 单测 test_low_balance_guard.py：2 passed。

## 验证

- App 2.16.280。
- 本地快车道 1+1：184ms，final=2，backend=fast_local。
- 付费后端保护逻辑：paid 不出现在 chain，reason 含“低余额保护”。

## 当前

- 余额约 ¥1.57。
- 后续仅本地/零成本迭代。