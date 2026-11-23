# 深度应用：自主学习闭环

问题：事实缺口如何变成学习目标、验证和技能？

## 模块路径

- dgtf_super_agent/src/learning_agenda.py：函数 _now、_today、_load、_save、get_scope、set_scope
- dgtf_super_agent/src/code_learning.py：函数 _now、_symbols、_imports、_rel、scan、save
- dgtf_super_agent/src/deep_code.py：函数 _now、_load、_save、_call_names、analyze、_compile
- dgtf_super_agent/src/skill_lifecycle.py：函数 _now、_load、_save、_sig、_tokens、propose

## 分析
- 这些模块按路径顺序交接；关键状态与审批点在各自深读笔记中。
- 本单元不重复读取全部源码，只验证跨模块交接与职责边界。

## 验证问题

- 哪个模块负责持久状态？
- 哪个模块负责审批/安全？
- 失败时在哪一层留下证据？