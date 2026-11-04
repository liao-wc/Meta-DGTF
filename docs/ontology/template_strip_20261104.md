# 模板标记剥离（2026-11-04）

- 新增 `strip_template_leaks`：删除最终 md 中 `===WEB-NEED===` 协议标记行/内联；
- 引擎在 dedupe 后、写回 md 前调用；
- 预览：C.md 清理后 `===WEB-NEED===` 消失（22787→22757 chars）；
- 但 `显化说明`、`模板`、`clean=True`、`所有行动` 仍在；
- `hygiene.clean` 仍为 false；
- 证据：docs/template_strip_preview_latest.json；docs/blind_policy_v1/C.cleaned.md。

## 结论
- 只修了 WEB-NEED 协议标记泄漏；
- 其余模板/矛盾尚未修；
- 不改变答案语义，也不提升质量。
