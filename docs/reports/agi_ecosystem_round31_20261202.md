# AGI 生态闭环 · 第 31 轮：自发布体验

## 1) 发布历史时间线

- 面板 timeline 卡片；
- 读取 self_release_history；
- 显示时间/动作/版本/成功失败。

## 2) 行级 diff

- `快照差异` 增加 unified diff patches；
- 支持 server.py/README/CHANGELOG/version；
- 实测 4 个 patch。

## 3) 发布策略切换

- 面板 auto/approval/disabled 按钮；
- `/api/sa/autonomy/self_release_policy`；
- guard 读取策略执行。

## 4) 回滚演练沙箱

- `回滚演练`；
- 复制快照到 rollback_drills/；
- py_compile 校验；
- production_touched=false。

## 实机

```text
APP 2.16.409
warnings=[]
pending=0
PAGE relPolicy/relDrill/timeline True
DIFFPATCH 4
POL auto
DRILL ok / production_touched=False / compile_ok=True
```

## 测试

```text
22 passed
```