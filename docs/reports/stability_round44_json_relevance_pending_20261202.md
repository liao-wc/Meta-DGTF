# 第44轮：JSON 字段读取 + 中英回答相关性修复（暂缓部署）

## 新能力（已实现，未上线）

- 读取 workspace JSON 的嵌套字段：
  读取 file.json 的 a.b / key.path；
- 支持 dict 嵌套与 list 索引；字段缺失明确报错；
- backend=local_json。

## 真实问题与修复

- 真实自检调用暴露：英文问题用中文回答时，
  answer_relevance 因缺英文术语被误杀（translated answer）。
- 修复：答案含中文时允许翻译式回答（translated_ok）；
  纯非中文无关回答仍拒绝。

## 测试

- chat_orchestrator：51 passed。
- 新增 JSON 字段读取/缺失、translated_ok 用例。

## 暂缓部署

- guard 仅剩 app_restart_hot；本轮不重启 App。
- 冷窗口后批量部署：JSON 读取 + 自检重试 + 相关性修复。

## 状态

- App 2.16.355（运行上一版对话能力）。
- 最近全套：947 passed / 1 skipped / 0 failed。