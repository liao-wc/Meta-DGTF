# App V2.16.649

## 修复：本地 chat 后端 fail-fast（不再 240s 拖死整条链）

### 背景

实际排查中，DSH 宿主退出后自由文本 `unified/run` 仍长时间挂住；追到
`LocalHybridBackend.run()` 对纯 chat 沿用 **240s** 长任务超时：
本地模型卡住时 dispatch 无法及时换后端，整条链被拖死。评测门此前靠确定性算术
绕开这个抖动，但真实用户请求仍会中招。

### 修复

- `dgtf_engine/sa/backend_impls.py::LocalHybridBackend.run`：
  - 纯 chat 超时默认 **60s**（`DGTF_SA_LOCAL_CHAT_TIMEOUT` 可覆盖，clamp 10–240s）；
  - 失败 note 带实际 timeout，便于排查；超时后由 dispatch 按正常链换后端，不再静默等满 240s。
- `scripts/test_backend_failfast.py` 6/6（默认 60、env 覆盖、非法值回退、下限 clamp、超时快速失败）。
- `eval_harness.py` 增 `local_chat_timeout` 场景（8→9 项），把 fail-fast 契约接进质量门。

### 验证

- eval **9/9**；SA runtime **30/30**；fast_gate **61/61**；selftest **627/627**。

### 影响面 / 回滚

- 只改本地 chat 后端超时与评测场景；长任务（非 chat）超时策略不变；
  回滚需还原超时值与评测场景，回退版本。
