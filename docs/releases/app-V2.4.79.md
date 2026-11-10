# App 2.4.79（2026-11-10，PATCH · 主链运行落盘）

## 主题

主链统一运行结果落盘，进入统一状态历史。

## 改动

- /api/agent/fullchain/mainchain 写入 sessions/mainchain-*.unified.json
- App「主链运行」显示落盘文件
- 统一历史包含主链运行

## 验证

- mainchain run stored PASS
- history rows PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 停止落盘；缓存串回退 2.4.78。
