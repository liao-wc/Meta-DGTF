# AGI 生态闭环 · 第 22 轮：依赖自动安装 + 深度抓取 + soak

## 1) SA 自动安装依赖

- `依赖自动安装 projects/<x>：<pkg>`；
- npm 元数据/许可证检查；
- MIT/Apache/BSD/ISC/MPL 自动写 package.json + pnpm install；
- 高风险许可证只生成 review 门；
- 审计：dgtf_memory/dependency_gates/<gate>.json；
- 修复 pnpm 调用：node + pnpm.mjs（Windows）。

真实证据：

```text
依赖自动安装 projects/dep-real：is-number
  OK dependency_auto_installed
  license MIT
  package.json: is-number ^7.0.0
  node_modules/is-number 存在
```

## 2) 交付 manifest 研究证据

manifest.json 新增：
- tech_brief
- web_research
- decisions
- tech_radar
- dependency_proposals

## 3) 研究生成依赖提案

- `_delivery_dependency_suggestions`；
- npm search → DEPENDENCY_PROPOSALS.json/md；
- 每项标注 license / risk / auto_install_eligible；
- 不自动安装高风险。

## 4) 浏览器深度抓取 + 夜间 soak

- `browser_deep_fetch`：Selenium 滚动/渲染/收集链接；
- 新任务：`浏览器抓取 <url>`；
- 实机：4556 字符 / 40 链接；
- `scripts/ecosystem_soak.py --cycles N --interval S`；
- soak 实机：94/100 balanced，critical_ok=True，pending=0。

## 测试

```text
12 passed
```