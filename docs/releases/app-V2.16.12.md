# App V2.16.12（2026-11-23）

## 浏览器自动化
- Edge + Selenium 持久会话。
- browser_open / browser_goto / browser_snapshot / browser_click / browser_fill / browser_press / browser_screenshot / browser_eval / browser_close。
- 支持按文本点击链接/按钮；快照返回标题、URL、正文、链接、输入框、按钮。
- API：/api/browser/status、/api/browser/snapshot。

## 用法
```text
用浏览器打开 https://example.com
读取网页
网页点击 Learn more
关闭浏览器
```

## 实测
- 打开 example.com 3.4s。
- 快照 0.1s。
- 点击 Learn more 4.8s，跳转 iana.org。
- 关闭浏览器。

## 审计/权限
- 点击/填表/按键需要完全权限并写审计。
- 删除/购买/支付/发送/提交等目标词仍要求批准。