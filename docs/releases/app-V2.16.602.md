# Meta-DGTF App V2.16.602

## 内容

- 子进程解码加固：SA 仓状态/测试执行/自发布演练/jq/ffmpeg 探针统一 `encoding="utf-8", errors="replace"`，Windows GBK 环境下不再因非 UTF-8 输出抛 `UnicodeDecodeError`；
- 外部投递入口统一：顶部按钮 id 由 `sa-autonomy-outbox` 收敛为 `agent-outbox-open`，并接入 `openSheet('view-outbox')`，避免改名后按钮无响应；
- 版本同步：APP_VERSION、静态缓存串、README/NAMING/PROJECT_LAYOUT/快照文档一并同步到 2.16.602。

## 判据重锚（跟实现走，不是放宽）

`dgtf_super_agent/src` 已在 M6v/M6w 清空（v2_port → `dgtf_engine/sa/v2_port`，arch → `dgtf_engine/sa/arch`），两条门禁仍指旧路径，属**判据过时**而非回归：

- `scripts/test_dgtf_kernel_port.py`：PORT 指向 `dgtf_engine/sa/v2_port`；补 `import time as _time`（`_time.sleep` 在 WinError 5 重试分支里原本会 NameError）；
- `scripts/test_sa_architecture_contract.py`：arch 目录指向 `dgtf_engine/sa/arch`，`backend_dispatch` 指向 `dgtf_engine/sa/backend_dispatch.py`；
  - 依赖方向重定义：迁移后 arch 与引擎侧同级模块物理相邻，「零引擎依赖」不再结构可表达 ⇒ 改为 **禁 App 层 + 禁引擎单体 `dgtf_engine.dgtf_v2` + 引擎同级依赖白名单**，白名单外一律判红；
  - 自带「有牙」自检：`MIN_ARCH_FILES=40`（扫不到 46 个文件即判红）、白名单命中数必须 > 0；
  - 变异体 5/5 全部判红：M1 App 依赖 / M2 未登记同级 / M3 引擎单体 / M5 `import` 形式 / M4 范围不足。
  - 首轮变异体实测暴露一处自败豁免：`dgtf_engine.sa` 若按前缀放行等于豁免整个引擎侧（M2 未判红）⇒ 该条改为**仅精确命中**包级导入。

## 门禁

- `fast_gate.py` 43/43 PASS（系统 Python 3.13.15；托管 Python 无 openai，`engine.importable` 会假红）；
- `scripts/run_v2_tests.py` 79/79 PASS（1267 checks / 329.2s）；
- `scripts/final_acceptance.py` 结果见当日工作记忆。

## 发布方式

- `python scripts/app_release.py --version 2.16.602 --cache-tag 2.16.602-ui`，写盘后自动跑 app_version_check / readme_numbers_check，任一失败即阻断；
- 备份：`dgtf_memory/edit_backups/before_app_release_2_16_602_*`。
