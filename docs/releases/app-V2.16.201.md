# Meta-DGTF App V2.16.201

## 外部 DSH 会话纳入 SA

- 新增 /api/sa/external/sessions；发现外部 DSH 会话即采纳为 SA 托管。
- /api/dsh/chats 返回 owner=SA、managed_by=sa，并写入 SA 外部会话注册表。
- App 创建的 DSH 会话在创建时登记归属 SA。
- Agent 会话列表显示“SA托管”。

## 小SA 合并自我模型

- 自我模型区块标题改为“小SA · 自我状态”，作为小SA单一身份的一部分。
