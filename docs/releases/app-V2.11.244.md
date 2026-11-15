# App V2.11.244 发布说明

日期：2026-11-15
主题：修复 keep-alive 连接上 POST 请求体缓存串用

## 根因

- BaseHTTPRequestHandler 实例在同一 keep-alive 连接上复用；
- 部分 POST 路由读取 body 后未重置 _post_body_read/_post_body；
- 后续 POST 可能读到上一请求缓存（空/旧 body）；
- CADF 投票因此偶发 bad_case_id，首次 POST 失败、后续成功。

## 修复

- do_POST 入口统一重置请求体缓存：
  self._post_body_read = False
  self._post_body = b""

## 验证

- CADF UI 测试连续 5 次 PASS；
- 数值 0 投票正常；
- 测试票自动回滚，votes=0。

版本号 2.11.243 → 2.11.244。
