# Meta-DGTF App V2.16.624

## 内容

引擎与 probe 默认后端对齐 SA（本地 8080 / qwen3.6-35b-a3b），修弹窗和 probe 固定断言。

### 引擎 V2.4.6

从 V2.4.5 复制（纯 CRLF），六处默认改为本地 8080：
- LLM.__init__ 的 base_url/default_model/reasoner_model 兜底
- DEFAULT_CONFIG 同名三处
- docstring 标题 + `__version__` = 2.4.6

`dgtf_config.yaml` 同步三字段 + 头部版本。环境变量覆盖优先级不变。
App `find_engine()` 实测自动选中 V2.4.6。

理由：本机三个 Key 环境变量全未设置，出厂默认 DeepSeek 实测
`402 Insufficient Balance`；SA 侧主推理是 8080 的 Qwen3.6-35B-A3B。

### probe 后端跟随实际 base_url

- 就绪判定：原写死 8772/8773，改为按 `DGTF_PROBE_BASE_URL` 解析端口判活
- E3 判据：原写死"配置指向 8773"，改为跟随实际 base_url
- 本地档关熔断：外部守护打 DeepSeek 402 时会连坐掐断主 LLM
  （实测 case1/both/all 全 NOT_RUN）

### agent_daemon 弹窗兜底

02:40 App 整体重启时 daemon 被以 python.exe 带窗拉起（父进程已退出）。
入口加 `_hide_own_console()`：`GetConsoleWindow()` + `ShowWindow(SW_HIDE)`，
无控制台（pythonw）时零操作，不改 stdout/stderr/日志。

### 配套文档

`v246_报告.md`、`docs/releases/V2.4.6.md`、README / CHANGELOG / PROJECT_MAP /
PROJECT_LAYOUT / 能力与证据矩阵 / 动态配置总览 / 项目状态快照 版本锚点全同步。

### 门禁

- `fast_gate` **55 / 55**
- `_probe_v1232_audit.py`：71 / 0
- `audit_snapshot_numbers.py`：23 / 0
