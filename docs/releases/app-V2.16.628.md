# Meta-DGTF App V2.16.628

## 修的是什么

**版本目录按字符串排序，会选中更旧的版本。**

`_find_node()` 原本：

```python
for cand in sorted(Path.home().glob(
        ".workbuddy/binaries/node/versions/*/node.exe"), reverse=True):
```

`sorted` 默认按路径**字符串**比较。字符串序里 `"22.9.0" > "22.23.4"`（`'9' > '2'`），
所以同时装了两个版本时会取到 **22.9.0 这个更旧的**。

本机只有 `22.23.4-6` 一个版本，所以一直没暴露——但 WorkBuddy 升级过一次就会踩。

## 修法

抽模块级 `_ver_key(p)`：把目录名里的数字抽出来做**数字元组**比较。

```python
def _ver_key(p) -> tuple:
    import re as _re
    nums = _re.findall(r"\d+", str(getattr(p, "name", p)))
    return tuple(int(x) for x in nums) if nums else (0,)
```

两处共用：

- `_find_node()`：`key=lambda c: _ver_key(c.parent)` + `reverse=True`
- `_discover_codebuddy()`：原来内部有一份自己的 `_vkey`，删掉改用模块级

按「同一语义两处解析 ⇒ 消掉一份」——上一版我新写的版本是对的，但那是第二份实现，
留着迟早漂移。

## 实测

| 比较 | 字符串序 | 数字序（现在） |
|---|---|---|
| `22.9.0` vs `22.23.4` | `22.9.0` 更大 ✗ | `22.23.4` 更大 ✓ |
| `22.23.4-6` vs `22.23.4-10` | `-6` 更大 ✗ | `-10` 更大 ✓ |
| `v1.2` vs `v1.10` | `v1.2` 更大 ✗ | `v1.10` 更大 ✓ |

解析结果不变：`node = ...\22.23.4-6\node.EXE`、
`entry = codebuddy-lite-wb.mjs`、`workbuddy_chat/tools` 仍可用。

## 判据

- `test_sa_dispatch_policy`：PASS
- `test_sa_all_capabilities`：PASS
- `test_sa_autonomy_gaps`：8/8
