# dialectic 残余 clean 标签（2026-11-04）

- 新 dialectic 跑（补丁前源码）仍有两处 `clean=True/clean True`；
- 来源：`_render` 元层索引与终局清算片段；
- 已补丁两处为用户可见 `过程 clean(过程)`；
- 当前跑是补丁前产物，不能宣称已干净；
- 模拟替换后矛盾消失，但未重跑。

证据：docs/dialectic_residual_latest.json；scripts/test_engine_clean_labels.py。
