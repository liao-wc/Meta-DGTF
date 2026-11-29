# 窗口还原修复（2026-11-29）

## 问题
```text
desktop_chain_acceptance 为让 Notepad 截屏不被遮挡，
临时最小化 Edge/DSH；原脚本只最小化，测试结束不还原，
导致 DSH 窗口被留在最小化状态。
```

## 修复
```text
1. 枚举时记录被最小化的 hwnd 列表；
2. c.close() 的 finally 中逐个 ShowWindowAsync(hwnd, SW_RESTORE)；
3. 即使测试中途失败也执行还原；
4. 验收输出增加 restored_windows 数量。
```

## 验证
```text
手动还原：DeepSeek Harness ok=true，minimized=false，visible=true
再跑 desktop_chain：ok=true，并自动还原 DSH/Edge
复查 DSH：minimized=false，visible=true
```

## 意义
```text
实验/验收不能改变用户桌面最终状态；
临时最小化必须在 finally 里恢复。
```