# 待发布变更

最后发布：App 2.10.40（2026-11-11）

## 待发布

- EML playbook 只读桥接
- EML 状态 API/App 面板
- Agent eml_status 工具
- Super Agent EML 影子记录器
- SA EML API 与面板
- SA EML 路由 shadow 推荐
- SA EML 晋升候选门槛
- SA EML 按目标推荐 API
- DGTF EML 经验复用至 SA EML
- SA EML 推荐一致性统计
- SA EML 模式文件
- SA EML 灰度 active（仅特定路由）
- SA EML 一键回滚 shadow
- SA EML 模式 API/按钮
- SA EML 失败自动回滚 shadow
- SA EML 合成/真实样本隔离
- SA EML 连续失败阈值回滚
- SA EML 灰度路由/分类白名单
- 经验技能库（成功 mission 技能蒸馏/检索）
- 技能库 API/面板
- 自进化技术参考文档
- Mission 执行后 critique
- Critique API
- Critique 汇总/lessons
- Critique App 面板
- 技能库记忆整理/去重
- 技能复用次数计数
- Critique 驱动任务提示
- 算术类任务上下文保护
- hints 元数据通道（不污染任务文本）

下一小批量节点：2.10.50。

## 发布策略

- 小改动：累计 10 个版本后批量发布
- 中等改动：累计 5 个版本后批量发布
- 大改动：单独批量发布
- 日常只提交代码，不每版发布
- 不自动 git push

- Mission 文件原子写唯一临时名
- 多行任务不再错误拆阶段
- 失败驱动自我改进任务 API
- 分析任务强制答案通道
- 失败驱动自我改进任务验证
- 自我改进提案库
- 提案 API
- 提案记录接入
- 提案解析/关闭 API
- 提案 App 面板