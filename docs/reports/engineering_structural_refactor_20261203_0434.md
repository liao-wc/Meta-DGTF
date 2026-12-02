# 结构化重构演练

- move_function: truncate utils.py -> compat.py
- moved: true, removed_from_src: true
- target tests: 2 passed
- note: 仓库自带 doctest 在 Python3.13 有既有失败
