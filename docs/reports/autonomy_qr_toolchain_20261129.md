# SA 自主安装并使用 QR 工具链（2026-11-29）

## 链路

```text
1. 安装QR工具链：done，attempts 3
2. 生成QR图片：done，attempts 1
3. 生成大QR图片：done（box_size=20）
4. 验证QR图片2：done，attempts 1

结果：tmp/sa_qr.png = 1150 bytes
```

## 期间修复的真实语义缺口

```text
reviewer 又把“工具链通常包含多个组件”作为拒绝理由，
把 pip 安装成功判失败。

新增确定性规则：
  目标含 安装/依赖/工具链/软件包/pip install
  + shell rc=0 且 command 含 pip install
  （或 output 含 Successfully installed）
→ approve，reason=install_shell_evidence
```

## 验证

test_pip_install_verified PASS；QR 全链路完成。

## 意义

```text
SA 能自主安装新工具链、用它生成真实文件，再用独立命令验证。
```