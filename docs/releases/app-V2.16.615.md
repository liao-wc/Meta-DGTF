# Meta-DGTF App V2.16.615

## 内容

运行时开关集中化。三个开关此前内联在 `loop.py` 与 `autonomous.py` 共三处，
同一语义写三份，既会漂移也无法单测，本次收归一处。

### 新增（`dgtf_engine/sa/runtime_flags.py`）

- `auto_gate_enabled()` —— `DGTF_SA_AUTO_GATE`
- `compress_turns_enabled()` —— `DGTF_SA_COMPRESS_TURNS`
- `keep_recent_turns(default=4)` —— `DGTF_SA_KEEP_TURNS`，下限钳到 2，
  避免把当前轮一起压掉；非法值回落默认
- `as_dict()` —— 开关快照，供审计/诊断

调用方改为调用本模块；`autonomous.py` 只保留两个薄封装（失败兜底返回默认关），
不再各写一份解析。

### 为什么值得单独一版

同一语义写三份 = **漂移风险**：改了 `loop.py` 的判定口径而忘了 `autonomous.py`，
会表现为「一处生效、一处不生效」，且两者都不会报错。

同时，收归一处后「开关是否真的生效」终于可测——此前只能靠读代码确认。

### 判据

`scripts/tests_sa_wiring.py` 从 22 项扩到 **37 项**，新增：

- 五组真值（`1/true/ON/yes/y`）都识别为开
- 六组假值（`0/false/off/no/空/random`）都不误判为开
- `DGTF_SA_KEEP_TURNS` 下限钳制与非法值回落
- `autonomous` 的薄封装与 `runtime_flags` **同源**（开/关两向对齐）

### 门禁

- `fast_gate` **49 / 49**
