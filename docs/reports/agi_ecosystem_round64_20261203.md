# AGI 生态闭环 · 第 64 轮：发布干跑 + 快照完整性

## B4 发布/回滚可验证性

新增验收：

```text
release_dry_run：app_release.py --dry-run，确认不写文件
release_snapshot：MANIFEST 文件全部存在
release_history：发布历史可读
```

实测：

```text
DRY-RUN 未写入任何文件
manifest_files 10
engineering_acceptance 10/10 = 100%
```

## 当前状态

```text
APP 2.16.440
warnings=[]
pending=0
余额 ¥2.49
```

## 测试

```text
38 passed
```

## 说明

未做真实回滚：回滚会改动运行版本，预算低时只做干跑与快照校验。