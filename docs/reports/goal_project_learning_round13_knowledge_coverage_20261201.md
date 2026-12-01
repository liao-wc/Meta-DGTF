# 新目标第13轮：项目知识域覆盖

## 新增

- scripts/project_knowledge_coverage.py。
- 读取 agent_knowledge.jsonl（169条）。
- 16个项目域关键词匹配：engine/app/scripts/docs/artifacts/backends/dsh_mcp/ui_api/conversation/guard/xiaosa/learning/feedback/iteration/security/data。
- 输出 project_knowledge_coverage_latest.json。

## 结果

- covered=16/16，missing=[]。
- 计数：engine99，app103，scripts85，docs59，artifacts40，backends32，dsh_mcp108，ui_api100，conversation50，guard25，xiaosa53，learning67，feedback40，iteration30，security42，data78。

## 口径说明

- 关键词广度基线，不等于深度验证；后续需按证据/引用密度细化。