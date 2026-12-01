# 第54轮：长问答/英文问答稳定性与真实 bug 修复

## 本轮修复链

- 359–361：心跳使用未定义 threading，直连被跳过；362 改用 _threading，恢复直连 + 心跳。
- 363：remote 失败后本地兜底由43s封顶10s，避免长时间无结果。
- 364：DSH 独立会话创建 3 次退避重试，避免瞬时 busy 判不可用。
- 365：DSH busy 按 circuit open 剩余秒数动态等待，最多5次。
- 366：直连总预算 deadline，超预算不再 quality/self-check 重试。
- 367：纯对话失败后追加“不超过200字”短答案 remote 重试。

## 评测增强

- 新增 long_qa、english_answer 用例；
- 聊天类用例加随机 nonce，避免跨轮缓存污染；
- 长问答允许 DSH 完成（只要答案合格）；等待120s。

## 真实结果

- 对话评测：30/30 PASS（long_qa 23.15s，english 17.17s）。
- 浏览器下载 MIME：octet-stream → 内容嗅探 text/plain，
  test_browser_download 真实失败修复。
- SA 全套：956 passed / 1 skipped / 0 failed（250s）。
- fast_gate：42/42 PASS。

## 状态

- App 2.16.367，health warnings=[]，余额 ¥11.21。
- guard：app_restart_hot（本轮多次发布重启，会衰减）
  + external_automation_action（backup_password 人工门，low）。