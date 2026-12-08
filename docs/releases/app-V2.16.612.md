# Meta-DGTF App V2.16.612

## 内容

SA 分层能力方案「阶段三：动态任务分解」落地。按任务复杂度动态选 3/7/15 步，
取代「所有任务都跑满 11 层」的刚性流程。

### 新增能力（`dgtf_engine/sa/task_complexity.py`，纯函数）

- **三信号复杂度评估**：变更文件数、是否跨模块（dgtf_app/dgtf_engine/scripts/docs 等前缀）、
  是否需要执行验证。
  - 单文件无验证 → `simple`（3 步）
  - ≥2 文件 / 跨 2 模块 / 需验证 → `medium`（7 步）
  - ≥6 文件 / 跨 3 模块且需验证 → `complex`（15 步）
  - 支持 `explicit` 强制档位，用于人工指定。
- **三档步骤规划**：
  - simple：读取 → 修改 → 检查
  - medium：读取 → 识别变更面 → 计划 → 改动 → 跑映射门禁 → 修复 → 复验
  - complex：15 步 DAG，含 4 个并行点（改动 A/B 并行、单元测试/静态检查并行）
- **DAG 自检**：拓扑排序检环 + 悬空依赖检测；任何一档 `validation.ok=False` 即判红。

### 设计边界

- **不改** `dynamic_orchestrator.py` 的既有模式（answer/fast_tool/native/stop）及缓存/RL/预算降级。
- **不改** `arch/pipeline.py` 的固定 11 层架构流水线。
- 本模块只输出「该走几步、每步做什么」的建议，由调用方决定是否采纳。

### 判据

- `scripts/tests_task_complexity.py`：25 项断言，零 LLM / 零服务 / 零外部依赖。
  A5f 数量 46→47；README/快照数字同步 47/47。

## 门禁

- `fast_gate` **47 / 47**
