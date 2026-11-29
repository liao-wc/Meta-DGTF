# SA 下载并使用原生工具 jq（2026-11-29）

## 链路

```text
1. 下载jq工具2：
   curl.exe --ssl-no-revoke -L -o tools/jq.exe
   https://github.com/jqlang/jq/.../jq-windows-amd64.exe
   → done，文件 985088 bytes
2. 验证jq版本2：tools\jq.exe --version
   → done，jq-1.7.1
3. 使用jq处理JSON3：
   tools\jq.exe -c ".b" tmp/jq_input.json
   → done，输出 [2,3]
```

## 期间遇到并绕过

```text
curl 默认 schannel 吊销检查失败：
  CRYPT_E_NO_REVOCATION_CHECK
→ 改用 --ssl-no-revoke 后下载成功。
```

## 意义
```text
SA 能从互联网下载原生 Windows 工具，
用独立命令验证版本，并用它处理真实 JSON 数据。
```