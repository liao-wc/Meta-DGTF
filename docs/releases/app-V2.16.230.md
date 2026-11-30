# Meta-DGTF App V2.16.230

## 稳定 token 回归保护

- 抽出 dgtf_app/access_token_store.py：env 优先、复用已有 token、缺失才生成。
- 新增 test_access_token_store.py（4 用例）。
- main 启动逻辑改用该模块。
