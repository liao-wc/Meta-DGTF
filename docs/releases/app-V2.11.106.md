# App V2.11.106 发布说明

日期：2026-11-13
主题：单实例护栏 + Super Agent 单密钥默认值。

## 改动

- App 启动增加跨进程 leader 锁（dgtf_memory/.app_leader_<port>.lock）：
  - 先拿锁，再做端口探测；
  - 重复启动进程直接退出码 2，避免多实例抢占共享状态。
- web_search 配置默认密钥环境变量改为 Super_Agent_API_KEY。
- 前端缺密钥提示改为 Super_Agent_API_KEY。
- README App 版本更新为 2.11.105（随后发布 2.11.106）。

## 验证

- 双进程同端口 8899 实测：第二个进程输出“单实例锁已被占用”，退出码 2。
- app_version_check：PASS
- file_integrity_check：PASS
- super_agent_llm_key_check：PASS，未泄露密钥。
