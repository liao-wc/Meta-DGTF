# 健康巡检并入统一回归（2026-11-29）

## quick 5/5

```text
pytest-mcp-autonomy：ok，5.2s
backend-resilience：ok，2.3s
mcp-acceptance-suite：ok，12.7s
storage-consistency：ok，1.2s
health-patrol：ok，3.3s
```

## 覆盖

```text
每次 quick 回归都会验证：
1. 核心单测
2. 后端韧性
3. MCP 实机验收
4. 持久化一致性
5. App health / warnings / 存储条
```