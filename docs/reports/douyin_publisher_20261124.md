# 抖音发布流程封装（2026-11-24）

## 内容

`dgtf_super_agent/src/douyin_publisher.py` 把已实机验证的流程封装为模块：

- state：读取当前抖音发布页/短信状态
- goto：同一标签页导航
- open_upload：打开上传页
- fill_form：填标题/描述
- set_ai_declaration：选择内容由AI生成
- click_publish：点发布，检测短信验证
- prepare：打开上传→选文件→填表→选声明

## 实测

`state()` 已通过：

```json
{"ok": true, "sms": true, "post_page": true}
```

当前发布页停在 Day 02 的本人短信验证，未发布。

## API

- GET /api/self/douyin_publisher
- 聊天：“抖音发布流程”

## 边界

- 不代填验证码
- 不绕过平台本人验证
- 发布前必须通过 douyin_quality.gate
