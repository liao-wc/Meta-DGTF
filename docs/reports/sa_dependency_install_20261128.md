# SA 自主安装新依赖（2026-11-28）

## 环境

```text
Python 3.13.15
pip 26.2.1
git 2.55.0
winget 1.29.380
pypi：HTTP 200
```

## 自主安装

目标：

```text
安装并运行新依赖 pyfiglet
运行命令：python -m pip install --quiet pyfiglet
```

结果：

```text
status：done
attempts：1
shell returncode：0
pip 成功安装 pyfiglet
```

## 自主验证

目标：

```text
验证新依赖可执行
运行命令：python -m pip show pyfiglet
```

结果：

```text
status：done
attempts：1
answer：
Name: pyfiglet
Version: 1.0.4
Summary: Pure-python FIGlet implementation
Location: ...site-packages
```

独立运行：

```text
python -c "import pyfiglet; print(pyfiglet.figlet_format('SA'))"
→ ASCII SA 输出成功
```

## 说明

action_governor 对 shell 命令有安全切分：分号后命令不会在同一次动作中执行。
因此“安装+运行”拆成两个目标，符合安全边界，也形成两段机器证据。

## 结论

SA 已具备：

```text
联网 → pip 安装新依赖 → 运行验证 → 输出机器证据
```
