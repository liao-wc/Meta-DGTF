# 前沿路线 · 第 172 轮：Django 调用点迁移 1/1（12 文件）

## 任务

Django 5.0.14：
- 6 个 provider 文件：legacy_<mod> → new_<mod>
- 6 个 consumer 文件：use_<mod> 改为调用 new_<mod>
- 新建 newcore.norm，删除 legacycore
- 全仓不再出现 legacy_norm
- 目标测试覆盖 consumer 输出 + provider import + 全仓扫描

## 结果

- after=True
- 16 steps，139.6s
- 无回滚
- 1 passed
- 1/1 = 100%（CI 20.7–100）

## 意义

比前几次多了独立 consumer 调用点，
不是只改 provider 定义/包装。

## 限制

- 仍为同构替换 + 单一测试
- consumer 只是简单转发
- 未测真实业务调用链/行为回归