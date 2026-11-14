# App V2.11.231 发布说明

日期：2026-11-15
主题：App 人工确认面板

## 新增

1. 新增 GET/POST /api/super_agent/human_confirmations：
   - 6 项人工确认状态持久化到 dgtf_memory/human_confirmations.json；
   - 不存密钥，只存 done/note/updated_at。
2. Super Agent 面板新增“待人工确认”区域：
   - 旧API Key轮换、git历史清理、CADF≥10票、
     GitHub/飞书凭据、_audit_tmp清理、计费口径；
   - 勾选与备注后保存，供后续巡检读取。

## 验证

- API smoke：GET 6项；POST changed=1；重置成功；
- 浏览器回归：PASS；
- 不在前端展示任何密钥值。

版本号 2.11.230 → 2.11.231。
