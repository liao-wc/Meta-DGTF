# AGI 生态闭环 · 第 66 轮：回滚恢复沙箱演练

## B4 回滚可验证性

新增验收：

```text
rollback_restore_sandbox
从最近发布快照恢复到临时目录
逐文件字节比对
不停止/不重启 App
```

结果：

```text
engineering_acceptance 11/11 = 100%
TARGET_PATHS 全部恢复且内容一致
```

## 当前状态

```text
APP 2.16.440
warnings=[]
pending=0
余额 ¥2.35
```

## 测试

```text
38 passed
```

## 说明

本轮未执行真实回滚（不改运行版本）；只验证快照恢复链路与文件一致性。