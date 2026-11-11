# App V2.11.15（2026-11-11，MINOR · DSH 真实用量与目标自动同步）

## 改动

- 新增 DSH 设置 ↔ GUI 同步桥：模型/推理档位写入 DSH GUI profile。
- 新增 DSH 真实用量接口，读取 DSH 会话投影 tokenUsage。
- 目标绑定从 DSH goal 投影自动同步，无需手工绑定。
- 架构页显示真实输入/输出/缓存读 token 与绑定自动同步状态。

## 验证

- /api/dsh/current/usage 真实用量：PASS
- /api/dsh/current/goal：PASS
- 目标绑定 source=dsh_projection_auto_sync：PASS
- 架构页真实用量/绑定：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
