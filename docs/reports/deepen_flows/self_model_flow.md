# 深度应用：自我模型闭环

问题：状态/记忆/消息/本机档案如何形成可回答的自我？

## 模块路径

- dgtf_super_agent/src/self_kernel.py：函数 _now、_app_version、_default_state、load_state、_atomic_write、save_state
- dgtf_super_agent/src/self_messages.py：函数 _load、append、listing、push_sa
- dgtf_super_agent/src/self_voice.py：函数 _time_phrase、learning_message、ask_message
- dgtf_super_agent/src/host_profile.py：函数 _now、_ps_json、_cmd_version、_platform_facts、_installed_apps、_startup

## 分析
- 这些模块按路径顺序交接；关键状态与审批点在各自深读笔记中。
- 本单元不重复读取全部源码，只验证跨模块交接与职责边界。

## 验证问题

- 哪个模块负责持久状态？
- 哪个模块负责审批/安全？
- 失败时在哪一层留下证据？