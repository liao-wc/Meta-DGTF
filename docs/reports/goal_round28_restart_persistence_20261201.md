# 目标第28轮：App 重启持久化验证

- 重启前：latest sa-37bc984726，pin d339，health warnings=[]。
- 重启后：latest/pin 保持，DSH 消息归档兜底可读，进程 pythonw 无控制台。
- health 首次 warming，随后恢复 warnings=[]。
- App 2.16.228。