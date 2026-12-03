# 前沿路线 · 第 177 轮：跨域 iframe 1/1

## 任务

父页面在 8920，iframe 指向 8921（不同源）：
1. switch_frame #cf
2. type #cname=CROSS
3. click #csubmit
4. probe #cout → HELLO:CROSS
5. default_content
6. probe #ptitle → CROSS PARENT

## 结果

- 1/1 = 100%（CI 20.7–100）
- 13.1s
- 无代码改动（现有 switch_frame 即可）
- 无 LLM 成本

## 意义

此前只测同源 frame；本轮证明不同端口（跨源）iframe
也能进入、输入、提交、返回。

## 限制

- 仍是本地 http.server 不同端口，非真实跨站
- 未测跨域 frame 内 JS 限制/弹窗
- 未测 selenium OOPIF 边界情况