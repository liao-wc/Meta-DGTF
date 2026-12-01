# Meta-DGTF App V2.16.253

## DSH 门短路修正

- helper 仅在回执 ok=true/status=verified/direct_tool_proof=true 时短路。
- 旧“配置即 verified”回执会重新跑验证器并被纠正。
