# 前沿路线 · 第 39 轮：第二个真实仓库（Django）5 文件任务 1/1

## 背景

- 之前只在 psf/requests 上验证多文件重构；
- 陌生仓库泛化不足；
- 本机已有 django-5.0.14 仓库快照。

## 准备

- Django utils.text/html 依赖 asgiref
- pip install asgiref 3.13.0
- 验证 django.utils.text/html/encoding/functional 可导入

## 任务

在 Django 5.0.14 中做 5 文件特性：
1) 新建 django/utils/textnorm.py
2) django/utils/text.py 增加 norm_text
3) django/utils/html.py 增加 norm_html
4) django/utils/encoding.py 增加 norm_encoding
5) django/utils/functional.py 增加 norm_functional

## 结果

- before=false → after=true
- 8 steps，29.1s
- attempts=1
- 无回滚
- 1/1 = 100%（CI 20.7–100）

## 环境

APP 2.16.482
warnings=[]
pending=0
余额 ¥9.64