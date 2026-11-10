# DGTF Super-Agent V2

独立 Super-Agent V2 主链项目。当前不再单独开发，作为主项目内的高内聚子项目维护。

## 目录分类

- meta_dgtf_agent/   Python 包（主链、工具、运行器、CLI）
- tests/             115 个单元测试与 fixtures
- docs/              主链设计、验收、归档说明
- scripts/           独立审计脚本
- runs/              运行产物（gitignore）

## 主链入口

    python -m meta_dgtf_agent.v2_chain_cli --task "检查工作区" --mode workspace

## 测试

    python -m unittest discover -s dgtf_super-agent/tests -t dgtf_super-agent

## 边界

- v2main 不导入 dgtf_engine / dgtf_v2
- 主项目 dgtf_engine 保留为 DGTF 自身生产引擎
- App 通过 sys.path 注入 dgtf_super-agent 后导入 meta_dgtf_agent
