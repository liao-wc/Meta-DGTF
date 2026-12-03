# 前沿路线 · 第 175 轮：iframe 操作 1/1

## 新能力

browser_sequence 新增动作：
- switch_frame（selector 或 index）
- default_content

## 用例

父页面 frame_parent.html 内嵌 tabform.html：
1. switch_frame #f
2. type #name = SA_FRAME
3. click #submit
4. probe #out → HELLO:SA_FRAME
5. default_content
6. probe #ptitle → FRAME PARENT

## 结果

- 1/1 = 100%（CI 20.7–100）
- 13.1s
- 无 LLM 成本

## 发布

APP 2.16.543
warnings=[]
pending=0
余额 ¥5.32

## 限制

- 仅一层 iframe；嵌套 frame 未测
- 未测跨域 frame（Selenium 限制）
- 未测 frame 内滚动/弹窗