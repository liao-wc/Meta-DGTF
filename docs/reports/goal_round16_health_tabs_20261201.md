# 目标第16轮：health 提速 + 测试标签闭环

## App 启动/健康

- 根因：full health 后台刷新被 playbook_stats 大文件、local_autonomy mission 全量读、hybrid_chain 首次 import 阻塞。
- 修复：三处改为 5 分钟缓存 + 后台预热，health 请求立即返回。
- App 2.16.225，pythonw 无控制台常驻。
- 实测 full health：18–411ms，warnings=[]，缓存 age 会重置。

## 测试标签闭环

- 新增 dgtf_super_agent/src/test_tab_guard.py。
- 只记录本测试创建的 tab；close_all 只关闭 owned tab。
- 绝不按标题/list 关闭用户标签；写回执 dgtf_memory/test_tabs/<session>.json。
- 异常也校验 remaining，测试 3 passed。

## 命令窗口

- App 服务改为 pythonw，无可见控制台。
- 测试窗口/标签用完即关；用户标签不再操作。

## 状态

- App 2.16.225；health warnings=[]；coverage 12/12 effective。

目标保持 active。