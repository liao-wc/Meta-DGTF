# App 2.16.198 小SA + 自我模型合并验证

## 变更

- 自主任务按钮/标题改名为“小SA”。
- 自我模型 #sa-self-sec 从 SA 配置页移入小SA tab。
- SA 配置页不再包含自我模型。

## 无头实机验证

- tab label=小SA，data-agent-tab=11
- self_in_config=false
- 点击小SA：active=view-agent，self_in_mission=true，self_parent=sa-mission-sec，self_visible=true
- 打开 SA 配置：self_in_config=false

## 截图

![小SA与自我模型](app198_xiaosa_self_20261130.png)
