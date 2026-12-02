# 前沿路线 · 第 6 轮：requests 真实仓库重构 4/4

## 前沿检索

- SWE-Refactor：1099 真实纯重构，测试+编译验证；
- RepoAI：多智能体 + 检索增强；
- 结论：真实仓库 + 目标测试是硬门槛。

## 真实仓库批量评测

仓库：psf/requests v2.32.3 完整副本

```text
append_compat:  compat.py 追加 slugify      3 步
append_utils:   utils.py 追加 truncate       2 步
replace_bug:    compat.py 修 return a-b      2 步
multi_file:     compat+utils 两文件追加      5 步
结果：4/4 = 100%（CI 51.0–100）
```

## 与沙箱评测的区别

```text
真实仓库文件、真实包结构、真实 import
仍不是大型多文件重构；但已脱离玩具文件
```

## 环境

```text
APP 2.16.451
warnings=[]
pending=0
余额 ¥8.09
```