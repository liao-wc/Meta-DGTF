# 浏览器/互联网臂验收 + 用完即关（Round 83，2026-11-29）

## 实测
```text
go to：ok=true，opened_by=tabs_new，tab_id=1
title：Example Domain
url：https://example.com/
page：ok=true，dom_cua_get_visible_dom
closed_own_tab：true
```

## 清理规则
```text
1. 只关闭本次通过 tabs_new 自己开的 tab；
2. 不关闭用户已有标签；
3. 在同一 MCP 会话内完成 goto→page→close；
4. 任何异常都尽量在 finally 关闭自己开的资源。
```

## 其它已清理项
```text
desktop_chain：结束杀自己的 Notepad；
desktop_uia：结束 taskkill notepad；
Office：COM 关闭；
录屏：stop 后结束 ffmpeg。
```

## 套件
```text
mcp_acceptance_suite 新增 browser_internet：
  每次 quick 验证浏览器/互联网，并自行清理 tab；
  失败会直接反映在 quick。
```