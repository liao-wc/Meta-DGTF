# App 生产级进展：单实例与单密钥

日期：2026-11-13
版本：App 2.11.106

## 改动

1. App 启动新增跨进程单实例锁：
   - 锁文件：dgtf_memory/.app_leader_<port>.lock
   - 先获取 leader 锁，再执行端口探测；
   - 重复启动进程直接退出码 2，不再抢占共享状态。
2. 大模型 API 密钥默认值统一：
   - dgtf_config.yaml 的 web_search.api_key_env 改为 Super_Agent_API_KEY；
   - 前端缺密钥提示改为 Super_Agent_API_KEY；
   - 代码仍兼容 DGTF_API_KEY / DEEPSEEK_API_KEY 旧名读取。
3. 版本与文档：
   - App 2.11.105 → 2.11.106；
   - 新增 docs/releases/app-V2.11.106.md；
   - README App 版本同步。

## 验证

双进程同端口 8899：
- 第一个进程运行；
- 第二个进程输出“单实例锁已被占用”；
- 第二个进程退出码 2。

app_version_check：PASS
file_integrity_check：PASS
super_agent_llm_key_check：PASS，未泄露密钥

## 仍未完成

- 发布门禁仍有 13 项失败：标签、V2.4.1 发布报告/收束报告、CHANGELOG、证据新鲜度、真跑质量与联网遥测。
- 配置目录下历史 configs 仍有 DGTF_API_KEY 引用，属于兼容旧配置，未批量改。
- 多实例问题已在 App 启动层加锁，但外部守护脚本仍需避免并行拉起。
