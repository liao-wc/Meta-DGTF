# 前沿路线 · 第 54 轮：真实 SWE-bench 实例修复成功

## 来源

- SWE-bench Lite（princeton-nlp）
- 实例：psf__requests-3362
- base commit：36453b95b130…
- 问题：Response.iter_content(decode_unicode=True) 在 r.encoding=None 时返回 bytes，应为 str

## 复现

- 下载该 commit 的 requests 2.10.0 仓库
- Python 3.13 兼容层：legacy-cgi + collections.abc 别名
- 由 FAIL_TO_PASS 派生 standalone 测试
- 初始测试：FAIL
- 修复后：PASS

## Agent 修复

- 修改 requests/utils.py 的 stream_decode_response_unicode
- r.encoding 为 None 时回退 r.apparent_encoding
- decoder 使用解析后的 encoding

## 结果

- before=False → after=True
- 9 steps，36.4s
- 无回滚
- 目标测试 1 passed
- swebench_real_lite：1/1 = 100%（CI 20.7–100）

## 诚实边界

- 单实例，不是 SWE-bench 全量/官方 harness
- 使用 Python3.13 兼容 shim
- 使用 FAIL_TO_PASS 派生测试，不是完整 repo 测试套件

## 环境

APP 2.16.486
warnings=[]
pending=0
余额 ¥6.16