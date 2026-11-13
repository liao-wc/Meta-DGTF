# App V2.11.144 发布说明

日期：2026-11-14
主题：共享访问口令自愈

## 问题

并发重启窗口内：

- .access_token 文件可能被新进程覆盖；
- 运行中的 App server 仍持有旧 token；
- 浏览器/脚本用文件 token 请求全部 401。

## 修复

- _granted / _cookies 改为以共享 .access_token 文件为有效口令；
- 文件变化后无需重启 App 即可恢复鉴权；
- 本机 GUI cookie 同步使用当前文件 token。

## 验证

- py_compile PASS；
- 重启后 health 200；
- app_version_check PASS。

版本号 2.11.143 → 2.11.144，缓存标记 2.11.144-token-selfheal。
