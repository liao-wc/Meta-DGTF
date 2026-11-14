# App V2.11.199 发布说明

日期：2026-11-14
主题：侧边栏与首屏交互调整

## 改动

1. 侧边栏“统一 Super Agent”改名为：

   Super Agent

2. 点击侧边栏 Super Agent：

   - 不再直接打开 Super Agent 配置页；
   - 改为打开 Super Agent 面板（view-agent）。

3. 取消首屏空闲自动切会话：

   - stage-empty 状态下空闲不再自动切换运行中的会话；
   - 首屏保持空白，等待用户主动进入。

4. 侧边栏头部/底部压缩：

   - header 高度 42px；
   - footer 高度 42px。

5. 命令无窗口：

   - Selenium 使用 --headless=new；
   - App 子进程统一 CREATE_NO_WINDOW。

## 验证

无头浏览器两轮验收：

page.loaded                   PASS
draft.restored                PASS
click.super_agent_no_switch   PASS
sidebar.super_agent_sheet     PASS（view-agent）
sidebar.super_agent_label     PASS（Super Agent）
sidebar.compact_head_footer   PASS（head 42px / foot 42px）
turn1.output                  PASS
turn2.preserved               PASS（turns=2, replies=2）
turn2.no_waiting              PASS
screenshot.saved              PASS（83897B）

版本号 2.11.198 → 2.11.199，缓存标记 2.11.199-sidebar-compact。
