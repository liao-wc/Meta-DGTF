# 执行前技术调研 / GitHub Tech Radar

## 实现

- `技术调研 <topic>` 独立任务；
- GitHub Search API：stars/license/最近更新/描述；
- 1 小时文件缓存，代理绕过；
- 许可证风险：MIT/Apache/BSD/ISC/MPL 标记 ok，其余 review；
- 交付前自动 tech scan，生成 docs/TECH_RADAR.json/md；
- 雷达摘要注入 LLM 生成上下文；
- 不自动安装未知依赖，采用仍需人类基线。

## 真实证据

```text
技术调研：react vite typescript
  storybookjs/storybook ★91848 MIT
  fastapi/full-stack-fastapi-template ★46396 MIT
  CapSoftware/Cap ★25864 NOASSERTION

自主交付 deliver-ts-demo（提前 tech scan）
  tech_scan ok=True queries=2 items=8
  TECH_RADAR.json/md 存在
  交付 PASS 43.4s
  最终门 1b19834c80eb882c
```

## 测试

```text
test_tech_research_task PASS
test_tech_radar_scan PASS
```

## 限制

- GitHub 未认证限流 10 次/分钟；失败不阻塞交付；
- 只做检索与记录，不自动引入依赖；
- 雷达只作为 LLM 上下文参考，最终选型仍需人类基线。