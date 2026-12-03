# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import memory_search as ms  # noqa: E402


def test_memory_python_version():
    r = ms.ask('当前 Python 版本是多少？')
    assert r['answered'] is True
    assert r['key'] == 'dev.python'
    assert '3.13' in r['answer']


def test_memory_total_memory_prefers_authority():
    r = ms.ask('本机总内存是多少 GB？')
    assert r['key'] == 'hardware.memory'
    assert '34.23' in r['answer']


def test_memory_test_files_count():
    r = ms.ask('项目有多少个测试用例文件？')
    assert r['key'] == 'code.tests'
    assert '116' in r['answer']


def test_memory_abstain():
    r = ms.ask('完全不存在的量子泡利矩阵常数是多少？')
    assert r['answered'] is False
