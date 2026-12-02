# AGI 生态闭环 · 第 71 轮：真实发布→回滚→再发布

## 发现的真实缺陷

```text
release/rollback 在 App 仍运行时替换 server.py
→ Windows PermissionError
→ 发布失败，回滚同样会失败
```

## 修复

```text
写文件/恢复快照前先 _stop_app()
发布失败时先 _restore(snapshot) 再 _start_app()
回滚：stop → restore → start
```

## 真实演练

```text
03:36:50 rollback_start  2.16.443 → 2.16.442
03:37:10 rollback_success  2.16.442  health=[]
03:37:28 release 2.16.443 ok
03:37:41 release_success  2.16.443
```

最终：

```text
APP 2.16.443
warnings=[]
pending=0
余额 ¥11.81
```

## 测试

```text
38 passed
```