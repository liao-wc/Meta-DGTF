# 前沿路线 · 第 176 轮：两层嵌套 iframe 1/1

## 新能力

switch_frame 支持 frame 链：
{"action":"switch_frame","chain":["#outer","#inner"]}

## 用例

outer → middle → tabform 两层嵌套：
1. switch_frame chain #outer,#inner
2. type #name=SA_NEST，click #submit
3. probe #out → HELLO:SA_NEST
4. default_content
5. probe #otitle → OUTER

## 结果

- 1/1 = 100%（CI 20.7–100）
- 13.0s
- 无 LLM 成本

## 发布

APP 2.16.544
warnings=[]
pending=0
余额 ¥5.06

## 限制

- 仅同源嵌套；跨域 frame 未测
- chain 需显式写全路径
- 未测 frame 内滚动/弹窗