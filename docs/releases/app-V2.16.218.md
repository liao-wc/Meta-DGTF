# Meta-DGTF App V2.16.218

## 全链路覆盖接口

- 新增 /api/sa/links/coverage。
- 覆盖用户对话、DSH 本对话、守护、小SA、全部执行后端。
- 后端逐项 available/reason；summary 统计 active/unavailable、owner。
- 修正 BackendRegistry 遍历：使用 all()。
