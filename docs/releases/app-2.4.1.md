# Meta-DGTF App 2.4.1

发布：2026-11-07

## 版本

- App：2.4.1
- 引擎：V2.4.1

## 主要能力

- 公共 RFC3161 时间戳（FreeTSA），含证书链校验
- 断网/公共 TSA 不可用时自动切 LAN TLS TSA
- 人类签署：按签署人 Ed25519 密钥 + 密码
- 数据备份/恢复、密钥导出/导入/轮换
- LAN TSA 自签 TLS + 共享 token
- 用户管理 / WebAuthn 硬件密钥注册与验证
- 浏览器 E2E、每日计划任务、指标接口
- 本地/远端新版本检查；GitHub 签名清单与安装包

## 安装包

dgtf_update_2.4.1.zip

- 不含本地账本、签署记录、私钥、token、截图
- 包含 install.ps1 / start.ps1 / requirements.txt

## 门禁

- acceptance 134/134
- fidelity_gate 347/347
