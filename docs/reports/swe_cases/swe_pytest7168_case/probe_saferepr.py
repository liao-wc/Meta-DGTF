import sys
sys.path.insert(0, 'dgtf_memory/evals/work/repo_pytest7168/src')
from _pytest._io.saferepr import saferepr


class SomeClass:
    def __getattribute__(self, attr):
        raise RuntimeError

    def __repr__(self):
        raise RuntimeError


print(repr(saferepr(SomeClass()))[:120])
