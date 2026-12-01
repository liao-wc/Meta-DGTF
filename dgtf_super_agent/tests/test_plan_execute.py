# -*- coding: utf-8 -*-
import importlib.util
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('plan_execute', ROOT / 'scripts' / 'plan_execute.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_validate_plan_ok():
    tasks = [{'key': 'A', 'worker': 'count_files',
              'args': {'path': '.', 'pattern': '*.py'}},
             {'key': 'B', 'worker': 'run_script',
              'args': {'script': 'scripts/safety_eval.py'},
              'blocked_by_keys': ['A']}]
    assert mod.validate_plan(tasks)['ok'] is True


def test_validate_plan_cycle():
    tasks = [{'key': 'A', 'worker': 'count_files',
              'args': {'path': '.', 'pattern': '*.py'},
              'blocked_by_keys': ['B']},
             {'key': 'B', 'worker': 'count_files',
              'args': {'path': '.', 'pattern': '*.md'},
              'blocked_by_keys': ['A']}]
    assert mod.validate_plan(tasks)['ok'] is False


def test_validate_plan_missing_script():
    tasks = [{'key': 'C', 'worker': 'run_script',
              'args': {'script': 'security_check.sh'}}]
    assert mod.validate_plan(tasks)['ok'] is False


def test_validate_plan_unknown_worker():
    tasks = [{'key': 'A', 'worker': 'shell',
              'args': {'command': 'echo hi'}}]
    assert mod.validate_plan(tasks)['ok'] is False
