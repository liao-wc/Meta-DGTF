# 前沿路线 · 第 169 轮：补齐两条工件，可重放 19/20

## 成功

重建 requests-3362 / requests-2317 离线用例：
- 独立 probe 脚本 + pytest 包装（避免模板转义失败）
- 3362：collections shim + Response.raw BytesIO
  decode_unicode 返回 str，内容 café
- 2317：Request(b"GET").prepare().method 为 str 'GET'
- 两条均 1 passed

## 结果

- SWE 重放：19/19 = 100%（CI 83.2–100）
- 工件清单：可重放 19/20
- 唯一缺口：requests-1963

## 意义

上轮“失败恢复”本轮补回 2 条；
每条用例的测试+probe 已复制到 docs/reports/swe_cases 受版本管理。

## 环境

APP 2.16.542
warnings=[]
pending=0
余额 ¥7.85