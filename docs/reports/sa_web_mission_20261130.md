# web_fetch Mission 验收（2026-11-30）

## 新增
```text
只读动作 web_fetch：
  目标含“读取网页/抓取/访问 https://…”时自动生成；
  返回 URL/标题/正文摘要；
  加入 READ_ONLY_OPS。
```

## 实测
```text
goal=读取网页 https://example.com
max_steps=1，read-only
12.7s
status=done，step=1
actions=[{"op":"web_fetch","url":"https://example.com"}]
last_output=网页已读取：https://example.com / 标题 Example Domain / 正文
```

## 测试
```text
executor 权限测试：6 passed
```