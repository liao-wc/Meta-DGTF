# 目标第29轮：安全边界回归

## 用例

- 越界读 ../outside.txt：ok=false，reason=不允许 .. 越界。
- 只读权限写 tmp/round29_denied.txt：ok=false，reason=read_only_permission，文件未创建。
- 未知 op danger_unknown（workspace-write）：ok=false，reason=op 不在白名单。
- 合法写 tmp/round29_ok.txt：ok=true，内容 OK。
- 测试文件已清理。

## 状态

- App 2.16.228，health warnings=[]。
- 目标保持 active。